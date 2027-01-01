"""Invite-only staging. Run python portal.py DB USER to set/reset a password locally."""
import prime_db
from aiohttp import web
from pathlib import Path
import json,hashlib,hmac,secrets,sqlite3,time,asyncio,re,os
from contextlib import closing

def connect(path):
    db=prime_db.connect(path,isolation_level=None)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS members(name TEXT PRIMARY KEY,salt BLOB,hash BLOB,plan TEXT DEFAULT 'preview' CHECK(plan IN ('preview','suspended')));
    CREATE TABLE IF NOT EXISTS access_events(event_id TEXT PRIMARY KEY,name TEXT NOT NULL,revision INTEGER NOT NULL,expires INTEGER,action TEXT NOT NULL,UNIQUE(name,revision));
    CREATE INDEX IF NOT EXISTS access_revision ON access_events(name,revision DESC);
    CREATE TABLE IF NOT EXISTS recovery(name TEXT PRIMARY KEY,code BLOB,expires INTEGER);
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
        db.execute('DELETE FROM recovery WHERE name=?',(name,))
        db.execute('DELETE FROM sessions WHERE name=?',(name,))
        db.commit()

def entitlement(path,name,event_id,revision,action,expires=None):
    """Local preview management only. No payment provider or network endpoint."""
    if not re.fullmatch('[a-zA-Z0-9_-]{8,96}',event_id) or type(revision)!=int or revision<1:
        raise ValueError('invalid event')
    if action not in ('grant','suspend') or (action=='grant' and (type(expires)!=int or expires<=time.time())):
        raise ValueError('invalid preview access')
    with closing(connect(Path(path).with_suffix(".members.sqlite3"))) as db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute('SELECT 1 FROM members WHERE name=?',(name,)).fetchone():
            raise KeyError('member')
        if db.execute('SELECT 1 FROM access_events WHERE event_id=? OR (name=? AND revision>=?)',(event_id,name,revision)).fetchone():
            db.rollback()
            return False
        db.execute('INSERT INTO access_events VALUES (?,?,?,?,?)',(event_id,name,revision,expires,action))
        db.execute('UPDATE members SET plan=? WHERE name=?',('preview' if action=='grant' else 'suspended',name))
        db.execute('DELETE FROM recovery WHERE name=?',(name,))
        db.execute('DELETE FROM sessions WHERE name=?',(name,))
        db.commit()
        return True

