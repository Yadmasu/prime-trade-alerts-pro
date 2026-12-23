"""Offline OHLCV research, no account access. One process per symbol.
Use raw Hyperliquid candleSnapshot arrays named SYMBOL15m.json, SYMBOL1h.json,
SYMBOL4h.json. Cutoff is a UTC quarter-hour in ms. Does not infer historical OI.
"""
import json, sys
from pathlib import Path
from bisect import bisect_right
from collections import Counter
from math import isfinite
from unittest.mock import patch
import scanner as s

def load(symbol, frame, step, end):
    raw=json.loads(Path(symbol+frame+'.json').read_text())
    bars=[]
    for r in raw:
        if r['t']+step>end: continue
        if r['s']!=symbol or r['i']!=frame or r['T']!=r['t']+step-1 or r['t']%step:
            raise ValueError('bad metadata')
        b={k:float(r[k]) for k in 'ohlcv'}
        b['t']=r['t']
        if not all(map(isfinite,b.values())) or not (0<b['l']<=min(b['o'],b['c'])<=max(b['o'],b['c'])<=b['h'] and b['v']>=0):
            raise ValueError('bad candle')
        if bars and bars[-1]['t']+step!=b['t']: raise ValueError('gap')
        bars.append(b)
    if bars[-1]['t']+step!=end//step*step: raise ValueError('stale')
    return bars

def evaluate(symbol,end):
    m,h,f=[load(symbol,x,t,end) for x,t in [('15m',900000),('1h',3600000),('4h',14400000)]]
    ht=[r['t']+3600000 for r in h]
    ft=[r['t']+14400000 for r in f]
    start=len(m)-32*96
    if start<13*96: raise ValueError('short history')
    results=[]
    counters=Counter()
    last_exit=-1
    with patch.object(s.time,'time',lambda:ts/1000):
        for i in range(start,len(m)):
            ts=m[i]['t']+900000
            if i<=last_exit: continue
            if s.volume_ratio(m[i-20:i+1])<1.5:
                counters['low_volume']+=1
                continue
            hi,fi=bisect_right(ht,ts),bisect_right(ft,ts)
            a=s.confirmed_signal(m[i-1247:i+1],h[hi-408:hi],f[fi-270:fi],counters)
            if not a: continue
            if not s.valid_levels(a): raise ValueError('bad levels')
            if i+16>=len(m):
                counters['incomplete_exit_window']+=1
                break
            d=1 if a['side']=='LONG' else -1
            entry=m[i+1]['o']
            risk=d*(entry-a['stop'])
            if abs(entry-a['entry'])>a['max_drift'] or not .015-1e-10<=risk/entry<=.03+1e-10:
                counters['drift']+=1
                continue
            for j in range(i+1,i+17):
                b=m[j]
                if d*(b['l' if d==1 else 'h']-a['stop'])<=0:
                    price=d*min(d*b['o'],d*a['stop'])
                    break
                if d*(b['h' if d==1 else 'l']-a['tp1'])>=0:
                    price=a['tp1']
                    break
                price=b['c']
            results.append(dict(symbol=symbol,ts=ts,exit_ms=b['t']+900000,side=a['side'],
                entry=entry,exit=price,net_r=(d*(price-entry)-entry*.002)/risk))
            last_exit=j
    return dict(symbol=symbol,counts=counters,trades=results)
if __name__=='__main__':
    print(json.dumps(evaluate(sys.argv[1],int(sys.argv[2]))))
