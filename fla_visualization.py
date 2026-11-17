"""Plotly-Figuren: Ladelast einer Nacht, Standzeiten der Flotte, Grenze gegen Zulässigkeit, Leistungspreis, Vorlauf. Alle Achsen fest (fixedrange)."""

import numpy as np
import plotly.graph_objects as go

import fla_constants as C

_LAYOUT = dict(margin=dict(l=50, r=20, t=40, b=45), height=360, legend=dict(orientation="h", y=-0.22), hovermode="x unified")


def _clock(h_since_start: float) -> str:
    return f"{int(C.T0_HOUR + h_since_start) % 24:02d}:00"


def _time_axis(fig, row_kw=None):
    ticks = list(range(0, 25, 2))
    fig.update_xaxes(tickvals=ticks, ticktext=[_clock(h) for h in ticks], range=[0, 24], fixedrange=True, title_text="Uhrzeit", **(row_kw or {}))


def build_load_chart(a, rule: str, lp_load=None) -> go.Figure:
    """Leistung je Viertelstunde der gewählten Regel, Anschlussgrenze, optional der exakte Plan; Strompreis auf der rechten Achse."""
    x = np.arange(C.T) * C.DT
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=a.price * 1000.0, name="Strompreis (EUR/MWh)", yaxis="y2", mode="lines", line=dict(color=C.COLOR_PRICE, width=1.5, shape="hv"),
                             fill="tozeroy", fillcolor="rgba(160,160,160,0.15)"))
    load = a.rows[rule].run.load
    fig.add_trace(go.Scatter(x=x, y=load, name=C.RULE_LABELS[rule], mode="lines", line=dict(color=C.RULE_COLORS[rule], width=2.5, shape="hv")))
    if lp_load is not None:
        fig.add_trace(go.Scatter(x=x, y=lp_load, name=C.RULE_LABELS["LP"], mode="lines", line=dict(color=C.COLOR_LP, width=1.8, dash="dot", shape="hv")))
    fig.add_hline(y=a.cap, line=dict(color=C.COLOR_CAP, width=1.5, dash="dash"), annotation_text=f"Anschlussgrenze {a.cap:.0f} kW", annotation_position="top left")
    fig.update_layout(**_LAYOUT, yaxis=dict(title="Ladeleistung (kW)", fixedrange=True, rangemode="tozero"),
                      yaxis2=dict(title="EUR/MWh", overlaying="y", side="right", fixedrange=True, showgrid=False))
    _time_axis(fig)
    return fig


def build_fleet_chart(a, rule: str) -> go.Figure:
    """Standzeitfenster der Fahrzeuge (tatsächliche Zeiten), rot, wenn das Fahrzeug bei Abfahrt Energie vermisst."""
    act = a.act
    short = a.rows[rule].run.shortfall_by_vehicle
    order = np.argsort(act.arr_act, kind="stable")
    fig = go.Figure()
    for color, name, sel in ((C.COLOR_LOAD, "voll geladen", short <= C.FEASIBLE_TOL_KWH), ("#d62728", "Energie fehlt bei Abfahrt", short > C.FEASIBLE_TOL_KWH)):
        idx = [i for i in order if sel[i]]
        fig.add_trace(go.Bar(y=[f"F{i + 1}" for i in idx], x=[(act.dep_act[i] - act.arr_act[i]) * C.DT for i in idx], base=[act.arr_act[i] * C.DT for i in idx],
                             orientation="h", name=name, marker=dict(color=color),
                             hovertemplate="%{y}: Standzeit %{x:.1f} h<extra></extra>"))
    fig.update_layout(margin=dict(l=50, r=20, t=30, b=45), height=max(260, 12 * act.n + 100), barmode="overlay", legend=dict(orientation="h", y=-0.2),
                      yaxis=dict(autorange="reversed", fixedrange=True, type="category", categoryorder="array", categoryarray=[f"F{i + 1}" for i in order]))
    _time_axis(fig)
    return fig


def build_feasible_chart(grid_rows, feasible_share, c_marker: float) -> go.Figure:
    """Anteil der Instanzen, in denen die Regel bei Grenzfaktor c zulässig ist."""
    fig = go.Figure()
    for rule in C.RULES:
        ys = [100.0 * feasible_share(grid_rows, rule, c)[0] / feasible_share(grid_rows, rule, c)[1] for c in C.C_GRID]
        fig.add_trace(go.Scatter(x=list(C.C_GRID), y=ys, name=C.RULE_LABELS[rule], mode="lines+markers", line=dict(color=C.RULE_COLORS[rule], width=2)))
    fig.add_vline(x=c_marker, line=dict(color=C.COLOR_CAP, dash="dot", width=1))
    fig.update_layout(margin=dict(l=50, r=20, t=30, b=45), height=340, legend=dict(orientation="h", y=-0.25), hovermode="x unified",
                      yaxis=dict(title="zulässige Instanzen (%)", range=[-2, 102], fixedrange=True))
    fig.update_xaxes(title_text="Anschlussgrenze (Faktor der kleinsten zulässigen Grenze)", type="log", tickvals=[1, 1.1, 1.3, 1.5, 2, 3, 5], ticktext=["1,0", "1,1", "1,3", "1,5", "2", "3", "5"], fixedrange=True)
    return fig


