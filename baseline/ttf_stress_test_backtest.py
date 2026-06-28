"""
TTF seasonal stress-test backtest.

This script loads a raw TTF forward-curve CSV, estimates seasonal historical
return stress bounds, backtests all lookback/horizon combinations, exports
detailed CSVs, and saves charts for parameter selection.

The estimation logic is intentionally strict about lookahead bias: for every
test date and symbol, historical returns are filtered to dates strictly before
the test date.
"""

from __future__ import annotations

import json
import math
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:
    import seaborn as sns
except ImportError:  # pragma: no cover - matplotlib fallback still works.
    sns = None


# ---------------------------------------------------------------------------
# User-adjustable settings
# ---------------------------------------------------------------------------

INPUT_CSV = Path("ttf_forward_curve_with_dates.csv")
OUTPUT_DIR = Path("ttf_stress_test_outputs")

BACKTEST_START = pd.Timestamp("2025-01-01")
BACKTEST_END = pd.Timestamp("2026-05-26")

LOOKBACK_YEARS_GRID = range(1, 6)
HORIZON_MONTHS_GRID = range(1, 13)

MIN_HISTORY_OBS = 30

SELECTION_WEIGHTS = {
    "mean_breach_abs_error": 0.40,
    "total_breach_rate": 0.25,
    "mean_excess_breach_size": 0.20,
    "avg_stress_range_width": 0.15,
}

SELECTED_SYMBOLS_FOR_CHARTS = ["TFM.c.0", "TFM.c.1", "TFM.c.2"]


REQUIRED_OUTPUT_CSVS = {
    "backtest_daily_detailed": "backtest_daily_detailed.csv",
    "parameter_summary_metrics": "parameter_summary_metrics.csv",
    "symbol_level_metrics": "symbol_level_metrics.csv",
    "monthly_metrics": "monthly_metrics.csv",
    "best_parameter_selection": "best_parameter_selection.csv",
}


@dataclass(frozen=True)
class CleanDataReport:
    raw_rows: int
    clean_price_rows: int
    return_rows: int
    dropped_bad_date_or_symbol: int
    dropped_missing_or_nonpositive_close: int
    duplicate_date_symbol_rows: int
    date_min: str
    date_max: str
    symbol_count: int


def natural_symbol_key(symbol: str) -> tuple[str, int | str]:
    """Sort TFM.c.0, TFM.c.1, ..., TFM.c.11 in tenor order."""
    match = re.search(r"^(.*?\.c\.)(\d+)$", str(symbol))
    if match:
        return match.group(1), int(match.group(2))
    return str(symbol), str(symbol)


def fmt_date(value: pd.Timestamp | np.datetime64 | None) -> str:
    if value is None or pd.isna(value):
        return ""
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def safe_div(numerator: float, denominator: float) -> float:
    if denominator == 0 or pd.isna(denominator):
        return np.nan
    return float(numerator) / float(denominator)


def make_anchor_date(current_date: pd.Timestamp, historical_year: int) -> pd.Timestamp:
    """Use same month/day in a historical year; map Feb 29 to Feb 28 if needed."""
    try:
        return pd.Timestamp(
            year=historical_year,
            month=current_date.month,
            day=current_date.day,
        )
    except ValueError:
        month_start = pd.Timestamp(year=historical_year, month=current_date.month, day=1)
        return month_start + pd.offsets.MonthEnd(0)


def load_and_clean_data(input_csv: Path) -> tuple[pd.DataFrame, CleanDataReport]:
    if not input_csv.exists():
        raise FileNotFoundError(f"Input CSV not found: {input_csv.resolve()}")

    raw = pd.read_csv(input_csv)
    raw.columns = [str(col).strip() for col in raw.columns]

    if "date" in raw.columns:
        date_col = "date"
    elif "ts_event" in raw.columns:
        date_col = "ts_event"
    else:
        raise ValueError("The CSV must contain either a 'date' column or a 'ts_event' column.")

    required_cols = {date_col, "symbol", "close"}
    missing = sorted(required_cols.difference(raw.columns))
    if missing:
        raise ValueError(f"The CSV is missing required column(s): {missing}")

    df = raw.copy()
    df["date"] = (
        pd.to_datetime(df[date_col], errors="coerce", utc=True)
        .dt.tz_convert(None)
        .dt.normalize()
    )
    df["symbol"] = df["symbol"].astype(str).str.strip()
    df["close"] = pd.to_numeric(df["close"], errors="coerce")

    bad_date_or_symbol = df["date"].isna() | df["symbol"].eq("") | df["symbol"].eq("nan")
    missing_or_nonpositive_close = df["close"].isna() | (df["close"] <= 0)
    duplicate_date_symbol = int(df.loc[~bad_date_or_symbol].duplicated(["date", "symbol"]).sum())

    clean = df.loc[~bad_date_or_symbol & ~missing_or_nonpositive_close, ["date", "symbol", "close"]]
    clean = clean.drop_duplicates(["date", "symbol"], keep="last")
    clean = clean.sort_values(["symbol", "date"]).reset_index(drop=True)

    clean["close_yesterday"] = clean.groupby("symbol")["close"].shift(1)
    clean["previous_date"] = clean.groupby("symbol")["date"].shift(1)
    clean["actual_return"] = clean["close"] / clean["close_yesterday"] - 1.0

    returns = clean.loc[
        clean["close_yesterday"].notna()
        & np.isfinite(clean["actual_return"])
        & (clean["close_yesterday"] > 0),
        ["date", "symbol", "close", "close_yesterday", "previous_date", "actual_return"],
    ].copy()
    returns = returns.rename(columns={"close": "close_today"})
    returns = returns.sort_values(["symbol", "date"]).reset_index(drop=True)

    report = CleanDataReport(
        raw_rows=len(raw),
        clean_price_rows=len(clean),
        return_rows=len(returns),
        dropped_bad_date_or_symbol=int(bad_date_or_symbol.sum()),
        dropped_missing_or_nonpositive_close=int(missing_or_nonpositive_close.sum()),
        duplicate_date_symbol_rows=duplicate_date_symbol,
        date_min=fmt_date(clean["date"].min()),
        date_max=fmt_date(clean["date"].max()),
        symbol_count=int(clean["symbol"].nunique()),
    )

    return returns, report


def build_symbol_histories(returns_df: pd.DataFrame) -> dict[str, dict[str, np.ndarray]]:
    histories: dict[str, dict[str, np.ndarray]] = {}
    for symbol, group in returns_df.groupby("symbol", sort=False):
        ordered = group.sort_values("date").reset_index(drop=True)
        histories[symbol] = {
            "dates": ordered["date"].to_numpy(dtype="datetime64[ns]"),
            "returns": ordered["actual_return"].to_numpy(dtype=float),
        }
    return histories


