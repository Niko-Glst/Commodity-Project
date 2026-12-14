# Your forecast journal

Each Friday you write down your own view of the week ahead, before the next trading day's COMEX settlement
(13:30 New York, usually Monday). The desk scores it against its own model and against the base rate, on the same close.

    python -m gold_desk journal-add --origin 2026-12-18 --p-up 0.55 --low 3500 --high 3950 --why "one line"
    git add desk/journal/entries.jsonl && git commit -m "Journal 18 Dec"      # the commit time proves when you logged
    python -m gold_desk journal-score

- `--p-up`: your probability that gold is higher one week (5 trading days) later.
- `--low`, `--high`: your 90% range for that close, in the contract traded on the Friday (GC=F).
- Every number is yours. Claude never fills in or suggests one. An entry is never replaced; a late entry is shown but not scored.
- Scores: Brier score for direction (lower is better) vs the share of up weeks so far; for the range, the hit rate and the
  interval score (width + 20 x the miss; lower is better) vs the desk's 90% range.
- A week is scored only if the desk logged a forecast for that Friday (a missed desk week, like 27 Nov, is not scored).
- A P(up) of exactly 0.5 counts as "no call" and is left out of the hit rate (it still has a Brier score).
- Differences mean little before about 30 to 50 weeks.
- `entries.jsonl` is pushed to git with the rest of the desk: put no personal details in `--why`.
