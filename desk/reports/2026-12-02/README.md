# Nova Gold Weekly, edition 2 Dec 2026 (data to the Wednesday close)

Covers Wed 25 Nov to Wed 2 Dec: price, flows, narratives, events, ranges, scorecard. No forecast is logged here; the next live forecast is due on the Friday 4 Dec close.

- `nova_gold_weekly_2026-12-02.pdf`: 12 pages, internal (analysts and board), teal slide style
- `week.json`: every number in the note; `checks.json`: 23 data checks (22 PASS, 1 FAIL, see below) and 7 render checks, all PASS
- `data/`: snapshot fetched on 3 Dec 2026 (the first run stopped at the contracts step and the rest was fetched separately, so there is no `fetch_log.json`)
- `scripts/`: `fetch_week.py <dir>/data` -> `analyse_week.py` -> `build_note.py` (set `DESK_NOTE_OUT` to render elsewhere), run from `desk/`

Points to know:

- **Contract switches:** Yahoo's daily GC=F is December through 27 Nov and February from 30 Nov. Its 5-minute series switched on 25 Nov already. `gold` in the scripts has the 30 Nov switch removed (`rolls.splice`); earlier switches stay in. Brent switched on 1 Dec (January 95.66 against February 90.44 on 30 Nov) and copper on 27 Nov (0.1%); both are spliced. Unadjusted Brent would show +0.8% since 25 Nov instead of +6.6%. Year to date uses the unadjusted front-month series (removing one roll only would make it worse: gold -15.9% instead of -15.2%).
- **27 Nov:** half day, 5-minute bars from 09:30 to 12:55. Gold's 12:55 bar is matched with the 13:00 stock close.
- **Dates:** the TIPS and 2-yr yields end on 1 Dec (FRED). The 3 Dec row in `daily.csv` is unfinished and is cut. Page 1 gives one 3 Dec quote (12:06 New York), marked as not settled; nothing is computed from it.
- **ADP on 2 Dec:** $33 of Wednesday's $52 gain came before the 8:15 release (last bar before it: 8:10).
- **5-minute bars:** Yahoo labels a bar by its start, so "16:00" uses the bar 15:55, "13:30" 13:25 and "10:00" 09:55. The 25 Nov edition used bars five minutes later, so its stock-close figures differ slightly from the ones here.
- **Failed check:** GLD's daily NAV change against the bar that ends at 10:00 is 0.52 pp off on 1 Dec (limit 0.5, unchanged; 0.48 on 2 Dec). Gold moved $19 from the 9:55 to the 10:00 bar on 1 Dec, inside the London price-setting. With the bar that starts at 10:00, as in the 25 Nov edition, the gaps were at most 0.29, but that bar ends after the fixing started. The flows use shares x NAV and do not depend on this check. `build_note.py` accepts only this one failure.
- **Fed day:** the 1-week range ends with the 9 Dec settlement (13:30), half an hour before the Fed decision.
- **Copper check:** the first check, "silver, copper and WTI did not roll", failed on copper (0.08 pp against a limit of 0.05). The limit was kept; copper's switch is now removed.
- **27 Nov reconstruction:** a fit on data to 27 Nov, made on 3 Dec. It is not in `store/` and not in the live record.
- **Sources:** Morningstar and Mining.com pages could not be opened and are not used. Page 12 lists the sources; single-source items are labelled.

## News sources

- ISM manufacturing: https://www.ismworld.org/supply-management-news-and-reports/reports/ism-pmi-reports/pmi/november/
- JOLTS: https://www.bls.gov/news.release/archives/jolts_12012026.htm and https://pro.thestreet.com/market-commentary/job-openings-climb-to-highest-since-may-2024-as-layoffs-fall-to-28-month-low
- ADP: https://www.fxstreet.com/news/gold-rebounds-above-3-650-as-weak-us-adp-payrolls-data-tempers-rate-hike-bets-202612022315 ; payrolls consensus: https://abc7news.com/story/jobs-report-provide-snapshot-hiring-fed-weighs-interest-rate-hike/20113244/
- FedWatch (press, 2 Dec): https://moneymorning.com/2026/12/02/fed-not-shocking-50-basis-points-december-2026 ; https://ibtimes.com/stocks-mixed-nvidia-fed-rate-hike-expectations-3810449
- Kitco: https://www.kitco.com/news/article/2026-11-27/gold-climbs-above-3650-silver-surges-wall-street-rebounds-sharply-kitco-pm ; https://www.kitco.com/news/article/2026-11-30/gold-silver-end-november-lower-despite-hormuz-tensions-technology-led-stock ; https://kitco.com/news/article/2026-12-03/gold-rises-3765oz-after-ism-services-pmi-improves-558-november
- investingLive: https://investinglive.com/news/investinglive-americas-fx-news-wrap-30-nov-ai-stocks-lift-nasdaq-as-the-dollar-and-yields-rise/ ; Nation: https://www.nationthailand.com/business/trading-investment/40074121
- Monthly loss: https://247wallst.com/investing/2026/12/01/gold-and-silver-prices-just-fell-for-a-third-straight-month/ ; https://oilprice.com/Metals/Commodities/Gold-Posts-a-Third-Straight-Monthly-Loss-as-a-December-Fed-Hike-Looms.amp.html
- Oil (press, 1 Dec): https://journalarta.com/en/2026/12/01/oil-prices-face-renewed-supply-risk-as-attacks-threaten-hormuz-tankers/
- Stocks: https://www.bnnbloomberg.ca/markets/2026/12/02/us-futures-mixed-tech-sector-falls-ahead-of-appearance-by-nvidias-general-counsel-before-congress/ ; https://finance.yahoo.com/markets/live/stock-market-today-dow-sp-500-rise-nasdaq-falls-as-nvidia-shares-sink-185835779.html
- World Gold Council: https://www.gold.org/goldhub/gold-focus/2026/12/central-bank-gold-buying-marches-october
