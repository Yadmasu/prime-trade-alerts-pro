"""Bounded research-only replay using public Hyperliquid candles and funding."""
import json, os, tempfile, time, urllib.request
from pathlib import Path
from target_replay import run, END
from tools.partial_holdout import replay
def read(body):
    for attempt in range(3):
        try:
            req=urllib.request.Request("https://api.hyperliquid.xyz/info",json.dumps(body).encode(),{"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=20) as response:
                return json.load(response)
        except Exception:
            if attempt==2: raise
            time.sleep(2**attempt)
def main():
    os.chdir(tempfile.mkdtemp())
    groups={v:[] for v in (1.0,1.2,1.5)}
    for coin in "BTC ETH SOL HYPE SUI NEAR XRP LINK DOGE AVAX BNB ADA LTC AAVE".split():
        try:
            for frame,days in (("15m",51),("1h",56),("4h",84)):
                rows=read(dict(type="candleSnapshot",req=dict(coin=coin,interval=frame,startTime=END-days*86400000,endTime=END-1)))
                Path(coin+frame+".json").write_text(json.dumps(rows))
            for suffix,days,until in (("fund.json",38,18),("fund2.json",18,0)):
                rows=read(dict(type="fundingHistory",coin=coin,startTime=END-days*86400000,endTime=END-until*86400000-1))
                Path(coin+suffix).write_text(json.dumps(rows))
            results={v:run(coin,volume=v) for v in groups}
            if any("error" in r for r in results.values()): raise ValueError(str(results))
            for v,r in results.items(): groups[v].append(r)
            print("COMPLETE",coin,flush=True)
        except Exception as exc:
            print("INCOMPLETE",coin,type(exc).__name__,str(exc)[:200],flush=True)
    for v,g in groups.items():
        for w in ((1,0,0),(.5,.3,.2),(.4,.3,.3),(.3,.3,.4)):
            print("RESULT",v,w,json.dumps(replay(g,w)),flush=True)
if __name__=="__main__": main()
