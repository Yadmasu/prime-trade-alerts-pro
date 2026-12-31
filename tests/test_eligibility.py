import asyncio,json
from unittest.mock import patch
import scanner as s


def test_reentry_and_reasons():
    def sample(price,volume,oi):
        return [dict(universe=[dict(name="R",szDecimals=2)]),
                [dict(midPx=price,markPx="10",dayNtlVlm=volume,openInterest=oi)]]
    responses=[[None],sample("0","999999","9999"),[None],sample("0","1000000","10000"),
               [None],sample("10",None,None)]
    async def run():
        with patch.object(s,"post",side_effect=responses):
            for expected in (["daily_volume","open_interest"],[],["missing_volume","missing_open_interest"]):
                rows=await s.discover_markets(None)
                assert rows[0].mid==10 and rows[0].exclusions()==expected
    asyncio.run(run())


def test_five_minute_identity_and_spacing():
    bars=[dict(s="para:UNITREE",i="5m",t=n*300000,T=(n+1)*300000-1,o=2,h=4,l=1,c=3,v=5) for n in range(3)]
    assert s.closed_quarter(bars,"para:UNITREE",0,"5m")==dict(o=2,h=4,l=1,c=3,v=15,t=0)
    for bad in (bars[:-1],bars[::-1],bars[:2]+bars[:1],[dict(bars[0],v=0)]+bars[1:]):
        assert s.closed_quarter(bad,"para:UNITREE",0,"5m") is None
    assert s.closed_quarter(bars,"UNITREE",0,"5m") is None


def test_snapshot_change_only(monkeypatch,capsys):
    monkeypatch.setattr(s,"_last_exclusions",None)
    inv={str(i):dict(volume_usd=5,oi_usd=8,excluded=['daily_volume','open_interest']) for i in range(251)}
    s.log_exclusions(inv)
    lines=capsys.readouterr().out.splitlines()
    assert len(lines)==27
    assert len({r[0] for l in lines[:-1] for r in json.loads(l.split(' ',4)[4])})==251
    s.log_exclusions(inv)
    assert not capsys.readouterr().out
    inv["0"]["excluded"]=[]
    s.log_exclusions(inv)
    assert '251 250 ' in capsys.readouterr().out
