# PRIME V6 · closed-trade review at ff9d089

**Research only. No release.** The [trade ledger](trades57.csv) contains timestamps, levels, costs and diagnostics for every original close. Each R is the absolute fill-to-stop distance. Net return assumes one fixed percent of initial equity per R, without compounding or a portfolio leverage cap. Drawdown uses closed equity at simultaneous candle exits relative to the previous high. Open-position drawdown is unknown.

## Decision

Do not promote any candidate. Of 64 original signals, five overlapped an open position and two failed drift. All 57 fills and exits matched the historical log. JavaScript and Python agreed on direction, quality and stop for all 64 setups. Of 104 additional signals, nine overlapped and 16 failed drift. The pooled 136 trades lost 13.38% with PF 0.613, mean −0.0984R and maximum closed drawdown 13.38%. LONG lost 5.43% across 44 closes and SHORT lost 7.95% across 92.

- Nine original stops cost 9.446R net. The 48 time exits together gained 0.112R. No trade hit TP1 in four hours. Six of the nine also stopped at one additional ATR and three still closed at a loss. Among the 48 time exits, 10 later hit TP1 first, 14 hit SL first, 23 timed out again and one lacked follow-up. A 24-hour exit hurt the additional markets.
- Of 35 original losers, 13 failed the level early, four had weak midpoint closes, eight lacked follow-through, 30 were extended and three lacked hourly structure at breakout. Among 22 winners the same counts were six, three, three, 16 and four. Flags overlap. A failed break is known only after entry. It cannot safely filter that entry. No late delivery can be inferred from candle data.
- Losses existed before costs. Only XRP SHORT on December 11 at 14:00 UTC changed from +0.0012R to −0.0885R due to costs. In the additional markets the gross +0.131R instead became −4.050R after costs.
- The 24 new-market holdout closes came from 18 symbols and all timed out. Removing the single largest winner reduces +0.698R to +0.013R. Doubling modeled costs would yield −0.644R. No evidence here supports changing live rules.

## Sample and assumptions

Hyperliquid perpetual snapshots for 38 days ending 2026-12-31 00:00 UTC. Split at 2026-12-19 00:00 UTC. The original 24 markets are already seen. The additional markets were reserved separately, excluding the 24, the earlier 52-market study and the cached 40-market universe. The first 60 remaining active alphanumeric native names in metadata order were requested. The final 12 days of these additional symbols are the primary holdout. They overlap the original dates, so shared market shocks remain possible. This is not a forward test or a random sample.

Original · 64 setups · AAVE, ADA, ARB, AVAX, BCH, BNB, BTC, DOGE, DOT, ENA, ETH, HYPE, LINK, LTC, NEAR, OP, SOL, SUI, TAO, WIF, XMR, XRP, ZEC, kPEPE

Additional · 104 setups · DYDX, APE, CRV, LDO, STX, CFX, GMX, SNX, COMP, YGG, kSHIB, RUNE, ZRO, TRB, BIGTIME, KAS, BLUR, TIA, BSV, MINA, POLYX, GAS, PENDLE, FET, MEME, ORDI, NEO, ZEN, PYTH, SUSHI, IMX, kBONK, GMT, SUPER, JUP, kLUNC, RSR, GALA, JTO, ACE, CAKE, PEOPLE, ENS, XAI, MANTA, UMA, ALT, ZETA, DYM, W, AR, kFLOKI, BOME, ETHFI, MNT, TNSR, SAGA, MERL, HBAR, POPCAT

Missing or invalid frames: none

Use closed 15m, 1H and 4H bars with 1248, 408 and 270 observations. Require the existing EMA alignment through the breakout, first held touch, next directional close, volume ≥1.5× and quality ≥8. Hourly structure compares highs and lows of two three-hour ranges. Stops retain the six-hour swing plus buffer and ATR floor. No stop percentage restriction. Next-open entry within drift, stop before TP1 on ties, no same-symbol overlap or horizon crossing the split. Fee and slippage each 5 bp per side. No historical order book, actual fills, latency, historical eligibility checks for OI and dollar volume, or funding series in this replay. Zero funding is an assumption.

## Results

Base exits after 16 bars at most. Follow requires a close beyond the retest high for LONG or low for SHORT. Day changes only the maximum holding time to 96 bars. Extension excludes entries beyond one 15m ATR from the broken level. This exploratory rule was added after reviewing the original sample. Each variant recomputes overlaps. Figures for different samples or sides are separate portfolios.

