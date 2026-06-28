# Dashboard

4-tab Streamlit app for the TTF seasonal stress-test. It reads the **precomputed
model outputs** (`../baseline/outputs/`, `../regime/*/`) and the FX file in
`../data/` — no API calls, no recompute — and adds the live position → P&L layer.

## Run

```bash
pip install -r ../requirements.txt      # or: pip install -r requirements.txt
streamlit run app.py
```

Then open the URL Streamlit prints (default http://localhost:8501).

## Files

| File | Role |
|---|---|
| `app.py` | The 4 tabs: Daily Risk & P&L · Why Today · Model Validation · Methodology |
| `data_loader.py` | Normalizes the three models' CSVs to one schema; FX; `leg_pnl()` |
| `report.py` | Builds the downloadable PDF / HTML daily report (reportlab) |
| `test_app.py` | Headless smoke test via `streamlit.testing.v1.AppTest` |
| `.streamlit/config.toml` | Dark theme |

## Tab 1 P&L convention

```
Long  (+) :  worst = prev_close × position × floor_return
Short (−) :  worst = prev_close × position × ceiling_return
```

Worst/best are reported in EUR, USD and SGD. Tenors with no available bound for
the chosen model/date render as "—" and contribute 0 to the totals.

## Smoke test

```bash
python -m pytest test_app.py
```
