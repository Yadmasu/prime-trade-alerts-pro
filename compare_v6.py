"""Run offline from the snapshot folder: python /path/to/compare_v6.py END_MS SYMBOL ...
Uses 38 days, chronological 26/12 split. Fixed 1% initial capital risk per
trade, one position per symbol. Realized equity only. No funding or OI proxy.
"""
import json, sys, subprocess, types
from collections import Counter, defaultdict
from pathlib import Path
from bisect import bisect_right
from unittest.mock import patch
import scanner, costs
from replay_market import replay_inputs

BASE = "0aedb63b8fa1e99b7d668980a3c85c15437f5d5b"
old = sys.modules["checkpoint"] = types.ModuleType("checkpoint")
exec(subprocess.check_output(["git","-C",str(Path(__file__).parent),"show",BASE+":scanner.py"]),old.__dict__)
old.MIN_VOLUME_RATIO = 1.5
counts = defaultdict(Counter)
trades = defaultdict(list)
events = []

def run(symbol, end):
    m,h,f,ht,ft,start = replay_inputs(symbol,end,38)
    split = len(m)-12*96
    busy = Counter()
    for i in range(start,len(m)):
        t = m[i]["t"]+900000
        period = "train" if i<split else "holdout"
        limit = split if i<split else len(m)
        a,b = bisect_right(ht,t),bisect_right(ft,t)
        bars = m[i-1247:i+1]
        vr = scanner.volume_ratio(bars)
        result = {}
        for name,threshold in (("original",1.5),("v6",1.),("v6",1.2),("v6",1.5)):
            key = f"{period}/{name}/{threshold}"
            c = counts[key]
            c["decisions"] += 1
            if not vr >= threshold:
                c["volume_prefilter"] += 1
                continue
            if name not in result:
                engine = old if name=="original" else scanner
                reasons = Counter()
                with patch.object(engine,"time",types.SimpleNamespace(time=lambda:t/1000)), patch.object(engine,"MIN_VOLUME_RATIO",threshold):
                    sig = engine.confirmed_signal(bars,h[a-408:a],f[b-270:b],reasons)
                result[name] = sig,reasons
            sig,reasons = result[name]
            c.update(reasons)
            if not sig:
                continue
            c[sig["side"]] += 1
            if threshold==1:
                events.append([symbol,t,sig])
            if i+16 >= limit:
                c["censored"] += 1
                continue
            if t < busy[key]:
                c["overlap"] += 1
                continue
            future = m[i+1:i+17]
            r = costs.settle(sig,future,{x["t"]:0 for x in future})
            if r is None:
                c["quote_rejected"] += 1
                continue
            busy[key] = r["exit_ms"]
            trades[key].append(r)

def summary(k):
    pnl = Counter()
    gain = loss = equity = peak = dd = 0
    for r in trades[k]:
        x = r["net_r"]
        gain += max(x,0)
        loss += max(-x,0)
        pnl[r["exit_ms"]] += x
    for t in sorted(pnl):
        equity += pnl[t]
        peak = max(peak,equity)
        dd = max(dd,100*(peak-equity)/(100+peak))
    return dict(counts=counts[k],closed=len(trades[k]),net_pct=equity,max_dd_pct=dd,
                win_pct=100*sum(r["net_r"]>0 for r in trades[k])/len(trades[k]) if trades[k] else None,
                profit_factor=gain/loss if loss else None)

if __name__=="__main__":
    end = int(sys.argv[1])
    symbols = []
    for symbol in sys.argv[2:]:
        try:
            run(symbol,end)
        except ValueError as e:
            print(symbol,e,flush=True)
            continue
        symbols.append(symbol)
        print(symbol,len(events),flush=True)
        Path("events.json").write_text(json.dumps(events))
        Path("results.json").write_text(json.dumps(dict(end=end,symbols=symbols,
            results={k:summary(k) for k in counts}),indent=2))
