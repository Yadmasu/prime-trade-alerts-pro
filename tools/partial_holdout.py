"""From a snapshot directory run PYTHONPATH=/checkout python /checkout/tools/hip3_holdout.py results.jsonl.
Input is the unfiltered target_replay output. Supply SYMBOLfund.json and
SYMBOLfund2.json fundingHistory pages starting 38 and 18 days before END.
"""
import json
import sys
from pathlib import Path
from costs import settle, stats
from partial_exit_research import settle_partial
from target_replay import CUT, END, STEP, START
from replay_market import replay_inputs


def summarize(rows):
    result = stats(rows)
    if rows:
        loss = -sum(min(t['net_r'], 0) for t in rows)
        result.update(long=sum(t['side']=='LONG' for t in rows),
                      short=sum(t['side']=='SHORT' for t in rows),
                      profit_factor=sum(max(t['net_r'],0) for t in rows)/loss if loss else None)
    return result


def replay(groups, weights):
    trades = []
    seen = set()
    for group in groups:
        symbol = group['symbol']
        assert symbol not in seen and 'error' not in group
        seen.add(symbol)
        if not group['trades']:
            continue
        rates = {}
        for suffix in ('fund.json','fund2.json'):
            for row in json.loads(Path(symbol+suffix).read_text()):
                assert row['coin']==symbol
                hour = row['time']//3600000*3600000
                rate = float(row['fundingRate'])
                assert rates.setdefault(hour,rate)==rate
        bars = replay_inputs(symbol,END,38)[0]
        events = {t:s for sym,t,s in group['events'] if sym==symbol}
        busy = 0
        for trade in group['trades']:
            if trade['filtered']:
                continue
            t = trade['t']
            sig = events[t]
            assert sig['quality']>=8 and START<t and t+16*STEP <= (CUT if t<=CUT else END)
            i = (t-bars[0]['t'])//STEP
            assert bars[i]['t']==t
            fill = settle(sig,bars[i:i+16],rates)
            assert fill and fill['exit_ms']==trade['exit_ms']
            if t < busy:
                continue
            if weights != (1,0,0):
                fill = settle_partial(sig,bars[i:i+16],rates,weights)
                if fill is None:
                    continue
            busy = fill['exit_ms']
            trades.append(dict(fill,t=t,side=sig['side']))
    return dict(markets=sorted(seen), historical=summarize([t for t in trades if t['t']<=CUT]),
                holdout=summarize([t for t in trades if t['t']>CUT]), combined=summarize(trades))


if __name__=='__main__':
    groups = list(map(json.loads,Path(sys.argv[1]).read_text().splitlines()))
    configs = {'baseline':(1,0,0),'50_30_20':(.5,.3,.2),'40_30_30':(.4,.3,.3),'30_30_40':(.3,.3,.4)}
    print(json.dumps({name:replay(groups,w) for name,w in configs.items()},indent=2))
