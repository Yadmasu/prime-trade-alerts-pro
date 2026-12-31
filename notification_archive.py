"""Persistent chart snapshots for PRIME. No order endpoints or provider credentials."""
import prime_db
import asyncio
from contextlib import closing
import hmac
import json
import os
import sqlite3
import time
import zlib

from aiohttp import web


def ensure(db):
    db.execute("""CREATE TABLE IF NOT EXISTS notifications (
            id TEXT PRIMARY KEY, created INTEGER NOT NULL, payload TEXT NOT NULL,
            candles BLOB, status TEXT NOT NULL, provider_id TEXT, receipt TEXT)""")


def prepare(path,signal,rows):
    if not rows or rows[0]['t']!=signal['first'] or rows[-1]['t']!=signal['candle']:
        raise ValueError('Chart unavailable')
    raw=json.dumps(dict(signal,kind=signal.get('kind','confirmed')),allow_nan=False,sort_keys=True)
    snapshot=zlib.compress(json.dumps(rows,allow_nan=False).encode())
    with closing(prime_db.connect(path)) as db, db:
        ensure(db)
        db.execute("""INSERT OR IGNORE INTO notifications (id,created,payload,candles,status)
                      VALUES (?,?,?,?,'prepared')""",(signal['chart_id'],int(time.time()),raw,snapshot))
        saved,state=db.execute('SELECT payload,status FROM notifications WHERE id=?',
                               (signal['chart_id'],)).fetchone()
        if json.loads(saved)!=json.loads(raw):
            raise ValueError('Conflicting confirmation')
        return state=='prepared'


def acknowledge(path,ident,provider):
    with closing(prime_db.connect(path)) as db, db:
        db.execute("UPDATE notifications SET status='accepted',provider_id=? WHERE id=? AND status='prepared'",
                   (provider,ident))


def read(path,ident=None,before=None):
    with closing(prime_db.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='notifications'").fetchone():
            return None if ident else dict(events=[],before=None)
        if ident:
            row=db.execute("SELECT payload,candles,status,created FROM notifications WHERE id=?",(ident,)).fetchone()
            if not row:
                return None
            return dict(signal=json.loads(row[0]),candles=json.loads(zlib.decompress(row[1])) if row[1] else [],
                        status=row[2],at=row[3],id=ident)
        cursor=(2**62,'')
        if before:
            cursor=db.execute('SELECT created,id FROM notifications WHERE id=?',(before,)).fetchone()
            if not cursor:
                raise ValueError('Unknown cursor')
        rows=db.execute("""SELECT id,created,payload,status FROM notifications
                          WHERE (created,id)<(?,?) AND status!='prepared'
                          ORDER BY created DESC,id DESC LIMIT 51""",cursor).fetchall()
        return dict(events=[dict(id=k,at=t,signal=json.loads(s),status=status) for k,t,s,status in rows[:50]],
                    before=rows[49][0] if len(rows)>50 else None)


async def start_worker(path,dry=True,resolved=False):
    import push_control,apple_push
    token=os.getenv('PUSH_STATUS_TOKEN','')
    if len(token)<32 or os.getenv('PRIME_ORIGIN'):
        return
    async def fetch(req):
        if not hmac.compare_digest(req.headers.get('Authorization','').encode(),('Bearer '+token).encode()):
            raise web.HTTPUnauthorized()
        if req.path=='/push-status':
            state=await asyncio.to_thread(push_control.status,path,dry,resolved)
            state['apple']=await asyncio.to_thread(apple_push.config,path)
            return web.json_response(state)
        if req.path=='/stage':
            import stages
            try:
                return web.json_response(await asyncio.to_thread(stages.receive,path,await req.json()))
            except (KeyError,ValueError,TypeError,IndexError):
                raise web.HTTPBadRequest()
        if req.path=='/device':
            try:
                data=await req.json()
                if not isinstance(data,dict): raise ValueError()
                result=await asyncio.to_thread(apple_push.device,path,data,dry)
            except (ValueError,TypeError):
                raise web.HTTPBadRequest()
            return web.json_response(result)
        if req.path=='/test-only':
            if req.method=='POST':
                payload=await req.json()
                allowed=await asyncio.to_thread(apple_push.confirm,path,req.query.get('id',''),payload.get('proof'))
                if allowed is False: raise web.HTTPForbidden()
            item=await asyncio.to_thread(push_control.test_record,path,req.query.get('id',''),req.method=='POST')
            if not item:
                raise web.HTTPNotFound()
            return web.json_response(item)
        ident=req.query.get('id') if req.path=='/notification' else None
        if req.path=='/notification' and not ident:
            raise web.HTTPBadRequest()
        try:
            item=await asyncio.to_thread(read,path,ident,req.query.get('before'))
        except ValueError:
            raise web.HTTPBadRequest()
        if item is None:
            raise web.HTTPNotFound()
        return web.json_response(item,headers={'Cache-Control':'no-store'})
    app=web.Application()
    for route in ('/notifications','/notification'):
        app.router.add_get(route,fetch)
    app.router.add_post('/stage',fetch)
    app.router.add_post('/device',fetch)
    app.router.add_get('/push-status',fetch)
    app.router.add_get('/test-only',fetch)
    app.router.add_post('/test-only',fetch)
    runner=web.AppRunner(app,access_log=None)
    await runner.setup()
    await web.TCPSite(runner,None,8092).start()
    return runner


async def lookup(path, ident=None, before=None, *, control=None, confirm=False,payload=None):
    """Called by the authenticated dashboard. Worker volumes are separate."""
    import aiohttp
    token=os.getenv("PUSH_STATUS_TOKEN","")
    if control not in (None,'push-status','test-only','device','stage') or (confirm and control!='test-only'):
        raise web.HTTPBadRequest()
    if len(token)<32:
        if control=='test-only':
            import push_control
            return await asyncio.to_thread(push_control.test_record,path,ident,confirm)
        if control:
            raise web.HTTPServiceUnavailable()
        return await asyncio.to_thread(read,path,ident,before)
    route=control or ('notification' if ident else 'notifications')
    params={'id':ident} if ident else {'before':before} if before else {}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=14)) as client:
            async with client.request('POST' if confirm or control in ('device','stage') else 'GET','http://prime-trade-alerts-pro.railway.internal:8092/'+route,
                                  params=params,json=payload,headers={'Authorization':'Bearer '+token},
                                  allow_redirects=False) as response:
                if response.status==403: raise web.HTTPForbidden()
                if response.status==400: raise web.HTTPBadRequest()
                if response.status==404:
                    return None
                if response.status==200:
                    return await response.json()
    except (aiohttp.ClientError,TimeoutError,ValueError):
        pass
    raise web.HTTPServiceUnavailable()