def merge_index_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not ranges:
        return []
    ranges = sorted((lo, hi) for lo, hi in ranges if hi > lo)
    merged: list[tuple[int, int]] = []
    for lo, hi in ranges:
        if not merged or lo > merged[-1][1]:
            merged.append((lo, hi))
        else:
            prev_lo, prev_hi = merged[-1]
            merged[-1] = (prev_lo, max(prev_hi, hi))
    return merged


def build_seasonal_window_cache(
    test_dates: Iterable[pd.Timestamp],
    lookback_years_grid: Iterable[int],
    horizon_months_grid: Iterable[int],
) -> dict[tuple[pd.Timestamp, int, int], list[tuple[np.datetime64, np.datetime64, str, str]]]:
    """Precompute no-lookahead seasonal window boundaries for speed and auditability."""
    cache: dict[
        tuple[pd.Timestamp, int, int],
        list[tuple[np.datetime64, np.datetime64, str, str]],
    ] = {}
    unique_dates = sorted(pd.Timestamp(date) for date in pd.to_datetime(list(test_dates)).unique())

    for current_date in unique_dates:
        for lookback_years in lookback_years_grid:
            for horizon_months in horizon_months_grid:
                windows: list[tuple[np.datetime64, np.datetime64, str, str]] = []
                for year_offset in range(1, lookback_years + 1):
                    historical_year = current_date.year - year_offset
                    anchor = make_anchor_date(current_date, historical_year)
                    window_start = (anchor - pd.DateOffset(months=horizon_months)).normalize()
                    window_end = (anchor + pd.DateOffset(months=horizon_months)).normalize()

                    effective_end = min(window_end, current_date - pd.Timedelta(days=1))
                    if effective_end < window_start:
                        continue

                    windows.append(
                        (
                            np.datetime64(window_start.to_datetime64()),
                            np.datetime64(effective_end.to_datetime64()),
                            fmt_date(window_start),
                            fmt_date(effective_end),
                        )
                    )
                cache[(current_date, lookback_years, horizon_months)] = windows

    return cache


def estimate_seasonal_bounds(
    current_date: pd.Timestamp,
    symbol_history: dict[str, np.ndarray],
    seasonal_windows: list[tuple[np.datetime64, np.datetime64, str, str]],
    min_history_obs: int,
) -> dict[str, object]:
    dates = symbol_history["dates"]
    returns = symbol_history["returns"]
    current_date = pd.Timestamp(current_date)

    index_ranges: list[tuple[int, int]] = []
    effective_window_starts: list[str] = []
    effective_window_ends: list[str] = []

    for window_start, effective_end, start_label, end_label in seasonal_windows:
        lo = int(np.searchsorted(dates, window_start, side="left"))
        hi = int(np.searchsorted(dates, effective_end, side="right"))

        if hi > lo:
            index_ranges.append((lo, hi))
            effective_window_starts.append(start_label)
            effective_window_ends.append(end_label)

    merged_ranges = merge_index_ranges(index_ranges)
    history_count = int(sum(hi - lo for lo, hi in merged_ranges))

    if history_count < min_history_obs:
        return {
            "estimated_max_return": np.nan,
            "estimated_min_return": np.nan,
            "stress_range_width": np.nan,
            "number_of_historical_returns_used": history_count,
            "historical_window_start_dates_used": ";".join(effective_window_starts),
            "historical_window_end_dates_used": ";".join(effective_window_ends),
            "min_history_date_used": "",
            "max_history_date_used": "",
            "is_valid_estimate": False,
            "insufficient_history_flag": True,
        }

    historical_returns = np.concatenate([returns[lo:hi] for lo, hi in merged_ranges])
    min_history_date = dates[merged_ranges[0][0]]
    max_history_date = dates[merged_ranges[-1][1] - 1]
    if pd.Timestamp(max_history_date) >= current_date:
        raise AssertionError("Lookahead guard failed: historical data includes current/future date.")

    estimated_max = float(np.nanmax(historical_returns))
    estimated_min = float(np.nanmin(historical_returns))

    return {
        "estimated_max_return": estimated_max,
        "estimated_min_return": estimated_min,
        "stress_range_width": estimated_max - estimated_min,
        "number_of_historical_returns_used": history_count,
        "historical_window_start_dates_used": ";".join(effective_window_starts),
        "historical_window_end_dates_used": ";".join(effective_window_ends),
        "min_history_date_used": fmt_date(min_history_date),
        "max_history_date_used": fmt_date(max_history_date),
        "is_valid_estimate": True,
        "insufficient_history_flag": False,
    }


