"""Pinned local embedding and ranking adapters for the offline V7 experiment."""
from __future__ import annotations

from math import isfinite
from pathlib import Path
from time import perf_counter

import numpy as np

from .reranker_v3 import BGEReranker, batches

GENERIC = "Given a web search query, retrieve relevant passages that answer the query"
FINANCE = ("Rank filing evidence by the requested company, financial metric, reporting period, "
           "statement type and units; prefer evidence with the values needed to answer the question.")
PREFIX = ("<|im_start|>system\nJudge whether the Document meets the requirements based on the Query "
          "and the Instruct provided. Note that the answer can only be \"yes\" or \"no\".<|im_end|>\n"
          "<|im_start|>user\n")
SUFFIX = "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"


def measure_cuda(torch):
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    return perf_counter()


def usage(torch, started, tokens, pairs):
    torch.cuda.synchronize()
    return {"ms": (perf_counter()-started)*1000, "tokens": tokens, "pairs": pairs,
            "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "peak_reserved_bytes": torch.cuda.max_memory_reserved()}


class Qwen:
    def __init__(self, directory: Path, *, rerank: bool):
        import torch
        from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.rerank = rerank
        self.tokenizer = AutoTokenizer.from_pretrained(
            directory, padding_side="left", local_files_only=True, trust_remote_code=False)
        base = AutoModelForCausalLM if rerank else AutoModel
        self.model = base.from_pretrained(
            directory, local_files_only=True, trust_remote_code=False, dtype=torch.float16,
            attn_implementation="sdpa", use_safetensors=True).to("cuda").eval()
        self.metadata = {"revision": (directory/"REVISION").read_text().strip(),
                         "dtype": "float16", "device": torch.cuda.get_device_name()}
        if rerank:
            self.prefix = self.tokenizer.encode(PREFIX, add_special_tokens=False)
            self.suffix = self.tokenizer.encode(SUFFIX, add_special_tokens=False)
            self.yes = self.tokenizer.convert_tokens_to_ids("yes")
            self.no = self.tokenizer.convert_tokens_to_ids("no")
            if self.yes == self.no:
                raise ValueError("Qwen scoring token collision")

    def encode(self, texts, *, query=False, length=512):
        if query:
            texts = [f"Instruct: {GENERIC}\nQuery:{text}" for text in texts]
        started = measure_cuda(self.torch)
        ids = self.tokenizer(texts, truncation=True, max_length=length,
                             return_attention_mask=False)["input_ids"]
        vectors = [None]*len(ids)
        for ix in batches([len(a) for a in ids], 32, 12288):
            inputs = self.tokenizer.pad({"input_ids":[ids[i] for i in ix]}, padding=True,
                                        return_tensors="pt").to("cuda")
            with self.torch.inference_mode():
                last = self.model(**inputs, use_cache=False).last_hidden_state[:, -1].float()
                arr = self.torch.nn.functional.normalize(last, dim=-1).cpu().numpy()
            for i,v in zip(ix,arr,strict=True):
                vectors[i]=v
        return np.asarray(vectors, dtype=np.float32), usage(
            self.torch, started, sum(map(len,ids)), len(ids))

    def score_lengths(self, query, passages, lengths, instruction, *, batch_tokens=16384, batch_limit=32):
        """Score each unique prompt once, preserving separate lengths and costs."""
        torch = self.torch
        prompt = f"<Instruct>: {instruction}\n<Query>: {query}\n<Document>: "
        prefix_length = len(self.prefix) + len(self.suffix)
        started = measure_cuda(torch)
        body = self.tokenizer([prompt+text for text in passages], add_special_tokens=False,
            truncation=True, max_length=max(lengths)-prefix_length,
            return_attention_mask=False)["input_ids"]
        by_length, unique = {}, {}
        for length in lengths:
            by_length[length] = []
            for ids in body:
                tokens = tuple(self.prefix + ids[:length-prefix_length] + self.suffix)
                if tokens not in unique:
                    unique[tokens] = len(unique)
                by_length[length].append(unique[tokens])
        values = [None]*len(unique)
        seconds = [0.]*len(unique)
        ids = list(unique)
        for ix in batches([len(seq) for seq in ids],batch_limit,batch_tokens):
            batch_started = perf_counter()
            inp = self.tokenizer.pad({"input_ids":[list(ids[i]) for i in ix]}, padding=True,
                                    return_tensors="pt").to("cuda")
            with torch.inference_mode():
                hidden = self.model.model(**inp, use_cache=False).last_hidden_state[:, -1]
                # The two rows of the unmodified LM head reproduce its final yes/no logits.
                weight = self.model.lm_head.weight[[self.no,self.yes]]
                logits = torch.nn.functional.linear(hidden, weight).float()
                probs = logits.softmax(-1)[:,1].cpu().tolist()
            elapsed = perf_counter()-batch_started
            for i,p in zip(ix,probs,strict=True):
                values[i]=p
                seconds[i]=elapsed/max(1,len(ix))
        if any(p is None or not isfinite(p) for p in values):
            raise ValueError("Missing or non-finite Qwen scores")
        meta = usage(torch, started, sum(map(len,ids)), len(ids))
        return {l:([values[i] for i in points], {
            "ms":1000*sum(seconds[i] for i in points), "tokens":sum(len(ids[i]) for i in points),
            "pairs":len(points), "peak_allocated_bytes":meta["peak_allocated_bytes"],
            "peak_reserved_bytes":meta["peak_reserved_bytes"]})
            for l,points in by_length.items()}, meta


    def score_reused(self, query, passages, lengths, instruction, *, prefill_at=None):
        """Score the official suffix after reusing causal states across input caps."""
        torch=self.torch
        started=measure_cuda(torch)
        header=f"<Instruct>: {instruction}\n<Query>: {query}\n<Document>: "
        suffix=len(self.suffix)
        bake_length=prefill_at or max(lengths)
        if bake_length<max(lengths):
            raise ValueError("Prefill length is shorter than a requested cap")
        body=self.tokenizer([header+p for p in passages],add_special_tokens=False,
            truncation=True,max_length=bake_length-len(self.prefix)-suffix,
            return_attention_mask=False)["input_ids"]
        body=[self.prefix+ids for ids in body]
        scores={length:[None]*len(body) for length in lengths}
        costs={length:0. for length in lengths}
        computed_tokens=0
        weights=self.model.lm_head.weight[[self.no,self.yes]]
        for ix in batches([len(x) for x in body],24,12288):
            max_width=max(len(body[i]) for i in ix)
            prefill=torch.full((len(ix),max_width),self.tokenizer.pad_token_id,
                               dtype=torch.long,device="cuda")
            actual=torch.tensor([len(body[i]) for i in ix],device="cuda")
            for index,i in enumerate(ix):
                prefill[index,:len(body[i])]=torch.tensor(body[i],device="cuda")
            prefill_mask=torch.arange(max_width,device="cuda")[None,:]<actual[:,None]
            suffix_ids=torch.tensor(self.suffix,device="cuda")[None,:].expand(len(ix),-1)
            suffix_mask=torch.ones_like(suffix_ids,dtype=torch.bool)
            prefix_started=perf_counter()
            with torch.inference_mode():
                cache=self.model.model(input_ids=prefill,attention_mask=prefill_mask,
                      use_cache=True).past_key_values
            torch.cuda.synchronize()
            prefill_ms=(perf_counter()-prefix_started)*1000
            computed_tokens+=sum(len(body[i]) for i in ix)
            last_width=None
            for length in sorted(lengths,reverse=True):
                width=min(max_width,length-suffix)
                if width==last_width:
                    values=last_values
                    suffix_ms=last_suffix_ms
                else:
                    delta=cache.get_seq_length()-width
                    if delta:
                        cache.crop(-delta)
                    used=torch.clamp(actual,max=width)
                    positions=used[:,None]+torch.arange(suffix,device="cuda")[None,:]
                    att=torch.cat((prefill_mask[:,:width],suffix_mask),dim=1)
                    tick=perf_counter()
                    with torch.inference_mode():
                        hidden=self.model.model(input_ids=suffix_ids,
                            attention_mask=att,position_ids=positions,cache=cache,
                            use_cache=True).last_hidden_state[:, -1]
                        logits=torch.nn.functional.linear(hidden,weights).float()
                        values=logits.softmax(-1)[:,1].cpu().tolist()
                    suffix_ms=(perf_counter()-tick)*1000
                    computed_tokens+=len(ix)*suffix
                    cache.crop(-suffix)
                    last_width,last_values,last_suffix_ms=width,values,suffix_ms
                # Actual shared prefill apportioned to this logical context cap.
                costs[length]+=prefill_ms*width/max_width+suffix_ms
                for i,value in zip(ix,values,strict=True):
                    scores[length][i]=value
            del cache
        meta=usage(torch,started,computed_tokens,sum(len(body) for _ in lengths))
        return {length:(values,{**meta,"ms":costs[length],
                "tokens":sum(min(len(ids)+suffix,length) for ids in body),
                "pairs":len(body),"latency_scope":"shared-prefill estimate"})
                for length,values in scores.items()},meta


class BGE(BGEReranker):
    def score_caps(self, query, passages, lengths):
        """Reuse identical token sequences across caps at the same precision."""
        started=measure_cuda(self.torch)
        unique={}
        by_length={}
        for length in lengths:
            if length>self.model.config.max_position_embeddings-2:
                raise ValueError("Unsupported BGE position limit")
            encoded=self.tokenizer([query]*len(passages),passages,
                                   truncation="only_second",max_length=length)
            fields=tuple(encoded.keys())
            keys=[tuple(tuple(encoded[field][i]) for field in fields) for i in range(len(passages))]
            by_length[length]=[]
            for variant in keys:
                if variant not in unique:
                    unique[variant]=len(unique)
                by_length[length].append(unique[variant])
        variants=list(unique)
        packed={field:[list(v[i]) for v in variants] for i,field in enumerate(fields)}
        counts=[len(row) for row in packed["input_ids"]]
        scores=[0.]*len(variants)
        cost=[0.]*len(variants)
        splits=0
        for ix in batches(counts,32,16384):
            tick=perf_counter()
            splits+=self._forward(packed,ix,scores)
            seconds=perf_counter()-tick
            for j in ix:
                cost[j]=seconds/len(ix)
        meta=usage(self.torch,started,sum(counts),len(variants))
        return {length:([scores[i] for i in order],{**meta,"pairs":len(order),
              "tokens":sum(counts[i] for i in order),"ms":sum(cost[i] for i in order)*1000,
              "oom_batch_splits":splits}) for length,order in by_length.items()}

    def score_cap(self, query, passages, length):
        """Use BGE cross-encoder logits. Its pinned config limits positions to 8192."""
        if length > self.model.config.max_position_embeddings-2:
            raise ValueError("Unsupported BGE position limit")
        started = measure_cuda(self.torch)
        ids = self.tokenizer([query]*len(passages), passages,
                             truncation="only_second", max_length=length)
        values = [0.]*len(passages)
        splits = 0
        lengths = [len(item) for item in ids["input_ids"]]
        for ix in batches(lengths,24,8192):
            splits += self._forward(ids,ix,values)
        meta = usage(self.torch, started, sum(lengths), len(passages))
        meta["oom_batch_splits"] = splits
        return values,meta


class SmallDense:
    """Official BGE-small variant for new page vectors, separate from ONNX P1."""
    def __init__(self, path):
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.torch=torch
        self.tokenizer=AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False)
        self.model=AutoModel.from_pretrained(path,local_files_only=True,trust_remote_code=False,
            use_safetensors=True,dtype=torch.float16,attn_implementation="sdpa").to("cuda").eval()

    def encode(self,texts,*,query=False):
        torch=self.torch
        if query:
            texts=["Represent this sentence for searching relevant passages: "+x for x in texts]
        start=measure_cuda(torch)
        inputs=self.tokenizer(texts,max_length=512,truncation=True,return_attention_mask=False)
        result=[None]*len(texts)
        lengths=[len(row) for row in inputs["input_ids"]]
        for ix in batches(lengths,32,12288):
            batch=self.tokenizer.pad([{k:v[i] for k,v in inputs.items()} for i in ix],
                                     padding=True,return_tensors="pt").to("cuda")
            with torch.inference_mode():
                token=self.model(**batch).last_hidden_state[:,0].float()
                values=torch.nn.functional.normalize(token,dim=-1).cpu().numpy()
            for i,v in zip(ix,values,strict=True):
                result[i]=v
        return np.asarray(result),usage(torch,start,sum(lengths),len(texts))
