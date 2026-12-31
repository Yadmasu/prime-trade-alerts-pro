import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import costs
import scanner


class QuoteRisk(unittest.IsolatedAsyncioTestCase):
    async def test_live_matches_replay(self):
        market = SimpleNamespace(coin='BTC')
        context = dict(dayNtlVlm=1e10, openInterest=1e6)
        data = [{'universe': [{'name': 'BTC'}]}, [context]]
        for side, d in [('LONG', 1), ('SHORT', -1)]:
            for risk, move, allowed in [
                (1.5, 0, True), (3, 0, True), (1.5, -.1, True), (.1, -.15, False), (.1, .25, False),
                (3, .1, True), (2, .2, True), (2, .6, False)
            ]:
                with self.subTest(side=side, risk=risk, move=move):
                    signal = dict(side=side, entry=100, stop=100-d*risk,
                                  tp1=100+2*d*risk, candle=0, max_drift=.5)
                    quote = context['midPx'] = 100+d*move
                    bars = [dict(t=i*900000, o=quote, h=quote, l=quote, c=quote)
                            for i in range(16)]
                    replay = costs.settle(signal, bars, {i*3600000: 0 for i in range(1, 4)})
                    self.assertEqual(replay is not None, allowed)
                    with (
                        patch.object(scanner.time, 'time', return_value=901),
                        patch.object(scanner, 'metadata', AsyncMock(return_value=data)),
                        patch.object(scanner, "check_book", AsyncMock(return_value=True)),
                        patch.object(scanner, 'untouched_since_confirmation',
                                      AsyncMock(return_value=True)) as check,
                    ):
                        live = await scanner.verify_fresh_signal(None, market, signal)
                        self.assertEqual(live, allowed)
                        self.assertEqual(check.await_count, int(allowed))

    def test_book_side_age_spread_drift_and_risk(self):
        market = scanner.Market('xyz:TEST',2e6,100)
        def valid(bid,ask,side='LONG',age=100,stop=98):
            book=dict(coin=market.coin,time=100000-age,levels=[[dict(px=bid)],[dict(px=ask)]])
            signal=dict(side=side,entry=100,stop=stop,tp1=104 if side=='LONG' else 96,max_drift=.2)
            return scanner.executable_quote_ok(book,market,signal,100000)
        self.assertTrue(valid(99.99,100.01))
        self.assertTrue(valid(99.99,100.01,'SHORT',stop=102))
        self.assertFalse(valid(99.9,100.1))
        self.assertFalse(valid(100.21,100.22))
        self.assertFalse(valid(99.99,100.01,age=15001))
        self.assertFalse(valid(99.99,100.01,age=-1))
        self.assertTrue(valid(99.99,100.01,stop=97))
        self.assertTrue(valid(99.99,100.01,'SHORT',stop=103))
        self.assertFalse(valid(100.02,100.01))
