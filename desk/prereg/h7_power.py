"""H7 power runs, before the scored run: real features from the frozen snapshot, SYNTHETIC outcomes with a planted edge.
The real outcomes (GLD's next-week direction) are not used. Writes prereg/h7_power.json.

Usage (from desk/): python prereg/h7_power.py reports/2026-12-03/data [k list] [output name]
"""
import json
import sys
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed

DESK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESK))
from gold_desk import ml_test as H  # noqa: E402

f = H.features(H.load_snapshot(Path(sys.argv[1])))
f = f.drop(columns="y")                      # the real outcome is never touched here
KS = tuple(float(x) for x in sys.argv[2].split(",")) if len(sys.argv) > 2 else (0.0, 0.1, 0.15, 0.2, 0.3)
REPS = {"M1 logistic": (40, 4), "M2 boosting": (12, 13)}     # (repetitions, re-fit every n weeks; the real run re-fits weekly)
scored = (f.index >= H.SCORE_FIRST) & (f.index <= H.SCORE_LAST)


def one(name, k, seed, every):
    y, p = H.planted_labels(f, k, seed)
    pred = H.walk_forward(f.assign(y=y), y, {name: H.make_models()[name]}, every=every)
    r = H.evaluate(pred)["models"][name]
    return {"model": name, "k": k, "seed": seed, "passed": r["passed"], "gain": r["brier_gain"], "hit": r["hit"]}


jobs = [(n, k, 1000 * i + int(k * 100), ev) for n, (reps, ev) in REPS.items() for k in KS for i in range(reps)]
res = Parallel(n_jobs=-1)(delayed(one)(*j) for j in jobs)
out = {"ks": KS, "reps": REPS, "edge": {}, "power": {}}
for k in KS:
    y, p = H.planted_labels(f, k, 0)
    pp = p[scored].values
    out["edge"][str(k)] = {"oracle_hit": float(np.mean(np.maximum(pp, 1 - pp))),
                           "oracle_brier_gain_vs_053": float(np.mean((0.53 - pp) ** 2))}   # E[(b-y)^2 - (p-y)^2] with b = 0.53
for n in REPS:
    out["power"][n] = {str(k): float(np.mean([r["passed"] for r in res if r["model"] == n and r["k"] == k])) for k in KS}
(DESK / "prereg" / (sys.argv[3] if len(sys.argv) > 3 else "h7_power.json")).write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
