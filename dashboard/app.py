"""QF637 — TTF Daily Stress Bounds & Position P&L dashboard (new approach).

Two-sided daily-return bounds (floor = max loss, ceiling = max win) per nearby
TTF tenor from precomputed model outputs; enter signed positions for worst-case
P&L. Models: RCSH-COMB (regime-conditioned, recommended) and Baseline.

Run:  streamlit run app.py    (from this folder)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

import data_loader as dl
import report as rep

st.set_page_config(page_title="TTF Daily Stress & P&L", layout="wide")

INK = "#c9d1d9"; MUTED = "#8b97a7"; LOSS = "#ff5b6e"; WIN = "#37c46b"; BLUE = "#4da6ff"; AMBER = "#f0a73a"
REGIME_COLOR = {"calm": WIN, "neutral": AMBER, "stressed": LOSS}
SYMBOLS = dl.SYMBOLS
TENOR_X = list(range(len(SYMBOLS)))
TENOR_LBL = [f"M+{i}" for i in TENOR_X]
MODEL_DESC = {
    "RCSH-COMB": "Recommended — 6-signal regime-conditioned bounds. −27.6% tighter than baseline, 0 breaches.",
    "Baseline": "Tuned seasonal extrema (4yr lookback, ±3mo), fixed for all tenors. 0 breaches, widest bands.",
    "RCSH-EXT": "3-signal regime model (fundamentals only). Intermediate; shown for comparison.",
}

st.markdown(f"""
<style>
  .block-container {{ padding-top: 1.5rem; max-width: 1560px; }}
  h1 {{ font-weight: 800; letter-spacing: -0.6px; font-size: 1.7rem; }}
  .stTabs [data-baseweb="tab"] {{ font-size: 14.5px; padding: 7px 18px; }}
  [data-testid="stSidebar"] {{ background: #0f1218; border-right: 1px solid #1e2530; }}
  .kpis {{ display:flex; gap:14px; flex-wrap:wrap; margin: 4px 0 6px 0; }}
  .kpi {{ flex:1; min-width:150px; border:1px solid #232b38; border-radius:12px;
          padding:12px 18px; background:linear-gradient(180deg,#161b24,#11151c); }}
  .kpi .lab {{ color:{MUTED}; font-size:10.5px; text-transform:uppercase; letter-spacing:0.7px; }}
  .kpi .val {{ font-family:'SF Mono',Consolas,monospace; font-size:1.45rem; font-weight:700; margin-top:5px; }}
  .rbanner {{ padding:9px 18px; border-radius:10px; margin:2px 0 12px 0; font-size:13.5px; }}
</style>""", unsafe_allow_html=True)


def styled(fig, height=400, title=None, legend=True):
    """Consistent dark quant theme. Legend pinned BELOW the plot so it never
    collides with the title; generous top/bottom margins."""
    fig.update_layout(
        template="plotly_dark", height=height, hovermode="x unified",
        font=dict(family="Inter,Segoe UI,sans-serif", color=INK, size=12),
        margin=dict(t=54 if title else 16, b=78 if legend else 40, l=16, r=18),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(gridcolor="rgba(255,255,255,0.06)", zeroline=False),
        yaxis=dict(gridcolor="rgba(255,255,255,0.06)", zeroline=False),
        showlegend=legend)
    if title:
        fig.update_layout(title=dict(text=title, x=0.01, y=0.98, yanchor="top",
                                     font=dict(size=13.5, color=INK)))
    if legend:
        fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.18,
                                      x=0.5, xanchor="center", bgcolor="rgba(0,0,0,0)"))
    return fig


def kpi(lab, val, color=INK):
    return f"<div class='kpi'><div class='lab'>{lab}</div><div class='val' style='color:{color}'>{val}</div></div>"


@st.cache_data(show_spinner=False)
def get_dates(model): return [pd.Timestamp(d) for d in dl.dates(model)]
@st.cache_data(show_spinner=False)
def get_bounds(model, ds):
    b = dl.bounds(model, pd.Timestamp(ds)); return b, b.attrs.get("asof")
@st.cache_data(show_spinner=False)
def get_ts(model, symbol): return dl.timeseries(model, symbol)
@st.cache_data(show_spinner=False)
def regime_history(model="RCSH-COMB"):
    d = dl.load(model).drop_duplicates("date")[["date", "regime"]].dropna()
    return d.sort_values("date")
@st.cache_data(show_spinner=False)
def report_chart_png(model, ds):
    b, _ = get_bounds(model, ds)
    return rep._chart_png(b, pd.Timestamp(ds))


# ----------------------------------------------------------------- sidebar
st.sidebar.title("Controls")
model = st.sidebar.selectbox("Model", dl.MODELS, index=0, key="model")
st.sidebar.caption(f"ℹ️ {MODEL_DESC[model]}")
mdates = get_dates(model)
chosen = st.sidebar.date_input("As-of date (simulate that day)", value=mdates[-1].date(),
                               min_value=mdates[0].date(), max_value=mdates[-1].date())
default_notional = st.sidebar.number_input("Default position per tenor (MWh)", value=1000.0, step=500.0)
if st.sidebar.button("Reset positions to default (long)", width="stretch"):
    st.session_state.positions = {s: default_notional for s in SYMBOLS}
st.sidebar.caption("Positive = long (loses on the floor) · Negative = short (loses on the ceiling). "
                   "Edit the Position column in the table.")
if "positions" not in st.session_state:
    st.session_state.positions = {s: default_notional for s in SYMBOLS}

# ----------------------------------------------------------------- compute
bnd, asof = get_bounds(model, str(chosen)); asof = pd.Timestamp(asof)
fx = dl.fx_asof(asof); regime = dl.regime_for_date(model, asof); pos = st.session_state.positions
front_close = bnd.loc[bnd["symbol"] == "TFM.c.0", "close_yesterday"].iloc[0]

st.title("TTF Daily Stress Bounds & Position P&L")
st.markdown(f"<span style='color:{MUTED};font-size:13px'>As-of <b style='color:{INK}'>{asof.date()}</b> · "
            f"Model <b style='color:{INK}'>{model}</b> · TTF front prev-close "
            f"<b style='color:{INK}'>€{front_close:.2f}/MWh</b> · bounds = 1-day return floor / ceiling</span>",
            unsafe_allow_html=True)
if regime:
    rc = REGIME_COLOR.get(regime, MUTED)
    st.markdown(f"<div class='rbanner' style='border-left:5px solid {rc};background:linear-gradient(90deg,{rc}1f,transparent)'>"
                f"<b style='color:{rc};letter-spacing:1px'>● REGIME: {regime.upper()}</b>"
                f"<span style='color:{MUTED}'> — bounds built from same-regime historical days only.</span></div>",
                unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs(["Daily Risk & P&L", "Today's Regime", "Model Validation", "Methodology"])

# =========================================================== TAB 1
with tab1:
    disp = pd.DataFrame({
        "Tenor": SYMBOLS, "Position (MWh)": [pos.get(s, 0.0) for s in SYMBOLS],
        "Floor % (max loss)": (100 * bnd["est_min"]).round(2).values,
        "Ceiling % (max win)": (100 * bnd["est_max"]).round(2).values,
        "Prev close €": bnd["close_yesterday"].round(2).values})
    st.markdown("##### Position book — edit the **Position** column")
    edited = st.data_editor(disp, hide_index=True, width="stretch", column_config={
        "Tenor": st.column_config.TextColumn(disabled=True),
        "Position (MWh)": st.column_config.NumberColumn(format="%.0f", step=500),
        "Floor % (max loss)": st.column_config.NumberColumn(disabled=True, format="%.2f%%"),
        "Ceiling % (max win)": st.column_config.NumberColumn(disabled=True, format="%.2f%%"),
        "Prev close €": st.column_config.NumberColumn(disabled=True, format="%.2f")})
    for _, r in edited.iterrows():
        st.session_state.positions[r["Tenor"]] = float(r["Position (MWh)"] or 0.0)
    pos = st.session_state.positions

    worst_legs, best_legs = [], []
    for _, row in bnd.iterrows():
        w, b = dl.leg_pnl(pos.get(row["symbol"], 0.0), row["est_min"], row["est_max"], row["close_yesterday"])
        worst_legs.append(w); best_legs.append(b)
    tot_w = float(np.nansum(worst_legs)); tot_b = float(np.nansum(best_legs))
    net = sum(pos.get(s, 0.0) for s in SYMBOLS); gross = sum(abs(pos.get(s, 0.0)) for s in SYMBOLS)
    nlegs = sum(1 for s in SYMBOLS if pos.get(s, 0.0) != 0)
    worst_sym = SYMBOLS[int(np.argmin(worst_legs))] if nlegs else "—"

    st.markdown("##### Portfolio stress P&L")
    st.markdown("<div class='kpis'>"
                + kpi("Worst-case (EUR)", f"-€{abs(tot_w):,.0f}", LOSS)
                + kpi("Worst-case (USD)", f"-${abs(tot_w*fx['eurusd']):,.0f}", LOSS)
                + kpi("Worst-case (SGD)", f"-S${abs(tot_w*fx['eursgd']):,.0f}", LOSS)
                + "</div><div class='kpis'>"
                + kpi("Best-case (EUR)", f"+€{tot_b:,.0f}", WIN)
                + kpi("Best-case (USD)", f"+${tot_b*fx['eurusd']:,.0f}", WIN)
                + kpi("Best-case (SGD)", f"+S${tot_b*fx['eursgd']:,.0f}", WIN)
                + "</div>", unsafe_allow_html=True)
    cap, dlc = st.columns([3, 1])
    cap.caption(f"Net exposure **{net:,.0f}** MWh · gross **{gross:,.0f}** · **{nlegs}** legs · "
                f"largest worst-case contributor: **{worst_sym}**  ·  "
                f"FX @ {asof.date()}: EURUSD {fx['eurusd']:.3f}, EURSGD {fx['eursgd']:.3f}")
    try:
        png = report_chart_png(model, str(chosen))
        pdf = rep.build_pdf(model, asof, regime, bnd, pos, worst_legs, best_legs, fx, chart_png=png)
        dlc.download_button("📄  Daily report (PDF)", data=pdf, width="stretch",
                            file_name=f"TTF_stress_{model}_{asof.date()}.pdf", mime="application/pdf")
    except Exception as e:
        html = rep.build_html(model, asof, regime, bnd, pos, worst_legs, best_legs, fx)
        dlc.download_button("📄  Daily report (HTML)", data=html, width="stretch",
                            file_name=f"TTF_stress_{model}_{asof.date()}.html", mime="text/html")
        dlc.caption(f"PDF unavailable ({e}); HTML provided.")

    compare = "Baseline" if model != "Baseline" else "RCSH-COMB"
    overlay = st.toggle(f"Overlay **{compare}** bands for comparison", value=(model != "Baseline"))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=TENOR_X, y=(100 * bnd["est_max"]).values, name=f"{model} ceiling",
                             mode="lines+markers", line=dict(color=WIN, width=2.4)))
    fig.add_trace(go.Scatter(x=TENOR_X, y=(100 * bnd["est_min"]).values, name=f"{model} floor",
                             mode="lines+markers", line=dict(color=LOSS, width=2.4),
                             fill="tonexty", fillcolor="rgba(77,166,255,0.07)"))
    if overlay:
        cb, _ = get_bounds(compare, str(chosen))
        fig.add_trace(go.Scatter(x=TENOR_X, y=(100 * cb["est_max"]).values, name=f"{compare} ceiling",
                                 mode="lines", line=dict(color=MUTED, width=1.4, dash="dot")))
        fig.add_trace(go.Scatter(x=TENOR_X, y=(100 * cb["est_min"]).values, name=f"{compare} floor",
                                 mode="lines", line=dict(color=MUTED, width=1.4, dash="dot")))
    if bnd["actual_return"].notna().any():
        fig.add_trace(go.Scatter(x=TENOR_X, y=(100 * bnd["actual_return"]).values, name="Actual move",
                                 mode="markers", marker=dict(color="#ffffff", size=7, symbol="diamond")))
    fig.add_hline(y=0, line=dict(color="#566", width=1))
    fig.update_xaxes(tickmode="array", tickvals=TENOR_X, ticktext=TENOR_LBL, title_text="Tenor")
    fig.update_yaxes(title_text="1-day return %")
    st.plotly_chart(styled(fig, 430, f"Daily return bounds by tenor — {asof.date()}"
                           + (f"   (dotted = {compare})" if overlay else "")), width="stretch")

    with st.expander("Per-tenor P&L breakdown"):
        brk = []
        for i, s in enumerate(SYMBOLS):
            r = bnd.iloc[i]; miss = pd.isna(r["est_min"])
            brk.append({"Tenor": s, "Position": f"{pos.get(s, 0.0):,.0f}",
                        "Floor %": "—" if miss else f"{100*r['est_min']:.2f}",
                        "Ceiling %": "—" if miss else f"{100*r['est_max']:.2f}",
                        "Worst €": "—" if miss else f"{worst_legs[i]:,.0f}",
                        "Best €": "—" if miss else f"{best_legs[i]:,.0f}"})
        st.dataframe(pd.DataFrame(brk), hide_index=True, width="stretch", height=460)
    with st.expander("Actual return vs stress bounds over time (per tenor)"):
        sym = st.selectbox("Tenor", SYMBOLS, key="ts_sym")
        ts = get_ts(model, sym)
        tf = go.Figure()
        tf.add_trace(go.Scatter(x=ts["date"], y=100 * ts["est_max"], name="Ceiling", line=dict(color=WIN, width=1.3)))
        tf.add_trace(go.Scatter(x=ts["date"], y=100 * ts["est_min"], name="Floor", line=dict(color=LOSS, width=1.3),
                                fill="tonexty", fillcolor="rgba(77,166,255,0.06)"))
        tf.add_trace(go.Scatter(x=ts["date"], y=100 * ts["actual_return"], name="Actual",
                                line=dict(color="#aab2bd", width=0.9)))
        tf.add_vline(x=asof, line=dict(color=AMBER, width=1.5, dash="dot"))
        tf.update_yaxes(title_text="1-day return %")
        st.plotly_chart(styled(tf, 380, f"{sym}: actual vs bounds (vline = selected date)"), width="stretch")

# =========================================================== TAB 2
with tab2:
    if model == "Baseline":
        st.info("The Baseline model has no regime conditioning (fixed seasonal window every day). "
                "Switch to **RCSH-COMB** to see today's regime and how it tightened the bounds.")
    else:
        rc = REGIME_COLOR.get(regime, MUTED)
        st.markdown(f"##### Today's regime: <span style='color:{rc};font-weight:800'>{str(regime).upper()}</span>",
                    unsafe_allow_html=True)
        st.caption("The 6-signal composite (LNG flows · geopolitics · demand · TTF vol · EUA · Brent) classifies "
                   "each day calm / neutral / stressed. The stressor pool is filtered to same-regime days — "
                   "excluding the 2021-22 crisis from calm/neutral pools, which tightens the bounds.")

        # regime history strip
        rh = regime_history(model)
        strip = go.Figure(go.Scatter(
            x=rh["date"], y=[1] * len(rh), mode="markers", showlegend=False,
            marker=dict(color=rh["regime"].map(REGIME_COLOR), size=9, symbol="square"),
            customdata=rh["regime"], hovertemplate="%{x|%Y-%m-%d}: %{customdata}<extra></extra>"))
        strip.add_vline(x=asof, line=dict(color="#fff", width=2))
        strip.update_yaxes(visible=False, range=[0.6, 1.4])
        st.plotly_chart(styled(strip, 130, "Regime history over the backtest  (white line = selected day)",
                               legend=False), width="stretch")
        st.caption(f"🟢 calm · 🟠 neutral · 🔴 stressed.  Today ({asof.date()}) = **{str(regime).upper()}**.")

        base_b, _ = get_bounds("Baseline", str(asof.date()))
        comp = pd.DataFrame({"Tenor": SYMBOLS, "Matched-pool obs": bnd["n_obs"].values,
                             f"{model} range %": (100 * bnd["range_width"]).round(1).values,
                             "Baseline range %": (100 * base_b["range_width"]).round(1).values})
        comp["Tightening %"] = ((comp[f"{model} range %"] / comp["Baseline range %"] - 1) * 100).round(1)
        c1, c2 = st.columns([2, 3])
        with c1:
            st.markdown("**Regime filter effect (this date)**")
            st.dataframe(comp, hide_index=True, width="stretch", height=460)
        with c2:
            bar = go.Figure()
            bar.add_trace(go.Bar(x=SYMBOLS, y=comp["Baseline range %"], name="Baseline range", marker_color="#3a4350"))
            bar.add_trace(go.Bar(x=SYMBOLS, y=comp[f"{model} range %"], name=f"{model} range", marker_color=BLUE))
            bar.update_layout(barmode="group"); bar.update_yaxes(title_text="band width (1-day return %)")
            st.plotly_chart(styled(bar, 360, "Band width: regime model vs baseline"), width="stretch")
            obar = go.Figure(go.Bar(x=SYMBOLS, y=bnd["n_obs"].values, marker_color=AMBER, showlegend=False))
            st.plotly_chart(styled(obar, 250, "Regime-matched historical observations used", legend=False), width="stretch")
    st.divider()
    st.markdown("##### 6-signal regime timeline (2019–2026)")
    tl = dl.COMB_DIR / "charts" / "00a_6signal_timeline.png"
    if tl.exists():
        st.image(str(tl), width="stretch",
                 caption="Grey = 2021-22 energy crisis (stressed). 2025-26 backtest is calm/neutral, so crisis "
                         "returns are excluded from the bounds.")

# =========================================================== TAB 3
with tab3:
    st.markdown("##### 3-model comparison (backtest Jan-2025 → May-2026, 4,171 obs)")
    comp3 = pd.DataFrame({"Model": ["Baseline (4yr/±3mo)", "RCSH-EXT (3-signal)", "RCSH-COMB (6-signal)"],
                          "Avg band width": [0.6997, 0.6193, 0.5065], "vs Baseline": ["—", "−11.5%", "−27.6%"],
                          "Breach rate": ["0.00%", "0.10%", "0.00%"], "Coverage": ["100.0%", "99.90%", "100.0%"]})
    st.dataframe(comp3, hide_index=True, width="stretch")
    st.caption(f"RCSH-COMB recommended: tightest bands with zero breaches and full coverage.  "
               f"Currently viewing **{model}**.")
    st.markdown(f"##### Per-tenor selected parameters — {model}")
    bp = dl.best_params(model).copy()
    rename = {"avg_stress_range_width": "avg band width", "total_breach_rate": "breach rate",
              "range_vs_baseline_pct": "vs baseline %", "lookback_years": "lookback (yr)",
              "horizon_months": "horizon (mo)"}
    bp = bp.rename(columns=rename)
    cols = [c for c in ["symbol", "lookback (yr)", "horizon (mo)", "avg band width",
                        "breach rate", "vs baseline %"] if c in bp.columns]
    fmt = {}
    if "avg band width" in bp: fmt["avg band width"] = "{:.4f}"
    if "breach rate" in bp: fmt["breach rate"] = "{:.2%}"
    if "vs baseline %" in bp: fmt["vs baseline %"] = "{:+.1f}%"
    st.dataframe(bp[cols].style.format(fmt), hide_index=True, width="stretch", height=300)
    st.markdown(f"##### Validation charts — {model}")
    cdir = (dl.COMB_DIR / "charts" if model == "RCSH-COMB"
            else dl.EXT_DIR / "charts" if model == "RCSH-EXT" else dl.BASE_DET.parent / "charts")
    gallery = [("05_heatmap_weighted_rank_score.png", "Parameter selection — weighted rank score (lower = better)"),
               ("16_timeseries_actual_vs_stress_bounds.png", "Actual returns vs estimated bounds (TFM.c.0–c.2)"),
               ("09_scatter_width_vs_breach_error.png", "Band width vs breach error trade-off")]
    if model == "RCSH-COMB":
        gallery.insert(1, ("00c_3model_range_comparison.png", "Band width by tenor: Baseline vs EXT vs COMB"))
        gallery.append(("17_daily_safety_margin.png", "Daily safety margin to nearest bound (all positive = 0 breaches)"))
    for fn, cap in gallery:
        p = cdir / fn
        if p.exists():
            st.image(str(p), width="stretch", caption=cap)

# =========================================================== TAB 4
with tab4:
    st.markdown("""
### What this dashboard does
For each nearby TTF tenor it estimates a **two-sided daily-return band** — a **floor**
(worst plausible 1-day loss) and a **ceiling** (best plausible 1-day win) — then applies your
signed positions for the **worst-case P&L**. Unlike VaR (one-sided, probabilistic), this gives
an explicit floor *and* ceiling.

### How the bounds are built
1. For each date & tenor, pool that contract's **daily returns** from the same season (±horizon
   months around the same calendar date) in the prior *lookback* years.
2. Bounds = **min** (floor) and **max** (ceiling) of that pool. Strict **no-lookahead**.
3. Parameters chosen by a **weighted rank score** (40% breach error · 25% breach rate ·
   20% excess breach · 15% band width — the width term blocks trivially wide bands).

### Baseline vs RCSH-COMB
- **Baseline** — one global combo (4yr / ±3mo) for all tenors.
- **RCSH-COMB** — per-tenor combos **+ a regime filter**: the pool is restricted to historical
  days whose 6-signal macro regime matches today's, excluding the 2021-22 crisis from calm/neutral
  pools → **−27.6% tighter bands, 0 breaches**.

### Position → P&L
Every leg is marked at the bound that moves *against* it. The general form is

> **P&L = position × (stressed_price − prev_close)**,  where  `stressed_price = prev_close × (1 + bound_return)`,
> so equivalently **P&L = prev_close × position × bound_return**.

There are **four cases** (crash = floor return, negative · spike = ceiling return, positive):
""")
    st.dataframe(pd.DataFrame({
        "Position": ["Long (+pos)", "Long (+pos)", "Short (−pos)", "Short (−pos)"],
        "Bound applied": ["crash (floor)", "spike (ceiling)", "crash (floor)", "spike (ceiling)"],
        "Expression": ["+pos × (crash − yesterday's closing price)", "+pos × (spike − yesterday's closing price)",
                       "−pos × (crash − yesterday's closing price)", "−pos × (spike − yesterday's closing price)"],
        "P&L sign": ["− (loss)", "+ (gain)", "+ (gain)", "− (loss)"],
        "Used for": ["WORST-case (long)", "best-case (long)", "best-case (short)", "WORST-case (short)"],
    }), hide_index=True, width="stretch")
    st.markdown(f"""
So the **worst-case** picks the loss row for each leg — *long → floor, short → ceiling*:

> **Worst-case P&L = prev_close × position × ( floor_return  if long  else  ceiling_return )**

and **best-case** picks the favourable row (long → ceiling, short → floor). Because the floor and
ceiling are **asymmetric** (gas spikes harder than it crashes), a long and a short of the same size
are **not** mirror images — each is stressed on its own adverse side.

*Worked example (TFM.c.0, prev close €{front_close:.2f}, floor {100*bnd['est_min'].iloc[0]:.1f}% / ceiling {100*bnd['est_max'].iloc[0]:.1f}%):*
long 1,000 MWh → worst = €{front_close*1000*bnd['est_min'].iloc[0]:,.0f}; short 1,000 → worst = €{front_close*-1000*bnd['est_max'].iloc[0]:,.0f}.
""")
    st.markdown("##### The 6 regime signals (RCSH-COMB)")
    st.dataframe(pd.DataFrame({
        "Signal": ["S1 LNG flows", "S2 Geopolitics", "S3 EU demand", "S4 TTF vol", "S5 EUA carbon", "S6 Brent"],
        "Source": ["QuantCube AIS satellite", "QuantCube GPR (RU/QA/NO)", "ERA5 reanalysis",
                   "TTF 21d EWMA vol", "EUA momentum", "Brent momentum"],
        "Bearish if": ["z < −1 (supply low)", "z > +1", "z > +1 (cold)", "z > +1", "z > +1", "z > +1"],
        "Type": ["Fundamental", "Fundamental", "Fundamental", "Market-derived", "Market price", "Market price"]}),
        hide_index=True, width="stretch")
    st.caption("Composite bearish score 0–6 → calm (0–1) · neutral (2–4) · stressed (5–6). "
               "All signals lagged 1 day (no lookahead).")
