"""Offline research. Run with PYTHONPATH pointing at this checkout from a candle
directory containing SYMBOL15m.json, SYMBOL1h.json, SYMBOL4h.json.
python /path/to/audit_v6.py SYMBOL ... > replay.jsonl
"""
import json
import sys
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import scanner
from costs import settle
from replay_market import replay_inputs

END = 1798675200000
STEP = 900000
CUT = END - 12 * 86400000


def utc(t):
    return datetime.fromtimestamp(t/1000, timezone.utc).strftime('%Y-%m-%d %H:%M')


def retest_follow_through(rows, side):
    """Research candidate only. Never inspect an entry fill or future candle."""
    last, touch = rows[-1], rows[-2]
    if side == 'LONG':
        return last['c'] > touch['h']
    if side == 'SHORT':
        return last['c'] < touch['l']
    raise ValueError(side)


def extension_atr(rows, side):
    """Signed distance from the broken level at confirmation, in 15m ATR."""
    j, held = scanner.sequence(rows, side)
    if not held:
        raise ValueError('missing held break')
    d = 1 if side == 'LONG' else -1
    high = 'h' if d == 1 else 'l'
    level = max(d*r[high] for r in rows[j-6:j])
    return (d*rows[-1]['c']-level)/scanner.atr(rows)


def describe(sym, rows, hours, sig, future, fill):
    side = sig['side']
    d = 1 if side == 'LONG' else -1
    high, low = ('h','l') if d == 1 else ('l','h')
    j, held = scanner.sequence(rows, side)
    assert held and sig['quality'] >= 8 and scanner.valid_levels(sig)
    level = d * max(d*r[high] for r in rows[j-6:j])
    breakout = rows[j]['t'] + STEP
    touch = rows[-2]
    t = sig['confirmed_at']
    assert breakout < touch['t']+STEP < t == future[0]['t']
    prior = [r for r in hours if r['t']+3600000 <= breakout]
    weak = d*(touch['c']-(touch['h']+touch['l'])/2) <= 0
    atr = scanner.atr(rows)
    extension = extension_atr(rows, side)
    entry = fill['entry']
    risk = abs(entry-sig['stop'])
    live = future[:fill['bars']]
    failed = next((n for n,b in enumerate(live[:4],1) if d*(b['c']-level)<=0),0)
    stopped = fill['reason']=='SL'
    recovery = stopped and any(d*(b['c']-entry)>=0 for b in future[fill['bars']:16])
    # Diagnostic only. Do not change the original position size, target or exit.
    wider = ''
    if stopped:
        alternative = dict(sig,stop=sig['stop']-d*atr)
        other = settle(alternative, future, {r['t']:0 for r in future}, horizon=len(future))
        if other:
            wider = other['reason'] + (' positive' if other['net_r']>0 else ' nonpositive')
    effective = d*(entry-sig['entry'])/risk
    return dict(symbol=sym,side=side,break_utc=utc(breakout),touch_utc=utc(t-STEP),
                entry_utc=utc(t),quality=sig['quality'],volume_ratio=sig['volume'],
                level=level,entry=entry,stop=sig['stop'],tp1=sig['tp1'],
                stop_pct=100*risk/entry,exit=fill['exit'],reason=fill['reason'],
                bars=fill['bars'],failed_bar=failed,weak_touch=weak,
                clears_touch=retest_follow_through(rows,side),
                extension_atr=extension,late=extension>1,adverse_gap_r=effective,
                structure_at_break=scanner.structure_ok(prior,side),
                stop_recovered=recovery,wider_stop=wider,
                cost_flip=fill['gross_r']>=0>fill['net_r'],
                **{k:fill[k] for k in ('gross_r','fees_r','slippage_r','net_r','exit_ms')})


def run(sym):
    try:
        m,h,f,ht,ft,start = replay_inputs(sym, END, 38)
    except (ValueError,FileNotFoundError) as e:
        return dict(symbol=sym,error=str(e))
    events = []
    with patch.object(scanner,'MIN_VOLUME_RATIO',1.5), patch.object(
            scanner,'time',SimpleNamespace(time=lambda:t/1000)):
        for i in range(start,len(m)):
            if scanner.volume_ratio(m[i-20:i+1]) < 1.5:
                continue
            rows = m[i-1247:i+1]
            if not any(scanner.sequence(rows,s)[1] for s in ('LONG','SHORT')):
                continue
            t = m[i]['t']+STEP
            a,b = bisect_right(ht,t),bisect_right(ft,t)
            hours = h[a-408:a]
            sig = scanner.confirmed_signal(rows,hours,f[b-270:b])
            if sig:
                events.append((t,i,sig,retest_follow_through(rows,sig['side'])))
    results = {}
    for name,n in [('base',16),('follow',16),('day',96),('extension',16)]:
        busy = 0
        closed = []
        skips = Counter()
        for t,i,sig,follow in events:
            limit = CUT if t<=CUT else END
            if name=='extension' and extension_atr(m[i-1247:i+1],sig['side'])>1:
                skips['extended']+=1
                continue
            if name=='follow' and not follow:
                skips['no_follow']+=1
                continue
            if t+n*STEP>limit:
                skips['boundary']+=1
                continue
            if t<busy:
                skips['overlap']+=1
                continue
            future = m[i+1:i+1+n]
            fill = settle(sig,future,{r['t']:0 for r in future},horizon=n)
            if not fill:
                skips['drift']+=1
                continue
            busy = fill['exit_ms']
            a = bisect_right(ht,t)
            trade = describe(sym,m[i-1247:i+1],h[a-408:a],sig,future,fill)
            if name == 'base':
                # Matched extension only, without occupying slots in the original run.
                trade['matched_day'] = 'boundary'
                if t+96*STEP<=limit:
                    day = m[i+1:i+97]
                    alt = settle(sig,day,{r['t']:0 for r in day},horizon=96)
                    trade['matched_day'] = alt['reason']
                    trade['matched_day_r'] = alt['net_r']
            trade['period'] = 'early' if t<=CUT else 'late'
            closed.append(trade)
        results[name] = dict(trades=closed,skips=skips)
    return dict(symbol=sym,events=len(events),**results)


def metrics(rows):
    by_time = Counter()
    for r in rows:
        by_time[r['exit_ms']] += r['net_r']
    equity = peak = dd = 0
    for t in sorted(by_time):
        equity += by_time[t]
        peak = max(peak,equity)
        dd = max(dd,100*(peak-equity)/(100+peak))
    gains = sum(max(0,r['net_r']) for r in rows)
    losses = sum(max(0,-r['net_r']) for r in rows)
    n = len(rows)
    return dict(closes=n,wins=sum(r['net_r']>0 for r in rows),
                pf=gains/losses if losses else None,expectancy_r=equity/n if n else None,
                dd_pct=dd,net_pct=equity,
                **{k:sum(r[k] for r in rows) for k in ('gross_r','fees_r','slippage_r')})


if __name__ == '__main__':
    with ProcessPoolExecutor(4) as pool:
        for result in pool.map(run,sys.argv[1:]):
            print(json.dumps(result),flush=True)
