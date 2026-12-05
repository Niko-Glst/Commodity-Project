"""H7: can a machine-learning model call the direction of gold over the next week? Rules: prereg/h7.md.

Target: GLD close (16:00 New York), week t = the last GLD trading day of a calendar week. y_t = 1 if the next week's close is
higher. Features use only what was known before 16:00 on t:
  - GLD's own price, averages, RSI and volatility: at t.
  - every other market series (yields, breakeven, dollar, S&P 500, WTI, VIX, GVZ): the close of the GLD trading day before t,
    because they close or are published after 16:00.
  - GLD flow: shares x NAV, ending the trading day before t (shares and NAV for day d are published after its close).
  - CFTC managed money: a report counts from its release (report date + 3 days, a Friday) plus one more week; reports whose
    normal release fell inside a government shutdown count only from a conservative date after the catch-up (SHUTDOWNS).
Missing values are carried forward; the scored weeks are fixed in advance (SCORE_FIRST to SCORE_LAST).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from gold_desk.drivers import _hac

SCORE_FIRST, SCORE_LAST = pd.Timestamp("2013-01-04"), pd.Timestamp("2026-11-20")
P_MAX = 0.0125                      # one-sided, 0.025 split over two models
NW_LAGS = 4
COT_EXTRA_LAG = pd.Timedelta(days=7)
# Normal release dates (report date + 3 days) inside [start, end] count only from `available`. The CFTC does not publish
# historical release dates; these are conservative bounds set after each catch-up, so information can only come late.
SHUTDOWNS = [("2013-10-01", "2013-11-30", "2013-12-31"),
             ("2018-12-22", "2019-03-15", "2019-03-31"),
             ("2025-10-01", "2026-01-31", "2026-02-27")]
MARKET = {"DFII10": "fred", "T10YIE": "fred", "DX-Y.NYB": "daily", "^GSPC": "daily", "CL=F": "daily", "^VIX": "daily",
          "^GVZ": "daily"}
OZ = 32150.7466


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_snapshot(d: Path) -> dict:
    daily = pd.read_csv(d / "daily.csv", index_col=0, parse_dates=True)
    fred = pd.read_csv(d / "fred.csv", index_col=0, parse_dates=True)
    cot = pd.read_csv(d / "cftc_gold_full.csv")
    g = pd.read_excel(d / "ssga_navhist_GLD.xlsx", header=None, engine="openpyxl")
    s0 = g.index[g[0].astype(str).str.strip() == "Date"][0] + 1
    g = g.iloc[s0:, :3]
    g.columns = ["date", "nav", "shares"]
    g["date"] = pd.to_datetime(g["date"], format="%d-%b-%Y", errors="coerce")
    g[["nav", "shares"]] = g[["nav", "shares"]].apply(pd.to_numeric, errors="coerce")
    nav = g.dropna().set_index("date").sort_index()
    return {"gld": daily["GLD"].dropna(), "market": pd.concat([fred[k] if v == "fred" else daily[k] for k, v in MARKET.items()], axis=1),
            "cot": cot, "nav": nav}


def cot_available(report_dates: pd.Series) -> pd.Series:
    """Date from which a CFTC report may be used: normal release (report date + 3 days) plus one week; shutdown releases later."""
    rel = report_dates + pd.Timedelta(days=3)
    for start, end, avail in SHUTDOWNS:
        inside = (rel >= pd.Timestamp(start)) & (rel <= pd.Timestamp(end))
        rel = rel.where(~inside, pd.Timestamp(avail))
    return rel + COT_EXTRA_LAG


def week_ends(gld: pd.Series) -> pd.DatetimeIndex:
    idx = gld.index
    return pd.DatetimeIndex(pd.Series(idx, index=idx).groupby(idx.to_period("W-FRI")).max().values)


def rsi(x: pd.Series, n: int = 14) -> pd.Series:
    d = x.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def features(snap: dict) -> pd.DataFrame:
    gld = snap["gld"]
    days = gld.index
    W = week_ends(gld)
    lg = np.log(gld)
    f = pd.DataFrame(index=W)
    gw = lg.reindex(W)
    for k in (1, 4, 13, 52):
        f[f"gold_r{k}w"] = gw - gw.shift(k)
    f["gold_ma50"] = (gld / gld.rolling(50).mean() - 1).reindex(W)
    f["gold_ma200"] = (gld / gld.rolling(200).mean() - 1).reindex(W)
    f["gold_rsi14"] = rsi(gld).reindex(W)
    f["gold_rv21"] = (lg.diff().rolling(21).std() * np.sqrt(252)).reindex(W)
    # every other market series: the close of the GLD trading day before t
    m = snap["market"].reindex(days.union(snap["market"].index)).sort_index().ffill().reindex(days).shift(1)
    mw = m.reindex(W)
    f["real_lvl"] = mw["DFII10"]
    f["real_d1w"], f["real_d4w"] = mw["DFII10"].diff(1), mw["DFII10"].diff(4)
    f["be_d1w"] = mw["T10YIE"].diff(1)
    for col, nm in (("DX-Y.NYB", "dxy"), ("^GSPC", "spx"), ("CL=F", "wti")):
        x = np.log(mw[col])
        f[f"{nm}_r1w"], f[f"{nm}_r4w"] = x.diff(1), x.diff(4)
    f["vix_lvl"], f["vix_d1w"] = mw["^VIX"], mw["^VIX"].diff(1)
    f["gvz_lvl"], f["gvz_d1w"] = mw["^GVZ"], mw["^GVZ"].diff(1)
    # GLD flow, ending the trading day before t, as a share of assets
    nav = snap["nav"].reindex(days).ffill()
    flow = (nav["shares"].diff() * nav["nav"]).fillna(0.0)
    aum = (nav["shares"] * nav["nav"]).shift(1)
    cum = flow.cumsum().shift(1)
    cw = cum.reindex(W)
    f["flow_1w"], f["flow_4w"] = cw.diff(1) / aum.reindex(W), cw.diff(4) / aum.reindex(W)
    # CFTC managed money share of open interest, from its availability date
    c = snap["cot"]
    rd = pd.to_datetime(c["report_date_as_yyyy_mm_dd"].astype(str).str[:10])
    num = lambda k: pd.to_numeric(c[k], errors="coerce")  # noqa: E731
    share = ((num("m_money_positions_long_all") - num("m_money_positions_short_all")) / num("open_interest_all")).values
    cot = pd.DataFrame({"avail": cot_available(rd).values, "rd": rd.values, "mm_share": share}).sort_values("rd")
    cot["mm_d1"] = cot["mm_share"].diff()
    pos = np.searchsorted(cot["avail"].values, W.values, side="right") - 1
    ok = pos >= 0
    for k in ("mm_share", "mm_d1"):
        v = np.full(len(W), np.nan)
        v[ok] = cot[k].values[pos[ok]]
        f[k] = v
    f["cot_report"] = pd.NaT
    f.loc[ok, "cot_report"] = cot["rd"].values[pos[ok]]
    f["month_sin"], f["month_cos"] = np.sin(2 * np.pi * W.month / 12), np.cos(2 * np.pi * W.month / 12)
    f = f.ffill()
    f["y"] = (gw.shift(-1) > gw).astype(float).where(gw.shift(-1).notna())
    return f


FEATURES = ["gold_r1w", "gold_r4w", "gold_r13w", "gold_r52w", "gold_ma50", "gold_ma200", "gold_rsi14", "gold_rv21",
            "real_lvl", "real_d1w", "real_d4w", "be_d1w", "dxy_r1w", "dxy_r4w", "spx_r1w", "spx_r4w", "wti_r1w", "wti_r4w",
            "vix_lvl", "vix_d1w", "gvz_lvl", "gvz_d1w", "flow_1w", "flow_4w", "mm_share", "mm_d1", "month_sin", "month_cos"]


def make_models() -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return {"M1 logistic": make_pipeline(StandardScaler(), LogisticRegression(C=0.1, solver="lbfgs", max_iter=1000)),
            "M2 boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=50,
                                                          l2_regularization=1.0, early_stopping=False, random_state=42)}


def walk_forward(f: pd.DataFrame, y: pd.Series | None = None, models: dict | None = None, every: int = 1,
                 first=SCORE_FIRST, last=SCORE_LAST) -> pd.DataFrame:
    """One prediction per scored week. At week t the models train on weeks s < t (their outcome is known at t)."""
    y = f["y"] if y is None else y
    models = make_models() if models is None else models
    X = f[FEATURES]
    full = X.notna().all(axis=1) & y.notna()
    scored = [t for t in f.index if first <= t <= last]
    rows, fitted = [], {}
    for i, t in enumerate(scored):
        tr = full & (f.index < t)
        if i % every == 0:
            for k, m in models.items():
                fitted[k] = m.fit(X[tr].values, y[tr].values)
        r = {"week": t, "y": float(y.loc[t]), "base": float(y[tr].mean())}
        for k, m in fitted.items():
            r[k] = float(m.predict_proba(X.loc[[t]].values)[0, 1])
        rows.append(r)
    return pd.DataFrame(rows).set_index("week")


def evaluate(pred: pd.DataFrame, model_cols=None) -> dict:
    model_cols = model_cols or [c for c in pred.columns if c not in ("y", "base")]
    y, b = pred["y"].values, pred["base"].values
    brier_b = (b - y) ** 2
    hit_b = ((b > 0.5) == (y == 1)).mean()
    early = np.asarray(pred.index < pred.index.to_series().median())        # halves split at the median scored week
    out = {"n": int(len(pred)), "up_share": float(y.mean()), "base_hit": float(hit_b), "models": {}}
    for k in model_cols:
        p = pred[k].values
        d = brier_b - (p - y) ** 2
        beta, se = _hac(np.ones((len(d), 1)), d, NW_LAGS)
        tval = float(beta[0] / se[0])
        hit = float(((p > 0.5) == (y == 1)).mean())
        res = {"brier_gain": float(d.mean()), "t": tval, "p_one_sided": float(1 - stats.norm.cdf(tval)),
               "gain_early": float(d[early].mean()), "gain_late": float(d[~early].mean()), "hit": hit,
               "logloss": float(-np.mean(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1))))}
        res["passed"] = bool(res["p_one_sided"] < P_MAX and res["gain_early"] > 0 and res["gain_late"] > 0 and hit > hit_b)
        out["models"][k] = res
    return out


def planted_labels(f: pd.DataFrame, k: float, seed: int, col: str = "gold_r4w") -> pd.Series:
    """Synthetic outcomes with a known edge: P(up) = sigmoid(logit(0.53) + k * z), z = the feature standardised on all weeks."""
    rng = np.random.default_rng(seed)
    z = (f[col] - f[col].mean()) / f[col].std()
    p = 1 / (1 + np.exp(-(np.log(0.53 / 0.47) + k * z)))
    y = pd.Series((rng.random(len(f)) < p.values).astype(float), index=f.index).where(z.notna())
    return y, p
