"""Replay downloaded Hyperliquid candleSnapshot responses. No live quote assumptions."""
import json,sys,time
from pathlib import Path
from collections import Counter
from unittest.mock import patch
import scanner as s, progression as p, stages
Q=p.Q
def load(root,coin):
    def bars(i):
        data=json.loads((root/(coin+i)).read_text())
        assert all(x['s']==coin and x['i']==i for x in data)
        return [dict(t=x['t'],**{k:float(x[k]) for k in 'ohlcv'}) for x in data]
    return [bars(i) for i in ('15m','1h','4h')]
def frame(series,now):
    return [[x for x in rows if x['t']+step<=now][-n:] for rows,step,n in zip(series,[Q,4*Q,16*Q],[1248,408,270])]
def run(series,now,side):
    end=series[0][-1]['t']+Q
    gates=Counter()
    for t in range(now,min(now+p.LIFE,end+1),Q):
        m,h,f=frame(series,t)
        if m[-1]['t']!=t-Q:return 'gap',gates
        a,b=[s.ema([r['c'] for r in m],n) for n in (9,21)]
        if (1 if side=='LONG' else -1)*(a[-1]-b[-1])<=0:return 'reversed',gates
        with patch.object(time,'time',return_value=t/1000+1):
            signal=s.confirmed_signal(m,h,f,gates)
        if signal and signal['side']==side:return 'candidate',gates
    return ('expired' if end>=now+p.LIFE-Q else 'open'),gates
def main(root):
    total=Counter(); gates=Counter()
    for file in sorted(root.glob('*15m')):
        coin=file.name[:-3]
        if file.stat().st_size<1000 or len(json.loads(file.read_text()))<4700:continue
        series=load(root,coin)
        m=series[0]; prices=[x['c'] for x in m]
        a,b=[s.ema(prices,n) for n in (9,21)]
        prior=None
        for k in range(1248,len(m)-16):
            if (a[k]>b[k])==(a[k-1]>b[k-1]):continue
            now=m[k]['t']+Q
            bars,h,f=frame(series,now)
            side=stages.early(bars,now)
            if not side or not p.allow(h,now,side,prior):continue
            prior=dict(sent=now,candle=now-Q,side=side)
            result,reasons=run(series,now,side)
            total[side,result]+=1;gates.update(reasons)
        print(coin,total,gates,flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
