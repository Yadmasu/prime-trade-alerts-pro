"""Run in isolated checkout with historical JSON data. No live clients."""
from pathlib import Path
from unittest.mock import patch
import json, sys
import scanner, stages, costs
from entry_rules import sequence,complete_frames

STEP=900000
END=1798761600000
CUT=END-11*86400000
START=END-33*86400000

def aggregate(rows,n):
    result=[]
    for i,b in enumerate(rows):
        if b['t']%(STEP*n) or i+n>len(rows):continue
        a=rows[i:i+n]
        result.append(dict(t=b['t'],o=b['o'],c=a[-1]['c'],h=max(r['h'] for r in a),
                           l=min(r['l'] for r in a),v=sum(r['v'] for r in a)))
    return result

def replay(path,baseline=False):
    coin=path.stem
    raw=json.loads(path.read_text())
    assert all(r['s']==coin and r['i']=='15m' and r['T']==r['t']+STEP-1 for r in raw)
    rows=[dict(t=r['t'],**{k:float(r[k]) for k in 'ohlcv'}) for r in raw]
    h,f=aggregate(rows,4),aggregate(rows,16)
    assert complete_frames(rows,h,f,END)
    rates={int(t):v for t,v in json.loads(path.with_suffix('.rates').read_text()).items()}
    assert all(t in rates for t in range(START,END,3600000))
    values=[r['c'] for r in rows]
    spreads=[x-y for x,y in zip(scanner.ema(values,9),scanner.ema(values,21))]
    out=[]
    scanner.MIN_VOLUME_RATIO=1.5 if baseline else 1.
    for i in range(len(rows)-33*96,len(rows)):
        now=rows[i]['t']
        limit=CUT if now<CUT else END
        if now+16*STEP>limit:continue
        # Full four-hour exit window on each side of the split.
        m=rows[i-1248:i]
        cross=spreads[i-2]*spreads[i-1]<=0 or min(abs(spreads[i-1]),abs(spreads[i-2]))<1e-12*values[i-1]
        candidate=scanner.volume_ratio(m)>=scanner.MIN_VOLUME_RATIO and any(sequence(m,s)[1] for s in ('LONG','SHORT'))
        if not cross and not candidate:continue
        hours=h[:len(h)-(END-now+4*STEP-1)//(4*STEP)][-408:]
        four=f[:len(f)-(END-now+16*STEP-1)//(16*STEP)][-270:]
        assert hours[-1]['t']==now//3600000*3600000-3600000
        early=None
        if cross:
            early=stages.early(m,now) if baseline else stages.aligned_watch(m,hours,now)
        sig=None
        if candidate:
            with patch.object(scanner.time,'time',lambda:now/1000):
                sig=scanner.confirmed_signal(m,hours,four)
        if early or sig:
            event=dict(coin=coin,time=now,early=early)
            if sig:
                result=costs.settle(sig,rows[i:i+16],rates)
                event.update(signal=sig,result=result)
            out.append(event)
    return out

if __name__=='__main__':
    for arg in sys.argv[1:]:
        p=Path(arg)
        print(json.dumps(replay(p,not hasattr(stages,'aligned_watch')),allow_nan=False))
