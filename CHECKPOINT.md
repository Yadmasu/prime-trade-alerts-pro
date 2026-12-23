# PRIME work checkpoint · 2026-12-23

Resume on staging/prime-closed-bars-20261223 at the commit containing this file. Read changes since this checkpoint before editing. Update this file in each completed component commit. Keep V5 and production separate. Alerts only. Never enable order execution.

## Completed here

Commit b2d8aa9e16c263ed676b86114b6299ea39839662. PRIME now checks stop distance against the fresh quote on each push attempt, matching the replay bounds of 1.5% through 3%. Original drift, structure, volume, freshness and target checks remain intact. Four false accepts reproduced before the fix. All 12 mocked LONG and SHORT cases passed after it. Run only if affected with `python -m unittest discover -s tests -p test_quote_risk.py`. No production rollout. The user already confirmed one PRIME iPhone test. Do not resend.

Replay and diagnostics now share replay_inputs and check 15m, hourly and four-hour coverage before filtering. Five missing-history cases were previously accepted. All eight synthetic cases now pass in tests/test_replay_history.py. No thresholds changed.

## Replay and coverage

Reran 39 markets, 127296 decisions. See research/strict-window-34d.json. The two remaining shorts had a 24-hour low before TP1 (XMR and xyz:NVDA). Zero trades. No historical profitability estimate. Both Python and browser confirmation logic agree. Keep thresholds unchanged.

At 12:15 UTC PRIME deferred 15 markets and staging deferred 26. Streamed closes now bypass queued history requests. Test the next close on Railway before claiming complete coverage. The scanner remains in dry run. V5 stays separate. Telegram tests require the verified channel and a single TELEGRAM_TEST_ID on each service. Do not resend the PRIME iPhone test. External evidence, verified wallet list and licensed stock and futures feeds remain missing. Leave Vultr running pending reconciliation.
