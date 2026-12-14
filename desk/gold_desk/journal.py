"""The user's own weekly forecast journal, scored against the desk model and the base rate.

Each Friday (origin) the user enters, before the next trading day's COMEX settlement (13:30 New York):
  - p_up: their probability that gold closes higher one week later (5 trading days, as the desk's 1-week horizon);
  - low, high: their 90% range for that close, in the price of the contract traded at the origin;
  - why: one line of reasoning (optional).
Every number comes from the user. This module never fills in or suggests a value.

Scoring uses the desk's own outcome (backtest.score, h = 5, roll-adjusted), so user and model are judged on the same close:
  - direction: Brier score of p_up vs the base rate (share of up weeks in all desk weeks before the origin);
  - range: hit of the 90% range, and the interval score (width + 20 x the miss), user vs the desk's q5-q95. Lower is better.
Differences mean little before about 30 to 50 weeks.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .backtest import score

ROOT = Path(__file__).resolve().parents[1]
JOURNAL = ROOT / "journal" / "entries.jsonl"
H = 5
ALPHA = 0.10                         # 90% range


def read(path: Path = JOURNAL) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def deadline(origin: str, trading_days: pd.DatetimeIndex | None = None) -> pd.Timestamp:
    """13:30 New York on the first trading day after the origin (business day if that day is not in the data yet)."""
    o = pd.Timestamp(origin)
    nxt = None
    if trading_days is not None:
        later = trading_days[trading_days > o]
        nxt = later[0] if len(later) else None
    nxt = nxt if nxt is not None else o + pd.offsets.BDay(1)
    return pd.Timestamp(nxt).normalize().tz_localize("America/New_York") + pd.Timedelta(hours=13, minutes=30)


def validate(entry: dict, existing: list[dict]) -> None:
    o = pd.Timestamp(entry["origin"])
    if o.weekday() > 4:
        raise ValueError(f"origin {entry['origin']} is a weekend day")
    if not 0.0 < float(entry["p_up"]) < 1.0:
        raise ValueError("p_up must be between 0 and 1 (exclusive)")
    if not 0 < float(entry["low"]) < float(entry["high"]):
        raise ValueError("need 0 < low < high")
    if any(e["origin"] == entry["origin"] for e in existing):
        raise ValueError(f"an entry for {entry['origin']} exists; entries are never replaced")


def add(origin: str, p_up: float, low: float, high: float, why: str = "", path: Path = JOURNAL,
        now: datetime | None = None) -> dict:
    """Append one entry with a UTC time stamp. Refuses a second entry for the same origin."""
    existing = read(path)
    entry = {"origin": str(pd.Timestamp(origin).date()), "p_up": float(p_up), "low": float(low), "high": float(high),
             "why": why.strip(), "created_at": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")}
    validate(entry, existing)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def interval_score(low, high, y, alpha: float = ALPHA):
    low, high, y = np.asarray(low, float), np.asarray(high, float), np.asarray(y, float)
    return (high - low) + (2 / alpha) * np.clip(low - y, 0, None) + (2 / alpha) * np.clip(y - high, 0, None)


def evaluate(entries: list[dict], records: list[dict], gold: pd.Series, rolls: list[dict] | None = None) -> pd.DataFrame:
    """One row per journal entry whose 1-week outcome is known."""
    sc = score(records, gold, rolls)
    if sc.empty or not entries:
        return pd.DataFrame()
    wk = sc[sc["h"] == H].copy()
    wk["origin"] = pd.to_datetime(wk["origin"])
    wk = wk.sort_values("origin").drop_duplicates("origin", keep="last").set_index("origin")
    up = (wk["ret"] > 0).astype(float)
    rows = []
    for e in entries:
        o = pd.Timestamp(e["origin"])
        if o not in wk.index:
            continue
        r = wk.loc[o]
        prior = up[up.index < o]
        base = float(prior.mean()) if len(prior) else 0.5
        y = float(r["ret"] > 0)
        t = pd.Timestamp(e["created_at"])
        t = t.tz_localize("UTC") if t.tzinfo is None else t
        rows.append({"origin": o, "p_up": e["p_up"], "base": base, "up": y,
                     "brier_user": (e["p_up"] - y) ** 2, "brier_base": (base - y) ** 2,
                     "low": e["low"], "high": e["high"], "q5": r["q5"], "q95": r["q95"], "close": r["realised"],
                     "user_inside": bool(e["low"] <= r["realised"] <= e["high"]), "desk_inside": bool(r["inside90"]),
                     "is_user": float(interval_score(e["low"], e["high"], r["realised"])),
                     "is_desk": float(interval_score(r["q5"], r["q95"], r["realised"])),
                     "in_time": bool(t < deadline(e["origin"], gold.index))})
    return pd.DataFrame(rows).set_index("origin") if rows else pd.DataFrame()


def summary(ev: pd.DataFrame) -> dict:
    if ev.empty:
        return {"weeks": 0}
    ok = ev[ev["in_time"]]
    s = {"weeks": int(len(ev)), "in_time": int(len(ok))}
    if len(ok):
        s.update({"brier_user": float(ok["brier_user"].mean()), "brier_base": float(ok["brier_base"].mean()),
                  "calls": int((ok["p_up"] != 0.5).sum()),          # p_up = 0.5 is "no call", left out of the hit rate
                  "hit_user": float(((ok["p_up"] > 0.5) == (ok["up"] == 1))[ok["p_up"] != 0.5].mean()),
                  "range_user_inside": float(ok["user_inside"].mean()), "range_desk_inside": float(ok["desk_inside"].mean()),
                  "interval_user": float(ok["is_user"].mean()), "interval_desk": float(ok["is_desk"].mean())})
    s["note"] = "Too few weeks to judge before about 30 to 50 entries."
    return s
