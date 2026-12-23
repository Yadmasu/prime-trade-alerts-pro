import asyncio,time
from aiohttp.test_utils import TestClient,TestServer
import history,portal

def test_reset_once(tmp_path):
    async def run():
        p=tmp_path/'test.db'
        app=history.application(p,'')
        origin='https://staging.invalid'
        portal.install(app,p,origin)
        portal.provision(p,'sample','test phrase one')
        h={'Origin':origin}
        async with TestClient(TestServer(app)) as c:
            assert (await (await c.get('/api/health')).json())['status']=='stale'
            history.record_scan(p,100,7,True,0)
            assert (await (await c.get('/api/health')).json())['status']=='partial'
            u=dict(name='sample',password='test phrase one')
            r=await c.post('/api/login',json=u,headers=h)
            session=dict(h,Cookie='__Host-prime='+r.cookies['__Host-prime'].value)
            assert (await c.post('/api/code',json=u,headers=h)).status==401
            code=(await (await c.post('/api/code',json=u,headers=session)).json())['code']
            data=dict(u,code=code,password='test phrase two')
            assert (await c.post('/api/recover',json=data,headers=h)).status==200
            assert (await c.post('/api/recover',json=data,headers=h)).status==401
            assert (await c.get('/api/dashboard',headers=session)).status==401
            assert (await c.post('/api/login',json=data,headers=h)).status==200
    asyncio.run(run())
