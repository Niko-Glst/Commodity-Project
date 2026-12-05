"""H7 scored run (rules: prereg/h7.md). Run once, after the commit that fixes the rules. Writes reports/h7/results.json.

Usage (from desk/): python prereg/h7_run.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn

DESK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESK))
from gold_desk import ml_test as H  # noqa: E402

SNAP = DESK / "reports" / "2026-12-03" / "data"
HASHES = {"daily.csv": "9d060d201ed75a535c3007502d0f93226487983efb418f1c404d6d6d31fc2ff6",
          "fred.csv": "e1d74550954307f67646bff16b9d15bb8e42b5b75a4126f72898567226ecf4e6",
          "cftc_gold_full.csv": "c79cfa5db4035f8954f4feac95599b2517f1071f3956d7444b1bccbeb269b188",
          "ssga_navhist_GLD.xlsx": "9daf0a68896558151736ee78622c60bd7e21ecbb58d057a2cdc33b8752b519ae"}
for n, h in HASHES.items():
    assert H.sha256(SNAP / n) == h, f"snapshot changed: {n}"
assert sklearn.__version__ == "1.9.0", sklearn.__version__

f = H.features(H.load_snapshot(SNAP))
scored = f.loc[H.SCORE_FIRST:H.SCORE_LAST]
assert scored[H.FEATURES].notna().all().all() and scored["y"].notna().all(), "scored weeks with missing values"
pred = H.walk_forward(f)
res = H.evaluate(pred)

# information only: calibration in 5 bins, long/short sign rule (GLD weekly log return, before costs)
gw = np.log(H.load_snapshot(SNAP)["gld"]).reindex(f.index)
nxt = (gw.shift(-1) - gw).reindex(pred.index)
for k in res["models"]:
    p = pred[k]
    bins = pd.qcut(p, 5, duplicates="drop")
    res["models"][k]["calibration"] = [{"p_mean": float(g[k].mean()), "up_share": float(g["y"].mean()), "n": int(len(g))}
                                       for _, g in pred.groupby(bins, observed=True)]
    s = np.where(p > 0.5, 1.0, -1.0) * nxt
    res["models"][k]["sign_rule_sharpe"] = float(s.mean() / s.std() * np.sqrt(52))
res["weeks"] = [str(pred.index[0].date()), str(pred.index[-1].date())]
res["sklearn"] = sklearn.__version__
res["hashes"] = HASHES

# illustration: the 20 Nov 2026 origin on the snapshot of that day (reports/2026-11-20-weekly/data, in git since 4bd0f8a)
s20 = H.load_snapshot(DESK / "reports" / "2026-11-20-weekly" / "data")
f20 = H.features(s20)
t20 = pd.Timestamp("2026-11-20")
ill = {"origin": "2026-11-20", "snapshot": "reports/2026-11-20-weekly/data", "last_gld_in_snapshot": str(s20["gld"].index[-1].date())}
if t20 in f20.index:
    p20 = H.walk_forward(f20, first=t20, last=t20) if pd.notna(f20.loc[t20, "y"]) else None
    if p20 is None:                                     # the outcome is not in that snapshot: score it from the frozen one
        f20b = f20.copy()
        f20b.loc[t20, "y"] = f.loc[t20, "y"]
        p20 = H.walk_forward(f20b, first=t20, last=t20)
    ill.update({k: float(p20[k].iloc[0]) for k in p20.columns if k != "y"})
    ill["outcome_up"] = bool(f.loc[t20, "y"] == 1)
    ill["gld_change"] = float(np.exp(gw.shift(-1).loc[t20] - gw.loc[t20]) - 1)
    ill["note_said"] = "no call on direction; 1-week 90% range $3,298 to $3,751 (COMEX December)"
res["illustration_20nov"] = ill

out = DESK / "reports" / "h7"
out.mkdir(exist_ok=True)
pred.to_csv(out / "predictions.csv")
(out / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in res.items() if k != "hashes"}, indent=1))
