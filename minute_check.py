"""Compare the exact same V6 candidates at two fill resolutions.
Run with a directory of SYMBOL<confirmation_ms>.json 1m snapshots,
funding directory, and sample specs as in risk_replay.
"""
import json
import sys
from bisect import bisect_right
from contextlib import chdir
from pathlib import Path

from risk_events import frames
from risk_management import POLICIES, simulate, STEP
from risk_replay import funding


def minutes(path,symbol,t,quarters):
    data = json.loads(path.read_text())
    if len(data)!=240:
        raise ValueError('incomplete minutes')
    bars = []
    for i,x in enumerate(data):
        if x['s']!=symbol or x['t']!=t+i*60000 or x['i']!='1m' or x['T']!=x['t']+59999:
            raise ValueError('bad minute metadata')
        r = dict(t=x['t'],traded=x['n']>0 and float(x['v'])>0,**{k:float(x[k]) for k in 'ohlc'})
        if not 0<r['l']<=min(r['o'],r['c'])<=max(r['o'],r['c'])<=r['h']<float('inf'):
            raise ValueError('bad minute OHLC')
        bars.append(r)
    if not bars[0]['traded']:
        raise ValueError(f'{symbol} no first-minute fill')
    for j,q in enumerate(quarters):
        part=[r for r in bars[j*15:j*15+15] if r['traded']]
        if not part:
            raise ValueError(f'{symbol} missing traded quarter')
        if (part[0]['o'],max(b['h'] for b in part),min(b['l'] for b in part),part[-1]['c'])!=tuple(q[k] for k in 'ohlc'):
            raise ValueError((symbol,j,part[0]['o'],max(b['h'] for b in part),min(b['l'] for b in part),part[-1]['c'],tuple(q[k] for k in 'ohlc')))
    return bars


def compare_minutes(folder,rate_dir,specs):
    rates=funding(rate_dir)
    for spec in specs:
        name,candles,events=spec.split('=',2)
        for line in Path(events).read_text().splitlines():
            for coin,t,s in json.loads(line).get('events',[]):
                path = Path(folder)/f'{coin}{t}.json'
                if not path.exists():
                    continue
                with chdir(candles):
                    m,h,_,ht,_=frames(coin,False)
                i=(t-m[0]['t'])//STEP
                j=bisect_right(ht,t)
                quarters=m[i:i+16]
                try:
                    fine=minutes(path,coin,t,quarters)
                except ValueError as exc:
                    print(exc,file=sys.stderr)
                    continue
                for key,policy in POLICIES.items():
                    for interval,bars in [(15,quarters),(1,fine)]:
                        r=simulate(s,m[i-1248:i],h[j-408:j],bars,rates[coin],policy)
                        if r:
                            yield dict(sample=name,symbol=coin,t=t,side=s['side'],policy=key,
                                       interval=interval,**r)


if __name__=='__main__':
    for r in compare_minutes(sys.argv[1],sys.argv[2],sys.argv[3:]):
        print(json.dumps(r))
