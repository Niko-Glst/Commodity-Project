"""Futures rolls in the continuous COMEX series (added 27 Nov 2026).

Yahoo's GC=F switches from the expiring contract to the next one. On the switch day the series jumps by the
spread between the two contracts (on 30 Nov 2026 about $28, +0.8%), which is not a price move. A forecast made on
the old contract must be scored on the old contract: outcomes after a roll are multiplied by the old/new settlement
ratio on the last day the series was the old contract. Rolls are listed in rolls.json.

A roll is "verified" only when rolls.json stores the settlements of both contracts and of GC=F on the last old day and
the first new day, GC=F matches the old one before and the new one after, and they were fetched at least one full
trading day after the first new day (Yahoo's evening row is provisional). `verification_errors` checks this rule; it was
added on 3 Dec 2026 after the first entry (26 Nov) was confirmed on a provisional row and turned out wrong.

score() in backtest.py stays a pure function: callers pass `load_rolls()` explicitly.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROLLS_FILE = Path(__file__).with_name("rolls.json")


def load_rolls(path: Path = ROLLS_FILE, include_unverified: bool = False) -> list[dict]:
    """Rolls from rolls.json. Entries marked "verified": false are skipped unless asked for, so an unconfirmed
    roll date never changes a score."""
    rolls = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    return [r for r in rolls if include_unverified or r.get("verified", True)]


def verification_errors(roll: dict) -> list[str]:
    """Reasons why an entry may not be marked verified; empty when it meets the rule in the module docstring."""
    e = roll.get("evidence") or {}
    errors = [f"missing evidence: {k}" for k in ("before", "after", "fetched") if k not in e]
    if errors:
        return errors
    b, a = e["before"], e["after"]
    if abs(b["GC=F"] - b["old"]) > 0.05:
        errors.append("GC=F is not the old contract on the last old day")
    if abs(a["GC=F"] - a["new"]) > 0.05:
        errors.append("GC=F is not the new contract on the first new day")
    if a["date"] != roll["date"]:
        errors.append("the roll date is not the first new day")
    if abs(b["old"] / b["new"] - roll["ratio"]) > 1e-5:
        errors.append("ratio is not old / new on the last old day")
    first_ok = pd.Timestamp(a["date"]) + 2 * pd.offsets.BDay()      # the next trading day must have finished
    if pd.Timestamp(e["fetched"]) < first_ok:
        errors.append("fetched less than one full trading day after the roll")
    return errors


def crossed(origin, outcome_date, rolls: list[dict] | None) -> list[dict]:
    """Rolls that fall after the origin and on or before the outcome date."""
    o, t = pd.Timestamp(origin), pd.Timestamp(outcome_date)
    return [r for r in (rolls or []) if o < pd.Timestamp(r["date"]) <= t]


def outcome_factor(origin, outcome_date, rolls: list[dict] | None) -> float:
    """Multiply an outcome by this to express it in the contract the forecast was made on."""
    f = 1.0
    for r in crossed(origin, outcome_date, rolls):
        f *= float(r["ratio"])
    return f


def splice(gold: pd.Series, rolls: list[dict] | None) -> pd.Series:
    """The continuous series in the latest contract's terms: closes before each listed roll are divided by its ratio,
    so no return crosses a listed roll. Rolls that are not listed stay in the series."""
    out = gold.astype(float).copy()
    for r in rolls or []:
        before = out.index < pd.Timestamp(r["date"])
        if (~before).any():
            out[before] /= float(r["ratio"])
    return out
