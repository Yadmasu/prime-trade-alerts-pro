#!/usr/bin/env python3
"""YOYO 24/7 confirmed-signal scanner for Hyperliquid perpetual markets."""
from __future__ import annotations
import prime_db
import stages
import progression
_watches = {}
_watch_ready = False

from contextlib import suppress
import fcntl
import asyncio
import json
import math
import os
import history as cloud_history
import notification_archive
from entry_rules import structure_ok, clear_path, valid_levels, stop_for, sequence, complete_frames
import sqlite3
import time
import uuid
import zlib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from dataclasses import dataclass
from collections import Counter
from pathlib import Path

import aiohttp

HL_API = "https://api.hyperliquid.xyz/info"
ONESIGNAL_API = "https://api.onesignal.com/notifications"
APP_URL = os.getenv("PRIME_ORIGIN","https://prime-v6-staging-production.up.railway.app" if os.getenv("PUSH_STATUS_TOKEN") else "https://yadmasu.github.io/prime-trade-alerts-pro").rstrip("/")+"/"
APP_ID = os.getenv("ONESIGNAL_APP_ID", "79e44e90-939e-4b66-ab64-4012c91d044a")
IPHONE_SUBSCRIPTION_ID = os.getenv("ONESIGNAL_SUBSCRIPTION_ID", "").strip()
REST_KEY = os.getenv("ONESIGNAL_REST_API_KEY", "")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHATS = [c.strip() for c in os.getenv("TELEGRAM_CHAT_IDS", os.getenv("TELEGRAM_CHAT_ID", "")).split(",") if c.strip()]
STATE_FILE = Path(os.getenv("STATE_FILE", "signal_state.json"))
SCAN_CONCURRENCY = max(1, min(4, int(os.getenv("SCAN_CONCURRENCY", "4"))))
REQUEST_SPACING = max(0.75, float(os.getenv("HL_REQUEST_SPACING", "0.75")))
_next_request = 0.0
_request_lock = asyncio.Lock()


# Configure the same absolute, local SQLite path for workers sharing an egress IP.
RATE_DB = os.getenv("HL_RATE_DB") or str(STATE_FILE.resolve().with_name("hl-rate.sqlite3"))


