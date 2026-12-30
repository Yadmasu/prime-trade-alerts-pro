from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
import os
import sqlite3

from aiohttp.test_utils import TestClient, TestServer
import history, notification_archive as archive, portal


class NotificationTests(IsolatedAsyncioTestCase):
    async def test_persistent_link_and_paging(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, PUSH_STATUS_TOKEN=''):
            path=Path(folder)/'prime-history.sqlite3'
            origin='https://test.invalid'
            user=dict(name='tester',password='temporary password 1234')
            portal.provision(path,**user)
            rows=[dict(t=0),dict(t=900000)]
            for i in range(55):
                key=f'{i:032x}'
                sig=dict(chart_id=key,candle=900000,first=0,market='BTC',side='LONG')
                self.assertTrue(archive.prepare(path,sig,rows))
                archive.acknowledge(path,key,'test')
                self.assertFalse(archive.prepare(path,sig,rows))
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM notifications').fetchone()[0],55)
            for restart in range(2):
                app=history.application(path,'')
                portal.install(app,path,origin)
                async with TestClient(TestServer(app)) as c:
                    alt=await c.get('/notification.html?signal='+key,allow_redirects=False)
                    self.assertEqual(alt.headers['Location'],'/confirmed.html?signal='+key)
                    self.assertEqual((await c.get('/notification.html?signal=bad')).status,400)
                    link='/notification.html?id='+key
                    self.assertEqual((await c.get(link,allow_redirects=False)).headers['Location'],
                                     '/confirmed.html?signal='+key)
                    self.assertEqual((await c.get('/api/notifications')).status,401)
                    self.assertEqual((await c.get('/api/receipt/'+key)).status,401)
                    auth=await c.post('/api/login',json=user,headers={'Origin':origin})
                    h={'Cookie':'__Host-prime='+auth.cookies['__Host-prime'].value}
                    receipt=await (await c.get('/api/receipt/'+key,headers=h)).json()
                    self.assertEqual(receipt['saved_rows'],rows)
                    first=await (await c.get('/api/notifications',headers=h)).json()
                    second=await (await c.get('/api/notifications?before='+first['before'],headers=h)).json()
                    self.assertEqual(len({e['id'] for e in first['events']+second['events']}),55)
