"""Daily gold analysis: where gold trades now against the desk model, one page.

    python -m gold_desk daily            # writes reports/daily/<date>/daily.json and gold_daily_<date>.pdf

Everything intraday is provisional: Yahoo's 5-minute COMEX bars (front month), labelled by their start time.
  - Today vs the model: the GARCH-t fit on finished closes up to the last settlement gives today's 1-day range
    (same model, seed and paths as the weekly forecast; not stored in the live log).
  - Week so far vs the last logged weekly forecast (live record), at the number of trading days since its origin.
  - Other markets: today's last price against the previous close.
Optional text: reports/daily/<date>/news.json with "headline", "bullets" [str] and "sources" [{"name", "url"}].
The model sizes moves; it never calls direction.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import data, store
from .model import GRID_Q, Forecast, make_forecast
from .rolls import load_rolls, outcome_factor
from .summary import _pit_at

ROOT = Path(__file__).resolve().parents[1]
DAILY = ROOT / "reports" / "daily"
NY = "America/New_York"
CONTRACT_GAP = 8.0                  # USD; above this the 5-minute bar is on another contract than the settlement


def intraday(days: int = 5) -> pd.DataFrame:
    import yfinance as yf
    i = yf.download(data.GOLD, period=f"{days}d", interval="5m", progress=False, auto_adjust=False)
    i.columns = [c[0] if isinstance(c, tuple) else c for c in i.columns]
    i.index = i.index.tz_convert(NY).tz_localize(None)
    return i[["Open", "High", "Low", "Close"]].dropna()


def quotes(days: int = 7) -> pd.DataFrame:
    """Daily bars for the other markets, including today's running (provisional) bar."""
    import yfinance as yf
    q = yf.download([t for t in data.TICKERS if t != data.GOLD], period=f"{days}d", interval="1d", progress=False,
                    auto_adjust=False)["Close"]
    q.index = pd.to_datetime(q.index).tz_localize(None).normalize()
    return q


def analyse(prices: pd.DataFrame, bars: pd.DataFrame, now: pd.Timestamp, records: list[dict],
            today: pd.DataFrame | None = None) -> dict:
    """All numbers for the daily page. `prices` are daily closes; `today` adds the running bar for the other markets;
    `now` is New York time (naive)."""
    settled = data.drop_unfinished_day(prices, now.tz_localize(NY))
    gold = data.gold(settled)
    last_day, last_close = gold.index[-1], float(gold.iloc[-1])
    session_start = last_day + pd.Timedelta(hours=18)                      # COMEX evening open after the last settlement
    seg = bars.loc[session_start:]
    if seg.empty:
        raise ValueError(f"no 5-minute bars after {session_start}")
    # the 5-minute series can switch contracts days before the daily one: its bar ending 13:30 on the settlement day
    # must match the settlement (gaps of about $1 are normal; contracts differ by about $28)
    ref = bars.loc[last_day:last_day + pd.Timedelta(hours=13, minutes=25)]
    gap = float(ref["Close"].iloc[-1] - last_close) if len(ref) else None
    if gap is not None and abs(gap) > CONTRACT_GAP:
        raise ValueError(f"5-minute and daily series are on different contracts: {gap:+.1f} at the {last_day:%d %b} settlement")
    px, at = float(seg["Close"].iloc[-1]), seg.index[-1] + pd.Timedelta(minutes=5)   # bars carry their start time
    fc, _ = make_forecast(gold, source="daily")                             # not stored
    g1 = fc.grid[1]
    out = {"asof_ny": f"{at:%Y-%m-%d %H:%M}", "price": px, "contract_gap": gap, "last_settle": last_close, "last_settle_date": str(last_day.date()),
           "change": px / last_close - 1, "session_high": float(seg["High"].max()), "session_low": float(seg["Low"].min()),
           "vol_next": fc.fit.vol_next, "daily_sigma": fc.fit.vol_next / np.sqrt(252),
           "day_q5": float(np.interp(5, GRID_Q, g1)), "day_q95": float(np.interp(95, GRID_Q, g1)),
           "day_pit": float(np.interp(px, g1, GRID_Q / 100, left=0.005, right=0.995))}
    out["move_x_sigma"] = abs(np.log(px / last_close)) / out["daily_sigma"]
    live = [r for r in records if r["source"] == "live" and pd.Timestamp(r["origin"]) <= last_day]
    if live:
        rec = live[-1]
        prev = Forecast.from_record(rec)
        k = int(((gold.index > prev.origin) & (gold.index <= last_day)).sum()) + 1   # today is trading day k after origin
        f = outcome_factor(prev.origin, now.normalize(), load_rolls())
        pit, exact = _pit_at(prev, k, px * f) if k <= len(prev.fan[50]) else (None, False)
        q5, q95 = (float(prev.fan[5][k - 1]), float(prev.fan[95][k - 1])) if k <= len(prev.fan[50]) else (None, None)
        out["week"] = {"origin": rec["origin"], "origin_close": prev.spot, "day": k, "change": px * f / prev.spot - 1,
                       "pit": pit, "pit_exact": exact, "q5": q5, "q95": q95, "roll_factor": f}
    other = {}
    src = prices if today is None else pd.concat([prices[~prices.index.isin(today.index)], today]).sort_index()
    for t, name in data.TICKERS.items():
        if t == data.GOLD or t not in src:
            continue
        s = src[t].dropna()
        if len(s) < 2:
            continue
        cur, prev_ = (s.iloc[-1], s.iloc[-2]) if s.index[-1].date() == now.date() else (s.iloc[-1], s.iloc[-1])
        other[name] = {"now": float(cur), "prev": float(prev_), "date": str(s.index[-1].date()),
                       "change": float(cur - prev_) if t == "^TNX" else float(cur / prev_ - 1), "unit": "pt" if t == "^TNX" else "pct"}
    out["markets"] = other
    return out


