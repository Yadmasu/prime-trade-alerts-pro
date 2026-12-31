from structural_exits import fill, STEP, HOUR
import pytest

def fixture():
    return (dict(confirmed_at=0,side='LONG',entry=100,stop=95,tp1=105,tp2=110,tp3=115,max_drift=.2),
            [dict(t=i*STEP,o=100,h=101,l=99,c=100) for i in range(16)])

def test_partial_costs_and_funding():
    s,b=fixture()
    b[0]['h']=106
    b[4]['h']=111
    b[5]['h']=117
    r=fill(s,b,{HOUR:.01},(.5,.3,.2))
    assert r['exit_ms']==6*STEP
    assert r['funding_r']==pytest.approx(.1)
    assert r['net_r']==pytest.approx((8.5-.5-.2085)/5)

def test_gap_and_tie():
    s,b=fixture()
    b[0].update(h=107,l=94)
    assert fill(s,b,{},(.5,.3,.2))['gross_r']==-1
    b[0]['l']=99
    b[1].update(o=90,l=89)
    assert fill(s,b,{},(.5,.3,.2))['gross_r']==-.5

def test_no_optimistic_fill():
    s,b=fixture()
    with pytest.raises(KeyError):fill(s,b,{},(.5,.3,.2))
    b[0]['o']=101
    assert fill(s,b,{},(.5,.3,.2)) is None
