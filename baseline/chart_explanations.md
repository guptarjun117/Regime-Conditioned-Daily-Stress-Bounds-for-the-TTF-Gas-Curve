# Chart Explanations

This document explains every chart generated for the TTF stress-test backtest. Each chart explanation includes:

1. Purpose of the graph.
2. Description of the graph.
3. Main insights from the graph.

The selected best parameter combination is:

```text
lookback_years = 4
horizon_months = 3
```

Main selected-parameter evidence:

- `weighted_rank_score`: `14.6250`
- `mean_breach_abs_error`: `0.000000`
- `total_breach_rate`: `0.0000%`
- `mean_excess_breach_size`: `0.000000`
- `avg_stress_range_width`: `0.699662`
- `coverage_ratio`: `100.0000%`
- Valid observations: `4,208`

## 01_heatmap_mean_breach_abs_error.png

Purpose:

Show which `lookback_years` and `horizon_months` combinations minimize average breach error.

Description:

The x-axis is `horizon_months`, the y-axis is `lookback_years`, and each cell shows `mean_breach_abs_error`. Lower values are better. The red outline highlights the selected best parameter combination.

Insights:

- Mean breach absolute error ranges from `0.000000` to about `0.002417`.
- The error generally declines as more historical information is used.
- `lookback_years = 4` or `5` with `horizon_months >= 3` produces zero average breach error.
- The selected combination, `4 years` and `3 months`, is the first zero-error combination with a relatively narrower stress range than wider alternatives.

## 02_heatmap_total_breach_rate.png

Purpose:

Show how often actual returns breach the estimated stress bounds for each parameter combination.

Description:

The x-axis is `horizon_months`, the y-axis is `lookback_years`, and each cell shows `total_breach_rate`. Lower values are better. The selected combination is highlighted.

Insights:

- Total breach rate ranges from `0.0000%` to about `8.05%`.
- Shorter lookbacks, especially `lookback_years = 1` or `2`, produce more breaches.
- `lookback_years = 4` and `5` with `horizon_months >= 3` produce zero breaches.
- This supports the selected combination, but breach rate alone is not enough because very wide stress bounds can also reduce breaches.

## 03_heatmap_mean_excess_breach_size.png

Purpose:

Show the average severity of breaches when breaches occur.

Description:

The x-axis is `horizon_months`, the y-axis is `lookback_years`, and each cell shows `mean_excess_breach_size`. Lower values are better. A value of zero means no breach occurred for that parameter combination.

Insights:

- Mean excess breach size ranges from `0.000000` to about `0.053259`.
- The largest conditional breach severities occur in shorter-history settings.
- `lookback_years = 4` and `5` with `horizon_months >= 3` eliminate excess breach size because they have no breaches.
- The selected combination is part of the zero-excess-breach region.

## 04_heatmap_avg_stress_range_width.png

Purpose:

Show how conservative each parameter combination is.

Description:

The x-axis is `horizon_months`, the y-axis is `lookback_years`, and each cell shows `avg_stress_range_width`, calculated as:

```text
estimated_max_return - estimated_min_return
```

Lower width means tighter stress bounds.

Insights:

- Average stress range width ranges from about `0.128929` to `0.816754`.
- Width increases as `lookback_years` and `horizon_months` increase.
- Wider windows reduce breaches but can become too conservative.
- The selected combination has `avg_stress_range_width = 0.699662`, which is narrower than later zero-breach alternatives such as `4 years, 4 months` and `5 years, 4 months`.

## 05_heatmap_weighted_rank_score.png

Purpose:

Show the final balanced score used to select the best parameter combination.

Description:

The x-axis is `horizon_months`, the y-axis is `lookback_years`, and each cell shows `weighted_rank_score`. The score combines ranks for breach error, breach rate, excess breach size, and stress range width. Lower is better.

Insights:

- Weighted rank score ranges from `14.625` to `47.325`.
- The best score is at `lookback_years = 4`, `horizon_months = 3`.
- The worst-ranked combinations are short lookback windows such as `2 years, 2 months`.
- This chart is the main visual justification for the selected parameter choice.

