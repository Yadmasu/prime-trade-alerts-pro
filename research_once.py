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
