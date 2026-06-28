# Executive Summary

This project builds a Python backtest for a TTF seasonal stress-test model. The model estimates a daily upside and downside return stress for each nearby-month TTF symbol using historical same-season returns. The goal is to support a daily risk process where long positions are stressed with downside returns and short positions are stressed with upside returns.

The input data is `ttf_forward_curve_with_dates.csv`. The model uses `ts_event` as the date, `symbol` as the nearby-month contract bucket, and `close` as the price. Returns are calculated separately by symbol using:

```text
actual_return = close_today / close_yesterday - 1
```

The backtest period is `2025-01-01` to `2026-05-26`. The script tests `lookback_years` from `1` to `5` and `horizon_months` from `1` to `12`, giving `60` parameter combinations. For each test date, the model constructs seasonal historical windows in previous calendar years only. Each window is centered on the same calendar month/day as the test date, with plus/minus `horizon_months` around that anchor. The model uses only historical same-symbol returns with dates strictly before the current test date.

For each valid date-symbol-parameter observation, the estimated upside stress is the maximum return in the historical seasonal sample and the estimated downside stress is the minimum return in that sample. The model requires at least `30` historical return observations. If history is insufficient, the row is marked invalid for metric calculation.

The selected best parameter combination is:

```text
lookback_years = 4
horizon_months = 3
```

Main numerical evidence:

| Metric | Value |
|---|---:|
| Weighted rank score | 14.6250 |
| Final rank | 1 |
| Valid observations | 4,208 |
| Mean breach absolute error | 0.000000 |
| Total breach rate | 0.0000% |
| Mean excess breach size | 0.000000 |
| Average stress range width | 0.699662 |
| Median stress range width | 0.660921 |
| 95th percentile stress range width | 1.067781 |
| Coverage ratio | 100.0000% |

The best parameter combination is selected using a weighted rank score:

```text
40% mean_breach_abs_error
25% total_breach_rate
20% mean_excess_breach_size
15% avg_stress_range_width
```

This scoring framework balances accuracy, reliability, breach severity, and usefulness. Breach rate alone is insufficient because very wide stress ranges can reduce breaches while becoming too conservative for practical risk management. Stress range width is therefore included as a penalty for overly wide bounds.

The script generated detailed daily backtest results, parameter summary metrics, symbol-level metrics, monthly metrics, parameter-selection tables, and 18 charts. The most important selection visual is `05_heatmap_weighted_rank_score.png`, which highlights the selected `lookback_years = 4`, `horizon_months = 3` combination. The robustness charts show performance by symbol and by calendar month, while the time-series chart compares actual returns against estimated stress bounds.

Lookahead bias is explicitly controlled. The model uses previous calendar years only, caps every historical window at `current_test_date - 1 day`, records `max_history_date_used`, and asserts that no valid estimate uses current or future data. The generated audit found:

```text
lookahead_violations = 0
```

The model is transparent and presentation-ready, but it remains a historical extrema model. It does not yet include portfolio weights, cross-tenor correlation, intraday risk, liquidity effects, or regime detection. Useful next steps would be to convert return shocks into portfolio PnL, test quantile-based alternatives, add volatility-regime conditioning, and evaluate curve-level aggregation.
