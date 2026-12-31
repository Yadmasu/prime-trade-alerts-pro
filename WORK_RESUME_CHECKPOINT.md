# PRIME V6 • Railway iPhone push

Branch fix/v6-sequential. Base 5e6822d1a4bd9b6f2f9b57997502eb4127da05e0. Resolve the implementation SHA with git log -1 --format=%H -- apple_push.py. Research remains separate at 9b55ed7c9ad8464abc1335e02fc1b7ecfc13f502.

The old OneSignal SDK rejects Railway with “Can only be used on: https://yadmasu.github.io”. Preserve that origin. Railway uses its own root worker and Apple Web Push. Only the signed-in single owner can pair. Test acceptance and receipt are separate. Delivery proof is in the notification URL fragment and expires after 15 minutes. Never record endpoints, keys or proof in logs. Keep the sender volume. Keep automatic execution off and confirmed sends in dry run.

53 Python tests, 30 subtests and 36 JS tests passed, including local authenticated sender round trip with simulated Apple delivery. No strategy release.

Next verify both production services run the implementation SHA, /api/push-status has apple.publicKey and dry_run true, and the worker is served. Then use the existing installed Railway app, sign in, tap PAIR IPHONE · SEND TEST and confirm from the banner. Verify exact device match and persisted history. Physical iOS receipt still required. Do not enable live alerts pending strategy validation.

## Production verification • 2026-12-31

Both existing Railway services report SUCCESS pinned to 8e8f7f4e2f3a2b1ccb91999aba20b22f27c49ab3 on fix/v6-sequential. Live dashboard, device script, root worker and receipt script matched GitHub byte for byte. Live Apple public key available, single-owner eligibility true, unsigned device check HTTP 401, scanner current, archive ready, dry run true and auto_trade false. Local Chromium activated /prime-worker.js at root scope. No physical iPhone confirmation at this checkpoint.

Next inspect /api/push-status apple.paired (ignore legacy target_resolved), sender logs for Apple push acceptance and receipt confirmation, then confirm DEVICE VERIFIED on the actual iPhone and test record after reopening Notification History. No further reinstall. No automatic fallback to the old GitHub target. Keep the trading and live alert gates closed.

## Header receipt fix from 772e331

User confirmed physical delivery of 3863. A later 6790 replaced it. The highlighted header scrolled to settings and did not open the test. OPEN TEST now opens the latest accepted test in the dashboard. New worker keeps the latest receipt locally for up to 15 minutes of usability. Existing visible notifications can be read when supported. Only device proof plus a user confirmation can pair. 53 Python tests, 30 subtests, 36 JS tests and a local Chromium receipt recovery and cleanup simulation passed. Deploy dashboard only. Keep sender at 8e8f7f4. Next verify physical tap, apple.paired, and reopened history.

## Verified continuation

Physical TEST 2845 receipt and device mapping confirmed in sender logs at 2026-12-31 07:17:38 UTC. Production remains paired, auto_trade false, dry run true. Dashboard is pinned to 2ea9f1073a725d56552a8179ad6977f4390f10ce and sender to 8e8f7f4e2f3a2b1ccb91999aba20b22f27c49ab3.

Two observed production cycles accounted for 397 markets, 141 eligible, 256 excluded, zero deferred and zero data errors in 8.742 and 8.838 seconds. Exclusions preserve liquidity and safety requirements. Four local mobile browser runs opened LONG and SHORT from Notification History after fresh browser/server starts, verifying exact market, five levels and expired status. Physical history reopening remains awaiting user feedback.

Additional frozen-policy holdout is under hold/ with raw native Hyperliquid snapshots for INJ APT WLD TRX UNI BANANA ONDO STRK XLM VVV PAXG PUMP LIT. Run funding.py then ../prime/risk_replay.py fees new=.=events.jsonl from that directory. No strategy deployment.