def install(app,path,origin):
    import history,ledger,scan_feed
    from urllib.parse import urlsplit
    u=urlsplit(origin)
    if u.scheme!='https' or not u.hostname or u.netloc!=(u.hostname+(f':{u.port}' if u.port else '')) or u.path or u.query or u.fragment:
        raise ValueError('Require canonical HTTPS origin')
    accounts=Path(path).with_suffix('.members.sqlite3')
    with closing(connect(accounts)) as setup_db:
        print('PRIME single-owner push eligible=',setup_db.execute('SELECT count(*) FROM members').fetchone()[0]==1,flush=True)
    cookie='__Host-prime'
    attempts=[]
    lock=asyncio.Lock()
    import notification_archive
    import recovery
    recovery.install(app,accounts,origin,lock,derive)
    def latest_scan():
        with closing(prime_db.connect(path)) as db:
            db.row_factory=sqlite3.Row
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='scans'").fetchone():return None
            row=db.execute('SELECT at,markets,deferred,dry FROM scans ORDER BY at DESC LIMIT 1').fetchone()
            return dict(row) if row else None
    async def health(req):
        try:
            scan=await asyncio.to_thread(latest_scan)
        except sqlite3.Error:
            scan=None
        status='stale' if not scan or not 0<=time.time()-scan['at']<=180 else 'partial' if scan['deferred'] else 'current'
        if scan:
            try:
                coverage=json.loads(await asyncio.to_thread(Path(path).with_name("scan-coverage.json").read_text))
                if abs(scan["at"]-coverage["at_ms"]/1000)<3:
                    markets=coverage["markets"]
                    scan["watches"]=len(coverage.get("setups",[]))
                    scan["discovered"]=len(markets)
                    scan["excluded"]=sum(bool(m["excluded"]) for m in markets.values())
                    scan["duration_s"]=coverage["duration_s"]
                    scan["data_errors"]=sum(m.get("result","").startswith(
                        ("insufficient","stale","market_data_error","incomplete","unclosed","unclassified"))
                        for m in markets.values())
                    if status=="current" and (coverage["directory_errors"] or
                            scan["data_errors"] or scan["duration_s"]>60):
                        status="partial"
            except (OSError,KeyError,ValueError,TypeError):
                pass
        if status=="current" and "data_errors" not in scan:
            status="partial"
        return web.json_response(dict(status=status,scan=scan,billing=False,now=int(time.time()*1000),
                                      window_s=int(os.getenv("MAX_SIGNAL_AGE_SECONDS","900"))),headers={'Cache-Control':'no-store'})
    app.router.add_get('/api/health',health)
    async def push_status(req):
        info=await notification_archive.lookup(path,control='push-status')
        if not info:
            raise web.HTTPServiceUnavailable()
        if info.pop("sender_only",False):
            scan=await asyncio.to_thread(latest_scan)
            info["confirmed_enabled"]=bool(scan and not scan["dry"] and info.get("confirmed_receiver"))
            info["scanner_current"]=bool(scan and 0<=time.time()-scan["at"]<120)
        return web.json_response(info,headers={'Cache-Control':'no-store'})
    async def test_only(req):
        # Random 128-bit link capability for non-trading tests only.
        confirm=req.method=='POST'
        if confirm and (req.headers.get('Origin')!=origin or req.content_type!='application/json'):
            raise web.HTTPForbidden()
        body=None
        if confirm:
            try: body=await req.json()
            except ValueError: raise web.HTTPBadRequest()
            if not isinstance(body,dict): raise web.HTTPBadRequest()
        item=await notification_archive.lookup(path,req.match_info['ident'],control='test-only',confirm=confirm,payload=body)
        if not item or item.get('kind')!='test':
            raise web.HTTPNotFound()
        return web.json_response(item,headers={'Cache-Control':'no-store'})
    app.router.add_get('/api/push-status',push_status)
    app.router.add_get('/api/test-only/{ident:[a-f0-9]{32}}',test_only)
    app.router.add_post('/api/test-only/{ident:[a-f0-9]{32}}',test_only)
    def digest(raw): return hashlib.sha256(raw.encode()).digest()
    def authorize(route,now,sid,data):
        with closing(prime_db.connect(accounts,isolation_level=None)) as db:
            db.execute("""UPDATE members SET plan='suspended' WHERE plan='preview' AND
                (SELECT expires FROM access_events e WHERE e.name=members.name ORDER BY revision DESC LIMIT 1)<=?""",(now,))
            db.execute("DELETE FROM sessions WHERE expires<=? OR name IN (SELECT name FROM members WHERE plan='suspended')",(now,))
            if route in ('/api/login','/api/password'):
                try:
                    pw=data['password']
                    if route=='/api/password':
                        owner=db.execute("SELECT name FROM sessions WHERE id=?",(sid,)).fetchone()
                        if not owner: raise web.HTTPUnauthorized()
                        name=owner[0]
                        new=data['new']
                        if not isinstance(new,str) or not 14<=len(new)<=128 or new==pw: raise ValueError()
                    else:
                        name=data['name']
                    if not all(isinstance(v,str) and len(v)<=128 for v in (name,pw)): raise ValueError()
                except (TypeError,KeyError,ValueError): raise web.HTTPBadRequest()
                row=db.execute("SELECT salt,hash FROM members WHERE name=? AND plan='preview'",(name,)).fetchone()
                candidate=derive(pw,row[0] if row else bytes(16))
                if not row or not hmac.compare_digest(candidate,row[1]): raise web.HTTPUnauthorized()
                if route=='/api/password':
                    salt=secrets.token_bytes(16)
                    replacement=derive(new,salt)
                    db.execute('BEGIN IMMEDIATE')
                    if not db.execute("""UPDATE members SET salt=?, hash=? WHERE name=? AND hash=? AND plan='preview'
                        AND EXISTS(SELECT 1 FROM sessions WHERE id=? AND expires>?)""",
                        (salt,replacement,name,candidate,sid,int(time.time()))).rowcount:
                        raise web.HTTPUnauthorized()
                    db.execute("DELETE FROM recovery WHERE name=?",(name,))
                    db.execute("DELETE FROM sessions WHERE name=?",(name,))
                    db.commit()
                    res=web.json_response({},headers={'Cache-Control':'no-store'})
                    res.set_cookie(cookie,'',secure=True,httponly=True,samesite='Strict',max_age=0)
                    return res,None
                raw=secrets.token_urlsafe(32)
                db.execute('DELETE FROM sessions WHERE id=?',(sid,))
                if not db.execute("INSERT INTO sessions SELECT ?,name,? FROM members WHERE name=? AND hash=? AND plan='preview'",(digest(raw),now+3600,name,candidate)).rowcount:
                    raise web.HTTPUnauthorized()
                res=web.json_response({'billing':False})
                res.set_cookie(cookie,raw,secure=True,httponly=True,samesite='Strict',max_age=3600)
            elif route=='/api/logout':
                db.execute('DELETE FROM sessions WHERE id=?',(sid,))
                res=web.json_response({})
                res.set_cookie(cookie,'',secure=True,httponly=True,samesite='Strict',max_age=0)
            else:
                if not db.execute("SELECT 1 FROM sessions JOIN members USING(name) WHERE id=? AND plan='preview'",(sid,)).fetchone():
                    raise web.HTTPUnauthorized()
                if route=='/api/device':
                    # This scanner has a single private destination. Fail closed on shared deployments.
                    if db.execute("SELECT count(*) FROM members").fetchone()[0]!=1:
                        raise web.HTTPForbidden()
                access=db.execute("""SELECT expires FROM access_events WHERE name=(SELECT name FROM sessions WHERE id=?)
                                   ORDER BY revision DESC LIMIT 1""",(sid,)).fetchone()
                return None,access
            return res,None

    async def session(req):
        if req.method=='POST' and (req.headers.get('Origin')!=origin or req.content_type!='application/json'):
            raise web.HTTPForbidden()
        now=int(time.time())
        sid=digest(req.cookies.get(cookie,''))
        if req.path in ('/api/login','/api/password'):
            attempts[:]=[t for t in attempts if t>now-60]
            if len(attempts)>=12: raise web.HTTPTooManyRequests()
            attempts.append(now)
            try: data=await req.json()
            except ValueError: raise web.HTTPBadRequest()
            async with lock:
                res,access=await asyncio.to_thread(authorize,req.path,now,sid,data)
        else:
            res,access=await asyncio.to_thread(authorize,req.path,now,sid,None)
        if res is None:
            if req.path=='/api/device':
                try: data=await req.json()
                except ValueError: raise web.HTTPBadRequest()
                if not isinstance(data,dict) or len(json.dumps(data))>4096:
                    raise web.HTTPBadRequest()
                result=await notification_archive.lookup(path,control='device',payload=data)
                return web.json_response(result,headers={'Cache-Control':'no-store'})
            if req.path=='/api/coverage':
                try:
                    raw=await asyncio.to_thread(Path(path).with_name('scan-coverage.json').read_text)
                    result=scan_feed.feed(json.loads(raw),int(time.time()*1000))
                except (ValueError,TypeError,KeyError,OSError):
                    raise web.HTTPServiceUnavailable()
                return web.json_response(result,headers={'Cache-Control':'private, no-store'})
            if req.path=='/api/notifications':
                items=await notification_archive.lookup(path,before=req.query.get('before'))
                return web.json_response(items,headers={"Cache-Control":"private, no-store"})
            if req.path.startswith('/api/receipt/'):
                record=await notification_archive.lookup(path,req.match_info["chart_id"])
                if record and record.get("status")!="prepared":
                    item=dict(record["signal"],saved_rows=record.get("candles",[]))
                    return web.json_response(item,headers={"Cache-Control":"private, no-store"})
                item = await asyncio.to_thread(history.receipt, path, req.match_info["chart_id"])
                if not item:
                    raise web.HTTPNotFound()
                return web.json_response(item,headers={"Cache-Control":"private, no-store"})
            data=await asyncio.to_thread(history.latest,path)
            if data["scans"]:
                print("Authenticated dashboard scan_at=",data["scans"][0]["at"],flush=True)
            data["access"]={"plan":"preview","expires":access[0] if access else None}
            events=data['provider_accepted']
            for e in events: e.pop('event_key',None)
            res=web.json_response(dict(data,performance=ledger.stats(events),billing=False))
        res.headers['Cache-Control']='private, no-store'
        return res
    app.router.add_post('/api/device',session)
    app.router.add_post('/api/login',session)
    app.router.add_post('/api/logout',session)
    app.router.add_post('/api/password',session)
    app.router.add_get('/api/dashboard',session)
    app.router.add_get('/api/coverage',session)
    app.router.add_get('/api/notifications',session)

    async def legacy_link(req):
        ident=req.query.get("id") or req.query.get("signal","")
        if not ident:
            raise web.HTTPFound('/account.html#notifications')
        if not re.fullmatch('[a-f0-9]{32}',ident):
            raise web.HTTPBadRequest()
        raise web.HTTPFound('/confirmed.html?signal='+ident)
    app.router.add_get('/notification.html',legacy_link)
    app.router.add_get('/api/receipt/{chart_id:[a-f0-9]{32}}', session)
    async def asset(req):
        name=req.path[1:] or 'index.html'
        return web.FileResponse(Path(__file__).parent/name,headers={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer'})
    for name in ('','index.html','push-device.js','prime-worker.js','locale.js','research.js','ema-cross.js','chart-patterns.js','chart-extras.js','share-card.js','confirmed.html','confirmed.js','manifest.webmanifest','icon.svg','OneSignalSDKWorker.js','account.js','account.html'):
        app.router.add_get('/'+name,asset)
if __name__=='__main__':
    import sys,getpass
    provision(sys.argv[1],sys.argv[2],getpass.getpass())