## 06_line_mean_breach_abs_error.png

Purpose:

Show how average breach error changes as the seasonal window gets wider.

Description:

The x-axis is `horizon_months`, the y-axis is `mean_breach_abs_error`, and each line represents one `lookback_years` value.

Insights:

- Breach error declines as horizon width increases for shorter lookbacks.
- Longer lookbacks reach zero breach error earlier.
- The `4-year` and `5-year` lines reach zero at `horizon_months = 3`.
- This confirms that the selected combination achieves zero error without requiring a wider horizon.

## 07_line_total_breach_rate.png

Purpose:

Show how breach frequency changes as `horizon_months` increases.

Description:

The x-axis is `horizon_months`, the y-axis is `total_breach_rate`, and each line represents one `lookback_years` value.

Insights:

- Breach rates fall as more seasonal history is included.
- Short lookback windows have more frequent breaches.
- `lookback_years = 4` and `5` reach zero breach rate at `horizon_months = 3`.
- The selected parameter gives full backtest containment while avoiding unnecessarily wider horizons.

## 08_line_avg_stress_range_width.png

Purpose:

Show the conservativeness cost of increasing the seasonal window.

Description:

The x-axis is `horizon_months`, the y-axis is `avg_stress_range_width`, and each line represents one `lookback_years` value.

Insights:

- Stress range width increases as the seasonal window widens.
- The `4-year` and `5-year` lookbacks have materially wider bounds than shorter lookbacks.
- The selected `4-year, 3-month` choice is a balance point: it has zero breaches while avoiding the wider ranges created by larger horizons.

## 09_scatter_width_vs_breach_error.png

Purpose:

Show the trade-off between model usefulness and backtest accuracy.

Description:

Each point is one parameter combination. The x-axis is `avg_stress_range_width`, and the y-axis is `mean_breach_abs_error`. The selected best combination is labeled.

Insights:

- Narrower stress ranges tend to have higher breach error.
- Very wide ranges reduce or eliminate breach error but are less useful as tight daily stress estimates.
- The selected point is in the low-error region while avoiding the widest ranges.
- This chart explains why stress range width is included in the final score.

## 10_scatter_breach_rate_vs_excess_size.png

Purpose:

Show the relationship between breach frequency and breach severity.

Description:

Each point is one parameter combination. The x-axis is `total_breach_rate`, and the y-axis is `mean_excess_breach_size`. The selected best combination is labeled.

Insights:

- Short-history combinations have both more breaches and larger conditional breach sizes.
- Several longer-history combinations sit at zero breach rate and zero excess breach size.
- The selected combination is in the best region: zero frequency and zero severity.
- This supports the need for a balanced score to distinguish among multiple zero-breach candidates.

## 11_bar_top10_weighted_rank_score.png

Purpose:

Compare the top 10 parameter combinations by final weighted score.

Description:

The x-axis lists the top 10 parameter combinations. The y-axis shows `weighted_rank_score`, where lower is better.

Insights:

- The best combination is `4 years, 3 months` with score `14.625`.
- The next-best combination is `5 years, 3 months` with score `14.925`.
- Top candidates generally use `lookback_years = 4` or `5` and `horizon_months >= 3`.
- The ranking favors the selected combination because it achieves zero breaches with a narrower range than many later alternatives.

## 12_symbol_mean_breach_abs_error.png

Purpose:

Check whether the selected parameter combination has concentrated errors in specific symbols.

Description:

The x-axis lists symbols, and the y-axis shows `mean_breach_abs_error` for the selected parameter combination.

Insights:

- Every symbol has `mean_breach_abs_error = 0.000000`.
- This means no symbol generated breach error under the selected parameters.
- The selected model is not performing well only because of one dominant symbol; the zero-error result is consistent across symbols.

## 13_symbol_total_breach_rate.png

Purpose:

Check whether breach frequency is concentrated in specific symbols.

Description:

The x-axis lists symbols, and the y-axis shows `total_breach_rate` for the selected parameter combination.

Insights:

