import pytest
from audit_v6 import metrics, retest_follow_through
from costs import settle, stats


@pytest.mark.parametrize('side,edge,increment', [('LONG',102,1),('SHORT',98,-1)])
def test_follow_through_is_a_close_not_a_wick(side,edge,increment):
    bars = [dict(h=102,l=98),dict(c=edge,h=104,l=96)]
    assert not retest_follow_through(bars,side)
    bars[-1]['c'] += increment
    assert retest_follow_through(bars,side)


def test_simultaneous_closes_do_not_create_fictitious_drawdown():
    rows = [dict(exit_ms=t,net_r=r,gross_r=r,fees_r=0,slippage_r=0,funding_r=0)
            for t,r in [(1,-1),(1,2),(2,-.5)]]
    for group in [rows,rows[::-1]]:
        assert stats(group)['max_drawdown_r']==.5
        assert metrics(group)['dd_pct']==pytest.approx(50/101)
        assert metrics(group)['expectancy_r']==pytest.approx(.5/3)


def test_explicit_horizon_preserves_original_exit_and_advisory_stops():
    bars=[dict(t=i*900000,o=100,h=100,l=100,c=100) for i in range(96)]
    rates={r['t']:0 for r in bars}
    for distance in (0.5,5):
        s=dict(side='LONG',entry=100,stop=100-distance,tp1=100+2*distance,max_drift=.1)
        bars[16]['h']=s['tp1']
        assert settle(s,bars[:16],rates)['reason']=='TIME'
        assert settle(s,bars,rates,horizon=96)['reason']=='TP1'
        with pytest.raises(ValueError):
            settle(s,bars,rates)
        with pytest.raises(ValueError):
            settle(s,bars,{},horizon=96)


@pytest.mark.parametrize('side,d', [('LONG',1),('SHORT',-1)])
def test_extension_uses_pre_break_level(side,d):
    from audit_v6 import extension_atr
    from scanner import atr
    bars=[dict(o=100,c=100,h=101,l=99) for _ in range(20)]
    bars[-3].update(c=100+d*2,h=103,l=97)
    bars[-2].update(c=100+d*1.5,h=102,l=98)
    bars[-1].update(c=100+d*4,h=104,l=96)
    assert extension_atr(bars,side)==pytest.approx(3/atr(bars))
