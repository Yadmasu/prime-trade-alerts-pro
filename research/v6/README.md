# V6 validation fixture

**Release held.** The earlier sample lost money at all three volume settings.
The later sample has too few closed trades for reliable inference.
No live orders or notifications were generated for this test.

The Hyperliquid info endpoint returned 397 non-delisted perpetual markets across
the native and named DEX directories. The snapshot sample used the 55 highest
current day-notional markets. Three lacked sufficient history (xyz:ANT, io:NVDA,
xyz:SOXS). Selection by current liquidity introduces survivorship and selection
bias. This is a fixed-universe signal study. Historical open interest, the
live $1M volume and $100K open-interest screens, historical bid/ask quotes,
network availability and device delivery are not simulated.

The cutoff is 2026-12-30 11:45 UTC. Each of the 52 included symbols contributes
26 days followed by 12 held-out days. Use 1,248 closed 15m bars, 408 closed
hourly bars and 270 closed 4H bars at each decision. The historical baseline
runs the scanner from 0aedb63 with its original retest helper. Each column
uses its own first failing check after the volume prefilter. Counts of LONG
and SHORT are candidates before fill checks. A symbol cannot hold overlapping
positions within a scenario. No trade crosses the sample split.

decisions.json models next-open fills. validity.json retries on observed
five-minute opens for the held-out events until the exclusive expiry time.
Delay 0 is normal availability. Delays 5 and 15 simulate interruptions.
The validity experiment isolates timing, drift, untouched levels and quote
risk. It does not model pending-state loss on restart or subsequent EMA
invalidation. It cannot resolve intra-five-minute entries.

Each simulation uses 1% of starting equity per stop, without compounding or a
portfolio exposure limit. Net percentages include 5 bp fee and 5 bp assumed
slippage per side, excluding funding. Slippage is a scenario, not measured
depth. Exit at TP1 or stop, stop first for ambiguous bars, otherwise at the
four-hour deadline. Drawdown is measured on realized equity at grouped exits.
Profit factor is undefined without losses. No thresholds were selected by
optimizing holdout returns. The branch retains 1.5x and defaults to 15 minutes.

With the raw snapshot archive extracted in the working directory, run
compare_v6.py from a checkout with Git history, passing the cutoff in ms
and the symbols in decisions.json. Then run validity_v6.py and
node /path/to/checkout/tools/verify_v6.cjs from the same directory.
