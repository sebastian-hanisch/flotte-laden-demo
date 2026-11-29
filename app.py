"""Flotte laden: Anschlussgrenze, Leistungspreis, Vorlauf - interaktive Fall-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Eine Flotte lädt über Nacht im Depot unter einer Netzanschlussgrenze. Drei Kernfragen: Wie klein darf die Grenze sein, was ändert ein Leistungspreis,
und wie viel Vorlauf der Ankündigung braucht eine Vorausschau? Aufbau nach DEMO-PLAYBOOK §2.

Lauffähig mit: streamlit run app.py
"""

import dataclasses

import pandas as pd
import streamlit as st

# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)
import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden, bevor einzelne Namen importiert werden

import fla_constants as C
import fla_evaluation as E
from fla_layout import dunkles_design, kopf_css
from fla_presets import (
    bounds,
    init_session_state_defaults,
    load_permalink_settings,
    randomize_seed,
    sidebar_presets,
    sync_query_params,
)
from fla_texts import ASSUMPTIONS_MARKDOWN
from fla_visualization import (
    build_feasible_chart,
    build_fleet_chart,
    build_lead_chart,
    build_load_chart,
    build_peak_chart,
    build_w_chart,
)

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

st.set_page_config(page_title="Flotte laden – Sebastian Hanisch", layout="wide")


# --- Zwischenspeicher: jede Messung nur einmal je Flotten-Einstellung ------------------------------------------------------------------------
def _fleet_key(s: E.Settings) -> E.Settings:
    """Nur die Regler, die eine Messung wirklich ändern; alle anderen auf Standard, damit ein Regler ohne Wirkung keine Neuberechnung auslöst."""
    return dataclasses.replace(E.Settings(), n=s.n, family=s.family, sigma_h=s.sigma_h, price=s.price)


@st.cache_data(show_spinner=False)
def _analysis(settings):
    return E.analyse(settings)


@st.cache_data(show_spinner=False)
def _grid(key):
    return E.sweep_grid(key)


@st.cache_data(show_spinner=False)
def _cstar(key):
    return E.summarize_cstar(E.sweep_cstar(key))


@st.cache_data(show_spinner=False)
def _lp_sweep(key, w):
    return E.sweep_leistungspreis(dataclasses.replace(key, w=w), grid_rows=_grid(key))


@st.cache_data(show_spinner=False)
def _lead_sweep(settings):
    return E.sweep_lead(settings)


@st.cache_data(show_spinner=False)
def _spread_sweep(settings):
    return E.sweep_spread(settings)


@st.cache_data(show_spinner=False)
def _marginal(settings):
    return E.marginal_value(E.analyse(settings))


# --- Kopf ----------------------------------------------------------------------------------------------------------------------------------
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("🔌 Flotte laden: Anschlussgrenze, Leistungspreis, Vorlauf")
st.markdown(
    """
Ein Depot lädt über Nacht eine **Flotte** unter einer festen **Netzanschlussgrenze**: Jedes Fahrzeug kommt zu einer anderen Zeit, braucht bis zur Abfahrt eine Energiemenge, und der Strom kostet
je Stunde etwas anderes; dazu kann ein **Leistungspreis** (Demand Charge) auf die Spitze kommen. Die Demo fragt: **Wie klein darf die Grenze sein, welche Ladereihenfolge hält sie ein, und was kostet es?**
Unten stehen drei Kernfragen mit eigener Messung über 20 feste Zufalls-Seeds (die Vorausschau über die ersten 10): die Grenze, der Leistungspreis und der Vorlauf der Ankündigung.

Am Ende der Seite: der **🔧 Methodenvergleich** (Regeln und exakter Plan), die **📐 Mathematische Formulierung** und die **⚠️ Annahmen und Grenzen** (alle Verteilungen sind angenommen).

Eine kurze Erklärung ohne Formeln öffnet **💬 In einfachen Worten** direkt darunter.
"""
)

