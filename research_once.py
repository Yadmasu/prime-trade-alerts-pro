"""Read-only Hyperliquid replay. No credentials or order methods."""
import time,urllib.request,json,datetime,collections
from unittest.mock import patch
import scanner as s, old_rules, stages
def fetch(coin,interval,days,end):
    req=dict(coin=coin,interval=interval,startTime=end-days*86400000,endTime=end-1)
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request('https://api.hyperliquid.xyz/info',json.dumps(dict(type='candleSnapshot',req=req)).encode(),{'Content-Type':'application/json'}),timeout=20) as r:
                return sorted([dict(t=x['t'],**{k:float(x[k]) for k in 'ohlcv'}) for x in json.load(r) if x['T']<end],key=lambda r:r['t'])
        except Exception:
            if i==3: raise
            time.sleep(3)
def replay(coin):
    end=int(time.time()//900)*900000
    m,h,f=[fetch(coin,k,n,end) for k,n in [('15m',49),('1h',55),('4h',85)]]
    assert m[-1]['t']==end-900000
    counts=collections.Counter()
    seen=set()
    original=s.sequence
    for i in range(len(m)-35*96,len(m)):
        now=m[i]['t']+900000
        a=m[i-1247:i+1]
        check=coin=='BTC' and 1798693200000<=now<1798779600000 and (a[-1]['l']<=51122<=a[-1]['h'] or i+1<len(m) and m[i+1]['l']<=51122<=m[i+1]['h'])
        early=stages.early(a,now)
        if early: counts['watch '+early]+=1
        vr=s.volume_ratio(a)
        if not check and vr<1.5: continue
        b=[x for x in h if x['t']+3600000<=now][-408:]
        c=[x for x in f if x['t']+14400000<=now][-270:]
        for name,seq in [('old',old_rules.sequence),('new',original)]:
            diag=collections.Counter()
            with patch.object(s,'sequence',seq),patch.object(time,'time',return_value=now/1000):
                sig=s.confirmed_signal(a,b,c,diag)
            if coin=='BTC' and now==1798709400000:
                assert early=='SHORT' and vr>=1.5 and not seq(a,'SHORT')[1]
                assert sig is None and diag['trend_alignment']==1
                print('BTC regression 04:30 ET passed',name)
            if check:
                print('BTC51122',datetime.datetime.fromtimestamp(now/1000,datetime.timezone.utc).isoformat(),name,'close',a[-1]['c'],'vr',round(vr,4),'short',seq(a,'SHORT'),'ema9-21',[round(s.ema([r['c'] for r in z],9)[-1]-s.ema([r['c'] for r in z],21)[-1],3) for z in (a,b,c)],dict(diag),early,flush=True)
            if not sig: continue
            assert sig['quality']>=8 and s.valid_levels(sig)
            key=(name,sig['side'],sig['breakout'])
            if key in seen:continue
            seen.add(key)
            tag=name+(' holdout ' if i>=len(m)-672 else ' train ')+sig['side']
            counts[tag]+=1
            d=1 if sig['side']=='LONG' else -1
            for bar in m[i+1:i+97]:
                adverse,favorable=(bar['l'],bar['h']) if d==1 else (bar['h'],bar['l'])
                if d*(adverse-sig['stop'])<=0:
                    counts[tag+' stop']+=1
                    break
                if d*(favorable-sig['tp1'])>=0:
                    counts[tag+' TP1']+=1
                    break
    print('REPLAY',coin,len(m),end,dict(counts),flush=True)
if __name__=='__main__':
    for coin in ['BTC','ETH','SOL','HYPE','SUI','XRP','DOGE','AVAX','LINK','BNB','LTC','ADA']:
        replay(coin)
