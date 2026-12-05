"""Tests for the H7 machine-learning direction test (gold_desk/ml_test.py), on synthetic data only."""
import numpy as np
import pandas as pd

from gold_desk import ml_test as H


def snapshot(seed=0, start="2006-01-02", end="2014-12-31"):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end)
    gld = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(days)))), index=days)
    market = pd.DataFrame({k: 10 + np.cumsum(rng.normal(0, 0.1, len(days))) for k in H.MARKET}, index=days).abs() + 1
    tues = pd.date_range(start, end, freq="W-TUE")
    cot = pd.DataFrame({"report_date_as_yyyy_mm_dd": tues.strftime("%Y-%m-%dT00:00:00.000"),
                        "m_money_positions_long_all": rng.integers(100, 200, len(tues)),
                        "m_money_positions_short_all": rng.integers(10, 90, len(tues)),
                        "open_interest_all": rng.integers(400, 600, len(tues))})
    nav = pd.DataFrame({"nav": gld.values * 0.1, "shares": 1e8 + np.cumsum(rng.integers(-1e5, 1e5, len(days)))}, index=days)
    return {"gld": gld, "market": market, "cot": cot, "nav": nav}


def test_no_feature_uses_data_after_its_cutoff():
    s = snapshot()
    f0 = H.features(s)
    t = f0.index[300]
    s2 = {k: v.copy() for k, v in s.items()}
    s2["market"].loc[t:] *= 3.0                                # other markets: the close of t itself is not known
    s2["gld"].loc[s2["gld"].index > t] *= 2.0                  # GLD after t
    s2["nav"].loc[t:, "shares"] *= 1.5                         # flows for day t are published after its close
    rd = pd.to_datetime(s2["cot"]["report_date_as_yyyy_mm_dd"].str[:10])
    late = H.cot_available(rd) > t
    s2["cot"].loc[late, "m_money_positions_long_all"] = 999    # reports not yet usable at t
    f1 = H.features(s2)
    a, b = f0.loc[:t, H.FEATURES], f1.loc[:t, H.FEATURES]
    pd.testing.assert_frame_equal(a, b)


def test_cot_shutdown_reports_come_late():
    rd = pd.Series(pd.to_datetime(["2013-09-24", "2013-10-08", "2019-01-08", "2025-10-07", "2026-03-03"]))
    av = H.cot_available(rd)
    assert av[0] == pd.Timestamp("2013-10-04")                 # normal: Friday release plus one week
    assert av[1] == pd.Timestamp("2014-01-07")                 # released in the shutdown window: conservative date + 1 week
    assert av[2] == pd.Timestamp("2019-04-07")
    assert av[3] == pd.Timestamp("2026-03-06")
    assert av[4] == pd.Timestamp("2026-03-13")


def test_planted_signal_is_found_and_noise_is_not():
    s = snapshot(seed=1)
    f = H.features(s)
    first, last = pd.Timestamp("2010-01-08"), pd.Timestamp("2014-12-19")
    lin = {"M1 logistic": H.make_models()["M1 logistic"]}
    y_sig, _ = H.planted_labels(f, 1.5, seed=3)
    r = H.evaluate(H.walk_forward(f, y_sig, lin, every=13, first=first, last=last))
    assert r["models"]["M1 logistic"]["passed"]
    y_noise, _ = H.planted_labels(f, 0.0, seed=4)
    r = H.evaluate(H.walk_forward(f, y_noise, lin, every=13, first=first, last=last))
    assert not r["models"]["M1 logistic"]["passed"]


def test_training_never_sees_the_scored_week():
    s = snapshot(seed=2)
    f = H.features(s)
    first = pd.Timestamp("2012-01-06")
    y = f["y"].copy()
    p0 = H.walk_forward(f, y, {"M1 logistic": H.make_models()["M1 logistic"]}, first=first, last=first)
    y.loc[first:] = 1 - y.loc[first:]                          # flip the outcomes from the scored week on
    p1 = H.walk_forward(f, y, {"M1 logistic": H.make_models()["M1 logistic"]}, first=first, last=first)
    assert p0["M1 logistic"].iloc[0] == p1["M1 logistic"].iloc[0]
