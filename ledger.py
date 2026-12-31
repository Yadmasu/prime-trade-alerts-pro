"""Private signal simulations, never broker fills. Run outside the critical scan path."""
import prime_db
import asyncio,json,sqlite3,time
from math import isfinite
from outcome_store import record_replay

def pending(path):
    with prime_db.transaction(path) as db:
        tables={x[0] for x in db.execute("select name from sqlite_master where type='table'")}
        if 'accepted' not in tables:
            return []
        db.execute('CREATE TABLE IF NOT EXISTS replay_outcomes(event_key TEXT PRIMARY KEY,as_of_ms INTEGER NOT NULL,result TEXT NOT NULL)')
        db.execute("DELETE FROM replay_outcomes WHERE event_key NOT IN (SELECT event_key FROM accepted)")
        return db.execute("""SELECT a.event_key,a.symbol,a.accepted_at FROM accepted a LEFT JOIN replay_outcomes r USING(event_key)
          WHERE r.result IS NULL OR (json_extract(r.result,'$.status') NOT IN ('TP3','SL','AMBIGUOUS') AND r.as_of_ms-a.accepted_at*1000<=300000000)
          ORDER BY coalesce(r.as_of_ms,0),a.accepted_at DESC LIMIT 5""").fetchall()

async def update(path,fetch,now):
    end=now//60000*60000
    for key,symbol,ts in await asyncio.to_thread(pending,path):
        start=(ts//60+1)*60000
        if end<=start: continue
        # Snapshot API retains at most 5000 one-minute bars. Never bridge a gap.
        if end-start>4999*60000:
            await asyncio.to_thread(record_replay,path,key,[],end)
            continue
        bars=await fetch(dict(type='candleSnapshot',req=dict(coin=symbol,interval='1m',startTime=start,endTime=end-1)))
        if not isinstance(bars,list) or any(b.get('s')!=symbol or b.get('i')!='1m' or b['T']!=b['t']+59999 for b in bars):
            raise ValueError('snapshot identity')
        await asyncio.to_thread(record_replay,path,key,bars,end)

async def worker(path,fetch):
    while True:
        try:
            await update(path,fetch,int(time.time()*1000))
        except Exception as e:
            print("Outcome refresh failed",type(e).__name__,flush=True)
        await asyncio.sleep(120)

def stats(events,bps=20):
    if not isfinite(bps) or bps<0: raise ValueError('costs')
    closed=[]
    for e in events:
        r=(e.get('replay') or {}).get('outcome',{})
        if r.get('status') not in ('SL','TP3'): continue
        risk=abs(e['entry']-e['stop'])
        fee=e['entry']*bps/10000/risk
        gain=-1 if r['status']=='SL' else abs(e['tp3']-e['entry'])/risk
        closed.append((r['at'],gain-fee,fee))
    net=peak=dd=fees=0
    for _,v,c in sorted(closed):
        fees+=c
        net+=v
        peak=max(peak,net)
        dd=max(dd,peak-net)
    return dict(sample=len(events),closed=len(closed),wins=sum(v>0 for _,v,_ in closed),
        losses=sum(v<0 for _,v,_ in closed),net_r=net if closed else None,
        max_drawdown_r=dd if closed else None,cost_r=fees if closed else None,cost_bps=bps)
