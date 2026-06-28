# TTF Seasonal Stress-Testing & Daily P&L Bounds

A daily risk tool for the **ICE Dutch TTF natural-gas forward curve** (12 nearby
tenors, `TFM.c.0` … `TFM.c.11`). For every tenor and every day it estimates a
**two-sided daily-return band** — a **floor** (worst-case / max-loss return) and a
**ceiling** (best-case / max-win return) — then turns a trader's signed position
into a worst-case and best-case P&L in EUR, USD and SGD.

> The ceiling and floor that a single VaR number cannot give you: not "how bad is
> the 1% tail," but "what is the most this position can lose **and** make tomorrow,
> given what this time of year has historically looked like."

---

## 1. The idea

Classic VaR collapses a distribution into one downside quantile. This framework
instead bounds the **whole one-day move** on both sides, using **seasonal
historical analogues**:

- For a test date, pool the same-symbol daily returns from the **same calendar
  window** (±`horizon_months` around the same month/day) across the prior
  `lookback_years` years.
- The **floor** = min of that pool, the **ceiling** = max of that pool.
- Strict **no-look-ahead**: every window is capped at `test_date − 1 day`
  (audited, 0 violations).

A position is then stressed directly off the band:

```
Long  (+) :  worst = prev_close × position × floor_return     best = prev_close × position × ceiling_return
Short (−) :  worst = prev_close × position × ceiling_return   best = prev_close × position × floor_return
```

Long and short are **not** mirror images — the floor and ceiling are asymmetric.

## 2. The three models

All three share the seasonal-pool engine; they differ in **which historical days
are allowed into the pool**.

| Model                  | Pool rule                                                                             |          Breaches |  Avg range width |       vs Baseline |
| ---------------------- | ------------------------------------------------------------------------------------- | ----------------: | ---------------: | ----------------: |
| **Baseline**     | All same-season days (`lookback=4yr`, `horizon=±3mo`, global)                    | 0 / 4,208 (0.00%) |           0.6997 |                — |
| **RCSH-EXT**     | Same-season days**filtered to today's macro regime** (3 fundamental signals)    | 4 / 4,171 (0.10%) |           0.6193 |           −11.5% |
| **RCSH-COMB** ⭐ | Same-season days filtered by a**6-signal** composite regime (per-symbol params) | 0 / 4,171 (0.00%) | **0.5065** | **−27.6%** |

**RCSH-COMB is the recommended model.** It tags the 2021–22 energy crisis as
*stressed* via six signals, so those crisis returns are excluded from the calm /
neutral 2025–26 pools — giving materially tighter bounds while still never being
breached on the backtest.

### Regime signals

| #  | Signal                                       | Source                        | Bearish when             |
| -- | -------------------------------------------- | ----------------------------- | ------------------------ |
| S1 | EU LNG import-flow anomaly                   | QuantCube AIS bilateral trade | z < −1 (supply falling) |
| S2 | Geopolitical risk (RU 0.5 / QA 0.3 / NO 0.2) | QuantCube country-risk        | z > +1                   |
| S3 | EU electricity-demand anomaly                | ERA5 reanalysis               | z > +1                   |
| S4 | TTF realized vol (21d EWMA)                  | TTF prices                    | z > +1                   |
| S5 | EUA carbon momentum (30/90)                  | EUA spot                      | z > +1                   |
| S6 | Brent momentum (30/90)                       | Brent                         | z > +1                   |

S1–S3 are used by **RCSH-EXT**; **RCSH-COMB** adds S4–S6. Composite bearish score
0–6 → `calm (0–1) / neutral (2–4) / stressed (5–6)`.

## 3. The dashboard

A 4-tab **Streamlit** app that consumes the **precomputed model outputs only** —
no API calls, no engine recompute, so it always matches the presented results.

1. **Daily Risk & P&L** — pick a model and as-of date, enter a position book, get
   worst/best-case P&L in EUR/USD/SGD, a bounds band chart (with a Baseline↔COMB
   overlay), and a one-click **PDF daily report**.
2. **Why Today** — the day's regime, how the regime tightens the band vs baseline,
   and the matched-pool mechanics.
3. **Model Validation** — the 3-model comparison, per-tenor parameters, and the
   authoritative backtest charts.
