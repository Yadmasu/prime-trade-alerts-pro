"""Read-only private history. No notification credentials or recipient identifiers."""
import hmac, os, sqlite3, json, time
from aiohttp import web

def record_scan(path, markets, deferred, dry, candidates):
    with sqlite3.connect(path,timeout=1) as db:
        db.execute("CREATE TABLE IF NOT EXISTS scans (at INTEGER PRIMARY KEY, markets INTEGER, deferred INTEGER, dry INTEGER, candidates INTEGER)")
        now=int(time.time())
        db.execute("INSERT OR REPLACE INTO scans VALUES (?,?,?,?,?)",(now,markets,deferred,int(dry),candidates))
        db.execute("DELETE FROM scans WHERE at < ?",(now-604800,))

def latest(path):
    with sqlite3.connect(path,timeout=1) as db:
        db.row_factory=sqlite3.Row
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        scans=[dict(x) for x in db.execute("SELECT * FROM scans ORDER BY at DESC LIMIT 10")] if 'scans' in tables else []
        events=[]
        outcomes = {}
        if "replay_outcomes" in tables:
            outcomes = {r["event_key"]: dict(as_of_ms=r["as_of_ms"], outcome=json.loads(r["result"]), basis="provider_acceptance_replay_not_actual_fill") for r in db.execute("SELECT event_key,as_of_ms,result FROM replay_outcomes")}
        if 'accepted' in tables:
            for row in db.execute("SELECT * FROM accepted ORDER BY accepted_at DESC LIMIT 100"):
                signal=json.loads(row["signal"])
                events.append(dict(at=row["accepted_at"],symbol=row["symbol"],event_key=row["event_key"],replay=outcomes.get(row["event_key"]),**{k:signal.get(k) for k in ("side","entry","stop","tp1","tp2","tp3")}))
        return dict(scans=scans,provider_accepted=events)

def application(path,token):
    async def get(request):
        if len(token)<32 or not hmac.compare_digest(request.headers.get("Authorization","").encode(),("Bearer "+token).encode()):
            raise web.HTTPUnauthorized()
        return web.json_response(latest(path),headers={"Cache-Control":"private, no-store"})
    app=web.Application()
    app.router.add_get("/api/history",get)
    return app

async def start(path):
    token=os.environ.get("PRIME_HISTORY_TOKEN","").strip()
    if len(token)<32:
        return
    runner=web.AppRunner(application(path,token),access_log=None)
    await runner.setup()
    await web.TCPSite(runner,'0.0.0.0',int(os.getenv("PORT","8080"))).start()
    return runner
