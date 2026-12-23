import asyncio,json,sqlite3
from aiohttp.test_utils import TestClient,TestServer
import ledger,history,portal
from outcome_store import read_replay

def test_worker_access_and_reset(tmp_path):
    async def run():
        path=tmp_path/'archive.sqlite3'
        origin='https://staging.invalid'
        history.record_scan(path,36,1,True,0)
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE accepted(event_key TEXT PRIMARY KEY,accepted_at INTEGER,symbol TEXT,signal TEXT)')
            for key,sym in [('a','BTC'),('b','SOL')]:
                db.execute('INSERT INTO accepted VALUES(?,?,?,?)',(key,30,sym,json.dumps(dict(side='LONG',entry=100,stop=98,tp1=104,tp2=106,tp3=108))))
        async def fetch(q):
            symbol=q['req']['coin']
            return [dict(s=symbol,i='1m',t=60000,T=119999,h=109 if symbol=='BTC' else 101,l=99 if symbol=='BTC' else 97)]
        await ledger.update(path,fetch,120000)
        await ledger.update(path,fetch,180000)
        assert read_replay(path,'a')['as_of_ms']==120000
        app=history.application(path,'')
        portal.install(app,path,origin)
        user={'name':'tester','password':'test fixture 3813'}
        portal.provision(path,**user)
        async with TestClient(TestServer(app)) as c:
            for url in ['/','/account.html','/account.js','/manifest.webmanifest','/confirmed.html','/OneSignalSDKWorker.js']:
                assert (await c.get(url)).status==200
            assert (await c.get('/scanner.py')).status==404
            assert (await c.get('/api/dashboard')).status==401
            assert (await c.post('/api/login',json=user)).status==403
            r=await c.post('/api/login',json=user,headers={'Origin':origin})
            assert r.status==200
            cookie=r.cookies['__Host-prime']
            assert cookie['secure'] and cookie['httponly'] and cookie['samesite']=='Strict'
            headers={'Cookie':'__Host-prime='+cookie.value}
            r=await c.get('/api/dashboard',headers=headers)
            data=await r.json()
            assert 'event_key' not in str(data) and not data['billing']
            stats=data['performance']
            assert stats['losses']==stats['wins']==1 and stats['max_drawdown_r']==1.1
            assert abs(stats['net_r']-2.8)<1e-8 and stats['cost_r']==.2
            portal.provision(path,user['name'],'another password 443')
            assert (await c.get('/api/dashboard',headers=headers)).status==401
            assert (await c.post('/api/login',json=user,headers={'Origin':origin})).status==401
    asyncio.run(run())

def test_empty():
    assert ledger.stats([])['net_r'] is None
