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
    risk=max(d*entry-swing+.1*hourly_atr,1.5*hourly_atr,.015*entry)
    return entry-d*risk if risk<=.03*entry else None

def valid_levels(s):
    try:
        d={"LONG":1,"SHORT":-1}[s["side"]]
        e=s["entry"]
        risk=d*(e-s["stop"])
        return (isfinite(e) and e>0 and .015-1e-10<=risk/e<=.03+1e-10
                and s["quality"]>=8 and s["quality"]<=10
                and all(isclose(s[f"tp{i}"],e+d*risk*(i+1),rel_tol=1e-9) for i in (1,2,3)))
    except (KeyError,TypeError,ValueError):
        return False
