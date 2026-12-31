"""Single-use recovery codes issued after password verification. Store only digests."""
import prime_db
import asyncio,hashlib,hmac,secrets,sqlite3,time,re
from contextlib import closing
from aiohttp import web

def install(app,accounts,origin,lock,derive):
    attempts=[]
    def digest(s):return hashlib.sha256(s.encode()).digest()
    async def handle(req):
        if req.headers.get('Origin')!=origin or req.content_type!='application/json':
            raise web.HTTPForbidden()
        now=int(time.time())
        attempts[:]=[t for t in attempts if t>now-60]
        if len(attempts)>=8: raise web.HTTPTooManyRequests()
        attempts.append(now)
        try:
            data=await req.json()
            password=data['password']
            if not isinstance(password,str) or not 14<=len(password)<=128:raise ValueError()
        except (ValueError,KeyError,TypeError):raise web.HTTPBadRequest()
        sid=digest(req.cookies.get('__Host-prime',''))
        async with lock:
            result=await asyncio.to_thread(change,req.path,sid,now,data,password)
        return web.json_response(result,headers={'Cache-Control':'no-store'})

    def change(route,sid,now,data,password):
        with closing(prime_db.connect(accounts,isolation_level=None)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS recovery(name TEXT PRIMARY KEY,code BLOB,expires INTEGER)")
            if route=='/api/code':
                query="""SELECT name,salt,hash FROM members JOIN sessions USING(name)
                    WHERE id=? AND expires>? AND plan='preview'"""
                row=db.execute(query,(sid,now)).fetchone()
                if not row:raise web.HTTPUnauthorized()
                candidate=derive(password,row[1])
                db.execute('BEGIN IMMEDIATE')
                if not hmac.compare_digest(candidate,row[2]) or row!=db.execute(query,(sid,int(time.time()))).fetchone():
                    raise web.HTTPUnauthorized()
                code=secrets.token_urlsafe(32)
                db.execute("INSERT OR REPLACE INTO recovery VALUES(?,?,?)",(row[0],digest(code),now+90*86400))
                result={'code':code}
            else:
                name,code=data.get('name'),data.get('code')
                if not isinstance(name,str) or not isinstance(code,str) or not re.fullmatch('[A-Za-z0-9_-]{43}',code):
                    raise web.HTTPUnauthorized()
                salt=secrets.token_bytes(16)
                new=derive(password,salt)
                db.execute('BEGIN IMMEDIATE')
                if not db.execute("DELETE FROM recovery WHERE name=? AND code=? AND expires>?",(name,digest(code),int(time.time()))).rowcount:
                    raise web.HTTPUnauthorized()
                if not db.execute("UPDATE members SET salt=?,hash=? WHERE name=? AND plan='preview'",(salt,new,name)).rowcount:
                    raise web.HTTPUnauthorized()
                db.execute("DELETE FROM sessions WHERE name=?",(name,))
                result={}
            db.commit()
        return result
    app.router.add_post('/api/code',handle)
    app.router.add_post('/api/recover',handle)
