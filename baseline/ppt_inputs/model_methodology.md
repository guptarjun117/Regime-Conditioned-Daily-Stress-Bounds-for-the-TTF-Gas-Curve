# TTF Stress-Test Backtest Model Methodology

## Objective

The objective of the model is to estimate daily stress-return bounds for a TTF forward-curve portfolio. For each test date and nearby-month symbol, the model estimates:

- `estimated_max_return`: an upside stress return.
- `estimated_min_return`: a downside stress return.

These bounds can be used to stress long and short exposures. A long position is most exposed to downside moves, so the downside stress is most relevant. A short position is most exposed to upside moves, so the upside stress is most relevant.

The script then backtests these bounds over the test period and chooses the best `lookback_years` and `horizon_months` combination using a balanced ranking framework.

## Input Data Used

The script reads `ttf_forward_curve_with_dates.csv`.

The raw CSV contains these columns:

- `ts_event`
- `rtype`
- `publisher_id`
- `instrument_id`
- `open`
- `high`
- `low`
- `close`
- `volume`
- `symbol`

The model uses:

- `ts_event` as the trading date.
- `symbol` as the nearby-month contract bucket, for example `TFM.c.0`, `TFM.c.1`, and `TFM.c.2`.
- `close` as the price used for return calculation.

Cleaning rules:

- Convert `ts_event` to a normalized date.
- Convert `close` to numeric.
- Drop rows with missing dates, missing symbols, missing close prices, or non-positive close prices.
- Drop duplicate date-symbol rows, keeping the last row.
- Sort by `symbol` and `date`.
- Do not fill missing prices.

Observed cleaning summary from the generated run:

- Raw rows: `22,900`
- Clean price rows: `18,041`
- Valid return rows: `18,029`
- Dropped missing or non-positive closes: `4,859`
- Duplicate date-symbol rows: `0`
- Clean date range: `2018-12-27` to `2026-05-26`
- Symbol count: `12`

## Daily Return Calculation

Daily returns are calculated separately by symbol after sorting by date:

```text
actual_return = close_today / close_yesterday - 1
```

The `close_yesterday` value is the previous available clean close for the same symbol. The first observation for each symbol has no previous close, so it is excluded from valid return observations.

## Seasonal Historical Window Construction

For each test date, symbol, `lookback_years`, and `horizon_months`, the model constructs seasonal windows in prior calendar years.

For a test date `D`, each historical year is:

```text
D.year - 1, D.year - 2, ..., D.year - lookback_years
```

For each historical year:

```text
anchor_date = same month/day as D in the historical year
window_start = anchor_date - horizon_months
window_end = anchor_date + horizon_months
```

The script uses `pandas.DateOffset(months=horizon_months)` for the month shift. If the test date is February 29 and the historical year is not a leap year, the anchor date is mapped to the last day of February.

Only same-symbol historical returns are used. For example, `TFM.c.2` is estimated using only historical returns for `TFM.c.2`.

## How `lookback_years` Works

`lookback_years` controls how many previous calendar years are used.

The script tests:

```text
1, 2, 3, 4, 5
```

Example:

- If the test date is `2025-02-19` and `lookback_years = 5`, the model uses windows anchored in `2024`, `2023`, `2022`, `2021`, and `2020`.
- If `lookback_years = 3`, it uses `2024`, `2023`, and `2022`.

More lookback years increase the historical sample size, but can include older regimes that may be less relevant.

## How `horizon_months` Works

`horizon_months` controls the width of the seasonal window around the same calendar date in prior years.

The script tests:

```text
1, 2, 3, ..., 12
```

Example:

If the test date is `2025-02-19` and `horizon_months = 1`, each historical window is roughly:

```text
January 19 to March 19 in each prior year
```

A smaller horizon is more seasonally focused. A larger horizon gives more observations but may become less seasonally precise and may create wider stress ranges.

## Estimated Maximum and Minimum Returns

For each date-symbol-parameter row, the model collects all valid historical same-symbol daily returns inside the seasonal windows.

If the number of historical returns is less than `MIN_HISTORY_OBS`, the estimate is marked invalid:

```text
MIN_HISTORY_OBS = 30
```

For valid estimates:

```text
estimated_max_return = maximum historical return in the seasonal sample
estimated_min_return = minimum historical return in the seasonal sample
stress_range_width = estimated_max_return - estimated_min_return
```

The model is therefore an extrema-based historical stress model.

## Positive and Negative Breach Errors

For each actual return:

Positive breach error:

```text
if actual_return > 0 and actual_return > estimated_max_return:
    positive_breach_abs_error = abs(actual_return - estimated_max_return)
else:
    positive_breach_abs_error = 0
```

Negative breach error:

```text
if actual_return < 0 and actual_return < estimated_min_return:
    negative_breach_abs_error = abs(actual_return - estimated_min_return)
else:
    negative_breach_abs_error = 0
```

Total breach error:

```text
total_breach_abs_error = positive_breach_abs_error + negative_breach_abs_error
```

This separates upside stress failures from downside stress failures.

## Exported Metrics

The script exports parameter-level, symbol-level, and monthly-level metrics.

Main metrics include:

- `number_of_observations`
- `number_of_skipped_insufficient_history`
- `positive_return_observations`
- `negative_return_observations`
- `mean_breach_abs_error`
- `mean_positive_breach_abs_error`
- `mean_negative_breach_abs_error`
- `positive_breach_count`
- `negative_breach_count`
- `total_breach_count`
- `positive_breach_rate`
- `negative_breach_rate`
- `total_breach_rate`
- `coverage_ratio`
- `avg_stress_range_width`
- `median_stress_range_width`
- `p95_stress_range_width`
- `mean_excess_breach_size`
- `positive_mean_excess_breach_size`
- `negative_mean_excess_breach_size`
- `worst_positive_breach`
- `worst_negative_breach`
- `worst_total_breach`
- `avg_historical_returns_used`
- `min_historical_returns_used`

Parameter-summary metrics also include:

- `mean_breach_abs_error_rank`
- `total_breach_rate_rank`
- `mean_excess_breach_size_rank`
- `avg_stress_range_width_rank`
- `weighted_rank_score`
- `final_rank`

## Best Parameter Selection

The model tests all combinations of:

```text
lookback_years = 1 to 5
horizon_months = 1 to 12
```

This gives `60` parameter combinations.

The selected best combination is chosen using a weighted rank score:

```text
weighted_rank_score =
    0.40 * rank(mean_breach_abs_error)
  + 0.25 * rank(total_breach_rate)
  + 0.20 * rank(mean_excess_breach_size)
  + 0.15 * rank(avg_stress_range_width)
```

Lower ranks are better. The final selected combination is the row with the lowest `weighted_rank_score`.

The selected parameter combination from the generated run is:

```text
lookback_years = 4
horizon_months = 3
```

Main evidence:

- `weighted_rank_score`: `14.6250`
- `mean_breach_abs_error`: `0.000000`
- `total_breach_rate`: `0.0000%`
- `mean_excess_breach_size`: `0.000000`
- `avg_stress_range_width`: `0.699662`
- `median_stress_range_width`: `0.660921`
- `p95_stress_range_width`: `1.067781`
- `coverage_ratio`: `100.0000%`
- Valid observations: `4,208`

The chosen combination is not selected only because it avoids breaches. It also ranks well on stress-range width, so it avoids choosing a wider parameter combination when a tighter one gives the same breach performance.

## How Lookahead Bias Is Avoided

The script avoids lookahead bias in several ways:

1. Historical windows are anchored only in previous calendar years.
2. Every historical window end is capped at `current_test_date - 1 day`.
3. Each valid estimate is built from historical returns with dates strictly before the current test date.
4. The detailed output records `min_history_date_used` and `max_history_date_used`.
5. The script asserts that `max_history_date_used < date` for every valid estimate.

The generated output audit found:

```text
lookahead_violations = 0
```

## Limitations

- The model uses historical extrema, so it can miss events more severe than the historical seasonal sample.
- It treats each nearby-month symbol independently and does not model cross-tenor correlation.
- It does not apply portfolio weights or convert returns into portfolio PnL.
- It uses previous available close rather than requiring calendar-adjacent closes.
- It does not distinguish between structural market regimes.
- It does not model intraday risk, liquidity, bid-ask effects, or execution costs.
- Wider windows can produce conservative bounds that reduce breaches but may be less useful for daily decision-making.
- The selected run had zero breaches for several top combinations, so stress-range width becomes important for distinguishing useful bounds.

## Possible Improvements

- Add portfolio weights and calculate stressed long/short PnL directly.
- Add tenor-correlation and curve-level aggregation.
- Compare extrema-based bounds with quantile-based bounds such as 1st and 99th percentiles.
- Add volatility-regime filters.
- Add rolling out-of-sample parameter selection.
- Add separate long-book and short-book risk reports.
- Add holiday/calendar controls for return gaps.
- Add confidence intervals or bootstrap stability analysis.
- Compare against parametric VaR, filtered historical simulation, and scenario-based stress tests.