def run_backtest(
    returns_df: pd.DataFrame,
    lookback_years_grid: Iterable[int],
    horizon_months_grid: Iterable[int],
    min_history_obs: int,
) -> pd.DataFrame:
    histories = build_symbol_histories(returns_df)
    test_df = returns_df.loc[
        (returns_df["date"] >= BACKTEST_START) & (returns_df["date"] <= BACKTEST_END)
    ].copy()

    if test_df.empty:
        raise ValueError(
            f"No valid return observations found in backtest period "
            f"{fmt_date(BACKTEST_START)} to {fmt_date(BACKTEST_END)}."
        )

    records: list[dict[str, object]] = []
    symbols = sorted(test_df["symbol"].unique(), key=natural_symbol_key)
    test_rows_by_symbol = {
        symbol: group.sort_values("date").reset_index(drop=True)
        for symbol, group in test_df.groupby("symbol", sort=False)
    }
    window_cache = build_seasonal_window_cache(
        test_df["date"].unique(),
        lookback_years_grid,
        horizon_months_grid,
    )

    for lookback_years in lookback_years_grid:
        for horizon_months in horizon_months_grid:
            for symbol in symbols:
                symbol_tests = test_rows_by_symbol[symbol]
                symbol_history = histories[symbol]

                for row in symbol_tests.itertuples(index=False):
                    seasonal_windows = window_cache[(pd.Timestamp(row.date), lookback_years, horizon_months)]
                    estimate = estimate_seasonal_bounds(
                        current_date=row.date,
                        symbol_history=symbol_history,
                        seasonal_windows=seasonal_windows,
                        min_history_obs=min_history_obs,
                    )
                    actual_return = float(row.actual_return)

                    if estimate["is_valid_estimate"]:
                        estimated_max = float(estimate["estimated_max_return"])
                        estimated_min = float(estimate["estimated_min_return"])
                        positive_breach = bool(actual_return > 0 and actual_return > estimated_max)
                        negative_breach = bool(actual_return < 0 and actual_return < estimated_min)
                        positive_error = abs(actual_return - estimated_max) if positive_breach else 0.0
                        negative_error = abs(actual_return - estimated_min) if negative_breach else 0.0
                        total_error = positive_error + negative_error
                        total_breach = positive_breach or negative_breach
                    else:
                        positive_breach = np.nan
                        negative_breach = np.nan
                        positive_error = np.nan
                        negative_error = np.nan
                        total_error = np.nan
                        total_breach = np.nan

                    records.append(
                        {
                            "date": row.date,
                            "symbol": symbol,
                            "lookback_years": lookback_years,
                            "horizon_months": horizon_months,
                            "close_today": float(row.close_today),
                            "close_yesterday": float(row.close_yesterday),
                            "previous_date": row.previous_date,
                            "actual_return": actual_return,
                            "estimated_max_return": estimate["estimated_max_return"],
                            "estimated_min_return": estimate["estimated_min_return"],
                            "stress_range_width": estimate["stress_range_width"],
                            "positive_breach_abs_error": positive_error,
                            "negative_breach_abs_error": negative_error,
                            "total_breach_abs_error": total_error,
                            "positive_breach_flag": positive_breach,
                            "negative_breach_flag": negative_breach,
                            "total_breach_flag": total_breach,
                            "number_of_historical_returns_used": estimate[
                                "number_of_historical_returns_used"
                            ],
                            "historical_window_start_dates_used": estimate[
                                "historical_window_start_dates_used"
                            ],
                            "historical_window_end_dates_used": estimate[
                                "historical_window_end_dates_used"
                            ],
                            "min_history_date_used": estimate["min_history_date_used"],
                            "max_history_date_used": estimate["max_history_date_used"],
                            "is_valid_estimate": estimate["is_valid_estimate"],
                            "insufficient_history_flag": estimate["insufficient_history_flag"],
                        }
                    )

    detailed = pd.DataFrame.from_records(records)
    if not detailed.empty:
        detailed["date"] = pd.to_datetime(detailed["date"])
        detailed["previous_date"] = pd.to_datetime(detailed["previous_date"])

    lookahead_mask = (
        detailed["is_valid_estimate"]
        & detailed["max_history_date_used"].ne("")
        & (pd.to_datetime(detailed["max_history_date_used"]) >= detailed["date"])
    )
    if bool(lookahead_mask.any()):
        raise AssertionError("Lookahead audit failed in detailed backtest results.")

    return detailed


