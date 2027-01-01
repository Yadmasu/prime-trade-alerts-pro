from pathlib import Path
from replay_engine import CUT
import json

def summarize(events,threshold,days):
    seen=set()
    early=longs=shorts=0
    trades=[]
    for event in events:
        s=event.get('signal')
        if not s or s['volume']<threshold:
            early+=int(bool(event['early']))
            continue
        key=(event['coin'],s['breakout'],s['side'])
        if key in seen or not event['result']:continue
        seen.add(key)
        longs+=s['side']=='LONG'
        shorts+=s['side']=='SHORT'
        trades.append((event['result']['exit_ms'],event['result']['net_r']))
    wins=sum(r>0 for _,r in trades)
    gain=sum(max(0,r) for _,r in trades)
    loss=sum(max(0,-r) for _,r in trades)
    net=peak=dd=0
    for t in sorted(set(t for t,r in trades)):
        net+=sum(r for end,r in trades if end==t)
        peak=max(peak,net)
        dd=max(dd,peak-net)
    n=len(trades)
    return dict(long=longs,short=shorts,signals=n,signals_day=n/days,win_pct=100*wins/n if n else None,
                pf=gain/loss if loss else None,expectancy_r=net/n if n else None,drawdown_r=dd,
                early=early,alerts_day=(early+n)/days)

if __name__=='__main__':
    coins=sorted(p.stem for p in Path('results').glob('*.old') if p.stat().st_size)
    print(len(coins),coins)
    for group,days in [(False,22),(True,11)]:
        for mode in ('old','new'):
            events=[e for c in coins for e in json.loads(Path(f'results/{c}.{mode}').read_text()) if (e['time']>=CUT)==group]
            for ratio in ([1.5] if mode=='old' else [1.,1.2,1.5]):
                print(group,mode,ratio,{k:round(v,4) if v!=None else v for k,v in summarize(events,ratio,days).items()})
