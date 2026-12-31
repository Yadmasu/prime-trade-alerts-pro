# PRIME V6 · structural target experiment

**Release held.** Starting point 5661a83. No order submission or paid data.
The original 57 closes reproduced exactly. Of 35 losses, 28 briefly covered round-trip costs.
Twenty positions had three usable levels. Seven former losses became positive after costs.
In that matched set fixed targets returned +0.855R, structural targets +1.543R.
Twenty-nine had fewer than three zones and eight failed cost or fill clearance.
Those are WAIT cases. The portfolio replay evaluates all qualifying entries afresh.

## Replay

Use target_replay.py as a module with the checkout on PYTHONPATH inside a directory
of Hyperliquid snapshots per replay_market.py. For fixed runs copy the runner to
the unchanged 5661a83 checkout. Pass symbols as arguments and use --early before
the symbols for the 42 reserved markets. The 38-day window ends December 31,
2026 00:00 UTC. Split at December 19 00:00 UTC. The extra 11 calendar days
(November 12–22 UTC) use the closed history available since November 10 for 15m,
November 5 for 1H and October 7 for 4H. No trade crosses a boundary.
This is a historical holdout, not forward evidence.

The original 24 and earlier expansion of 60 are listed in replay57.md.
The next 42 native markets by metadata order, excluding previously used universes, were
EIGEN REZ NOT TURBO BRETT IO ZK RENDER POL CELO HMSTR kNEIRO GOAT MOODENG GRASS PURR SAND IOTA ALGO ME MOVE VIRTUAL PENGU USUAL FARTCOIN AIXBT BIO GRIFFAIN SPX S MORPHO TRUMP MELANIA ANIME BERA LAYER KAITO NIL BABY WCT HYPER ZORA.

The new model uses the nearest three confirmed pivot zones and the 24h extreme.
Cluster points within 0.15 hourly ATR and use their nearest edge. Repeat touches
on one timeframe are only liquidity proxies. Allow up to the smaller of twice
4H ATR and 1.5 times the largest of the last six 4H ranges. No distance floor
on SL. Never move past the first obstacle to cover fees or achieve a reward multiple.

The first target must cover modeled costs at signal and fill. Assume 5 bp fees
and 5 bp slippage per side. Stress doubles costs on the same fills. No funding,
historical OI, actual depth, historical liquidity eligibility or real fills modeled.
Fixed risk 1% initial capital, no compounding. Closed-equity drawdown groups
simultaneous exits. Each target is tested separately until SL or four hours,
stop first on ties. Returns use full TP1 exit. Filtered rejects entries more
than one 15m ATR beyond the broken level. It is not active in the scanner.

