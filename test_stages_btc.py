import unittest,sys,tempfile,time
from unittest.mock import patch,Mock
from pathlib import Path
import scanner, stages,notification_archive as archive,entry_rules,old_rules

class Regression(unittest.TestCase):
    def test_sequences(self):
        for d,side in [(1,'LONG'),(-1,'SHORT')]:
            def row(c,lo,hi):
                return dict(c=51122+d*c,l=51122+min(d*lo,d*hi),h=51122+max(d*lo,d*hi))
            a=[row(-1,-2,0)]*20+[row(2,1,3),row(1,-1,2)]
            self.assertFalse(entry_rules.sequence(a,side)[1])
            for i in range(4):
                a.append(row(2,1,3))
                self.assertEqual(entry_rules.sequence(a,side)[1],i<3)
                self.assertEqual(old_rules.sequence(a,side)[1],i==0)
            a[-3]=row(-1,-2,1)
            self.assertFalse(entry_rules.sequence(a,side)[1])

    def test_relay(self):
        phone=Mock()
        now=int(time.time()//900)*900000
        for d,side in [(1,'LONG'),(-1,'SHORT')]:
            bars=[dict(t=now-i*900000,c=51122,o=51122,l=51112,h=51132,v=1) for i in range(110,0,-1)]
            bars[-2]['c']-=d*2
            bars[-1]['c']+=d*6
            self.assertEqual(stages.early(bars,now),side)
            self.assertIsNone(stages.early(bars,now+900000))
            s=stages.snapshot(bars,scanner.Market('BTC',1e8,51122),side)
            with tempfile.TemporaryDirectory() as directory,patch.dict(sys.modules,apple_push=phone),patch.dict('os.environ',AUTO_TRADE='false',EARLY_PUSH='true',ALERTS_VERIFIED='true'):
                path=Path(directory)/'events'
                def send():
                    return stages.receive(path,dict(rows=bars,signal=s,body='test'))
                self.assertTrue(send())
                archive.acknowledge(path,s['chart_id'],'mock')
                self.assertFalse(send())
                self.assertEqual(archive.read(path,s['chart_id'])['signal']['kind'],'early')
                s.update(chart_id='1'*32,kind='confirmed',status='Active',quality=7,entry=51122,stop=51122-d*1000,tp1=51122+d*2000,tp2=51122+d*3000,tp3=51122+d*4000,expires_at=now+900000)
                self.assertFalse(send())
                s['quality']=8
                self.assertTrue(send())
                self.assertIn('CONFIRMED ENTRY',phone.signal.call_args.args[2])
