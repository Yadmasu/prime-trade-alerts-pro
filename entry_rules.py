"""Closed bars only. Pure validation for alerts and historical replay."""
from math import isfinite, isclose

def structure_ok(rows, side):
    # Each of the last two 3-hour ranges must advance in both dimensions.
    if len(rows) < 6 or side not in ("LONG","SHORT"):
        return False
    a,b=rows[-6:-3],rows[-3:]
    d=1 if side=="LONG" else -1
    return all(d*(fn(float(r[k]) for r in b)-fn(float(r[k]) for r in a))>0
               for k,fn in (("h",max),("l",min)))

def stop_for(rows, side, entry, hourly_atr):
    if not structure_ok(rows,side) or not isfinite(hourly_atr) or hourly_atr<=0 or not isfinite(entry) or entry<=0:
        return None
    d=1 if side=="LONG" else -1
    swing=min(d*float(r["l" if d==1 else "h"]) for r in rows[-6:])
    risk=max(d*entry-swing+.1*hourly_atr,1.5*hourly_atr)
    stop=entry-d*risk
    return stop if 0<stop<float("inf") and stop!=entry else None

def wide_stop(entry, stop):
    # Compare prices at the boundary to avoid rounding a 3% distance upward.
    return stop < entry*.97 or stop > entry*1.03

def covers_costs(entry, target, side):
    # Same assumption as the replay, 5 bp fee + 5 bp slippage each way.
    d = {"LONG":1,"SHORT":-1}[side]
    return d*(target-entry) > .001*(target+entry)


def valid_levels(s):
    try:
        d={"LONG":1,"SHORT":-1}[s["side"]]
        e=s["entry"]
        risk=d*(e-s["stop"])
        prices=[e,s["tp1"],s["tp2"],s["tp3"]]
        if not (0<s["stop"]<float("inf") and 0<risk<float("inf") and 8<=s["quality"]<=10
                and all(isfinite(v) and v>0 for v in prices)
                and all(d*(b-a)>0 for a,b in zip(prices,prices[1:]))):
            return False
        # New records carry the observed zone prices and planned reward/risk ratios.
        if "zones" in s:
            return covers_costs(e,s["tp1"],s["side"]) and len(s["zones"])==3 and all(
                z["price"]==price and isclose(z["rr"],d*(price-e)/risk,rel_tol=1e-9)
                for z,price in zip(s["zones"],prices[1:]))
        # Archived fixed plans retain their original integrity check.
        return all(isclose(v,e+d*risk*i,rel_tol=1e-9) for i,v in enumerate(prices[1:],2))
    except (KeyError,TypeError,ValueError):
        return False

def retest_level(rows, side, slow=None):
    """Six-bar extreme, closed breakout, separate holding retest, then fresh break."""
    if len(rows)<11 or side not in ("LONG","SHORT"):
        return None
    d=1 if side=="LONG" else -1
    hi,lo=("h","l") if d==1 else ("l","h")
    def val(r,k):
        return d*float(r[k])
    if val(rows[-1],"c")<=max(val(r,hi) for r in rows[-7:-1]):
        return None
    for j in (-3,-4,-5):
        barrier=max(val(r,hi) for r in rows[j-6:j])
        if val(rows[j],"c")<=barrier:
            continue
        rest=rows[j+1:-1]
        # The latest breakout takes precedence. Never reuse a failed older setup.
        if any(val(r,"c")<=barrier for r in rest):
            return None
        for offset,r in enumerate(rest,j+1):
            if val(r,lo)<=barrier and (slow is None or
                    val(r,lo)<=d*slow[offset]<val(r,"c")):
                return d*barrier
        return None
    return None

def complete_frames(m,h,f,now_ms):
    """Each series must end at the latest completed UTC boundary."""
    for rows,step in [(m,900000),(h,3600000),(f,14400000)]:
        if not rows or int(rows[-1]["t"])!=int(now_ms)//step*step-step:
            return False
        for i,r in enumerate(rows):
            if i and int(r["t"])-int(rows[i-1]["t"])!=step:
                return False
            o,high,low,c,v=(float(r[k]) for k in "ohlcv")
            if not (all(isfinite(x) for x in (o,high,low,c,v)) and 0<low<=min(o,c)<=max(o,c)<=high and v>=0):
                return False
    return True

def clear_path(hours, side, entry, target):
    """Reject an unbroken 24h extreme between entry and the first objective."""
    if len(hours)<24:
        return False
    if side=="LONG":
        return not entry < max(float(x['h']) for x in hours[-24:]) < target
    return side=="SHORT" and not target < min(float(x['l']) for x in hours[-24:]) < entry


def sequence(rows, side):
    """Latest closed six-bar break, first held touch, next bar confirmation only."""
    d = 1 if side == "LONG" else -1
    high, low = ("h", "l") if d == 1 else ("l", "h")
    for j in range(-3, -11, -1):
        level = max(d*r[high] for r in rows[j-6:j])
        if d*rows[j]["c"] <= level:
            continue
        if any(d*r["c"] <= level for r in rows[j+1:]):
            return j, False
        touch = next((i for i in range(j+1, -1) if d*rows[i][low] <= level), None)
        return j, touch == -2
    return None, False
