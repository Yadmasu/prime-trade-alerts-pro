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
                (1.5, 0, True), (3, 0, True), (1.5, -.1, False),
                (3, .1, False), (2, .2, True), (2, .6, False)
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
                        patch.object(scanner, 'untouched_since_confirmation',
                                      AsyncMock(return_value=True)) as check,
                    ):
                        live = await scanner.verify_fresh_signal(None, market, signal)
                        self.assertEqual(live, allowed)
                        self.assertEqual(check.await_count, int(allowed))
