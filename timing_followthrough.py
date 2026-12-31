"""Frozen continuation variant. Run in a candle folder with an event JSONL path.
Use the existing signal, drift, structural targets, costs and next-open simulator.
The confirmation must close through the retest bar, no more than one ATR past
the breakout. No same-bar fills or later candles enter this decision.
"""
import json
from pathlib import Path
import sys
from target_replay import END, STEP, extension_atr
from replay_market import replay_inputs
from structural_exits import simulate
from entry_rules import sequence, clear_path


def qualifies(rows,side):
    d=1 if side=='LONG' else -1
    if not sequence(rows,side)[1]:
        return False
    limit=rows[-2]['h' if d==1 else 'l']
    return d*(rows[-1]['c']-limit)>0 and 0<extension_atr(rows,side)<=1


def filter_events(group):
    if not group['events']:return group
    m,h,*_=replay_inputs(group['symbol'],END,38)
    selected=[]
    for sym,t,s in group['events']:
        i=(t-m[0]['t'])//STEP
        rows=m[i-1248:i]
        assert rows[-1]['t']+STEP==t
        if qualifies(rows,s['side']):selected.append((sym,t,s))
    return dict(group,events=selected)


def compare(groups):
    raw=simulate(groups)
    revised=simulate(map(filter_events,groups))
    return dict(markets=raw['markets'],original=raw['splits']['tp1'],
                one_atr=raw['splits']['timing_only'],followthrough=revised['splits']['tp1'])


if __name__=='__main__':
    print(json.dumps(compare([json.loads(l) for l in Path(sys.argv[1]).read_text().splitlines()]),indent=2))
