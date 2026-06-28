# Output Inventory

All outputs are saved in `ttf_stress_test_outputs/`.

## CSV Outputs

### `backtest_daily_detailed.csv`

Rows: `252,480`

One row per test date, symbol, `lookback_years`, and `horizon_months`.

Contains the complete backtest trace:

- Date, symbol, and parameter combination.
- `close_today`, `close_yesterday`, and `actual_return`.
- Estimated stress bounds: `estimated_max_return` and `estimated_min_return`.
- `stress_range_width`.
- Positive, negative, and total breach errors.
- Positive, negative, and total breach flags.
- Number of historical returns used.
- Historical window start and end dates used.
- `min_history_date_used` and `max_history_date_used` for lookahead auditing.
- `is_valid_estimate` and `insufficient_history_flag`.
- Calendar-month fields for monthly analysis.

Interpretation:

Use this file for detailed audit work. It shows exactly what the model estimated for each date-symbol-parameter observation and whether the actual return breached the estimated stress bounds.

### `parameter_summary_metrics.csv`

Rows: `60`

One row per parameter combination.

Contains aggregate performance metrics for every combination of:

- `lookback_years = 1 to 5`
- `horizon_months = 1 to 12`

Important columns:

- `mean_breach_abs_error`: average miss size per valid observation.
- `total_breach_rate`: share of observations outside the stress bounds.
- `mean_excess_breach_size`: average breach size conditional on a breach.
- `coverage_ratio`: share of returns inside the estimated bounds.
- `avg_stress_range_width`: average width of the stress bounds.
- `weighted_rank_score`: final balanced score used for selection.
- `final_rank`: rank of the parameter combination, where `1` is best.

Interpretation:

Use this file to compare parameter combinations. The best final choice is the combination with the lowest `weighted_rank_score`, not necessarily only the lowest breach error.

### `symbol_level_metrics.csv`

Rows: `720`

One row per symbol and parameter combination.

Contains the same main backtest metrics as the parameter summary, but split by symbol.

Interpretation:

Use this file to check whether the selected parameter combination works consistently across nearby-month buckets such as `TFM.c.0`, `TFM.c.1`, and `TFM.c.10`. A good parameter should not perform well only because one or two symbols dominate the aggregate result.

### `monthly_metrics.csv`

Rows: `1,020`

One row per calendar month and parameter combination.

Contains the same main backtest metrics as the parameter summary, but split by `calendar_month`.

Interpretation:

Use this file to check seasonal robustness. It helps answer whether the model works across different test-period months or only in specific market periods.

### `best_parameter_selection.csv`

Rows: `4`

A concise comparison of the best parameter combination under four selection criteria:

- Best by `mean_breach_abs_error`
- Best by `total_breach_rate`
- Best by `mean_excess_breach_size`
- Best by `weighted_rank_score`

Interpretation:

Use this file to show whether the balanced-score winner agrees with single-metric winners. In the generated run, all four criteria select:

```text
lookback_years = 4
horizon_months = 3
```

### `data_cleaning_summary.csv`

Rows: `1`

Summarizes the input data cleaning step:

- Raw rows.
- Clean price rows.
- Valid return rows.
- Dropped bad dates or symbols.
- Dropped missing or non-positive closes.
- Duplicate date-symbol rows.
- Clean date range.
- Number of symbols.

Interpretation:

Use this file to document the data quality and the effect of cleaning before backtesting.

### `metric_definitions.csv`

Rows: `20`

Defines the main model metrics in plain English.

Interpretation:

Use this file as a data dictionary for the summary, symbol-level, and monthly metric files.

## Supporting Non-CSV Outputs

### `run_metadata.json`

Contains run settings such as:

- Input CSV path.
- Output folder.
- Backtest start and end dates.
- Parameter grids.
- `min_history_obs`.
- Selection weights.
- No-lookahead rule.

Interpretation:

Use this file to reproduce the run settings.

### `best_parameter_explanation.txt`

Contains a written explanation of the model, selected parameter combination, robustness checks, limitations, and possible improvements.

Interpretation:

Use this file as the narrative backup for the selected parameter choice.

## Chart Outputs

All charts are saved in `ttf_stress_test_outputs/charts/`.

