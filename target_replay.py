"""Run from a raw candle directory with PYTHONPATH set to the checkout.
Use python -m target_replay [--early] SYMBOL ... > results.jsonl
For the baseline, copy this runner into a clean 5661a83 checkout.
"""
import json
import sys
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from types import SimpleNamespace
from unittest.mock import patch

import scanner
from audit_v6 import STEP, END, CUT, extension_atr, utc
from costs import settle
from replay_market import replay_inputs

START = END-38*86400000


def excursion(bars, fill, side, stop):
    """Bound intrabar uncertainty. Include the known exit, not later candles."""
    d = 1 if side == 'LONG' else -1
    entry = fill['entry']
    risk = abs(entry-stop)
    active = bars[:fill['bars']]
    known = active if fill['reason']=='TIME' else active[:-1]
    prices = [entry, fill['exit'], active[-1]['o']]
    prices.extend(r[k] for r in known for k in ('h','l'))
    moves = [d*(p-entry)/risk for p in prices]
    mfe, mae = max(moves), -min(moves)
    hi,lo = ('h','l') if d==1 else ('l','h')
    return dict(mfe_r=mfe,mae_r=mae,
        mfe_upper_r=max(mfe,d*(active[-1][hi]-entry)/risk) if fill['reason']=='SL' else mfe,
        mae_upper_r=max(mae,d*(entry-active[-1][lo])/risk) if fill['reason']=='TP1' else mae)


def score(s, bars):
    rates = {r['t']:0 for r in bars}
    fill = settle(s,bars,rates)
    if not fill:
        return None
    d = 1 if s['side']=='LONG' else -1
    risk = abs(fill['entry']-s['stop'])
    result = {**fill,**excursion(bars,fill,s['side'],s['stop'])}
    for i in (1,2,3):
        k = f'tp{i}'
        alt = settle(dict(s,tp1=s[k]),bars,rates)
        result[k] = s[k]
        result[k+'_r'] = d*(s[k]-fill['entry'])/risk
        result[k+'_hit'] = alt['reason']=='TP1'
        result[k+'_net_r'] = alt['net_r']
    result['stress_r'] = fill['net_r']-fill['fees_r']-fill['slippage_r']
    return result


def run(symbol,early=False,volume=1.5):
    try:
        m,h,f,ht,ft,start = replay_inputs(symbol,END,38)
    except (ValueError,FileNotFoundError) as exc:
        return dict(symbol=symbol,error=str(exc))
    events = []
    busy = {}
    trades = []
    with patch.object(scanner,'MIN_VOLUME_RATIO',volume), patch.object(
            scanner,'time',SimpleNamespace(time=lambda:t/1000)):
        for i in range(start-11*96 if early else start,len(m)):
            if scanner.volume_ratio(m[i-20:i+1]) < volume:
                continue
            rows = m[max(0,i-1247):i+1]
            if not any(scanner.sequence(rows,s)[1] for s in ('LONG','SHORT')):
                continue
            t = m[i]['t']+STEP
            a,b = bisect_right(ht,t),bisect_right(ft,t)
            hours,four = h[max(0,a-408):a],f[max(0,b-270):b]
            sig = scanner.confirmed_signal(rows,hours,four)
            if not sig:
                continue
            assert scanner.valid_levels(sig)
            events.append((symbol,t,sig))
            limit = START if t<=START else CUT if t<=CUT else END
            if t+16*STEP>limit:
                continue
            result = score(sig,m[i+1:i+17])
            if not result:
                continue
            ext = extension_atr(rows,sig['side'])
            for reject in (False,True):
                if (reject and ext>1) or t<busy.get(reject,0):
                    continue
                busy[reject] = result['exit_ms']
                trade = dict(symbol=symbol,t=t,utc=utc(t),side=sig['side'],quality=sig['quality'],
                             filtered=reject,extension=ext,stop=sig['stop'],signal_entry=sig['entry'],
                             **result)
                trades.append(trade)
    return dict(symbol=symbol,events=events,trades=trades)


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--early', action='store_true')
    parser.add_argument('--volume', type=float, choices=(1.0,1.2,1.5), default=1.5)
    parser.add_argument('symbols', nargs='+')
    args = parser.parse_args()
    with ProcessPoolExecutor(4) as pool:
        for group in pool.map(partial(run,early=args.early,volume=args.volume),args.symbols):
            print(json.dumps(group),flush=True)
