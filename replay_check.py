"""Public market data only. No order or notification calls."""
import asyncio, time
import aiohttp
import scanner as s
from collections import Counter
from unittest.mock import patch
async def main():
    async with aiohttp.ClientSession(trust_env=True) as client:
        markets=await s.discover_markets(client)
        markets={m.coin for m in markets if m.notional>=s.MIN_24H_NOTIONAL}
        print('Eligible',len(markets),sorted(markets.intersection(['BTC','ETH','SOL','xyz:ANT','xyz:GOLD','xyz:SP500','xyz:XYZ100','xyz:NVDA','xyz:TSLA','xyz:CL','xyz:SILVER','HYPE'])))
        for coin in ['BTC','ETH','SOL']:
            bars=[]
            now=int(time.time()*1000)
            for interval,days,step in [('15m',13,900000),('1h',17,3600000),('4h',45,14400000)]:
                raw=await s.post(client,dict(type='candleSnapshot',req=dict(coin=coin,interval=interval,startTime=now-days*86400000,endTime=now)))
                data=[{k:float(r[k]) if k!='t' else int(r[k]) for k in ('t','o','h','l','c','v')} for r in raw if int(r['t'])+step<=now]
                assert all(b['t']-a['t']==step for a,b in zip(data,data[1:])),coin
                bars.append(data)
            m,h,f=bars
            counts=Counter()
            for i in range(len(m)-672,len(m)):
                ts=m[i]['t']+900000
                with patch.object(s.time,'time',return_value=ts/1000):
                    sig=s.confirmed_signal(m[:i+1],[x for x in h if x['t']+3600000<=ts],[x for x in f if x['t']+14400000<=ts],counts)
                if sig:
                    assert s.valid_levels(sig)
                    counts[sig['side']]+=1
            print(coin,counts)
asyncio.run(main())