# erklaerseite:einfach:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/flotte-laden-erklaert.json, nicht von Hand ändern)
with st.expander("💬 In einfachen Worten"):
    st.markdown(
        """
Ein Depot lädt über Nacht eine Flotte von Elektrofahrzeugen an einem Netzanschluss mit fester Höchstleistung. Jedes Fahrzeug kommt zu einer anderen Zeit, braucht bis zur Abfahrt eine bestimmte Energiemenge, und der Strom kostet je Stunde etwas anderes. Auf die höchste gleichzeitige Leistung kann ein Leistungspreis kommen. Die Demo fragt: Wie klein darf die Anschlussgrenze sein, welche Ladereihenfolge hält sie ein, was ändert ein Leistungspreis, und wie früh müssen die Ankünfte bekannt sein? Verglichen werden vier einfache Regeln, eine Vorausschau mit angekündigten Ankünften und der exakte Plan, der alle Ankünfte im Voraus kennt. Alle Verteilungen und Preise sind Annahmen, keine Messung aus einem echten Depot.

[Ausführlich und verständlich erklärt, mit Fachteil](https://sebastianhanisch.net/flotte-laden-erklaert.html)
        """
    )
# erklaerseite:einfach:end

st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

load_permalink_settings()
init_session_state_defaults()

# --- Seitenleiste --------------------------------------------------------------------------------------------------------------------------
with st.sidebar:
    sidebar_presets()  # Schnellstart oben, das aktive Preset ist hervorgehoben
    st.header("🚗 Flotte")
    n = st.slider("Fahrzeuge n", *bounds("n_slider"), key="n_slider", help="Wie viele Fahrzeuge über Nacht im Depot laden.")
    family = st.selectbox("Flottentyp", C.FAMILIES, key="family_select", format_func=lambda f: C.FAMILY_LABELS[f],
                          help="Nachtparker kommen am Abend und fahren am Morgen; „gemischt“ hat je Fahrzeug mit 40 % Wahrscheinlichkeit einen Kurzparker mit 3 bis 6 Stunden Standzeit; bei „alle gleichzeitig“ kommen alle um 18:00 (Kontrolle).")
    sigma = st.slider("Streuung der Ankunftszeit σ (Stunden)", *bounds("sigma_slider"), step=0.25, key="sigma_slider",
                      help="Standardabweichung der Ankunftszeit um 17:30 Uhr vor der Begrenzung auf 15 bis 21 Uhr (Nachtparker). Bei „alle gleichzeitig“ ohne Wirkung auf die Ankunft.")
    seed = st.number_input("Zufalls-Seed der Flotte", *bounds("seed_input"), key="seed_input", step=1)
    st.button("🎲 Neue Flotte generieren", width="stretch", on_click=randomize_seed)

    st.header("🔌 Anschluss und Preise")
    c_f = st.slider("Anschlussgrenze (Faktor von P*)", *bounds("c_slider"), step=0.01, key="c_slider",
                    help="P* ist die kleinste Grenze, bei der für diese Flotte ein zulässiger Plan existiert (LP). Faktor 1,00: genau P*; 1,50: 50 % darüber.")
    price = st.selectbox("Strompreis-Verlauf", C.PRICE_FORMS, key="price_select", format_func=lambda p: C.PRICE_LABELS[p],
                         help="Großhandelspreis je Stunde, ab 14:00 Uhr über 24 Stunden gelegt (drei Beispieltage aus battery-arbitrage-demo; „flach“ als Kontrolle).")
    w = st.slider("Leistungspreis w (EUR je kW und Nacht)", *bounds("w_slider"), step=0.05, key="w_slider",
                  help="Kosten je kW der höchsten Spitze dieser Nacht, zusätzlich zum Energiepreis. Ein Parameter, kein Tarif.")

    st.header("📡 Ankündigung und Fehler")
    st.caption("Wirkt auf das Ergebnis der Nacht und auf Kernfrage 3; Kernfrage 1 und 2 rechnen mit genauer Ankündigung.")
    lead_h = st.slider("Vorlauf der Ankündigung (Stunden)", *bounds("lead_slider"), step=0.5, key="lead_slider",
                       help="Wie lange vor der Ankunft die Vorausschau (MPC) ein Fahrzeug schon kennt. Wirkt nur auf die Vorausschau.")
    err_arr = st.slider("Fehler der Ankunftsmeldung (Minuten)", *bounds("err_arr_slider"), step=15, key="err_arr_slider",
                        help="Standardabweichung, mit der die tatsächliche Ankunft von der angekündigten abweicht.")
    err_dep = st.slider("Fehler der Abfahrtszeit (Minuten)", *bounds("err_dep_slider"), step=15, key="err_dep_slider",
                        help="Standardabweichung, mit der die tatsächliche Abfahrt von der angekündigten abweicht.")
    err_energy = st.slider("Fehler des Energiebedarfs (%)", *bounds("err_energy_slider"), step=5, key="err_energy_slider",
                           help="Standardabweichung des tatsächlichen Bedarfs im Verhältnis zum angekündigten.")
    res_energy = st.slider("Reserve: mehr Energie planen (%)", *bounds("res_energy_slider"), step=5, key="res_energy_slider",
                           help="Alle Regeln planen mit diesem Anteil mehr Energie als angekündigt.")
    res_time = st.slider("Reserve: früher fällig (Stunden)", *bounds("res_time_slider"), step=1, key="res_time_slider",
                         help="Alle Regeln planen mit einer um diese Zeit früheren Abfahrt.")

    st.header("👁️ Anzeige")
    rule_view = st.selectbox("Regel im Diagramm", C.RULES + ("MPC",), key="rule_select", format_func=lambda r: C.RULE_LABELS[r],
                             help="Welche Regel das Lastdiagramm und die Standzeiten unten zeigen.")

