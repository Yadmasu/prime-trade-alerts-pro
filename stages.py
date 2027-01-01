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

def aligned_watch(rows,hours,now):
    from scanner import ema
    side = early(rows,now)
    if not side or not hours or len(hours)<110:
        return None
    if not valid_hour(hours,now):
        return None
    prices = [r["c"] for r in hours]
    d = 1 if side=="LONG" else -1
    if d*prices[-1] > d*ema(prices,9)[-1] > d*ema(prices,21)[-1]:
        return side


def valid_hour(hours,now):
    return (hours[-1]["t"] == (now//3600000-1)*3600000
            and all(b["t"]-a["t"]==3600000 for a,b in zip(hours,hours[1:]))
            and all(all(math.isfinite(r[k]) for k in "ohlcv") and
                    0<r["l"]<=min(r["o"],r["c"])<=max(r["o"],r["c"])<=r["h"]
                    and r["v"]>=0 for r in hours))


def snapshot(rows, market, side):
    import hashlib,struct
    stamp=rows[-1]['t']
    digest=hashlib.sha256()
    for row in rows:
        digest.update(struct.pack(">6d", *(row[k] for k in ("t","o","h","l","c","v"))))
    return dict(kind='early',market=market.coin,side=side,candle=stamp,first=rows[0]['t'],
                size_decimals=market.size_decimals,history_hash=digest.hexdigest(),
                chart_id=hashlib.sha256(f"watch/{market.coin}/{stamp}/{side}".encode()).hexdigest()[:32])

def receive(path,data):
    import os,time,notification_archive as archive,apple_push
    from entry_rules import valid_levels
    if os.getenv('AUTO_TRADE')!='false': return False
    s,rows=data['signal'],data['rows']
    side=s['side']
    coin=s['market']
    now=int(time.time()*1000)
    if side not in ('LONG','SHORT') or not rows or rows[-1]['t']!=s['candle']:return False
    watch=s.get('kind')=='early'
    ttl=int((s['candle']+1800000-now)/1000)
    if not 0<ttl<=900:return False
    if watch:
        from scanner import Market
        if os.getenv('EARLY_PUSH')!='true' or aligned_watch(rows,data.get("hours",[]),now)!=side:return False
        if s!=snapshot(rows,Market(coin,0,0,s['size_decimals']),side):return False
        title=f'PRIME · EARLY SETUP · {side} · {coin}'
        body='15m EMA 9/21 cross · 1H aligned · WATCH ONLY · Wait for confirmed entry.'
    else:
        if os.getenv('ALERTS_VERIFIED')!='true' or not valid_levels(s) or s.get('status')!='Active':return False
        ttl=min(ttl,int((s['expires_at']-now)/1000))
        if ttl<=0:return False
        title=f'PRIME · CONFIRMED ENTRY · {side} · {coin}'
        body=data['body']
    if not archive.prepare(path,s,rows):return False
    ok=apple_push.signal(path,s['chart_id'],title,body,ttl)
    print(title,'accepted=',ok,flush=True)
    return ok

async def relay(signal,rows,body='',hours=None):
    import notification_archive
    return bool(await notification_archive.lookup(None,control='stage',payload=dict(signal=signal,rows=rows,body=body,hours=hours)))

async def watch(market,rows,seen,hours=()):
    import time
    side=aligned_watch(rows,hours,int(time.time()*1000))
    if not side or seen.get(market.coin)==rows[-1]['t']:return
    if await relay(snapshot(rows,market,side),rows,hours=hours):
        seen[market.coin]=rows[-1]['t']

