import unittest
from partial_exit_research import settle_partial

class PartialExitTests(unittest.TestCase):
    def run_case(self, side, high, low, weights=(.5,.3,.2)):
        d=1 if side=="LONG" else -1
        signal=dict(side=side,entry=100,stop=100-2*d,tp1=100+2*d,tp2=100+4*d,tp3=100+6*d,max_drift=1)
        bars=[dict(t=i*900000,o=100,h=high,l=low,c=100) for i in range(16)]
        return settle_partial(signal,bars,{i*3600000:0 for i in range(1,4)},weights,0,0)
    def test_long_all_targets(self):
        self.assertAlmostEqual(self.run_case("LONG",106,99)["net_r"],1.7)
    def test_short_all_targets(self):
        self.assertAlmostEqual(self.run_case("SHORT",101,94)["net_r"],1.7)
    def test_stop_priority(self):
        self.assertAlmostEqual(self.run_case("LONG",106,98)["net_r"],-1)
    def test_tp1_only(self):
        self.assertAlmostEqual(self.run_case("LONG",102,99,(1,0,0))["net_r"],1)
    def test_partial_timeout(self):
        self.assertAlmostEqual(self.run_case("LONG",102,99)["net_r"],.5)

if __name__=="__main__":
    unittest.main()