def calculate_metrics(detailed_df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for key, all_group in detailed_df.groupby(group_cols, dropna=False, sort=True):
        key_tuple = key if isinstance(key, tuple) else (key,)
        row = dict(zip(group_cols, key_tuple))
        valid = all_group.loc[all_group["is_valid_estimate"].astype(bool)].copy()
        n = int(len(valid))
        skipped = int((~all_group["is_valid_estimate"].astype(bool)).sum())

        if n == 0:
            row.update(
                {
                    "number_of_observations": 0,
                    "number_of_skipped_insufficient_history": skipped,
                    "positive_return_observations": 0,
                    "negative_return_observations": 0,
                    "mean_breach_abs_error": np.nan,
                    "mean_positive_breach_abs_error": np.nan,
                    "mean_negative_breach_abs_error": np.nan,
                    "positive_breach_count": 0,
                    "negative_breach_count": 0,
                    "total_breach_count": 0,
                    "positive_breach_rate": np.nan,
                    "negative_breach_rate": np.nan,
                    "total_breach_rate": np.nan,
                    "coverage_ratio": np.nan,
                    "avg_stress_range_width": np.nan,
                    "median_stress_range_width": np.nan,
                    "p95_stress_range_width": np.nan,
                    "mean_excess_breach_size": np.nan,
                    "positive_mean_excess_breach_size": np.nan,
                    "negative_mean_excess_breach_size": np.nan,
                    "worst_positive_breach": np.nan,
                    "worst_negative_breach": np.nan,
                    "worst_total_breach": np.nan,
                    "avg_historical_returns_used": np.nan,
                    "min_historical_returns_used": np.nan,
                }
            )
            rows.append(row)
            continue

        positive_obs = int((valid["actual_return"] > 0).sum())
        negative_obs = int((valid["actual_return"] < 0).sum())
        positive_breach_count = int(valid["positive_breach_flag"].sum())
        negative_breach_count = int(valid["negative_breach_flag"].sum())
        total_breach_count = int(valid["total_breach_flag"].sum())

        positive_errors = valid["positive_breach_abs_error"].astype(float)
        negative_errors = valid["negative_breach_abs_error"].astype(float)
        total_errors = valid["total_breach_abs_error"].astype(float)
        widths = valid["stress_range_width"].astype(float)

        breached = valid.loc[valid["total_breach_flag"].astype(bool), "total_breach_abs_error"]
        positive_breached = valid.loc[
            valid["positive_breach_flag"].astype(bool), "positive_breach_abs_error"
        ]
        negative_breached = valid.loc[
            valid["negative_breach_flag"].astype(bool), "negative_breach_abs_error"
        ]

        coverage = (
            (valid["actual_return"] >= valid["estimated_min_return"])
            & (valid["actual_return"] <= valid["estimated_max_return"])
        ).mean()

        row.update(
            {
                "number_of_observations": n,
                "number_of_skipped_insufficient_history": skipped,
                "positive_return_observations": positive_obs,
                "negative_return_observations": negative_obs,
                "mean_breach_abs_error": float(total_errors.sum() / n),
                "mean_positive_breach_abs_error": float(positive_errors.sum() / n),
                "mean_negative_breach_abs_error": float(negative_errors.sum() / n),
                "positive_breach_count": positive_breach_count,
                "negative_breach_count": negative_breach_count,
                "total_breach_count": total_breach_count,
                "positive_breach_rate": safe_div(positive_breach_count, positive_obs),
                "negative_breach_rate": safe_div(negative_breach_count, negative_obs),
                "total_breach_rate": safe_div(total_breach_count, n),
                "coverage_ratio": float(coverage),
                "avg_stress_range_width": float(widths.mean()),
                "median_stress_range_width": float(widths.median()),
                "p95_stress_range_width": float(widths.quantile(0.95)),
                "mean_excess_breach_size": float(breached.mean()) if len(breached) else 0.0,
                "positive_mean_excess_breach_size": (
                    float(positive_breached.mean()) if len(positive_breached) else 0.0
                ),
                "negative_mean_excess_breach_size": (
                    float(negative_breached.mean()) if len(negative_breached) else 0.0
                ),
                "worst_positive_breach": float(positive_errors.max()),
                "worst_negative_breach": float(negative_errors.max()),
                "worst_total_breach": float(total_errors.max()),
                "avg_historical_returns_used": float(
                    valid["number_of_historical_returns_used"].mean()
                ),
                "min_historical_returns_used": int(
                    valid["number_of_historical_returns_used"].min()
                ),
            }
        )
        rows.append(row)

    return pd.DataFrame(rows)


def add_weighted_rank_score(summary: pd.DataFrame, weights: dict[str, float]) -> pd.DataFrame:
    ranked = summary.copy()
    missing_metrics = [metric for metric in weights if metric not in ranked.columns]
    if missing_metrics:
        raise ValueError(f"Cannot rank; missing metric columns: {missing_metrics}")

    weight_sum = sum(weights.values())
    if not math.isclose(weight_sum, 1.0):
        weights = {key: value / weight_sum for key, value in weights.items()}

    ranked["weighted_rank_score"] = 0.0
    for metric, weight in weights.items():
        rank_col = f"{metric}_rank"
        ranked[rank_col] = ranked[metric].rank(method="average", ascending=True, na_option="bottom")
        ranked["weighted_rank_score"] += weight * ranked[rank_col]

    ranked["final_rank"] = ranked["weighted_rank_score"].rank(method="dense", ascending=True).astype(int)
    ranked = ranked.sort_values(
        ["final_rank", "weighted_rank_score", "mean_breach_abs_error", "total_breach_rate"]
    ).reset_index(drop=True)
    return ranked


def select_best_parameters(summary: pd.DataFrame) -> pd.DataFrame:
    criteria = [
        ("Best by mean_breach_abs_error", "mean_breach_abs_error"),
        ("Best by total_breach_rate", "total_breach_rate"),
        ("Best by mean_excess_breach_size", "mean_excess_breach_size"),
        ("Best by weighted_rank_score", "weighted_rank_score"),
    ]
    rows: list[dict[str, object]] = []
    for label, metric in criteria:
        best = summary.sort_values(
            [metric, "weighted_rank_score", "mean_breach_abs_error", "avg_stress_range_width"],
            ascending=[True, True, True, True],
        ).iloc[0]
        rows.append(
            {
                "selection_basis": label,
                "metric_used": metric,
                "metric_value": best[metric],
                "lookback_years": int(best["lookback_years"]),
                "horizon_months": int(best["horizon_months"]),
                "weighted_rank_score": best["weighted_rank_score"],
                "final_rank": int(best["final_rank"]),
                "mean_breach_abs_error": best["mean_breach_abs_error"],
                "total_breach_rate": best["total_breach_rate"],
                "mean_excess_breach_size": best["mean_excess_breach_size"],
                "avg_stress_range_width": best["avg_stress_range_width"],
                "coverage_ratio": best["coverage_ratio"],
            }
        )
    return pd.DataFrame(rows)


def save_csv_outputs(
    output_dir: Path,
    detailed: pd.DataFrame,
    summary: pd.DataFrame,
    symbol_metrics: pd.DataFrame,
    monthly_metrics: pd.DataFrame,
    best_selection: pd.DataFrame,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    detailed.to_csv(output_dir / REQUIRED_OUTPUT_CSVS["backtest_daily_detailed"], index=False)
    summary.to_csv(output_dir / REQUIRED_OUTPUT_CSVS["parameter_summary_metrics"], index=False)
    symbol_metrics.to_csv(output_dir / REQUIRED_OUTPUT_CSVS["symbol_level_metrics"], index=False)
    monthly_metrics.to_csv(output_dir / REQUIRED_OUTPUT_CSVS["monthly_metrics"], index=False)
    best_selection.to_csv(output_dir / REQUIRED_OUTPUT_CSVS["best_parameter_selection"], index=False)


def setup_chart_style() -> None:
    if sns is not None:
        sns.set_theme(style="whitegrid", context="talk")
    else:
        plt.style.use("seaborn-v0_8-whitegrid")


def annotate_best(ax: plt.Axes, best_lb: int, best_horizon: int) -> None:
    ax.annotate(
        f"Selected best\nLB={best_lb}, H={best_horizon}",
        xy=(best_horizon, best_lb),
        xytext=(8, 8),
        textcoords="offset points",
        fontsize=9,
        color="#8b0000",
        weight="bold",
    )


def save_heatmap(
    summary: pd.DataFrame,
    metric: str,
    title: str,
    output_path: Path,
    best_lb: int,
    best_horizon: int,
    fmt: str = ".4f",
    annot_size: int = 8,
) -> None:
    pivot = summary.pivot(index="lookback_years", columns="horizon_months", values=metric)
    fig, ax = plt.subplots(figsize=(16, 7.2))

    if sns is not None:
        sns.heatmap(
            pivot,
            annot=True,
            fmt=fmt,
            cmap="viridis_r",
            linewidths=0.5,
            linecolor="white",
            square=False,
            annot_kws={"fontsize": annot_size, "ha": "center", "va": "center"},
            cbar_kws={"label": metric},
            ax=ax,
        )
    else:
        image = ax.imshow(pivot.values, cmap="viridis_r", aspect="auto")
        fig.colorbar(image, ax=ax, label=metric)
        ax.set_xticks(np.arange(len(pivot.columns)), labels=pivot.columns)
        ax.set_yticks(np.arange(len(pivot.index)), labels=pivot.index)
        for row_idx, lb in enumerate(pivot.index):
            for col_idx, horizon in enumerate(pivot.columns):
                ax.text(
                    col_idx,
                    row_idx,
                    format(pivot.loc[lb, horizon], fmt.replace(".", "")),
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=8,
                )

    x_pos = list(pivot.columns).index(best_horizon)
    y_pos = list(pivot.index).index(best_lb)
    ax.add_patch(
        plt.Rectangle(
            (x_pos, y_pos),
            1,
            1,
            fill=False,
            edgecolor="#e41a1c",
            linewidth=4,
        )
    )
    ax.set_title(title)
    ax.set_xlabel("horizon_months")
    ax.set_ylabel("lookback_years")
    ax.tick_params(axis="both", labelsize=11)
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def save_line_chart(
    summary: pd.DataFrame,
    metric: str,
    title: str,
    ylabel: str,
    output_path: Path,
    best_lb: int,
    best_horizon: int,
) -> None:
    fig, ax = plt.subplots(figsize=(12.5, 6.5))
    for lookback_years, group in summary.groupby("lookback_years"):
        group = group.sort_values("horizon_months")
        ax.plot(
            group["horizon_months"],
            group[metric],
            marker="o",
            linewidth=2,
            label=f"{lookback_years}y lookback",
        )
    best_value = summary.loc[
        (summary["lookback_years"] == best_lb) & (summary["horizon_months"] == best_horizon),
        metric,
    ].iloc[0]
    ax.scatter([best_horizon], [best_value], s=160, c="#e41a1c", edgecolor="white", zorder=5)
    annotate_best(ax, best_lb, best_horizon)
    ax.set_title(title)
    ax.set_xlabel("horizon_months")
    ax.set_ylabel(ylabel)
    ax.set_xticks(sorted(summary["horizon_months"].unique()))
    ax.legend(title="Lookback")
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def save_scatter_chart(
    summary: pd.DataFrame,
    x_metric: str,
    y_metric: str,
    title: str,
    xlabel: str,
    ylabel: str,
    output_path: Path,
    best_lb: int,
    best_horizon: int,
) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 7))
    scatter = ax.scatter(
        summary[x_metric],
        summary[y_metric],
        c=summary["weighted_rank_score"],
        cmap="viridis_r",
        s=95,
        alpha=0.85,
        edgecolor="white",
        linewidth=0.7,
    )
    best = summary.loc[
        (summary["lookback_years"] == best_lb) & (summary["horizon_months"] == best_horizon)
    ].iloc[0]
    ax.scatter(
        [best[x_metric]],
        [best[y_metric]],
        s=260,
        c="#e41a1c",
        marker="*",
        edgecolor="white",
        linewidth=1.2,
        zorder=5,
    )
    ax.annotate(
        f"Selected best\nLB={best_lb}, H={best_horizon}",
        xy=(best[x_metric], best[y_metric]),
        xytext=(12, 12),
        textcoords="offset points",
        fontsize=10,
        color="#8b0000",
        weight="bold",
    )
    cbar = fig.colorbar(scatter, ax=ax)
    cbar.set_label("weighted_rank_score")
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def save_top10_bar(summary: pd.DataFrame, output_path: Path) -> None:
    top10 = summary.sort_values("weighted_rank_score").head(10).copy()
    top10["parameter"] = top10.apply(
        lambda row: f"LB={int(row['lookback_years'])}, H={int(row['horizon_months'])}",
        axis=1,
    )

    fig, ax = plt.subplots(figsize=(12, 6.5))
    colors = ["#e41a1c" if idx == top10.index[0] else "#4c78a8" for idx in top10.index]
    ax.bar(top10["parameter"], top10["weighted_rank_score"], color=colors)
    ax.set_title("Top 10 Parameter Combinations by Weighted Rank Score")
    ax.set_xlabel("Parameter combination")
    ax.set_ylabel("weighted_rank_score, lower is better")
    ax.tick_params(axis="x", rotation=35)
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def save_symbol_bar(
    symbol_metrics: pd.DataFrame,
    best_lb: int,
    best_horizon: int,
    metric: str,
    title: str,
    ylabel: str,
    output_path: Path,
) -> None:
    data = symbol_metrics.loc[
        (symbol_metrics["lookback_years"] == best_lb)
        & (symbol_metrics["horizon_months"] == best_horizon)
    ].copy()
    data = data.sort_values("symbol", key=lambda series: series.map(natural_symbol_key))

    fig, ax = plt.subplots(figsize=(12.5, 6.5))
    ax.bar(data["symbol"], data[metric], color="#4c78a8")
    ax.set_title(title)
    ax.set_xlabel("symbol")
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", rotation=35)
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def save_monthly_bar(
    monthly_metrics: pd.DataFrame,
    best_lb: int,
    best_horizon: int,
    metric: str,
    title: str,
    ylabel: str,
    output_path: Path,
) -> None:
    data = monthly_metrics.loc[
        (monthly_metrics["lookback_years"] == best_lb)
        & (monthly_metrics["horizon_months"] == best_horizon)
    ].copy()
    data = data.sort_values("calendar_month")

    fig, ax = plt.subplots(figsize=(14, 6.5))
    ax.bar(data["calendar_month"], data[metric], color="#59a14f")
    ax.set_title(title)
    ax.set_xlabel("calendar_month")
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def choose_symbols_for_timeseries(detailed: pd.DataFrame, requested_symbols: list[str]) -> list[str]:
    available = sorted(detailed["symbol"].dropna().unique(), key=natural_symbol_key)
    chosen = [symbol for symbol in requested_symbols if symbol in available]
    if chosen:
        return chosen[:3]
    return available[:3]


