import unittest
from unittest.mock import patch

import diagnose
import replay_market


class HistoryCoverage(unittest.TestCase):
    def test_low_volume_cannot_hide_missing_warmup(self):
        end = 20 * 86400000
        for module, run in [(diagnose, diagnose.audit), (replay_market, replay_market.evaluate)]:
            for missing in ('15m', '1h', '4h', None):
                with self.subTest(run=run.__name__, missing=missing):
                    def candles(symbol, frame, step, cutoff):
                        # At the first 15m close, no hour of this day has closed.
                        count = {'15m': 1248 + 96, '1h': 408 + 24, '4h': 270 + 6}[frame]
                        return [dict(t=cutoff-j*step, v=0) for j in
                                range(count - int(frame == missing), 0, -1)]

                    with patch.object(replay_market, 'load', candles):
                        if missing:
                            with self.assertRaisesRegex(ValueError, 'short'):
                                run('BTC', end, 1)
                        else:
                            result = run('BTC', end, 1)
                            if module is replay_market:
                                self.assertEqual(result['counts'], {'low_volume': 96})
                            else:
                                self.assertEqual(result, {})
