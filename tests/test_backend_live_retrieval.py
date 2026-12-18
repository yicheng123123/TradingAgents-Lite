from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

from tradingagents_lite.data import close_available
from tradingagents_lite.schema import Task
from tradingagents_lite.service.corpus import PARTITION
from tradingagents_lite.service import live_retrieval
from tradingagents_lite.service.live_retrieval import LiveIndex, ScopedCatalog, scope
from tradingagents_lite.service.page_rank import packet, paired_text, select_pages
from tradingagents_lite.quality_v8 import order_scores


def test_pit_and_full_p4_joint_serialization():
    task=Task(task_id="live-fixture",symbol="NVDA",decision_date=date(2026,3,24),horizon_sessions=5)
    cutoff=close_available(task.decision_date)
    reference={"ticker":"NVDA","dataset_partition":PARTITION,"document_id":"10K","page":1,
               "pit_level":"historical_proxy","source_type":"sec_filing","version_id":"v1",
               "eligible_ts":(cutoff-timedelta(days=1)).timestamp()}
    chunk={**reference,"chunk_id":"c","text":"Original source paragraph"}
    page={**reference,"chunk_id":"p","text":"Full page"}
    part={**reference,"chunk_id":"t","text":"Reported 10 | 20"}
    future={**chunk,"chunk_id":"f","eligible_ts":(cutoff+timedelta(days=1)).timestamp()}
    other={**chunk,"chunk_id":"a","dataset_partition":"other"}
    assert list(scope({"c":chunk,"f":future,"a":other},task))==["c"]
    catalog=ScopedCatalog({"c":chunk},{"p":page},{"t":part})
    raw={"bm25":{"P1":[("c",1.)],"P2":[("p",1.)],"P3":[("p",1.)]},
         "small":{"P1":[("c",1.)]},"m3":{"P1":[("c",1.)],"P2":[("p",1.)],"P3":[("p",1.)]},
         "qwen":{"P2":[("p",1.)]}}
    pool=select_pages(raw,catalog,"P4-hybrid",100)
    assert len(pool["channels"])==8
    assert pool["pages"]==[("10K",1)]
    rows,_=packet({"company":"NVDA"},catalog,raw,pool)
    assert paired_text(rows[0],catalog,"joint")=="FILING 10K\nCHUNK\nOriginal source paragraph\nTABLE EXCERPT\nReported 10 | 20\nPAGE\nFull page"
    assert order_scores([2,2,1,3])==[3,0,1,2]


def test_fast_profile_opens_the_seeded_live_qdrant_index(tmp_path, monkeypatch):
    work = tmp_path / "index"
    seeded = work / "fast-qdrant"
    seeded.mkdir(parents=True)
    asset_root = tmp_path / "assets"
    seen = {}

    def make_store(path, *_args):
        seen["path"] = Path(path)
        return SimpleNamespace(client=SimpleNamespace(close=lambda: None))

    monkeypatch.setattr(live_retrieval, "BGEReranker", lambda *_: object())
    monkeypatch.setattr(live_retrieval, "VectorStore", make_store)
    monkeypatch.setattr(live_retrieval, "ProductionS3",
                        lambda store, _ranker, _partition, *, lookback: {"store": store,"lookback": lookback})
    index = LiveIndex.__new__(LiveIndex)
    index.work = work
    index.encoders = SimpleNamespace(small=SimpleNamespace(path=work / "models" / "legacy" / "model.onnx"))
    index.asset_root = asset_root
    index.fast_store = None
    index.fast = None

    index.for_task("fast_s3", object(), lambda *_: None)

    assert seen["path"] == seeded
    assert index.fast["store"].client is not None
    assert index.fast["lookback"] is False