def save_return_bounds_timeseries(
    best_daily: pd.DataFrame,
    symbols: list[str],
    output_path: Path,
) -> None:
    fig, axes = plt.subplots(len(symbols), 1, figsize=(14, 4.1 * len(symbols)), sharex=True)
    if len(symbols) == 1:
        axes = [axes]
    for ax, symbol in zip(axes, symbols):
        data = best_daily.loc[best_daily["symbol"] == symbol].sort_values("date")
        ax.plot(data["date"], data["actual_return"], label="actual_return", color="#333333", linewidth=1.1)
        ax.plot(
            data["date"],
            data["estimated_max_return"],
            label="estimated_max_return",
            color="#d62728",
            linewidth=1.0,
        )
        ax.plot(
            data["date"],
            data["estimated_min_return"],
            label="estimated_min_return",
            color="#1f77b4",
            linewidth=1.0,
        )
        breaches = data.loc[data["total_breach_flag"].astype(bool)]
        ax.scatter(
            breaches["date"],
            breaches["actual_return"],
            color="#ff7f0e",
            s=18,
            label="breach",
            zorder=4,
        )
        ax.axhline(0, color="#888888", linewidth=0.8)
        ax.set_title(f"{symbol}: Actual Return vs Estimated Stress Bounds")
        ax.set_ylabel("daily return")
        ax.legend(loc="upper left", ncols=4, fontsize=8)
    axes[-1].set_xlabel("date")
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("_")


