import json, sqlite3, tempfile, unittest
from pathlib import Path
from outcome_store import record_replay, read_replay

class StoreTests(unittest.TestCase):
    def test_persistence_and_stale_write(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'history.db'
            with sqlite3.connect(p) as db:
                db.execute('CREATE TABLE accepted (event_key TEXT PRIMARY KEY, accepted_at INTEGER, symbol TEXT, signal TEXT)')
                db.execute('INSERT INTO accepted VALUES (?,?,?,?)',('a',30,'BTC',json.dumps(dict(side='LONG',entry=100,stop=98,tp1=104,tp2=106,tp3=108))))
            self.assertIsNone(read_replay(p,'a'))
            with self.assertRaises(KeyError): record_replay(p,'missing',[],120000)
            result=record_replay(p,'a',[dict(t=60000,h=109,l=99)],120000)
            self.assertEqual(result['status'],'TP3')
            record_replay(p,'a',[],60000)
            saved=read_replay(p,'a')
            self.assertEqual(saved['as_of_ms'],120000)
            self.assertEqual(saved['outcome']['status'],'TP3')
            self.assertEqual(saved['basis'],'provider_acceptance_replay_not_actual_fill')
