from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch,MagicMock,AsyncMock
from collections import Counter
import scanner,asyncio

class Delivery(IsolatedAsyncioTestCase):
    async def test_late_candle_retried_once(self):
        market=scanner.Market('TEST',2000000,100)
        rows=[dict(t=0,v=10)]*110
        for later,reason in [(rows,'stale_15m'),(rows+[dict(t=900000,v=1)],'volume_prefilter')]:
            counter=Counter()
            with patch.object(scanner.time,'time',return_value=1801),patch.object(scanner,'candles',side_effect=[rows,later]) as fetch,patch.object(asyncio,'sleep',new_callable=AsyncMock):
                _,sig=await scanner.scan_market(None,asyncio.Semaphore(1),market,counter)
                self.assertIsNone(sig)
                self.assertEqual(fetch.await_count,2)
                self.assertEqual(counter[reason],1)

    async def test_iphone_only(self):
        s=dict(candle=0,side='SHORT',entry=100,stop=102,tp1=96,tp2=94,tp3=92,quality=9,volume=2,first=-900000,history_hash='mock',chart_id='a'*32)
        m=scanner.Market('TEST',2000000,100,2)
        session=MagicMock()
        response=AsyncMock(status=200)
        response.json.return_value={'id':'provider-test','recipients':1}
        session.post.return_value.__aenter__.return_value=response
        with patch("notification_archive.prepare",return_value=True), patch("notification_archive.acknowledge"), patch.object(scanner.time,"time",return_value=910),patch.multiple(scanner,DRY_RUN=False,REST_KEY='mock',IPHONE_SUBSCRIPTION_ID='phone',verify_fresh_signal=AsyncMock(return_value=True)):
            for _ in range(2):
                self.assertTrue(await scanner.send_push(session,m,s))
            a,b=[c.kwargs['json'] for c in session.post.call_args_list]
            self.assertEqual(a["ttl"],scanner.DELIVERY_WINDOW-10)
            with patch.object(scanner.time,'time',return_value=900+scanner.DELIVERY_WINDOW):
                self.assertFalse(await scanner.send_push(session,m,s))
            self.assertEqual(a['include_subscription_ids'],['phone'])
            self.assertEqual(a['idempotency_key'],b['idempotency_key'])
            self.assertFalse(await scanner.send_push(session,m,{**s,'tp2':92}))
            self.assertEqual(session.post.call_count,2)

    async def test_registered_device_match(self):
        from tools import check_prime_iphone as helper
        good=dict(id="test-581dc177",device_type=17,device_model="iPhone",identifier="mock")
        for users,expected in [([good],good["id"]),([good,good],""),([], ""),([{**good,"invalid_identifier":True}],""),([{**good,"device_model":"desktop"}],"")]:
            with patch.multiple(scanner,REST_KEY="mock",IPHONE_SUBSCRIPTION_ID="",DRY_RUN=True),patch.object(helper,"api",return_value=dict(players=users,total_count=len(users))) as endpoint:
                await scanner.resolve_phone()
                self.assertEqual(scanner.IPHONE_SUBSCRIPTION_ID,expected)
                self.assertEqual(endpoint.call_count,1)
                self.assertTrue(endpoint.call_args.args[0].startswith("players?"))
