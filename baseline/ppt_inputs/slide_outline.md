# Stress-Test Backtest Presentation Outline

## Slide 1: Project Objective

Main message:

Build a daily TTF stress-test model that estimates upside and downside return shocks for nearby-month contracts using seasonal historical returns.

Suggested bullet points:

- Estimate daily stress bounds for each TTF nearby-month symbol.
- Backtest the bounds over `2025-01-01` to `2026-05-26`.
- Tune `lookback_years` and `horizon_months`.
- Select the best parameter combination using a balanced scoring framework.

Suggested chart or table:

- Small summary table with project objective, data period, symbols, and selected parameters.

Speaker notes:

This project is framed as a practical morning risk process. Before the trading day is complete, the model estimates plausible upside and downside return shocks using only historical information available before that date.

## Slide 2: Portfolio Stress-Test Problem

Main message:

The practical risk question is: how large could today's adverse TTF move be for each nearby tenor?

Suggested bullet points:

- TTF portfolios can contain exposure across multiple nearby-month contracts.
- Daily price moves can differ by tenor.
- A useful stress model should be date-specific and symbol-specific.
- The stress estimate should be available before observing the actual return.

Suggested chart or table:

- Table showing example symbols such as `TFM.c.0`, `TFM.c.1`, `TFM.c.2`.

Speaker notes:

The model does not assume one universal TTF shock. It estimates separate stress bounds by nearby-month bucket, because curve shape and tenor-specific volatility can matter for portfolio risk.

## Slide 3: Long and Short Exposure Logic

Main message:

Long positions are hurt by downside returns, while short positions are hurt by upside returns.

Suggested bullet points:

- Long position adverse move: price decreases.
- Short position adverse move: price increases.
- `estimated_min_return` is the downside stress for long exposure.
- `estimated_max_return` is the upside stress for short exposure.
- Both bounds are needed for a portfolio with mixed long and short positions.

Suggested chart or table:

- Two-column table: long exposure uses downside stress, short exposure uses upside stress.

Speaker notes:

The model estimates both directions because portfolio risk is directional. A long-only book mainly cares about lower-tail moves, while a short book mainly cares about upper-tail moves. A mixed portfolio needs both.

## Slide 4: Data and Return Calculation

Main message:

The model uses clean daily close prices by symbol and calculates returns within each symbol's own time series.

Suggested bullet points:

- Input file: `ttf_forward_curve_with_dates.csv`.
- Date column: `ts_event`.
- Price column: `close`.
- Symbol column: `symbol`.
- Return formula: `close_today / close_yesterday - 1`.
- Missing or non-positive close prices are dropped, not filled.

Suggested chart or table:

- Data cleaning summary from `data_cleaning_summary.csv`.

Speaker notes:

The return calculation is deliberately grouped by symbol. This avoids mixing tenors and ensures that `TFM.c.0` returns are calculated only from prior `TFM.c.0` observations.

## Slide 5: Seasonal Historical-Window Methodology

Main message:

Each test date uses same-season return observations from prior calendar years only.

Suggested bullet points:

- Anchor each historical window on the same month/day in a prior year.
- Use `horizon_months` before and after the anchor date.
- Use only same-symbol returns.
- Require at least `30` historical returns.
- Record historical window dates in the detailed output.

Suggested chart or table:

- Simple timeline diagram showing a test date and historical windows in prior years.

Speaker notes:

The seasonal idea is that gas markets can behave differently across the calendar year. A February risk estimate should be informed by prior February-centered windows rather than an arbitrary rolling sample.

## Slide 6: Parameter Tuning Framework

Main message:

The backtest evaluates 60 combinations of historical depth and seasonal-window width.

Suggested bullet points:

- `lookback_years`: tested from `1` to `5`.
- `horizon_months`: tested from `1` to `12`.
- Total combinations: `60`.
- Each combination is backtested across all test-period date-symbol observations.
- Invalid estimates are tracked when history is insufficient.

Suggested chart or table:

- Grid table showing `5 x 12` parameter search space.

Speaker notes:

The two parameters trade off relevance and sample size. More lookback years and wider horizons provide more observations, but may become less tailored to the current seasonal condition.

## Slide 7: Backtest Loss Function and Breach Metrics

Main message:

The model is evaluated by how often and how severely actual returns exceed the estimated stress bounds.

