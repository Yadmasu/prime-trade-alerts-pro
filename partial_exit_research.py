"""Offline partial-exit research; never used by live scanner."""
import math

def settle_partial(signal, bars, rates, weights=(.5,.3,.2), fee_bps=5, slip_bps=5):
    if len(weights)!=3 or any(not math.isfinite(w) or w<0 for w in weights) or not math.isclose(sum(weights),1):
        raise ValueError("weights")
    if len(bars) not in (16,96) or any(not math.isfinite(v) or v<0 for v in (fee_bps,slip_bps)):
        raise ValueError("window or costs")
    d={"LONG":1,"SHORT":-1}[signal["side"]]
    entry=bars[0]["o"]
    stop=signal["stop"]
    risk=d*(entry-stop)
    targets=[signal[f"tp{i}"] for i in (1,2,3)]
    if not all(math.isfinite(x) and x>0 for x in [entry,stop,*targets]) or risk<=0 or abs(entry-signal["entry"])>signal["max_drift"] or not all(d*(b-a)>0 for a,b in zip([entry,*targets],targets)):
        return None
    remaining=1.
    funding=0.
    fills=[]
    hit=set()
    for i,b in enumerate(bars):
        if b["t"]!=bars[0]["t"]+900000*i:
            raise ValueError("gap")
        if i and b["t"]%3600000==0:
            rate=rates.get(b["t"])
            if rate is None or not math.isfinite(rate):
                raise ValueError("missing funding")
            funding+=remaining*d*b["o"]*rate
        if d*(b["l" if d==1 else "h"]-stop)<=0:
            fills.append((remaining,d*min(d*b["o"],d*stop),"SL"))
            remaining=0.
            break
        for j,(target,w) in enumerate(zip(targets,weights)):
            if j not in hit and d*(b["h" if d==1 else "l"]-target)>=0:
                hit.add(j)
                if w:
                    fills.append((w,target,f"TP{j+1}"))
                    remaining-=w
        if remaining<1e-10:
            remaining=0.
            break
    if remaining:
        fills.append((remaining,b["c"],"TIME"))
    exit_price=sum(w*p for w,p,_ in fills)
    gross=d*(exit_price-entry)
    fees=(entry+exit_price)*fee_bps/10000
    slip=(entry+exit_price)*slip_bps/10000
    return dict(entry=entry,exit=exit_price,fills=fills,bars=i+1,exit_ms=b["t"]+900000,gross_r=gross/risk,fees_r=fees/risk,slippage_r=slip/risk,funding_r=funding/risk,net_r=(gross-fees-slip-funding)/risk)
