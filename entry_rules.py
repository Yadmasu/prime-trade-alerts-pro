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
    target=entry+d*4*risk
    return stop if 0<stop<float("inf") and 0<target<float("inf") and stop!=entry else None

def wide_stop(entry, stop):
    # Compare prices at the boundary to avoid rounding a 3% distance upward.
    return stop < entry*.97 or stop > entry*1.03

def valid_levels(s):
    try:
        d={"LONG":1,"SHORT":-1}[s["side"]]
        e=s["entry"]
        risk=d*(e-s["stop"])
        return (isfinite(e) and e>0 and 0<risk and 0<s["stop"]<float("inf")
                and s["quality"]>=8 and s["quality"]<=10
                and all(0<s[f"tp{i}"]<float("inf") and isclose(s[f"tp{i}"],e+d*risk*(i+1),rel_tol=1e-9) for i in (1,2,3)))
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
