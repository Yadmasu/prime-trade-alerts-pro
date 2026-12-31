import asyncio
from contextlib import closing
from unittest.mock import patch
import history, ledger, prime_db, scanner


def test_minute_recovery():
    rows = [dict(s='xyz:A',i='1m',t=n*60000,T=(n+1)*60000-1,
                 o=n+1,h=n+3,l=n+1,c=n+2,v=2) for n in range(15)]
    assert scanner.closed_quarter(rows,'xyz:A',0)==dict(t=0,o=1,h=17,l=1,c=16,v=30)
    for bad in [rows[:-1],rows[::-1],rows[1:]+rows[-1:]]:
        assert scanner.closed_quarter(bad,'xyz:A',0) is None
    for patch_row in [dict(v=0),dict(v='nan'),dict(s='A'),dict(i='5m'),dict(T=60000),dict(h=1)]:
        assert scanner.closed_quarter([dict(rows[0],**patch_row)]+rows[1:],'xyz:A',0) is None


def test_http_before_phone(tmp_path):
    calls=[]
    async def start(path):
        calls.append('http')
    async def phone():
        calls.append('phone')
    with patch.object(scanner,'STATE_FILE',tmp_path/'state.json'), patch.object(history,'start',start), \
         patch.object(scanner,'resolve_phone',phone), patch.object(scanner,'RUN_ONCE',True), \
         patch.object(scanner.notification_archive,'start_worker',return_value=None), patch.object(scanner,'scan_loop'):
        asyncio.run(scanner.main())
    assert calls==['http','phone']


def test_locked_writer_does_not_block_reader(tmp_path):
    async def run():
        path=tmp_path/'history.db'
        history.record_scan(path,100,0,True,0)
        with closing(prime_db.connect(path)) as db:
            assert db.execute('pragma journal_mode').fetchone()[0]=='wal'
            assert db.execute('pragma busy_timeout').fetchone()[0]==5000
            db.execute('begin immediate')
            job=asyncio.create_task(asyncio.to_thread(history.record_scan,path,146,0,True,0))
            await asyncio.sleep(.05)
            assert not job.done()
            assert (await asyncio.to_thread(history.latest,path))['scans'][0]['markets']==100
            db.rollback()
            await job
        assert history.latest(path)['scans'][0]['markets']==146
        assert ledger.pending(path)==[]
    asyncio.run(run())


def test_private_sender_keeps_archive_without_duplicate_scan(tmp_path,monkeypatch):
    from unittest.mock import AsyncMock
    monkeypatch.setenv("PRIME_SENDER_ONLY","true")
    async def run():
        worker=AsyncMock()
        with patch.object(scanner,'STATE_FILE',tmp_path/'state.json'), patch.object(history,'start'), \
             patch.object(scanner,'resolve_phone'), patch.object(scanner,'DRY_RUN',True), \
             patch.object(scanner.notification_archive,'start_worker',return_value=worker), \
             patch('push_control.controlled_test') as ready, patch.object(scanner,'scan_loop') as scan:
            task=asyncio.create_task(scanner.main())
            await asyncio.sleep(.02)
            assert not task.done()
            ready.assert_awaited_once()
            scan.assert_not_awaited()
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
            worker.cleanup.assert_awaited_once()
    asyncio.run(run())
