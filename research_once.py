"""Read-only Hyperliquid replay. No credentials or order methods."""
import time,urllib.request,json,datetime,collections
from unittest.mock import patch
import scanner as s
from scanner import ema, opening_range_and_vwap, sequence, atr, volume_ratio, DELIVERY_WINDOW, complete_frames, stop_for, structure_ok, clear_path
import math,bisect
def fetch(coin,interval,days,end):
    req=dict(coin=coin,interval=interval,startTime=end-days*86400000,endTime=end-1)
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request('https://api.hyperliquid.xyz/info',json.dumps(dict(type='candleSnapshot',req=req)).encode(),{'Content-Type':'application/json'}),timeout=20) as r:
                return sorted([dict(t=x['t'],**{k:float(x[k]) for k in 'ohlcv'}) for x in json.load(r) if x['T']<end],key=lambda r:r['t'])
        except Exception:
            if i==3: raise
            time.sleep(3)


# Closed 1h pivots confirmed by two candles on each side. No extrapolated targets.
FEE=.0007
def levels(hours,d,e):
    buf=.1*atr(hours)
    def pivots(sign):
        field='h' if sign==1 else 'l'
        p=[sign*r[field] for r in hours]
        for i in range(len(p)-3,1,-1):
            if p[i]>max(p[i-2:i]) and p[i]>=max(p[i+1:]) and p[i]>sign*e:
                yield sign*p[i]
    swing=next(pivots(-d),None)
    stop=None if swing is None else swing-d*buf
    if stop is not None and (stop<=0 or d*(e-stop)<=0): stop=None
    # Include the 24-hour obstacle itself as a target. Do not skip nearby resistance/support.
    barrier=d*max(d*r['h' if d==1 else 'l'] for r in hours[-24:])
    raw=list(pivots(d))
    if d*(barrier-e)>0: raw.append(barrier)
    targets=[]
    for x in sorted(raw,key=lambda p:d*p):
        if not targets or d*(x-targets[-1])>buf: targets.append(x)
    return stop,targets[:3]

def structural(rows15: list[dict], rows1h: list[dict], rows4h: list[dict], diagnostics=None) -> dict | None:
    def reject(reason):
        if diagnostics is not None:
            diagnostics[reason] += 1
        return None
    if len(rows15) < 110 or len(rows1h) < 95 or len(rows4h) < 95:
        return reject('insufficient_history')
    close15 = [row["c"] for row in rows15]
    close1h = [row["c"] for row in rows1h]
    ema9_15, ema21_15 = ema(close15, 9), ema(close15, 21)
    ema9_1h, ema21_1h = ema(close1h, 9), ema(close1h, 21)
    close4h = [row["c"] for row in rows4h]
    ema9_4h, ema21_4h = ema(close4h, 9), ema(close4h, 21)
    last = rows15[-1]
    opening = opening_range_and_vwap(rows15)
    if opening is None:
        return reject('session_opening_range_unavailable')
    orh, orl, anchored_vwap = opening
    long_aligned = (ema9_15[-1] > ema21_15[-1] and
                    rows1h[-1]["c"] > ema9_1h[-1] > ema21_1h[-1] and
                    rows4h[-1]["c"] > ema9_4h[-1] > ema21_4h[-1])
    short_aligned = (ema9_15[-1] < ema21_15[-1] and
                     rows1h[-1]["c"] < ema9_1h[-1] < ema21_1h[-1] and
                     rows4h[-1]["c"] < ema9_4h[-1] < ema21_4h[-1])
    if not (long_aligned or short_aligned):
        return reject("trend_alignment")
    side = "LONG" if long_aligned else "SHORT"
    direction = 1 if long_aligned else -1
    j, held = sequence(rows15, side)
    if j is None:
        return reject("structure_break")
    if any(direction*(fast-slow) <= 0 for fast,slow in zip(ema9_15[j:],ema21_15[j:])):
        return reject("EMA_alignment")
    # At breakout only the higher bars already closed at that time were knowable.
    cutoff = rows15[j]["t"] + 900_000
    for bars, fast, slow, step in ((rows1h,ema9_1h,ema21_1h,3600000),
                                   (rows4h,ema9_4h,ema21_4h,14400000)):
        k = -1
        while k >= -len(bars) and bars[k]["t"] + step > cutoff:
            k -= 1
        if k < -len(bars) or not all(direction*r["c"] > direction*x > direction*y
                                     for r,x,y in zip(bars[k:],fast[k:],slow[k:])):
            return reject("trend_at_break")
    if not held:
        return reject("no_held_retest")
    average_range = atr(rows15)
    vr = volume_ratio(rows15)
    if not (math.isfinite(average_range) and average_range > 0 and math.isfinite(vr) and vr >= s.MIN_VOLUME_RATIO):
        return reject("volume_or_ATR")
    age = time.time()*1000 - last["t"] - 900_000
    if not 0 <= age < DELIVERY_WINDOW * 1000:
        return reject("stale_candle")
    body = direction*(last["c"]-last["o"])
    if body <= 0 or direction*(last["c"]-ema9_15[-1]) <= 0:
        return reject("directional_close")
    if not complete_frames(rows15,rows1h,rows4h,time.time()*1000):
        return reject("unclosed_or_gapped_history")
    entry = last["c"]
    if not structure_ok(rows1h,side): return reject("hourly_structure")
    stop,targets = levels(rows1h,direction,entry)
    if stop is None: return reject("no_stop")
    if len(targets)<3: return reject("missing_targets")
    if direction*(targets[0]-entry)<=FEE*(entry+targets[0]): return reject("cost")
    # Five mandatory setup points plus independent strength confirmations.
    quality = (5 + 2*int(direction*(entry-anchored_vwap)>0)
               + int(direction*(entry-(orh if long_aligned else orl))>0)
               + int(body >= .2*average_range) + int(vr >= 2))
    if quality < 8:
        return reject("quality")

    return {
        "quality": quality, "breakout": rows15[j]["t"],
        "confirmed_at": last["t"]+900000,
        "expires_at": last["t"]+900000+1000*DELIVERY_WINDOW,
        "status": "Active",
        "side": side,
        "candle": last["t"],
        "entry": entry,
        "stop": stop,
        "tp1": targets[0],
        "tp2": targets[1],
        "tp3": targets[2],
        "volume": vr,
        "orh": orh, "orl": orl, "anchored_vwap": anchored_vwap,
        "max_drift": min(entry * .005, average_range * .35),
    }


