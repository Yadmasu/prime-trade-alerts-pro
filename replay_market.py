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
import costs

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
    if not bars: raise ValueError('no closed bars')
    if bars[-1]['t']+step!=end//step*step: raise ValueError('stale')
    return bars

def replay_inputs(symbol,end,days):
    if type(days) is not int or days<=0 or type(end) is not int or end%900000:
        raise ValueError('invalid replay range')
    m,h,f=[load(symbol,x,t,end) for x,t in [('15m',900000),('1h',3600000),('4h',14400000)]]
    ht=[r['t']+3600000 for r in h]
    ft=[r['t']+14400000 for r in f]
    start=len(m)-days*96
    if start<13*96: raise ValueError('short history')
    # load() guarantees continuity. Coverage only increases after this close.
    first_close=m[start]['t']+900000
    if bisect_right(ht,first_close)<408 or bisect_right(ft,first_close)<270:
        raise ValueError('short trend history')
    return m,h,f,ht,ft,start

def evaluate(symbol,end,days=32):
    m,h,f,ht,ft,start=replay_inputs(symbol,end,days)
    results=[]
    rates=None
    counters=Counter()
    last_exit=-1
    with patch.object(s.time,'time',lambda:ts/1000):
        for i in range(start,len(m)):
            ts=m[i]['t']+900000
            if i<=last_exit:
                counters['position_open']+=1
                continue
            if not s.volume_ratio(m[i-20:i+1])>=s.MIN_VOLUME_RATIO:
                counters['low_volume']+=1
                continue
            hi,fi=bisect_right(ht,ts),bisect_right(ft,ts)
            a=s.confirmed_signal(m[i-1247:i+1],h[hi-408:hi],f[fi-270:fi],counters)
            if not a: continue
            if not s.valid_levels(a): raise ValueError('bad levels')
            if i+16>=len(m):
                counters['incomplete_exit_window']+=1
                continue
            if rates is None:
                rates={}
                for row in json.loads(Path(symbol+'-funding.json').read_text()):
                    t=int(row['time'])//3600000*3600000
                    if row['coin']!=symbol or t in rates or int(row['time'])-t>=60000:
                        raise ValueError('invalid funding metadata')
                    rates[t]=float(row['fundingRate'])
            trade=costs.settle(a,m[i+1:i+17],rates)
            if not trade:
                counters['drift']+=1
                continue
            results.append(dict(symbol=symbol,ts=ts,side=a['side'],**trade))
            last_exit=i+trade['bars']
    decisions=sum(counters.values())+len(results)
    if decisions!=days*96: raise RuntimeError('unaccounted decisions')
    return dict(symbol=symbol,decisions=decisions,counts=counters,trades=results,performance=costs.stats(results))
if __name__=='__main__':
    print(json.dumps(evaluate(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else 32)))
