# PRIME work checkpoint · 2026-12-23

Resume on staging/prime-closed-bars-20261223 at the commit containing this file. Read changes since this checkpoint before editing. Update this file in each completed component commit. Keep V5 and production separate. Alerts only. Never enable order execution.

## Completed here

Based on 8ee05ea112b39c2364abdeb11eacdc2886e3c9f1. PRIME now checks stop distance against the fresh quote on each push attempt, matching the replay bounds of 1.5% through 3%. Original drift, structure, volume, freshness and target checks remain intact. Four false accepts reproduced before the fix. All 12 mocked LONG and SHORT cases passed after it. Run only if affected with `python -m unittest discover -s tests -p test_quote_risk.py`. No production rollout. The user already confirmed one PRIME iPhone test. Do not resend.

## Resume here

Next component is historical replay input validation. In replay_market.evaluate, the low-volume shortcut skips hourly and four-hour warmup checks. diagnose.audit also skips history checks on low volume. Validate the first decision's history before filtering in both paths and cover truncated all-low-volume datasets. Preserve strategy thresholds. Then use the existing 39-market dataset if available to reconcile 127,296 decisions with diagnose and replay results. The quote fix does not explain zero qualifying trades.

Preserve the separate V6 integration branch staging/prime-v6-20261222 (ed61613). Remaining work includes Bot 1 and Bot 3 Telegram verification, V6 integration and production acceptance, Early Coin Finder and Solana verification, then Railway stability before Vultr retirement. Consolidate any access needs. Do not repeat passed checks without relevant changes.