- Every symbol has `total_breach_rate = 0.0000%`.
- The selected bounds contain all valid actual returns across all 12 symbols in the test period.
- This supports symbol-level robustness for the selected parameter choice.

## 14_monthly_mean_breach_abs_error.png

Purpose:

Check whether model errors are concentrated in specific calendar months.

Description:

The x-axis lists calendar months in the backtest period, and the y-axis shows `mean_breach_abs_error` for the selected parameter combination.

Insights:

- Every calendar month has `mean_breach_abs_error = 0.000000`.
- The selected combination does not show a monthly cluster of breach errors.
- This supports seasonal robustness across the test period.

## 15_monthly_total_breach_rate.png

Purpose:

Check whether breach frequency varies by calendar month.

Description:

The x-axis lists calendar months, and the y-axis shows `total_breach_rate` for the selected parameter combination.

Insights:

- Every calendar month has `total_breach_rate = 0.0000%`.
- The selected model contains all valid returns in each month of the backtest period.
- This suggests the selected seasonal-window setting is stable across the tested seasonal periods.

## 16_timeseries_actual_vs_stress_bounds.png

Purpose:

Provide a compact visual example of actual returns versus estimated stress bounds.

Description:

This chart shows selected symbols, currently `TFM.c.0`, `TFM.c.1`, and `TFM.c.2`. For each symbol, the black line is `actual_return`, the red line is the daily upper return bound, and the blue line is the daily lower return bound.

Insights:

- Actual returns stay within the estimated upper and lower bounds for the selected examples.
- The bounds move over time as the seasonal historical windows change.
- The chart provides intuitive visual support for the zero-breach result.
- This is a compact overview; the full set of 12 individual symbol charts is provided separately.

## 17_timeseries_daily_breach_error.png

Purpose:

Show when daily breach errors occur for selected example symbols.

Description:

This chart plots `total_breach_abs_error` through time for selected symbols.

Insights:

- The selected parameter combination produces no breach errors for the plotted symbols.
- The flat zero pattern matches the summary metrics: zero breach rate and zero mean breach error.
- This chart is useful for quickly checking whether model failures cluster in time.

## 18_cumulative_breach_error.png

Purpose:

Show how breach errors accumulate through the backtest period.

Description:

This chart plots cumulative `total_breach_abs_error` for selected symbols.

Insights:

- The cumulative breach error remains flat because daily breach error is zero.
- There is no evidence of persistent model underestimation for the selected symbols.
- This reinforces that the selected bounds contained actual returns throughout the test period.

# Individual Symbol Return-Bound Charts

These 12 charts are saved in:

```text
ttf_stress_test_outputs/charts/all_symbol_return_bounds/
```

Each chart has the same purpose and structure:

Purpose:

Show, for one symbol, the daily actual return against the same-day upper and lower stress-return bounds during the test period.

Description:

The black line is `actual_return`, the red line is the daily upper return bound, and the blue line is the daily lower return bound. Each chart uses the selected parameter combination:

```text
lookback_years = 4
horizon_months = 3
```

Insights:

All 12 symbols have zero breaches under the selected parameter combination. The individual charts show that actual returns remain inside the estimated daily bounds for each symbol.

## return_bounds_TFM.c.0.png

Purpose:

Inspect daily stress containment for `TFM.c.0`.

Description:

The chart plots `TFM.c.0` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `364`
- Actual return range: `-18.69%` to `35.78%`
- Average upper bound: `35.19%`
- Average lower bound: `-24.96%`
- Breaches: `0`
- The symbol is contained by the selected bounds, including the large positive move in early 2026.

## return_bounds_TFM.c.1.png

Purpose:

Inspect daily stress containment for `TFM.c.1`.

Description:

The chart plots `TFM.c.1` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `364`
- Actual return range: `-18.42%` to `34.23%`
- Average upper bound: `35.30%`
- Average lower bound: `-25.21%`
- Breaches: `0`
- The nearby first deferred symbol is fully contained by the selected stress bounds.

## return_bounds_TFM.c.2.png

Purpose:

