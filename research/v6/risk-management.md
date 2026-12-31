# Controlled V6 risk replay from c47b4a8

Release held. No scanner, push, or execution settings changed. All policies take existing closed-candle confirmations, preserve quality ≥8 and original structural targets, and retain next-open drift and target-cost checks. A percentage stop limit is never used.

## Execution

Use Python 3.12 with the checkout on PYTHONPATH. In a directory of native Hyperliquid snapshots run `python -m risk_events SYMBOL ... > events.jsonl`. Use --archive for the earlier Nov 6–10 dataset and --calendar for Nov 11 04:00–24:00 UTC. For previously evaluated windows use c47b4a8 target_replay.py event files. From the checkout run `python risk_replay.py funding new=candles=events.jsonl > results.jsonl`, appending additional sample specifications before redirection. Run `python minute_check.py minutes funding new=candles=events.jsonl > minutes.jsonl` on available one-minute snapshots, then `python risk_compare.py results.jsonl output minutes.jsonl`. Store unmodified fundingHistory responses in funding/*.json. Each funding hour uses its observed rate times the opening price proxy on remaining units. No live endpoints are called by these modules.

## Rules and interpretation

- Baseline sells or covers the whole position at TP1. Precision requires the first held retest to close in its directional half, then a directional close through that bar's extreme. Local stop protects the latest three completed hourly bars and both retest and confirmation extremes, plus 0.1 H1 ATR, with at least 1.5 H1 ATR distance.
- Thirds exits equally across the three unchanged zones. Breakeven includes round-trip costs and incurred funding on remaining units. Trail uses confirmed 15m pivots with two candles on both sides, buffered by 0.1 ATR. Both start after TP1, effective on the next execution bar. Stop wins ties. Gaps use the worse open. Four-hour expiry.
- Managed combines the local stop, thirds, breakeven and trailing. Primary adds precision. Net floors of 0.5 and 1.0 apply to planned weighted reward divided by stop loss including transaction costs, at confirmation and entry. They assume all targets hit, not expected profit. Future funding is never used to admit trades.
- Risk is one percent of starting equity per original price risk unit. No compounding. Fees and slippage each cost 5 bp per side. Stress doubles both on unchanged fills. Maximum drawdown is measured at final trade closes, grouped by timestamp. No historical OI, level-2 liquidity, exact mark, queue, delivery time or true fills. Current listings can bias selection.
- Common slots reserve four hours per symbol independently of earlier exits. Rejected entries stay in cash. Selection, exit and sizing differences sum to the change in net R. UTC entry-day resampling uses 3,000 draws and does not establish significance or independence.

## Validation

The prior 126 markets produced 117 baseline closes and 67 primary closes over Nov 23–Dec 30. Primary gained 1.87% but fell to −3.32% at doubled costs. Thirty-three additional markets had complete history for Nov 12–Dec 30. XTEN lacked trend history. Their 52 baseline positions lost 5.64% and 27 primary positions lost 7.21%. Of 51 reserved slots on those markets, selecting the 27 entries cost 0.80R, management at equal size added 1.53R, and resizing lost 2.25R. No robust edge. The separate Nov 6–11 calendar check had only seven baseline closes and one primary close. TON was unavailable in the older archive. The calendar data are earlier than the main test, with shorter warmup, not a forward trial.

One-minute sensitivity uses 13 recent opportunities. Two lacked a first-minute trade. NEAR LONG at Dec 30 00:45 UTC reached TP1 during 00:46 and crossed breakeven during 00:47. The combined rule returned +0.032R at minute resolution versus −0.108R waiting until the next quarter. Treat intrabar results as uncertain.