4. **Methodology** — the bounds logic, the Position→P&L quadrants, and the signal table.

## 4. Repository layout

```
ttf-seasonal-stress-testing/
├── data/                                            # model inputs & raw signal data
│   ├── ttf_forward_curve_with_dates.csv                 # ICE Dutch TTF forward curve (12 tenors) — core input
│   ├── eurusd_eursgd_usdsgd_daily_2014_present.csv      # FX for multi-currency P&L
│   ├── H_ERA5_…_GamNT.csv                               # ERA5 EU electricity demand (signal S3)
│   ├── entsog_daily_flows_2014_present.csv              # ENTSOG pipeline gas flows
│   ├── LNGData_GIE_2014-01-01_2026-05-26.xlsx           # GIE LNG terminal send-out
│   ├── StorageData_GIE_2014-01-01_2026-05-26.xlsx       # GIE gas storage
│   ├── data_gpr_daily_recent.xls                        # geopolitical-risk index (recent)
│   └── data_gpr_export.xls                              # geopolitical-risk index (history)
├── baseline/
│   ├── ttf_stress_test_backtest.py                  # full engine: grid search + metrics + charts
│   ├── validation_playground.ipynb
│   ├── ttf_forward_curve_with_dates.csv             # local copy of the input curve
│   ├── ttf_stress_test_outputs/                     # backtest CSVs, metrics, run_metadata, charts/
│   ├── ppt_inputs/                                  # slide-ready CSVs + charts/
│   ├── model_methodology.md                         # methodology write-up
│   ├── executive_summary.md
│   ├── chart_explanations.md
│   ├── output_inventory.md
│   └── slide_outline.md
├── regime/
│   ├── RCSH-EXT Model.ipynb                         # 3-signal regime model (QuantCube via env vars)
│   ├── RCSH-COMB Model.ipynb                        # 6-signal regime model (recommended)
│   ├── RCSH-EXT Output/                             # bounds, params, grid, metrics, charts/
│   └── RCSH-COMB Output/
├── dashboard/
│   ├── app.py                                       # 4-tab Streamlit app
│   ├── data_loader.py                               # normalizes model outputs + FX + P&L
│   ├── report.py                                    # one-click PDF / HTML daily report
│   ├── test_app.py                                  # headless smoke test (streamlit AppTest)
│   ├── README.md
│   ├── requirements.txt
│   └── .streamlit/config.toml
├── requirements.txt
├── LICENSE
├── .gitignore
└── .gitattributes
```

## 5. Quick start

### Run the dashboard

```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```

The dashboard reads the bundled outputs in `baseline/outputs/` and `regime/*/`, so
it runs out of the box with no credentials or data downloads.

Smoke-test it headless:

```bash
python -m pytest dashboard/test_app.py        # or: python dashboard/test_app.py
```

### Re-run the baseline engine

```bash
python baseline/ttf_stress_test_backtest.py
```

Reads `data/ttf_forward_curve_with_dates.csv`, writes the full grid search,
metrics and charts to `baseline/outputs/`.

### Re-run the regime models

The regime notebooks document the signal construction. **RCSH-EXT** queries the
QuantCube API — supply credentials via environment variables (never hard-code them):

```bash
export QC_USERNAME=...        # Windows PowerShell:  $env:QC_USERNAME="..."
export QC_PASSWORD=...        #                      $env:QC_PASSWORD="..."
```

It also expects local ERA5 / EUA / Brent files (not redistributed here). The
**RCSH-COMB** 6-signal engine was run on the author's workstation; its full
outputs (bounds, parameters, metrics, charts) are included under
`regime/RCSH-COMB Output/`, which is what the dashboard and validation use.

## 6. Data sources

| Data                                             | Provider                |
| ------------------------------------------------ | ----------------------- |
| ICE Dutch TTF forward curve (12 tenors)          | Databento               |
| LNG import flows (AIS) & geopolitical-risk index | QuantCube               |
| EU electricity demand                            | ERA5 reanalysis (ECMWF) |
| EUA carbon, Brent crude                          | spot price series       |
| EUR/USD, EUR/SGD, USD/SGD                        | daily FX                |
