"""Non-executable watch event on a new closed EMA cross."""
import math
def early(rows, now):
    from scanner import ema, DELIVERY_WINDOW
    if len(rows)<110 or not 0<=now-rows[-1]['t']-900000<1000*DELIVERY_WINDOW:
        return
    if any(b['t']-a['t']!=900000 for a,b in zip(rows,rows[1:])):
        return
    if any(not all(math.isfinite(r[k]) for k in 'ohlcv') or not
           (0<r['l']<=min(r['o'],r['c'])<=max(r['o'],r['c'])<=r['h'] and r['v']>=0) for r in rows):
        return
    prices=[r['c'] for r in rows]
    a,b=ema(prices,9),ema(prices,21)
    if a[-2]<=b[-2] and a[-1]>b[-1]: return 'LONG'
    if a[-2]>=b[-2] and a[-1]<b[-1]: return 'SHORT'