def request_weight(body):
    if body["type"] != "candleSnapshot":
        return 20
    req = body["req"]
    duration = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}[req["interval"]]
    count = min(5000, 1 + req["endTime"] // duration - req["startTime"] // duration)
    return 20 + math.ceil(max(0, count) / 60)


def reserve_budget(weight, cooldown=0):
    """Atomically account for a rolling minute across cooperating VPS workers."""
    db = prime_db.connect(RATE_DB)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS reservations (expires REAL, weight INTEGER)")
            now = time.time()
            db.execute("DELETE FROM reservations WHERE expires <= ?", (now,))
            if cooldown:
                db.execute("INSERT INTO reservations VALUES (?, 0)", (now + cooldown,))
                return 0
            blocked = db.execute("SELECT MAX(expires) FROM reservations WHERE weight=0").fetchone()[0]
            if blocked:
                return blocked - now
            rows = db.execute("SELECT expires, weight FROM reservations ORDER BY expires").fetchall()
            excess = weight + sum(w for _, w in rows) - 1200
            if excess > 0:
                for expires, reserved in rows:
                    excess -= reserved
                    if excess <= 0:
                        return expires - now
            db.execute("INSERT INTO reservations VALUES (?, ?)", (now + 60, weight))
            return 0
    finally:
        db.close()


class HistoryArrived(Exception):
    """The stream supplied the requested closed candle while REST was queued."""


async def pace_request(weight, history_ready=None):
    global _next_request
    async with _request_lock:
        await asyncio.sleep(max(0.0, _next_request - time.monotonic()))
        while True:
            if history_ready is not None and history_ready():
                raise HistoryArrived
            delay = await asyncio.to_thread(reserve_budget, weight)
            if delay <= 0:
                break
            await asyncio.sleep(delay)
        _next_request = time.monotonic() + REQUEST_SPACING


async def extend_cooldown(seconds):
    # Every request already consults this shared deadline before reserving weight.
    await asyncio.to_thread(reserve_budget, 0, seconds)
MIN_VOLUME_RATIO = max(1.0, float(os.getenv("MIN_VOLUME_RATIO", "1.5")))
MIN_24H_NOTIONAL = max(1000000, float(os.getenv("MIN_24H_NOTIONAL", "1000000")))
SCAN_INTERVAL = 60
MAX_SIGNAL_AGE = int(os.getenv("MAX_SIGNAL_AGE_SECONDS", "900"))
DELIVERY_WINDOW = MAX_SIGNAL_AGE if MAX_SIGNAL_AGE in (300, 900, 1800) else 900
BTC_EXCLUDED = os.getenv("BTC_EXCLUDED", "false").lower() == "true"
DRY_RUN = os.getenv("DRY_RUN", "true").lower() not in ("false", "0", "no")
RUN_ONCE = os.getenv("RUN_ONCE", "false").lower() == "true"


@dataclass
class Market:
    coin: str
    notional: float
    mid: float
    size_decimals: int = 0
    open_interest: float = 100000
    unavailable: str = ""

    def exclusions(self):
        if self.unavailable:
            return [self.unavailable]
        reasons = []
        if BTC_EXCLUDED and self.coin == "BTC":
            reasons.append("btc_disabled")
        if not math.isfinite(self.mid) or self.mid <= 0:
            reasons.append("invalid_price")
        if not math.isfinite(self.notional):
            reasons.append("missing_volume")
        elif self.notional < MIN_24H_NOTIONAL:
            reasons.append("daily_volume")
        if not math.isfinite(self.open_interest):
            reasons.append("missing_open_interest")
        elif self.open_interest < 100000:
            reasons.append("open_interest")
        return reasons


def ema(values: list[float], period: int) -> list[float]:
    """SMA seed, identical to the app EMA calculation."""
    out = [math.nan] * len(values)
    if period < 1 or len(values) < period:
        return out
    current = sum(values[:period]) / period
    out[period - 1] = current
    alpha = 2 / (period + 1)
    for i in range(period, len(values)):
        current = values[i] * alpha + current * (1 - alpha)
        out[i] = current
    return out


def atr(rows: list[dict], period: int = 14) -> float:
    ranges = []
    for i in range(1, len(rows)):
        ranges.append(max(
            rows[i]["h"] - rows[i]["l"],
            abs(rows[i]["h"] - rows[i - 1]["c"]),
            abs(rows[i]["l"] - rows[i - 1]["c"]),
        ))
    return sum(ranges[-period:]) / period if len(ranges) >= period else math.nan


def volume_ratio(rows: list[dict]) -> float:
    if len(rows) < 21:
        return math.nan
    prior = [row["v"] for row in rows[-21:-1]]
    average = sum(prior) / len(prior) if prior else 0
    return rows[-1]["v"] / average if average > 0 else math.nan


async def post(session: aiohttp.ClientSession, body: dict, history_ready=None) -> object:
    """Retry throttled and transient API requests without relaxing signals."""
    import random
    from datetime import datetime, timezone
    from email.utils import parsedate_to_datetime

    for attempt in range(4):
        try:
            if history_ready is None:
                await pace_request(request_weight(body))
            else:
                await pace_request(request_weight(body), history_ready)
            async with session.post(HL_API, json=body, timeout=20) as response:
                if response.status == 429:
                    print(f"Hyperliquid HTTP 429 request={body.get('type')} attempt={attempt + 1}", flush=True)
                if response.status in (429, 500, 502, 503, 504):
                    header = response.headers.get("Retry-After", "")
                    try:
                        wait = float(header)
                    except (ValueError, TypeError):
                        try:
                            wait = (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
                        except (ValueError, TypeError, OverflowError):
                            wait = min(60.0, 2 ** (attempt + 1)) + random.uniform(0, 1)
                    if not math.isfinite(wait):
                        wait = 30.0
                    if response.status == 429:
                        wait = max(30.0, wait)
                        await extend_cooldown(wait)
                    if attempt == 3:
                        response.raise_for_status()
                    if response.status != 429:
                        await asyncio.sleep(max(0.0, wait))
                    continue
                response.raise_for_status()
                return await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError):
            if attempt == 3:
                raise
            await asyncio.sleep(min(60.0, 2 ** (attempt + 1)) + random.uniform(0, 1))
    raise RuntimeError("Hyperliquid request failed")

_metadata_requests = {}


async def metadata(session, dex=""):
    """Share concurrent metadata reads, without reusing completed snapshots."""
    key = (id(session), dex)
    task = _metadata_requests.get(key)
    if task is None or task.done():
        body = {"type": "metaAndAssetCtxs"}
        if dex:
            body["dex"] = dex
        task = asyncio.create_task(post(session, body))
        _metadata_requests[key] = task
        def release(completed):
            if _metadata_requests.get(key) is completed:
                _metadata_requests.pop(key, None)
        task.add_done_callback(release)
    return await asyncio.shield(task)


_known_dexes = ("",)
_directory_errors = []


def reference_price(context):
    for field in ("midPx","markPx"):
        try:
            value=float(context.get(field))
        except (TypeError,ValueError,OverflowError):
            continue
        if math.isfinite(value) and value>0:
            return value
    return 0.0


_last_exclusions = None

def log_exclusions(inventory):
    """Bounded diagnostics on membership changes, using only public market data."""
    global _last_exclusions
    signature=tuple(sorted((k,tuple(v["excluded"])) for k,v in inventory.items() if v["excluded"]))
    if signature == _last_exclusions:
        return
    stamp=int(time.time()*1000)
    rows=[[k,inventory[k]["volume_usd"],inventory[k]["oi_usd"],list(reasons)] for k,reasons in signature]
    for i in range(0,len(rows),10):
        print("Eligibility",stamp,i,len(rows),json.dumps(rows[i:i+10],separators=(",",":"),allow_nan=False),flush=True)
    print("Eligibility totals",stamp,len(inventory),len(rows),MIN_24H_NOTIONAL,100000,flush=True)
    _last_exclusions=signature


async def discover_markets(session: aiohttp.ClientSession) -> list[Market]:
    global _known_dexes
    _directory_errors.clear()
    dexes = [""]
    try:
        rows = await post(session, {"type": "perpDexs"})
        if not isinstance(rows, list):
            raise ValueError("Invalid DEX directory")
        for row in rows:
            if isinstance(row, dict):
                name = row.get("name")
            elif isinstance(row, list) and row:
                name = row[0]
            elif isinstance(row, str):
                name = row
            else:
                continue
            if isinstance(name, str) and name and name != "default" and name not in dexes:
                dexes.append(name)
        _known_dexes = tuple(dexes)
    except Exception as error:
        _directory_errors.append("perpDexs")
        dexes = list(_known_dexes)
        print(f"DEX directory unavailable error={type(error).__name__} retrying_known={len(dexes)}", flush=True)

    markets: list[Market] = []
    responses=await asyncio.gather(*(metadata(session,dex) for dex in dexes),return_exceptions=True)
    for dex,data in zip(dexes,responses):
        if isinstance(data,Exception):
            _directory_errors.append(dex or "native")
            error=data
            print(f"DEX scan incomplete dex={dex or 'default'} error={type(error).__name__}", flush=True)
            continue
        universe = (data[0] or {}).get("universe", [])
        contexts = data[1] or []
        for index, asset in enumerate(universe):
            name = asset.get("name", "")
            if asset.get("isDelisted"):
                continue
            if not name:
                _directory_errors.append((dex or "native") + "/unnamed")
                continue
            context = contexts[index] if index < len(contexts) else {}
            coin = f"{dex}:{name}" if dex and ":" not in name else name
            try:
                mid = reference_price(context)
                notional = float(context["dayNtlVlm"]) if context.get("dayNtlVlm") not in (None,"") else math.nan
                oi = float(context["openInterest"])*mid if mid and context.get("openInterest") not in (None,"") else math.nan
                precision=int(asset["szDecimals"])
            except (AttributeError,KeyError,TypeError,ValueError,OverflowError):
                markets.append(Market(coin,0,0,0,0,"invalid_metadata"))
            else:
                markets.append(Market(coin, notional, mid, precision, oi))
    return markets


_history_cache = {}
_stream_dirty = set()
_cache_stats = Counter()
CACHE_DB = STATE_FILE.resolve().with_name("prime-candles.sqlite3")


def disk_history(key, rows=None):
    """Keep a bounded snapshot per market/timeframe across container restarts."""
    with prime_db.transaction(CACHE_DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS candles (coin TEXT, interval TEXT, days INTEGER, "
                   "data BLOB, PRIMARY KEY (coin, interval, days))")
        if rows is None:
            result = db.execute("SELECT data FROM candles WHERE coin=? AND interval=? AND days=?", key).fetchone()
            return json.loads(zlib.decompress(result[0])) if result else None
        data = zlib.compress(json.dumps(rows, separators=(",", ":")).encode(), level=1)
        db.execute("INSERT OR REPLACE INTO candles VALUES (?,?,?,?)", (*key, data))



_stream_markets = set()


def ingest_candle(item, pending, subscribed, now):
    """Promote a streamed 15m bar only after seeing its direct successor."""
    coin = item.get("s")
    if coin not in subscribed or item.get("i") != "15m":
        return
    duration = 900_000
    try:
        start = int(item["t"])
        row = {key: float(item[key]) for key in ("o", "h", "l", "c", "v")}
        if (item.get("T",start+duration-1) != start+duration-1 or
                start % duration or start > now or not all(map(math.isfinite, row.values()))
                or row["l"] <= 0 or row["v"] < 0
                or row["l"] > min(row["o"], row["c"])
                or row["h"] < max(row["o"], row["c"])):
            raise ValueError("invalid candle")
    except (ValueError, KeyError, TypeError, OverflowError):
        pending.pop(coin, None)
        return
    row["t"] = start
    previous = pending.get(coin)
    if previous and start < previous["t"]:
        return
    pending[coin] = row
    key = (coin, "15m", 13)
    history = _history_cache.get(key)
    if (history and previous and previous["t"] == start - duration
            and history[-1]["t"] == start - 2 * duration):
        cutoff = start - 13 * 86_400_000
        _history_cache[key] = [bar for bar in history if bar["t"] >= cutoff] + [previous]
        _stream_dirty.add(key)


async def stream_candles():
    delay = 2
    async with aiohttp.ClientSession(trust_env=True) as session:
        while True:
            if not _stream_markets:
                await asyncio.sleep(1)
                continue
            pending = {}
            subscribed = set()
            try:
                async with session.ws_connect("wss://api.hyperliquid.xyz/ws", heartbeat=20,
                                              proxy=os.getenv("HTTPS_PROXY")) as ws:
                    last_message = time.monotonic()
                    next_sync = 0
                    while True:
                        if time.monotonic() >= next_sync:
                            wanted = set(sorted(_stream_markets)[:1000])
                            for method, coins in (("unsubscribe", subscribed - wanted),
                                                  ("subscribe", wanted - subscribed)):
                                for coin in sorted(coins):
                                    await ws.send_json({"method": method, "subscription": {
                                        "type": "candle", "coin": coin, "interval": "15m"}})
                                    pending.pop(coin, None)
                                    await asyncio.sleep(.05)
                            subscribed = wanted
                            next_sync = time.monotonic() + 5
                        try:
                            message = await ws.receive(timeout=5)
                        except asyncio.TimeoutError:
                            if time.monotonic() - last_message > 45:
                                raise
                            continue
                        if message.type != aiohttp.WSMsgType.TEXT:
                            raise ConnectionError("candle stream closed")
                        event = message.json()
                        if event.get("channel") == "error":
                            raise ConnectionError("candle subscription error")
                        if event.get("channel") == "candle":
                            data = event["data"]
                            for item in data if isinstance(data, list) else [data]:
                                ingest_candle(item, pending, subscribed, int(time.time() * 1000))
                            last_message = time.monotonic()
                            delay = 2
            except (aiohttp.ClientError, OSError, asyncio.TimeoutError, ValueError, KeyError, AttributeError) as error:
                print(f"Candle stream reconnect error={type(error).__name__} delay_s={delay}", flush=True)
                await asyncio.sleep(delay)
                delay = min(60, delay * 2)


def closed_quarter(minutes, coin, start, interval="1m"):
    """Recover only a complete, traded 15m bucket from complete same-venue subintervals."""
    step={"1m":60000,"5m":300000}.get(interval)
    if not step or not isinstance(minutes, list) or len(minutes) != 900000//step or start % 900000:
        return None
    bars = []
    try:
        for n, item in enumerate(minutes):
            t = start + n * step
            if (item['s'] != coin or item['i'] != interval or
                    item['t'] != t or item['T'] != t + step - 1):
                return None
            bar = {k: float(item[k]) for k in 'ohlcv'}
            if not (all(math.isfinite(x) for x in bar.values()) and bar['v'] > 0 and
                    0 < bar['l'] <= min(bar['o'],bar['c']) <= max(bar['o'],bar['c']) <= bar['h']):
                return None
            bars.append(bar)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    volume = sum(b['v'] for b in bars)
    if not math.isfinite(volume):
        return None
    return dict(t=start, o=bars[0]['o'], c=bars[-1]['c'], v=volume,
                h=max(b['h'] for b in bars), l=min(b['l'] for b in bars))


async def candles(session: aiohttp.ClientSession, coin: str, interval: str, days: int) -> list[dict]:
    now = int(time.time() * 1000)
    duration = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}[interval]
    last_closed = now // duration * duration - duration
    key = (coin, interval, days)
    cached = _history_cache.get(key)
    if cached is None:
        cached = await asyncio.to_thread(disk_history, key)
        if cached:
            _history_cache[key] = cached
            _cache_stats["disk_loads"] += 1
    if cached and cached[-1]["t"] == last_closed:
        if key in _stream_dirty:
            await asyncio.to_thread(disk_history, key, cached)
            if _history_cache.get(key) is cached:
                _stream_dirty.discard(key)
        _cache_stats["closed_bar_hits"] += 1
        return cached
    history_start = last_closed + duration - days * 86_400_000
    fetch_start = max(history_start, cached[-1]["t"]) if cached else history_start
    def history_ready():
        latest = _history_cache.get(key)
        return latest and latest[-1]["t"] == last_closed

    try:
        raw = await post(session, {
            "type": "candleSnapshot",
            "req": {
                "coin": coin,
                "interval": interval,
                "startTime": fetch_start,
                "endTime": last_closed + duration - 1,
            },
        }, history_ready=history_ready)
    except HistoryArrived:
        _cache_stats["stream_queue_hits"] += 1
        return _history_cache[key]
    _cache_stats["REST_history_requests"] += 1
    unique = {row["t"]: row for row in cached or [] if row["t"] >= history_start}
    for item in raw or []:
        row = {key: float(item[key]) for key in ("o", "h", "l", "c", "v")}
        row["t"] = int(item["t"])
        if (item.get("s",coin)==coin and item.get("i",interval)==interval and
            int(item.get("T",row["t"]+duration-1))==row["t"]+duration-1 and
            row["t"]%duration==0 and row["t"] + duration <= now and
            all(math.isfinite(v) for v in row.values()) and row["v"]>=0 and
            0<row["l"]<=min(row["o"],row["c"])<=max(row["o"],row["c"])<=row["h"]):
            unique[row["t"]] = row
    # A closed period may be temporarily absent from the bulk response.
    # Retry the exact slot using the same venue, symbol and interval. Never fill forward.
    if interval=="15m" and last_closed not in unique and len(unique)>=109:
        single=await post(session, {"type":"candleSnapshot","req":{
            "coin":coin,"interval":interval,"startTime":last_closed,"endTime":last_closed+duration-1}})
        if len(single or [])==1:
            item=single[0]
            if (item.get("s")==coin and item.get("i")==interval and
                int(item["t"])==last_closed and int(item["T"])==last_closed+duration-1):
                bar={k:float(item[k]) for k in ("o","h","l","c","v")}
                if (all(math.isfinite(x) for x in bar.values()) and bar["v"]>0 and
                    0<bar["l"]<=min(bar["o"],bar["c"])<=max(bar["o"],bar["c"])<=bar["h"]):
                    unique[last_closed]=dict(t=last_closed,**bar)
                    _cache_stats["recovered_closed_bars"]+=1
        if single == [] and last_closed not in unique and not history_ready():
            counts={}
            for smaller in ("5m","1m"):
                parts = await post(session, {"type":"candleSnapshot","req":{
                    "coin":coin,"interval":smaller,"startTime":last_closed,"endTime":last_closed+duration-1}})
                counts[smaller]=len(parts) if isinstance(parts,list) else None
                recovered = closed_quarter(parts, coin, last_closed, smaller)
                if recovered:
                    unique[last_closed] = recovered
                    _cache_stats["complete_"+smaller+"_recoveries"] += 1
                    break
            print("Closed slot",coin,last_closed,"sources",counts,"recovered",last_closed in unique,flush=True)
    if history_ready() and last_closed not in unique:
        return _history_cache[key]
    rows = sorted(unique.values(), key=lambda row: row["t"])
    if rows and rows[-1]["t"] == last_closed:
        _history_cache[key] = rows
        await asyncio.to_thread(disk_history, key, rows)
    return rows


NY = ZoneInfo("America/New_York")

def session_anchor(timestamp: int) -> int:
    """Latest scheduled completed 30-minute range, every day, in ET."""
    from datetime import timedelta
    local = datetime.fromtimestamp(timestamp / 1000, NY)
    candidates = []
    for day in (local.date() - timedelta(days=1), local.date()):
        for hour, minute in ((3, 0), (9, 30), (19, 0)):
            anchor = datetime(day.year, day.month, day.day, hour, minute, tzinfo=NY)
            ms = int(anchor.timestamp() * 1000)
            if ms + 1800000 <= timestamp:
                candidates.append(ms)
    return max(candidates)


def opening_range_and_vwap(rows: list[dict]) -> tuple[float, float, float] | None:
    if not rows:
        return None
    anchor = session_anchor(rows[-1]["t"])
    session = [row for row in rows if anchor <= row["t"] <= rows[-1]["t"]]
    if len(session) < 3 or any(row["t"] != anchor + i * 900000 for i, row in enumerate(session)):
        return None
    opening = session[:2]
    volume = sum(row["v"] for row in session)
    if not math.isfinite(volume) or volume <= 0:
        return None
    vwap = sum((row["h"] + row["l"] + row["c"]) / 3 * row["v"] for row in session) / volume
    return max(row["h"] for row in opening), min(row["l"] for row in opening), vwap


def breaks_structure(rows, side):
    previous = rows[-7:-1]
    close = rows[-1]["c"]
    if side == "LONG":
        return close > max(row["h"] for row in previous)
    return close < min(row["l"] for row in previous)


def recent_crosses(ema9_15, ema21_15):
    cross_up = any(ema9_15[i-1] <= ema21_15[i-1] and ema9_15[i] > ema21_15[i]
                   for i in range(max(1, len(ema9_15)-8), len(ema9_15)))
    cross_down = any(ema9_15[i-1] >= ema21_15[i-1] and ema9_15[i] < ema21_15[i]
                     for i in range(max(1, len(ema9_15)-8), len(ema9_15)))
    return cross_up, cross_down


def confirmed_signal(rows15: list[dict], rows1h: list[dict], rows4h: list[dict], diagnostics=None) -> dict | None:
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
    j, held = sequence(rows15, side)
    if j is None:
        return reject("structure_break")
    if any(direction*(fast-slow) <= 0 for fast,slow in zip(ema9_15[j:],ema21_15[j:])):
        return reject("EMA_alignment")
    # At breakout only the higher bars already closed at that time were knowable.
    cutoff = rows15[j]["t"] + 900_000
    for bars, fast, slow, step in ((rows1h,ema9_1h,ema21_1h,3600000),
                                   (rows4h,ema9_4h,ema21_4h,14400000)):
        k = -1
        while k >= -len(bars) and bars[k]["t"] + step > cutoff:
            k -= 1
        if k < -len(bars) or not all(direction*r["c"] > direction*x > direction*y
                                     for r,x,y in zip(bars[k:],fast[k:],slow[k:])):
            return reject("trend_at_break")
    if not held:
        return reject("no_held_retest")
    average_range = atr(rows15)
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
        return reject("stop_outside_limit" if structure_ok(rows1h,side) else "hourly_structure")
    risk = abs(entry - stop)
    if not clear_path(rows1h,side,entry,entry+direction*2*risk):
        return reject("opposing_daily_extreme")
    # Five mandatory setup points plus independent strength confirmations.
    quality = (5 + 2*int(direction*(entry-anchored_vwap)>0)
               + int(direction*(entry-(orh if long_aligned else orl))>0)
               + int(body >= .2*average_range) + int(vr >= 2))
    if quality < 8:
        return reject("quality")

    return {
        "quality": quality, "breakout": rows15[j]["t"],
        "confirmed_at": last["t"]+900000,
        "expires_at": last["t"]+900000+1000*DELIVERY_WINDOW,
        "status": "Active",
        "side": side,
        "candle": last["t"],
        "entry": entry,
        "stop": stop,
        "tp1": entry + direction * 2 * risk,
        "tp2": entry + direction * 3 * risk,
        "tp3": entry + direction * 4 * risk,
        "volume": vr,
        "orh": orh, "orl": orl, "anchored_vwap": anchored_vwap,
        "max_drift": min(entry * .005, average_range * .35),
    }


from contextlib import asynccontextmanager

@asynccontextmanager
async def market_slot(semaphore, market):
    """A stream close arriving during REST recovery must not wait behind the quota."""
    # Network calls are still limited by the connector and shared weight budget.
    while not has_current_history(market,"15m",13):
        try:
            await asyncio.wait_for(semaphore.acquire(),timeout=.25)
        except asyncio.TimeoutError:
            continue
        try:
            yield
        finally:
            semaphore.release()
        return
    yield


async def scan_market(session: aiohttp.ClientSession, semaphore: asyncio.Semaphore, market: Market, diagnostics=None):
    try:
        async with market_slot(semaphore, market):
            rows15 = await candles(session, market.coin, "15m", 13)
        if len(rows15) < 110:
            if diagnostics is not None: diagnostics['insufficient_15m_history'] += 1
            return market, None
        now_ms = int(time.time() * 1000)
        close_ms = now_ms // 900_000 * 900_000
        if rows15[-1]["t"] < close_ms - 900_000 and now_ms-close_ms < 45000:
            # Release the REST slot during publication lag so other markets can run.
            await asyncio.sleep(1)
            async with market_slot(semaphore, market):
                rows15 = await candles(session, market.coin, "15m", 13)
            now_ms = int(time.time()*1000)
        async with market_slot(semaphore, market):
            if len(rows15)<110 or rows15[-1]["t"] != close_ms - 900_000:
                print(f"Missing closed 15m candle market={market.coin}", flush=True)
                if diagnostics is not None: diagnostics["stale_15m"] += 1
                return market, None
            if now_ms - close_ms >= DELIVERY_WINDOW * 1000:
                if diagnostics is not None: diagnostics["awaiting_next_close"] += 1
                return market, None
            if not volume_ratio(rows15) >= MIN_VOLUME_RATIO:
                if diagnostics is not None: diagnostics['volume_prefilter'] += 1
                return market, None
            if not any(sequence(rows15, side)[1] for side in ("LONG","SHORT")):
                if diagnostics is not None:
                    diagnostics["sequence_prefilter"] += 1
                return market, None
            rows1h, rows4h = await asyncio.gather(
                candles(session, market.coin, "1h", 17),
                candles(session, market.coin, "4h", 45),
            )
            for interval, bars, duration in (("1h", rows1h, 3_600_000), ("4h", rows4h, 14_400_000)):
                if not bars or bars[-1]["t"] != close_ms // duration * duration - duration:
                    if diagnostics is not None: diagnostics["stale_" + interval] += 1
                    return market, None
            if any(b["t"] - a["t"] != 900_000 for a, b in zip(rows15, rows15[1:])):
                if diagnostics is not None: diagnostics["incomplete_chart_history"] += 1
                return market, None
            signal = confirmed_signal(rows15, rows1h, rows4h, diagnostics)
            if signal:
                import hashlib
                import struct
                anchor = session_anchor(signal["candle"])
                digest = hashlib.sha256()
                for row in rows15:
                    digest.update(struct.pack(">6d", *(row[k] for k in ("t","o","h","l","c","v"))))
                signal.update(market=market.coin, size_decimals=market.size_decimals, first=rows15[0]["t"], anchor=anchor,
                              history_hash=digest.hexdigest(),
                              chart_id=hashlib.sha256(f"{market.coin}/{signal['candle']}/{signal['side']}".encode()).hexdigest()[:32])
            return market, signal
    except Exception as error:
        if diagnostics is not None: diagnostics['market_data_error'] += 1
        print(f"Market scan failed market={market.coin} error={type(error).__name__}", flush=True)
        return market, None


def fmt(value: float, size_decimals:int) -> str:
    from decimal import Decimal
    price = Decimal(str(value))
    places = max(0, min(6 - size_decimals, 4 - price.adjusted()))
    return format(price, f".{places}f")


async def send_push(session: aiohttp.ClientSession, market: Market, signal: dict) -> bool:
    if not valid_levels(signal):
        return False
    d = {"LONG":1,"SHORT":-1}.get(signal.get("side"),0)
    entry,stop=signal["entry"],signal["stop"]
    risk=d*(entry-stop)
    if not (entry>0 and .015-1e-10<=risk/entry<=.03+1e-10 and
            all(math.isclose(signal[f"tp{i}"],entry+d*(i+1)*risk) for i in (1,2,3))):
        return False
    title = f"PRIME TRADE ALERTS PRO · CONFIRMED ENTRY · {signal['side']} · {market.coin}"
    body = (
        f"ENTRY {fmt(signal['entry'], market.size_decimals)} | SL {fmt(signal['stop'], market.size_decimals)} | "
        f"TP1 {fmt(signal['tp1'], market.size_decimals)} | TP2 {fmt(signal['tp2'], market.size_decimals)} | "
        f"TP3 {fmt(signal['tp3'], market.size_decimals)} | {signal['quality']}/10 | VOL {signal['volume']:.2f}×"
    )
    if "candle" in signal:
        body += " | " + datetime.fromtimestamp(signal["candle"]/1000+900, timezone.utc).strftime("%m-%d %H:%M UTC")
    if DRY_RUN:
        if not await verify_fresh_signal(session, market, signal):
            return False
        print(title, body, flush=True)
        return True
    direct=bool(os.getenv('PUSH_STATUS_TOKEN')) and not os.getenv('PRIME_ORIGIN')
    if os.getenv('PRIME_ORIGIN') and os.getenv('PUSH_STATUS_TOKEN'):
        rows=[r for r in _history_cache.get((market.coin,'15m',13),[]) if signal['first']<=r['t']<=signal['candle']]
        if not rows or not await verify_fresh_signal(session,market,signal):
            return False
        return await stages.relay(signal,rows,body)
    if not direct and (not REST_KEY or not IPHONE_SUBSCRIPTION_ID):
        print("Push delivery unavailable: configure the original iPhone subscription and REST key", flush=True)
        return False
    archive=STATE_FILE.with_name("prime-history.sqlite3")
    if "history_hash" not in signal:
        return False
    rows=_history_cache.get((market.coin,"15m",13),[])
    snapshot=[row for row in rows if signal["first"]<=row["t"]<=signal["candle"]]
    if not await asyncio.to_thread(notification_archive.prepare,archive,signal,snapshot):
        return False
    if direct:
        import apple_push
        if not await verify_fresh_signal(session,market,signal):
            return False
        remaining=int(signal['candle']/1000+900+DELIVERY_WINDOW-time.time())
        if not 0<remaining<=DELIVERY_WINDOW:
            return False
        return await asyncio.to_thread(apple_push.signal,archive,signal['chart_id'],title,body,remaining)
    headers = {"Authorization": f"Key {REST_KEY}", "Content-Type": "application/json"}
    payload = {
        "app_id": APP_ID,
        "target_channel": "push",
        "include_subscription_ids": [IPHONE_SUBSCRIPTION_ID],
        "idempotency_key": str(uuid.UUID(signal["chart_id"], version=4)),
        "headings": {"en": title},
        "contents": {"en": body},
        "web_url": f"{APP_URL}confirmed.html?signal={signal['chart_id']}",
        "data": {"market": market.coin, **signal},
    }
    for attempt in range(4):
        if not await verify_fresh_signal(session, market, signal):
            return False
        # Expire queued pushes at the close of the same delivery window.
        remaining = int(signal["candle"]/1000 + 900 + DELIVERY_WINDOW - time.time())
        if remaining < 1 or remaining > DELIVERY_WINDOW:
            return False
        payload["ttl"] = remaining
        try:
            async with session.post(ONESIGNAL_API, headers=headers, json=payload, timeout=20) as response:
                if response.status < 300:
                    receipt = await response.json(content_type=None)
                    notification_id = receipt.get("id") if isinstance(receipt, dict) else None
                    recipients = receipt.get("recipients") if isinstance(receipt, dict) else None
                    if not notification_id or (recipients is not None and (type(recipients) is not int or recipients!=1)):
                        raise RuntimeError("OneSignal accepted request without a deliverable notification (no id or zero recipients)")
                    await asyncio.to_thread(notification_archive.acknowledge,archive,signal["chart_id"],notification_id)
                    print(f"OneSignal accepted: notification_id={notification_id} recipients={recipients if recipients is not None else 'unknown'} market={market.coin}", flush=True)
                    return True
                message = await response.text()
                if response.status not in (429, 500, 502, 503, 504) or attempt == 3:
                    raise RuntimeError(f"OneSignal {response.status}: {message}")
        except (aiohttp.ClientConnectionError, asyncio.TimeoutError):
            if attempt == 3:
                raise
        await asyncio.sleep(2 ** attempt)


def load_state() -> dict:
    try:
        state=json.loads(STATE_FILE.read_text())
        if not isinstance(state,dict):
            raise ValueError("Invalid receipt state")
        return state
    except FileNotFoundError:
        return {}


def record_acceptance(key, market, signal):
    """Private service-volume history. Provider acceptance does not prove device delivery."""
    with prime_db.transaction(STATE_FILE.with_name("prime-history.sqlite3")) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS accepted (
            event_key TEXT PRIMARY KEY, accepted_at INTEGER, symbol TEXT, signal TEXT)""")
        db.execute("INSERT OR IGNORE INTO accepted VALUES(?,?,?,?)",
                   (key, int(time.time()), market.coin, json.dumps(signal,allow_nan=False)))



def save_state(state: dict) -> None:
    temp = STATE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(state, separators=(",", ":")))
    temp.replace(STATE_FILE)


async def untouched_since_confirmation(session, market, signal):
    start = int(signal["candle"]) + 900_000
    now = int(time.time() * 1000)
    if not 0 <= now - start < DELIVERY_WINDOW * 1000:
        return False
    raw = await post(session, {"type": "candleSnapshot", "req": {
        "coin": market.coin, "interval": "1m", "startTime": start, "endTime": now,
    }})
    seen = set()
    for bar in raw:
        stamp = int(bar["t"])
        if stamp < start or stamp > now:
            continue
        if stamp in seen or stamp%60000 or bar.get("s")!=market.coin or bar.get("i")!="1m" or bar.get("T")!=stamp+59999:
            return False
        low, high = float(bar["l"]), float(bar["h"])
        if not 0 < low <= high or not math.isfinite(high):
            return False
        if signal["side"] == "LONG":
            if high >= signal["tp1"] or low <= signal["stop"]:
                return False
        elif low <= signal["tp1"] or high >= signal["stop"]:
            return False
        seen.add(stamp)
    received = int(time.time() * 1000)
    return (0 <= received - start < DELIVERY_WINDOW * 1000
            and received // 60_000 == now // 60_000
            and all(t in seen for t in range(start, received + 1, 60_000)))


def executable_quote_ok(book, market, signal, now_ms):
    """Check spread against the replay's per-side slippage allowance, then executable risk."""
    try:
        bid, ask = (float(level[0]["px"]) for level in book["levels"])
        if not (book["coin"] == market.coin and 0 <= now_ms-int(book["time"]) <= 15000
                and 0 < bid < ask < math.inf and (ask-bid)/(ask+bid) <= .0005):
            return False
        d = {"LONG":1, "SHORT":-1}[signal["side"]]
        price = ask if d == 1 else bid
        risk = d*(price-signal["stop"])/price
        return (.015-1e-10 <= risk <= .03+1e-10 and d*(signal["tp1"]-price)>0
                and abs(price-signal["entry"]) <= signal["max_drift"])
    except (KeyError,IndexError,TypeError,ValueError,OverflowError):
        return False


async def check_book(session, market, signal):
    started = int(time.time()*1000)
    book = await post(session, {"type":"l2Book","coin":market.coin})
    now = int(time.time()*1000)
    return (started//60000 == now//60000 and executable_quote_ok(book,market,signal,now))


async def verify_fresh_signal(session: aiohttp.ClientSession, market: Market, signal: dict) -> bool:
    """Fail closed on stale or unverifiable prices immediately before sending."""
    try:
        dex = market.coin.split(":", 1)[0] if ":" in market.coin else ""
        data = await metadata(session, dex)
        universe = data[0]["universe"]
        index = next(i for i, asset in enumerate(universe)
                     if (f"{dex}:{asset['name']}" if dex and ":" not in asset["name"] else asset["name"]) == market.coin
                     and not asset.get("isDelisted"))
        context = data[1][index]
        current = float(context.get("midPx") or context.get("markPx") or 0)
        notional = float(context.get("dayNtlVlm") or 0)
        age = time.time() * 1000 - (signal["candle"] + 900_000)
        eligible = (
            0 <= age < DELIVERY_WINDOW * 1000
            and math.isfinite(current) and current > 0
            and math.isfinite(notional) and notional >= MIN_24H_NOTIONAL
            and 100000 <= float(context.get("openInterest") or 0)*current < math.inf
            and math.isfinite(signal["max_drift"]) and signal["max_drift"] >= 0
            and abs(current - signal["entry"]) <= signal["max_drift"]
            # Match replay's entry risk bounds even when the quote is within drift.
            and .015-1e-10 <= abs(current - signal["stop"]) / current <= .03+1e-10
            and (signal["stop"] < current < signal["tp1"] if signal["side"] == "LONG"
                 else signal["tp1"] < current < signal["stop"])
        )
        minute = int(time.time()//60)
        if not eligible:
            signal['_blocked']='live price, drift, age, liquidity or risk'
            return False
        if not await untouched_since_confirmation(session, market, signal):
            signal['_blocked']='1m history incomplete or SL/TP1 touched'
            return False
        if not await check_book(session, market, signal):
            signal['_blocked']='order book age, spread, risk or drift'
            return False
        signal.pop('_blocked',None)
        return (int(time.time()//60) == minute
                and 0 <= time.time() - signal["candle"] / 1000 - 900 < DELIVERY_WINDOW)
    except Exception as error:
        print(f"Pre-send validation unavailable market={market.coin} error={type(error).__name__}", flush=True)
        return False


_dry_seen = {}


def has_current_history(market, interval, days):
    duration = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}[interval]
    rows = _history_cache.get((market.coin, interval, days))
    boundary = int(time.time() * 1000) // duration * duration
    return bool(rows and rows[-1]["t"] == boundary - duration)


_warm_cursor = 0


async def warm_trend_history(session, markets, remaining=20):
    global _warm_cursor
    # Use spare time between confirmation candles; never hold up the next scan.
    quarter_age = int(time.time()) % 900
    # Reserve the rolling REST budget for the upcoming confirmation candle.
    if RUN_ONCE or quarter_age < 60 or quarter_age >= 840:
        return
    budget = min(remaining, 20, 55 - time.time() % 60)
    if budget < 3:
        return
    offset = _warm_cursor % max(len(markets), 1)
    ordered = markets[offset:] + markets[:offset]
    ordered.sort(key=lambda m:m.coin not in _watches)
    _warm_cursor = offset + 5
    missing = [(m, interval, days) for m in ordered for interval, days in (("1h", 17), ("4h", 45))
               if not has_current_history(m, interval, days)]
    try:
        async with asyncio.timeout(budget):
            for market, interval, days in missing[:10]:
                await candles(session, market.coin, interval, days)
    except (TimeoutError, aiohttp.ClientError):
        return


_pending = {}
_scan_offset=0
SCAN_BUDGET=55

async def run_cycle() -> None:
    global _scan_offset, _watches, _watch_ready
    watch_db=STATE_FILE.with_name('watch-progress.sqlite3')
    if not _watch_ready and os.getenv('PRIME_ORIGIN'):
        try:
            _watches=await progression.recover(watch_db)
            _watch_ready=True
        except Exception as exc:
            print('Watch recovery unavailable',type(exc).__name__,flush=True)
    _directory_errors.clear()
    _cache_stats.clear()
    cycle_start = time.monotonic()
    connector = aiohttp.TCPConnector(limit=SCAN_CONCURRENCY)
    async with aiohttp.ClientSession(connector=connector, trust_env=True) as session:
        markets = await discover_markets(session)
        print(f"Discovered {len(markets)} active markets; ANT={[m.coin for m in markets if m.coin.split(':')[-1].upper() == 'ANT']}", flush=True)
        inventory = {}
        for m in markets:
            reasons = m.exclusions()
            inventory[m.coin] = dict(excluded=reasons,
                volume_usd=m.notional if math.isfinite(m.notional) else None,
                oi_usd=m.open_interest if math.isfinite(m.open_interest) else None)
        log_exclusions(inventory)
        markets = [m for m in markets if not inventory[m.coin]["excluded"]]
        _stream_markets.clear()
        _stream_markets.update(market.coin for market in markets)
        print(f"Scanning {len(markets)} liquid perpetual markets", flush=True)
        semaphore = asyncio.Semaphore(SCAN_CONCURRENCY)
        diagnostics = Counter()
        state = load_state() if not DRY_RUN else _dry_seen
        now = int(time.time())
        state = {key: value for key, value in state.items() if now - int(value) < 14 * 86_400}
        seen = set()
        candidates = sent = deferred = 0
        active = {}
        deadline=cycle_start+SCAN_BUDGET

        async def scan_and_dispatch(market):
            nonlocal candidates, sent, deferred
            # Bound read-only recovery only. Never cancel a provider write in flight.
            try:
                async with asyncio.timeout(max(0,deadline-time.monotonic())):
                    gates = Counter()
                    market, signal = await scan_market(session, semaphore, market, gates)
                    diagnostics.update(gates)
                    inventory[market.coin].update(
                        result="candidate" if signal else next(iter(gates), "unclassified"),
                        elapsed_s=round(time.monotonic()-cycle_start,3))
            except TimeoutError:
                inventory[market.coin]["result"]="deferred"
                deferred += 1
                diagnostics['deferred_deadline'] += 1
                return
            if market.coin=='BTC':
                print('BTC first gate',dict(gates),flush=True)
            watch_scope=os.getenv('EARLY_MARKETS','*').split(',')
            if (os.getenv('EARLY_PUSH')=='true' and os.getenv('PRIME_ORIGIN') and not signal
                    and ('*' in watch_scope or market.coin in watch_scope)):
                bars=_history_cache.get((market.coin,'15m',13),[])
                if bars and not market.exclusions():
                    try:
                        stamp=int(time.time()*1000)
                        side=stages.early(bars,stamp)
                        prior=_watches.get(market.coin)
                        if side and _watch_ready and (not prior or prior['candle']!=bars[-1]['t']):
                            async with asyncio.timeout(max(0,deadline-time.monotonic())):
                                async with market_slot(semaphore,market):
                                    hour=await candles(session,market.coin,'1h',17)
                            if progression.allow(hour,stamp,side,prior):
                                snap=stages.snapshot(bars,market,side)
                                if await stages.relay(snap,bars):
                                    if prior and prior['stage'] not in ('Provider accepted','Expired','Invalidated'):
                                        prior.update(stage='Invalidated',missing=['new EMA cross'])
                                        await asyncio.to_thread(progression.save,watch_db,prior)
                                    item=progression.watch(snap,int(time.time()*1000))
                                    _watches[market.coin]=item
                                    await asyncio.to_thread(progression.save,watch_db,item)
                    except Exception as error:
                        print('Watch relay failed',market.coin,type(error).__name__,flush=True)
            # Carry a verified setup across the next quarter only for 30m validity.
            # Require current closed history and reject any intervening invalidation.
            if DELIVERY_WINDOW > 900:
                now = int(time.time()*1000)
                if signal:
                    _pending[market.coin] = signal
                elif market.coin in _pending:
                    prior = _pending[market.coin]
                    if now >= prior["expires_at"]:
                        del _pending[market.coin]
                    elif has_current_history(market, "15m", 13):
                        bars = _history_cache[(market.coin, "15m", 13)]
                        if bars[-1]["t"] == prior["confirmed_at"] and len(bars) >= 110:
                            d = 1 if prior["side"] == "LONG" else -1
                            prices = [r["c"] for r in bars]
                            if (d*(ema(prices,9)[-1]-ema(prices,21)[-1]) > 0
                                    and abs(prices[-1]-prior["entry"]) <= prior["max_drift"]):
                                signal = prior
                            else:
                                del _pending[market.coin]
            if not signal:
                return
            key = f"{market.coin}:{signal['side']}:{signal.get('breakout',signal['candle'])}"
            if key in seen:
                return
            seen.add(key)
            info=inventory[market.coin]
            info.update(side=signal['side'],quality=signal['quality'],delivery='Live verification')
            if key in state:
                info['delivery']='Dry run' if DRY_RUN else 'Provider accepted'
                # Never resend. Recheck a previously accepted entry before displaying it.
                if not DRY_RUN and valid_levels(signal):
                    try:
                        async with asyncio.timeout(max(0,deadline-time.monotonic())):
                            if await verify_fresh_signal(session,market,signal):
                                active[key]=dict(signal,verified_ms=int(time.time()*1000))
                    except TimeoutError:
                        diagnostics["quote_timeout"] += 1
                return
            candidates += 1
            try:
                print(f"Alert attempt market={market.coin} candle_close_to_attempt_s={time.time() - signal['candle'] / 1000 - 900:.3f}", flush=True)
                if not await send_push(session, market, signal):
                    info['failure']=[signal.pop('_blocked','sender did not accept')]
                    return
                info['delivery']='Dry run' if DRY_RUN else 'Provider accepted'
                _pending.pop(market.coin, None)
                sent += 1
                if not DRY_RUN and valid_levels(signal):
                    active[key]=dict(signal,verified_ms=int(time.time()*1000))
                state[key] = int(time.time())
                if DRY_RUN:
                    _dry_seen.clear()
                    _dry_seen.update(state)
                else:
                    try:
                        await asyncio.to_thread(record_acceptance,key,market,signal)
                    except (sqlite3.Error,ValueError,TypeError) as error:
                        print(f"History persistence failed: {type(error).__name__}",flush=True)
                    save_state(state)
                    print(f"Accepted market={market.coin} latency_s={time.time() - signal['candle'] / 1000 - 900:.1f}", flush=True)
            except Exception as error:
                info["failure"]=["delivery error: "+type(error).__name__]
                print(f"Alert delivery failed market={market.coin} error={type(error).__name__}", flush=True)

        # Ready stream-backed markets must not queue behind historical REST recovery.
        offset=_scan_offset%max(len(markets),1)
        markets=markets[offset:]+markets[:offset]
        markets.sort(key=lambda m: (not has_current_history(m, "15m", 13),
                                    not has_current_history(m, "1h", 17),
                                    not has_current_history(m, "4h", 45)))
        await asyncio.gather(*(scan_and_dispatch(market) for market in markets))
        _scan_offset=(offset+max(1,len(markets)-deferred)) if deferred else 0
        progress=[]
        stamp=int(time.time()*1000)
        for coin,w in list(_watches.items()):
            try:
                progression.advance(w,_history_cache,inventory,stamp)
                await asyncio.to_thread(progression.save,watch_db,w)
                if w['stage']=='Expired':
                    del _watches[coin]
                elif w['stage'] not in ('Provider accepted','Invalidated'):
                    progress.append(w)
                elif stamp>=w['candle']+progression.Q+progression.LIFE:
                    del _watches[coin]
            except Exception as exc:
                print('Watch update failed',coin,type(exc).__name__,flush=True)
        elapsed = time.monotonic()-cycle_start
        report = dict(at_ms=int(time.time()*1000),duration_s=round(elapsed,3),
                      directory_errors=list(_directory_errors),eligible=len(markets),
                      deferred=deferred,dry=DRY_RUN,markets=inventory,
                      window_s=DELIVERY_WINDOW,setups=progress,signals=list(active.values()))
        try:
            path = STATE_FILE.with_name("scan-coverage.json")
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(report,allow_nan=False))
            temp.replace(path)
        except OSError as exc:
            print("Coverage write failed",type(exc).__name__,flush=True)
        print(f"Recovery deferred={deferred}",flush=True)
        print(f"Candle cache {dict(_cache_stats)}", flush=True)
        try:
            await asyncio.to_thread(cloud_history.record_scan,STATE_FILE.with_name("prime-history.sqlite3"),len(markets),deferred,DRY_RUN,candidates)
            print("Private scan history saved",flush=True)
        except sqlite3.Error as exc:
            print("History unavailable",type(exc).__name__,flush=True)
        print(f"Scan duration_s={time.monotonic() - cycle_start:.3f}", flush=True)
        print(f"Scan gate breakdown (first failed gate): {json.dumps(dict(diagnostics), sort_keys=True)}", flush=True)
        print(f"Confirmed fresh signal candidates: {candidates} {'dry_run_matches' if DRY_RUN else 'accepted'}={sent}", flush=True)
        if _history_cache:
            await warm_trend_history(session, markets, cycle_start+55-time.monotonic())


async def scan_loop() -> None:
    while True:
        started = time.time()
        next_minute = time.monotonic() + SCAN_INTERVAL
        print(f"Scan started unix_s={started:.3f}", flush=True)
        try:
            await run_cycle()
        except Exception as error:
            print(f"Scan failed: {error}", flush=True)
            if RUN_ONCE:
                raise
        if RUN_ONCE:
            return
        await asyncio.sleep(max(0, next_minute - time.monotonic()))


async def resolve_phone():
    # Reuse the owner's verified, unique subscription marker from prime-checks.
    # Never print a device identifier, fall back to an audience, or send a probe.
    global IPHONE_SUBSCRIPTION_ID
    if not IPHONE_SUBSCRIPTION_ID and REST_KEY:
        from tools.check_prime_iphone import registered_phone
        try:
            IPHONE_SUBSCRIPTION_ID = await asyncio.wait_for(
                asyncio.to_thread(registered_phone, "581dc177", APP_ID, REST_KEY),30)
        except Exception as exc:
            print(f"iPhone lookup unavailable: {type(exc).__name__}",flush=True)
    print(f"iPhone target resolved={bool(IPHONE_SUBSCRIPTION_ID and REST_KEY)} dry_run={DRY_RUN}",flush=True)


async def main() -> None:
    await cloud_history.start(STATE_FILE.with_name("prime-history.sqlite3"))
    await resolve_phone()
    import push_control
    archive_path=STATE_FILE.with_name("prime-history.sqlite3")
    worker=await notification_archive.start_worker(archive_path,DRY_RUN,bool(IPHONE_SUBSCRIPTION_ID and REST_KEY))
    if worker:
        await push_control.controlled_test(archive_path,DRY_RUN,APP_ID,REST_KEY,IPHONE_SUBSCRIPTION_ID,APP_URL)
    if worker and DRY_RUN and os.getenv('PRIME_SENDER_ONLY') == 'true':
        until=os.getenv('ENTRY_PROBE_UNTIL','0')
        if until.isdigit() and 0<int(until)-time.time()<=1200:
            import apple_push
            for code,side in [('6142','LONG'),('6143','SHORT')]:
                try:
                    await asyncio.to_thread(apple_push.paired_probe,archive_path,code,side)
                except Exception as exc:
                    print('Probe failed',side,type(exc).__name__,flush=True)
        if os.getenv('PAIRED_PROBE'):
            import apple_push
            await asyncio.to_thread(apple_push.paired_probe,archive_path,os.environ['PAIRED_PROBE'])
        if os.getenv("PRIME_CHART_TEST_UNTIL"):
            import chart_test
            await asyncio.to_thread(chart_test.run,archive_path,DRY_RUN)
        print("Private push and archive ready, duplicate dry scanner disabled",flush=True)
        try:
            await asyncio.Event().wait()
        finally:
            await worker.cleanup()
        return
    if RUN_ONCE:
        await scan_loop()
        return
    import ledger
    async def outcomes():
        async with aiohttp.ClientSession(trust_env=True) as session:
            await ledger.worker(STATE_FILE.with_name("prime-history.sqlite3"),lambda body: post(session,body))
    replay_task=asyncio.create_task(outcomes())
    stream = asyncio.create_task(stream_candles())
    try:
        await scan_loop()
    finally:
        replay_task.cancel()
        stream.cancel()
        await asyncio.gather(replay_task,return_exceptions=True)
        with suppress(asyncio.CancelledError):
            await stream


if __name__ == "__main__":
    with STATE_FILE.with_name(STATE_FILE.name + ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Scanner already active for this state file", flush=True)
        else:
            asyncio.run(main())

