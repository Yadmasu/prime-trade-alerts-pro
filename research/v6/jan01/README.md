# January 1 V6 validation

Hold deployment. All three variants lost money after costs in both windows.
The baseline uses the production strategy from a6341ed. The comparison uses the same per-market candles, hourly funding and four-hour TP1 exit model in each window.
The original 81813bf changed early watch dispatch only. The baseline models unrestricted closed-cross notifications before that change.

The 47 native perpetual markets in metrics.json each supplied 4,900 consecutive 15-minute Hyperliquid candles. TON, PEPE and ASTR did not return usable series under those exact names. Higher frames aggregate UTC-aligned completed bars only. The historical interval runs November 29 through December 20, 2026 UTC. December 21–31 is the chronological holdout. Entries without a full 16-bar forward window inside their own split are omitted. Warm-up bars may precede each split.

Results use next open, stop first on ties, TP1 or a four-hour time exit, 5 bp fees and 5 bp slippage per side and historical funding. One unit of R equals initial stop distance. Drawdown accumulates realized R at each exit timestamp. Signals count unique accepted simulations per market, direction and breakout. Daily alerts combine simulated early and confirmed events, assuming all test markets enabled. Historical depth, live verification latency, daily eligibility, open interest, device settings and actual delivery are outside this candle replay. The data sample does not measure full scanner coverage or HIP-3 performance.

For corrected runs, the minimum volume gate is evaluated at 1.0× and the same candidates are filtered at 1.2× and 1.5× before deduplication. Passing volume earns one point at every threshold. The independent dashboard comparison runs all three thresholds on the saved SUI regression, sampled clocks and candidate events.

## Reproduction

Use a clean repository checkout with requirements installed. From the repository root run the following using Bash. Hyperliquid limits the historical candles available through its API. For later runs use archived data matching the hashes in metrics.json. The download helper only requests public market data.

```bash
set -eu -o pipefail
suite=research/v6/jan01
mkdir -p results
python "$suite/download.py"
baseline=$(mktemp -d)
git archive a6341edd5e2f1635e9380352a3a2162ff5d301dc | tar -x -C "$baseline"
for path in data/*.rates; do
  name=$(basename "$path" .rates)
  PYTHONPATH="$baseline" python "$suite/replay_engine.py" "data/$name.json" > "results/$name.old"
  PYTHONPATH="$PWD" python "$suite/replay_engine.py" "data/$name.json" > "results/$name.new"
done
PYTHONPATH="$PWD" python "$suite/summarize_replay.py"
PYTHONPATH="$PWD" python "$suite/parity_cases.py" | node "$suite/verify_decisions.cjs"
```
