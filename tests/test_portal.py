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
                db.execute('INSERT INTO accepted VALUES(?,?,?,?)',(key,30,sym,json.dumps(dict(chart_id=key*32,side='LONG',entry=100,stop=98,tp1=104,tp2=106,tp3=108))))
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
            assert (await c.get('/api/coverage')).status==401
            link='/api/receipt/'+'a'*32
            assert (await c.get(link)).status==401
            assert (await c.get('/api/dashboard')).status==401
            assert (await c.post('/api/login',json=user)).status==403
            r=await c.post('/api/login',json=user,headers={'Origin':origin})
            assert r.status==200
            cookie=r.cookies['__Host-prime']
            assert cookie['secure'] and cookie['httponly'] and cookie['samesite']=='Strict'
            headers={'Cookie':'__Host-prime='+cookie.value}
            (path.parent/'scan-coverage.json').write_text(json.dumps(dict(
                markets={'VVV':dict(excluded=[],result='volume_prefilter')},
                at_ms=int(history.time.time()*1000),directory_errors=[],duration_s=5,dry=True)))
            page=await (await c.get('/api/coverage',headers=headers)).json()
            assert page['evaluated']==1 and page['confirmed']==0 and page['signals']==[]
            assert (await (await c.get(link,headers=headers)).json())['market']=='BTC'
            r=await c.get('/api/dashboard',headers=headers)
            data=await r.json()
            assert 'event_key' not in str(data) and not data['billing']
            stats=data['performance']
            assert stats['losses']==stats['wins']==1 and stats['max_drawdown_r']==1.1
            assert abs(stats['net_r']-2.8)<1e-8 and stats['cost_r']==.2
            h=dict(headers,Origin=origin)
            assert (await c.post('/api/password',headers=h,json=dict(password='wrong',new='new password 445'))).status==401
            assert (await c.post('/api/password',headers=h,json=dict(password=user['password'],new='new password 445'))).status==200
            assert (await c.get('/api/dashboard',headers=headers)).status==401
            r=await c.post('/api/login',headers={'Origin':origin},json=dict(name=user['name'],password='new password 445'))
            assert r.status==200
            headers={'Cookie':'__Host-prime='+r.cookies['__Host-prime'].value}
            portal.provision(path,user['name'],'another password 443')
            assert (await c.get('/api/dashboard',headers=headers)).status==401
            assert (await c.post('/api/login',json=user,headers={'Origin':origin})).status==401
    asyncio.run(run())

def test_empty():
    assert ledger.stats([])['net_r'] is None

def test_cold_recovery_deadline_does_not_cancel_delivery(tmp_path,monkeypatch):
    import scanner as s
    async def discover(session):
        return [s.Market(x,2e6,100) for x in ('ready','delayed')]
    async def scan(session,semaphore,market,diagnostics):
        if market.coin=='delayed':await asyncio.sleep(3)
        return market,{'side':'LONG','candle':0}
    delivered=[]
    async def deliver(session,market,signal):
        await asyncio.sleep(.2)
        delivered.append(market.coin)
        return True
    for k,v in dict(STATE_FILE=tmp_path/'state.json',SCAN_BUDGET=.12,DRY_RUN=True,discover_markets=discover,
                    scan_market=scan,send_push=deliver,_dry_seen={},_history_cache={},_scan_offset=0).items():
        monkeypatch.setattr(s,k,v)
    asyncio.run(s.run_cycle())
    assert delivered==['ready']
    row=history.latest(tmp_path/'prime-history.sqlite3')['scans'][0]
    assert row['deferred']==1 and row['markets']==2 and row['dry']==1

def test_preview_access(tmp_path):
    import time
    path=tmp_path/'history.sqlite3'
    portal.provision(path,'preview','password fixture abc')
    now=int(time.time())
    assert portal.entitlement(path,'preview','grant_001',1,'grant',now+300)
    assert not portal.entitlement(path,'preview','grant_001',1,'grant',now+300)
    assert portal.entitlement(path,'preview','suspend_003',3,'suspend')
    assert not portal.entitlement(path,'preview','grant_002',2,'grant',now+300)
    with sqlite3.connect(path.with_suffix('.members.sqlite3')) as db:
        assert db.execute('SELECT plan FROM members').fetchone()[0]=='suspended'
        assert db.execute('SELECT count(*) FROM access_events').fetchone()[0]==2

def test_origin(tmp_path):
    import pytest
    for origin in ['http://example.test','https://user@example.test','https://host.test/path','https://host.test?token=1']:
        with pytest.raises(ValueError):
            portal.install(history.application(tmp_path/'test.sqlite3',''),tmp_path/'test.sqlite3',origin)
    portal.install(history.application(tmp_path/'test.sqlite3',''),tmp_path/'test.sqlite3','https://localhost:8443')
