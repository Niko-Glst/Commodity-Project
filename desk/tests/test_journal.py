"""The user's forecast journal: entries are never replaced or invented, lateness is flagged, scoring is correct."""
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from gold_desk import journal


def test_add_refuses_bad_values_and_second_entry(tmp_path):
    p = tmp_path / "entries.jsonl"
    journal.add("2026-12-11", 0.55, 3500, 3950, "dollar firm", path=p)
    with pytest.raises(ValueError):
        journal.add("2026-12-11", 0.40, 3500, 3950, path=p)          # never replaced
    for bad in [(1.0, 3500, 3950), (0.5, 3950, 3500), (0.5, 0, 3950)]:
        with pytest.raises(ValueError):
            journal.add("2026-12-18", *bad, path=p)
    with pytest.raises(ValueError):
        journal.add("2026-12-12", 0.5, 3500, 3950, path=p)             # a Saturday
    assert [e["origin"] for e in journal.read(p)] == ["2026-12-11"]


def test_deadline_is_next_trading_day_1330_new_york():
    days = pd.DatetimeIndex(["2026-11-25", "2026-11-27", "2026-11-30"])
    assert journal.deadline("2026-11-25", days) == pd.Timestamp("2026-11-27 13:30", tz="America/New_York")
    assert journal.deadline("2026-12-11") == pd.Timestamp("2026-12-14 13:30", tz="America/New_York")


def test_interval_score():
    assert journal.interval_score(90, 110, 100) == 20
    assert journal.interval_score(90, 110, 85) == pytest.approx(20 + 20 * 5)
    assert journal.interval_score(90, 110, 112) == pytest.approx(20 + 20 * 2)


def test_evaluate_uses_desk_outcome_and_flags_late(monkeypatch, tmp_path):
    fake = pd.DataFrame({"origin": ["2026-11-27", "2026-12-04", "2026-12-11"], "h": [5, 5, 5],
                         "ret": [0.03, -0.01, 0.02], "realised": [3753.0, 3743.7, 3800.0],
                         "q5": [3400.0, 3545.6, 3527.0], "q95": [3905.0, 4045.2, 3981.0],
                         "inside90": [True, True, True]})
    monkeypatch.setattr(journal, "score", lambda records, gold, rolls=None: fake)
    gold = pd.Series(1.0, index=pd.bdate_range("2026-11-20", "2026-12-18"))
    p = tmp_path / "e.jsonl"
    journal.add("2026-12-04", 0.6, 3600, 3900, path=p, now=datetime(2026, 12, 5, 12, tzinfo=timezone.utc))
    journal.add("2026-12-11", 0.7, 3700, 3760, path=p, now=datetime(2026, 12, 14, 19, tzinfo=timezone.utc))  # 14:00 NY: late
    ev = journal.evaluate(journal.read(p), [], gold)
    a, b = ev.loc["2026-12-04"], ev.loc["2026-12-11"]
    assert a["up"] == 0 and a["brier_user"] == pytest.approx(0.36) and a["base"] == 1.0   # one earlier week, up
    assert a["user_inside"] and a["in_time"]
    assert not b["in_time"] and not b["user_inside"] and b["is_user"] == pytest.approx(60 + 20 * 40)
    s = journal.summary(ev)
    assert s["weeks"] == 2 and s["in_time"] == 1 and s["brier_user"] == pytest.approx(0.36)
    assert np.isclose(s["interval_desk"], 4045.2 - 3545.6)


def test_forecast_dates_skip_christmas_and_new_year():
    from gold_desk.summary import trading_days_after
    d = trading_days_after("2026-12-18", 10)
    assert trading_days_after("2026-12-18", 21)[-1] == pd.Timestamp("2027-01-21")
    assert d[4] == pd.Timestamp("2026-12-28") and pd.Timestamp("2026-12-25") not in d and pd.Timestamp("2027-01-01") not in d
