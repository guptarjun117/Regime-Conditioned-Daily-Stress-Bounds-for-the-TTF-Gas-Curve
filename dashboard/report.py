"""Self-contained, print-ready daily report (HTML). Light theme so it saves to
PDF cleanly via the browser's Print dialog. Chart is an inlined matplotlib PNG
(no kaleido / no CDN dependency)."""
from __future__ import annotations
import io
import base64
import datetime as _dt
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import data_loader as dl

SYMBOLS = dl.SYMBOLS
INK, MUTED, GRID = "#1b2330", "#5b6b7d", "#e3e8ef"
LOSS, WIN, ACCENT = "#d6336c", "#2f9e44", "#1c64d4"
REGIME_BG = {"calm": "#e6f4ea", "neutral": "#fff4e0", "stressed": "#fce8ea"}
REGIME_FG = {"calm": "#2f9e44", "neutral": "#b8860b", "stressed": "#d6336c"}


CHART_RATIO = 8.4 / 3.0


def _chart_png(bnd, asof):
    fig, ax = plt.subplots(figsize=(8.4, 3.0))
    x = list(range(len(SYMBOLS)))
    emax, emin = 100 * bnd["est_max"].values, 100 * bnd["est_min"].values
    ax.fill_between(x, emin, emax, color=ACCENT, alpha=0.07)
    ax.plot(x, emax, color=WIN, marker="o", ms=4, lw=1.6, label="Ceiling (max win)")
    ax.plot(x, emin, color=LOSS, marker="o", ms=4, lw=1.6, label="Floor (max loss)")
    if bnd["actual_return"].notna().any():
        ax.scatter(x, 100 * bnd["actual_return"].values, color=INK, s=22, zorder=5,
                   marker="D", label="Actual move")
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xticks(x); ax.set_xticklabels([f"M+{i}" for i in x], fontsize=8)
    ax.set_ylabel("1-day return %", fontsize=9, color=INK)
    ax.set_title(f"Daily return bounds by tenor — {pd.Timestamp(asof).date()}",
                 fontsize=10, color=INK, loc="left", fontweight="bold")
    ax.grid(axis="y", color=GRID, lw=0.8)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.tick_params(colors=MUTED)
    ax.legend(fontsize=8, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.18))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _chart_b64(bnd, asof):
    return base64.b64encode(_chart_png(bnd, asof)).decode()


def build_html(model, asof, regime, bnd, pos, worst_legs, best_legs, fx, chart_b64=None):
    asof = pd.Timestamp(asof)
    tot_w = float(np.nansum(worst_legs)); tot_b = float(np.nansum(best_legs))
    net_pos = sum(pos.get(s, 0.0) for s in SYMBOLS)
    chart = chart_b64 if chart_b64 is not None else _chart_b64(bnd, asof)
    rg = (regime or "n/a").lower()
    rbg, rfg = REGIME_BG.get(rg, "#eef1f5"), REGIME_FG.get(rg, MUTED)
    gen = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")

    rows = ""
    for i, s in enumerate(SYMBOLS):
        r = bnd.iloc[i]
        p = pos.get(s, 0.0)
        if pd.isna(r["est_min"]):
            rows += (f"<tr><td>{s}</td><td class='num'>{p:,.0f}</td>"
                     f"<td class='num' colspan='5' style='text-align:center;color:#9aa5b1'>"
                     f"no bound available</td></tr>")
        else:
            rows += (f"<tr><td>{s}</td><td class='num'>{p:,.0f}</td>"
                     f"<td class='num loss'>{100*r['est_min']:.2f}%</td>"
                     f"<td class='num win'>{100*r['est_max']:.2f}%</td>"
                     f"<td class='num'>{r['close_yesterday']:.2f}</td>"
                     f"<td class='num loss'>{worst_legs[i]:,.0f}</td>"
                     f"<td class='num win'>{best_legs[i]:,.0f}</td></tr>")

    def card(label, val, color):
        return (f"<div class='card'><div class='clab'>{label}</div>"
                f"<div class='cval' style='color:{color}'>{val}</div></div>")

    kpis = (card("Worst-case P&L (EUR)", f"-€{abs(tot_w):,.0f}", LOSS) +
            card("Worst-case (USD)", f"-${abs(tot_w*fx['eurusd']):,.0f}", LOSS) +
            card("Worst-case (SGD)", f"-S${abs(tot_w*fx['eursgd']):,.0f}", LOSS) +
            card("Best-case (EUR)", f"+€{tot_b:,.0f}", WIN) +
            card("Net position (MWh)", f"{net_pos:,.0f}", INK))

    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>TTF Daily Stress &amp; P&amp;L — {asof.date()}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system,'Segoe UI',Helvetica,Arial,sans-serif; color:{INK};
         margin:0; padding:32px 40px; background:#fff; }}
  .num {{ font-family:'SF Mono',Consolas,'Roboto Mono',monospace; text-align:right; }}
  .loss {{ color:{LOSS}; }} .win {{ color:{WIN}; }}
  h1 {{ font-size:20px; margin:0 0 2px 0; letter-spacing:-0.3px; }}
  .sub {{ color:{MUTED}; font-size:12.5px; margin-bottom:16px; }}
  .pill {{ display:inline-block; padding:3px 12px; border-radius:14px; font-weight:700;
           font-size:12px; background:{rbg}; color:{rfg}; letter-spacing:0.5px; }}
  .cards {{ display:flex; gap:12px; margin:14px 0 20px 0; flex-wrap:wrap; }}
  .card {{ border:1px solid {GRID}; border-radius:10px; padding:12px 16px; min-width:150px; }}
  .clab {{ color:{MUTED}; font-size:11px; text-transform:uppercase; letter-spacing:0.6px; }}
  .cval {{ font-size:20px; font-weight:700; font-family:'SF Mono',Consolas,monospace; margin-top:4px; }}
  table {{ border-collapse:collapse; width:100%; font-size:12.5px; margin-top:8px; }}
  th,td {{ border-bottom:1px solid {GRID}; padding:7px 10px; text-align:left; }}
  th {{ color:{MUTED}; font-size:11px; text-transform:uppercase; letter-spacing:0.5px; }}
  tr:last-child td {{ border-bottom:2px solid {INK}; }}
  .total td {{ font-weight:700; border-top:2px solid {INK}; }}
  img {{ width:100%; max-width:880px; margin:18px 0; }}
  .foot {{ color:{MUTED}; font-size:11px; margin-top:22px; border-top:1px solid {GRID}; padding-top:10px; }}
  @media print {{ body {{ padding:0; }} }}
