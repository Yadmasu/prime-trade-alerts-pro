"""Conservative signal outcome replay; closed, contiguous candles only."""
from math import isfinite

def replay(signal, bars, start_ms, as_of_ms, interval_ms=60000):
    side = signal['side']
    if side not in ('LONG', 'SHORT') or interval_ms <= 0:
        raise ValueError('invalid side or interval')
    d = 1 if side == 'LONG' else -1
    e, sl, *targets = [float(signal[k]) for k in ('entry','stop','tp1','tp2','tp3')]
    if not all(isfinite(x) and x > 0 for x in [e,sl,*targets]) or not all(a < b for a,b in zip([d*sl,d*e,*[d*x for x in targets]], [d*e,*[d*x for x in targets]])):
        raise ValueError('invalid levels')
    if start_ms % interval_ms:
        raise ValueError('start must align with candle boundary')
    expected = start_ms
    reached = 0
    for bar in bars:
        t = int(bar['t'])
        if t < start_ms:
            continue
        if t + interval_ms > as_of_ms:
            break
        if t != expected:
            return {'status':'UNVERIFIED_GAP','tp_reached':reached}
        high, low = float(bar['h']), float(bar['l'])
        if not (isfinite(high) and isfinite(low) and 0 < low <= high):
            return {'status':'UNVERIFIED_DATA','tp_reached':reached}
        favorable, adverse = (high,low) if d == 1 else (-low,-high)
        new = sum(favorable >= d*x for x in targets)
        stopped = adverse <= d*sl
        if stopped and new > reached:
            return {'status':'AMBIGUOUS','tp_reached':reached,'at':t}
        if stopped:
            return {'status':'SL','tp_reached':reached,'at':t}
        reached = max(reached,new)
        if reached == 3:
            return {'status':'TP3','tp_reached':3,'at':t}
        expected += interval_ms
    if expected + interval_ms <= as_of_ms:
        return {'status':'UNVERIFIED_GAP','tp_reached':reached}
    return {'status':'OPEN' if expected > start_ms else 'UNVERIFIED_DATA','tp_reached':reached}
