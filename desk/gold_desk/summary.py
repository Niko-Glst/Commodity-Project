"""The numbers behind a weekly note, written to reports/<origin>/summary.json.

The agent that writes the news section reads this file, so every figure it
quotes comes from here rather than being recomputed by hand.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .backtest import (SHADOW_SHRINK, WINDOW_CANDIDATES, coverage, drift_check, drift_qualifies,
                       origin_position)
from .data import GOLD, TICKERS
from .model import FAN_Q, GRID_Q, HORIZONS, Forecast, make_forecast
from .rolls import outcome_factor, splice



# COMEX full-day closures used to label forecast dates (labels only; scoring uses the real trading days in the data).
# Yahoo's GC=F has no row on these US holidays (checked against its 2025-26 gaps: MLK, Presidents' Day, Good Friday,
# Memorial Day, Labor Day, Thanksgiving, Christmas, New Year), so the labels skip them too. Extend each year.
EXCHANGE_HOLIDAYS = ("2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
                     "2027-09-06", "2027-11-25")


def trading_days_after(origin, n: int) -> pd.DatetimeIndex:
    """The next n weekdays after `origin`, skipping EXCHANGE_HOLIDAYS."""
    return pd.bdate_range(pd.Timestamp(origin) + pd.Timedelta(days=1), periods=n, freq="C", holidays=list(EXCHANGE_HOLIDAYS))

def _pit_at(prev: Forecast, h: int, price: float) -> tuple[float, bool]:
    """PIT of `price` h days after the previous origin; exact on scored horizons, else from the fan."""
    if h in prev.grid:
        return float(np.interp(price, prev.grid[h], GRID_Q / 100, left=0.005, right=0.995)), True
    fan = [prev.fan[q][h - 1] for q in FAN_Q]
    return float(np.interp(price, fan, np.array(FAN_Q) / 100, left=0.005, right=0.995)), False


def build(prices: pd.DataFrame, fc: Forecast, records: list[dict], scores: pd.DataFrame,
          rolls: list[dict] | None = None) -> dict:
    """`gold` is spliced: earlier closes are in the contract of the latest close, so no move crosses a listed roll.
    The previous forecast is compared in its own contract (the close is converted back with `factor`)."""
    raw = prices[GOLD].dropna().loc[: fc.origin]
    gold = splice(raw, rolls)
    filled = prices.loc[: fc.origin].ffill()
    filled[GOLD] = gold.reindex(filled.index).ffill()
    earlier = [r for r in records if pd.Timestamp(r["origin"]) < fc.origin]
    prev = Forecast.from_record(earlier[-1]) if earlier else None
    out: dict = {
        "origin": f"{fc.origin:%Y-%m-%d}",
        "spot": round(fc.spot, 2),
        "n_records": len(records),
        "n_live": sum(r["source"] == "live" for r in records),
    }

    # Context: the peak, the year low and the year to date are traded front-month prices (rolls not removed)
    peak_date = raw.idxmax()
    before = raw.iloc[:-1]
    spliced = gold.iloc[:-1]
    below = spliced[spliced <= fc.spot]
    year = before.loc[f"{fc.origin.year}-01-01":]
    out["context"] = {
        "basis": "front month, rolls not removed",
        "peak": round(float(raw.max()), 2),
        "peak_date": f"{peak_date:%Y-%m-%d}",
        "from_peak": fc.spot / float(raw.max()) - 1,
        "lowest_close_since": f"{below.index[-1]:%Y-%m-%d}" if len(below) else None,
        "year_low_before": round(float(year.min()), 2) if len(year) else None,
        "year_low_before_date": f"{year.idxmin():%Y-%m-%d}" if len(year) else None,
        "ytd": fc.spot / float(before.loc[: f"{fc.origin.year - 1}-12-31"].iloc[-1]) - 1,
    }

    # Model this week vs last week
    f = fc.fit
    out["model"] = {
        "vol_next": f.vol_next, "vol_long_run": f.vol_long_run, "alpha": f.alpha, "beta": f.beta,
        "nu": f.nu, "persistence": f.persistence, "half_life_days": f.half_life,
        "daily_sigma": float(np.sqrt(f.var_next)),
        "prev_vol_next": prev.fit.vol_next if prev else None,
        "prev_alpha": prev.fit.alpha if prev else None,
        "prev_beta": prev.fit.beta if prev else None,
        "prev_nu": prev.fit.nu if prev else None,
    }

    # Ranges from here
    dates = trading_days_after(fc.origin, len(fc.fan[50]))
    out["forward"] = [
        {"h": h, "date": f"{dates[h - 1]:%Y-%m-%d}",
         **{f"q{q}": round(float(fc.fan[q][h - 1]), 2) for q in FAN_Q}}
        for h in (5, 10, 21)
    ]

    if prev is not None:
        pos0 = origin_position(gold.index, prev.origin)
        week = gold.iloc[pos0:]
        rets = np.log(week).diff().dropna()
        h = len(week) - 1
        factor = outcome_factor(prev.origin, fc.origin, rolls)
        close = fc.spot * factor
        pit, exact = _pit_at(prev, h, close) if 1 <= h <= len(prev.fan[50]) else (None, False)
        sigma = float(np.sqrt(prev.fit.var_next))
        worst = rets.idxmin() if len(rets) else None
        out["week"] = {
            "prev_origin": f"{prev.origin:%Y-%m-%d}",
            "prev_spot": round(prev.spot, 2),
            "prev_spot_now": round(prev.spot / factor, 2),      # the same price in the contract of this close
            "change": close / prev.spot - 1,
            "roll_factor": factor,
            "days": [{"date": f"{d:%Y-%m-%d}", "close": round(float(v), 2),
                      "ret": float(np.expm1(rets[d])) if d in rets.index else None}
                     for d, v in week.items()],
            "trading_days": h,
        }
        if pit is not None:
            out["last_forecast"] = {
                "h": h,
                "pit": pit,
                "pit_exact": exact,
                "band90": [round(float(prev.fan[5][h - 1]), 2), round(float(prev.fan[95][h - 1]), 2)],
                "inside90": bool(prev.fan[5][h - 1] <= close <= prev.fan[95][h - 1]),
                "lowest_close": round(float(week.iloc[1:].min()) * factor, 2),
                "highest_close": round(float(week.iloc[1:].max()) * factor, 2),
                "prev_daily_sigma": sigma,
                "worst_day": f"{worst:%Y-%m-%d}" if worst is not None else None,
                "worst_day_ret": float(np.expm1(rets.min())) if len(rets) else None,
                "worst_day_x_sigma": float(abs(rets.min()) / sigma) if len(rets) else None,
            }
        cross = []
        for t, name in TICKERS.items():
            a, b = filled[t].get(prev.origin), filled[t].iloc[-1]
            if pd.isna(a) or pd.isna(b):
                continue
            change = (b - a) * 100 if t == "^TNX" else b / a - 1
            cross.append({"ticker": t, "name": name, "prev": round(float(a), 2), "now": round(float(b), 2),
                          "change": float(change), "unit": "bp" if t == "^TNX" else "pct"})
        out["cross_asset"] = cross

    cov = coverage(scores, fc.origin) if len(scores) else pd.DataFrame()
    out["coverage"] = [
        {k: (f"{v:%Y-%m-%d}" if isinstance(v, pd.Timestamp) else v) for k, v in row.items()}
        for row in cov.to_dict("records")
    ]

    check = drift_check(records, raw, rolls=rolls)
    out["drift_check"] = {
        "candidate": f"{SHADOW_SHRINK:g} x expanding mean of daily log returns",
        "qualifies": drift_qualifies(check),
        "rows": check.to_dict("records"),
    }

    # Shadow: what a rolling estimation window would say this week (the note uses the full sample)
    out["rolling"] = []
    for name, window in WINDOW_CANDIDATES.items():
        alt, _ = make_forecast(raw, window=window)
        out["rolling"].append({
            "window": name, "returns": window, "vol_next": alt.fit.vol_next,
            "vol_long_run": alt.fit.vol_long_run, "persistence": alt.fit.persistence, "nu": alt.fit.nu,
            "week90": [round(float(alt.fan[5][4]), 2), round(float(alt.fan[95][4]), 2)],
            "month90": [round(float(alt.fan[5][-1]), 2), round(float(alt.fan[95][-1]), 2)],
        })
    return out
