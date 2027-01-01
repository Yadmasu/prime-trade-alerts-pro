"""Closed-bar progress for watch alerts. Only scanner.confirmed_signal may authorize a candidate."""
import json, math, time
import prime_db
from entry_rules import sequence, structure_ok, stop_for, clear_path

Q=900000
# Keep a watch through one full 4h trend bar. Entry expiry remains independent.
LIFE=16*Q

def trend(rows,d):
    from scanner import ema
    p=[r['c'] for r in rows]
    return len(p)>=95 and d*p[-1]>d*ema(p,9)[-1]>d*ema(p,21)[-1]

def allow(hour,now,side,prior):
    d=1 if side=='LONG' else -1
    return (len(hour)>=95 and complete_frames_check(hour,3600000,now) and trend(hour,d)
            and (not prior or (prior['side']!=side and now-prior['sent']>=Q)
                 or (prior['side']==side and prior['candle']!=now//Q*Q-Q)))

def complete_frames_check(rows,step,now):
    return bool(rows and rows[-1]['t']==now//step*step-step and
        all((not i or r['t']==rows[i-1]['t']+step) and
        all(math.isfinite(r[k]) for k in 'ohlcv') and
        0<r['l']<=min(r['o'],r['c'])<=max(r['o'],r['c'])<=r['h'] and r['v']>=0
        for i,r in enumerate(rows)))

def describe(m,h,f,side,now):
    from scanner import ema,atr,volume_ratio,MIN_VOLUME_RATIO,opening_range_and_vwap
    d=1 if side=='LONG' else -1
    if len(m)<110 or not complete_frames_check(m,Q,now):
        return dict(stage='Data',quality=None,missing=['fresh continuous 15m candles'])
    prices=[r['c'] for r in m]
    a,b=ema(prices,9),ema(prices,21)
    if not d*(a[-1]-b[-1])>0:
        return dict(stage='Invalidated',quality=None,missing=['EMA reversed'])
    missing=[]
    hour=len(h)>=95 and complete_frames_check(h,4*Q,now)
    four=len(f)>=95 and complete_frames_check(f,16*Q,now)
    if not hour or not trend(h,d): missing.append('1H trend' if hour else '1H data')
    if not four or not trend(f,d): missing.append('4H trend' if four else '4H data')
    stage='Trend' if missing else ''
    j,held=sequence(m,side)
    if j is None:
        stage=stage or 'Breakout'
        missing.append('six-bar breakout')
    else:
        if any(d*(x-y)<=0 for x,y in zip(a[j:],b[j:])):
            stage=stage or 'Breakout'
            missing.append('EMA alignment since break')
        for bars,step,ok in [(h,4*Q,hour),(f,16*Q,four)]:
            if ok:
                for k in range(len(bars)-1,-1,-1):
                    if not trend(bars[:k+1],d):
                        missing.append(f'{step//(4*Q)}H trend since break')
                        stage=stage or 'Breakout'
                        break
                    if bars[k]['t']+step<=m[j]['t']+Q:break
        if not held:
            stage=stage or 'Retest'
            missing.append('held retest before close')
    v=volume_ratio(m)
    e=prices[-1]
    body=d*(e-m[-1]['o'])
    ar=atr(m)
    vol=math.isfinite(v) and v>=MIN_VOLUME_RATIO and ar>0
    close=body>0 and d*(e-a[-1])>0
    if not vol:missing.append(f'volume ≥ {MIN_VOLUME_RATIO:g}× and positive ATR')
    if not close:missing.append('directional close beyond EMA9')
    if not vol or not close:stage=stage or 'Volume / close'
    stop=stop_for(h,side,e,atr(h)) if hour else None
    if hour and stop is None:missing.append('stop bounds' if structure_ok(h,side) else '1H structure')
    if stop and not clear_path(h,side,e,e+2*(e-stop)):missing.append('24h clearance')
    opening=opening_range_and_vwap(m)
    if not opening:missing.append('opening range / VWAP data')
    score=None
    if opening and hour and four:
        hi,lo,vwap=opening
        # Provisional points until the five core checks pass. Never used for dispatch.
        score=sum([trend(h,d) and trend(f,d),True,j is not None,held,vol and close,
                   2*int(d*(e-vwap)>0),d*(e-(hi if d==1 else lo))>0,body>=.2*ar,v>=2])
        if score<8:missing.append('quality ≥ 8')
    return dict(stage=stage or ('Safety / quality' if missing else 'Live verification'),
                quality=score,missing=missing)

def save(path,item):
    with prime_db.transaction(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS watch_log(id TEXT, at INTEGER, payload TEXT, PRIMARY KEY(id,at))')
        raw=json.dumps(item,sort_keys=True,allow_nan=False)
        last=db.execute('SELECT payload FROM watch_log WHERE id=? ORDER BY at DESC LIMIT 1',(item['id'],)).fetchone()
        if not last or last[0]!=raw:
            db.execute('INSERT OR REPLACE INTO watch_log VALUES(?,?,?)',(item['id'],time.time_ns(),raw))
            print('Watch progress',raw,flush=True)

def restore(path):
    with prime_db.transaction(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='watch_log'").fetchone():return {}
        return {r['market']:r for raw, in db.execute('SELECT payload FROM watch_log WHERE at IN (SELECT max(at) FROM watch_log GROUP BY id) ORDER BY at') if
                (r:=json.loads(raw))['candle']+Q+LIFE>time.time()*1000}

def watch(s,sent):
    return dict(id=s['chart_id'],market=s['market'],side=s['side'],candle=s['candle'],
                sent=sent,stage='Trend',quality=None,missing=['scan'])

def advance(w,cache,inventory,now):
    coin=w['market']
    info=inventory.get(coin,{})
    if w['stage'] in ('Invalidated','Provider accepted','Expired'):return
    if now>=w['candle']+Q+LIFE:
        w.update(stage='Expired',missing=['watch window ended']);return
    if info.get('excluded') or not info or info.get('result')=='deferred':
        w.update(stage='Data',quality=None,missing=info.get('excluded') or ['scan deferred or unavailable']);return
    m,h,f=[cache.get((coin,i,n),[]) for i,n in [('15m',13),('1h',17),('4h',45)]]
    w.update(describe(m,h,f,w['side'],now))
    if m:w['evaluated']=m[-1]['t']
    if info.get('delivery') and info.get('side')==w['side']:
        w.update(stage=info['delivery'],missing=info.get('failure',[]),quality=info['quality'])
    elif w['stage']=='Live verification':
        w['missing']=[info.get('result','verification pending')]

async def recover(path):
    import notification_archive,asyncio
    active=await asyncio.to_thread(restore,path)
    before=None
    try:
        for _ in range(10):
            page=await notification_archive.lookup(path,before=before)
            for event in page['events']:
                if event['at']*1000+LIFE+Q<time.time()*1000:return active
                s=event['signal']
                if s.get('kind')!='early' or s['candle']+Q+LIFE<=time.time()*1000:continue
                old=active.get(s['market'])
                if not old or old['candle']<s['candle']:
                    item=watch(s,event['at']*1000)
                    await asyncio.to_thread(save,path,item)
                    active[s['market']]=item
            before=page.get('before')
            if not before:break
    except Exception as exc:
        print('Watch archive recovery',type(exc).__name__,flush=True)
    return active