|Sample|Rule|Period|Side|Closed|Wins|PF|Mean R|Max DD %|Net %|Gross R|Fees R|Slip R|
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Original|base|all|both|57|22|0.4796|-0.1638|10.4223|-9.3338|-6.3968|1.4685|1.4685|
|Original|base|all|LONG|21|7|0.3732|-0.2241|4.7051|-4.7051|-3.6500|0.5275|0.5275|
|Original|base|all|SHORT|36|15|0.5561|-0.1286|5.7737|-4.6287|-2.7468|0.9410|0.9410|
|Original|base|early|both|35|14|0.5046|-0.1717|7.1387|-6.0103|-4.3404|0.8350|0.8350|
|Original|base|early|LONG|8|1|0.1480|-0.3976|3.1809|-3.1809|-2.8847|0.1481|0.1481|
|Original|base|early|SHORT|27|13|0.6631|-0.1048|4.5538|-2.8294|-1.4556|0.6869|0.6869|
|Original|base|late|both|22|8|0.4273|-0.1511|3.9111|-3.3235|-2.0564|0.6335|0.6335|
|Original|base|late|LONG|13|6|0.5960|-0.1172|2.1228|-1.5242|-0.7653|0.3795|0.3795|
|Original|base|late|SHORT|9|2|0.1138|-0.1999|1.7992|-1.7992|-1.2911|0.2541|0.2541|
|Original|follow|all|both|46|19|0.4876|-0.1424|6.5512|-6.5512|-4.1680|1.1916|1.1916|
|Original|follow|all|LONG|16|6|0.5461|-0.1168|2.0013|-1.8693|-1.0524|0.4084|0.4084|
|Original|follow|all|SHORT|30|13|0.4597|-0.1561|4.6819|-4.6819|-3.1156|0.7832|0.7832|
|Original|follow|early|both|28|11|0.4230|-0.1828|5.1196|-5.1196|-3.7299|0.6949|0.6949|
|Original|follow|early|LONG|5|0|0.0000|-0.4003|2.0013|-2.0013|-1.8065|0.0974|0.0974|
|Original|follow|early|SHORT|23|11|0.5462|-0.1356|3.5666|-3.1183|-1.9233|0.5975|0.5975|
|Original|follow|late|both|18|8|0.6340|-0.0795|2.0307|-1.4316|-0.4381|0.4967|0.4967|
|Original|follow|late|LONG|11|6|1.0624|0.0120|1.4758|0.1320|0.7541|0.3111|0.3111|
|Original|follow|late|SHORT|7|2|0.1287|-0.2234|1.5636|-1.5636|-1.1923|0.1857|0.1857|
|Original|day|all|both|52|22|0.9856|-0.0069|10.0121|-0.3587|2.3493|1.3540|1.3540|
|Original|day|all|LONG|19|6|0.5484|-0.2328|8.0668|-4.4228|-3.4306|0.4961|0.4961|
|Original|day|all|SHORT|33|16|1.2678|0.1232|6.4004|4.0641|5.7799|0.8579|0.8579|
|Original|day|early|both|32|12|1.0818|0.0416|10.0121|1.3302|2.8290|0.7494|0.7494|
|Original|day|early|LONG|8|0|0.0000|-0.7942|6.3534|-6.3534|-6.0604|0.1465|0.1465|
|Original|day|early|SHORT|24|12|1.7754|0.3202|6.4004|7.6836|8.8895|0.6029|0.6029|
|Original|day|late|both|20|10|0.8060|-0.0844|3.1335|-1.6889|-0.4797|0.6046|0.6046|
|Original|day|late|LONG|11|6|1.5611|0.1755|2.1273|1.9306|2.6298|0.3496|0.3496|
|Original|day|late|SHORT|9|4|0.3126|-0.4022|4.1191|-3.6195|-3.1096|0.2550|0.2550|
|Original|extension|all|both|12|6|1.0569|0.0129|1.6365|0.1543|0.7440|0.2948|0.2948|
|Original|extension|all|LONG|2|0|0.0000|-0.4843|0.9687|-0.9687|-0.8781|0.0453|0.0453|
|Original|extension|all|SHORT|10|6|1.6432|0.1123|1.2411|1.1230|1.6221|0.2495|0.2495|
|Original|extension|early|both|10|6|1.9871|0.1425|0.7866|1.4251|1.8991|0.2370|0.2370|
|Original|extension|early|LONG|2|0|0.0000|-0.4843|0.9687|-0.9687|-0.8781|0.0453|0.0453|
|Original|extension|early|SHORT|8|6|6.0381|0.2992|0.2203|2.3938|2.7771|0.1917|0.1917|
|Original|extension|late|both|2|0|0.0000|-0.6354|1.2708|-1.2708|-1.1551|0.0579|0.0579|
|Original|extension|late|LONG|0|0|—|—|0|0|0|0|0|
|Original|extension|late|SHORT|2|0|0.0000|-0.6354|1.2708|-1.2708|-1.1551|0.0579|0.0579|
|Additional|base|all|both|79|32|0.7567|-0.0513|6.8190|-4.0497|0.1310|2.0903|2.0903|
|Additional|base|all|LONG|23|12|0.8138|-0.0316|1.6251|-0.7267|0.3267|0.5267|0.5267|
|Additional|base|all|SHORT|56|20|0.7392|-0.0593|5.1939|-3.3229|-0.1957|1.5636|1.5636|
|Additional|base|early|both|55|21|0.6596|-0.0863|6.8190|-4.7477|-1.9088|1.4195|1.4195|
|Additional|base|early|LONG|12|5|0.5143|-0.1080|1.6251|-1.2956|-0.7817|0.2570|0.2570|
|Additional|base|early|SHORT|43|16|0.6940|-0.0803|5.1939|-3.4521|-1.1270|1.1625|1.1625|
|Additional|base|late|both|24|11|1.2589|0.0291|1.4266|0.6981|2.0398|0.6709|0.6709|
|Additional|base|late|LONG|11|7|1.4607|0.0517|1.1682|0.5689|1.1084|0.2697|0.2697|
|Additional|base|late|SHORT|13|4|1.0884|0.0099|0.9002|0.1292|0.9314|0.4011|0.4011|
|Additional|follow|all|both|77|31|0.7411|-0.0558|6.8190|-4.2966|-0.2159|2.0403|2.0403|
|Additional|follow|all|LONG|23|12|0.8138|-0.0316|1.6251|-0.7267|0.3267|0.5267|0.5267|
|Additional|follow|all|SHORT|54|19|0.7187|-0.0661|5.1939|-3.5699|-0.5426|1.5136|1.5136|
|Additional|follow|early|both|54|20|0.6383|-0.0934|6.8190|-5.0445|-2.2557|1.3944|1.3944|
|Additional|follow|early|LONG|12|5|0.5143|-0.1080|1.6251|-1.2956|-0.7817|0.2570|0.2570|
|Additional|follow|early|SHORT|42|15|0.6677|-0.0893|5.1939|-3.7489|-1.4740|1.1374|1.1374|
|Additional|follow|late|both|23|11|1.2826|0.0325|1.4266|0.7479|2.0398|0.6459|0.6459|
|Additional|follow|late|LONG|11|7|1.4607|0.0517|1.1682|0.5689|1.1084|0.2697|0.2697|
|Additional|follow|late|SHORT|12|4|1.1268|0.0149|0.8509|0.1790|0.9314|0.3762|0.3762|
|Additional|day|all|both|77|35|0.7930|-0.0851|13.8512|-6.5523|-2.5118|2.0202|2.0202|
|Additional|day|all|LONG|22|10|0.4824|-0.2066|5.1600|-4.5445|-3.5435|0.5005|0.5005|
|Additional|day|all|SHORT|55|25|0.9122|-0.0365|8.6911|-2.0078|1.0317|1.5197|1.5197|
|Additional|day|early|both|54|23|0.8097|-0.0862|13.8512|-4.6558|-1.9072|1.3743|1.3743|
|Additional|day|early|LONG|12|4|0.5104|-0.2676|5.1600|-3.2110|-2.6990|0.2560|0.2560|
|Additional|day|early|SHORT|42|19|0.9193|-0.0344|8.6911|-1.4447|0.7918|1.1183|1.1183|
|Additional|day|late|both|23|12|0.7363|-0.0825|4.9718|-1.8965|-0.6046|0.6460|0.6460|
|Additional|day|late|LONG|10|6|0.3998|-0.1334|1.5310|-1.3335|-0.8445|0.2445|0.2445|
|Additional|day|late|SHORT|13|6|0.8867|-0.0433|3.5225|-0.5630|0.2399|0.4015|0.4015|
|Additional|extension|all|both|12|4|0.3653|-0.1883|2.2600|-2.2600|-1.6977|0.2812|0.2812|
|Additional|extension|all|LONG|3|1|0.6560|-0.0749|0.6503|-0.2247|-0.1192|0.0527|0.0527|
|Additional|extension|all|SHORT|9|3|0.2999|-0.2262|2.0354|-2.0354|-1.5785|0.2284|0.2284|
|Additional|extension|early|both|9|4|0.4551|-0.1730|1.5571|-1.5571|-1.1130|0.2221|0.2221|
|Additional|extension|early|LONG|1|1|—|0.4284|0|0.4284|0.4655|0.0185|0.0185|
|Additional|extension|early|SHORT|8|3|0.3052|-0.2482|1.9855|-1.9855|-1.5785|0.2035|0.2035|
|Additional|extension|late|both|3|0|0.0000|-0.2343|0.7029|-0.7029|-0.5847|0.0591|0.0591|
|Additional|extension|late|LONG|2|0|0.0000|-0.3265|0.6531|-0.6531|-0.5847|0.0342|0.0342|
|Additional|extension|late|SHORT|1|0|0.0000|-0.0498|0.0498|-0.0498|0.0000|0.0249|0.0249|

