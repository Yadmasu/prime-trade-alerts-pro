import asyncio
from unittest.mock import patch
import scanner as s

def test_new_stream_close_can_pass_a_stalled_rest_queue():
    async def run():
        sem=asyncio.Semaphore(0)
        m=s.Market('fixture',2e6,100)
        cache={}
        async def worker():
            async with s.market_slot(sem,m):
                return True
        with patch.object(s,'_history_cache',cache),patch.object(s.time,'time',return_value=1800.3):
            task=asyncio.create_task(worker())
            await asyncio.sleep(.01)
            assert not task.done()
            cache[(m.coin,'15m',13)]=[dict(t=900000)]
            assert await asyncio.wait_for(task,1)
            assert sem.locked()
    asyncio.run(run())

def test_stream_lookback_does_not_shrink_with_arrival_delay():
    step=900000
    key=('fixture','15m',13)
    cache={key:[dict(t=i*step) for i in range(1248)]}
    row=dict(s='fixture',i='15m',o=1,c=1,h=1,l=1,v=2)
    pending={}
    with patch.object(s,'_history_cache',cache),patch.object(s,'_stream_dirty',set()):
        for i in (1248,1249):
            s.ingest_candle(dict(row,t=i*step),pending,{'fixture'},i*step+1711)
    assert len(cache[key])==1248 and cache[key][0]['t']==step

def test_delayed_close_does_not_block_other_markets():
    async def run():
        sem=asyncio.Semaphore(1)
        m=s.Market('fixture',2e6,100)
        async def delayed(_):
            assert not sem.locked()
        old=[dict(t=0)]*110
        from collections import Counter
        gates=Counter()
        with patch.object(s,'candles',side_effect=[old,old]),patch.object(s.time,'time',return_value=1801),patch.object(s.asyncio,'sleep',delayed):
            assert await s.scan_market(None,sem,m,gates)==(m,None)
            assert gates=={'stale_15m':1}
            assert not sem.locked()
    asyncio.run(run())
