from entry_rules import valid_levels, stop_for

def test_structure_and_targets():
    for d,side in [(1,"LONG"),(-1,"SHORT")]:
        rows=[dict(h=100+d*i*.1+.2,l=100+d*i*.1-.2) for i in range(6)]
        assert stop_for(rows,side,100,1)==100-1.5*d
        assert stop_for(rows,side,100,3)==100-4.5*d
        assert stop_for(rows[:1]*6,side,100,1) is None
        s=dict(side=side,entry=100,stop=100-2*d,tp1=100+4*d,tp2=100+6*d,tp3=100+8*d,quality=9)
        assert valid_levels(s)
        for k,v in [('tp1',100),('tp2',float('nan')),('tp3',100),('quality',7),('stop',100)]:
            assert not valid_levels({**s,k:v})