def save_all_symbol_return_bound_charts(
    best_daily: pd.DataFrame,
    output_dir: Path,
    best_lb: int,
    best_horizon: int,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    symbols = sorted(best_daily["symbol"].dropna().unique(), key=natural_symbol_key)

    for symbol in symbols:
        data = best_daily.loc[best_daily["symbol"] == symbol].sort_values("date")
        if data.empty:
            continue

        fig, ax = plt.subplots(figsize=(14, 6.8))
        ax.plot(
            data["date"],
            data["actual_return"],
            label="actual_return",
            color="#333333",
            linewidth=1.15,
        )
        ax.plot(
            data["date"],
            data["estimated_max_return"],
            label="daily upper return bound",
            color="#d62728",
            linewidth=1.25,
        )
        ax.plot(
            data["date"],
            data["estimated_min_return"],
            label="daily lower return bound",
            color="#1f77b4",
            linewidth=1.25,
        )

        breaches = data.loc[data["total_breach_flag"].astype(bool)]
        if not breaches.empty:
            ax.scatter(
                breaches["date"],
                breaches["actual_return"],
                color="#ff7f0e",
                s=24,
                label="breach",
                zorder=4,
            )

        ax.axhline(0, color="#888888", linewidth=0.85)
        ax.set_title(
            f"{symbol}: Actual Daily Return vs Same-Day Stress Bounds "
            f"(LB={best_lb}, H={best_horizon})"
        )
        ax.set_xlabel("date")
        ax.set_ylabel("daily return")
        ax.legend(loc="upper left", ncols=4, fontsize=9)
        fig.tight_layout()
        fig.savefig(
            output_dir / f"return_bounds_{safe_filename(symbol)}.png",
            dpi=180,
        )
        plt.close(fig)


def save_breach_timeseries(best_daily: pd.DataFrame, symbols: list[str], output_path: Path) -> None:
    fig, axes = plt.subplots(len(symbols), 1, figsize=(14, 3.8 * len(symbols)), sharex=True)
    if len(symbols) == 1:
        axes = [axes]
    for ax, symbol in zip(axes, symbols):
        data = best_daily.loc[best_daily["symbol"] == symbol].sort_values("date")
        ax.bar(data["date"], data["total_breach_abs_error"], color="#f28e2b", width=1.6)
        ax.set_title(f"{symbol}: Daily Total Breach Absolute Error")
        ax.set_ylabel("breach abs error")
    axes[-1].set_xlabel("date")
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def save_cumulative_breach_timeseries(
    best_daily: pd.DataFrame,
    symbols: list[str],
    output_path: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(14, 6.5))
    for symbol in symbols:
        data = best_daily.loc[best_daily["symbol"] == symbol].sort_values("date").copy()
        data["cumulative_total_breach_abs_error"] = data["total_breach_abs_error"].fillna(0).cumsum()
        ax.plot(
            data["date"],
            data["cumulative_total_breach_abs_error"],
            linewidth=2,
            label=symbol,
        )
    ax.set_title("Cumulative Total Breach Absolute Error for Selected Symbols")
    ax.set_xlabel("date")
    ax.set_ylabel("cumulative breach abs error")
    ax.legend(title="symbol")
    fig.tight_layout()
    fig.savefig(output_path, dpi=180)
    plt.close(fig)


def save_all_charts(
    output_dir: Path,
    summary: pd.DataFrame,
    symbol_metrics: pd.DataFrame,
    monthly_metrics: pd.DataFrame,
    detailed: pd.DataFrame,
    best_lb: int,
    best_horizon: int,
) -> None:
    charts_dir = output_dir / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)
    setup_chart_style()

    save_heatmap(
        summary,
        "mean_breach_abs_error",
        "Mean Breach Absolute Error by Parameter Combination",
        charts_dir / "01_heatmap_mean_breach_abs_error.png",
        best_lb,
        best_horizon,
        fmt=".2e",
        annot_size=7,
    )
    save_heatmap(
        summary,
        "total_breach_rate",
        "Total Breach Rate by Parameter Combination",
        charts_dir / "02_heatmap_total_breach_rate.png",
        best_lb,
        best_horizon,
        fmt=".3f",
    )
    save_heatmap(
        summary,
        "mean_excess_breach_size",
        "Mean Excess Breach Size by Parameter Combination",
        charts_dir / "03_heatmap_mean_excess_breach_size.png",
        best_lb,
        best_horizon,
        fmt=".3f",
        annot_size=8,
    )
    save_heatmap(
        summary,
        "avg_stress_range_width",
        "Average Stress Range Width by Parameter Combination",
        charts_dir / "04_heatmap_avg_stress_range_width.png",
        best_lb,
        best_horizon,
        fmt=".3f",
        annot_size=8,
    )
    save_heatmap(
        summary,
        "weighted_rank_score",
        "Weighted Rank Score by Parameter Combination",
        charts_dir / "05_heatmap_weighted_rank_score.png",
        best_lb,
        best_horizon,
        fmt=".2f",
    )
    save_line_chart(
        summary,
        "mean_breach_abs_error",
        "Mean Breach Absolute Error vs Horizon Months",
        "mean_breach_abs_error",
        charts_dir / "06_line_mean_breach_abs_error.png",
        best_lb,
        best_horizon,
    )
    save_line_chart(
        summary,
        "total_breach_rate",
        "Total Breach Rate vs Horizon Months",
        "total_breach_rate",
        charts_dir / "07_line_total_breach_rate.png",
        best_lb,
        best_horizon,
    )
    save_line_chart(
        summary,
        "avg_stress_range_width",
        "Average Stress Range Width vs Horizon Months",
        "avg_stress_range_width",
        charts_dir / "08_line_avg_stress_range_width.png",
        best_lb,
        best_horizon,
    )
    save_scatter_chart(
        summary,
        "avg_stress_range_width",
        "mean_breach_abs_error",
        "Trade-off: Stress Range Width vs Breach Error",
        "avg_stress_range_width",
        "mean_breach_abs_error",
        charts_dir / "09_scatter_width_vs_breach_error.png",
        best_lb,
        best_horizon,
    )
    save_scatter_chart(
        summary,
        "total_breach_rate",
        "mean_excess_breach_size",
        "Trade-off: Breach Rate vs Excess Breach Size",
        "total_breach_rate",
        "mean_excess_breach_size",
        charts_dir / "10_scatter_breach_rate_vs_excess_size.png",
        best_lb,
        best_horizon,
    )
    save_top10_bar(summary, charts_dir / "11_bar_top10_weighted_rank_score.png")
    save_symbol_bar(
        symbol_metrics,
        best_lb,
        best_horizon,
        "mean_breach_abs_error",
        "Selected Parameter: Mean Breach Absolute Error by Symbol",
        "mean_breach_abs_error",
        charts_dir / "12_symbol_mean_breach_abs_error.png",
    )
    save_symbol_bar(
        symbol_metrics,
        best_lb,
        best_horizon,
        "total_breach_rate",
        "Selected Parameter: Total Breach Rate by Symbol",
        "total_breach_rate",
        charts_dir / "13_symbol_total_breach_rate.png",
    )
    save_monthly_bar(
        monthly_metrics,
        best_lb,
        best_horizon,
        "mean_breach_abs_error",
        "Selected Parameter: Mean Breach Absolute Error by Calendar Month",
        "mean_breach_abs_error",
        charts_dir / "14_monthly_mean_breach_abs_error.png",
    )
    save_monthly_bar(
        monthly_metrics,
        best_lb,
        best_horizon,
        "total_breach_rate",
        "Selected Parameter: Total Breach Rate by Calendar Month",
        "total_breach_rate",
        charts_dir / "15_monthly_total_breach_rate.png",
    )

    best_daily = detailed.loc[
        (detailed["lookback_years"] == best_lb)
        & (detailed["horizon_months"] == best_horizon)
        & detailed["is_valid_estimate"].astype(bool)
    ].copy()
    symbols = choose_symbols_for_timeseries(best_daily, SELECTED_SYMBOLS_FOR_CHARTS)

    save_return_bounds_timeseries(
        best_daily,
        symbols,
        charts_dir / "16_timeseries_actual_vs_stress_bounds.png",
    )
    save_breach_timeseries(
        best_daily,
        symbols,
        charts_dir / "17_timeseries_daily_breach_error.png",
    )
    save_cumulative_breach_timeseries(
        best_daily,
        symbols,
        charts_dir / "18_cumulative_breach_error.png",
    )
    save_all_symbol_return_bound_charts(
        best_daily,
        charts_dir / "all_symbol_return_bounds",
        best_lb,
        best_horizon,
    )


