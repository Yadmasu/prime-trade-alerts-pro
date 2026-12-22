import json, sqlite3, tempfile, unittest
from pathlib import Path
from aiohttp.test_utils import TestClient, TestServer
from history import application
from outcome_store import record_replay

class HistoryOutcomeTests(unittest.IsolatedAsyncioTestCase):
    async def test_linkage(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'history.db'
            with sqlite3.connect(p) as db:
                db.execute('CREATE TABLE accepted (event_key TEXT PRIMARY KEY, accepted_at INTEGER, symbol TEXT, signal TEXT)')
                db.execute('INSERT INTO accepted VALUES (?,?,?,?)',('a',30,'BTC',json.dumps(dict(side='LONG',entry=100,stop=98,tp1=104,tp2=106,tp3=108))))
            record_replay(p,'a',[dict(t=60000,h=109,l=99)],120000)
            async with TestClient(TestServer(application(p,'x'*32))) as c:
                self.assertEqual((await c.get('/api/history')).status,401)
                r=await c.get('/api/history',headers={'Authorization':'Bearer '+'x'*32})
                self.assertEqual(r.status,200)
                data=await r.json()
                self.assertEqual(data['provider_accepted'][0]['replay']['outcome']['status'],'TP3')
                self.assertEqual(data['provider_accepted'][0]['replay']['basis'],'provider_acceptance_replay_not_actual_fill')
