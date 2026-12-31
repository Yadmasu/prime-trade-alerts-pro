"""Offline only. Evaluate frozen target_replay outputs in a raw snapshot directory.
Run PYTHONPATH=.. python ../structural_exits.py ../events.jsonl
Input funding: SYMBOLfund*.json or fees/SYMBOL<timestamp>.json.
"""
import json,sys,math
from collections import defaultdict
from pathlib import Path
from bisect import bisect_right
import scanner
from entry_rules import covers_costs, valid_levels
from target_replay import START, END, CUT, STEP, extension_atr
from replay_market import replay_inputs
from costs import stats, settle

HOUR=3600000
POLICIES=('tp1','partial','swing_partial','timing_only','timed_swing_partial')

def fill(s, bars, rates, weights, bps=5):
    """Next open, adverse gap stops, stop first on ambiguous bars, no profit on gaps above target."""
    d={'LONG':1,'SHORT':-1}[s['side']]
    entry=bars[0]['o']
    stop=s['stop']
    risk=d*(entry-stop)
    if risk<=0 or abs(entry-s['entry'])>s['max_drift'] or not covers_costs(entry,s['tp1'],s['side']):
        return None
    if len(bars)!=16 or abs(sum(weights)-1)>1e-10 or min(weights)<0:
        raise ValueError('window or allocation')
    live=1.
    proceeds=funding=0.
    target=0
    for i,b in enumerate(bars):
        if b['t']!=s['confirmed_at']+i*STEP:
            raise ValueError('future bar gap')
        if i and b['t']%HOUR==0:
            rate=rates[b['t']]
            if not math.isfinite(rate):raise ValueError('funding')
            funding+=live*d*b['o']*rate
        if d*(b['l' if d==1 else 'h']-stop)<=0:
            proceeds+=live*d*min(d*b['o'],d*stop)
            break
        while target<3 and d*(b['h' if d==1 else 'l']-s['tp'+str(target+1)])>=0:
            proceeds+=weights[target]*s['tp'+str(target+1)]
            target+=1
            live=sum(weights[target:])
        if not live:break
        if i==15:proceeds+=live*b['c']
    fee=slip=(entry+proceeds)*bps/10000
    gross=d*(proceeds-entry)
    return dict(exit_ms=b['t']+STEP,net_r=(gross-fee-slip-funding)/risk,gross_r=gross/risk,
                funding_r=funding/risk,fees_r=fee/risk,slippage_r=slip/risk,side=s['side'])

def revise(signal,rows,hours,timed):
    """Keep all structural zones. Protect the last six closed hours plus a quarter ATR."""
    d=1 if signal['side']=='LONG' else -1
    entry=signal['entry']
    edge=min(d*b['l' if d==1 else 'h'] for b in hours[-6:])
    atr=scanner.atr(hours)
    risk=max(atr,d*entry-edge+.25*atr)
    zones=[dict(z,rr=d*(z['price']-entry)/risk) for z in signal['zones']]
    s=dict(signal,stop=entry-d*risk,zones=zones)
    if not valid_levels(s):return None
    if timed:
        if not 0<extension_atr(rows,signal['side'])<=1:return None
        reward=sum(w*(d*(z['price']-entry)-.001*(entry+z['price'])) for w,z in zip((.5,.3,.2),zones))
        if reward < risk+.001*(entry+s['stop']):return None
    return s

def summary(rows):
    result=stats(rows)
    result.update(gains_r=sum(max(r["net_r"],0) for r in rows), loss_r=-sum(min(r["net_r"],0) for r in rows))
    loss=-sum(min(r['net_r'],0) for r in rows)
    result.update(profit_factor=sum(max(r['net_r'],0) for r in rows)/loss if loss else None,
                  long=sum(r['side']=='LONG' for r in rows),short=sum(r['side']=='SHORT' for r in rows),
                  doubled_cost_net_r=sum(r['net_r']-r['fees_r']-r['slippage_r'] for r in rows))
    return result

def simulate(groups):
    results=defaultdict(list)
    seen=set()
    for group in groups:
        sym=group['symbol']
        assert sym not in seen and 'error' not in group
        seen.add(sym)
        if not group['events']:continue
        rates={}
        for path in [*Path('.').glob(sym+'fund*.json'),*Path('fees').glob(sym+'*.json')]:
            for row in json.loads(path.read_text()):
                if row['coin']!=sym:continue
                hour=row['time']//HOUR*HOUR
                rate=float(row['fundingRate'])
                assert rates.setdefault(hour,rate)==rate
        bars,h,f,ht,ft,_=replay_inputs(sym,END,38)
        busy=defaultdict(int)
        for symbol,t,signal in group['events']:
            assert symbol==sym and signal['quality']>=8 and valid_levels(signal) and t==signal['confirmed_at']
            limit=CUT if t<CUT else END
            if not START<t or t+16*STEP>limit:continue
            i=(t-bars[0]['t'])//STEP
            k=bisect_right(ht,t)
            rows=bars[i-1248:i]
            hours=h[k-408:k]
            future=bars[i:i+16]
            for name in POLICIES:
                if t<busy[name]:continue
                if name=='timing_only' and not 0<extension_atr(rows,signal['side'])<=1:continue
                s=revise(signal,rows,hours,name.startswith('timed')) if 'swing' in name else signal
                if not s:continue
                trade=fill(s,future,rates,(1,0,0) if name in ('tp1','timing_only') else (.5,.3,.2))
                if not trade:continue
                if name=='tp1':
                    old=settle(s,future,rates)
                    assert old['exit_ms']==trade['exit_ms'] and abs(old['net_r']-trade['net_r'])<1e-9
                busy[name]=trade['exit_ms']
                results[name,limit].append(trade)
    return dict(markets=len(seen),splits={name:[summary(results[name,t]) for t in (CUT,END)] for name in POLICIES})

if __name__=='__main__':
    print(json.dumps(simulate(map(json.loads,Path(sys.argv[1]).read_text().splitlines())),indent=2))