def build_w_chart(lp_sweep: dict, w_marker: float) -> go.Figure:
    """Mehrkosten der Regeln gegen den exakten Plan über den Leistungspreis (Regeln mit der je Instanz besten Grenze)."""
    ws = lp_sweep["w"]
    xs = list(range(len(ws)))
    fig = go.Figure()
    for rule in C.RULES:
        fig.add_trace(go.Scatter(x=xs, y=[lp_sweep["rows"][w]["rules"][rule]["extra_pct"] for w in ws], name=C.RULE_LABELS[rule], mode="lines+markers",
                                 line=dict(color=C.RULE_COLORS[rule], width=2)))
    if w_marker in ws:
        fig.add_vline(x=ws.index(w_marker), line=dict(color=C.COLOR_CAP, dash="dot", width=1))
    fig.update_layout(margin=dict(l=50, r=20, t=30, b=45), height=360, legend=dict(orientation="h", y=-0.3), hovermode="x unified",
                      yaxis=dict(title="Mehrkosten gegen den exakten Plan (%)", fixedrange=True, rangemode="tozero"))
    fig.update_xaxes(title_text="Leistungspreis (EUR je kW und Nacht)", tickvals=xs, ticktext=[f"{w:g}".replace(".", ",") for w in ws], fixedrange=True)
    return fig


def build_peak_chart(lp_sweep: dict, w_marker: float) -> go.Figure:
    """Zielkonflikt Arbeitspreis gegen Leistungspreis: Spitze des exakten Plans (Faktor der kleinsten zulässigen Grenze) und Aufschlag der Arbeitskosten."""
    ws = lp_sweep["w"]
    xs = list(range(len(ws)))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=[lp_sweep["rows"][w]["lp_peak_ratio"] for w in ws], name="Spitze des exakten Plans (Faktor von P*)", mode="lines+markers",
                             line=dict(color=C.COLOR_LP, width=2)))
    fig.add_trace(go.Scatter(x=xs, y=[lp_sweep["rows"][w]["lp_energy_rise_pct"] for w in ws], name="Arbeitskosten-Aufschlag (%)", yaxis="y2", mode="lines+markers",
                             line=dict(color="#4c78a8", width=2)))
    if w_marker in ws:
        fig.add_vline(x=ws.index(w_marker), line=dict(color=C.COLOR_CAP, dash="dot", width=1))
    fig.update_layout(margin=dict(l=50, r=50, t=30, b=45), height=340, legend=dict(orientation="h", y=-0.3), hovermode="x unified",
                      yaxis=dict(title="Spitze (Faktor von P*)", fixedrange=True, rangemode="tozero"),
                      yaxis2=dict(title="Aufschlag (%)", overlaying="y", side="right", fixedrange=True, showgrid=False, rangemode="tozero"))
    fig.update_xaxes(title_text="Leistungspreis (EUR je kW und Nacht)", tickvals=xs, ticktext=[f"{w:g}".replace(".", ",") for w in ws], fixedrange=True)
    return fig


def build_lead_chart(sweep: dict) -> go.Figure:
    """Zulässige Instanzen der Vorausschau je Vorlauf, daneben LLF als Linie."""
    leads = sweep["leads_h"]
    m = sweep["m"]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=[f"{h:g} h".replace(".", ",") for h in leads], y=[100.0 * sweep["per_lead"][h]["feasible"] / m for h in leads],
                         name="Vorausschau (MPC)", marker=dict(color=C.RULE_COLORS["MPC"])))
    fig.add_hline(y=100.0 * sweep["llf_feasible"] / m, line=dict(color=C.RULE_COLORS["LLF"], width=2, dash="dash"), annotation_text="LLF", annotation_position="top right")
    fig.update_layout(margin=dict(l=50, r=20, t=30, b=45), height=320, showlegend=False, yaxis=dict(title="zulässige Instanzen (%)", range=[0, 105], fixedrange=True),
                      xaxis=dict(title="Vorlauf der Ankündigung", fixedrange=True))
    return fig
