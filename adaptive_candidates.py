"""Research-only setup detection; never sends alerts or places orders."""
def setup_types(rows, side, fast, slow, atr):
    if len(rows)<22 or atr<=0 or side not in ("LONG","SHORT"):
        return ()
    d=1 if side=="LONG" else -1
    last=rows[-1]
    prior=rows[-21:-1]
    high=max(r["h"] for r in prior)
    low=min(r["l"] for r in prior)
    boundary=high if d==1 else low
    opposite=low if d==1 else high
    if d*(last["c"]-last["o"])<=0 or d*(fast-slow)<=0:
        return ()
    result=[]
    if 0<d*(last["c"]-boundary)<=atr and d*(rows[-2]["c"]-boundary)<=0:
        result.append("breakout")
    touch=last["l"] if d==1 else last["h"]
    if -0.5*atr<=d*(touch-slow)<=0.25*atr and 0<d*(last["c"]-fast)<=atr:
        result.append("pullback")
    if d*(touch-opposite)<0 and d*(last["c"]-opposite)>0:
        result.append("sweep")
    return tuple(result)