sync_query_params({
    "n_slider": int(n), "family_select": family, "sigma_slider": float(sigma), "price_select": price, "c_slider": float(c_f), "w_slider": float(w),
    "lead_slider": float(lead_h), "err_arr_slider": int(err_arr), "err_dep_slider": int(err_dep), "err_energy_slider": int(err_energy),
    "res_energy_slider": int(res_energy), "res_time_slider": int(res_time), "rule_select": rule_view, "seed_input": int(seed),
})

settings = E.Settings(n=int(n), family=family, sigma_h=float(sigma), price=price, c=float(c_f), w=float(w), lead_h=float(lead_h), err_arr_min=int(err_arr),
                      err_dep_min=int(err_dep), err_energy_pct=int(err_energy), res_energy_pct=int(res_energy), res_time_h=int(res_time), rule_view=rule_view,
                      seed=int(seed))
key = _fleet_key(settings)

with st.spinner("Rechne die Nacht (vier Regeln, Vorausschau, exakter Plan) ..."):
    a = _analysis(settings)


# --- Ergebnis ------------------------------------------------------------------------------------------------------------------------------
def _show(x, nd=2):
    return "–" if x is None else E.de(x, nd)


st.markdown("## 🎯 Ergebnis dieser Nacht")
row = a.rows[rule_view]
m1, m2, m3, m4 = st.columns(4)
m1.metric("Kleinste zulässige Grenze P*", f"{E.de(a.p_star, 0)} kW", help="LP: kleinste Grenze, bei der alle Fahrzeuge bis zur Abfahrt ihre Energie bekommen können (mit den angekündigten Daten).")
m2.metric("Anschlussgrenze", f"{E.de(a.cap, 0)} kW", delta=f"Faktor {E.de(settings.c, 2)}", delta_color="off")
m3.metric(f"Fehlende Energie ({rule_view})", f"{E.de(row.run.shortfall, 1)} kWh", delta=f"{row.run.vehicles_short} Fahrzeuge", delta_color="off")
if a.lp is not None:
    m4.metric(f"Gesamtkosten ({rule_view})", f"{E.de(row.total, 2)} EUR", delta=f"{E.de(row.total - a.lp.total, 2)} EUR gegen exakt", delta_color="inverse")
else:
    m4.metric(f"Gesamtkosten ({rule_view})", f"{E.de(row.total, 2)} EUR", delta="kein exakter Plan", delta_color="off")

