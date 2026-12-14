"""Nova Gold Weekly, edition 2 Dec 2026 (data to the Wednesday close). Internal: Nova Capital analysts and board. Reads
week.json and checks.json from analyse_week.py and the data snapshot, renders 12 pages in the desk's teal slide style
(gold_desk/nova_style.py), then runs the render checks and appends them to checks.json. No forecast is logged here.

Usage (from desk/): python reports/2026-12-02/scripts/build_note.py   (DESK_NOTE_OUT renders elsewhere)
"""
import json
import os
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

DESK = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(DESK))
from gold_desk import nova_style as NS  # noqa: E402
from gold_desk.rolls import load_rolls, splice  # noqa: E402

OUTDIR = DESK / "reports" / "2026-12-02"
D = OUTDIR / "data"
CUT, BASE = pd.Timestamp("2026-12-02"), pd.Timestamp("2026-11-25")
W_ = json.loads((OUTDIR / "week.json").read_text(encoding="utf-8"))
CHECKS = json.loads((OUTDIR / "checks.json").read_text(encoding="utf-8"))
CHECKS = [c for c in CHECKS if not c.get("render")]
# One failure is known and stated on pages 10 and 12 (the limit was not changed); any other failure stops the build.
FAILED = [c for c in CHECKS if c["result"] != "PASS"]
assert [c["check"][:20] for c in FAILED] == ["GLD daily NAV change"], FAILED
assert FAILED[0]["detail"] == "gaps [0.15, 0.09, 0.52, 0.48] pp", FAILED   # the text on pages 10 and 12 quotes 0.52 on 1 Dec
DRV = json.loads((DESK / "reports" / "2026-11-20-weekly" / "drivers.json").read_text(encoding="utf-8"))
SPR = json.loads((DESK / "reports" / "2026-11-20" / "spring.json").read_text(encoding="utf-8"))
daily = pd.read_csv(D / "daily.csv", index_col=0, parse_dates=True).loc[:CUT]
fred = pd.read_csv(D / "fred.csv", index_col=0, parse_dates=True).loc[:CUT]
gold = splice(daily["GC=F"].dropna(), load_rolls())
real10 = fred["DFII10"].dropna()

G, NV, CY, SH, P20, FL = W_["gold"], W_["nova"], W_["cycles"], W_["shadow"], W_["pit20"], W_["flows"]
DY = {d["date"]: d for d in W_["days"]}
W0, FR, MO, TU, WD = (DY[k] for k in ("2026-11-25", "2026-11-27", "2026-11-30", "2026-12-01", "2026-12-02"))
MMF, COT, VOL = W_["mmf"], W_["cot"], W_["vol"]
PERF = W_["perf"]
G16 = {pd.Timestamp(k): v for k, v in NV["gold16"].items()}
ODDS, AL, AN, TECH, OZ = NV["odds"], NV["attr_last"], NV["attr_now"], NV["tech"], NV["oz"]
CYC = {r["peak"]: r for r in NV["cycles"]["rows"]}
MATCH = NV["matched"]

usd = lambda v: f"${v:,.0f}"  # noqa: E731
pc = lambda v, d=1: f"{v * 100:+.{d}f}%"  # noqa: E731
ap = lambda v, d=1: f"{abs(v) * 100:.{d}f}%"  # noqa: E731
bp = lambda v: f"{v:+.0f} bp"  # noqa: E731
lp = lambda v: "0.0" if abs(v) < 5e-4 else f"{v * 100:+.1f}"  # noqa: E731   log points


def nth(q):
    n_ = int(round(q * 100))
    return f"{n_}{'th' if 10 <= n_ % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n_ % 10, 'th')}"


# ------------------------------------------------------------------ chart style
for f_ in ("segoeui.ttf", "segoeuib.ttf"):
    font_manager.fontManager.addfont(str(NS.FONT_DIR / f_))
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 9.5, "axes.edgecolor": "#c3c2b7", "axes.labelcolor": NS.INK,
                     "xtick.color": NS.MUTED, "ytick.color": NS.MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e3e3df", "grid.linewidth": 0.6,
                     "legend.frameon": False, "legend.fontsize": 8.5})
CH = OUTDIR / "_charts"
CH.mkdir(exist_ok=True)
GREY, RUST = "#9aa7b0", "#eb6834"
FIGTXT = {}


def save(fig, name):
    p = CH / f"{name}.png"
    FIGTXT[str(p)] = NS.figure_texts(fig)
    fig.savefig(p, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return str(p)


fmt_usd = matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}")

# chart of the week: February contract, 25 Nov 13:30 to 2 Dec 17:00
i5 = pd.read_csv(D / "gold_5m_contracts.csv", index_col=0, parse_dates=True)["GCG27.CMX"].dropna()
seg = i5.loc["2026-11-25 13:30":"2026-12-02 17:00"]
fig, ax = plt.subplots(figsize=(6.2, 3.0))
ax.plot(np.arange(len(seg)), seg.values, color=NS.GOLD, lw=1.3)
ax.axhline(G["base"], color=GREY, lw=0.8, ls="--")
ax.text(len(seg) - 4, G["base"] - 5, f"25 Nov settlement ${G['base']:,.0f}", fontsize=7.5, color=GREY, va="top", ha="right")
days_ = ("2026-11-27", "2026-11-30", "2026-12-01", "2026-12-02")


def at_bar(d, hhmm):
    return min(int(seg.index.searchsorted(pd.Timestamp(f"{d} {hhmm}"))), len(seg) - 1)


for d in days_:
    ax.axvline(at_bar(d, "00:00"), color="#e3e3df", lw=0.9)
    ax.scatter([at_bar(d, "12:55" if d == "2026-11-27" else "13:30")], [DY[d]["GC=F"]], color=NS.BLUE, s=16, zorder=5)
ka = at_bar("2026-12-02", "08:15")
ax.axvline(ka, color=RUST, lw=0.9, ls=":")
ax.text(ka - 4, G["base"] + 8, "ADP jobs\n8:15 Wed", fontsize=7.5, color=RUST, va="bottom", ha="right")
ax.set_xticks([at_bar(d, "09:30") for d in days_])
ax.set_xticklabels(["Fri 27", "Mon 30", "Tue 1", "Wed 2"])
ax.set_xlim(0, len(seg) - 1)
ax.set_ylim(G["base"] - 30, None)
ax.yaxis.set_major_formatter(fmt_usd)
c_cotw = save(fig, "cotw")

# Fed: gold and yields
fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.2, 3.4), sharex=True, gridspec_kw={"height_ratios": [1.2, 1]})
gs = gold.loc["2026-09-01":]
a1.plot(gs.index, gs.values, color=NS.GOLD, lw=1.4)
a1.set_ylabel("Gold, $/oz", fontsize=8)
a1.axvline(BASE, color=RUST, lw=0.8, ls=":")
a2.axvline(BASE, color=RUST, lw=0.8, ls=":")
a1.yaxis.set_major_formatter(fmt_usd)
rs, d2 = real10.loc["2026-09-01":], fred["DGS2"].dropna().loc["2026-09-01":]
a2.plot(rs.index, rs.values, color=NS.BLUE, lw=1.4, label="10-yr TIPS yield")
a2.plot(d2.index, d2.values, color=GREY, lw=1.2, label="2-yr Treasury yield (both to 1 Dec)")
a2.set_ylabel("%", fontsize=8)
a2.legend(loc="center left", ncol=2, fontsize=7.5)
a2.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
c_fed = save(fig, "fed")

# performance bars
BT = [("Gold", "GC=F"), ("Silver", "SI=F"), ("GDX", "GDX"), ("GDXJ", "GDXJ"), ("S&P 500", "^GSPC"), ("Nasdaq-100", "^NDX"),
      ("Dollar", "DX-Y.NYB"), ("Copper", "HG=F"), ("Brent", "BZ=F"), ("Bitcoin", "BTC-USD")]
