"""Numbers for the Nova Gold Weekly, to the Wednesday 2 Dec 2026 close. Writes week.json and checks.json.

No forecast is logged: refits call model.fit and model.simulate directly, and checks.json records a sha256 of
store/live.jsonl before and after. Every series is cut at 2 Dec (the snapshot has an unfinished 3 Dec row). FRED series
keep their own last dates (TIPS yield and 2-yr yield: 1 Dec).

Contracts: Yahoo's daily GC=F is the December contract through 27 Nov and February from 30 Nov (gold_desk/rolls.json),
while its 5-minute GC=F switched on 25 Nov. `gold` below is the series with that roll removed (February terms before and
after, same returns as the traded contract); `gold_raw` is Yahoo's series and is used only where a forecast made on
December is scored. Brent rolled on 1 Dec (January to February) and is spliced the same way. Earlier rolls stay in.

Usage (from desk/): python reports/2026-12-02/scripts/analyse_week.py
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DESK = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(DESK))
from gold_desk import drivers as DR  # noqa: E402
from gold_desk.rolls import load_rolls, outcome_factor, splice  # noqa: E402
from gold_desk.model import GRID_Q, H_MAX, N_PATHS, SEED, Fit, fit, simulate  # noqa: E402

N = DESK / "reports" / "2026-12-02"
D = N / "data"
# BASE: the previous edition's close. WEEK_END: the last full week's Friday (half day). ORIGIN: the live forecast.
CUT, BASE, WEEK_END, ORIGIN, YEND = (pd.Timestamp(x) for x in ("2026-12-02", "2026-11-25", "2026-11-27", "2026-11-20", "2025-12-31"))
DAYS = [pd.Timestamp(x) for x in ("2026-11-27", "2026-11-30", "2026-12-01", "2026-12-02")]
ROLLS = load_rolls()
OZ_PER_T = 32150.7466
LIVE = DESK / "store" / "live.jsonl"
SHA_BEFORE = hashlib.sha256(LIVE.read_bytes()).hexdigest()
checks = []


def check(name, ok, detail):
    checks.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})


# ------------------------------------------------------------------ prices, cut at Wednesday
daily = pd.read_csv(D / "daily.csv", index_col=0, parse_dates=True).loc[:CUT]
fred = pd.read_csv(D / "fred.csv", index_col=0, parse_dates=True).loc[:CUT]
con = pd.read_csv(D / "gold_contracts_daily.csv", index_col=0, parse_dates=True).loc[:CUT]
fc_ = pd.read_csv(D / "front_contracts_check.csv", index_col=0, parse_dates=True).loc[:CUT]
gold_raw = daily["GC=F"].dropna()
gold = splice(gold_raw, ROLLS)
USED = ["GC=F", "SI=F", "^GSPC", "^NDX", "DX-Y.NYB", "^TNX", "^VIX", "GDX", "GDXJ", "GLD", "IAU", "HG=F", "BZ=F",
        "^STOXX50E", "^N225", "EEM", "BTC-USD", "CL=F", "^GVZ"]
missing = [t for t in USED if pd.isna(daily.loc[CUT, t])] if daily.index[-1] == CUT else USED
check("Every market series used has a value on Wed 2 Dec and nothing later (unfinished 3 Dec row dropped)", not missing,
      f"last date {daily.index[-1].date()}; missing on 2 Dec: {missing or 'none'}")
dec_ok = np.allclose(gold_raw.loc["2026-10-01":WEEK_END], con["GCZ26.CMX"].reindex(gold_raw.loc["2026-10-01":WEEK_END].index), atol=0.05)
feb_ok = np.allclose(gold_raw.loc["2026-11-30":CUT], con["GCG27.CMX"].loc["2026-11-30":CUT], atol=0.05)
check("GC=F is the December contract from 1 Oct to 27 Nov and the February contract from 30 Nov", bool(dec_ok and feb_ok),
      f"Dec part {dec_ok}, Feb part {feb_ok}")
days_all = [BASE] + DAYS
ret_gap = float((gold.loc[BASE:CUT].pct_change() - con["GCG27.CMX"].loc[BASE:CUT].pct_change()).abs().max())
check("No return of the series used crosses the 30 Nov roll (daily returns 25 Nov to 2 Dec match the February contract)", ret_gap < 5e-4,
      f"max gap {ret_gap * 100:.3f} pp")
# Brent: GC-style splice, ratio of the February to the January contract on 30 Nov, the last day BZ=F was January
bz_ratio = float(fc_.loc["2026-11-30", "BZG27.NYM"] / fc_.loc["2026-11-30", "BZ=F"])
bz = daily["BZ=F"].copy()
bz[bz.index < pd.Timestamp("2026-12-01")] *= bz_ratio
daily_raw = daily.copy()
daily["GC=F"], daily["BZ=F"] = gold.reindex(daily.index), bz
check("Brent: BZ=F was the January contract on 30 Nov and the February contract on 1 Dec; the splice removes that jump",
      abs(float(bz.loc["2026-12-01"] / bz.loc["2026-11-30"]) - float(fc_.loc["2026-12-01", "BZG27.NYM"] / fc_.loc["2026-11-30", "BZG27.NYM"])) < 5e-4,
      f"ratio {bz_ratio:.4f}; 1 Dec change {bz.loc['2026-12-01'] / bz.loc['2026-11-30'] - 1:+.3%}, unadjusted {daily_raw['BZ=F'].loc['2026-12-01'] / daily_raw['BZ=F'].loc['2026-11-30'] - 1:+.3%}")
# copper rolled too, November to December, on 27 Nov (about 0.1%): same splice, ratio on 25 Nov, the last November day
hg_ratio = float(fc_.loc[BASE, "HGZ26.CMX"] / fc_.loc[BASE, "HG=F"])
daily.loc[daily.index <= BASE, "HG=F"] *= hg_ratio
roll_chg = {t: float((s_.pct_change(fill_method=None) - fc_[b].pct_change()).loc["2026-11-27":].abs().max()) for t, s_, b in
            (("silver", fc_["SI=F"], "SIZ26.CMX"), ("copper (spliced)", daily["HG=F"].reindex(fc_.index), "HGZ26.CMX"), ("WTI", fc_["CL=F"], "CLF27.NYM"))}
check("Silver, copper and WTI daily returns from 27 Nov to 2 Dec match a single contract (copper's 27 Nov roll removed)", max(roll_chg.values()) < 5e-4,
      f"{ {k: round(v, 5) for k, v in roll_chg.items()} }; copper ratio {hg_ratio:.5f}")
real10 = fred["DFII10"].dropna()
REAL_LAST = real10.index[-1]


def at(s, d):
    s = s.dropna()
    return float(s.loc[:d].iloc[-1])


# day-by-day table
COLS = [("Gold (COMEX Feb)", "GC=F"), ("Silver", "SI=F"), ("S&P 500", "^GSPC"), ("Nasdaq-100", "^NDX"),
        ("Dollar index", "DX-Y.NYB"), ("US 10-yr yield", "^TNX"), ("VIX", "^VIX"), ("Gold miners (GDX)", "GDX"),
        ("Junior miners (GDXJ)", "GDXJ"), ("GLD", "GLD"), ("IAU", "IAU")]
days = []
for d in days_all:
    row = {"date": str(d.date())}
    for name, t in COLS:
        row[t] = at(daily[t], d)
    row["real10"] = float(real10.loc[d]) if d in real10.index else None
    row["gc_raw"] = float(gold_raw.loc[d])
    row["GC=F"], row["dec"] = float(con.loc[d, "GCG27.CMX"]), float(con.loc[d, "GCZ26.CMX"])
    row["dgs2"] = float(fred["DGS2"].loc[d]) if pd.notna(fred["DGS2"].get(d, np.nan)) else None
    days.append(row)

# performance: Friday to Wednesday, one month, year to date
ASSETS = [("Gold", "GC=F"), ("Silver", "SI=F"), ("Gold miners (GDX)", "GDX"), ("Junior miners (GDXJ)", "GDXJ"),
          ("Copper", "HG=F"), ("Oil (Brent)", "BZ=F"), ("Dollar (DXY)", "DX-Y.NYB"), ("S&P 500", "^GSPC"),
          ("Nasdaq-100", "^NDX"), ("EuroStoxx 50", "^STOXX50E"), ("Nikkei 225", "^N225"), ("MSCI EM (EEM)", "EEM"),
          ("Bitcoin", "BTC-USD")]
perf = []
m1 = gold.index[-22]
for name, t in ASSETS:
    s = daily[t].dropna()
    last = float(s.iloc[-1])
    perf.append({"asset": name, "ticker": t, "close": last, "wtd": last / at(s, BASE) - 1, "m1": last / at(s, m1) - 1,
                 "ytd": at(daily_raw[t], CUT) / at(daily_raw[t], YEND) - 1})   # front month, rolls not removed
for name, t, s in (("US 10-yr yield", "^TNX", daily["^TNX"]), ("US 10-yr real yield", "real10", real10),
                   ("US 2-yr yield", "DGS2", fred["DGS2"])):
    s = s.dropna()
    perf.append({"asset": name, "ticker": t, "close": float(s.iloc[-1]), "wtd": (float(s.iloc[-1]) - at(s, BASE)) * 100,
                 "m1": (float(s.iloc[-1]) - at(s, m1)) * 100, "ytd": (float(s.iloc[-1]) - at(s, YEND)) * 100, "unit": "bp", "asof": str(s.index[-1].date())})

# miners against gold
r = np.log(daily[["GC=F", "GDX", "GDXJ"]].dropna()).diff().dropna().iloc[-252:]
miners = {}
for t in ("GDX", "GDXJ"):
    b = float(np.polyfit(r["GC=F"], r[t], 1)[0])
    s = daily[t].dropna()
    miners[t] = {"beta_1y": b, "wtd": float(s.iloc[-1] / at(s, BASE) - 1), "ytd": float(s.iloc[-1] / at(s, YEND) - 1),
                 "from_high": float(s.iloc[-1] / s.loc["2026-01-01":].max() - 1)}
g_wtd, g_ytd = float(gold.iloc[-1] / gold.loc[BASE] - 1), float(gold_raw.iloc[-1] / gold_raw.loc[YEND] - 1)


# ------------------------------------------------------------------ fund flows (State Street NAV history)
def nav(t):
    g = pd.read_excel(D / f"ssga_navhist_{t}.xlsx", header=None, engine="openpyxl")
    s0 = g.index[g[0].astype(str).str.strip() == "Date"][0] + 1
    g = g.iloc[s0:, :3]
    g.columns = ["date", "nav", "shares"]
    g["date"] = pd.to_datetime(g["date"], format="%d-%b-%Y", errors="coerce")
    g[["nav", "shares"]] = g[["nav", "shares"]].apply(pd.to_numeric, errors="coerce")
    g = g.dropna().set_index("date").sort_index().loc[:CUT]
    g["flow"] = g.shares.diff() * g.nav
    g["aum"] = g.shares * g.nav
    return g


c5 = pd.read_csv(D / "gold_5m_contracts.csv", index_col=0, parse_dates=True).loc[:f"{CUT.date()} 17:00"]
i5 = c5["GCG27.CMX"].dropna()          # the February contract on every day from 20 Nov; intraday never uses GC=F after 24 Nov
flows = {}
NAVS = {}
for t in ("GLD", "GLDM", "SPY", "XLK", "XLU", "XLP", "BIL"):
    g = nav(t)
    NAVS[t] = g
    wk = g.loc[DAYS[0]:CUT, "flow"]
    d_eq = g.loc["2026-11-30":CUT, "flow"]
    weekly = g["flow"].resample("W-FRI").sum().loc["2026-09-01":]
    flows[t] = {"last": str(g.index[-1].date()), "days": {str(k.date()): float(v) for k, v in wk.items()},
                "wtd": float(wk.sum()), "prev": float(g.loc["2026-11-23":WEEK_END, "flow"].sum()), "this_week": float(d_eq.sum()),
                "ytd": float(g.loc["2026-01-01":, "flow"].sum()), "aum": float(g["aum"].iloc[-1]),
                "weekly": {str(k.date()): float(v) for k, v in weekly.items()}}
# GLD tonnes: shares x ounces per share (60-day median of NAV / COMEX price)
for t in ("GLD", "GLDM"):
    g = NAVS[t]
    oz = (g.nav / gold.reindex(g.index, method="ffill")).rolling(60, min_periods=20).median()
    tonnes = g.shares * oz / OZ_PER_T
    flows[t]["tonnes"] = float(tonnes.iloc[-1])
    flows[t]["tonnes_wtd"] = float(tonnes.iloc[-1] - tonnes.loc[:BASE].iloc[-1])
    flows[t]["tonnes_ytd"] = float(tonnes.iloc[-1] - tonnes.loc[:YEND].iloc[-1])
    # The NAV is struck at the LBMA PM price (10:00 New York), COMEX settles at 13:30. In a year of 4% days that
    # gap blurs even weekly NAV changes (on 25 Nov the NAV caught the post-PCE low), so the integrity check uses
    # the fund's market close, which trades with COMEX, and reports the NAV figure as information.
    if t in daily:
        lv = pd.concat([daily[t].rename("px"), g.nav.rename("nav"), gold.rename("gc")], axis=1, join="inner").loc["2025-01-01":CUT]
        wc = np.log(lv.resample("W-FRI").last()).diff().dropna().corr()
        check(f"{t} market price moves with COMEX gold (weekly correlation since 2025 above 0.95)", float(wc.loc["px", "gc"]) > 0.95,
              f"price {float(wc.loc['px', 'gc']):.3f}; NAV {float(wc.loc['nav', 'gc']):.3f} (NAV struck at 10:00 New York)")
    if t == "GLD":                                 # the NAV is struck at 10:00 New York; compared with February bars
        b10 = {d: float(i5.loc[:f"{d.date()} 09:55"].iloc[-1]) for d in days_all}          # the bar that ends at 10:00
        gaps = []
        for p_, d in zip(days_all[:-1], DAYS):
            gaps.append(abs((g.nav.loc[d] / g.nav.loc[p_] - 1) - (b10[d] / b10[p_] - 1)) * 100)
        check("GLD daily NAV change matches the 10:00 ET February bar from 27 Nov to 2 Dec (within 0.5 pp)", max(gaps) < 0.5,
              f"gaps {[round(float(x), 2) for x in gaps]} pp")

ici = pd.read_excel(D / "ici_mm_summary_2026.xls", header=None, engine="xlrd")
ici = ici[pd.to_datetime(ici[0].astype(str).str.strip(), format="%m/%d/%Y", errors="coerce").notna()]
mmf = pd.DataFrame({"total": ici[2].astype(float).values, "inst": ici[14].astype(float).values,
                    "retail": ici[26].astype(float).values},
                   index=pd.to_datetime(ici[0].astype(str).str.strip(), format="%m/%d/%Y")).dropna().sort_index()
check("ICI money funds: institutional + retail = total", float((mmf.inst + mmf.retail - mmf.total).abs().max()) < 2,
      f"max gap {float((mmf.inst + mmf.retail - mmf.total).abs().max()):.1f} $m")
mm = {"date": str(mmf.index[-1].date()), "total_bn": float(mmf.total.iloc[-1] / 1000),
      "chg_bn": float((mmf.total.iloc[-1] - mmf.total.iloc[-2]) / 1000),
      "chg4_bn": float((mmf.total.iloc[-1] - mmf.total.iloc[-5]) / 1000),
      "inst_chg_bn": float((mmf.inst.iloc[-1] - mmf.inst.iloc[-2]) / 1000),
      "retail_chg_bn": float((mmf.retail.iloc[-1] - mmf.retail.iloc[-2]) / 1000),
      "first": str(mmf.index[0].date()), "since_first_bn": float((mmf.total.iloc[-1] - mmf.total.iloc[0]) / 1000)}

# ------------------------------------------------------------------ the model: the 20 Nov forecast and a shadow refit
recs = [json.loads(line) for line in LIVE.read_text(encoding="utf-8").splitlines() if line.strip()]
rec = [x for x in recs if x["origin"] == "2026-11-20"][0]
f20 = Fit(**rec["fit"])
p20 = rec["spot"] * np.exp(simulate(f20, horizon=H_MAX, n_paths=N_PATHS, seed=SEED)[:, 1:])
rebuilt = {h: float(np.abs(np.percentile(p20[:, h - 1], GRID_Q) - np.asarray(rec["grid"][str(h)])).max()) for h in (1, 5)}
check("Rebuilt 20 Nov paths reproduce the stored 1-day and 1-week quantile grids", max(rebuilt.values()) < 0.02,
      f"max gap ${max(rebuilt.values()):.3f}")
pit20 = {}
for k, d in enumerate(gold_raw.loc[ORIGIN:CUT].index[1:], start=1):
    px = float(gold_raw.loc[d]) * outcome_factor(ORIGIN, d, ROLLS)          # in December terms, the forecast's contract
    pit20[str(d.date())] = {"day": k, "close": px, "pit": float((p20[:, k - 1] < px).mean()), "gcz": float(con.loc[d, "GCZ26.CMX"]),
                            "q5": float(np.percentile(p20[:, k - 1], 5)), "q95": float(np.percentile(p20[:, k - 1], 95))}
gap_z = max(abs(v["close"] / v["gcz"] - 1) for v in pit20.values())
check("Outcomes converted to December sit within 0.1% of the December contract's own settlements (23 Nov to 2 Dec)", gap_z < 1e-3, f"max gap {gap_z * 100:.3f}%")


def ranges(px0, pths):
    px = px0 * np.exp(pths[:, 1:])
    return px, {str(h): {str(q): float(np.percentile(px[:, h - 1], q)) for q in (1, 5, 25, 50, 75, 95, 99)} for h in (1, 5, 21)}


f_w = fit(gold)                                           # roll removed
px_w, q_w = ranges(float(gold.iloc[-1]), simulate(f_w, horizon=H_MAX, n_paths=N_PATHS, seed=SEED))
f_raw = fit(gold_raw)                                     # what the weekly command would see: the roll jump is in it
FEB_LOW = float(i5.loc["2026-11-23":"2026-11-25 17:00"].min())          # February contract, week of 23 Nov
LEVELS = (FEB_LOW, 3550.0, 3800.0)
shadow = {"vol_next": f_w.vol_next, "vol_long_run": f_w.vol_long_run, "nu": f_w.nu, "half_life": f_w.half_life,
          "vol_next_20nov": f20.vol_next, "nu_20nov": f20.nu, "vol_next_rawfit": f_raw.vol_next, "q": q_w,
          "q20": {str(h): [float(rec["grid"][str(h)][4]), float(rec["grid"][str(h)][94])] for h in (5, 21)},
          "feb_low": FEB_LOW, "feb_low_time": str(i5.loc["2026-11-23":"2026-11-25 17:00"].idxmin()),
          "touch_1w": {("low" if lv == FEB_LOW else str(lv)): float(((px_w[:, :5].min(axis=1) <= lv) if lv < gold.iloc[-1] else (px_w[:, :5].max(axis=1) >= lv)).mean())
                       for lv in LEVELS}}
# 27 Nov: what the model would have said had it been logged (December terms). Not in the live record, never stored.
g27 = gold_raw.loc[:WEEK_END]
px27, q27 = ranges(float(g27.iloc[-1]), simulate(fit(g27), horizon=H_MAX, n_paths=N_PATHS, seed=SEED))
recon = {"spot": float(g27.iloc[-1]), "q": q27, "days": {}}
for k, d in enumerate(DAYS[1:], start=1):
    px = float(gold_raw.loc[d]) * outcome_factor(WEEK_END, d, ROLLS)
    recon["days"][str(d.date())] = {"day": k, "close": px, "pit": float((px27[:, k - 1] < px).mean()),
                                    "q5": float(np.percentile(px27[:, k - 1], 5)), "q95": float(np.percentile(px27[:, k - 1], 95))}

# ------------------------------------------------------------------ partial-week attribution (Fri 27 Nov -> Wed 2 Dec)
frame = pd.DataFrame({"gold": daily["GC=F"], "dxy": daily["DX-Y.NYB"], "vix": daily["^VIX"], "spx": daily["^GSPC"],
                      "oil": daily["CL=F"]}).join(fred[["DFII10", "T10YIE"]].rename(columns={"DFII10": "real", "T10YIE": "be"}), how="outer")
frame = frame[frame.index >= "2003-01-01"].sort_index().loc[:CUT]
pw = DR.weekly_panel(frame, NAVS["GLD"][["nav", "shares"]])   # the partial week's real yield is FRED's last value (1 Dec)
check("The partial week in the panel runs from Fri 27 Nov to Wed 2 Dec without the roll jump",
      abs(pw.iloc[-1]["r_gold"] - np.log(gold.loc[CUT] / gold.loc[WEEK_END])) < 1e-9 and
      abs(pw.iloc[-1]["r_gold"] - np.log(3679.5 / 3668.5)) < 1e-4, f"r_gold {pw.iloc[-1]['r_gold']:.5f}; raw GC=F would give {np.log(gold_raw.loc[CUT] / gold_raw.loc[WEEK_END]):.5f}")

# ------------------------------------------------------------------ cycles (monthly averages, from the 19 Nov note)
cyc = json.loads((DESK / "reports" / "2026-11-19-cycles" / "cycles.json").read_text(encoding="utf-8"))
peaks = cyc["peaks"]
p26 = [p for p in peaks if p["peak"] == "2026-02"][0]
nov_mtd = float(con.loc["2026-11-01":"2026-11-30", "GCZ26.CMX"].mean())          # full month, one contract (December)
dec_mtd = float(gold.loc["2026-12-01":CUT].mean()) * float(ROLLS[-1]["ratio"])    # two days, December terms: information only
path26 = list(cyc["paths"]["2026-02"])
check("2026 cycle path runs Feb to Nov (10 months)", len(path26) == 10, f"{len(path26)} months")
path26[-1] = nov_mtd / p26["peak_avg"] - 1
cycles = {"peaks": peaks, "paths": {k: v for k, v in cyc["paths"].items() if k != "2026-02"}, "path26": path26,
          "nov_mtd": nov_mtd, "dec_mtd": dec_mtd, "dec_vs_peak": dec_mtd / p26["peak_avg"] - 1, "peak26_avg": p26["peak_avg"], "nov_avg_19nov": cyc["nov_avg"],
          "at9": {k: (v[9] if len(v) > 9 else None) for k, v in cyc["paths"].items() if k != "2026-02"},
          "real_1980_today": cyc["real_1980_peak_today"], "real_2011_today": cyc["real_2011_peak_today"],
          "daily_peak": float(gold_raw.loc["2026-01-01":].max()), "daily_peak_date": str(gold_raw.loc["2026-01-01":].idxmax().date()),
          "daily_dd": float(gold.iloc[-1] / gold.loc["2026-01-01":].max() - 1), "daily_dd_unadj": float(gold_raw.iloc[-1] / gold_raw.loc["2026-01-01":].max() - 1)}

# ------------------------------------------------------------------ positioning and volatility
c = pd.read_csv(D / "cftc_gold_full.csv")
c["date"] = pd.to_datetime(c.report_date_as_yyyy_mm_dd)
num = lambda col: pd.to_numeric(c[col], errors="coerce")  # noqa: E731
mm_n = (num("m_money_positions_long_all") - num("m_money_positions_short_all")) * 100 / OZ_PER_T
share = (num("m_money_positions_long_all") - num("m_money_positions_short_all")) / num("open_interest_all")
G4 = {"Managed money": ("m_money_positions_long_all", "m_money_positions_short_all"),
      "Other large traders": ("other_rept_positions_long", "other_rept_positions_short"),
      "Swap dealers (banks)": ("swap_positions_long_all", "swap__positions_short_all"),
      "Producers and merchants": ("prod_merc_positions_long", "prod_merc_positions_short"),
      "Small traders": ("nonrept_positions_long_all", "nonrept_positions_short_all")}
grp = {}
for k, (lo_, sh_) in G4.items():
    n_ = (num(lo_) - num(sh_)) * 100 / OZ_PER_T
    grp[k] = {"net_t": float(n_.iloc[-1]), "chg_t": float(n_.iloc[-1] - n_.iloc[-2]),
              "long_chg_t": float(num(lo_).diff().iloc[-1] * 100 / OZ_PER_T), "short_chg_t": float(num(sh_).diff().iloc[-1] * 100 / OZ_PER_T)}
oi = num("open_interest_all")
cot = {"date": str(c["date"].iloc[-1].date()), "prev_date": str(c["date"].iloc[-2].date()), "mm_t": float(mm_n.iloc[-1]), "mm_t_prev": float(mm_n.iloc[-2]),
       "share": float(share.iloc[-1]), "share_prev": float(share.iloc[-2]), "share_pct": float((share < share.iloc[-1]).mean()),
       "groups": grp, "oi": float(oi.iloc[-1]), "oi_prev": float(oi.iloc[-2]), "oi_chg": float(oi.iloc[-1] / oi.iloc[-2] - 1),
       "gold_chg": float(gold.loc["2026-11-24"] / gold.loc["2026-11-17"] - 1)}
check("CFTC: the net changes of the five trader groups add to zero (every long has a short)", abs(sum(v["chg_t"] for v in grp.values())) < 0.5 and cot["date"] == "2026-11-24",
      f"sum {sum(v['chg_t'] for v in grp.values()):.2f} t; report {cot['date']}")
rr = np.log(gold).diff().dropna()
gvz = daily["^GVZ"].dropna()
vol = {"gvz": float(gvz.iloc[-1]), "gvz_base": at(gvz, BASE), "rv21": float(rr.iloc[-21:].std() * np.sqrt(252)),
       "vix": float(daily["^VIX"].dropna().iloc[-1]), "vix_base": at(daily["^VIX"], BASE)}

# ------------------------------------------------------------------ intraday (February contract, 5-minute)
wkbars = i5.loc["2026-11-25 18:00":"2026-12-02 17:00"]
intraday = {"hi": float(wkbars.max()), "hi_time": str(wkbars.idxmax()), "lo": float(wkbars.min()), "lo_time": str(wkbars.idxmin()),
            "days": {str(d.date()): {"hi": float(i5.loc[f"{d.date()}"].max()), "lo": float(i5.loc[f"{d.date()}"].min())} for d in DAYS}}
pre = float(i5.loc[:"2026-12-02 08:10"].iloc[-1])            # last bar before the 8:15 ADP release
intraday.update({"adp_pre": pre, "adp_before": pre - float(gold.loc["2026-12-01"]), "adp_after": float(gold.loc[CUT]) - pre})
check("5-minute February bars agree with the settlements on 30 Nov to 2 Dec at 13:30 ET (bar 13:25 to 13:30; 27 Nov: half day)",
      all(abs(float(i5.loc[:f"{d.date()} 13:25"].iloc[-1]) - float(gold.loc[d])) < 6 for d in DAYS[1:]),
      str([round(float(i5.loc[:f"{d.date()} 13:25"].iloc[-1]) - float(gold.loc[d]), 1) for d in DAYS[1:]]))


# ================================================================== Nova revision (27 Nov 2026)
from scipy import stats  # noqa: E402

from gold_desk.backtest import score as _score  # noqa: E402
from gold_desk.cycles import bear_markets, rise_before, tips_monthly, trailing_real_rate  # noqa: E402
from gold_desk.model import exceed_odds, filter_variance  # noqa: E402

nova = {}
CY_PATH26 = path26[-1]

# --- Yahoo labels a 5-minute bar by its start: the bar that ends at 16:00 is 15:55 (13:30: 13:25, 10:00: 09:55).
# gold at the stock close: 16:00 ET, or 13:00 (the 12:55 bar) on the 27 Nov half day. One contract per return:
# GC=F (December) 16 to 20 Nov, the February contract itself from 20 Nov on.
g5 = pd.read_csv(D / "gold_5m.csv", index_col=0)
g5.index = pd.to_datetime(g5.index, utc=True).tz_convert("America/New_York").tz_localize(None)
g5 = g5["Close"].dropna()
DAYS16 = [d for d in daily.loc["2026-11-16":CUT].index if pd.notna(daily.loc[d, "^GSPC"])]


def bar_at(s, d, hhmm):
    x = s.loc[f"{d.date()} 00:00":f"{d.date()} {hhmm}"]
    return float(x.iloc[-1]) if len(x) else np.nan


DS = DAYS16[: DAYS16.index(ORIGIN) + 1]
d16 = {d: bar_at(g5, d, "15:55") for d in DS}                       # December
f16 = {d: bar_at(i5, d, "12:55" if d == WEEK_END else "15:55") for d in DAYS16 if d >= ORIGIN}       # February
k16 = f16[ORIGIN] / d16[ORIGIN]
gold16 = {**{d: v * k16 for d, v in d16.items()}, **f16}
ident = [abs(bar_at(g5, d, "13:25") - float(con.loc[d, "GCZ26.CMX"])) for d in DS]
check("5-minute GC=F is the December contract on 16 to 20 Nov (13:30 bar near its settlement)", max(ident) < 12, f"max gap ${max(ident):.1f}")
check("27 Nov half day: last February bar is 12:55 and it is matched to the 13:00 stock close",
      i5.loc["2026-11-27"].index[-1].strftime("%H:%M") == "12:55", str(i5.loc["2026-11-27"].index[-1]))
check("Gold at the stock close present for every trading day 16 Nov to 2 Dec", all(np.isfinite(gold16[d]) for d in DAYS16), f"{len(DAYS16)} days")
spx = daily["^GSPC"]
matched = []
for a, b in zip(DAYS16[:-1], DAYS16[1:]):
    rg, rs = gold16[b] / gold16[a] - 1, float(spx.loc[b] / spx.loc[a] - 1)
    matched.append({"date": str(b.date()), "gold16": gold16[b], "gold_chg": rg, "spx_chg": rs,
                    "settle_chg": float(gold.loc[b] / gold.loc[a] - 1), "gold_up_stocks_down": bool(rg > 0 and rs < 0)})
nova["gold16"] = {str(k.date()): v for k, v in gold16.items()}
nova["matched"] = matched
nova["gold16_wtd"] = gold16[CUT] / gold16[BASE] - 1
nova["haven_days"] = [m_["date"] for m_ in matched if m_["gold_up_stocks_down"]]
nova["miners16"] = {t: float(daily.loc[CUT, t] / daily.loc[BASE, t] - 1) for t in ("GDX", "GDXJ", "^GSPC")}

# --- odds of big days to 9 Dec, the 20 Nov fit carried through to 2 Dec on roll-free returns (no re-estimation) ---
r_mw = np.log(gold.loc[ORIGIN:CUT]).diff().dropna().values
f_carry = filter_variance(f20, r_mw)
n9 = len(pd.bdate_range(CUT + pd.Timedelta(days=1), "2026-12-09"))
nova["odds"] = {"days": n9, "vol_next": f_carry.vol_next, "daily_sigma": float(np.sqrt(f_carry.var_next)),
                "x2": exceed_odds(f_carry, 0.02, n9), "x4": exceed_odds(f_carry, 0.04, n9)}

# --- B2: attribution on market prices only (no ETF flows, no positioning) ----------------------------------------
pm = DR.weekly_panel(frame, NAVS["GLD"][["nav", "shares"]])
pf = pm.loc[:WEEK_END]
att_oos = DR.attribution(pf, factors=DR.MARKET_FACTORS)
last = att_oos.loc[WEEK_END]
# one definition for both weeks: unexplained = gold minus the factor contributions (the intercept stays in it)
nova["attr_last"] = {"r_gold": float(last["r_gold"]), "residual": float(last["r_gold"] - sum(last[f"c_{f}"] for f in DR.MARKET_FACTORS)),
                     "alpha": float(last["alpha"]),
                     "contrib": {f: float(last[f"c_{f}"]) for f in DR.MARKET_FACTORS}}
nova["explained_oos"] = float(DR.explained_share(att_oos.loc["2009-01-01":]))
nova["explained_2026"] = float(DR.explained_share(att_oos.loc["2026-01-01":]))
nova["oos_first"] = str(att_oos.index[0].date())
past = pm.loc[:WEEK_END, ["r_gold"] + DR.MARKET_FACTORS].dropna().iloc[-156:]
Xm = np.column_stack([np.ones(len(past)), past[DR.MARKET_FACTORS].values])
bm = np.linalg.lstsq(Xm, past["r_gold"].values, rcond=None)[0]
xw2 = pm.iloc[-1]
r16 = float(np.log(gold16[CUT] / gold16[WEEK_END]))
c_now = {f: float(b * xw2[f]) for f, b in zip(DR.MARKET_FACTORS, bm[1:])}
nova["attr_now"] = {"r_gold16": r16, "r_gold_settle": float(xw2["r_gold"]), "contrib": c_now,
                    "residual": r16 - sum(c_now.values()), "flow_contemporaneous": float(xw2["flow"]), "flow_last": float(pm.loc[WEEK_END, "flow"]), "real_to": str(REAL_LAST.date()),
                    "window": [str(past.index[0].date()), str(past.index[-1].date())]}

# --- the live record, scored in each forecast's own contract, with and without pairs logged after their outcome ------
sc = _score(recs, gold_raw, ROLLS)
base = _score(recs, gold_raw)
adj = sc[sc["roll_adjusted"]]
want = {("2026-10-30", 21), ("2026-11-13", 10), ("2026-11-20", 5)}
check("Exactly three live pairs cross the roll (30 Oct 1 month, 13 Nov 2 weeks, 20 Nov 1 week)",
      {(str(r.origin.date()), int(r.h)) for r in adj.itertuples()} == want, str([(str(r.origin.date()), int(r.h), round(r.realised, 1)) for r in adj.itertuples()]))
gz = []
for r_ in adj.itertuples():
    d_ = gold_raw.index[gold_raw.index.get_loc(r_.origin) + r_.h]
    gz.append(abs(r_.realised / float(con.loc[d_, "GCZ26.CMX"]) - 1))
check("Roll-adjusted outcomes sit within 0.1% of the December settlements themselves", max(gz) < 1e-3, f"max gap {max(gz) * 100:.3f}%")
check("Pairs that do not cross the roll score exactly as before", bool(np.allclose(base.loc[~sc["roll_adjusted"], "realised"], sc.loc[~sc["roll_adjusted"], "realised"])),
      f"{int((~sc['roll_adjusted']).sum())} pairs")
late = sc[~sc["in_time"]]
check("The only live pair logged after its outcome is the 20 Nov 1-day pair", [(str(r.origin.date()), int(r.h)) for r in late.itertuples()] == [("2026-11-20", 1)],
      str([(str(r.origin.date()), int(r.h)) for r in late.itertuples()]))


def tally(df):
    n_, m_ = len(df), int((~df["inside90"]).sum())
    return {"n": n_, "misses": m_, "p_at_least": float(1 - stats.binom.cdf(m_ - 1, n_, 0.10))}


live_rows = [{"origin": str(r.origin.date()), "h": int(r.h), "realised": float(r.realised), "q5": float(r.q5), "q95": float(r.q95), "pit": float(r.pit),
              "inside": bool(r.inside90), "in_time": bool(r.in_time), "adj": bool(r.roll_adjusted)} for r in sc.itertuples()]
nova["live"] = {"rows": live_rows, "all": tally(sc), "in_time": tally(sc[sc["in_time"]])}
at25 = sc[[gold_raw.index[gold_raw.index.get_loc(r.origin) + r.h] <= BASE for r in sc.itertuples()]]
nova["live"]["at_25nov_all"], nova["live"]["at_25nov_in_time"] = tally(at25), tally(at25[at25["in_time"]])
nova["rolls"] = ROLLS
nova["recon27"] = recon

# --- B7: GLD and GLDM ounces per share from NAV / the 10:00 ET December bar (the NAV's own timing) ---------------
oz_t = {}
for t in ("GLD", "GLDM"):
    g = NAVS[t]
    ratios = [float(g.nav.loc[d] / bar_at(g5, d, "09:55")) for d in DAYS16 if d in g.index and d <= pd.Timestamp("2026-11-24")]   # December bars, as in the 25 Nov edition
    ozs = float(np.median(ratios))
    oz_t[t] = {"oz_per_share": ozs, "spread": float(max(ratios) / min(ratios) - 1), "tonnes": float(g.shares.iloc[-1] * ozs / OZ_PER_T),
               "tonnes_base": float(g.shares.loc[:BASE].iloc[-1] * ozs / OZ_PER_T), "old_tonnes": flows[t]["tonnes"]}
nova["oz"] = oz_t

# --- the dollar's level in our own data ---------------------------------------------------------------------------
dxy = daily["DX-Y.NYB"].dropna()
prev_hi = dxy.loc[:CUT - pd.Timedelta(days=1)]
prev_hi = prev_hi[prev_hi >= dxy.loc[CUT]]
nova["dxy"] = {"close": float(dxy.loc[CUT]), "highest_since": str(prev_hi.index[-1].date()) if len(prev_hi) else None}

# --- C5: z-scores for the performance table and technicals ------------------------------------------------------
zrows = {}
for r_ in perf:
    t = r_["ticker"]
    s = real10 if t == "real10" else (fred["DGS2"].dropna() if t == "DGS2" else daily[t].dropna())
    wk = s.resample("W-FRI").last().dropna().loc[:WEEK_END]
    chg = wk.diff() * 100 if r_.get("unit") == "bp" else np.log(wk).diff()
    sd = float(chg.iloc[-52:].std() * np.sqrt(4 / 5))
    move = r_["wtd"] if r_.get("unit") == "bp" else np.log(1 + r_["wtd"])
    zrows[t] = float(move / sd)
nova["z"] = zrows


def rsi(x, n):
    d_ = x.diff()
    up, dn = d_.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-d_.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return float(100 - 100 / (1 + up.iloc[-1] / dn.iloc[-1]))


g_all = gold
last_px = float(g_all.iloc[-1])
wk_lo, wk_hi = intraday["lo"], intraday["hi"]
below = g_all[g_all < wk_lo]
tech = {"sma55": float(g_all.iloc[-55:].mean()), "sma200": float(g_all.iloc[-200:].mean()), "rsi14": rsi(g_all, 14),
        "rsi9w": rsi(g_all.resample("W-FRI").last().dropna(), 9), "wk_low": wk_lo, "wk_high": wk_hi,
        "low_12m": float(g_all.iloc[-252:].min()), "low_12m_date": str(g_all.iloc[-252:].idxmin().date()),
        "high_3m": float(g_all.iloc[-63:].max()), "low_3m": float(g_all.iloc[-63:].min()),
        "last_below_wk_low": str(below.index[-1].date()) if len(below) else None,
        "last_below_wk_low_px": float(below.iloc[-1]) if len(below) else None}
nova["tech"] = tech

# --- A4/A5: cycles with fixed definitions (gold_desk/cycles.py) --------------------------------------------------
C19 = DESK / "reports" / "2026-11-19-cycles" / "data"
hm = pd.read_csv(C19 / "gold_monthly_datahub.csv")
hm = pd.Series(hm.Price.values, index=pd.PeriodIndex(hm.Date, freq="M"))
hm_nov = pd.read_csv(D / "gold_monthly_datahub.csv").set_index("Date")["Price"].get("2026-11")
nova["datahub_nov"] = float(hm_nov)
mser = pd.concat([hm.loc["1970-01":"2026-10"], pd.Series([nov_mtd], index=pd.PeriodIndex(["2026-11"], freq="M"))])
fm = pd.read_csv(C19 / "fred_monthly.csv", index_col=0, parse_dates=True)
fm.index = fm.index.to_period("M")
trr = trailing_real_rate(fm["GS10"], fm["CPIAUCSL"])
tpm = tips_monthly(fred["DFII10"])
bears = bear_markets(mser.loc["1974-01":])
old = {p_["peak"]: p_ for p_ in peaks}
cyc_rows = []
for rb, (pk, tr_) in zip(rise_before(mser, bears, "1970-01"), bears):
    k = str(pk)
    path = (mser.loc[pk:] / mser.loc[pk] - 1)
    cyc_rows.append({"peak": k, "from": str(rb["from"]), "rise": rb["rise"], "old_rise": old[k]["runup_pct"], "trough": str(tr_),
                     "fall": float(mser.loc[tr_] / mser.loc[pk] - 1), "months_to_low": int((tr_ - pk).n),
                     "years_to_regain": (old[k]["months_to_regain"] / 12) if old[k].get("months_to_regain") else None,
                     "trailing_rr": float(trr.loc[pk]), "tips": float(tpm.loc[pk]) if pk in tpm.index else None,
                     "at9": float(path.iloc[9]) if len(path) > 9 else None})
ind = [r_ for r_ in cyc_rows if r_["peak"] not in ("1980-09", "2026-02")]
r80 = [r_ for r_ in cyc_rows if r_["peak"] == "1980-01"][0]
r80b = [r_ for r_ in cyc_rows if r_["peak"] == "1980-09"][0]
r80.update({"fall_combined": float(mser.loc[pd.Period(r80b["trough"], "M")] / mser.loc[pd.Period("1980-01", "M")] - 1),
            "months_combined": int((pd.Period(r80b["trough"], "M") - pd.Period("1980-01", "M")).n)})
falls7 = [r80["fall_combined"] if r_["peak"] == "1980-01" else r_["fall"] for r_ in ind]
months7 = [r80["months_combined"] if r_["peak"] == "1980-01" else r_["months_to_low"] for r_ in ind]
at9_7 = [r_["at9"] for r_ in ind]
nova["cycles"] = {"rows": cyc_rows, "n_independent": len(ind), "falls7": falls7, "months7": months7, "at9_7": at9_7,
                  "median_fall7": float(np.median(falls7)), "rank9": int(sum(a < CY_PATH26 for a in at9_7)),
                  "cpi_gap_note": "October 2025 CPI interpolated; it enters no peak value (it only affects Oct 2025-Oct 2026 12-month changes)"}
check("Cycle detection on the fixed definitions finds the same nine peaks as the 19 Nov note",
      [r_["peak"] for r_ in cyc_rows] == [p_["peak"] for p_ in peaks], str([r_["peak"] for r_ in cyc_rows]))

out = {"cut": str(CUT.date()), "gold": {"base": float(con.loc[BASE, "GCG27.CMX"]), "base_dec": float(gold_raw.loc[BASE]), "close": float(gold.iloc[-1]),
       "dec_close": float(con.loc[CUT, "GCZ26.CMX"]), "wtd": g_wtd, "ytd": g_ytd, "ytd_unadj": float(gold_raw.iloc[-1] / gold_raw.loc[YEND] - 1),
       "fri": float(gold.loc[WEEK_END]), "since_fri": float(gold.iloc[-1] / gold.loc[WEEK_END] - 1),
       "full_week": float(gold.loc[WEEK_END] / gold.loc[ORIGIN] - 1), "roll_gap": float(con.loc[CUT, "GCG27.CMX"] - con.loc[CUT, "GCZ26.CMX"]),
       "wti_1dec": float(daily.loc["2026-12-01", "CL=F"] / daily.loc["2026-11-30", "CL=F"] - 1), "nov_chg": float(con.loc["2026-11-30", "GCZ26.CMX"] / con.loc["2026-10-30", "GCZ26.CMX"] - 1)},
       "days": days, "perf": perf, "miners": miners, "flows": flows, "mmf": mm, "pit20": pit20, "rebuilt_gap": rebuilt,
       "shadow": shadow, "cycles": cycles, "cot": cot, "vol": vol, "intraday": intraday, "nova": nova}
(N / "week.json").write_text(json.dumps(out, indent=1, default=float), encoding="utf-8")
sha_after = hashlib.sha256(LIVE.read_bytes()).hexdigest()
check("store/live.jsonl unchanged by this script (no forecast logged)", sha_after == SHA_BEFORE, f"sha256 {sha_after[:16]}")
(N / "checks.json").write_text(json.dumps(checks, indent=1), encoding="utf-8")
print("\n".join(f"{c_['result']}  {c_['check']}: {c_['detail']}" for c_ in checks))