table = []
for rule in C.RULES + ("MPC",):
    r = a.rows[rule]
    table.append({"Regel": C.RULE_LABELS[rule], "zulässig": "ja" if r.run.feasible else "nein", "fehlende Energie (kWh)": r.run.shortfall,
                  "Fahrzeuge mit Mangel": r.run.vehicles_short, "Arbeitskosten (EUR)": r.run.energy_cost, "Spitze (kW)": r.run.peak,
                  "Gesamt mit Leistungspreis (EUR)": r.total, "Mehrkosten gegen exakt (%)": r.extra_vs_lp_pct})
if a.lp is not None:
    table.append({"Regel": C.RULE_LABELS["LP"], "zulässig": "ja", "fehlende Energie (kWh)": 0.0, "Fahrzeuge mit Mangel": 0, "Arbeitskosten (EUR)": a.lp.energy_cost,
                  "Spitze (kW)": a.lp.peak, "Gesamt mit Leistungspreis (EUR)": a.lp.total, "Mehrkosten gegen exakt (%)": 0.0})
st.dataframe(
    pd.DataFrame(table), hide_index=True, width="stretch",
    column_config={
        "fehlende Energie (kWh)": st.column_config.NumberColumn(format="%.1f"), "Arbeitskosten (EUR)": st.column_config.NumberColumn(format="%.2f"),
        "Spitze (kW)": st.column_config.NumberColumn(format="%.0f"), "Gesamt mit Leistungspreis (EUR)": st.column_config.NumberColumn(format="%.2f"),
        "Mehrkosten gegen exakt (%)": st.column_config.NumberColumn(format="%.1f %%"),
    },
)
kind, text = E.verdict_nacht(a)
getattr(st, kind)(text)
st.plotly_chart(build_load_chart(a, rule_view, a.lp.load if a.lp is not None else None), width="stretch", key="main_chart")
st.caption("Durchgezogen: die gewählte Regel; gepunktet: der exakte Plan (LP mit Voraussicht auf alle Ankünfte, minimiert Energie- plus Leistungskosten); gestrichelt: die Anschlussgrenze; grau: der Strompreis.")
with st.expander("🚗 Standzeiten der Flotte (rot: Energie fehlt bei Abfahrt)"):
    st.plotly_chart(build_fleet_chart(a, rule_view), width="stretch", key="fleet_chart")

st.markdown("---")

