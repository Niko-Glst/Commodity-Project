# Changelog, edition 2 Dec 2026

Corrections to earlier editions, stated on page 6 of the note. The old PDFs are not changed.

| Item | Earlier | Now |
|---|---|---|
| Date of the December to February switch in daily GC=F | 26 Nov, "confirmed" | 30 Nov |
| Ratio used to convert outcomes to December | 0.991921 (25 Nov settlements) | 0.992122 (27 Nov settlements) |
| 27 Nov gold move | feared to contain the switch | +2.9% on one contract, no switch |
| 20 Nov 1-day score (98.0th percentile) | counted as live | logged after the outcome: not in "Live only", shown next to it |
| Live record at 25 Nov | 2 misses in 6 | 1 in 5 logged in time, 2 in 6 in all |
| 27 Nov forecast | "logged at the close" | never logged |
| Stock-close gold (5-minute bars) | bar starting at 16:00 | bar ending at 16:00 (15:55); same for 13:30 and 10:00 |

No score published before this edition changes: no scored pair had crossed the switch.

In this edition:

- Year to date now uses front-month prices with rolls not removed, and says so (gold -15.2%, Brent +56.7%).
- One of 23 data checks fails: GLD's daily NAV change on 1 Dec is 0.52 pp off the bar that ends at 10:00 (limit 0.5, not changed). Stated on pages 10 and 12.

Code changes (tests in `tests/test_desk.py`):

- `rolls.py`: `verification_errors` (rule for "verified"), `splice`; `rolls.json` corrected with its evidence.
- `backtest.py`: `logged_in_time`, `in_time` per pair, "Live only" without late pairs plus "Live, incl. late"; `drift_check`, `window_check` and `iv_check` can convert outcomes across a switch (off by default).
- `store.py`: `upsert_live` refuses to replace a logged forecast; `forecast` then rebuilds the summary from the stored record.
- `summary.py`, `report.py`: the weekly change, percentile and charts no longer contain a listed switch.
- Not changed: H1 to H6, `store/live.jsonl`, the model. The live fit's daily returns still contain each switch (+0.7% on 30 Nov).
