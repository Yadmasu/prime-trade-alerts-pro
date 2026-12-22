from entry_rules import valid_levels, stop_for

def test_structure_and_targets():
    for d,side in [(1,"LONG"),(-1,"SHORT")]:
        rows=[dict(h=100+d*i*.1+.2,l=100+d*i*.1-.2) for i in range(6)]
        assert stop_for(rows,side,100,1)==100-1.5*d
        assert stop_for(rows,side,100,3) is None
        assert stop_for(rows[:1]*6,side,100,1) is None
        s=dict(side=side,entry=100,stop=100-2*d,tp1=100+4*d,tp2=100+6*d,tp3=100+8*d,quality=9)
        assert valid_levels(s)
        for k,v in [('tp1',100),('tp2',float('nan')),('tp3',100),('quality',7),('stop',100)]:
            assert not valid_levels({**s,k:v})

def test_iphone_delivery():
    import asyncio
    from unittest.mock import patch,MagicMock,AsyncMock
    import scanner
    s=dict(side='SHORT',entry=100,stop=102,tp1=96,tp2=94,tp3=92,quality=9,volume=2,chart_id='a'*32)
    m=scanner.Market('TEST',2000000,100,2)
    session=MagicMock()
    response=AsyncMock(status=200)
    response.json.return_value={'id':'provider-test','recipients':1}
    session.post.return_value.__aenter__.return_value=response
    with patch.multiple(scanner,DRY_RUN=False,REST_KEY='mock',IPHONE_SUBSCRIPTION_ID='phone',verify_fresh_signal=AsyncMock(return_value=True)):
        for _ in range(2):
            assert asyncio.run(scanner.send_push(session,m,s))
        a,b=[c.kwargs['json'] for c in session.post.call_args_list]
        assert a['include_subscription_ids']==['phone'] and a['idempotency_key']==b['idempotency_key']
        assert all(x in a['contents']['en'] for x in ['ENTRY 100','SL 102','TP1 96','TP2 94','TP3 92'])
        assert not asyncio.run(scanner.send_push(session,m,{**s,'tp2':92}))
        assert session.post.call_count==2

def test_history_is_idempotent(tmp_path,monkeypatch):
    import scanner, sqlite3
    monkeypatch.setattr(scanner,"STATE_FILE",tmp_path/"state")
    for _ in range(2):
        scanner.record_acceptance("eth-long-1",scanner.Market("ETH",1,1),{"entry":1})
    with sqlite3.connect(tmp_path/"prime-history.sqlite3") as db:
        assert db.execute("select count(*) from accepted").fetchone()==(1,)
