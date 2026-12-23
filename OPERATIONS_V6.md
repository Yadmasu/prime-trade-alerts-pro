# PRIME TRADE ALERTS PRO • staging operations

This branch is a release candidate. Keep production on its existing ref. The private ledger is an invitation-only shared feed. There is no trade execution, checkout, public enrollment, or verified device receipt service.

## Isolated validation

1. Use Python 3.12 with the repository requirements and pytest. Run `python -m pytest -q` and `node --test tests/research.test.cjs` in an isolated checkout. Never run tests from the production volume. Some tests create a disposable history database.
2. Use an independent writable working directory for the scanner with `DRY_RUN=true`. Keep production notification keys out. Use one worker and a dedicated volume. Set PRIME_ORIGIN to the canonical HTTPS origin with no trailing slash. Only serve behind HTTPS. Without an origin there is no browser portal. A separate PRIME_HISTORY_TOKEN enables the operator API and must never reach client code.
3. Use `python portal.py /data/prime-history.sqlite3 ACCOUNT_ID` on the staging host to provision or reset an invitation, with the actual history path. Enter the password interactively. Reset invalidates existing sessions. The members database is a separate sibling file. No payment method or checkout is enabled.
4. Check that unauthenticated dashboard reads fail, the account cookie is Secure and HttpOnly, logout revokes access and dry scans appear with deferred totals. Verify a cold restart with the same staging volume. Confirm production origins, stored recipients, external scripts and OneSignal service-worker scope separately before any rollout.
5. For offline replay, store raw candleSnapshot arrays in the working directory as SYMBOL15m.json, SYMBOL1h.json and SYMBOL4h.json with at least 46, 60 and 88 days respectively. Run `python replay_market.py SYMBOL END_MS` at a UTC 15-minute boundary. This models next-open entry, first target or stop, stop priority on same-bar ties and a 16-bar time exit. Round-trip costs are assumed at 20 bps. Historical depth, OI, partial fills and funding are unverified.
6. The ledger separately replays provider acceptances beginning at the next full minute through SL or TP3. It skips the acceptance minute, assumes entry at the stated price and ignores partial exits. Do not compare it to actual account performance. Unresolved gaps need a trusted archive. Do not seed live history from research output.

## Rollback and cutover

- Record the last healthy release, service start command, variable names, mount and domain before cutover. Back up the volume and test an isolated restore including SQLite integrity and event counts. Keep the V5 frontend and worker available.
- Require an authenticated history round trip, restart and duplicate tests, authorized market coverage, device receipt evidence and matching channel receipts before changing traffic. Never run two live senders for a channel.
- If a check fails, stop new traffic to V6. Disable its outbound worker before switching the frontend and worker to their previous verified deployments. Preserve the new volume and receipts. Reconcile accepted event IDs and provider acknowledgements before resuming. Never overwrite a live database with an older snapshot to roll back code.
- Verify V5 market loading, one scanner per route, current closed bars and no duplicate alerts. Retain the old host until the replacement has a proven live delivery path. Keep automatic trading and billing disabled.