END=1798844400000 # 2027-01-01 23 UTC
DAY=86400000

def outcome(bars,d,e,sl,targets):
    remain=1.
    pnl=0.
    for bar in bars:
        if d*(bar['l' if d==1 else 'h']-sl)<=0:
            x=d*min(d*sl,d*bar['o'])
            break
        for tp,w in list(targets):
            if d*(bar['h' if d==1 else 'l']-tp)<0: break
            pnl+=w*(d*(tp-e)-FEE*(e+tp))
            remain-=w
            targets.pop(0)
        if not targets: return bar['t'],pnl/abs(e-sl)
        x=bar['c']
    return bar['t'],(pnl+remain*(d*(x-e)-FEE*(e+x)))/abs(e-sl)
def replay(coin):
    m,h,f=[fetch(coin,k,n,END) for k,n in [('15m',49),('1h',55),('4h',85)]]
    for rows,step,size in [(m,900000,48*96),(h,3600000,52*24),(f,14400000,80*6)]:
        assert len(rows)>=size and rows[-1]['t']==END//step*step-step,(step,len(rows),rows[-1]['t'])
        assert all(y['t']-x['t']==step for x,y in zip(rows,rows[1:]))
    hh=[x['t']+3600000 for x in h]
    ff=[x['t']+14400000 for x in f]
    seen=set()
    out=[]
    for i in range(len(m)-35*96,len(m)):
        now=m[i]['t']+900000
        if END-8*DAY<now<=END-7*DAY: continue
        a=m[i-1247:i+1]
        vr=s.volume_ratio(a)
        if vr<1.5 or not any(sequence(a,d)[1] for d in ('LONG','SHORT')): continue
        j,k=bisect.bisect(hh,now),bisect.bisect(ff,now)
        args=a,h[j-408:j],f[k-270:k]

        gates=collections.Counter()
        with patch.object(time,'time',return_value=now/1000):
            base=s.confirmed_signal(*args)
            alt=structural(*args,gates)
        if now>=END-9*3600000 and coin in ('PENGU','TURBO','kPEPE','BANANA','BTC','ETH','SOL'):
            print("CASE",coin,now,dict(gates),[alt[x] for x in ['side','entry','stop','tp1','tp2','tp3','quality']] if alt else None)
        if i>=len(m)-96: continue
        for mode,sig in [('base',base),('struct',alt),('split',alt),('net1R',alt)]:
            if not sig: continue
            assert sig['quality']>=8
            if mode=='base': assert s.valid_levels(sig)
            key=mode,sig['side'],sig['breakout']
            if key in seen: continue
            d=1 if sig['side']=='LONG' else -1
            e=m[i+1]['o']
            if abs(e-sig['entry'])>sig['max_drift']: continue
            sl,tp=sig['stop'],sig['tp1']
            if d*(tp-e)<=FEE*(tp+e) or d*(e-sl)<=0: continue
            if mode=='net1R' and d*(tp-e)-FEE*(tp+e)<abs(e-sl)+FEE*(e+sl): continue
            seen.add(key)
            assert d*(sig['tp3']-sig['tp2'])>0 and d*(sig['tp2']-tp)>0
            plan=[(tp,.5),(sig['tp2'],.3),(sig['tp3'],.2)] if mode=='split' else [(tp,1.)]
            t,r=outcome(m[i+1:i+97],d,e,sl,plan)
            out.append((mode,now>END-7*DAY,t,coin,d,r))
    return out
def report(rows):
    for mode in ['base','struct','split','net1R']:
        for test in [False,True]:
            vals=[(d,r) for a,b,t,c,d,r in sorted(rows) if a==mode and b==test]
            pos=neg=eq=peak=dd=0
            for d,r in vals:
                pos+=max(r,0)
                neg+=max(-r,0)
                eq+=r
                peak=max(peak,eq)
                dd=max(dd,peak-eq)
            print('RESULT',mode,'test' if test else 'train',len(vals),sum(d==1 for d,r in vals),sum(r>0 for d,r in vals),round(pos/neg,3) if neg else None,round(dd,3),round(eq,3))
if __name__=='__main__':
    assert s.MIN_VOLUME_RATIO==1.5
    rows=[]
    for coin in 'PENGU TURBO kPEPE BANANA BTC ETH SOL HYPE SUI BNB XRP DOGE LINK AVAX LTC ADA AAVE NEAR ONDO BCH DOT UNI TRX'.split():
        try:
            group=replay(coin)
            print('DONE',coin,len(group))
            rows.extend(group)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            print('FAILED',coin,str(exc)[:100])
    print("ORIGINAL19")
    report([r for r in rows if r[3] not in ('PENGU','TURBO','kPEPE','BANANA')])
    print("ALL23")
    report(rows)
