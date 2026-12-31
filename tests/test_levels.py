from entry_rules import valid_levels, stop_for

def test_structure_and_targets():
    for d,side in [(1,"LONG"),(-1,"SHORT")]:
        rows=[dict(h=100+d*i*.1+.2,l=100+d*i*.1-.2) for i in range(6)]
        assert stop_for(rows,side,100,1)==100-1.5*d
        assert stop_for(rows,side,100,3)==100-4.5*d
        assert stop_for(rows,side,100,.5)==100-.75*d
        assert stop_for(rows[:1]*6,side,100,1) is None
        s=dict(side=side,entry=100,stop=100-2*d,tp1=100+4*d,tp2=100+6*d,tp3=100+8*d,quality=9)
        assert valid_levels(s)
        for k,v in [('tp1',100),('tp2',float('nan')),('tp3',100),('quality',7),('stop',100)]:
            assert not valid_levels({**s,k:v})


def test_warning_is_advisory_in_both_directions():
    from entry_rules import wide_stop
    for side,d in [('LONG',1),('SHORT',-1)]:
        for distance in (.75,1.5,3,3.001,5):
            stop=100-d*distance
            assert wide_stop(100,stop)==(distance>3)
            assert valid_levels(dict(side=side,entry=100,stop=stop,quality=8,
                tp1=100+d*2*distance,tp2=100+d*3*distance,tp3=100+d*4*distance))
        # A synthetic negative 4R projection no longer invalidates a positive short stop.
        stop=stop_for([dict(h=100+d*i+1,l=100+d*i-1) for i in range(6)],side,100,100)
        assert stop == (None if side=='LONG' else 250)
