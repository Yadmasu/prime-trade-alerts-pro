import pytest
from risk_management import (simulate, POLICIES, break_even, protected_stop, trailing_level,
                             precise, planned_rr, STEP, HOUR)
from costs import settle


def inputs(d):
    t = HOUR*1000
    s = dict(side='LONG' if d==1 else 'SHORT',entry=100,stop=100-d*3,
             quality=8,volume=2,status='Active',tp1=100+d,tp2=100+d*2,tp3=100+d*3,
             max_drift=.1,confirmed_at=t,candle=t-STEP,expires_at=t+STEP,
             zones=[dict(price=100+d*i,rr=i/3) for i in (1,2,3)])
    def bar(k):
        return dict(t=k,o=100,c=100,h=100.2,l=99.8,v=100)
    rows=[bar(t-i*STEP) for i in range(30,0,-1)]
    hours=[bar(t-i*HOUR) for i in range(30,0,-1)]
    future=[bar(t+i*STEP) for i in range(16)]
    return s,rows,hours,future,{t+i*HOUR:.0001 for i in (1,2,3)}


@pytest.mark.parametrize('d',[1,-1])
def test_reference_partial_funding_and_breakeven(d):
    s,m,h,b,rates=inputs(d)
    k='h' if d==1 else 'l'
    b[0][k]=s['tp1']
    old=settle(s,b,rates)
    replay=simulate(s,m,h,b,rates,POLICIES['baseline'])
    for k1 in ('exit_ms','net_r','fees_r','slippage_r','funding_r'):
        assert replay[k1]==pytest.approx(old[k1])
    r=simulate(s,m,h,b,rates,POLICIES['thirds'])
    assert r['funding_r']==pytest.approx(d*3*.01*2/3/3)
    assert [leg[3] for leg in r['legs']]==pytest.approx([1/3,2/3])
    b[1]['o']=100+d*.5
    b[1][k]=100+d*.6
    r=simulate(s,m,h,b,rates,POLICIES['breakeven'])
    assert r['exit_ms']==b[2]['t']
    assert r['legs'][-1][2]==pytest.approx(break_even(100,d,.001))
    assert r['net_r']==pytest.approx(old['net_r']/3)
    b[0][k]=s['tp3']
    r=simulate(s,m,h,b,rates,POLICIES['thirds'])
    assert [x[1] for x in r['legs']]==['TP1','TP2','TP3']
    assert sum(x[3] for x in r['legs'])==pytest.approx(1)
    b[0]['l' if d==1 else 'h']=s['stop']
    assert simulate(s,m,h,b,rates,POLICIES['thirds'])['reason']=='SL'


@pytest.mark.parametrize('d',[1,-1])
def test_cost_basis_and_safe_rejections(d):
    s,m,h,b,rates=inputs(d)
    price=break_even(100,d,.001,.015)
    assert d*(price-100)-.001*(price+100)-.015==pytest.approx(0)
    assert planned_rr(d,100,100-3*d,[100+d,100+2*d,100+3*d],.001)<2/3
    for patch in [dict(quality=7),dict(volume=1),dict(status='Expired'),dict(tp1=100)]:
        assert simulate(dict(s,**patch),m,h,b,rates,POLICIES['baseline']) is None
    with pytest.raises(ValueError,match='funding'):
        simulate(s,m,h,b,{},POLICIES['thirds'])
    b[0]['o']=100+d*.15
    assert simulate(s,m,h,b,rates,POLICIES['baseline']) is None


@pytest.mark.parametrize('d',[1,-1])
def test_protected_stop_and_precise_touch(d):
    s,m,h,b,rates=inputs(d)
    hi,lo=('h','l') if d==1 else ('l','h')
    for r in h[-6:-3]:
        r.update(h=r['h']-.5*d,l=r['l']-.5*d,c=r['c']-.5*d,o=r['o']-.5*d)
    m[-3].update(c=100+d*.9)
    m[-3][hi]=100+d
    m[-2]['c']=100+.45*d
    m[-2][hi]=100+.5*d
    m[-2][lo]=100-1.2*d
    m[-1]['c']=100+.6*d
    m[-1][hi]=100+.7*d
    assert precise(m,s['side'])
    stop=protected_stop(m,h,s['side'],100)
    assert d*(stop-m[-2][lo])<0
    m[-1]['c']=100+.4*d
    assert not precise(m,s['side'])
    m[-2][lo]=100
    from scanner import atr
    assert d*(100-protected_stop(m,h,s['side'],100))>=1.5*atr(h)-1e-10


def test_trailing_only_uses_confirmed_pivot():
    s,m,h,b,rates=inputs(1)
    b[0]['h']=101.1
    for i,low in enumerate([99.8,99.7,99.5,99.8,99.9,99]):
        b[i]['l']=low
    assert trailing_level(m+b[:4],1) is None
    stop=trailing_level(m+b[:5],1)
    assert 99<stop<99.5
    result=simulate(s,m,h,b,rates,POLICIES['trail'])
    assert result['exit_ms']==b[6]['t']
    assert result['legs'][-1][2]==stop


def test_minute_resolution_and_no_phantom_trades():
    s,m,h,b,rates=inputs(1)
    bars=[dict(b[0],t=s['confirmed_at']+i*60000) for i in range(240)]
    bars[0].update(h=101.1,c=101)
    bars[1].update(o=101,h=101,l=99,c=101,traded=False)
    bars[2].update(o=101,h=101,l=100,c=100)
    result=simulate(s,m,h,bars,rates,POLICIES['breakeven'])
    assert result['exit_ms']==bars[3]['t']
    assert result['legs'][1][2]==pytest.approx(break_even(100,1,.001))


def test_rr_filter_rejects_without_moving_any_target():
    s,m,h,b,rates=inputs(1)
    old=dict(s)
    from dataclasses import replace
    policy=POLICIES['thirds']
    assert simulate(s,m,h,b,rates,replace(policy,min_net_rr=.5))
    assert simulate(s,m,h,b,rates,replace(policy,min_net_rr=1)) is None
    assert s==old
