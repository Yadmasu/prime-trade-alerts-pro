"""Invite-only staging. Run python portal.py DB USER to set/reset a password locally."""
from aiohttp import web
from pathlib import Path
import hashlib,hmac,secrets,sqlite3,time,asyncio,re,os
from contextlib import closing

def connect(path):
    db=sqlite3.connect(path,isolation_level=None)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS members(name TEXT PRIMARY KEY,salt BLOB,hash BLOB,plan TEXT DEFAULT 'preview' CHECK(plan IN ('preview','suspended')));
    CREATE TABLE IF NOT EXISTS sessions(id BLOB PRIMARY KEY,name TEXT,expires INTEGER);
    """)
    return db

def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=2**15,r=8,p=3,maxmem=67108864)

def provision(path,name,password):
    if not re.fullmatch('[a-z0-9_-]{3,48}',name) or not 14<=len(password)<=128:
        raise ValueError('Use a lowercase account ID and 14–128 characters for the password.')
    salt=secrets.token_bytes(16)
    digest=derive(password,salt)
    with closing(connect(Path(path).with_suffix(".members.sqlite3"))) as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('INSERT INTO members(name,salt,hash) VALUES (?,?,?) ON CONFLICT(name) DO UPDATE SET salt=excluded.salt,hash=excluded.hash',(name,salt,digest))
        db.execute('DELETE FROM sessions WHERE name=?',(name,))
        db.commit()

def install(app,path,origin):
    import history,ledger
    from urllib.parse import urlsplit
    u=urlsplit(origin)
    if u.scheme!='https' or not u.hostname or u.netloc!=u.hostname or u.path or u.query or u.fragment:
        raise ValueError('Require canonical HTTPS origin')
    accounts=Path(path).with_suffix('.members.sqlite3')
    connect(accounts).close()
    cookie='__Host-prime'
    attempts=[]
    lock=asyncio.Lock()
    def digest(raw): return hashlib.sha256(raw.encode()).digest()
    async def session(req):
        if req.method=='POST' and (req.headers.get('Origin')!=origin or req.content_type!='application/json'):
            raise web.HTTPForbidden()
        now=int(time.time())
        sid=digest(req.cookies.get(cookie,''))
        with closing(sqlite3.connect(accounts,isolation_level=None)) as db:
            db.execute('DELETE FROM sessions WHERE expires<=?',(now,))
            if req.path=='/api/login':
                attempts[:]=[t for t in attempts if t>now-60]
                if len(attempts)>=12: raise web.HTTPTooManyRequests()
                attempts.append(now)
                try:
                    data=await req.json()
                    name,pw=data['name'],data['password']
                    if not all(isinstance(v,str) and len(v)<=128 for v in (name,pw)): raise ValueError()
                except (TypeError,KeyError,ValueError): raise web.HTTPBadRequest()
                row=db.execute("SELECT salt,hash FROM members WHERE name=? AND plan='preview'",(name,)).fetchone()
                async with lock:
                    candidate=await asyncio.to_thread(derive,pw,row[0] if row else bytes(16))
                if not row or not hmac.compare_digest(candidate,row[1]): raise web.HTTPUnauthorized()
                raw=secrets.token_urlsafe(32)
                db.execute('DELETE FROM sessions WHERE id=?',(sid,))
                if not db.execute("INSERT INTO sessions SELECT ?,name,? FROM members WHERE name=? AND hash=? AND plan='preview'",(digest(raw),now+3600,name,candidate)).rowcount:
                    raise web.HTTPUnauthorized()
                res=web.json_response({'billing':False})
                res.set_cookie(cookie,raw,secure=True,httponly=True,samesite='Strict',max_age=3600)
            elif req.path=='/api/logout':
                db.execute('DELETE FROM sessions WHERE id=?',(sid,))
                res=web.json_response({})
                res.set_cookie(cookie,'',secure=True,httponly=True,samesite='Strict',max_age=0)
            else:
                if not db.execute("SELECT 1 FROM sessions JOIN members USING(name) WHERE id=? AND plan='preview'",(sid,)).fetchone():
                    raise web.HTTPUnauthorized()
                data=await asyncio.to_thread(history.latest,path)
                events=data['provider_accepted']
                for e in events: e.pop('event_key',None)
                res=web.json_response(dict(data,performance=ledger.stats(events),billing=False))
            res.headers['Cache-Control']='private, no-store'
            return res
    app.router.add_post('/api/login',session)
    app.router.add_post('/api/logout',session)
    app.router.add_get('/api/dashboard',session)
    async def asset(req):
        name=req.path[1:] or 'index.html'
        return web.FileResponse(Path(__file__).parent/name,headers={'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer'})
    for name in ('','index.html','research.js','ema-cross.js','chart-extras.js','share-card.js','confirmed.html','confirmed.js','manifest.webmanifest','icon.svg','OneSignalSDKWorker.js','account.js','account.html'):
        app.router.add_get('/'+name,asset)
if __name__=='__main__':
    import sys,getpass
    provision(sys.argv[1],sys.argv[2],getpass.getpass())