def build_metric_definitions() -> pd.DataFrame:
    rows = [
        ("mean_breach_abs_error", "Average miss size per valid observation, counting zero when there is no breach."),
        ("mean_positive_breach_abs_error", "Positive-side breach error divided by all valid observations."),
        ("mean_negative_breach_abs_error", "Negative-side breach error divided by all valid observations."),
        ("positive_breach_count", "Count of positive returns above estimated_max_return."),
        ("negative_breach_count", "Count of negative returns below estimated_min_return."),
        ("total_breach_count", "Positive plus negative breach count."),
        ("positive_breach_rate", "Positive breaches divided by positive-return observations."),
        ("negative_breach_rate", "Negative breaches divided by negative-return observations."),
        ("total_breach_rate", "Total breaches divided by all valid observations."),
        ("coverage_ratio", "Share of actual returns lying between estimated_min_return and estimated_max_return."),
        ("avg_stress_range_width", "Mean width of estimated_max_return minus estimated_min_return."),
        ("median_stress_range_width", "Median stress range width."),
        ("p95_stress_range_width", "95th percentile stress range width."),
        ("mean_excess_breach_size", "Average total breach error conditional on a breach."),
        ("positive_mean_excess_breach_size", "Average positive breach error conditional on positive breach."),
        ("negative_mean_excess_breach_size", "Average negative breach error conditional on negative breach."),
        ("worst_positive_breach", "Largest positive breach absolute error."),
        ("worst_negative_breach", "Largest negative breach absolute error."),
        ("worst_total_breach", "Largest breach absolute error on either side."),
        ("weighted_rank_score", "Weighted sum of metric ranks; lower is better."),
    ]
    return pd.DataFrame(rows, columns=["metric", "meaning"])


def build_explanation(
    output_dir: Path,
    report: CleanDataReport,
    summary: pd.DataFrame,
    symbol_metrics: pd.DataFrame,
    monthly_metrics: pd.DataFrame,
    best_selection: pd.DataFrame,
    best_lb: int,
    best_horizon: int,
) -> str:
    best = summary.loc[
        (summary["lookback_years"] == best_lb) & (summary["horizon_months"] == best_horizon)
    ].iloc[0]
    best_symbol = symbol_metrics.loc[
        (symbol_metrics["lookback_years"] == best_lb)
        & (symbol_metrics["horizon_months"] == best_horizon)
    ].copy()
    best_month = monthly_metrics.loc[
        (monthly_metrics["lookback_years"] == best_lb)
        & (monthly_metrics["horizon_months"] == best_horizon)
    ].copy()

    worst_symbol_error = best_symbol.sort_values("mean_breach_abs_error", ascending=False).iloc[0]
    worst_symbol_rate = best_symbol.sort_values("total_breach_rate", ascending=False).iloc[0]
    worst_month_error = best_month.sort_values("mean_breach_abs_error", ascending=False).iloc[0]
    worst_month_rate = best_month.sort_values("total_breach_rate", ascending=False).iloc[0]

    metric_definitions = build_metric_definitions()
    metric_table = metric_definitions.to_string(index=False)
    selection_table = best_selection.to_string(index=False)

    explanation = f"""
    TTF seasonal stress-test backtest explanation

    Data and cleaning
    - Raw rows loaded: {report.raw_rows:,}
    - Clean price rows after dropping bad dates/symbols and missing/non-positive closes: {report.clean_price_rows:,}
    - Valid return rows: {report.return_rows:,}
    - Date coverage after cleaning: {report.date_min} to {report.date_max}
    - Symbol count: {report.symbol_count}

    What the model is doing
    For each valid test-period date-symbol return, the model estimates an upside stress
    return and a downside stress return from historical same-symbol daily returns. The
    upside estimate is the maximum historical return in the seasonal windows; the
    downside estimate is the minimum historical return in those windows.

    No-lookahead construction
    For a test date, the model anchors windows in the previous calendar years only.
    For each historical anchor year, horizon_months means plus/minus N months around
    the same calendar month/day. Every candidate historical return is then filtered
    to date < current test date. The output includes min_history_date_used and
    max_history_date_used, and the script asserts that no valid row uses current or
    future data.

    Why lookback_years matters
    More lookback years usually add more regimes and observations, which can reduce
    noisy stress estimates. Too much lookback can also include stale regimes that are
    less relevant to current TTF dynamics.

    Why horizon_months matters
    A narrow horizon keeps the estimate seasonally tight, while a wider horizon gives
    more observations and may capture nearby seasonal volatility. Very wide horizons
    can become less seasonal and can create overly conservative bounds.

    Why breach absolute error matters
    Breach absolute error measures how badly the stress estimate failed when the
    actual return exceeded the estimated bounds. This is more informative than a
    simple hit/miss flag because it penalizes large misses.

    Why breach rate alone is insufficient
    A parameter can reduce breaches by making the stress range very wide. That may
    look reliable but be too conservative for a useful daily PnL stress estimate.

    Why stress range width matters
    The stress range width is estimated_max_return - estimated_min_return. It is a
    usefulness penalty: tighter bounds are preferred when breach performance is
    comparable, because they avoid choosing an overly blunt stress model.

    Selected best parameter combination
    - lookback_years: {best_lb}
    - horizon_months: {best_horizon}
    - weighted_rank_score: {best['weighted_rank_score']:.4f}
    - final_rank: {int(best['final_rank'])}
    - mean_breach_abs_error: {best['mean_breach_abs_error']:.6f}
    - total_breach_rate: {best['total_breach_rate']:.4%}
    - mean_excess_breach_size: {best['mean_excess_breach_size']:.6f}
    - avg_stress_range_width: {best['avg_stress_range_width']:.6f}
    - coverage_ratio: {best['coverage_ratio']:.4%}

    The selected combination is best because it has the lowest balanced weighted rank
    score across breach error, breach rate, excess breach size, and stress range width.
    The heatmaps and trade-off scatter plots in {output_dir / 'charts'} show whether
    that choice is driven by one metric or by a balanced trade-off.

    Alternative winners
    {selection_table}

    Robustness across symbols
    For the selected combination, the highest symbol-level mean_breach_abs_error is
    {worst_symbol_error['mean_breach_abs_error']:.6f} on {worst_symbol_error['symbol']}.
    The highest symbol-level total_breach_rate is {worst_symbol_rate['total_breach_rate']:.4%}
    on {worst_symbol_rate['symbol']}. Use charts 12 and 13 to inspect whether any tenor
    bucket is materially less stable than the rest.

    Robustness across months
    For the selected combination, the highest monthly mean_breach_abs_error is
    {worst_month_error['mean_breach_abs_error']:.6f} in {worst_month_error['calendar_month']}.
    The highest monthly total_breach_rate is {worst_month_rate['total_breach_rate']:.4%}
    in {worst_month_rate['calendar_month']}. Use charts 14 and 15 to inspect seasonal
    weak spots.

    Limitations
    This is a historical extrema model, so it can miss stress events outside the
    historical seasonal sample. It treats nearby symbols independently and does not
    model cross-tenor portfolio correlation, liquidity, intraday moves, or structural
    regime changes. Missing close prices are not filled; returns are calculated from
    the previous available close for the same symbol.

    Possible improvements
    Add portfolio weights and correlation-aware aggregation, test quantile-based
    bounds alongside min/max extrema, add volatility-regime conditioning, use rolling
    model-selection windows, and compare against parametric or filtered historical
    simulation methods.

    Metric summary
    {metric_table}
    """

    return textwrap.dedent(explanation).strip() + "\n"


