"""Per-unit OHLC simulation. No account position or trade fills inferred."""
import math

def settle(signal, bars, rates, fee_bps=5, slip_bps=5, *, horizon=16):
    """Enter next open. Stop wins ties. Charge through exit bar opening.
    Use hourly candle open as notional proxy. Exclude funding exactly at entry.
    """
    if horizon not in (16, 96) or len(bars)!=horizon or any(not math.isfinite(v) or v<0 for v in (fee_bps,slip_bps)):
        raise ValueError("window or cost")
    d={'LONG':1,'SHORT':-1}[signal['side']]
    entry=bars[0]['o']
    risk=d*(entry-signal['stop'])
    if abs(entry-signal['entry'])>signal['max_drift'] or not (
            entry > 0 and signal['stop'] > 0 and 0 < risk < math.inf and d*(signal['tp1']-entry)>0):
        return None
    if "zones" in signal:
        from entry_rules import covers_costs
        if not covers_costs(entry,signal["tp1"],signal["side"]):
            return None
    funding=0
    reason='TIME'
    for i,b in enumerate(bars):
        if b['t']!=bars[0]['t']+900000*i:raise ValueError('gap')
        if i and b['t']%3600000==0:
            rate=rates.get(b['t'])
            if rate is None or not math.isfinite(rate): raise ValueError('missing funding')
            funding+=d*b['o']*rate
        if d*(b['l' if d==1 else 'h']-signal['stop'])<=0:
            price=d*min(d*b['o'],d*signal['stop'])
            reason='SL'
            break
        if d*(b['h' if d==1 else 'l']-signal['tp1'])>=0:
            price=signal['tp1']
            reason='TP1'
            break
        price=b['c']
    fee=(entry+price)*fee_bps/10000
    slip=(entry+price)*slip_bps/10000
    gross=d*(price-entry)
    return dict(entry=entry,exit=price,reason=reason,bars=i+1,exit_ms=b['t']+900000,
        gross_r=gross/risk,fees_r=fee/risk,slippage_r=slip/risk,funding_r=funding/risk,
        net_r=(gross-fee-slip-funding)/risk)

def stats(rows):
    if not rows:return {'closed':0,'win_rate':None,'max_drawdown_r':None,'net_r':None}
    net=peak=dd=0
    # Trades closed on the same candle have no observable ordering.
    changes = {}
    for row in rows:
        t = row['exit_ms']
        changes[t] = changes.get(t, 0) + row['net_r']
    for t in sorted(changes):
        net+=changes[t]
        peak=max(net,peak)
        dd=max(dd,peak-net)
    wins=sum(r['net_r']>0 for r in rows)
    return dict(closed=len(rows),wins=wins,losses=sum(r['net_r']<0 for r in rows),win_rate=wins/len(rows),
        max_drawdown_r=dd,**{k:sum(r[k] for r in rows) for k in ('net_r','gross_r','fees_r','slippage_r','funding_r')})