Inspect daily stress containment for `TFM.c.2`.

Description:

The chart plots `TFM.c.2` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `364`
- Actual return range: `-17.46%` to `31.61%`
- Average upper bound: `34.21%`
- Average lower bound: `-24.39%`
- Breaches: `0`
- The selected bounds remain wide enough for the observed upside and downside moves.

## return_bounds_TFM.c.3.png

Purpose:

Inspect daily stress containment for `TFM.c.3`.

Description:

The chart plots `TFM.c.3` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `363`
- Actual return range: `-16.43%` to `28.83%`
- Average upper bound: `33.67%`
- Average lower bound: `-30.48%`
- Breaches: `0`
- The lower bound is materially conservative relative to the observed downside moves.

## return_bounds_TFM.c.4.png

Purpose:

Inspect daily stress containment for `TFM.c.4`.

Description:

The chart plots `TFM.c.4` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `360`
- Actual return range: `-15.33%` to `24.92%`
- Average upper bound: `30.84%`
- Average lower bound: `-30.24%`
- Breaches: `0`
- The selected bounds comfortably contain both positive and negative realized moves.

## return_bounds_TFM.c.5.png

Purpose:

Inspect daily stress containment for `TFM.c.5`.

Description:

The chart plots `TFM.c.5` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `360`
- Actual return range: `-16.05%` to `21.85%`
- Average upper bound: `41.20%`
- Average lower bound: `-30.21%`
- Breaches: `0`
- The upside bound is noticeably conservative relative to observed positive returns.

## return_bounds_TFM.c.6.png

Purpose:

Inspect daily stress containment for `TFM.c.6`.

Description:

The chart plots `TFM.c.6` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `359`
- Actual return range: `-16.36%` to `23.21%`
- Average upper bound: `37.59%`
- Average lower bound: `-23.32%`
- Breaches: `0`
- The selected bounds contain the symbol while being less wide than some longer-tenor symbols.

## return_bounds_TFM.c.7.png

Purpose:

Inspect daily stress containment for `TFM.c.7`.

Description:

The chart plots `TFM.c.7` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `359`
- Actual return range: `-15.87%` to `21.98%`
- Average upper bound: `54.18%`
- Average lower bound: `-28.28%`
- Breaches: `0`
- The upper bound is very conservative for this tenor, contributing to the wider symbol-level stress range.

## return_bounds_TFM.c.8.png

Purpose:

Inspect daily stress containment for `TFM.c.8`.

Description:

The chart plots `TFM.c.8` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `357`
- Actual return range: `-16.54%` to `20.33%`
- Average upper bound: `53.68%`
- Average lower bound: `-29.56%`
- Breaches: `0`
- The model is highly conservative on the upside for this symbol.

## return_bounds_TFM.c.9.png

Purpose:

Inspect daily stress containment for `TFM.c.9`.

Description:

The chart plots `TFM.c.9` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `349`
- Actual return range: `-14.96%` to `15.08%`
- Average upper bound: `48.39%`
- Average lower bound: `-33.80%`
- Breaches: `0`
- The observed return range is much narrower than the estimated bounds, indicating conservative stress estimates.

## return_bounds_TFM.c.10.png

Purpose:

Inspect daily stress containment for `TFM.c.10`.

Description:

The chart plots `TFM.c.10` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `322`
- Actual return range: `-14.90%` to `14.97%`
- Average upper bound: `52.42%`
- Average lower bound: `-28.64%`
- Breaches: `0`
- The selected bounds are much wider than observed realized returns for this longer-tenor symbol.

## return_bounds_TFM.c.11.png

Purpose:

Inspect daily stress containment for `TFM.c.11`.

Description:

The chart plots `TFM.c.11` actual returns versus upper and lower same-day stress bounds.

Insights:

- Observations: `287`
- Actual return range: `-14.07%` to `16.57%`
- Average upper bound: `50.07%`
- Average lower bound: `-27.30%`
- Breaches: `0`
- This symbol has fewer valid observations than the nearest tenors, but the selected bounds still contain all observed returns.
