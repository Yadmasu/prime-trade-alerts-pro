"""Frozen-market holdout and cost attribution. Run inside raw snapshot folder."""
from bisect import bisect_right
from collections import Counter, defaultdict
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import scanner
from replay_market import replay_inputs
from costs import settle

END = 1798631100000
CUT = END - 12*86400000
BASE = Path(__file__).parent / 'research/v6/decisions.json'


def collect(symbol, end=END):
    bars, hours, four, ht, ft, start = replay_inputs(symbol, end, 38)
    gates = Counter()
    events = []
    with patch.object(scanner, 'MIN_VOLUME_RATIO', 1.5):
        for i in range(start, len(bars)):
            t = bars[i]['t'] + 900000
            if not scanner.volume_ratio(bars[i-20:i+1]) >= 1.5:
                gates['volume_prefilter'] += 1
                continue
            rows = bars[i-1247:i+1]
            if not any(scanner.sequence(rows,side)[1] for side in ('LONG','SHORT')):
                gates['sequence_prefilter'] += 1
                continue
            a,b = bisect_right(ht,t),bisect_right(ft,t)
            with patch.object(scanner,'time',SimpleNamespace(time=lambda:t/1000)):
                sig = scanner.confirmed_signal(rows,hours[a-408:a],four[b-270:b],gates)
            if sig:
                events.append((symbol,t,sig))
    assert sum(gates.values())+len(events)==38*96
    return gates,events


def summarize(events, end=END):
    trades=[]
    counts=Counter()
    cache={}
    until=Counter()
    for sym,t,sig in sorted(events,key=lambda x:x[1]):
        if sig['volume']<1.5 or t>end:
            continue
        counts[sig['side']]+=1
        if t+16*900000>end:
            counts['censored']+=1
            continue
        if until[sym]>t:
            counts['overlap']+=1
            continue
        if sym not in cache:
            cache[sym]=replay_inputs(sym,END,38)[0]
        bars=cache[sym]
        i=(t-bars[0]['t'])//900000
        future=bars[i:i+16]
        assert future[0]['t']==t
        fill=settle(sig,future,{r['t']:0 for r in future})
        if not fill:
            counts['quote_rejected']+=1
            continue
        until[sym]=fill['exit_ms']
        trades.append(dict(symbol=sym,confirmed_at=t,side=sig['side'],**fill))
    equity=peak=dd=0
    by_time=Counter()
    for r in trades:
        by_time[r['exit_ms']]+=r['net_r']
    for ts in sorted(by_time):
        equity+=by_time[ts]
        peak=max(peak,equity)
        dd=max(dd,100*(peak-equity)/(100+peak))
    gain=sum(max(0,r['net_r']) for r in trades)
    loss=sum(max(0,-r['net_r']) for r in trades)
    return dict(counts=counts,closed=len(trades),exits=Counter(r['reason'] for r in trades),
                win_pct=100*sum(r['net_r']>0 for r in trades)/len(trades) if trades else None,
                profit_factor=gain/loss if loss else None,max_dd_pct=dd,net_pct=equity,
                **{k:sum(r[k] for r in trades) for k in ('gross_r','fees_r','slippage_r')},
                trades=trades)


def main():
    original=json.loads(BASE.read_text())['symbols']
    prior=json.loads(Path('events.json').read_text())
    assert all(s in original for s,_,_ in prior)
    old=summarize(prior,CUT)
    assert old['closed']==28 and round(old['net_pct'],2)==-2.87
    selected=sorted(json.loads(Path('markets').read_text()),reverse=True)[55:140]
    events=[]
    gates=Counter()
    excluded={}
    included=[]
    for _,s in selected:
        assert s not in original
        try:
            c,e=collect(s)
        except (FileNotFoundError,ValueError) as exc:
            excluded[s]=str(exc)
            continue
        gates.update(c)
        included.append(s)
        events.extend(e)
    print(json.dumps(dict(earlier=old,unseen=summarize(events),included=included,
                          exclusions=excluded,first_failure=gates,
                          decisions=len(included)*38*96),indent=2))

if __name__=='__main__':
    main()
