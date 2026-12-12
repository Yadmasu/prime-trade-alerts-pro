"""Use only fully closed bars. Both neighbours on each side must agree."""
import math


def valid(rows, step, now):
    if not rows or int(rows[-1]["t"]) != now // step * step - step:
        return False
    for i, r in enumerate(rows):
        o, h, l, c, v = (float(r[k]) for k in ("o","h","l","c","v"))
        if not (all(map(math.isfinite, (o,h,l,c,v))) and v >= 0 and
                0 < l <= min(o,c) <= max(o,c) <= h and
                int(r["t"]) == int(rows[-1]["t"]) - step*(len(rows)-1-i)):
            return False
    return True


def swings(rows):
    points = []
    for i in range(2, len(rows)-2):
        neighbours = rows[i-2:i] + rows[i+1:i+3]
        h, l = float(rows[i]["h"]), float(rows[i]["l"])
        high = all(h > float(r["h"]) for r in neighbours)
        low = all(l < float(r["l"]) for r in neighbours)
        if high == low:
            continue  # outside bars have unknown intrabar ordering
        side, price = ("H", h) if high else ("L", l)
        if points and points[-1][1] == side:
            if (price - points[-1][2]) * (1 if high else -1) <= 0:
                continue
            points.pop()
        points.append((i, side, price))
    labels = []
    for (i, side, p), (_, _, before) in zip(points[2:], points):
        label = ("H" if p > before else "L" if p < before else "E") + side
        labels.append((i, label, p))
    return labels


def grade(rows, side, atr, spread, volume, min_spread=.15):
    labels = swings(rows[-48:])
    pair = {label for _, label, _ in labels[-2:]}
    wanted = {"HH","HL"} if side == "LONG" else {"LL","LH"}
    if pair != wanted or not (atr > 0 and spread >= min_spread * atr and volume >= 1.5):
        return 0
    # Eight mandatory groups: timeframe agreement, cross, VWAP, range,
    # breakout, body, volume and directional structure. Two strength bonuses.
    return 8 + int(volume >= 2) + int(spread >= .35 * atr)
