"""Data layer for the new-approach dashboard.

Reads the PRECOMPUTED daily stress bounds from each model's output (no engine,
no API). Every bound is already as-of-correct (built from data < its date), so a
date picker simply looks up that day's row. The only live computation is the
position -> PnL layer.

Normalized schema per (date, symbol):
  est_min  : estimated_min_return  (downside floor / max-loss return)
  est_max  : estimated_max_return  (upside ceiling / max-win return)
  close_yesterday, actual_return, range_width, regime, n_obs
"""
from __future__ import annotations
import functools
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent        # repo root
BASE_DET = ROOT / "baseline" / "ttf_stress_test_outputs" / "backtest_daily_detailed.csv"
COMB_DIR = ROOT / "regime" / "RCSH-COMB Output"
EXT_DIR = ROOT / "regime" / "RCSH-EXT Output"
FX_CSV = ROOT / "data" / "eurusd_eursgd_usdsgd_daily_2014_present.csv"

SYMBOLS = [f"TFM.c.{i}" for i in range(12)]
BASELINE_LB, BASELINE_HO = 4, 3                        # the baseline's globally selected combo
MODELS = ["RCSH-COMB", "Baseline", "RCSH-EXT"]
_DIR = {"RCSH-COMB": COMB_DIR, "RCSH-EXT": EXT_DIR}
STD = ["date", "symbol", "est_min", "est_max", "close_yesterday",
       "actual_return", "range_width", "regime", "n_obs",
       "lookback_years", "horizon_months"]


@functools.lru_cache(maxsize=None)
def load(model: str) -> pd.DataFrame:
    if model == "Baseline":
        df = pd.read_csv(BASE_DET, parse_dates=["date"], low_memory=False)
        df = df[(df["lookback_years"] == BASELINE_LB) &
                (df["horizon_months"] == BASELINE_HO)].copy()
        df = df.rename(columns={"estimated_min_return": "est_min",
                                "estimated_max_return": "est_max",
                                "stress_range_width": "range_width",
                                "number_of_historical_returns_used": "n_obs"})
        df["regime"] = pd.NA
    else:
        df = pd.read_csv(_DIR[model] / "backtest_daily_detailed.csv", parse_dates=["date"])
        df = df.rename(columns={"estimated_min_return": "est_min",
                                "estimated_max_return": "est_max",
                                "n_historical_returns_used": "n_obs"})
        if "range_width" not in df.columns:
            df["range_width"] = df["est_max"] - df["est_min"]
    keep = [c for c in STD if c in df.columns]
    return df[keep].sort_values(["date", "symbol"]).reset_index(drop=True)


def dates(model: str = "RCSH-COMB"):
    return sorted(pd.DatetimeIndex(load(model)["date"]).normalize().unique())


def bounds(model: str, date) -> pd.DataFrame:
    """Per-symbol bounds for `date` (snapped to the latest available date <= date)."""
    df = load(model)
    d = pd.Timestamp(date)
    avail = df.loc[df["date"] <= d, "date"]
    asof = avail.max() if len(avail) else df["date"].min()
    out = (df[df["date"] == asof].set_index("symbol").reindex(SYMBOLS).reset_index())
    out.attrs["asof"] = pd.Timestamp(asof)
    return out


def timeseries(model: str, symbol: str) -> pd.DataFrame:
    df = load(model)
    return df[df["symbol"] == symbol][["date", "est_min", "est_max", "actual_return"]].copy()


def best_params(model: str):
    if model == "Baseline":
        return pd.DataFrame({"symbol": SYMBOLS, "lookback_years": BASELINE_LB,
                             "horizon_months": BASELINE_HO})
    return pd.read_csv(_DIR[model] / "best_parameter_selection.csv")


def regime_for_date(model: str, date):
    if model == "Baseline":
        return None
    r = bounds(model, date)["regime"].dropna()
    return r.iloc[0] if len(r) else None


# ----------------------------------------------------------------- FX
@functools.lru_cache(maxsize=None)
def _fx():
    raw = pd.read_csv(FX_CSV, skiprows=3, header=None)
    out = pd.DataFrame({"date": pd.to_datetime(raw[0], errors="coerce"),
                        "eursgd": pd.to_numeric(raw[4], errors="coerce"),
                        "eurusd": pd.to_numeric(raw[10], errors="coerce")})
    return out.dropna(subset=["date"]).set_index("date").sort_index()


def fx_asof(date) -> dict:
    try:
        fx = _fx()
        sub = fx[fx.index <= pd.Timestamp(date)]
        if len(sub):
            r = sub.iloc[-1]
            return {"eurusd": float(r["eurusd"]), "eursgd": float(r["eursgd"])}
    except Exception:
        pass
    return {"eurusd": 1.0, "eursgd": 1.0}


# ----------------------------------------------------------------- PnL
def leg_pnl(position, est_min, est_max, close_yesterday):
    """Worst-case and best-case PnL for a signed position on one tenor.
    Long (+): worst = floor (est_min), best = ceiling (est_max).
    Short (-): worst = ceiling (est_max), best = floor (est_min).
    Returns (worst, best) in EUR; worst <= 0 by construction."""
    if position is None or pd.isna(position) or pd.isna(est_min) or pd.isna(est_max):
        return 0.0, 0.0
    if position >= 0:
        worst = close_yesterday * position * est_min
        best = close_yesterday * position * est_max
    else:
        worst = close_yesterday * position * est_max
        best = close_yesterday * position * est_min
    return float(worst), float(best)
