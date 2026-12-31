import pytest
from costs import settle,stats

def test_costs():
    s=dict(side='LONG',entry=100,stop=98,tp1=104,max_drift=.2)
    bars=[dict(t=i*900000,o=100,h=101,l=99,c=100) for i in range(16)]
    with pytest.raises(ValueError):settle(s,bars,{})
    bars[4].update(l=97,h=105)
    a=settle(s,bars,{3600000:.001})
    assert a['reason']=='SL' and a['funding_r']==.05 and a['net_r']==pytest.approx(-1.149)
    bars[4].update(l=95,h=101)
    b=settle(dict(s,side='SHORT',stop=102,tp1=96),bars,{3600000:.001})
    assert b['funding_r']==-.05 and b['reason']=='TP1'
    assert stats([a,b])['max_drawdown_r']==0  # same exit candle, net positive
    later=dict(b,exit_ms=b['exit_ms']+900000)
    assert stats([a,later])['max_drawdown_r']==pytest.approx(1.149)
    assert stats([])['net_r'] is None
