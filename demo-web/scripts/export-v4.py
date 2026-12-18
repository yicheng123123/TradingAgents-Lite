"""Export allowlisted public audit rows and a reviewed local projection for the static demo."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import subprocess

DEMO = Path(__file__).resolve().parents[1]
FAULT_SOURCE_COMMIT = 'dccab6e3802dcba856ab933f92ba10ae98f91d3f'
PILOT = 'd87f0f88912858c904779e5f4ed1645ec2daba94'
FB = 'c52b494a0954e22b20f4d28ad2ef71160ecaf761'
MEMORY = '554ee411455fe0b29d425419488da62fa27b5a0d'
TASK = 'v3-development-nvda-02'
QUESTION = 'financebench_id_04481'
CUTOFF = '2026-03-24T20:15:00+00:00'
P = 'results/final-agent-pilot-001/'
F = 'docs/financebench-v2-formal-item-scores.json'
M = 'results/a2-memory-v2/delivery-cases.jsonl'
LOCAL = DEMO / 'scripts/v4-local-projection.json'
DEST = DEMO / 'src/data/execution-v4.json'
DYNAMIC_QUERIES = (
    'PepsiCo FY2022 operating profit depreciation amortization cash flow statement',
    'PepsiCo 2022 income statement net revenue operating profit',
)
DOCUMENTS = {'PEPSICO_2021_10K', 'PEPSICO_2022_10K', 'PEPSICO_2023Q1_EARNINGS'}


def digest(data):
    return sha256(data).hexdigest()


def row_for(rows, **fields):
    found = [row for row in rows if all(row.get(key) == value for key, value in fields.items())]
    if len(found) != 1:
        raise ValueError(f'Expected one row matching {fields}, found {len(found)}')
    return found[0]


def select(row, *keys):
    return {key: row[key] for key in keys}


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def read_local(pilot_root, finance_root, scores):
    # This opt-in step never opens the private decision SQLite or any Gold file.
    import sys
    sys.path.insert(0, str(DEMO.parent))
    from tradingagents_lite.decision_profiles import unpack_inputs
    packet_bytes = (pilot_root / f'packets/{TASK}.json').read_bytes()
    packet = json.loads(packet_bytes)
    if packet['task'] != dict(task_id=TASK, symbol='NVDA', decision_date='2026-03-24', horizon_sessions=5):
        raise ValueError('Unexpected research packet')
    market, _, _ = unpack_inputs(packet, 'development-v3')
    indicators = market.indicators()
    filings = [dict(url=row['source_url'], eligibleAt=row['eligible_at']) for row in packet['evidence']]
    if len(filings) != 3 or any(not item['url'].startswith('https://www.sec.gov/Archives/edgar/data/1045810/')
                                or datetime.fromisoformat(item['eligibleAt']) > datetime.fromisoformat(CUTOFF)
                                for item in filings):
        raise ValueError('Unexpected SEC source list or cutoff')
    result = dict(packetSha256=digest(packet_bytes), filings=filings, sessions=len(market.history),
                  market=select(indicators, 'date', 'close', 'return_5', 'sma_20', 'daily_volatility_20'),
                  finance={})
    for arm in ('FB0', 'FB1', 'FB2'):
        raw = (finance_root / f'cells/{QUESTION}-{arm}.json').read_bytes()
        item = json.loads(raw)
        reference = row_for(scores, id=QUESTION, arm=arm)
        if (item['id'], item['arm'], item['status'], item['tool_calls'], item['budget_tokens']) != (
            QUESTION, arm, reference['status'], reference['tool_calls'], reference['tokens_charged']
        ):
            raise ValueError(f'Local/public mismatch for {arm}')
        if item['answer_status'] not in {'answered', 'abstained', 'insufficient_evidence'}:
            raise ValueError('Unrecognized public answer status')
        if len(item['retrieval_trace']) != reference['tool_calls']:
            raise ValueError(f'Incomplete retrieval trace for {arm}')
        rounds = []
        for index, row in enumerate(item['retrieval_trace']):
            if row['retrieval_round'] != index + 1:
                raise ValueError('Unexpected round sequence')
            query = row['query']
            if arm == 'FB2' and query != DYNAMIC_QUERIES[index]:
                raise ValueError('Dynamic query differs from reviewed safe search terms')
            candidates = {x['chunk_id']: x for x in row['candidates']}
            def public_page(entry):
                doc, page = entry['document_id'], entry['page']
                if doc not in DOCUMENTS or type(page) is not int or page < 1:
                    raise ValueError('Document/page not permitted')
                return dict(document=doc, page=page)
            ranked = {}
            for stage in ('bm25', 'dense', 'rrf'):
                ranked[stage] = [dict(rank=x['rank'], score=x['score'],
                                      id=digest(x['id'].encode())[:20],
                                      location=public_page(candidates[x['id']]) if x['id'] in candidates else None)
                                 for x in row['candidate_rankings'][stage]]
            sent = [public_page(x) for x in row['delivered_evidence']]
            rounds.append(dict(number=index + 1, query=query if arm == 'FB2' else None,
                               querySha256=digest(query.encode()), ranks=ranked, delivered=sent,
                               before=row['remaining_context_budget_before'],
                               after=row['remaining_context_budget_after'],
                               latencyMs=round(row['retrieval_latency_ms'], 2)))
        # Deliberately omit answer bodies, excerpts, raw questions, tool inputs and provider identifiers.
        result['finance'][arm] = dict(sha256=digest(raw), answerStatus=item['answer_status'], rounds=rounds)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--capture-local', nargs=2, type=Path, metavar=('PILOT_DIR', 'FINANCEBENCH_DIR'))
    args = parser.parse_args()
    fixtures = json.loads((DEMO / 'src/data/faults-v4.json').read_text())
    if fixtures['realRequests'] or fixtures['realTokens'] or any(
        digest(subprocess.check_output(['git', 'show', f'{FAULT_SOURCE_COMMIT}:{path}'], cwd=DEMO)) != expected
        for path, expected in fixtures['sourceSha256'].items()
    ):
        parser.exit(1, 'Offline fault fixture source fingerprint or accounting changed\n')
    sources = {}
    def blob(name, commit, path):
        raw = subprocess.check_output(['git', 'show', f'{commit}:{path}'], cwd=DEMO)
        sources[name] = dict(commit=commit, path=path, sha256=digest(raw))
        return raw
    def lines(raw):
        return [json.loads(line) for line in raw.splitlines()]
    scores = json.loads(blob('qaScores', FB, F))['items']
    if args.capture_local:
        projection = read_local(*args.capture_local, scores)
        if args.check:
            if json.loads(LOCAL.read_text()) != projection:
                parser.exit(1, 'Local archives do not reproduce the reviewed projection\n')
        else:
            dump(LOCAL, projection)
    local_bytes = LOCAL.read_bytes()
    local = json.loads(local_bytes)
    task = row_for(json.loads(blob('pilotTask', PILOT, P+'pilot-manifest.json'))['tasks'], task_id=TASK)
    config = json.loads(blob('pilotFreeze', PILOT, P+'freeze.json'))
    rows = lines(blob('pilotRuns', PILOT, P+'predictions.jsonl'))
    runs = []
    for arm in ('T0', 'T1', 'T2', 'T3', 'T4'):
        r = row_for(rows, arm=arm, task_hash=digest(TASK.encode())[:24])
        runs.append(select(r,'arm','task_hash','status','action','risk_veto','verification','tools',
            'evidence_ids','memory_ids','rag_count','debate_trace','requests','latency_seconds',
            'recovery_count') | dict(tokens=r['usage']['total_tokens_charged'] if r['usage'] is not None else 0))
    scores = [select(row_for(scores, id=QUESTION, arm=a), 'arm','status','final_verdict','evidence_page_hits',
              'evidence_page_total','citations','valid_citations','tokens_charged','tool_calls','latency_seconds')
              | local['finance'][a] for a in ('FB0','FB1','FB2')]
    cases = lines(blob('memory', MEMORY, M))
    full = next(x for x in cases if x['split']=='validation' and x['budget']==1800 and
                x['mode']=='C0' and len(x['selected_ids'])==3 and len(x['injected_ids'])<3 and
                len(row_for(cases, case=x['case'], budget=1800, mode='C1')['injected_ids'])==3)
    compact = row_for(cases, case=full['case'], budget=1800, mode='C1')
    fields = ('mode','budget','selected_ids','injected_ids','raw_bytes','context_bytes','eligible_date',
              'decision_date_present','pit_violations','recalled_relevant','injected_relevant')
    timeout = json.loads(blob('timeout', PILOT, 'results/final-agent-development-001/r2-timeout-resolution.json'))
    receipts = [r['ledger_receipt'] for r in timeout['historical_terminal_failures'].values()]
    debated = next(r for r in rows if r['arm']=='T4' and r['status']=='ok' and
                    any(event.get('conflict') for event in r['debate_trace']))
    debate = dict(action=debated['action'], taskHash=debated['task_hash'],
                  events=[{k:v for k,v in event.items() if k in ('reason','triggered','conflict')}
                          for event in debated['debate_trace']])
    artifact = dict(sources=sources, debate=debate, projectionSha256=digest(local_bytes),
                    decision=dict(task=task, cutoff=CUTOFF, market=local['market'], sessions=local['sessions'],
                        filings=local['filings'], packetSha256=local['packetSha256'], runs=runs,
                        config=select(config,'model','temperature','transport','retriever','context','fixed_retrieval_query')),
                    qa=dict(id=QUESTION, arms=scores, cohort=99),
                    memory=dict(case=full['case'], views=[select(x,*fields) for x in (full,compact)]),
                    timeouts=[select(x,'error_code','charged_tokens','reservation_tokens','status','is_retry','usage_known') for x in receipts])
    if args.check:
        if json.loads(DEST.read_text()) != artifact:
            parser.exit(1, 'execution-v4.json differs from the pinned archives or reviewed projection\n')
    else:
        dump(DEST, artifact)


if __name__ == '__main__':
    main()