# --- Kernfragen ----------------------------------------------------------------------------------------------------------------------------
st.markdown("## ❓ Kernfragen")
st.caption(f"Jede Messung: {settings.n} Fahrzeuge, Flottentyp „{C.FAMILY_LABELS[settings.family].split(" (")[0]}“, Streuung der Ankunft {E.de(settings.sigma_h, 2)} Stunden, Preis „{C.PRICE_LABELS[settings.price]}“, "
           f"{len(C.SWEEP_SEEDS)} feste Zufalls-Seeds ({C.SWEEP_SEEDS[0]} bis {C.SWEEP_SEEDS[-1]}), genaue Ankündigung. Ändert sich eine dieser Einstellungen, wird neu gemessen.")

st.subheader("1️⃣ Wie klein darf die Anschlussgrenze sein?")
with st.spinner(f"Messe die Regeln über {len(C.SWEEP_SEEDS)} Flotten und ein Gitter von Grenzen (Bisektion je Regel; je nach Rechner etwa eine halbe Minute) ..."):
    grid_rows = _grid(key)
    cstar = _cstar(key)
kind, text = E.verdict_grenze(cstar, grid_rows, settings.c)
getattr(st, kind)(text)
st.plotly_chart(build_feasible_chart(grid_rows, E.feasible_share, settings.c), width="stretch", key="feasible_chart")
st.caption("Anteil der Flotten, in denen die Regel jedem Fahrzeug die volle Energie bis zur Abfahrt lädt, über den Faktor der Anschlussgrenze. Gestrichelt: der gewählte Faktor.")
st.dataframe(
    pd.DataFrame([{"Regel": C.RULE_LABELS[r], "c* Median": cstar[r]["median"], "c* 90-%-Quantil": cstar[r]["q90"], "c* Maximum": cstar[r]["max"]} for r in C.RULES]),
    hide_index=True, width="stretch",
    column_config={k: st.column_config.NumberColumn(format="%.3f") for k in ("c* Median", "c* 90-%-Quantil", "c* Maximum")},
)
st.caption("c* = kleinster Grenzfaktor, bei dem die Regel zulässig ist (Bisektion, Toleranz 0,002; setzt voraus, dass Zulässigkeit mit größerer Grenze nicht verloren geht: für die Preisregel stimmt das nicht immer, "
           "dann ist c* die kleinste auf dem Bisektionspfad gefundene zulässige Grenze).")

st.subheader("2️⃣ Was ändert ein Leistungspreis?")
with st.spinner("Rechne den exakten Plan für 15 Leistungspreise und bewerte die Regeln ..."):
    lp_sweep = _lp_sweep(key, settings.w)
kind, text = E.verdict_leistungspreis(lp_sweep, settings.w)
getattr(st, kind)(text)
c1, c2 = st.columns(2)
c1.plotly_chart(build_w_chart(lp_sweep, settings.w), width="stretch", key="w_chart")
c2.plotly_chart(build_peak_chart(lp_sweep, settings.w), width="stretch", key="peak_chart")
st.caption("Links: Mehrkosten der Regeln gegen den exakten Plan; jede Regel bekommt je Flotte und Leistungspreis die für sie beste zulässige Grenze aus dem Gitter (das ist günstig für die Regeln: "
           "der Betreiber wählt die Grenze). Rechts: Zielkonflikt des exakten Plans, Spitze gegen Energiekosten. Gestrichelt: der gewählte Leistungspreis.")

st.subheader("3️⃣ Wie viel Vorlauf braucht die Ankündigung, und was kosten Fehler?")
st.markdown(
    f"Die **Vorausschau (Model Predictive Control, MPC)** löst je Viertelstunde ein LP über alle Fahrzeuge, die sie schon kennt, und läuft nur mit den angekündigten Werten. Gemessen werden {len(C.SWEEP_SEEDS_MPC)} Flotten, "
    f"Anschlussgrenze Faktor {E.de(settings.c, 2)}, Fehler und Reserve wie in der Seitenleiste. Die Messung löst je Flotte einige hundert LPs; deshalb startet sie auf Knopfdruck."
)
lead_key = dataclasses.replace(key, c=settings.c, err_arr_min=settings.err_arr_min, err_dep_min=settings.err_dep_min, err_energy_pct=settings.err_energy_pct,
                               res_energy_pct=settings.res_energy_pct, res_time_h=settings.res_time_h)
if st.button("Vorlauf messen (Vorausschau gegen LLF)", key="lead_start"):
    st.session_state["lead_done"] = lead_key
if st.session_state.get("lead_done") == lead_key:
    with st.spinner("Rechne die Vorausschau für fünf Vorlaufstufen (je nach Rechner etwa eine Minute) ..."):
        lead_res = _lead_sweep(lead_key)
    kind, text = E.verdict_vorlauf(lead_res)
    getattr(st, kind)(text)
    st.plotly_chart(build_lead_chart(lead_res), width="stretch", key="lead_chart")
    st.caption("Zulässig heißt: Mangel höchstens so groß wie der unvermeidbare Mangel (LP mit den tatsächlichen Daten bei derselben Grenze) plus Toleranz. Gestrichelt: LLF. Bei Vorlauf-Stufen mit unzulässigen Flotten fehlt der Vorausschau Energie; ihre Kosten sind dort nicht mit denen von LLF vergleichbar.")
st.markdown("**Wie hängt der nötige Vorlauf an der Streuung der Ankunft?** (drei Streuungen, genaue Ankündigung, keine Reserve)")
spread_key = dataclasses.replace(key, c=settings.c)
if st.button("Streuungen vergleichen", key="spread_start"):
    st.session_state["spread_done"] = spread_key
if st.session_state.get("spread_done") == spread_key:
    with st.spinner("Rechne 3 Streuungen × 10 Flotten × 5 Vorlaufstufen (je nach Rechner ein bis drei Minuten) ..."):
        spread_res = _spread_sweep(spread_key)
    kind, text = E.verdict_spread(spread_res)
    getattr(st, kind)(text)
    st.dataframe(
        pd.DataFrame([{"Streuung σ (h)": sig, **{f"Vorlauf {E.hours(h)} h": d["feasible"][h] for h in d["feasible"]}} for sig, d in spread_res.items()]),
        hide_index=True, width="stretch", column_config={"Streuung σ (h)": st.column_config.NumberColumn(format="%.2f")},
    )
    st.caption(f"Zulässige Flotten von {next(iter(spread_res.values()))['m']} je Streuung und Vorlauf.")

st.markdown("---")

# --- Methodenvergleich ---------------------------------------------------------------------------------------------------------------------
with st.expander("🔧 Wie wir das erreichen – vollständiger Methodenvergleich"):
    tab_rules, tab_exact = st.tabs(["Regeln im Überblick", "🧮 Exakt (LP)"])
    with tab_rules:
        st.markdown(
            """
| Verfahren | Reihenfolge der Fahrzeuge je Viertelstunde | Was es weiß | Was es nicht beachtet |
|---|---|---|---|
| **FCFS** (sofort laden) | wer zuerst ankam | nur die schon angekommenen Fahrzeuge | Abfahrt und Restenergie |
| **EDD** (früheste Abfahrt zuerst) | früheste Abfahrt zuerst | angekommene Fahrzeuge, ihre Abfahrt | wie lange ein Fahrzeug bei Höchstleistung noch laden muss |
| **LLF** (geringster Spielraum zuerst) | kleinster Spielraum zuerst: Restzeit minus Restenergie geteilt durch Höchstleistung | angekommene Fahrzeuge, Abfahrt, Restenergie | den Strompreis |
| **Preisregel** | lädt, wenn die aktuelle Viertelstunde zu den für das Fahrzeug billigsten seines Restfensters gehört; kritische Fahrzeuge (Spielraum 0) zuerst | angekommene Fahrzeuge, Preise im Voraus | dass mehrere Fahrzeuge dieselben billigen Slots wählen können |
| **Vorausschau (MPC)** | je Viertelstunde ein LP über alle angekündigten Fahrzeuge, nur der erste Schritt zählt; fällt auf LLF zurück, wenn das LP unzulässig ist | angekündigte Fahrzeuge bis zum Vorlauf, Preise | Abweichungen der Wirklichkeit von der Ankündigung |
| **Exakter Plan (LP)** | optimaler Plan für die ganze Nacht | alle Fahrzeuge der Nacht im Voraus (nicht online möglich) | – (Referenz) |

Jede Online-Regel gibt die Anschlussgrenze der Reihe nach an die Fahrzeuge weiter, jedes mit höchstens seiner Ladeleistung und höchstens seinem Restbedarf.
"""
        )
    with tab_exact:
        st.markdown("Der exakte Plan kennt alle Ankünfte im Voraus und löst ein lineares Programm (`scipy.optimize.linprog`, HiGHS): die Kosten sind Energie mal Preis, bei Leistungspreis kommt die Spitze dazu. "
                    "Er ist die Referenz, gegen die alle Regeln und die Mehrkosten oben gerechnet werden.")
        if st.button("Exakt rechnen (Plan und Wert zusätzlicher Anschlussleistung)", key="exact_start"):
            st.session_state["exact_done"] = settings
        if st.session_state.get("exact_done") == settings:
            with st.spinner("Löse zwei lineare Programme ..."):
                value = _marginal(settings)
            if a.lp is None:
                st.warning("Bei dieser Grenze und den tatsächlichen Daten gibt es keinen zulässigen Plan.")
            else:
                e1, e2, e3 = st.columns(3)
                e1.metric("Gesamtkosten (exakt)", f"{E.de(a.lp.total, 2)} EUR")
                e2.metric("Spitze des exakten Plans", f"{E.de(a.lp.peak, 0)} kW")
                e3.metric("Wert zusätzlicher Anschlussleistung", "–" if value is None else f"{E.de(value, 2)} EUR je kW", help="Rückgang der Arbeitskosten, wenn die Grenze um 2 % wächst, je zusätzlichem kW (ohne Leistungspreis).")

with st.expander("📐 Mathematische Formulierung"):
    # erklaerseite:lesehilfe:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/flotte-laden-erklaert.json, nicht von Hand ändern)
    st.markdown(
        r"""
**Lesehilfe.** Gegeben sind die Fahrzeuge mit Ankunft, Abfahrt, Energiebedarf und Höchstleistung, ein Preis je Viertelstunde und eine Anschlussgrenze. Gesucht ist ein Ladeplan, der jedem Fahrzeug bis zur Abfahrt genau seinen Bedarf liefert, die Grenze nie überschreitet und möglichst wenig kostet. Die Leistung ist stetig (jeder Wert zwischen 0 und der Höchstleistung); ohne Mindestleistung ist das ein lineares Programm.

| Symbol | Bedeutung |
|---|---|
| $i = 1, \dots, n$ | Fahrzeug |
| $t = 1, \dots, T$ | Viertelstunde, $T = 96$, $\Delta t = 0{,}25$ h |
| $a_i,\ d_i$ | Ankunft und Abfahrt in Viertelstunden (Abfahrt exklusiv) |
| $e_i$ | Energiebedarf (kWh) |
| $p_i$ | Höchstleistung des Fahrzeugs (kW) |
| $\pi_t$ | Strompreis (EUR/kWh) in Viertelstunde $t$ |
| $P$, $P^*$ | Anschlussgrenze (kW), kleinste zulässige Grenze (Minimum von $P$ unter den Bedingungen der Zulässigkeit) |
| $w$ | Leistungspreis (EUR je kW) |
| $x_{it}$ | Ladeleistung von Fahrzeug $i$ in Viertelstunde $t$ (kW), Entscheidungsvariable |
| $\Lambda$ | Spitze der Nacht (kW), Entscheidungsvariable |
| $\ell_i(t)$, $r_i(t)$ | Spielraum und noch fehlende Energie von Fahrzeug $i$ zu Beginn von Viertelstunde $t$ |

[Schritt für Schritt erklärt, mit Herleitung und Literatur](https://sebastianhanisch.net/flotte-laden-erklaert.html#fachleute)
        """
    )
    # erklaerseite:lesehilfe:end
    st.markdown(
        """
**Zulässigkeit** (für jedes Fahrzeug $i$ und jede Viertelstunde $t$ mit $a_i \\le t < d_i$; außerhalb der Standzeit ist $x_{it} = 0$):

$$\\sum_{t=a_i}^{d_i-1} \\Delta t\\, x_{it} = e_i, \\qquad 0 \\le x_{it} \\le p_i, \\qquad \\sum_{i} x_{it} \\le P .$$

**Kleinste zulässige Grenze** $P^*$: das Minimum von $P$ unter diesen Bedingungen (ein LP; $P \\ge P^*$ genau dann, wenn ein zulässiger Plan existiert). Zulässigkeit bei gegebenem $P$ ist ein Maximalfluss:
Quelle $\\to$ Fahrzeug $i$ (Kapazität $e_i$), Fahrzeug $i \\to$ Viertelstunde $t$ (Kapazität $p_i \\Delta t$), Viertelstunde $t \\to$ Senke (Kapazität $P \\Delta t$); zulässig genau dann, wenn der Maximalfluss $\\sum_i e_i$ beträgt.

**Kosten:**

$$\\min \\; \\sum_{i}\\sum_{t} \\pi_t\\, \\Delta t\\, x_{it} + w\\,\\Lambda \\qquad \\text{mit} \\qquad \\sum_i x_{it} \\le \\Lambda \\le P \\ \\ \\forall t .$$

**Spielraum** (Laxity; die Größe, nach der LLF ordnet): $\\ell_i(t) = (d_i - t)\\,\\Delta t - r_i(t)/p_i$, mit $r_i(t)$ der noch fehlenden Energie von Fahrzeug $i$ zu Beginn von Viertelstunde $t$. Bei $\\ell_i(t) = 0$ muss das Fahrzeug
ab jetzt mit voller Leistung laden. Die Regeln, die Vorausschau und die Behandlung von Abweichungen der Wirklichkeit von der Ankündigung stehen oben im Methodenvergleich; der Formelblock beschreibt das vollständige
Modell mit genauer Ankündigung.
"""
    )

with st.expander("⚠️ Annahmen und Grenzen"):
    st.markdown(ASSUMPTIONS_MARKDOWN)

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html)."
)
