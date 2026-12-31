import sqlite3
from unittest.mock import patch
import pytest
import scanner
from entry_rules import sequence, valid_levels


@pytest.mark.parametrize("side,d", [("LONG",1),("SHORT",-1)])
def test_existing_alignment_held_touch_and_no_second_break(side,d):
    now=1798631100000
    def frame(step,n):
        a=[]
        for i in range(n):
            p=100+d*.04*(i-n+1)
            a.append(dict(t=(now//step-n+i)*step,o=p,c=p,h=p+.1,l=p-.1,v=100))
        return a
    m,h,f=frame(900000,120),frame(3600000,100),frame(14400000,100)
    for i,price in [(-3,100+d*.65),(-2,100+d*.25),(-1,100+d*.45)]:
        o=100+d*.2
        m[i].update(o=o,c=price,h=max(o,price)+.03,l=min(o,price)-.03)
    m[-2]['l' if d==1 else 'h']=100-d*.05
    m[-1]['v']=170
    # Confirmed prior swing levels, well before the breakout.
    for r in f:
        r["h"]+=.2
        r["l"]-=.2
    for i,delta in [(-35,.72),(-29,.80),(-23,.89)]:
        m[i]['h' if d==1 else 'l']=100+d*delta
    assert not scanner.breaks_structure(m,side)
    assert not any(scanner.recent_crosses(*[scanner.ema([r['c'] for r in m],n) for n in (9,21)]))
    with patch('scanner.time.time',return_value=now/1000+120):
        sig=scanner.confirmed_signal(m,h,f)
        assert sig and sig['side']==side and valid_levels(sig)
        orh,orl,vwap=scanner.opening_range_and_vwap(m)
        for bad in [(orh,orl,sig['entry']), (sig['entry'],sig['entry'],vwap)]:
            with patch('scanner.opening_range_and_vwap',return_value=bad):
                assert scanner.confirmed_signal(m,h,f) is None
        assert sig['confirmed_at']==now
        assert sig['expires_at']==now+scanner.DELIVERY_WINDOW*1000
        assert scanner.confirmed_signal(m[:-5]+m[-4:],h,f) is None
        assert scanner.confirmed_signal(m,h,list(reversed(f))) is None
        m[-1]['v']=50
        assert scanner.confirmed_signal(m,h,f) is None
        m[-1]['v']=170
    with patch('scanner.time.time',return_value=now/1000+scanner.DELIVERY_WINDOW):
        assert scanner.confirmed_signal(m,h,f) is None
    assert not sequence(m+[m[-1]],side)[1]
    m[-2]['c']=100-d*.05
    assert not sequence(m,side)[1]


def test_permanent_and_unique(tmp_path,monkeypatch):
    monkeypatch.setattr(scanner,"STATE_FILE",tmp_path/"state")
    market=scanner.Market("TEST",2000000,100)
    for t in [1,400*86400,400*86400]:
        with patch("scanner.time.time",return_value=t):
            scanner.record_acceptance(str(t),market,{"candle":t})
    with sqlite3.connect(tmp_path/"prime-history.sqlite3") as db:
        assert db.execute("SELECT count(*) FROM accepted").fetchone()[0]==2


def test_liquidity_accounting_includes_multiple_reasons(monkeypatch):
    monkeypatch.setattr(scanner,'BTC_EXCLUDED',False)
    monkeypatch.setattr(scanner,'MIN_24H_NOTIONAL',1e6)
    assert scanner.Market('BTC',1e6,100,2,1e5).exclusions()==[]
    assert scanner.Market('xyz:X',1e6-1,100,2,1e5-1).exclusions()==['daily_volume','open_interest']
    assert scanner.Market('X',2e6,float('nan'),0,0).exclusions()==['invalid_price','open_interest']
    assert scanner.Market('X',0,0,0,0,'invalid_metadata').exclusions()==['invalid_metadata']