</style></head><body>
  <h1>TTF Daily Stress &amp; Position P&amp;L Report</h1>
  <div class="sub">As-of <b>{asof.date()}</b> &nbsp;·&nbsp; Model <b>{model}</b>
     &nbsp;·&nbsp; Regime <span class="pill">{(regime or 'N/A').upper()}</span>
     &nbsp;·&nbsp; 12 nearby TTF tenors</div>
  <div class="cards">{kpis}</div>
  <img src="data:image/png;base64,{chart}"/>
  <table>
    <thead><tr><th>Tenor</th><th class='num'>Position (MWh)</th>
      <th class='num'>Floor %</th><th class='num'>Ceiling %</th><th class='num'>Prev close €</th>
      <th class='num'>Worst € </th><th class='num'>Best €</th></tr></thead>
    <tbody>{rows}
      <tr class='total'><td>TOTAL</td><td class='num'>{net_pos:,.0f}</td><td></td><td></td><td></td>
        <td class='num loss'>{tot_w:,.0f}</td><td class='num win'>{tot_b:,.0f}</td></tr>
    </tbody>
  </table>
  <div class="foot">
    Bounds are 1-day return floor/ceiling from same-season historical pools (no lookahead).
    Long legs stressed at the floor, short legs at the ceiling. Worst-case is the adverse
    side; best-case the favourable side. Model {model}; generated {gen}.
    QF637 Commodity Risk — Ng · Gupta · Sim.
  </div>
