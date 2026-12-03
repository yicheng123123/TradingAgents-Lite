"""Capture the Python controls using local inputs and an injected transport."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

DEMO = Path(__file__).resolve().parents[1]
ROOT = DEMO.parent
sys.path.insert(0, str(ROOT))
from tradingagents_lite.a3_benchmark import scenario
from tradingagents_lite.agents import A3Config
from tradingagents_lite.data import MarketView
from tradingagents_lite.demo import synthetic_packet
from tradingagents_lite.provider import ModelBackend, ModelCallError
from tradingagents_lite.schema import Bar, Budget, Task
from tradingagents_lite.token_budget import TokenBudget
from tradingagents_lite.workflow import analyst_tool_turn

TARGET = DEMO / 'src/data/faults-v4.json'
FILES = (
    'tradingagents_lite/a3_benchmark.py', 'tradingagents_lite/agents.py',
    'tradingagents_lite/demo.py', 'tradingagents_lite/provider.py',
    'tradingagents_lite/token_budget.py', 'tradingagents_lite/workflow.py',
    'tradingagents_lite/verifier.py',
)


def call_result(path):
    def injected(**_):
        raise TimeoutError('Injected in-memory transport timeout')
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=injected)))
    ledger = TokenBudget(path)
    backend = ModelBackend(client, 'mock-timeout', Budget(max_tokens=512), None, phase='A3',
                           max_retries=0, token_budget=ledger)
    backend.set_budget_context(experiment_id='demo-timeout', task_id='synthetic', phase='A3')
    try:
        backend._call([{'role':'user','content':'Synthetic research case'}], [])
    except ModelCallError as error:
        if error.code != 'timeout':
            raise
    else:
        raise AssertionError('Timeout was not raised')
    (call,) = backend.call_log
    keys = ('attempt','status','error_code','usage_unknown','reserved_tokens','charged_tokens')
    return {key:call[key] for key in keys} | {'retries':backend.usage['retries']}


def tool_limit():
    calls = [dict(id=f'test-{i}',function={'name':'market_bars','arguments':'{}'}) for i in range(2)]
    try:
        analyst_tool_turn([], {'tool_calls':calls}, 0, allowed=True, maximum=1)
    except ValueError as exc:
        if str(exc) != 'tool_budget':
            raise
        return str(exc)
    raise AssertionError('Over-limit turn was accepted')


def capture():
    packet = synthetic_packet()
    task = Task.model_validate(packet['task'])
    bars = tuple(Bar.model_validate(row) for row in packet['bars'])
    market = SimpleNamespace(view=lambda _: MarketView(task, bars))
    tests = []
    with TemporaryDirectory(prefix='talite-v4-fault-') as temp:
        base = Path(temp)
        for label, fault in [('normal',None),('json','malformed_json'),('budget','budget_denied'),
                             ('citation','invalid_citation'),('future','future_evidence')]:
            child = base / label
            child.mkdir()
            result = scenario(market, task, child, label, A3Config(verifier=True, repair=True),
                              fault=fault, mock=label=='normal')
            events = [{key:x[key] for key in ('node','kind','tool_name','error_code','recovery_status','retry_count')}
                      for x in result['events']]
            events = [x | dict(output={key: value for key,value in raw['output_summary'].items()
                         if key in ('valid','passed','violations','action','status','code','pending','rounds')
                         and isinstance(value,(str,int,bool,list,type(None)))})
                      for x,raw in zip(events,result['events'])]
            tests.append(dict(id=label, events=events, completed=result['completed'],
                              decision=result['decision'], errors=result['errors'], recovered=result['recovered'],
                              detail={}))
        timeout = call_result(base/'timeout.sqlite')
        tests.extend([
            dict(id='timeout', events=[], completed=False, decision=None, errors=[timeout['error_code']],
                 recovered=False, detail=timeout),
            dict(id='tools', events=[], completed=False, decision=None, errors=[tool_limit()],
                 recovered=False, detail=dict(requested=2, allowed=1)),
        ])
    return dict(sourceSha256={name:sha256((ROOT/name).read_bytes()).hexdigest() for name in FILES},
                realRequests=0, realTokens=0, tests=tests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    result = capture()
    if args.check:
        if result != json.loads(TARGET.read_text()):
            parser.exit(1,'Offline control events differ from the checked-in fixture\n')
    else:
        TARGET.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')


if __name__ == '__main__':
    main()
