import asyncio,tempfile,time,unittest,os
from pathlib import Path
from unittest.mock import patch,AsyncMock
from entry_rules import sequence,valid_levels
import scanner as s,progression as p,scan_feed

class Watch(unittest.TestCase):
    def test_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'t'
            w=p.watch(dict(chart_id='b',market='BTC',candle=int(time.time()*1000)-p.Q,side='LONG'),1)
            p.save(db,w)
            w['stage']='Retest'
            p.save(db,w)
            self.assertEqual(p.restore(db)['BTC'],w)
    def test_continuation(self):
        rows=[dict(h=10,l=9,c=9.5)]*15+[dict(h=12,l=10,c=11),dict(h=11,l=10,c=10.5),dict(h=13,l=11,c=12.5),dict(h=14,l=12.2,c=13.5),dict(h=15,l=12,c=14)]
        self.assertEqual(sequence(rows,'LONG'),(-5,True))
        rows[-1]=dict(h=14,l=8,c=9)
        self.assertFalse(sequence(rows,'LONG')[1])
    def test_flip(self):
        h=[dict(t=i*4*p.Q,c=200-i,o=200-i,h=201-i,l=199-i,v=1) for i in range(100)]
        now=400*p.Q
        self.assertFalse(p.allow(h,now,'SHORT',dict(side='LONG',sent=now-449000)))
        self.assertTrue(p.allow(h,now,'SHORT',None))
        self.assertFalse(p.allow(h,now,'LONG',None))
    def test_feed(self):
        data=dict(markets={},at_ms=0,directory_errors=[],duration_s=1,setups=[dict(stage='Retest')])
        self.assertTrue(scan_feed.feed(data,100)['setups'])
        self.assertFalse(scan_feed.feed(data,120000)['setups'])
    def test_payload(self):
        for side,d in [('LONG',1),('SHORT',-1)]:
            m=s.Market('TEST',2000000,100)
            signal=dict(side=side,entry=100,stop=100-d*2,tp1=100+d*4,tp2=100+d*6,tp3=100+d*8,quality=8,volume=2,first=1,candle=1)
            with patch.dict(os.environ,PRIME_ORIGIN='test',PUSH_STATUS_TOKEN='test'),patch.object(s,'DRY_RUN',False),patch.dict(s._history_cache,{('TEST','15m',13):[{'t':1}]}),patch.object(s,'verify_fresh_signal',AsyncMock(return_value=True)),patch.object(s.stages,'relay',AsyncMock(return_value=True)) as relay:
                self.assertTrue(asyncio.run(s.send_push(None,m,signal)))
                for k in ('ENTRY','SL','TP1','TP2','TP3'):self.assertIn(k,relay.await_args.args[-1])
                signal['quality']=7
                self.assertFalse(asyncio.run(s.send_push(None,m,signal)))
                relay.assert_awaited_once()
