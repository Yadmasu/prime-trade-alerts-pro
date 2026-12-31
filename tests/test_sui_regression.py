import chart_test,scanner,notification_archive as archive,prime_db,apple_push,time
from unittest.mock import patch


def test_sui_snapshot_and_once(monkeypatch,tmp_path):
    p=tmp_path/'archive.db'
    monkeypatch.setenv('PRIME_CHART_TEST_UNTIL',str(int(time.time())+200))
    monkeypatch.setenv('PRIME_SENDER_ONLY','true')
    monkeypatch.setenv('AUTO_TRADE','false')
    with prime_db.transaction(p) as db:
        apple_push.setup(db)
        db.execute("UPDATE apple_device SET active='mock'")
    with patch.object(apple_push,'deliver',return_value=True) as send:
        assert not chart_test.run(p,False)
        assert chart_test.run(p,True)
        assert not chart_test.run(p,True)
        send.assert_called_once()
        r=archive.read(p,send.call_args.args[2]['id'])
        assert r['status']=='accepted' and r['signal']['kind']=='chart_test'
        assert len(r['candles'])==1248
        assert scanner.sequence(r['candles'],'LONG')==(-4,False)
        assert abs(scanner.volume_ratio(r['candles'])-16.81)<.01
        assert len(archive.read(p)['events'])==1


def test_held_touch_after_intervening_bars():
    for d,side in [(1,'LONG'),(-1,'SHORT')]:
        a=[dict(h=101,l=99,c=100) for _ in range(18)]
        for r in a[-5:]:
            r.update(h=100+3*d+.5,l=100+3*d-.5,c=100+3*d)
        a[-2]['l' if d==1 else 'h']=100+d
        assert scanner.sequence(a,side)==(-5,True)
        a[-3]['c']=100
        assert not scanner.sequence(a,side)[1]
