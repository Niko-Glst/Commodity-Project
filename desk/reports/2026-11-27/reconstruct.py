"""Reconstructed weekly note for Fri 27 Nov 2026 (made 14 Dec 2026). No forecast was logged that weekend (the cloud
job could not reach Yahoo), so this rebuilds it from closes up to 27 Nov only. It is NOT a live forecast: it is never
written to store/live.jsonl and never enters the live track record. Same model, seed and paths as the live runs.

The 2 Dec edition's reconstruction used Yahoo data from 2000 (range 3,398 to 3,896); this one uses the desk's standard
start, 2003 (data.START). Prices on shared dates are identical.
The 20 Nov forecast is scored exactly at day 4 by rebuilding its paths from the stored fit (as analyse_week.py did for
the 2 Dec edition), not from the coarse fan.

Usage (from desk/): python reports/2026-11-27/reconstruct.py
"""
import json
import sys
from pathlib import Path

DESK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DESK))
from gold_desk import data, store                    # noqa: E402
from gold_desk.backtest import score                 # noqa: E402
import numpy as np                                    # noqa: E402
from gold_desk.model import H_MAX, N_PATHS, SEED, Fit, make_forecast, simulate  # noqa: E402
from gold_desk.report import build_pdf               # noqa: E402
from gold_desk.rolls import load_rolls               # noqa: E402
from gold_desk.summary import build                  # noqa: E402

ORIGIN = "2026-11-27"
OUT = DESK / "reports" / ORIGIN
live_before = store.LIVE.read_bytes()

prices = data.load(refresh=False)
gold = data.gold(prices, ORIGIN)
assert str(gold.index[-1].date()) == ORIGIN, gold.index[-1]
fc, _ = make_forecast(gold, source="reconstructed")
rec = fc.to_record()
records = [r for r in store.read_records() if r["origin"] < ORIGIN] + [rec]
rolls = load_rolls()
summary = build(prices, fc, records, score(records, gold, rolls), rolls)
# exact score of the 20 Nov forecast at 27 Nov (day 4): rebuild its paths from the stored fit
r20 = [r for r in store.read_records() if r["origin"] == "2026-11-20" and r["source"] == "live"][0]
p20 = r20["spot"] * np.exp(simulate(Fit(**r20["fit"]), horizon=H_MAX, n_paths=N_PATHS, seed=SEED)[:, 1:])
day = list(gold.loc["2026-11-20":].index).index(gold.index[-1])
lf = summary["last_forecast"]
assert lf["h"] == day == 4, (lf["h"], day)
lf["pit_fan"] = lf["pit"]
lf["pit"], lf["pit_exact"] = float((p20[:, day - 1] < fc.spot).mean()), True
lf["band90"] = [round(float(np.percentile(p20[:, day - 1], q)), 2) for q in (5, 95)]
summary["reconstructed"] = "made 14 Dec 2026 from closes to 27 Nov; not live, not in store/live.jsonl"
(OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
(OUT / "forecast_reconstructed.json").write_text(json.dumps(rec, default=str), encoding="utf-8")
pdf = build_pdf(ORIGIN, OUT, prices.loc[:ORIGIN], records)
assert store.LIVE.read_bytes() == live_before, "live log changed"
print(f"origin {ORIGIN}  spot {fc.spot:,.1f}  vol {fc.fit.vol_next:.1%}  wrote {pdf.name}")
