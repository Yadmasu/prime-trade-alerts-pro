import sqlite3
from unittest.mock import patch
import pytest
import apple_push
import notification_archive as archive
import scanner
import stages
from entry_rules import valid_levels, covers_costs, sequence


@pytest.mark.parametrize('d,side',[(1,'LONG'),(-1,'SHORT')])
def test_watch_and_confirmed_archive(tmp_path,monkeypatch,d,side):
    now=1798761600000
    def bar(t,c):
        return dict(t=t,o=c,h=c+.1,l=c-.1,c=c,v=20)
    m=[bar(now-i*900000,100) for i in range(120,0,-1)]
    m[-1]=bar(now-900000,100+d)
    h=[bar(now-i*3600000,100-d*i*.05) for i in range(120,0,-1)]
    assert stages.aligned_watch(m,h,now)==side
    assert not stages.aligned_watch(m,h[:-1],now)
    assert not stages.aligned_watch(m,h[:50]+h[51:],now)
    assert not stages.aligned_watch(m,h[:-1]+[bar(h[-1]['t'],100-d*3)],now)
    assert not stages.aligned_watch(m,h[:-1]+[dict(h[-1],v=float('nan'))],now)
    market=scanner.Market('TEST',2e6,100,2)
    early=stages.snapshot(m,market,side)
    s=dict(early,kind='confirmed',chart_id='c'*32,status='Active',expires_at=now+900000,
           entry=100,stop=100-d*4,tp1=100+d*.4,tp2=100+d*.7,tp3=100+d,quality=8)
    assert valid_levels(s) and valid_levels(dict(s,stop=100-d*.7))
    assert not valid_levels(dict(s,quality=7))
    assert not covers_costs(side,100,100+d*.19)
    path=tmp_path/'prime.db'
    with sqlite3.connect(path) as db:
        apple_push.setup(db)
        db.execute("update apple_device set active='fixture'")
    monkeypatch.setenv('AUTO_TRADE','false')
    monkeypatch.setenv('ALERTS_VERIFIED','true')
    monkeypatch.setenv('EARLY_PUSH','true')
    with patch('time.time',return_value=now/1000+5),patch.object(apple_push,'deliver',return_value=True) as send:
        assert not stages.receive(path,dict(signal=early,rows=m,hours=h[:-1]))
        for plan in (early,s):
            packet=dict(signal=plan,rows=m,hours=h,body='test')
            assert stages.receive(path,packet)
            assert not stages.receive(path,packet)
            assert send.call_args.args[2]['id']==plan['chart_id']
            assert side in send.call_args.args[2]['title']
            saved=archive.read(path,plan['chart_id'])
            assert saved['signal']==plan and saved['candles']==m
        assert send.call_count==2
        assert len(archive.read(path)['events'])==2


def test_retest_requires_distinct_closes_and_holding():
    m=[dict(t=i*900000,h=101,l=99,c=100) for i in range(20)]
    m[-3].update(h=103,c=102)
    m[-2].update(l=101,c=101.2,h=102)
    m[-1].update(l=101.1,c=101.6,h=102)
    assert sequence(m,'LONG')==(-3,True)
    assert not sequence(m[:-1],'LONG')[1]
    m[-1]['c']=101
    assert not sequence(m,'LONG')[1]
