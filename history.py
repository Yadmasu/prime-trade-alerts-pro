"""Read-only private history. No notification credentials or recipient identifiers."""
import prime_db
import asyncio, hmac, os, sqlite3, json, time
from aiohttp import web

def record_scan(path, markets, deferred, dry, candidates):
    with prime_db.transaction(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS scans (at INTEGER PRIMARY KEY, markets INTEGER, deferred INTEGER, dry INTEGER, candidates INTEGER)")
        now=int(time.time())
        db.execute("INSERT OR REPLACE INTO scans VALUES (?,?,?,?,?)",(now,markets,deferred,int(dry),candidates))
        db.execute("DELETE FROM scans WHERE at < ?",(now-604800,))

def latest(path):
    with prime_db.transaction(path) as db:
        db.row_factory=sqlite3.Row
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        scans=[dict(x) for x in db.execute("SELECT * FROM scans ORDER BY at DESC LIMIT 10")] if 'scans' in tables else []
        events=[]
        outcomes = {}
        if {"replay_outcomes","accepted"} <= tables:
            outcomes = {r["event_key"]: dict(as_of_ms=r["as_of_ms"], outcome=json.loads(r["result"]), basis="provider_acceptance_replay_not_actual_fill") for r in db.execute("SELECT event_key,as_of_ms,result FROM replay_outcomes WHERE event_key IN (SELECT event_key FROM accepted ORDER BY accepted_at DESC LIMIT 100)")}
        if 'accepted' in tables:
            for row in db.execute("SELECT * FROM accepted ORDER BY accepted_at DESC LIMIT 100"):
                signal=json.loads(row["signal"])
                expiry = signal.get("expires_at")
                status = "Expired" if expiry and time.time()*1000>=expiry else signal.get("status")
                events.append(dict(status=status,at=row["accepted_at"],symbol=row["symbol"],event_key=row["event_key"],replay=outcomes.get(row["event_key"]),**{k:signal.get(k) for k in ("quality","chart_id","confirmed_at","expires_at","side","entry","stop","tp1","tp2","tp3")}))
        return dict(scans=scans,provider_accepted=events)

def application(path,token):
    async def get(request):
        if len(token)<32 or not hmac.compare_digest(request.headers.get("Authorization","").encode(),("Bearer "+token).encode()):
            raise web.HTTPUnauthorized()
        return web.json_response(await asyncio.to_thread(latest,path),headers={"Cache-Control":"private, no-store"})
    app=web.Application(client_max_size=8192)
    app.router.add_get("/api/history",get)
    return app

async def start(path):
    token=os.environ.get("PRIME_HISTORY_TOKEN","").strip()
    origin=os.getenv("PRIME_ORIGIN","")
    if len(token)<32 and not origin:
        return
    app=application(path,token)
    if origin:
        import portal
        portal.install(app,path,origin)
    runner=web.AppRunner(app,access_log=None)
    await runner.setup()
    await web.TCPSite(runner,'0.0.0.0',int(os.getenv("PORT","8080"))).start()
    print("HTTP ready", "history_token_valid=",len(token)>=32,flush=True)
    return runner


def receipt(path, chart_id):
    """Only called after portal authentication. Older receipts predate market field."""
    with prime_db.transaction(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='accepted'").fetchone():
            return None
        row = db.execute("SELECT symbol,signal FROM accepted WHERE json_extract(signal,'$.chart_id')=? LIMIT 1",
                         (chart_id,)).fetchone()
        if row:
            return dict(json.loads(row[1]), market=row[0])