|Sample|Rule|Side|N|TP1|TP2|TP3|PF|Mean R|Max DD|Net|Stress|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Original 24|Fixed|Both|57|0.0%|0.0%|0.0%|0.48|-0.164|10.42%|-9.33%|-12.27%|
|Original 24|Fixed|LONG|21|0.0%|0.0%|0.0%|0.37|-0.224|4.71%|-4.71%|-5.76%|
|Original 24|Fixed|SHORT|36|0.0%|0.0%|0.0%|0.56|-0.129|5.77%|-4.63%|-6.51%|
|Original 24|Fixed filtered|Both|12|0.0%|0.0%|0.0%|1.06|+0.013|1.64%|+0.15%|-0.44%|
|Original 24|Fixed filtered|LONG|2|0.0%|0.0%|0.0%|0.00|-0.484|0.97%|-0.97%|-1.06%|
|Original 24|Fixed filtered|SHORT|10|0.0%|0.0%|0.0%|1.64|+0.112|1.24%|+1.12%|+0.62%|
|Original 24|Structure|Both|37|78.4%|45.9%|37.8%|1.06|+0.005|2.33%|+0.17%|-1.98%|
|Original 24|Structure|LONG|18|83.3%|66.7%|61.1%|1.06|+0.005|1.27%|+0.08%|-1.03%|
|Original 24|Structure|SHORT|19|73.7%|26.3%|15.8%|1.06|+0.005|1.22%|+0.09%|-0.95%|
|Original 24|Structure filtered|Both|7|85.7%|57.1%|42.9%|0.57|-0.032|0.51%|-0.22%|-0.64%|
|Original 24|Structure filtered|LONG|4|75.0%|50.0%|50.0%|0.13|-0.111|0.51%|-0.44%|-0.67%|
|Original 24|Structure filtered|SHORT|3|100.0%|66.7%|33.3%|—|+0.074|0.00%|+0.22%|+0.03%|
|Earlier expansion 60|Fixed|Both|79|1.3%|0.0%|0.0%|0.76|-0.051|6.82%|-4.05%|-8.23%|
|Earlier expansion 60|Fixed|LONG|23|0.0%|0.0%|0.0%|0.81|-0.032|1.63%|-0.73%|-1.78%|
|Earlier expansion 60|Fixed|SHORT|56|1.8%|0.0%|0.0%|0.74|-0.059|5.19%|-3.32%|-6.45%|
|Earlier expansion 60|Fixed filtered|Both|12|0.0%|0.0%|0.0%|0.37|-0.188|2.26%|-2.26%|-2.82%|
|Earlier expansion 60|Fixed filtered|LONG|3|0.0%|0.0%|0.0%|0.66|-0.075|0.65%|-0.22%|-0.33%|
|Earlier expansion 60|Fixed filtered|SHORT|9|0.0%|0.0%|0.0%|0.30|-0.226|2.04%|-2.04%|-2.49%|
|Earlier expansion 60|Structure|Both|42|73.8%|45.2%|26.2%|0.55|-0.062|3.07%|-2.59%|-5.19%|
|Earlier expansion 60|Structure|LONG|23|78.3%|43.5%|26.1%|0.57|-0.061|1.92%|-1.39%|-2.80%|
|Earlier expansion 60|Structure|SHORT|19|68.4%|47.4%|26.3%|0.51|-0.063|1.78%|-1.20%|-2.39%|
|Earlier expansion 60|Structure filtered|Both|17|76.5%|64.7%|35.3%|0.39|-0.114|2.34%|-1.94%|-2.94%|
|Earlier expansion 60|Structure filtered|LONG|8|75.0%|50.0%|25.0%|0.34|-0.140|1.27%|-1.12%|-1.57%|
|Earlier expansion 60|Structure filtered|SHORT|9|77.8%|77.8%|44.4%|0.45|-0.091|1.29%|-0.82%|-1.37%|
|New 42|Fixed|Both|75|4.0%|1.3%|0.0%|0.88|-0.033|5.55%|-2.51%|-6.29%|
|New 42|Fixed|LONG|24|12.5%|4.2%|0.0%|1.11|+0.031|2.67%|+0.74%|-0.20%|
|New 42|Fixed|SHORT|51|0.0%|0.0%|0.0%|0.76|-0.064|6.23%|-3.26%|-6.08%|
|New 42|Fixed filtered|Both|23|0.0%|0.0%|0.0%|1.10|+0.028|2.45%|+0.64%|-0.78%|
|New 42|Fixed filtered|LONG|5|0.0%|0.0%|0.0%|0.22|-0.476|2.41%|-2.38%|-2.71%|
|New 42|Fixed filtered|SHORT|18|0.0%|0.0%|0.0%|1.96|+0.168|1.38%|+3.02%|+1.93%|
|New 42|Structure|Both|38|71.1%|44.7%|23.7%|1.16|+0.016|2.40%|+0.61%|-1.33%|
|New 42|Structure|LONG|21|76.2%|47.6%|33.3%|1.24|+0.023|1.74%|+0.47%|-0.51%|
|New 42|Structure|SHORT|17|64.7%|41.2%|11.8%|1.08|+0.008|0.71%|+0.14%|-0.82%|
|New 42|Structure filtered|Both|12|91.7%|58.3%|41.7%|4.12|+0.105|0.40%|+1.26%|+0.45%|
|New 42|Structure filtered|LONG|7|100.0%|57.1%|42.9%|—|+0.152|0.00%|+1.07%|+0.59%|
|New 42|Structure filtered|SHORT|5|80.0%|60.0%|40.0%|1.48|+0.038|0.40%|+0.19%|-0.14%|
|New 42 · prior dates|Fixed|Both|25|0.0%|0.0%|0.0%|1.85|+0.147|2.82%|+3.67%|+2.43%|
|New 42 · prior dates|Fixed|LONG|1|0.0%|0.0%|0.0%|—|+0.107|0.00%|+0.11%|+0.09%|
|New 42 · prior dates|Fixed|SHORT|24|0.0%|0.0%|0.0%|1.83|+0.148|2.83%|+3.56%|+2.33%|
|New 42 · prior dates|Fixed filtered|Both|5|0.0%|0.0%|0.0%|1.34|+0.095|1.38%|+0.47%|+0.17%|
|New 42 · prior dates|Fixed filtered|SHORT|5|0.0%|0.0%|0.0%|1.34|+0.095|1.38%|+0.47%|+0.17%|
|New 42 · prior dates|Structure|Both|7|71.4%|71.4%|42.9%|0.37|-0.063|0.44%|-0.44%|-0.98%|
|New 42 · prior dates|Structure|LONG|1|100.0%|100.0%|100.0%|—|+0.014|0.00%|+0.01%|-0.03%|
|New 42 · prior dates|Structure|SHORT|6|66.7%|66.7%|33.3%|0.35|-0.075|0.45%|-0.45%|-0.95%|
|New 42 · prior dates|Structure filtered|Both|2|50.0%|50.0%|50.0%|0.03|-0.140|0.29%|-0.28%|-0.46%|
|New 42 · prior dates|Structure filtered|SHORT|2|50.0%|50.0%|50.0%|0.03|-0.140|0.29%|-0.28%|-0.46%|
|All 126 · common period|Fixed|Both|211|1.9%|0.5%|0.0%|0.71|-0.075|15.89%|-15.89%|-26.79%|
|All 126 · common period|Fixed|LONG|68|4.4%|1.5%|0.0%|0.74|-0.069|5.33%|-4.69%|-7.74%|
|All 126 · common period|Fixed|SHORT|143|0.7%|0.0%|0.0%|0.70|-0.078|12.22%|-11.21%|-19.04%|
|All 126 · common period|Fixed filtered|Both|47|0.0%|0.0%|0.0%|0.88|-0.031|5.02%|-1.47%|-4.04%|
|All 126 · common period|Fixed filtered|LONG|10|0.0%|0.0%|0.0%|0.23|-0.357|3.99%|-3.57%|-4.10%|
|All 126 · common period|Fixed filtered|SHORT|37|0.0%|0.0%|0.0%|1.27|+0.057|3.30%|+2.10%|+0.07%|
|All 126 · common period|Structure|Both|117|74.4%|45.3%|29.1%|0.85|-0.015|4.85%|-1.81%|-8.50%|
|All 126 · common period|Structure|LONG|62|79.0%|51.6%|38.7%|0.87|-0.014|3.59%|-0.84%|-4.34%|
|All 126 · common period|Structure|SHORT|55|69.1%|38.2%|18.2%|0.83|-0.018|1.76%|-0.97%|-4.16%|
|All 126 · common period|Structure filtered|Both|36|83.3%|61.1%|38.9%|0.78|-0.025|2.10%|-0.91%|-3.14%|
|All 126 · common period|Structure filtered|LONG|19|84.2%|52.6%|36.8%|0.77|-0.026|0.89%|-0.50%|-1.65%|
|All 126 · common period|Structure filtered|SHORT|17|82.4%|70.6%|41.2%|0.79|-0.024|1.46%|-0.41%|-1.48%|