### `01_heatmap_mean_breach_abs_error.png`

Heatmap of `mean_breach_abs_error` by `lookback_years` and `horizon_months`.

Interpretation:

Lower values are better. This shows which parameter combinations minimize average breach error.

### `02_heatmap_total_breach_rate.png`

Heatmap of `total_breach_rate` by `lookback_years` and `horizon_months`.

Interpretation:

Lower values are better. This shows how often actual returns fall outside the estimated stress bounds.

### `03_heatmap_mean_excess_breach_size.png`

Heatmap of `mean_excess_breach_size` by `lookback_years` and `horizon_months`.

Interpretation:

Lower values are better. This measures average miss size conditional on a breach.

### `04_heatmap_avg_stress_range_width.png`

Heatmap of `avg_stress_range_width` by `lookback_years` and `horizon_months`.

Interpretation:

Lower values indicate tighter stress bounds. This chart helps avoid selecting a parameter combination that only performs well because it is too conservative.

### `05_heatmap_weighted_rank_score.png`

Heatmap of the final weighted rank score. The selected best parameter combination is highlighted.

Interpretation:

Lower values are better. This is the primary chart for explaining the final parameter selection.

### `06_line_mean_breach_abs_error.png`

Line chart of `mean_breach_abs_error` against `horizon_months`, with one line per `lookback_years`.

Interpretation:

Use this to see how breach error changes as the seasonal window gets wider.

### `07_line_total_breach_rate.png`

Line chart of `total_breach_rate` against `horizon_months`, with one line per `lookback_years`.

Interpretation:

Use this to see how reliability changes as the seasonal window gets wider.

### `08_line_avg_stress_range_width.png`

Line chart of `avg_stress_range_width` against `horizon_months`, with one line per `lookback_years`.

Interpretation:

Use this to show the conservativeness cost of wider historical windows.

### `09_scatter_width_vs_breach_error.png`

Scatter plot with:

- X-axis: `avg_stress_range_width`
- Y-axis: `mean_breach_abs_error`

Each point is one parameter combination.

Interpretation:

Use this chart to explain the trade-off between tighter bounds and backtest accuracy.

### `10_scatter_breach_rate_vs_excess_size.png`

Scatter plot with:

- X-axis: `total_breach_rate`
- Y-axis: `mean_excess_breach_size`

Each point is one parameter combination.

Interpretation:

Use this chart to compare frequency of breaches against severity of breaches.

### `11_bar_top10_weighted_rank_score.png`

Bar chart comparing the top 10 parameter combinations by weighted rank score.

Interpretation:

Use this to show how close the selected combination is to the next-best alternatives.

### `12_symbol_mean_breach_abs_error.png`

Symbol-level bar chart of `mean_breach_abs_error` for the selected parameter combination.

Interpretation:

Use this to check whether breach error is concentrated in particular symbols.

### `13_symbol_total_breach_rate.png`

Symbol-level bar chart of `total_breach_rate` for the selected parameter combination.

Interpretation:

Use this to check whether breach frequency is concentrated in particular symbols.

### `14_monthly_mean_breach_abs_error.png`

Monthly bar chart of `mean_breach_abs_error` for the selected parameter combination.

Interpretation:

Use this to check whether breach error is concentrated in particular calendar months.

### `15_monthly_total_breach_rate.png`

Monthly bar chart of `total_breach_rate` for the selected parameter combination.

Interpretation:

Use this to check whether breach frequency is concentrated in particular calendar months.

### `16_timeseries_actual_vs_stress_bounds.png`

Time-series chart for selected symbols showing:

- `actual_return`
- `estimated_max_return`
- `estimated_min_return`

Interpretation:

Use this to visually inspect whether actual returns are contained within the estimated stress bounds through time.

### `17_timeseries_daily_breach_error.png`

Time-series chart of daily `total_breach_abs_error` for selected symbols.

Interpretation:

Use this to identify when breach errors occur and whether they cluster through time.

### `18_cumulative_breach_error.png`

Cumulative total breach absolute error for selected symbols.

Interpretation:

Use this to see how model misses accumulate over time and whether any symbol has persistent stress-bound failures.
