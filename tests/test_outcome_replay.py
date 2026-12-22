import unittest
from outcome_replay import replay
class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.s=dict(side='LONG',entry=100,stop=98,tp1=104,tp2=106,tp3=108)
    def run_case(self,bars,end=60000):
        return replay(self.s,bars,0,end)
    def test_sl(self): self.assertEqual(self.run_case([dict(t=0,h=101,l=97)])['status'],'SL')
    def test_tp3(self): self.assertEqual(self.run_case([dict(t=0,h=109,l=99)])['status'],'TP3')
    def test_ambiguous(self): self.assertEqual(self.run_case([dict(t=0,h=109,l=97)])['status'],'AMBIGUOUS')
    def test_gap(self): self.assertEqual(self.run_case([],60000)['status'],'UNVERIFIED_GAP')
    def test_partial(self): self.assertEqual(self.run_case([dict(t=0,h=109,l=97)],30000)['status'],'UNVERIFIED_DATA')
    def test_short(self):
        self.s=dict(side='SHORT',entry=100,stop=102,tp1=96,tp2=94,tp3=92)
        self.assertEqual(self.run_case([dict(t=0,h=101,l=91)])['status'],'TP3')
    def test_partial_target_then_stop(self):
        r=self.run_case([dict(t=0,h=104,l=99),dict(t=60000,h=103,l=97)],120000)
        self.assertEqual((r['status'],r['tp_reached']),('SL',1))
if __name__=='__main__': unittest.main()
