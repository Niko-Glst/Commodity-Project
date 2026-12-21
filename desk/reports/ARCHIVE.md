# Weekly archive: what the model said, what happened, why

One row per Friday with a live forecast. The forecast is the desk model (GARCH-t, zero drift), logged from Friday's close
before the next Monday 13:30 New York (20 Nov: Monday 16:31, so only its 1-day score counts as late); "what happened" is the close one week later and where it fell in that forecast (percentile).
The model sizes moves; it never calls direction (test H7, `h7/README.md`). Prices: COMEX gold futures, front month.

| Friday | Close | Model vol | 1-week 90% range | One week later | Percentile | Held? | Note |
|---|---|---|---|---|---|---|---|
| 30 Oct | 3,898.9 | 21.3% | 3,717 to 4,095 | 4,074.9 (6 Nov) | 93% | yes | `2026-10-30/` |
| 6 Nov | not logged | | | | | | covered by the 13 Nov note |
| 13 Nov | 3,886.3 | 23.5% | 3,687 to 4,102 | 3,515.4 (20 Nov) | 0.5% | **no** | `2026-11-13/`, flash `2026-11-18/`, report `2026-11-20/` |
| 20 Nov | 3,515.4 | 28.1% | 3,298 to 3,751 | 3,636.9 (30 Nov)* | 82% | yes | `2026-11-20/`, `2026-11-20-weekly/`, holiday note `2026-11-25/` |
| 27 Nov | 3,639.6 | 30.5% | 3,400 to 3,905 (rebuilt) | about 3,753 (4 Dec)* | 78% (rebuilt) | yes (rebuilt, not live) | not logged (the cloud job could not reach Yahoo); reconstructed note `2026-11-27/`, made 14 Dec, not live; drafts `2026-12-02/`, `2026-12-03/` |
| 4 Dec | 3,783.3 | 29.1% | 3,546 to 4,045 | 3,743.7 (11 Dec) | 40% | yes | `2026-12-04/` (archive note, written 14 Dec) |
| 11 Dec | 3,743.7 | 26.7% | 3,527 to 3,981 | 3,677.9 (18 Dec) | 31% | yes | `2026-12-11/` |
| 18 Dec | 3,677.9 | 27.7% | 3,457 to 3,917 | due 28 Dec (Christmas) | | | `2026-12-18/`; daily notes in `daily/` |

\* In December-contract terms (the front month switched to February on 30 Nov; ratio 0.992122). The 27 Nov row is a
reconstruction from closes to 27 Nov, made afterwards: it is not counted in the live record below.

Live week-ahead ranges: 4 of 5 held. A calibrated 90% range misses about 1 week in 10; five weeks say nothing yet about
the model's quality.

## Why it moved (as reported at the time; sources in each note)

- **Week to 30 Oct (-2.7%):** the Fed held on 28 Oct but two officials voted for a hike; September PCE ran hot; oil above
  $100; markets started to price a December hike.
- **30 Oct to 13 Nov (-0.3%):** first oil, then rates. Oil fell on US-Iran diplomacy and gold rallied to 4,114; then strong
  payrolls and hot CPI and PPI lifted the 10-year yield to 5.15% and the dollar to its 2026 high, and gold gave it back.
- **13 to 20 Nov (-9.5%):** the year's low, 3,515, below the 1st percentile of the 13 Nov range (the first live miss).
  See the 20 Nov report for the drivers. The desk's driver model explained 15% of 2026 weekly moves when ETF flows and
  positioning were included (20 Nov), and about 0% with market prices only (2 Dec edition).
- **20 Nov to 4 Dec (+6.8%):** three single-day jumps (23 Nov, 27 Nov, 3 Dec) against a firmer dollar and higher yields;
  weak jobs data (ADP 76k, payrolls -6k) and, on 3 Dec, a reported rotation out of bitcoin.
- **4 to 11 Dec (-1.0%):** the Fed hiked 25 bp to 4.00-4.25% on 9 Dec and pointed to more in 2027; November CPI followed on
  10 Dec (-0.1% m/m); the dollar rose while the 10-year yield fell 14 bp; silver -5.2%, oil -7.2%.
- **11 to 18 Dec (-1.8%):** a whipsaw week (five daily moves of 1.3% to 2.7%); the dollar near a 21-month high, the
  10-year yield +10 bp, hot core PPI on 16 Dec kept a January hike priced; the Bank of Japan hiked to 1.50% on 18 Dec.

## What changed in the model

Volatility went from 21.3% (30 Oct) to a peak of 29.1% (4 Dec) after the November slide, eased to 26.7% (11 Dec) after
a calm week and rose to 27.7% (18 Dec) after a week of large daily swings. The ranges widen and narrow with it. Every other test of a change (drift, rolling window, GVZ, spring, ML
direction) failed its pre-registered rule, so the model itself is unchanged.