## Individual trade review

Flags are overlapping observations, not proven causes. A failed break is a close back through the six-bar level in the first four held bars. A weak retest closes in the unfavorable half of its range. Extended means the confirmation is over one 15m ATR beyond the level. Hourly structure is checked again at breakout. The wider stop diagnostic adds one 15m ATR while keeping the original price target. The final column extends each original entry independently to 24h and ignores new overlap. Boundary means insufficient follow-up inside its period.

|ID|UTC entry|Market|Side|Exit|Net R|Observations|24h exit|
|---:|---|---|---|---|---:|---|---|
|1|2026-11-25 10:45|ENA|SHORT|TIME|+1.215|back through level in bar 1, inside retest range|SL|
|2|2026-11-25 14:15|ZEC|SHORT|SL|-1.029|extended 1.89 ATR, wider SL → SL nonpositive|SL|
|3|2026-11-25 14:45|ADA|SHORT|SL|-1.035|back through level in bar 1, extended 2.35 ATR, wider SL → SL nonpositive|SL|
|4|2026-11-25 14:45|HYPE|SHORT|SL|-1.043|back through level in bar 1, inside retest range, extended 1.08 ATR, wider SL → SL nonpositive|SL|
|5|2026-11-25 14:45|LTC|SHORT|SL|-1.063|back through level in bar 1, extended 2.31 ATR, hourly structure only later, wider SL → SL nonpositive|SL|
|6|2026-11-27 06:15|DOT|LONG|TIME|-0.573|back through level in bar 3|SL|
|7|2026-11-27 23:45|LTC|LONG|TIME|-0.237|extended 2.64 ATR|SL|
|8|2026-11-28 15:45|DOT|SHORT|TIME|+0.429|extended 1.14 ATR|TIME|
|9|2026-11-28 21:45|ARB|SHORT|TIME|-0.645|back through level in bar 1, extended 1.24 ATR|SL|
|10|2026-11-29 18:30|HYPE|LONG|TIME|-0.702|back through level in bar 4, inside retest range, extended 1.05 ATR|TIME|
|11|2026-12-01 03:45|kPEPE|LONG|TIME|-0.409|extended 4.49 ATR|SL|
|12|2026-12-02 10:15|LTC|SHORT|TIME|-0.223|no defined warning|TP1|
|13|2026-12-03 05:30|LTC|SHORT|TIME|+0.215|extended 3.80 ATR|TIME|
|14|2026-12-03 06:15|AVAX|SHORT|TIME|+0.160|back through level in bar 1, extended 1.85 ATR, hourly structure only later|TIME|
|15|2026-12-03 06:15|ETH|SHORT|TIME|+0.447|extended 2.54 ATR, hourly structure only later|TIME|
|16|2026-12-03 12:15|XRP|SHORT|TIME|-0.614|extended 2.06 ATR|TIME|
|17|2026-12-04 18:15|AAVE|SHORT|TIME|+0.093|back through level in bar 2, weak midpoint close|TP1|
|18|2026-12-04 18:15|AVAX|SHORT|TIME|+0.159|back through level in bar 4, weak midpoint close|TP1|
|19|2026-12-04 18:15|DOT|SHORT|TIME|+0.270|extended 1.14 ATR|TP1|
|20|2026-12-04 18:15|LINK|SHORT|TIME|+0.493|back through level in bar 4|TP1|
|21|2026-12-04 18:15|OP|SHORT|TIME|-0.252|back through level in bar 1, weak midpoint close|TP1|
|22|2026-12-04 18:15|TAO|SHORT|TIME|+0.304|back through level in bar 4|TP1|
|23|2026-12-04 18:30|SOL|SHORT|TIME|+0.600|inside retest range, extended 1.44 ATR|TP1|
|24|2026-12-07 12:45|HYPE|SHORT|TIME|+0.604|no defined warning|TIME|
|25|2026-12-07 20:30|HYPE|SHORT|TIME|-0.235|back through level in bar 4, extended 1.31 ATR|TIME|
|26|2026-12-08 10:30|AAVE|LONG|TIME|+0.552|inside retest range, extended 1.06 ATR|TIME|
|27|2026-12-10 22:45|DOGE|SHORT|TIME|-0.257|weak midpoint close, extended 3.31 ATR, hourly structure only later|TIME|
|28|2026-12-11 06:15|LINK|SHORT|TIME|-0.369|extended 1.27 ATR|SL|
|29|2026-12-11 14:00|XRP|SHORT|TIME|-0.088|extended 2.43 ATR, hourly structure only later, costs flipped result|SL|
|30|2026-12-14 00:30|XMR|LONG|TIME|-0.643|back through level in bar 2, weak midpoint close, extended 1.56 ATR|TIME|
|31|2026-12-14 21:15|ETH|SHORT|TIME|+0.579|extended 1.60 ATR|TIME|
|32|2026-12-15 12:45|ENA|LONG|SL|-1.030|back through level in bar 2, inside retest range, extended 1.35 ATR, wider SL → TIME nonpositive|SL|
|33|2026-12-16 02:45|LTC|LONG|TIME|-0.140|extended 2.96 ATR|TIME|
|34|2026-12-16 15:45|ETH|SHORT|TIME|-0.484|inside retest range, extended 1.43 ATR|SL|
|35|2026-12-18 13:30|BCH|SHORT|SL|-1.061|extended 2.12 ATR, wider SL → TIME nonpositive|boundary|
|36|2026-12-19 00:45|SUI|LONG|TIME|+0.531|weak midpoint close, extended 1.45 ATR|TIME|
|37|2026-12-19 00:45|kPEPE|LONG|TIME|-0.299|extended 4.61 ATR|TIME|
|38|2026-12-19 01:45|DOGE|LONG|TIME|-0.165|extended 2.29 ATR|TIME|
|39|2026-12-19 05:15|TAO|LONG|TIME|+0.545|extended 2.54 ATR|TIME|
|40|2026-12-20 13:30|LINK|LONG|SL|-1.084|back through level in bar 3, inside retest range, extended 2.98 ATR, wider SL → SL nonpositive|SL|
|41|2026-12-20 20:45|HYPE|LONG|TIME|-0.573|back through level in bar 2, weak midpoint close, inside retest range, extended 1.38 ATR|SL|
|42|2026-12-21 14:30|XRP|SHORT|TIME|-0.140|inside retest range, extended 1.42 ATR|TIME|
|43|2026-12-22 18:15|AAVE|SHORT|SL|-1.062|back through level in bar 2, wider SL → SL nonpositive|SL|
|44|2026-12-24 04:15|XRP|LONG|TIME|+0.895|extended 1.92 ATR, hourly structure only later|TP1|
|45|2026-12-24 17:45|XMR|LONG|TIME|+0.126|extended 1.08 ATR|TIME|
|46|2026-12-25 10:30|BNB|LONG|TIME|-0.576|extended 1.36 ATR|SL|
|47|2026-12-26 19:15|TAO|LONG|TIME|+0.139|extended 1.57 ATR, hourly structure only later|TIME|
|48|2026-12-27 23:30|DOT|SHORT|TIME|-0.116|extended 1.60 ATR|TIME|
|49|2026-12-27 23:30|OP|SHORT|TIME|+0.177|extended 2.00 ATR|TIME|
|50|2026-12-28 07:15|ARB|SHORT|TIME|+0.054|extended 2.53 ATR|SL|
|51|2026-12-28 07:15|ENA|SHORT|TIME|-0.085|extended 2.09 ATR|SL|
|52|2026-12-28 07:15|SOL|SHORT|TIME|-0.323|extended 2.42 ATR|SL|
|53|2026-12-28 07:30|XRP|SHORT|TIME|-0.095|inside retest range, extended 3.62 ATR|TIME|
|54|2026-12-29 14:45|ZEC|LONG|TIME|+0.013|extended 2.13 ATR|TP1|
|55|2026-12-29 19:15|ARB|SHORT|TIME|-0.208|no defined warning|SL|
|56|2026-12-30 00:45|NEAR|LONG|SL|-1.039|extended 2.40 ATR, wider SL → TIME nonpositive|boundary|
|57|2026-12-30 11:30|NEAR|LONG|TIME|-0.038|extended 1.28 ATR|boundary|