PR = {r["ticker"]: r for r in PERF}
fig, ax = plt.subplots(figsize=(9.6, 2.2))
vals = [PR[t]["wtd"] * 100 for _, t in BT]
ax.bar(range(len(BT)), vals, color=[NS.GOLD if t == "GC=F" else NS.BLUE for _, t in BT], width=0.6)
for i_, v in enumerate(vals):
    ax.text(i_, v + (0.3 if v >= 0 else -0.3), f"{v:+.1f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8, color=NS.INK)
ax.set_xticks(range(len(BT)))
ax.set_xticklabels([n for n, _ in BT], fontsize=8.5)
ax.axhline(0, color="#c3c2b7", lw=0.8)
ax.set_ylim(min(vals) - 1.6, max(vals) + 1.6)
ax.set_ylabel("%", fontsize=8)
c_bars = save(fig, "bars")

# driver model: this week (gold at 16:00), market factors only, unexplained first
cn = AN["contrib"]
parts = [("Unexplained", AN["residual"], "#b5b3ad"), ("Rates and\ninflation", cn["d_real"] + cn["d_be"], "#2a78d6"),
         ("Dollar", cn["r_dxy"], "#eb6834"), ("Stress\n(VIX)", cn["d_vix"], "#1baf7a"), ("US stocks", cn["r_spx"], "#eda100"),
         ("Oil", cn["r_oil"], "#6250d6")]
fig, ax = plt.subplots(figsize=(6.0, 2.8))
cum = 0.0
for i_, (lab, v, col) in enumerate(parts):
    v *= 100
    ax.bar(i_, v, bottom=cum if v >= 0 else cum + v, color=col, width=0.62)
    ax.text(i_, cum + v + (0.06 if v >= 0 else -0.06), f"{v:+.2f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8)
    cum += v
ax.bar(len(parts), AN["r_gold16"] * 100, color=NS.INK, width=0.62)
ax.text(len(parts), AN["r_gold16"] * 100 + 0.06, f"{AN['r_gold16'] * 100:+.2f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
ax.axhline(0, color="#c3c2b7", lw=0.8)
ax.set_xticks(range(len(parts) + 1))
ax.set_xticklabels([p[0] for p in parts] + ["Gold,\n27 Nov-2 Dec"], fontsize=8)
ax.set_ylabel("log points", fontsize=8)
c_attr = save(fig, "attr")

# cycles: drawdown paths (monthly averages)
fig, ax = plt.subplots(figsize=(5.9, 3.1))
labs = []
for k, v in CY["paths"].items():
    v = np.asarray(v[:49]) * 100
    ax.plot(range(len(v)), v, color="#b5b3ad", lw=1.0)
    labs.append([float(np.clip(v[-1], -58, 38)), len(v) - 1, k[:7]])
labs.sort()
for j in range(1, len(labs)):
    labs[j][0] = max(labs[j][0], labs[j - 1][0] + 4)
for yv, xv, k in labs:
    ax.text(xv, yv, f" {k}", fontsize=7, color=NS.MUTED, va="center")
v26 = np.asarray(CY["path26"]) * 100
ax.plot(range(len(v26)), v26, color=NS.GOLD, lw=2.6, label="2026 (to November, full month)")
ax.axvline(9, color=RUST, lw=0.8, ls=":")
ax.text(9, 0.98, " month 9", transform=ax.get_xaxis_transform(), color=RUST, fontsize=7.5, va="top")
ax.axhline(0, color="#c3c2b7", lw=0.8)
ax.set_xlabel("Months after the peak month", fontsize=8)
ax.set_ylabel("% from the peak month's average", fontsize=8)
ax.set_xlim(0, 55)
ax.set_ylim(-60, 40)
ax.legend(loc="lower left", fontsize=7.5)
c_cyc = save(fig, "cycles")

# ETF weekly flows, the partial week hatched
wkf = pd.DataFrame({"GLD": pd.Series(FL["GLD"]["weekly"]), "GLDM": pd.Series(FL["GLDM"]["weekly"])}) / 1e9
wkf.index = pd.to_datetime(wkf.index)
wkf = wkf.iloc[-13:]
fig, ax = plt.subplots(figsize=(6.0, 2.5))
xx = np.arange(len(wkf))
for i_ in xx:
    part = i_ == len(wkf) - 1
    ax.bar(i_ - 0.2, wkf["GLD"].iloc[i_], width=0.4, color=NS.BLUE, alpha=0.45 if part else 1, hatch="///" if part else None,
           edgecolor=NS.BLUE, label="GLD" if i_ == 0 else None)
    ax.bar(i_ + 0.2, wkf["GLDM"].iloc[i_], width=0.4, color=NS.GOLD, alpha=0.45 if part else 1, hatch="///" if part else None,
           edgecolor=NS.GOLD, label="GLDM" if i_ == 0 else None)
ax.axhline(0, color="#c3c2b7", lw=0.8)
ax.set_xticks(xx)
ax.set_xticklabels([d.strftime("%d/%m") for d in wkf.index[:-1]] + ["30 Nov-\n2 Dec"], fontsize=7)
ax.set_ylabel("US$ bn", fontsize=8)
ax.legend(loc="lower left", ncol=2, fontsize=7.5)
c_etf = save(fig, "etf")
big_wk = wkf["GLD"].idxmin()

# miners vs gold vs stocks, all at 16:00 ET, Mon 16 Nov = 100
d16 = sorted(G16)
ix = pd.DataFrame({"Gold (stock close)": [G16[d] for d in d16], "GDX": daily.loc[d16, "GDX"].values,
                   "GDXJ": daily.loc[d16, "GDXJ"].values, "S&P 500": daily.loc[d16, "^GSPC"].values}, index=d16)
ix = ix / ix.iloc[0] * 100
fig, ax = plt.subplots(figsize=(6.0, 2.5))
for col, cc, lw in (("Gold (stock close)", NS.GOLD, 2.0), ("GDX", NS.BLUE, 1.4), ("GDXJ", "#6250d6", 1.4), ("S&P 500", GREY, 1.4)):
    ax.plot(ix.index, ix[col], color=cc, lw=lw, marker="o", ms=2.5, label=col)
ax.axhline(100, color="#c3c2b7", lw=0.8)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
ax.set_ylabel("16 Nov = 100", fontsize=8)
ax.legend(loc="lower right", ncol=2, fontsize=7.5)
c_min = save(fig, "miners")

# ------------------------------------------------------------------ derived text values
def chg(a_, b_, t_):
    return b_[t_] / a_[t_] - 1


d_fr, d_mo, d_tu, d_we = chg(W0, FR, "GC=F"), chg(FR, MO, "GC=F"), chg(MO, TU, "GC=F"), chg(TU, WD, "GC=F")
rr_chg = (TU["real10"] - W0["real10"]) * 100
d2_chg = (TU["dgs2"] - W0["dgs2"]) * 100
y10_chg = (WD["^TNX"] - W0["^TNX"]) * 100
y10_tu, y10_we = (TU["^TNX"] - MO["^TNX"]) * 100, (WD["^TNX"] - TU["^TNX"]) * 100
x2, x4 = ODDS["x2"], ODDS["x4"]
NEWM = [m for m in MATCH if pd.Timestamp(m["date"]) > BASE]


def same(ms):
    return sum((m["gold_chg"] > 0) == (m["spx_chg"] > 0) for m in ms)


same_dir, same_new = same(MATCH), same(NEWM)
LV, R27, IN = NV["live"], NV["recon27"], W_["intraday"]
GRP = COT["groups"]
p26 = CYC["2026-02"]
STAR = "★" if NS.fonts_available() else "*"


def stars(n):
    return STAR * n


# ------------------------------------------------------------------ pages
OUT = Path(os.environ.get("DESK_NOTE_OUT", OUTDIR / "nova_gold_weekly_2026-12-02.pdf"))
dk = NS.Deck(OUT, "Nova Gold Weekly, 2 December 2026", "Nova Gold Weekly  |  2 December 2026",
             "Nova Gold Weekly  |  Internal: Nova Capital analysts and board  |  Data to the Wednesday 2 Dec close unless stated")
if not NS.has_glyph("NV-R", STAR):
    STAR = "*"

# 1 cover and what you need to know
dk.new_page("", "Chart: COMEX February futures, 5-minute bars, New York time; dots mark settlements (27 Nov was a half day). All gold prices are February settlements unless stated; the December contract settled at $3,651.9 on 2 Dec.")
dk.cv.setFillColor(NS.C(NS.TEAL))
dk.cv.roundRect(20, 420, 920, 104, 14, stroke=0, fill=1)
dk.string(40, 500, "NOVA CAPITAL", font="NV-H", size=12, color=NS.KEYTITLE)
dk.string(920, 500, "Internal: Nova Capital analysts and board", size=8.5, color=NS.MINT, align="right")
dk.string(40, 466, "Nova Gold Weekly", font="NV-L", size=30, color=NS.MINT)
dk.string(40, 446, "Edition 2 December 2026: from the 25 Nov close to the 2 Dec close", size=11, color=NS.WHITE)
dk.string(40, 428, "Gold rebounds 3% even as yields and the dollar climb", font="NV-H", size=12.5, color=NS.KEYTITLE)
dk.card(36, 412, 440, 290)
dk.heading(48, 394, 416, "What you need to know")
dk.bullets(48, 380, 416, [
    f"<b>Price:</b> gold settled at <b>{usd(G['close'])}</b> on Wednesday, {pc(G['wtd'])} since 25 Nov. Most of it came on Friday 27 Nov "
    f"({pc(d_fr)}); then {pc(d_mo)}, {pc(d_tu)} and {pc(d_we)}. It is {pc(G['ytd'], 0)} this year (front month, rolls not removed).",
    f"<b>It rose against the usual headwinds:</b> the 10-yr yield gained {y10_chg:.0f} bp to {WD['^TNX']:.2f}% and the dollar index "
    f"closed at {NV['dxy']['close']:.1f}, its highest since {pd.Timestamp(NV['dxy']['highest_since']):%B %Y}.",
    f"<b>The link with stocks loosened:</b> gold and the S&amp;P 500 moved the same way on {same_new} of the last {len(NEWM)} days, "
    f"against {same_dir - same_new} of the {len(MATCH) - len(NEWM)} days before. On Wednesday stocks were almost flat ({pc(WD['^GSPC'] / TU['^GSPC'] - 1, 2)}).",
    f"<b>Fed:</b> a hike on 9 Dec is fully priced (25 bp about 91%, 50 bp about 9%). Weak ADP jobs (76,000) got the credit for Wednesday's rise, but "
    f"${IN['adp_before']:.0f} of the ${IN['adp_before'] + IN['adp_after']:.0f} gain came before the number. Payrolls follow on Friday.",
    f"<b>Flows:</b> GLD lost ${abs(FL['GLD']['prev']) / 1e6:,.0f}m in the week to 27 Nov, then took in ${FL['GLD']['this_week'] / 1e6:,.0f}m from "
    f"Monday to Wednesday. Hedge funds cut only {abs(GRP['Managed money']['chg_t']):.0f} t net between 17 and 24 Nov.",
    "<b>After the close:</b> on Thursday 3 Dec (not settled) February gold traded at about $3,766 at 12:06 New York. No figure in this report uses it.",
], size=10.2)
y = dk.chart(c_cotw, 492, 412, 432, "A jump on Friday, two softer days, a rebound that began before the jobs data",
             "COMEX February futures, 5-minute bars, New York time, 25 Nov 13:30 to 2 Dec 17:00", FIGTXT[c_cotw])

# 2 desk view
dk.new_page("Desk view", "Model: GARCH(1,1) with Student-t shocks on daily COMEX settlements, zero drift. Day odds: the 20 Nov fit, its variance carried through the settlements to 2 Dec without re-estimation, 20,000 paths, seed 42. Stock comparison: gold at the stock close (16:00, on 27 Nov 13:00).", "Core")
dk.blue_block(36, 448, 452, 214, "THE DESK VIEW, AT WEDNESDAY'S CLOSE", [
    "<b>Direction: no call.</b> No drift rule, positioning or flow signal, or pull toward value passed our pre-registered tests.",
    f"<b>Options price less risk; our model does not yet.</b> GVZ fell from {VOL['gvz_base']:.0f} to {VOL['gvz']:.0f}, the model rose to {SH['vol_next'] * 100:.0f}%. A typical day is "
    f"{ODDS['daily_sigma'] * 100:.1f}%. The chance of at least one move above 2% in the {ODDS['days']} trading days to 9 Dec is "
    f"{x2['at_least_once'] * 100:.0f}%; above 4%: {x4['at_least_once'] * 100:.0f}%.",
    f"<b>The stock link loosened.</b> Since 25 Nov gold and stocks moved together on {same_new} of {len(NEWM)} days. Four days are too "
    "few to call a new regime.",
    f"<b>Mostly unexplained.</b> Yields, dollar, stocks, VIX and oil explain {lp(AL['r_gold'] - AL['residual'])} of the "
    f"{lp(AL['r_gold'])} log points in the week to 27 Nov. Since then they point to {lp(AN['r_gold16'] - AN['residual'])}, while gold "
    f"did {lp(AN['r_gold16'])}.",
], size=10.6)
dk.card(36, 222, 452, 70, border=NS.GOLD)
dk.string(48, 204, "What this means for Nova", font="NV-H", size=10.5, color=NS.BLUE)
dk.bullets(48, 196, 428, [
    f"A gold holder should plan for a 1-week range of about {usd(SH['q']['5']['5'])} to {usd(SH['q']['5']['95'])} "
    f"({(SH['q']['5']['5'] / G['close'] - 1) * 100:+.0f}% to {(SH['q']['5']['95'] / G['close'] - 1) * 100:+.0f}%, 90% of outcomes), with payrolls "
    "inside it. The Fed decision (9 Dec, 14:00) falls just after the range's last settlement (13:30) and adds to it."], bullet=False, size=9.4)
dk.card(504, 448, 420, 164)
dk.heading(516, 430, 396, "What we watch")
dk.bullets(516, 416, 396, [
    "<b>Payrolls, Fri 4 Dec</b> (consensus about 90,000): a second test of Wednesday's reaction to weak jobs.",
    "<b>FOMC, 8 to 9 Dec:</b> a hike that signals the end of tightening would ease the pressure from real yields.",
    "<b>Days with gold up and stocks down:</b> the haven pattern. Two in our window (25 Nov and, barely, 2 Dec).",
    f"<b>Odds of a close within a week (refit):</b> below $3,550 {SH['touch_1w']['3550.0'] * 100:.0f}%, below {usd(SH['feb_low'])} (the February low of "
    f"25 Nov) {SH['touch_1w']['low'] * 100:.0f}%, above $3,800 {SH['touch_1w']['3800.0'] * 100:.0f}%.",
], size=9.6)
dk.heading(504, 256, 420, "The model, then and now", size=10.5)
y = dk.table([["Desk model", "20 Nov (logged)", "2 Dec (shadow refit)"],
              ["Next-day volatility, annualised", f"{SH['vol_next_20nov'] * 100:.1f}%", f"{SH['vol_next'] * 100:.1f}%"],
              ["Tail thickness (t degrees of freedom)", f"{SH['nu_20nov']:.2f}", f"{SH['nu']:.2f}"],
              ["1-week 90% range", f"{usd(SH['q20']['5'][0])} to {usd(SH['q20']['5'][1])} (Dec)", f"{usd(SH['q']['5']['5'])} to {usd(SH['q']['5']['95'])} (Feb)"]],
             504, 242, [160, 130, 130], size=8.2, basis="settlement")
dk.bullets(504, y - 10, 420, [
    "The refit is for information and is not logged. The next live forecast is made on the Friday 4 Dec close.",
    f"It uses returns without the 30 Nov contract switch. With the switch left in, as the weekly command would see it, volatility "
    f"is {SH['vol_next_rawfit'] * 100:.1f}% instead of {SH['vol_next'] * 100:.1f}%."], size=8.4)

# 3 narratives
dk.new_page("The narratives, against our data", "What is said: dated sources. What our data says: desk model and tests pre-registered on 21 Nov (H1 to H3, commit 0a7239c) and 23 Nov (H4 to H6, commit 59b21e2). CFTC: week from 17 to 24 Nov, futures only. Driver figures in log points.", "Core")
dk.heading(36, 446, 888, "Bear case")
bear = [["Narrative", "What is said", "What our data says", "Verdict"],
        ["<b>The Fed stays hawkish</b>",
         "25 bp on 9 Dec priced at 96.4% (Kitco, 30 Nov); then about 91%, with 50 bp at 9% (press, 2 Dec). Job openings 7.74m against 7.43m "
         "expected (TheStreet, 1 Dec); ISM manufacturing 55.4 (ISM, 1 Dec).",
         f"The 2-yr yield rose {d2_chg:.0f} bp and the TIPS yield {rr_chg:.0f} bp from 25 Nov to 1 Dec, yet gold rose. Since 2022 its link to "
         f"real yields is about half what it was (H1: slope {DRV['h1']['beta_before']:.3f} to {DRV['h1']['beta_after']:.3f}).",
         "True, and gold rose anyway."],
        ["<b>The dollar is too strong</b>",
         "The dollar climbed toward a 20-month high (Nation, 1 Dec) and pressured gold on Monday (Kitco, investingLive, 30 Nov).",
         f"DXY closed at {NV['dxy']['close']:.2f}, the highest since {pd.Timestamp(NV['dxy']['highest_since']):%d %b %Y}. In the model it added "
         f"{lp(AN['contrib']['r_dxy'])} log points to gold from 27 Nov to 2 Dec.",
         "A drag, outweighed this week."],
        ["<b>Forced selling</b>",
         "Reduced liquidation pressure helped gold on Friday (Kitco, 27 Nov).",
         f"Net, from Tuesday 17 to Tuesday 24 Nov (the 23 Nov bounce is in between), hedge funds cut {abs(GRP['Managed money']['chg_t']):.0f} t. Other large traders sold "
         f"{abs(GRP['Other large traders']['chg_t']):.0f} t, small traders {abs(GRP['Small traders']['chg_t']):.0f} t; bank dealers bought back "
         f"{GRP['Swap dealers (banks)']['chg_t']:.0f} t. Open interest fell {abs(COT['oi_chg']) * 100:.0f}%, probably in part because December was expiring.",
         "Weaker: hedge funds cut little, net."],
        ["<b>ETF investors are leaving</b>",
         f"GLD lost ${abs(FL['GLD']['prev']) / 1e6:,.0f}m in the week to 27 Nov (State Street data).",
         f"It took in ${FL['GLD']['this_week'] / 1e6:,.0f}m from Monday to Wednesday, but Tuesday and Wednesday were outflows. "
         "Flows follow the price (H2 confirmed, H3 failed).",
         "On pause, not reversed."],
        ["<b>Oil and Hormuz feed inflation</b>",
         "17 tankers hit in the strait in November up to the 26th (Kitco, 30 Nov); shipping attacks offset signs of better supply (press, 1 Dec).",
         f"WTI rose {ap(G['wti_1dec'])} on 1 Dec, when the 10-yr yield rose {y10_tu:.0f} bp and gold fell "
         f"{ap(d_tu)}. Oil's direct part in the model is small ({lp(AN['contrib']['r_oil'])}).",
         "Plausible, through yields."]]
y = dk.table(bear, 36, 438, [110, 290, 340, 148], size=8.4, basis="none")
dk.heading(36, y - 24, 888, "Bull case")
bull = [["Narrative", "What is said", "What our data says", "Verdict"],
        ["<b>Weak jobs slow the Fed</b>",
         "ADP reported 76,000 private jobs in November, below the 80,000 in a Bloomberg survey; gold rebounded (FXStreet, 2 Dec).",
         f"Of Wednesday's ${IN['adp_before'] + IN['adp_after']:.0f} gain, ${IN['adp_before']:.0f} came before the 8:15 release. The 10-yr yield rose {y10_we:.0f} bp "
         "that day, so the 10-yr did not price an easier Fed (the 2-yr for that day is not out yet). A hike stays fully priced.",
         "Only part of it; payrolls on 4 Dec test it."],
        ["<b>Central banks keep buying</b>",
         "Net 40 t in October, the seventh month in a row: China 26 t, Poland 17 t; Russia sold 9 t, Kazakhstan 6 t, Turkey 2 t (World Gold "
         "Council, 3 Dec, after our close).",
         "Monthly data with a lag; it cannot enter a weekly model. Net buyers in every month since April, while the price fell.",
         "Real, but slow."],
        ["<b>Stocks recover, gold follows</b>",
         "A technology-led equity rally, better risk appetite and Chinese physical demand (Kitco, 27 Nov).",
         f"It fits Friday (gold {pc(NEWM[0]['gold_chg'])}, S&amp;P 500 {pc(NEWM[0]['spx_chg'])}, at the stock close), but not Monday and Tuesday, when "
         "stocks rose and gold fell. We have no data on Chinese demand.",
         "One day only."],
        ["<b>Oversold: a bounce is due</b>",
         f"Gold had hit a 14-month low earlier in the week (Kitco, 27 Nov). Our 14-day RSI is now {TECH['rsi14']:.0f}.",
         f"Our spring tests found no pull back toward value after big stretches (H4 to H6 failed; H5 p = {SPR['h5'][0]['p_one_sided']:.3f}, the bar "
         "was 0.025). One bounce does not change that.",
         "It bounced; not a tested signal."]]
dk.table(bull, 36, y - 32, [110, 290, 340, 148], size=8.4, basis="none")

# 4 Fed and macro
dk.new_page("The Fed and the data", "ISM; BLS JOLTS release and TheStreet (consensus); ADP via FXStreet and Yahoo Finance (Bloomberg survey); ISM services via Kitco (one source). FedWatch: CME, relayed by Kitco and press. Yields: FRED (2-yr and TIPS to 1 Dec), Yahoo (10-yr to 2 Dec).", "Core")
dk.card(36, 448, 470, 300)
dk.heading(48, 430, 446, "US data since 25 Nov")
eco = [["Date", "What", "Prior", "Consensus", "Actual"],
       ["Tue 1", "ISM manufacturing (Nov)", "55.5", "55.0", "55.4"],
       ["Tue 1", "ISM manufacturing: prices paid", "–", "–", "70.2"],
       ["Tue 1", "ISM manufacturing: employment", "–", "–", "54.2"],
       ["Tue 1", "Job openings, JOLTS (Oct)", "7.52m", "7.43m", "7.74m"],
       ["Wed 2", "ADP private jobs (Nov)", "–", "80k", "76k"],
       ["Thu 3", "ISM services (Nov), after our close", "54.5", "54.5", "55.8"],
       ["Fri 4", "Payrolls (Nov)", "165k", "about 90k", "due"]]
y = dk.table(eco, 48, 418, [46, 196, 70, 64, 50], size=9)
dk.bullets(48, y - 10, 446, [
    "<b>Mixed labour signals:</b> job openings beat expectations and layoffs fell, but ADP hiring was soft.",
    "<b>Strong activity, sticky prices:</b> manufacturing is growing and its price index is at 70.",
    "<b>For the Fed:</b> the range is 3.75 to 4.00%. A hike on 9 Dec is fully priced: 25 bp about 91% and 50 bp about 9% (2 Dec). On 30 Nov Kitco "
    "quoted 96% for 25 bp. If both are right, odds moved to a bigger hike, not to an easier Fed; different sources, so we do not conclude.",
    f"<b>Real yield:</b> the 10-yr TIPS yield went from {W0['real10']:.2f}% to {TU['real10']:.2f}% (1 Dec, the latest published).",
], size=9.6)
y = dk.chart(c_fed, 522, 448, 402, "Yields jumped after 25 Nov (dotted line) and gold still rose",
             "COMEX gold (settlement, February terms, $/oz); 10-yr TIPS yield and 2-yr Treasury yield, %", FIGTXT[c_fed])
dk.bullets(522, y - 6, 402, [
    f"From 25 Nov to 1 Dec the 2-yr yield rose {d2_chg:.0f} bp to {TU['dgs2']:.2f}% and the TIPS yield {rr_chg:.0f} bp. Gold gained "
    f"{ap(TU['GC=F'] / W0['GC=F'] - 1)} over the same days.",
    "Gold rising with real yields is the reverse of the textbook link; it fits the weaker link since 2022 (H1)."], size=9.4)

# 5 week in review and week ahead
dk.new_page("What happened, and the week ahead", "Closes: Yahoo Finance; gold: COMEX February settlements (December settled at 3,535.8, 3,639.6, 3,637.7, 3,600.4, 3,651.9). Stock-close table: 5-minute futures, the bar ending at 16:00 (27 Nov: 13:00). News: Kitco, investingLive, Nation, FXStreet, TheStreet, BNN Bloomberg, Yahoo Finance.", "Core")
rows = [["Settlements and closes", "Wed 25", "Fri 27", "Mon 30", "Tue 1", "Wed 2", "Change"]]
SPEC = [("Gold, COMEX Feb", "GC=F", "${:,.1f}", "pct"), ("Silver", "SI=F", "{:.2f}", "pct"), ("S&P 500", "^GSPC", "{:,.0f}", "pct"),
        ("Dollar index", "DX-Y.NYB", "{:.2f}", "pct"), ("US 10-yr yield", "^TNX", "{:.2f}%", "bp"),
        ("10-yr TIPS yield", "real10", "{:.2f}%", "bp"), ("VIX", "^VIX", "{:.1f}", "pct")]
for name, t, f_, u in SPEC:
    vv = [d[t] for d in (W0, FR, MO, TU, WD)]
    ok = [v for v in vv if v is not None]
    rows.append([name] + [f_.format(v) if v is not None else "–" for v in vv] + [pc(ok[-1] / ok[0] - 1) if u == "pct" else bp((ok[-1] - ok[0]) * 100)])
y = dk.table(rows, 36, 448, [112, 60, 60, 60, 60, 60, 52], size=8.2, basis="settlement")
dk.bullets(36, y - 8, 456, [
    f"<b>Fri 27 (half day):</b> gold {pc(d_fr)}, silver {pc(chg(W0, FR, 'SI=F'))}, S&amp;P 500 {pc(chg(W0, FR, '^GSPC'))}: a technology-led rally, "
    "Chinese physical demand and less liquidation (Kitco).",
    f"<b>Mon 30:</b> gold {pc(d_mo)}. It traded above $3,700 overnight and faded as the dollar and yields rose (Kitco, investingLive). November "
    f"ended {pc(G['nov_chg'])} on the December contract, the third monthly loss in a row (24/7 Wall St, Oilprice).",
    f"<b>Tue 1:</b> gold {pc(d_tu)} as the 10-yr yield jumped {y10_tu:.0f} bp to {TU['^TNX']:.2f}%. Job openings beat and WTI "
    f"rose {ap(G['wti_1dec'])} with tanker attacks in the news. Linking these to gold is our reading; we found no press report on the settlement.",
    f"<b>Wed 2:</b> gold {pc(d_we)}. The press credits soft ADP jobs (FXStreet, Yahoo Finance), but ${IN['adp_before']:.0f} of the "
    f"${IN['adp_before'] + IN['adp_after']:.0f} gain came before the 8:15 release. S&amp;P 500 flat; Nvidia fell about 3% before an appearance in "
    "Congress about chip exports (BNN Bloomberg, Yahoo Finance).",
], size=9.2)
rows = [["At the stock close", "Gold", "S&P 500", "Same way?"]]
for m in MATCH[-8:]:
    rows.append([f"{pd.Timestamp(m['date']):%a %d %b}", pc(m["gold_chg"]), pc(m["spx_chg"], 2) if abs(m["spx_chg"]) < 0.001 else pc(m["spx_chg"]),
                 "yes" if (m["gold_chg"] > 0) == (m["spx_chg"] > 0) else ("no: gold up, stocks down" if m["gold_up_stocks_down"] else "no: gold down, stocks up")])
y2 = dk.table(rows, 508, 448, [106, 76, 76, 158], size=8.8, basis="16:00")
cal = [["Date", "What", "Why it matters"],
       ["Thu 3 Dec", "Nvidia in Congress; ISM services", "AI mood; growth"],
       ["Fri 4 Dec", "Payrolls (Nov): about 90k expected", "Last big print before the Fed"],
       ["Fri 4 Dec", "Weekly forecast on Friday's close", "First live forecast since 20 Nov"],
       ["Fri 4 Dec", "CFTC report for 1 Dec", "Who bought the rebound"],
       ["8-9 Dec", "FOMC: a hike is fully priced", "Projections for 2027"]]
dk.table(cal, 508, y2 - 14, [60, 190, 166], size=8.8)

# 6 ranges and scorecard
dk.new_page("Ranges and the scorecard", "Day percentiles: 20,000 paths rebuilt from the stored 20 Nov fit. From 30 Nov, February prices are converted to December at 3,639.6 / 3,668.5 (27 Nov settlements; within 0.1% of December's own). Chances of misses are indicative: pairs overlap.", "Core")
dk.card(36, 448, 452, 200)
dk.heading(48, 430, 428, "The 20 Nov forecast, day by day (December contract)")
rows = [["Day", "Settlement", "90% range", "Percentile", "Status"]]
for k_, p_ in P20.items():
    d_ = pd.Timestamp(k_)
    st_ = {1: "scored, logged late", 5: "scored, in time"}.get(p_["day"], "information")
    rows.append([f"{d_:%a} {d_.day} {d_:%b}", usd(p_["close"]), f"{usd(p_['q5'])} to {usd(p_['q95'])}", f"{p_['pit'] * 100:.0f}", st_])
y = dk.table(rows, 48, 418, [72, 70, 120, 60, 106], size=8.2, basis="settlement")
dk.bullets(48, y - 8, 428, ["After the Monday miss every settlement stayed inside the range. The 1-week outcome landed at the "
                            f"{nth(P20['2026-11-30']['pit'])} percentile."], size=8.6)
dk.heading(36, 222, 452, "Live record: 90% ranges", size=10.5)
L1, L2, O1, O2 = LV["in_time"], LV["all"], LV["at_25nov_in_time"], LV["at_25nov_all"]


def rowl(lab, z_):
    return [lab, str(z_["n"]), str(z_["misses"]), f"{z_['p_at_least'] * 100:.0f}%"]


y = dk.table([["How we count", "Scored", "Misses", "Chance of that many or more"],
              rowl("Logged before the outcome", L1), rowl("All, with the late 20 Nov 1-day pair", L2),
              rowl("At 25 Nov: logged before the outcome", O1), rowl("At 25 Nov: all (as published)", O2)],
             36, 208, [206, 60, 60, 126], size=8.2)
r_ = {(x_["origin"], x_["h"]): x_ for x_ in LV["rows"]}
dk.bullets(36, y - 8, 452, [
    f"New since 25 Nov, all inside: 30 Oct 1 month ({nth(r_[('2026-10-30', 21)]['pit'])} percentile), 13 Nov 2 weeks "
    f"({nth(r_[('2026-11-13', 10)]['pit'])}), 20 Nov 1 week ({nth(r_[('2026-11-20', 5)]['pit'])}).",
    "Leaving out the late pair makes the record look better, and we made that rule after we knew the result. So we show both. The "
    "chance assumes the model is right; nine overlapping scores say little either way."], size=8.3)
dk.card(504, 448, 420, 200, border=NS.GOLD)
dk.heading(516, 430, 396, "Corrections to earlier editions")
dk.bullets(516, 416, 396, [
    "<b>Contract switch:</b> Yahoo's daily gold moved to February on <b>30 Nov</b>, not 26 Nov. We had confirmed 26 Nov on a provisional "
    "price. Friday's gain was 2.9% with no switch in it. No published score changes.",
    "<b>Late log:</b> the 20 Nov forecast was logged at 16:31 New York on Mon 23 Nov, after that day's 13:30 settlement. Its inputs stop at "
    "20 Nov, but its 1-day score is not a true forecast; our claim that each forecast is logged first was wrong for it. The 30 Oct and "
    "13 Nov forecasts were logged around 09:05 on Monday, about 15 hours after trading reopened.",
    "<b>Missing log:</b> no forecast was logged for 27 Nov, although we said it would be. The cloud job could not reach Yahoo. The table "
    "below is rebuilt afterwards and is <b>not in the live record</b>.",
], size=9.1)
dk.heading(504, 226, 420, "27 Nov, reconstructed (not live, December contract)", size=10.5)
rows = [["Day", "Settlement", "90% range", "Percentile"]]
for k_, p_ in R27["days"].items():
    d_ = pd.Timestamp(k_)
    rows.append([f"{d_:%a} {d_.day} {d_:%b}", usd(p_["close"]), f"{usd(p_['q5'])} to {usd(p_['q95'])}", f"{p_['pit'] * 100:.0f}"])
y = dk.table(rows, 504, 214, [100, 90, 150, 80], size=8.2, basis="settlement")
dk.heading(504, y - 22, 420, "Shadow refit at Wednesday's close (February)", size=10.5)
rows = [["Horizon", "5%", "25%", "Median", "75%", "95%"]]
for h, lab in (("1", "1 day"), ("5", "1 week"), ("21", "1 month")):
    qq = SH["q"][h]
    rows.append([lab] + [usd(qq[q]) for q in ("5", "25", "50", "75", "95")])
dk.table(rows, 504, y - 34, [70, 70, 70, 70, 70, 70], size=8.2, basis="settlement")

# 7 performance
dk.new_page("Market performance", "Since 25 Nov and one month (21 trading days): this week's switches in gold, Brent and copper removed. Year to date: front month, rolls not removed. z-score: against 52 weekly moves, scaled to four US days.", "Core")
UNITS = {"GC=F": "$/oz", "SI=F": "$/oz", "GDX": "$ per share", "GDXJ": "$ per share", "HG=F": "$/lb", "BZ=F": "$/bbl",
         "DX-Y.NYB": "index", "^GSPC": "index", "^NDX": "index", "^STOXX50E": "index", "^N225": "index", "EEM": "$ per share",
         "BTC-USD": "$", "^TNX": "%", "real10": "%", "DGS2": "%"}
rows = [["Asset", "Unit", "2 Dec close", "Since 25 Nov", "z-score", "One month", "Year to date"]]
sty = []
for i_, r_ in enumerate(PERF, start=1):
    t = r_["ticker"]
    z = NV["z"][t]
    if r_.get("unit") == "bp":
        rows.append([r_["asset"] + (" (1 Dec)" if r_["asof"] == "2026-12-01" else ""), UNITS[t], f"{r_['close']:.2f}", bp(r_["wtd"]), f"{z:+.2f}", bp(r_["m1"]), bp(r_["ytd"])])
    else:
        cl = f"{r_['close']:,.0f}" if r_["close"] > 500 else f"{r_['close']:,.2f}"
        rows.append([r_["asset"], UNITS[t], cl, pc(r_["wtd"]), f"{z:+.2f}", pc(r_["m1"]), pc(r_["ytd"])])
    if abs(z) >= 2:
        sty.append(("BACKGROUND", (4, i_), (4, i_), NS.C("#f6ecd2")))
UNITS_OK = all(r[1] for r in rows[1:])
y = dk.table(rows, 36, 448, [190, 100, 110, 110, 90, 110, 110], size=8.4, styles=sty, basis="settlement")
dk.chart(c_bars, 36, y - 10, 888, "Silver and miners led; nearly everything rose except Bitcoin",
         "Change from Wed 25 Nov to Wed 2 Dec, % (closes; gold: settlement)", FIGTXT[c_bars], h=104)

# 8 driver model
dk.new_page("What moved gold: the driver model", "Betas: 156-week regressions on weekly changes in TIPS yield, breakeven, dollar, VIX, S&amp;P 500 and WTI, using only earlier weeks. 27 Nov to 2 Dec: gold at the stock close, TIPS yield to 1 Dec. WTI's 23 Nov switch (0.7%) is left in. The intercept is in 'unexplained'.", "Core")
y = dk.chart(c_attr, 36, 448, 452, "Market prices point to a small fall since Friday; gold rose instead",
             "Fri 27 Nov 13:00 to Wed 2 Dec 16:00, log points, market factors only", FIGTXT[c_attr])
rows = [["Log points", "Week to 27 Nov", "27 Nov to 2 Dec"]]
for lab, k in (("Rates and inflation", ("d_real", "d_be")), ("Dollar", ("r_dxy",)), ("Stress (VIX)", ("d_vix",)),
               ("US stocks", ("r_spx",)), ("Oil", ("r_oil",))):
    rows.append([lab, lp(sum(AL["contrib"][x_] for x_ in k)), lp(sum(AN["contrib"][x_] for x_ in k))])
rows += [["Unexplained", lp(AL["residual"]), lp(AN["residual"])], ["<b>Gold</b>", lp(AL["r_gold"]), lp(AN["r_gold16"])],
         ["GLD flow, % of assets (not a driver)", f"{AN['flow_last'] * 100:+.2f}", f"{AN['flow_contemporaneous'] * 100:+.2f}"]]
dk.table(rows, 504, 448, [210, 105, 105], size=9)
dk.bullets(504, 270, 420, [
    f"<b>Week to 27 Nov:</b> stocks added {lp(AL['contrib']['r_spx'])}, but the fall in the VIX took back {lp(AL['contrib']['d_vix'])}. "
    f"{lp(AL['residual'])} of {lp(AL['r_gold'])} stayed unexplained.",
    f"<b>Since 27 Nov:</b> the dollar ({lp(AN['contrib']['r_dxy'])}) and the falling VIX ({lp(AN['contrib']['d_vix'])}) pulled down. Gold still rose "
    f"{lp(AN['r_gold16'])} ({lp(AN['r_gold_settle'])} on settlements). Three days: no conclusion.",
    f"<b>How good is this model?</b> Out of sample it explains {NV['explained_oos'] * 100:.0f}% of weekly variance since 2009 and about "
    f"{NV['explained_2026'] * 100:.0f}% in 2026. Read the bars as a description, not as causes.",
    "<b>Why no flows or positioning:</b> both follow the price (H2), so as drivers they would bias the rest.",
], size=9.6)

# 9 cycles (appendix)
dk.new_page("Appendix: gold's past cycles", "Monthly averages (WGC/LBMA via datahub; Nov 2026: COMEX December contract). Bear markets: 20/20 rule from 1974. Trailing real rate: 10-yr Treasury minus 12-month CPI (Oct 2025 CPI interpolated, in no peak value). TIPS from 2003. December is not ranked.", "Appendix")
y = dk.chart(c_cyc, 36, 448, 430, "With November complete, 2026 is deeper at month 9 than all seven cycles",
             "% from the peak month's average, by months after the peak; monthly averages", FIGTXT[c_cyc])
rows = [["Peak", "Rise before (trough to peak)", "Fall to low", "Months to low", "Years to regain", "Trailing real rate", "TIPS 10-yr", "At month 9"]]
for r_ in NV["cycles"]["rows"]:
    is26 = r_["peak"] == "2026-02"
    rows.append([f"<b>{r_['peak']}</b>" if is26 else r_["peak"], f"{r_['rise'] * 100:+.0f}% (from {r_['from']})",
                 f"{r_['fall'] * 100:.0f}%" + (" so far" if is26 else ""), f"{r_['months_to_low']}" + (" so far" if is26 else ""),
                 f"{r_['years_to_regain']:.1f}" if r_["years_to_regain"] else "–", f"{r_['trailing_rr']:+.1f}%",
                 f"{r_['tips']:+.2f}%" if r_["tips"] is not None else "–", f"{r_['at9'] * 100:.1f}%" if r_["at9"] is not None else "–"])
y2 = dk.table(rows, 478, 448, [44, 92, 46, 40, 40, 50, 46, 44], size=7.2,
              styles=[("BACKGROUND", (0, len(rows) - 1), (-1, len(rows) - 1), NS.C("#f6ecd2"))])
f7 = NV["cycles"]["falls7"]
dk.bullets(36, min(y, y2) - 8, 888, [
    f"<b>2026 so far:</b> November averaged {usd(CY['nov_mtd'])} (LBMA-based source: {usd(NV['datahub_nov'])}), {CY['path26'][-1] * 100:.1f}% from the peak month. That is "
    f"below the seven independent cycles at month 9, narrowly below 1983 ({CYC['1983-02']['at9'] * 100:.1f}%) and 1974 ({CYC['1974-12']['at9'] * 100:.1f}%). The "
    f"second 1980 top was at {CYC['1980-09']['at9'] * 100:.0f}%. The first two days of December stand at {CY['dec_vs_peak'] * 100:.0f}% (December contract).",
    f"<b>Past falls:</b> 1980-01 and 1980-09 count as one cycle. Over the seven, falls ran from {max(f7) * 100:.0f}% to {min(f7) * 100:.0f}% (median "
    f"{NV['cycles']['median_fall7'] * 100:.0f}%) and took {min(NV['cycles']['months7'])} to {max(NV['cycles']['months7'])} months to the low. Seven cases cannot "
    "predict the eighth.",
    f"<b>Real rates:</b> on the trailing measure the peaks of 1974, 1980, 2008 and 2011 came with negative real rates and 2026 with "
    f"+{p26['trailing_rr']:.1f}%; on TIPS yields 2008 was +{CYC['2008-03']['tips']:.1f}%, 2011 {CYC['2011-09']['tips']:+.1f}%, 2026 +{p26['tips']:.1f}%. The daily record "
    "was 29 Jan 2026.",
], size=8.4)

# 10 flows (appendix)
dk.new_page("Appendix: ETF, equity and cash flows", "State Street NAV history to 2 Dec: flow = change in shares x NAV. Tonnes: ounces per share estimated as NAV / COMEX December at 10:00 ET (bar 9:55 to 10:00, median of 16 to 24 Nov). Week to 27: 23 to 27 Nov. Money funds: ICI, week to 24 Nov (latest in our snapshot).", "Appendix")
KD = ("2026-11-27", "2026-11-30", "2026-12-01", "2026-12-02")
rows = [["Fund", "Fri 27", "Mon 30", "Tue 1", "Wed 2", "Mon to Wed", "Week to 27", "YTD", "Tonnes (est.)"]]
for t in ("GLD", "GLDM"):
    f_ = FL[t]
    rows.append([t] + [f"{f_['days'].get(k, 0.0) / 1e6:+,.0f}".replace("+0", "0") for k in KD] + [f"{f_['this_week'] / 1e6:+,.0f}", f"{f_['prev'] / 1e6:+,.0f}".replace("+0", "0"),
                f"{f_['ytd'] / 1e9:+.1f}bn", f"{OZ[t]['tonnes']:,.0f} ({OZ[t]['tonnes'] - OZ[t]['tonnes_base']:+.1f})"])
y = dk.table(rows, 36, 448, [42, 42, 46, 44, 44, 60, 58, 48, 72], size=8)
y = dk.chart(c_etf, 36, y - 10, 456, "GLD outflows paused, but only Monday was an inflow",
             "Weekly flows, GLD and GLDM, US$ bn; the last bar covers 30 Nov to 2 Dec only (hatched)", FIGTXT[c_etf], h=150)
dk.bullets(36, y - 6, 456, [
    "SPY swung by $5.9bn out on Tuesday and $5.3bn in on Wednesday: read the sum, not the day.",
    "One data check fails: GLD's daily NAV change on 1 Dec is 0.52 points off futures at 10:00 (limit 0.50). The flows do not depend on it.",
    f"GLDM has taken in ${FL['GLDM']['ytd'] / 1e9:.1f}bn this year while GLD lost ${abs(FL['GLD']['ytd']) / 1e9:.1f}bn: part is probably a switch to the cheaper fund."], size=8.2)
rows = [["Fund", "What it holds", "Fri 27", "Mon to Wed", "Week to 27", "Year to date"]]
for t, what in (("SPY", "S&P 500"), ("XLK", "Technology"), ("XLP", "Consumer staples"), ("XLU", "Utilities"), ("BIL", "1-3 month T-bills")):
    f_ = FL[t]
    rows.append([t, what, f"{f_['days'].get('2026-11-27', 0.0) / 1e6:+,.0f}", f"{f_['this_week'] / 1e6:+,.0f}", f"{f_['prev'] / 1e6:+,.0f}", f"{f_['ytd'] / 1e9:+.1f}bn"])
y2 = dk.table(rows, 508, 448, [36, 98, 62, 70, 80, 70], size=8.4)
dk.string(508, y2 - 10, f"US$ millions. Money funds ${MMF['total_bn'] / 1000:.2f}tn on {pd.Timestamp(MMF['date']):%d %b}, {MMF['chg_bn']:+.1f}bn on the week.", size=7.8, color=NS.MUTED)
dk.chart(c_min, 508, y2 - 22, 416, "Miners rebounded ahead of gold",
         f"16 Nov = 100, at the stock close; since 25 Nov: GDX {pc(NV['miners16']['GDX'])}, gold {pc(NV['gold16_wtd'])}", FIGTXT[c_min], h=150)

# 11 positioning, volatility, physical market, technicals (appendix)
dk.new_page("Appendix: positioning, volatility, physical market, technicals", "CFTC futures only, 100 oz per contract; gold fell 7.8% from 17 to 24 Nov. GVZ: CBOE gold volatility. Levels in February terms (only the 30 Nov switch removed). Stars: 1 = this period's extreme, 2 = 3-month or 55-day, 3 = 12-month or 200-day.", "Appendix")
dk.heading(36, 446, 430, "COMEX positioning in the crash week (17 to 24 Nov), tonnes")
rows = [["Group", "Net", "Net change", "Longs", "Shorts"]]
for k_, g_ in GRP.items():
    rows.append([k_, f"{g_['net_t']:+,.0f}", f"{g_['chg_t']:+.0f}", f"{g_['long_chg_t']:+.0f}", f"{g_['short_chg_t']:+.0f}".replace("-0", "0") if abs(g_["short_chg_t"]) < 0.5 else f"{g_['short_chg_t']:+.0f}"])
y = dk.table(rows, 36, 434, [160, 70, 70, 65, 65], size=8.4)
dk.bullets(36, y - 8, 430, [
    f"Hedge funds (managed money) hold {COT['mm_t']:,.0f} t net long, {COT['share'] * 100:.0f}% of open interest, the {nth(COT['share_pct'])} percentile since "
    "2006. Net, from one Tuesday to the next, they cut little.",
    f"Open interest fell {abs(COT['oi_chg']) * 100:.1f}% to {COT['oi']:,.0f} contracts; part of that is probably December expiring.",
    f"Bank dealers closed {abs(GRP['Swap dealers (banks)']['short_chg_t']):.0f} t of shorts: they took the other side of the selling."], size=8.4)
dk.heading(36, 254, 430, "Volatility")
y = dk.table([["Measure", "Level", "Note"], ["GVZ, 30-day implied", f"{VOL['gvz']:.1f}", f"25 Nov: {VOL['gvz_base']:.1f}"],
              ["Realised, 21 days", f"{VOL['rv21'] * 100:.1f}%", "Settlements, switch removed"],
              ["Model, next day (20 Nov fit carried)", f"{ODDS['vol_next'] * 100:.1f}%", f"Shadow refit {SH['vol_next'] * 100:.1f}%"],
              ["VIX", f"{VOL['vix']:.1f}", f"25 Nov: {VOL['vix_base']:.1f}"]], 36, 242, [200, 90, 140], size=8.4)
dk.heading(36, y - 22, 430, "Physical market")
dk.table([["Measure", "Status"], ["Shanghai premium, EFP", "Not yet wired"],
          ["Central banks, October", "Net +40 t; China +26, Poland +17, Uzbekistan +7; Russia -9 (WGC, 3 Dec)"]], 36, y - 34, [130, 300], size=8.2)
dk.heading(494, 446, 430, "Technicals (our data)")
T = TECH
lv_rows = [["Level", "Type", "Rank", "Basis"],
           [usd(T["sma200"]), "Resistance", stars(3), "200-day average"],
           [usd(T["high_3m"]), "Resistance", stars(2), "3-month high close"],
           [usd(T["sma55"]), "Resistance", stars(2), "55-day average"],
           [usd(T["wk_high"]), "Resistance", stars(1), "Highest 5-minute price since 25 Nov, 18:00 (Sunday 29 Nov, 18:30)"],
           [usd(T["wk_low"]), "Support", stars(1), "Lowest 5-minute price since 25 Nov, 18:00 (25 Nov, 20:40)"],
           [usd(T["low_12m"]), "Support", stars(3), f"12-month low close ({pd.Timestamp(T['low_12m_date']):%d %b})"]]
y = dk.table(lv_rows, 494, 434, [70, 70, 50, 240], size=8.4)
dk.bullets(494, y - 10, 430, [
    f"Momentum: 14-day RSI {T['rsi14']:.0f}, 9-week RSI {T['rsi9w']:.0f}. Neither is below 30.",
    f"Gold is {abs(G['close'] / T['sma55'] - 1) * 100:.0f}% below its 55-day and {abs(G['close'] / T['sma200'] - 1) * 100:.0f}% below its "
    "200-day average: a rebound inside a downtrend."], size=8.6)

# 12 method, glossary, sources (appendix)
dk.new_page("Appendix: method, glossary and sources", "", "Appendix")
dk.heading(36, 446, 440, "Method")
dk.bullets(36, 432, 440, [
    "<b>Prices:</b> COMEX February settlements. Yahoo's daily series is December through 27 Nov and February from 30 Nov; we remove that "
    "switch everywhere (its 5-minute series switched on 25 Nov). Earlier switches stay in. The unfinished 3 Dec row is dropped.",
    "<b>Rolls:</b> a forecast is scored on the contract it was made on. A roll counts as verified only when both contracts' settlements "
    "match on each side, fetched at least a full trading day later (gold_desk/rolls.py).",
    "<b>Model:</b> GARCH(1,1), Student-t, zero drift, 20,000 paths. Nothing is logged here: store/live.jsonl is unchanged (hash in "
    "checks.json). The 4 Dec live fit will contain the +0.7% switch of 30 Nov.",
    "<b>Live record:</b> a pair counts as live only if it was logged before 13:30 New York on its outcome day.",
    "<b>Pre-registration:</b> tests H1 to H6 were fixed in code before they ran, on history we had partly seen: no true out-of-sample test. "
    "Their outcomes are unchanged.",
    f"<b>Checks:</b> {len(CHECKS) - len(FAILED)} of {len(CHECKS)} data checks pass (checks.json). The one that fails: GLD's daily NAV change against futures at 10:00 was "
    "0.52 points off on 1 Dec, limit 0.50. Gold moved $19 in the five minutes around that fixing. Flows do not use this check.",
], size=9)
dk.heading(494, 446, 430, "Glossary")
dk.bullets(494, 432, 430, [
    "<b>Contract switch (roll):</b> when a price series moves to a later futures contract; the jump is not a market move.",
    "<b>GARCH:</b> a volatility model in which big moves raise the expected size of the next moves, which then fade.",
    "<b>Student-t:</b> a bell curve with fatter tails, so extreme days are more likely than in a normal curve.",
    "<b>Percentile:</b> where the actual price fell in the forecast (50 = middle; below 5 or above 95 = a miss).",
    "<b>Shadow refit:</b> the model re-estimated for information only; not logged or scored.",
    "<b>Managed money:</b> hedge funds and trading advisers in the CFTC report.",
    "<b>z-score:</b> a move divided by its usual size; beyond plus or minus 2 is unusual.",
    "<b>Log points:</b> 100 x the log of the price ratio; they add up across factors.",
    "<b>Basis point (bp):</b> one hundredth of a percentage point.",
], size=9)
dk.heading(36, 150, 888, "Sources")
dk.bullets(36, 136, 888, [
    "Kitco (27 Nov, 30 Nov, 3 Dec); investingLive (30 Nov); Nation Thailand (1 Dec); ISM (1 Dec); BLS JOLTS (1 Dec) and TheStreet; FXStreet, Yahoo "
    "Finance and BNN Bloomberg (2 Dec); press relaying CME FedWatch (2 Dec); World Gold Council (3 Dec). Third monthly loss: "
    "24/7 Wall St, Oilprice. Single source: ISM services and Chinese physical demand (Kitco). Data: Yahoo Finance, FRED, CFTC, State Street, ICI, datahub."], bullet=False, size=8)
dk.save()

# ------------------------------------------------------------------ render checks, appended to checks.json
render = []


def rcheck(name, ok, detail):
    render.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail, "render": True})


dashes = NS.find_dashes(dk.texts)
rcheck("No em dash or en dash used as a dash in any page or chart text", not dashes, f"offending: {dashes[:3] or 'none'}; strings checked: {len(dk.texts)}")
rcheck("Exactly one key block (the desk view)", dk.blue_blocks == 1, f"blue blocks: {dk.blue_blocks}")
rcheck("Every chart has a takeaway title and a subtitle", all(c["title"] and c["subtitle"] for c in dk.charts) and len(dk.charts) == 7,
       f"charts: {len(dk.charts)}")
rcheck("Units column filled for every row of the performance table", UNITS_OK, "all rows have a unit")
ok_f, det_f = NS.fonts_embedded(OUT)
rcheck("All fonts embedded in the PDF", ok_f, det_f)
rcheck("No table mixes settlement and 16:00 ET gold prices", all(t["basis"] in ("settlement", "16:00", "none") for t in dk.tables),
       f"tables: {len(dk.tables)}; 16:00 tables: {sum(t['basis'] == '16:00' for t in dk.tables)}")
rcheck("12 pages or fewer", dk.page <= 12, f"pages: {dk.page}")
if OUT.parent == OUTDIR:
    (OUTDIR / "checks.json").write_text(json.dumps(CHECKS + render, indent=1), encoding="utf-8")
print("\n".join(f"{c['result']}  {c['check']}: {c['detail']}" for c in render))
print("wrote", OUT, "pages", dk.page)
