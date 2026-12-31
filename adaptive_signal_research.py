"""Offline research only; production scanner unchanged."""
import math
from scanner import (ema, atr, volume_ratio, opening_range_and_vwap, complete_frames, stop_for, structure_ok, structure_targets, covers_costs, clear_path, MIN_VOLUME_RATIO, DELIVERY_WINDOW, time)
from adaptive_candidates import setup_types

def candidate_signal(rows15: list[dict], rows1h: list[dict], rows4h: list[dict], diagnostics=None, *, strategy) -> dict | None:
    def reject(reason):
        if diagnostics is not None:
            diagnostics[reason] += 1
        return None
    if len(rows15) < 110 or len(rows1h) < 95 or len(rows4h) < 95:
        return reject('insufficient_history')
    close15 = [row["c"] for row in rows15]
    close1h = [row["c"] for row in rows1h]
    ema9_15, ema21_15 = ema(close15, 9), ema(close15, 21)
    ema9_1h, ema21_1h = ema(close1h, 9), ema(close1h, 21)
    close4h = [row["c"] for row in rows4h]
    ema9_4h, ema21_4h = ema(close4h, 9), ema(close4h, 21)
    last = rows15[-1]
    opening = opening_range_and_vwap(rows15)
    if opening is None:
        return reject('session_opening_range_unavailable')
    orh, orl, anchored_vwap = opening
    long_aligned = (ema9_15[-1] > ema21_15[-1] and
                    rows1h[-1]["c"] > ema9_1h[-1] > ema21_1h[-1] and
                    rows4h[-1]["c"] > ema9_4h[-1] > ema21_4h[-1])
    short_aligned = (ema9_15[-1] < ema21_15[-1] and
                     rows1h[-1]["c"] < ema9_1h[-1] < ema21_1h[-1] and
                     rows4h[-1]["c"] < ema9_4h[-1] < ema21_4h[-1])
    if not (long_aligned or short_aligned):
        return reject("trend_alignment")
    side = "LONG" if long_aligned else "SHORT"
    direction = 1 if long_aligned else -1
    average_range = atr(rows15)
    if strategy not in setup_types(rows15, side, ema9_15[-1], ema21_15[-1], average_range):
        return reject('candidate_setup')
    vr = volume_ratio(rows15)
    if not (math.isfinite(average_range) and average_range > 0 and math.isfinite(vr) and vr >= MIN_VOLUME_RATIO):
        return reject("volume_or_ATR")
    age = time.time()*1000 - last["t"] - 900_000
    if not 0 <= age < DELIVERY_WINDOW * 1000:
        return reject("stale_candle")
    body = direction*(last["c"]-last["o"])
    if body <= 0 or direction*(last["c"]-ema9_15[-1]) <= 0:
        return reject("directional_close")
    if not complete_frames(rows15,rows1h,rows4h,time.time()*1000):
        return reject("unclosed_or_gapped_history")
    entry = last["c"]
    stop = stop_for(rows1h,side,entry,atr(rows1h))
    if stop is None:
        return reject("invalid_stop" if structure_ok(rows1h,side) else "hourly_structure")
    zones = structure_targets(rows15,rows1h,rows4h,side,entry,stop)
    if len(zones)<3:
        return reject("insufficient_target_zones")
    if not covers_costs(entry,zones[0]['price'],side):
        return reject("target_inside_costs")
    if not clear_path(rows1h,side,entry,zones[0]['price']):
        return reject("opposing_daily_extreme")
    # Five mandatory setup points plus independent strength confirmations.
    quality = (5 + 2*int(direction*(entry-anchored_vwap)>0)
               + int(direction*(entry-(orh if long_aligned else orl))>0)
               + int(body >= .2*average_range) + int(vr >= 2))
    if quality < 8:
        return reject("quality")

    return {
        "quality": quality,
        "strategy": strategy,
        "confirmed_at": last["t"]+900000,
        "expires_at": last["t"]+900000+1000*DELIVERY_WINDOW,
        "status": "Active",
        "side": side,
        "candle": last["t"],
        "entry": entry,
        "stop": stop,
        "zones": zones,
        "tp1": zones[0]["price"],
        "tp2": zones[1]["price"],
        "tp3": zones[2]["price"],
        "volume": vr,
        "orh": orh, "orl": orl, "anchored_vwap": anchored_vwap,
        "max_drift": min(entry * .005, average_range * .35),
    }

