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

END=1798848000000
def audit(coin):
    m,h,f=[fetch(coin,k,n,END) for k,n in [('15m',14),('1h',18),('4h',46)]]
    gates=collections.Counter()
    details=[]
    for now in range(END-40*900000,END,900000):
        a,b,c=([x for x in rows if x['t']+step<=now][-size:] for rows,step,size in [(m,900000,1248),(h,3600000,408),(f,14400000,270)])
        stamp=time.strftime('%H%M',time.gmtime(now/1000))
        if not complete_frames(a,b,c,now) or min(len(a),len(b),len(c))<110:
            gates['gap']+=1
            continue
        vr=volume_ratio(a)
        diag=collections.Counter()
        with patch.object(time,'time',return_value=now/1000+10):
            if vr<1.5: reason='volume'
            elif not any(sequence(a,d)[1] for d in ('LONG','SHORT')): reason='sequence'
            else:
                sig=s.confirmed_signal(a,b,c,diag)
                reason='passed' if sig else next(iter(diag))
                if reason in ('passed','stop_outside_limit'):
                    side='LONG' if structure_ok(b,'LONG') else 'SHORT'
                    d=1 if side=='LONG' else -1
                    e=a[-1]['c']
                    swing=min(d*r['l' if d==1 else 'h'] for r in b[-6:])
                    risk=max(d*e-swing+.1*atr(b),1.5*atr(b),.015*e)
                    alt=collections.Counter()
                    with patch.object(s,'stop_for',return_value=e-d*risk):
                        test=s.confirmed_signal(a,b,c,alt)
                    details.append([stamp,side,round(vr,3),round(100*risk/e,4),reason,test['quality'] if test else dict(alt)])
            gates[reason]+=1
    print('AUDIT',coin,json.dumps([dict(gates),details],separators=(',',':')),flush=True)
if __name__=='__main__':
    assert s.MIN_VOLUME_RATIO==1.5
    for coin in 'PENGU TURBO BTC ETH SOL xyz:NVDA xyz:AMD xyz:EWY xyz:AMZN xyz:SOXS io:SNDK xyz:XYZ100 xyz:KORU xyz:IREN xyz:SOXL xyz:NBIS xyz:SNDK xyz:MU io:GPRO BNB POPCAT DOGE CASHCAT STRK PUMP ZEC XRP LINK ICP AERO ARB ETHFI MINA VVV PAXG TRUMP LTC kPEPE ALGO LIT INJ XMR ZRO BANANA MON TAO XPL DASH ONDO HYPE'.split():
        try: audit(coin)
        except Exception as exc: print('FAILED',coin,repr(exc)[:120],flush=True)
    print('FINISHED AUDIT')

def weighted(rows15: list[dict], rows1h: list[dict], rows4h: list[dict], diagnostics=None) -> dict | None:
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
                    rows1h[-1]["c"] > ema9_1h[-1] > ema21_1h[-1])
    short_aligned = (ema9_15[-1] < ema21_15[-1] and
                     rows1h[-1]["c"] < ema9_1h[-1] < ema21_1h[-1])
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
    aligned4 = True
    for bars, fast, slow, step in ((rows1h,ema9_1h,ema21_1h,3600000),
                                   (rows4h,ema9_4h,ema21_4h,14400000)):
        k = -1
        while k >= -len(bars) and bars[k]["t"] + step > cutoff:
            k -= 1
        if k < -len(bars) or not all(direction*r["c"] > direction*x > direction*y
                                     for r,x,y in zip(bars[k:],fast[k:],slow[k:])):
            if step==3600000: return reject("trend_at_break")
            aligned4=False
    if not held:
        return reject("no_held_retest")
    average_range = atr(rows15)
    vr = volume_ratio(rows15)
    if not (math.isfinite(average_range) and average_range > 0 and math.isfinite(vr) and vr >= 1.2):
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
    stop = stop_for(rows1h,side,entry,atr(rows1h))
    if stop is None:
        return reject("stop_outside_limit" if structure_ok(rows1h,side) else "hourly_structure")
    risk = abs(entry - stop)
    if not clear_path(rows1h,side,entry,entry+direction*2*risk):
        return reject("opposing_daily_extreme")
    # Five mandatory setup points plus independent strength confirmations.
    quality = (4 + int(aligned4) + 2*int(direction*(entry-anchored_vwap)>0)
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
        "tp1": entry + direction * 2 * risk,
        "tp2": entry + direction * 3 * risk,
        "tp3": entry + direction * 4 * risk,
        "volume": vr,
        "orh": orh, "orl": orl, "anchored_vwap": anchored_vwap,
        "max_drift": min(entry * .005, average_range * .35),
    }



END=1798844400000 # 2027-01-01 23 UTC
DAY=86400000
s.MIN_VOLUME_RATIO=1.2
def replay(coin):
    m,h,f=[fetch(coin,k,n,END) for k,n in [('15m',49),('1h',55),('4h',85)]]
    for rows,step,size in [(m,900000,48*96),(h,3600000,52*24),(f,14400000,80*6)]:
        assert len(rows)>=size and rows[-1]['t']==END//step*step-step,(step,len(rows),rows[-1]['t'])
        assert all(y['t']-x['t']==step for x,y in zip(rows,rows[1:]))
    hh=[x['t']+3600000 for x in h]
    ff=[x['t']+14400000 for x in f]
    seen=set()
    out=[]
    for i in range(len(m)-35*96,len(m)-96):
        now=m[i]['t']+900000
        if END-8*DAY<now<=END-7*DAY: continue
        a=m[i-1247:i+1]
        vr=s.volume_ratio(a)
        if vr<1.2 or not any(sequence(a,d)[1] for d in ('LONG','SHORT')): continue
        j,k=bisect.bisect(hh,now),bisect.bisect(ff,now)
        args=a,h[j-408:j],f[k-270:k]
        with patch.object(time,'time',return_value=now/1000):
            strict=s.confirmed_signal(*args)
            soft=weighted(*args)
        if strict: assert strict==soft
        for mode,sig in [('base',strict if vr>=1.5 else None),('volume',strict),('4h',soft if vr>=1.5 else None),('both',soft)]:
            if not sig: continue
            assert sig['quality']>=8 and s.valid_levels(sig)
            key=mode,sig['side'],sig['breakout']
            if key in seen: continue
            seen.add(key)
            d=1 if sig['side']=='LONG' else -1
            e=m[i+1]['o']
            if abs(e-sig['entry'])>sig['max_drift']: continue
            sl,tp=sig['stop'],sig['tp1']
            if not d*(tp-e)>0 or not d*(e-sl)>0: continue
            for bar in m[i+1:i+97]:
                x=bar['c']
                if d*(bar['l' if d==1 else 'h']-sl)<=0:
                    x=d*min(d*sl,d*bar['o'])
                    break
                if d*(bar['h' if d==1 else 'l']-tp)>=0:
                    x=tp
                    break
            r=(d*(x-e)-.0007*(e+x))/abs(e-sl)
            out.append((mode,now>END-7*DAY,bar['t'],coin,d,r))
    return out
def report(rows):
    for mode in ['base','volume','4h','both']:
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
    rows=[]
    for coin in 'BTC ETH SOL HYPE SUI BNB XRP DOGE LINK AVAX LTC ADA AAVE NEAR ONDO BCH DOT UNI TRX TON'.split():
        try:
            group=replay(coin)
            print('DONE',coin,len(group))
            rows.extend(group)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            print('FAILED',coin,str(exc)[:100])
    report(rows)