def chart(bars: pd.DataFrame, a: dict, path: Path) -> Path:
    import matplotlib.pyplot as plt
    from .report import B200, GRID, INK2, NAVY, ORANGE, _save
    start = pd.Timestamp(a["last_settle_date"]) + pd.Timedelta(hours=18)
    seg = bars.loc[start:]
    fig, ax = plt.subplots(figsize=(7.4, 2.9))
    ax.axhspan(a["day_q5"], a["day_q95"], color=B200, alpha=0.35, lw=0, label="Model 90% range for today")
    ax.axhline(a["last_settle"], color=INK2, lw=0.8, ls=":", label=f"Last settlement {a['last_settle']:,.1f}")
    ax.plot(seg.index, seg["Close"], color=NAVY, lw=1.1, label="Gold, 5-minute (provisional)")
    ax.scatter([seg.index[-1]], [a["price"]], color=ORANGE, s=14, zorder=5)
    ax.set_ylabel("USD/oz")
    ax.grid(color=GRID)
    ax.legend(loc="upper left", ncol=3, fontsize=7)
    import matplotlib.dates as mdates
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %H:%M"))
    ax.tick_params(axis="x", labelsize=7)
    return _save(fig, path)


def _ord(p: float) -> str:
    n = int(round(p * 100))
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def build_pdf(a: dict, bars: pd.DataFrame, out_dir: Path, news: dict) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from .report import INK, MUTED, NAVY, _fonts, _style
    family, F = _fonts()
    _style(family)
    png = chart(bars, a, out_dir / "_intraday.png")
    day = a["asof_ny"][:10]
    pdf = out_dir / f"gold_daily_{day}.pdf"
    body = ParagraphStyle("b", fontName=F, fontSize=8.8, leading=12, textColor=colors.HexColor(INK))
    h = ParagraphStyle("h", parent=body, fontName=F + "-B", fontSize=11, textColor=colors.HexColor(NAVY), spaceBefore=6)
    small = ParagraphStyle("s", parent=body, fontSize=7, leading=9, textColor=colors.HexColor(MUTED))
    pc = lambda x: f"{x:+.1%}"  # noqa: E731
    story = [Paragraph(f"<b>Gold daily, {pd.Timestamp(day):%a %d %b %Y}</b>", ParagraphStyle("t", parent=h, fontSize=15, leading=19, spaceAfter=2)),
             Paragraph(f"COMEX gold futures (GC=F), {a['asof_ny'][11:]} New York. <b>Intraday prices are provisional.</b>", small),
             Spacer(1, 4)]
    w = a.get("week") or {}
    line = (f"Gold <b>{a['price']:,.1f}</b>, {pc(a['change'])} since the {pd.Timestamp(a['last_settle_date']):%a %d %b} settlement "
            f"({a['last_settle']:,.1f}); session range {a['session_low']:,.1f} to {a['session_high']:,.1f}. The model's 90% range for "
            f"today is <b>{a['day_q5']:,.0f} to {a['day_q95']:,.0f}</b>: the price sits at the <b>{_ord(a['day_pit'])}</b> percentile, a move of "
            f"{a['move_x_sigma']:.1f} daily sigmas (model volatility {a['vol_next']:.1%}).")
    if w.get("pit") is not None and w["day"] > 1:
        line += (f" Since the weekly forecast of {pd.Timestamp(w['origin']):%d %b} ({w['origin_close']:,.1f}), day {w['day']}: "
                 f"{pc(w['change'])}, the {_ord(w['pit'])} percentile of that forecast (90% band {w['q5']:,.0f} to {w['q95']:,.0f}).")
    if news.get("headline"):
        line = f"<b>{news['headline']}</b> " + line
    story += [Paragraph(line, body), Spacer(1, 4), Image(str(png), width=180 * mm, height=70 * mm)]
    rows = [["Market", "Now", "Previous close", "Change"]]
    for name, m in a["markets"].items():
        chg = f"{m['change'] * 100:+.0f} bp" if m["unit"] == "pt" else pc(m["change"])
        rows.append([name, f"{m['now']:,.2f}", f"{m['prev']:,.2f}", chg + ("" if m["date"] == day else f" (last {m['date']})")])
    t = Table(rows, colWidths=[45 * mm, 35 * mm, 35 * mm, 55 * mm])
    t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), F), ("FONTNAME", (0, 0), (-1, 0), F + "-B"), ("FONTSIZE", (0, 0), (-1, -1), 8),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor(NAVY)), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    story += [Paragraph("Other markets today", h), t]
    if news.get("bullets"):
        story.append(Paragraph("What is moving it", h))
        story += [Paragraph("&bull; " + b, body) for b in news["bullets"]]
    src = ", ".join(s["name"] for s in news.get("sources", []))
    story += [Spacer(1, 6), Paragraph(
        "Model: GARCH(1,1) with Student-t shocks, zero drift, fitted on settlements to the last finished day; 20,000 paths. "
        "It sizes moves and does not forecast direction. Today's range is not stored in the live log. Other markets: Yahoo, "
        "front month for futures (roll days jump). Data: Yahoo Finance"
        + (f". News: {src}." if src else "."), small)]
    SimpleDocTemplate(str(pdf), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                      author="(anonymous)", title=f"Gold daily {day}").build(story)
    return pdf


def run(refresh: bool = True) -> Path:
    now = pd.Timestamp.now(tz=NY).tz_localize(None)
    prices = data.load(refresh=refresh)
    bars = intraday()
    a = analyse(prices, bars, now, store.read_records(), quotes())
    out = DAILY / a["asof_ny"][:10]
    out.mkdir(parents=True, exist_ok=True)
    news_path = out / "news.json"
    news = json.loads(news_path.read_text(encoding="utf-8")) if news_path.exists() else {}
    (out / "daily.json").write_text(json.dumps(a, indent=1, default=str), encoding="utf-8")
    return build_pdf(a, bars, out, news)
