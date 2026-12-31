from concurrent.futures import ThreadPoolExecutor
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from pathlib import Path
import os
import tempfile
import time

from aiohttp.test_utils import TestClient, TestServer

import history
import notification_archive as archive
import portal
import push_control as control

URL='https://prime-v6-staging-production.up.railway.app/'


def test_single_recipient_duplicate_suppression(tmp_path):
    path=tmp_path/'events.db'
    with patch.object(control,'api',return_value={'id':'mock','recipients':1}) as api:
        with ThreadPoolExecutor(4) as pool:
            results=list(pool.map(lambda _:control.dispatch(path,'1001','app','key','target',URL),range(5)))
        assert results.count('accepted')==1 and api.call_count==1
        payload=api.call_args.args[-1]
        assert payload['include_subscription_ids']==['target']
        assert payload['data']['kind']=='test'
        assert payload['web_url']==URL+'confirmed.html?signal='+payload['data']['chart_id']+'&test=1'
        assert len(archive.read(path)['events'])==1


class PushWorkflow(IsolatedAsyncioTestCase):
    async def test_gates_and_restart(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,
                PRIME_ORIGIN='',PUSH_STATUS_TOKEN='',AUTO_TRADE='false',
                PRIME_CONTROL_TEST='1002:'+str(int(time.time())+300)):
            path=Path(folder)/'test.db'
            with patch.object(control,'api',return_value={'id':'mock','recipients':1}) as api:
                async def send(dry=True):
                    await control.controlled_test(path,dry,'app','key','phone',URL)
                await send(False)
                with patch.dict(os.environ,PRIME_ORIGIN=URL):
                    await send()
                with patch.dict(os.environ,PRIME_CONTROL_TEST='1003:1'):
                    await send()
                api.assert_not_called()
                await send()
                await send()
                api.assert_called_once()
            item=archive.read(path)['events'][0]
            ident=item['id']
            origin=URL.rstrip('/')
            portal.provision(path,'test','temporary test account')
            for attempt in range(2):
                app=history.application(path,'')
                portal.install(app,path,origin)
                async with TestClient(TestServer(app)) as c:
                    route='/api/test-only/'+ident
                    assert (await c.get('/api/notifications')).status==401
                    assert (await c.get(route)).status==200
                    assert (await c.post(route,json={})).status==403
                    h=dict(Origin=origin)
                    status=(await (await c.get(route)).json())['status']
                    assert status==('accepted' if not attempt else 'receipt confirmed')
                    assert (await c.post(route,json={},headers=h)).status==200
                    auth=await c.post('/api/login',headers=h,json={'name':'test','password':'temporary test account'})
                    h['Cookie']='__Host-prime='+auth.cookies['__Host-prime'].value
                    events=(await (await c.get('/api/notifications',headers=h)).json())['events']
                    assert len(events)==1 and events[0]['status']=='receipt confirmed'
                    assert events[0]['signal']['title']=='PRIME TEST 1002'
                    receipt=await (await c.get('/api/receipt/'+ident,headers=h)).json()
                    assert receipt['kind']=='test' and receipt['chart_id']==ident
                    chart='b'*32
                    if not attempt:
                        archive.prepare(path,dict(chart_id=chart,first=0,candle=1),[dict(t=0),dict(t=1)])
                    assert (await c.get('/api/test-only/'+chart)).status==404
