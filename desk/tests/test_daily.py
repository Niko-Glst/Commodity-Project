"""Daily analysis: uses only finished settlements for the model, today's bars for the price, and labels ordinals."""
import numpy as np
import pandas as pd

from gold_desk import daily


def test_ordinals():
    assert [daily._ord(x) for x in (0.01, 0.02, 0.03, 0.11, 0.12, 0.23, 0.5)] == ["1st", "2nd", "3rd", "11th", "12th", "23rd", "50th"]


def test_analyse_on_synthetic_data():
    rng = np.random.default_rng(0)
    days = pd.bdate_range("2020-01-01", "2026-12-21")
    gold = 2000 * np.exp(np.cumsum(rng.normal(0, 0.01, len(days))))
    prices = pd.DataFrame({"GC=F": gold, "^TNX": 4.0 + np.zeros(len(days))}, index=days)
    prices.loc[days[-1], "^TNX"] = 4.05                       # today's running row
    now = pd.Timestamp("2026-12-21 12:00")                    # before 17:00: today's gold row must be dropped
    last = float(gold[-2])
    idx = pd.date_range("2026-12-18 18:00", "2026-12-21 11:55", freq="5min")
    bars = pd.DataFrame({"Open": last, "High": last * 1.01, "Low": last * 0.98, "Close": last * 0.99}, index=idx)
    a = daily.analyse(prices, bars, now, [])
    assert a["last_settle_date"] == "2026-12-18" and abs(a["last_settle"] - last) < 1e-9
    assert abs(a["change"] + 0.01) < 1e-9 and 0 < a["day_pit"] < 0.5 and a["day_q5"] < a["price"] < a["day_q95"]
    assert a["asof_ny"] == "2026-12-21 12:00"                 # bar start 11:55 + 5 minutes
    assert abs(a["markets"]["US 10Y yield"]["change"] - 0.05) < 1e-9


def test_refuses_when_5min_series_is_on_another_contract():
    import pytest
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2020-01-01", "2026-12-21")
    prices = pd.DataFrame({"GC=F": 2000 * np.exp(np.cumsum(rng.normal(0, 0.01, len(days))))}, index=days)
    last = float(prices["GC=F"].iloc[-2])
    idx = pd.date_range("2026-12-18 09:00", "2026-12-21 11:55", freq="5min")
    bars = pd.DataFrame({"Open": last + 28, "High": last + 29, "Low": last + 27, "Close": last + 28}, index=idx)
    with pytest.raises(ValueError, match="different contracts"):
        daily.analyse(prices, bars, pd.Timestamp("2026-12-21 12:00"), [])
