"""Per-unit OHLC simulation. No account position or trade fills inferred."""
import math
from entry_rules import covers_costs

def settle(signal, bars, rates, fee_bps=5, slip_bps=5):
    """Enter next open. Stop wins ties. Charge through exit bar opening.
    Use hourly candle open as notional proxy. Exclude funding exactly at entry.
    """
    if len(bars)!=16 or any(not math.isfinite(v) or v<0 for v in (fee_bps,slip_bps)):
        raise ValueError("window or cost")
    d={'LONG':1,'SHORT':-1}[signal['side']]
    entry=bars[0]['o']
    risk=d*(entry-signal['stop'])
    if abs(entry-signal['entry'])>signal['max_drift'] or risk<=0 or signal["stop"]<=0:
        return None
    if not covers_costs(signal["side"],entry,signal["tp1"],(fee_bps+slip_bps)/10000):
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
    for row in sorted(rows,key=lambda r:r['exit_ms']):
        net+=row['net_r']
        peak=max(net,peak)
        dd=max(dd,peak-net)
    wins=sum(r['net_r']>0 for r in rows)
    return dict(closed=len(rows),wins=wins,losses=sum(r['net_r']<0 for r in rows),win_rate=wins/len(rows),
        max_drawdown_r=dd,**{k:sum(r[k] for r in rows) for k in ('net_r','gross_r','fees_r','slippage_r','funding_r')})
