"""Watch the selected 15-minute perpetual markets for closed-candle EMA crosses."""
import json
import math
import os
import sys
import time
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

COINS = ("xyz:SP500", "xyz:EUR", "xyz:GBP", "xyz:JPY", "BTC", "xyz:XYZ100",
         "xyz:GOLD", "xyz:SILVER", "ETH")
BAR = 900_000
STATE = Path("ema_watch_delivery.json")


def post(url, payload, headers=None):
    request = Request(url, json.dumps(payload).encode(), {
        "Content-Type": "application/json", **(headers or {})})
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def closed_cross(rows, now):
    end = now // BAR * BAR
    prices = {int(row["t"]): float(row["c"]) for row in rows if int(row["t"]) < end}
    # Seed both EMAs well before the latest two closed bars.
    times = range(end - 180 * BAR, end, BAR)
    if not all(t in prices and math.isfinite(prices[t]) and prices[t] > 0 for t in times):
        raise ValueError("Incomplete closed candle history")
    fast = slow = prices[times[0]]
    for t in times[1:]:
        previous = fast - slow
        fast += (prices[t] - fast) * 2 / 10
        slow += (prices[t] - slow) * 2 / 22
    if previous <= 0 and fast > slow:
        return end, "UP"
    if previous >= 0 and fast < slow:
        return end, "DOWN"


def deliver(channel, target, coin, end, side):
    title = f"EMA CROSS {side} · {coin} · 15m"
    body = f"EMA9 crossed EMA21 · {time.strftime('%H:%M UTC', time.gmtime(end / 1000))} close · Watch alert"
    if channel == "iphone":
        receipt = post("https://api.onesignal.com/notifications", {
            "app_id": os.getenv("ONESIGNAL_APP_ID", "79e44e90-939e-4b66-ab64-4012c91d044a"), "target_channel": "push",
            "included_segments": ["Total Subscriptions"],
            "idempotency_key": str(uuid.UUID(bytes=uuid.uuid5(uuid.NAMESPACE_URL, f"ema-watch/{coin}/{end}").bytes, version=4)),
            "headings": {"en": title}, "contents": {"en": body},
        }, {"Authorization": "Key " + os.environ["ONESIGNAL_REST_API_KEY"]})
        if not receipt.get("id") or receipt.get("recipients") == 0:
            raise RuntimeError("No deliverable push receipt")
    else:
        url = "https://api.telegram.org/bot" + os.environ["TELEGRAM_BOT_TOKEN"] + "/sendMessage"
        receipt = post(url, {"chat_id": target, "text": title + "\n" + body})
        if not receipt.get("ok") or not receipt.get("result", {}).get("message_id"):
            raise RuntimeError("No Telegram receipt")


def main(channel):
    if channel == "iphone":
        targets = ["iphone"]
    else:
        chats = os.getenv("TELEGRAM_CHAT_IDS") or os.getenv("TELEGRAM_CHAT_ID", "")
        targets = list(dict.fromkeys(c.strip() for c in chats.split(",") if c.strip()))
        if not targets or not os.getenv("TELEGRAM_BOT_TOKEN"):
            raise SystemExit("Whale alert destination unavailable")
    if channel == "iphone" and not os.getenv("ONESIGNAL_REST_API_KEY"):
        raise SystemExit("Push destination unavailable")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    failures = 0
    for coin in COINS:
        try:
            now = int(time.time() * 1000)
            rows = post("https://api.hyperliquid.xyz/info", {"type": "candleSnapshot", "req": {
                "coin": coin, "interval": "15m", "startTime": now - 182 * BAR, "endTime": now}})
            event = closed_cross(rows, now)
            if event:
                end, side = event
                for target in targets:
                    key = f"{coin}/{target}"
                    if state.get(key, 0) >= end or time.time() * 1000 >= end + BAR:
                        continue
                    try:
                        deliver(channel, target, coin, end, side)
                        state[key] = end
                        tmp = STATE.with_suffix(".tmp")
                        tmp.write_text(json.dumps(state))
                        tmp.replace(STATE)
                        print(f"{channel} accepted {coin} {side}", flush=True)
                    except Exception as error:
                        failures += 1
                        print(f"{coin} delivery failed: {type(error).__name__}", flush=True)
        except Exception as error:
            failures += 1
            print(f"{coin} scan failed: {type(error).__name__}", flush=True)
        time.sleep(0.8)
    if failures:
        raise SystemExit(f"{failures} scan or delivery errors")


if __name__ == "__main__":
    import fcntl
    channel = sys.argv[1]
    if channel not in {"iphone", "telegram"}:
        raise SystemExit("Expected iphone or telegram")
    STATE = Path(f"ema_watch_{channel}.json")
    lock = STATE.with_suffix(".lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    while True:
        try:
            main(channel)
        except SystemExit:
            if "--continuous" not in sys.argv:
                raise
            print("Watch cycle incomplete", flush=True)
        if "--continuous" not in sys.argv:
            break
        time.sleep(max(1, 902 - time.time() % 900))
