# H7 result: no model passed (run 5 Dec 2026)

Rules fixed in commit bf920a8 (`prereg/h7.md`) before this run. One run of `prereg/h7_run.py`; nothing was changed
afterwards. Files: `results.json` (all numbers), `predictions.csv` (one row per scored week). Data: the snapshot
`reports/2026-12-03/data` (not in git; its sha256 hashes are in `results.json` and `prereg/h7.md`).

725 scored weeks, 4 Jan 2013 to 20 Nov 2026 (`prereg/h7.md` said "about 620"; the scored range itself was fixed and is
the same one the power runs used). GLD rose in 53.7% of them.

| | Brier gain vs base | one-sided p | early half | late half | hit rate | passed |
|---|---|---|---|---|---|---|
| Base (share of up weeks) | | | | | 53.7% | |
| M1 logistic | -0.0091 | 0.999 | -0.0107 | -0.0076 | 51.2% | no |
| M2 boosting | -0.0252 | 1.000 | -0.0362 | -0.0143 | 50.3% | no |

- Both models scored worse than the base rate, in both halves. Their probabilities carried no information: when M2 said
  74% up, gold rose in 53% of those weeks; when it said 34%, in 57% (calibration in `results.json`).
- Hit rates were below simply calling "up" every week.
- Information only: a long/short rule on M1's call had a Sharpe of 0.22 before costs, M2's -0.28. Not tested, not a signal.
- Limit of the test (power runs before the scored run): with these features and models, the test would find an edge of
  about a 63% hit rate or more most of the time (M1; M2 needs more). It found none, and both models did worse than the
  base rate. Smaller edges, or edges in other data, are not ruled out.

Illustration, 20 Nov 2026 (on the snapshot of that day): base 54% up, M1 66% up, M2 58% up. GLD rose 3.6% that week.
The note said: no call on direction, a 90% range. One week, already inside the test above; it does not change the result.

The desk stays at zero drift.
