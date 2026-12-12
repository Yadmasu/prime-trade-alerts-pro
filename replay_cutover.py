"""Offline replay. Supply JSON OHLCV column files, UTC seconds with exclusive end marker.
Put the candidate Whale repo, original PRIME scanner.py as baseline.py (92057be),
and original hyperliquid_scanner.py as whale_old.py (cff59bd) on PYTHONPATH.
Run from a private temp directory. sample.json and sample.png are replay output.
"""
import sys, json, time
from pathlib import Path
from collections import Counter
from unittest.mock import patch
import baseline, scanner, whale_old, hyperliquid_scanner as whale
D=900000
def aggregate(rows,n):
    out=[]
    for i in range(0,len(rows)-n+1,n):
        r=rows[i:i+n]
        out.append(dict(t=r[0]['t'],o=r[0]['o'],c=r[-1]['c'],h=max(b['h'] for b in r),
                        l=min(b['l'] for b in r),v=sum(b['v'] for b in r)))
    return out

def result(s,rows):
    for r in rows[:96]:
        if s['side']=='LONG':
            loss,win=r['l']<=s['stop'],r['h']>=s['tp1']
        else:
            loss,win=r['h']>=s['stop'],r['l']<=s['tp1']
        if loss: return 'stop'
        if win: return 'tp1'
    return 'open'

totals=Counter()
for filename in sys.argv[1:]:
    coin=Path(filename).stem
    d=json.load(open(filename))
    rows=[dict(t=t*1000,**{k:d[k][i] for k in 'ohlcv'}) for i,t in enumerate(d['t'][:-1])]
    assert rows[0]['t']%(16*D)==0 and all(r['t']==rows[0]['t']+i*D for i,r in enumerate(rows))
    hours=aggregate(rows,4)
    four=aggregate(rows,16)
    for i in range(16*120,len(rows)-95):
        totals['evaluated']+=1
        if rows[i-1]['v'] < 1.5*sum(r['v'] for r in rows[i-21:i-1])/20: continue
        a=rows[i-1248:i]
        b=hours[max(0,i//4-408):i//4]
        c=four[max(0,i//16-270):i//16]
        clock=rows[i]['t']/1000+1
        inputs={'15m':a[-180:],'1h':b[-180:],'4h':c[-120:]}
        with patch.object(time,'time',lambda:clock):
            whale_old.candles=lambda coin,k,*args:inputs[k]
            px=a[-1]['c']
            old=baseline.confirmed_signal(a,b,c)
            new=scanner.confirmed_signal(a,b,c)
            prev=whale_old.signal_for(coin,px)
            now=whale.signal_for(coin,px,*inputs.values())
            with patch.object(whale,'grade',lambda *args:10):
                expanded=whale.signal_for(coin,px,*inputs.values())
            for name,s in [('prime_old',old),('prime_new',new),('whale_old',prev),('whale_sessions',expanded),('whale_new',now)]:
                if s:
                    totals[name+'_'+result(s,rows[i:])]+=1
                    if name.endswith('new'):
                        print(name,coin,s['candle'],s['side'],s['quality'])
                        if name=='whale_new':
                            Path('sample.png').write_bytes(whale.chart_png(s).getvalue())
                        if name=='prime_new':
                            json.dump([dict(s,market=coin,anchor=scanner.session_anchor(s['candle']),live_price=px),a],open('sample.json','w'))
print(totals)