def main() -> None:
    print("Starting TTF seasonal stress-test backtest...")
    print(f"Input CSV: {INPUT_CSV.resolve()}")
    print(f"Output folder: {OUTPUT_DIR.resolve()}")
    print(f"Backtest period: {fmt_date(BACKTEST_START)} to {fmt_date(BACKTEST_END)}")
    print(f"min_history_obs: {MIN_HISTORY_OBS}")

    returns_df, report = load_and_clean_data(INPUT_CSV)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    pd.DataFrame([report.__dict__]).to_csv(OUTPUT_DIR / "data_cleaning_summary.csv", index=False)

    metadata = {
        "input_csv": str(INPUT_CSV),
        "output_dir": str(OUTPUT_DIR),
        "backtest_start": fmt_date(BACKTEST_START),
        "backtest_end": fmt_date(BACKTEST_END),
        "lookback_years_grid": list(LOOKBACK_YEARS_GRID),
        "horizon_months_grid": list(HORIZON_MONTHS_GRID),
        "min_history_obs": MIN_HISTORY_OBS,
        "selection_weights": SELECTION_WEIGHTS,
        "no_lookahead_rule": "All historical returns must have date < current test date.",
    }
    (OUTPUT_DIR / "run_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print("Loaded and cleaned data:")
    print(f"  Raw rows: {report.raw_rows:,}")
    print(f"  Clean price rows: {report.clean_price_rows:,}")
    print(f"  Valid return rows: {report.return_rows:,}")
    print(f"  Date range: {report.date_min} to {report.date_max}")
    print(f"  Symbols: {report.symbol_count}")

    detailed = run_backtest(
        returns_df=returns_df,
        lookback_years_grid=LOOKBACK_YEARS_GRID,
        horizon_months_grid=HORIZON_MONTHS_GRID,
        min_history_obs=MIN_HISTORY_OBS,
    )
    print(f"Detailed backtest rows generated: {len(detailed):,}")

    summary = calculate_metrics(detailed, ["lookback_years", "horizon_months"])
    summary = add_weighted_rank_score(summary, SELECTION_WEIGHTS)

    detailed["calendar_month"] = detailed["date"].dt.to_period("M").astype(str)
    detailed["month_of_year"] = detailed["date"].dt.month
    detailed["month_name"] = detailed["date"].dt.strftime("%b")

    symbol_metrics = calculate_metrics(detailed, ["lookback_years", "horizon_months", "symbol"])
    monthly_metrics = calculate_metrics(
        detailed,
        ["lookback_years", "horizon_months", "calendar_month", "month_of_year", "month_name"],
    )

    best_selection = select_best_parameters(summary)
    weighted_best = best_selection.loc[
        best_selection["selection_basis"] == "Best by weighted_rank_score"
    ].iloc[0]
    best_lb = int(weighted_best["lookback_years"])
    best_horizon = int(weighted_best["horizon_months"])

    save_csv_outputs(OUTPUT_DIR, detailed, summary, symbol_metrics, monthly_metrics, best_selection)
    build_metric_definitions().to_csv(OUTPUT_DIR / "metric_definitions.csv", index=False)
    print("CSV outputs saved.")

    save_all_charts(
        output_dir=OUTPUT_DIR,
        summary=summary,
        symbol_metrics=symbol_metrics,
        monthly_metrics=monthly_metrics,
        detailed=detailed,
        best_lb=best_lb,
        best_horizon=best_horizon,
    )
    print("Charts saved.")

    explanation = build_explanation(
        output_dir=OUTPUT_DIR,
        report=report,
        summary=summary,
        symbol_metrics=symbol_metrics,
        monthly_metrics=monthly_metrics,
        best_selection=best_selection,
        best_lb=best_lb,
        best_horizon=best_horizon,
    )
    (OUTPUT_DIR / "best_parameter_explanation.txt").write_text(explanation, encoding="utf-8")

    best_row = summary.loc[
        (summary["lookback_years"] == best_lb) & (summary["horizon_months"] == best_horizon)
    ].iloc[0]

    print("\nSelected best parameter combination")
    print(f"  lookback_years: {best_lb}")
    print(f"  horizon_months: {best_horizon}")
    print(f"  weighted_rank_score: {best_row['weighted_rank_score']:.4f}")
    print(f"  mean_breach_abs_error: {best_row['mean_breach_abs_error']:.6f}")
    print(f"  total_breach_rate: {best_row['total_breach_rate']:.4%}")
    print(f"  mean_excess_breach_size: {best_row['mean_excess_breach_size']:.6f}")
    print(f"  avg_stress_range_width: {best_row['avg_stress_range_width']:.6f}")
    print(f"  coverage_ratio: {best_row['coverage_ratio']:.4%}")
    print(
        "  Reason: lowest balanced weighted rank across breach error, breach rate, "
        "excess breach size, and stress range width."
    )
    print(f"\nFull explanation: {(OUTPUT_DIR / 'best_parameter_explanation.txt').resolve()}")
    print(f"Charts folder: {(OUTPUT_DIR / 'charts').resolve()}")
    print("Done.")


if __name__ == "__main__":
    main()