</body></html>"""


def build_pdf(model, asof, regime, bnd, pos, worst_legs, best_legs, fx, chart_png=None):
    """Professional print-ready PDF (reportlab). Light theme, single page."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image)
    from reportlab.platypus.flowables import HRFlowable

    asof = pd.Timestamp(asof)
    tw = float(np.nansum(worst_legs)); tb = float(np.nansum(best_legs))
    net = sum(pos.get(s, 0.0) for s in SYMBOLS); gross = sum(abs(pos.get(s, 0.0)) for s in SYMBOLS)
    nlegs = sum(1 for s in SYMBOLS if pos.get(s, 0.0) != 0)
    png = chart_png if chart_png is not None else _chart_png(bnd, asof)
    rg = (regime or "n/a").lower(); rfg = REGIME_FG.get(rg, MUTED)
    cL, cW = colors.HexColor(LOSS), colors.HexColor(WIN)
    cInk, cMut, cGrid = colors.HexColor(INK), colors.HexColor(MUTED), colors.HexColor(GRID)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=13 * mm, bottomMargin=12 * mm,
                            title=f"TTF Daily Stress & P&L — {asof.date()}")
    CW = doc.width
    t = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=16, textColor=cInk, leading=19, spaceAfter=2)
    sub = ParagraphStyle("s", fontName="Helvetica", fontSize=9.5, textColor=cMut, leading=13, spaceAfter=7)
    foot = ParagraphStyle("f", fontName="Helvetica", fontSize=7.5, textColor=cMut, leading=10)
    kc = ParagraphStyle("k", leading=17)

    def kp(lbl, val, col):
        return Paragraph(f"<font size=7 color='{MUTED}'>{lbl}</font><br/>"
                         f"<font size=14 color='{col}'><b>{val}</b></font>", kc)

    story = [Paragraph("TTF Daily Stress &amp; Position P&amp;L Report", t),
             Paragraph(f"As-of <b>{asof.date()}</b> &nbsp;·&nbsp; Model <b>{model}</b> &nbsp;·&nbsp; "
                       f"Regime <b><font color='{rfg}'>{(regime or 'N/A').upper()}</font></b> "
                       f"&nbsp;·&nbsp; 12 nearby TTF tenors", sub),
             HRFlowable(width="100%", color=cGrid, thickness=0.8, spaceAfter=8)]

    kdata = [[kp("WORST-CASE (EUR)", f"-€{abs(tw):,.0f}", LOSS),
              kp("WORST-CASE (USD)", f"-${abs(tw*fx['eurusd']):,.0f}", LOSS),
              kp("WORST-CASE (SGD)", f"-S${abs(tw*fx['eursgd']):,.0f}", LOSS)],
             [kp("BEST-CASE (EUR)", f"+€{tb:,.0f}", WIN),
              kp("BEST-CASE (USD)", f"+${tb*fx['eurusd']:,.0f}", WIN),
              kp("BEST-CASE (SGD)", f"+S${tb*fx['eursgd']:,.0f}", WIN)]]
    kt = Table(kdata, colWidths=[CW / 3] * 3)
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (2, 0), colors.HexColor("#fdecef")),
        ("BACKGROUND", (0, 1), (2, 1), colors.HexColor("#eaf6ee")),
        ("BOX", (0, 0), (-1, -1), 0.6, cGrid), ("INNERGRID", (0, 0), (-1, -1), 4, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 11), ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story += [kt, Spacer(1, 6),
              Paragraph(f"Net exposure {net:,.0f} MWh &nbsp;·&nbsp; gross {gross:,.0f} &nbsp;·&nbsp; "
                        f"{nlegs} legs &nbsp;·&nbsp; FX @ {asof.date()}: EURUSD {fx['eurusd']:.3f}, "
                        f"EURSGD {fx['eursgd']:.3f}", sub),
              Image(io.BytesIO(png), width=CW, height=CW / CHART_RATIO), Spacer(1, 8)]

    rows = [["Tenor", "Position", "Floor %", "Ceiling %", "Prev €", "Worst €", "Best €"]]
    for i, s in enumerate(SYMBOLS):
        r = bnd.iloc[i]
        if pd.isna(r["est_min"]):
            rows.append([s, f"{pos.get(s, 0.0):,.0f}", "—", "—", "—", "—", "—"])
        else:
            rows.append([s, f"{pos.get(s, 0.0):,.0f}", f"{100*r['est_min']:.2f}", f"{100*r['est_max']:.2f}",
                         f"{r['close_yesterday']:.2f}", f"{worst_legs[i]:,.0f}", f"{best_legs[i]:,.0f}"])
    rows.append(["TOTAL", f"{net:,.0f}", "", "", "", f"{tw:,.0f}", f"{tb:,.0f}"])
    cw = [CW * x for x in [0.13, 0.155, 0.13, 0.13, 0.125, 0.165, 0.165]]
    pt = Table(rows, colWidths=cw, repeatRows=1)
    pt.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 1), (-1, -1), 8.5),
        ("FONTNAME", (1, 1), (-1, -1), "Courier"),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0f3f8")),
        ("TEXTCOLOR", (0, 0), (-1, 0), cMut), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.5),
        ("TEXTCOLOR", (5, 1), (5, -1), cL), ("TEXTCOLOR", (6, 1), (6, -1), cW),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, cGrid),
        ("LINEABOVE", (0, -1), (-1, -1), 1.1, cInk),
        ("FONTNAME", (0, -1), (0, -1), "Helvetica-Bold"), ("FONTNAME", (1, -1), (-1, -1), "Courier-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7)]))
    story += [pt, Spacer(1, 10), HRFlowable(width="100%", color=cGrid, thickness=0.6, spaceAfter=5),
              Paragraph("Bounds are 1-day return floor/ceiling from same-season historical pools "
                        "(no lookahead). Long legs stressed at the floor, short legs at the ceiling; "
                        f"worst-case = adverse side. Model {model}. Generated "
                        f"{_dt.datetime.now():%Y-%m-%d %H:%M}. QF637 Commodity Risk — Ng · Gupta · Sim.", foot)]
    doc.build(story)
    return buf.getvalue()