Suggested bullet points:

- Positive breach: `actual_return > estimated_max_return`.
- Negative breach: `actual_return < estimated_min_return`.
- Breach absolute error measures the size of the miss.
- Breach rate measures frequency.
- Stress range width measures conservativeness.
- Coverage ratio measures containment.

Suggested chart or table:

- Metric definitions table from `metric_definitions.csv`.

Speaker notes:

Breach rate alone is not enough. A model could avoid breaches by using extremely wide bounds, but that would be less useful for daily risk management. That is why the scoring also includes stress range width.

## Slide 8: Heatmap Comparison of Parameters

Main message:

Heatmaps show how model performance changes across `lookback_years` and `horizon_months`.

Suggested bullet points:

- Compare breach error, breach rate, excess breach size, and width.
- Lower values are preferred for the ranked metrics.
- The weighted-score heatmap summarizes the balanced choice.
- The selected cell is `lookback_years = 4`, `horizon_months = 3`.

Suggested chart or table:

- `05_heatmap_weighted_rank_score.png`.
- Optionally include `01_heatmap_mean_breach_abs_error.png`.

Speaker notes:

The weighted-score heatmap is the clearest selection visual. It shows that the selected combination has the best balanced score after considering accuracy, reliability, breach severity, and width.

## Slide 9: Final Selected Parameter Combination

Main message:

The final selected parameter combination is `lookback_years = 4` and `horizon_months = 3`.

Suggested bullet points:

- `weighted_rank_score`: `14.6250`.
- `mean_breach_abs_error`: `0.000000`.
- `total_breach_rate`: `0.0000%`.
- `mean_excess_breach_size`: `0.000000`.
- `avg_stress_range_width`: `0.699662`.
- `coverage_ratio`: `100.0000%`.
- Valid observations: `4,208`.

Suggested chart or table:

- `best_parameter_selection.csv` table.
- `11_bar_top10_weighted_rank_score.png`.

Speaker notes:

Several top combinations achieved zero breaches, so the final distinction comes from the balanced rank score and stress range width. The selected model keeps the same containment performance with a tighter stress range than wider alternatives.

## Slide 10: Robustness by Symbol and Month

Main message:

Robustness checks test whether the selected parameter works consistently across tenors and months.

Suggested bullet points:

- Symbol-level metrics show performance by nearby-month bucket.
- Monthly metrics show performance across the backtest calendar.
- Look for concentration of breach errors or breach rates.
- In the generated run, selected-parameter breach errors and breach rates are zero across the inspected symbol and month splits.

Suggested chart or table:

- `12_symbol_mean_breach_abs_error.png`.
- `13_symbol_total_breach_rate.png`.
- `14_monthly_mean_breach_abs_error.png`.
- `15_monthly_total_breach_rate.png`.

Speaker notes:

Aggregate performance can hide weak spots. These robustness charts are included so the professor can see whether the selected parameter is stable across curve tenors and seasonal periods.

## Slide 11: Example Actual Return vs Stress Bounds

Main message:

The time-series chart shows whether actual returns are visually contained by the estimated stress bounds.

Suggested bullet points:

- Plot actual return through time.
- Overlay estimated maximum return and estimated minimum return.
- Breach markers show dates where actual returns exceed the bounds.
- This visual connects the model output to daily risk monitoring.

Suggested chart or table:

- `16_timeseries_actual_vs_stress_bounds.png`.
- Optionally include `17_timeseries_daily_breach_error.png`.

Speaker notes:

This is the most intuitive chart for non-technical audiences. It shows how the model would have behaved day by day for selected nearby symbols.

## Slide 12: Limitations and Next Steps

Main message:

The model is a transparent historical stress framework, but it should be extended before being used as a full portfolio risk engine.

Suggested bullet points:

- Historical extrema may not capture unseen future shocks.
- The model does not yet aggregate portfolio weights.
- It treats symbols independently.
- It does not model regime shifts, intraday moves, liquidity, or transaction costs.
- Next steps: portfolio PnL integration, quantile alternatives, volatility-regime filters, curve correlation, and rolling selection.

Suggested chart or table:

- Limitations and improvements table.

Speaker notes:

The strength of the model is transparency and auditability. The main next step is to connect the return bounds to actual portfolio positions and evaluate stressed portfolio PnL directly.
