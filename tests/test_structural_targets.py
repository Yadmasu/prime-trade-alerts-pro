import pytest
import scanner
from entry_rules import covers_costs, valid_levels
from target_replay import excursion


@pytest.mark.parametrize('side,d',[('LONG',1),('SHORT',-1)])
def test_target_levels_independent_of_stop_and_future(side,d):
    m,h,f=([dict(c=100,h=100.5,l=99.5) for _ in range(60)] for _ in range(3))
    key='h' if d==1 else 'l'
    for bars,i,dist in [(m,8,.9),(m,17,.94),(h,10,1.15),(f,44,1.4),(m,36,9)]:
        bars[i][key]=100+d*dist
    m[-2][key]=100+d*.7  # unconfirmed swing
    for risk in (.4,5):
        zones=scanner.structure_targets(m,h,f,side,100,100-d*risk)
        assert [z['price'] for z in zones]==[100+d*x for x in (.5,.9,1.15)]
        assert zones[1]['repeated']
        s=dict(side=side,entry=100,stop=100-d*risk,quality=8,zones=zones,
               tp1=zones[0]['price'],tp2=zones[1]['price'],tp3=zones[2]['price'])
        assert valid_levels(s)
        assert not valid_levels(dict(s,tp2=s['tp2']+.01))
        assert not valid_levels(dict(s,quality=7))
    assert not covers_costs(100,100+d*.15,side)
    assert covers_costs(100,100+d*.3,side)
    for frame in (m,h,f):
        for r in frame:
            r[key]=100+d*.5
    f[13][key]=100+d*1.1
    m[17][key]=100+d*6
    zones=scanner.structure_targets(m,h,f,side,100,100-d*2)
    assert len(zones)==2 and zones[1]['sources']==['4H']


def test_exit_bar_extremes_are_not_assumed_before_a_stop():
    bars=[dict(o=100,h=101,l=99),dict(o=100,h=109,l=97)]
    e=excursion(bars,dict(entry=100,exit=98,bars=2,reason='SL'),'LONG',98)
    assert e==dict(mfe_r=.5,mae_r=1,mfe_upper_r=4.5,mae_upper_r=1)
