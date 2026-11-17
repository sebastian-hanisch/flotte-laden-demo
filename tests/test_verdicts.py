"""Verdikte (reine Funktionen in fla_evaluation.py) an handgesetzten Werten: Schwellen und jede Zahl im Text."""

import numpy as np

import fla_constants as C
import fla_evaluation as E


def _row(short, cost=100.0, peak=50.0, extra=None):
    import fla_algorithm as A
    run = A.RunResult(short, np.array([short]), cost, peak, np.zeros(C.T), np.array([0.0]))
    return E.RuleRow("x", run, cost, extra)


def _analysis(feasible, lp_total=100.0, hind=0.0, c=1.1):
    s = E.Settings(c=c)
    a = E.Analysis(s, None, None, np.zeros(C.T), 80.0, 80.0 * c)
    for r in C.RULES + ("MPC",):
        short = 0.0 if r in feasible else 3.0
        a.rows[r] = _row(short, cost=110.0 if r == "LLF" else 120.0, extra=(10.0 if r == "LLF" else 20.0) if short == 0 else None)
    a.lp = E.A.PlanResult(lp_total, lp_total, 60.0, np.zeros(C.T)) if lp_total is not None else None
    a.hindsight_short = hind
    return a


def test_verdict_nacht_zwei_regeln_zulaessig_ist_info_mit_den_zahlen():
    kind, text = E.verdict_nacht(_analysis({"LLF", "EDD"}))
    assert kind == "info"
    assert "88 kW" in text and "Faktor 1,10" in text and "P* = 80 kW" in text
    assert "2 von 5 Regeln" in text and "Geringster Spielraum zuerst (LLF)" in text and "Früheste Abfahrt zuerst (EDD)" in text
    assert "10,0 % über dem exakten Plan von 100,00 EUR" in text and "110,00 EUR" in text


def test_verdict_nacht_drei_regeln_ist_erfolg():
    kind, text = E.verdict_nacht(_analysis({"LLF", "EDD", "FCFS"}))
    assert kind == "success" and "3 von 5" in text


def test_verdict_nacht_keine_regel_zulaessig_ist_warnung():
    kind, text = E.verdict_nacht(_analysis(set()))
    assert kind == "warning" and "keine der Regeln" in text and "100,00 EUR" in text


def test_verdict_nacht_ohne_exakten_plan_nennt_den_unvermeidbaren_mangel():
    kind, text = E.verdict_nacht(_analysis({"LLF"}, lp_total=None, hind=12.34))
    assert kind == "warning" and "12,3 kWh" in text


def test_verdict_grenze_schwelle_und_zahlen():
    summ = {r: {"median": m, "q90": m, "max": mx, "m": 20, "n_inf": 0} for r, m, mx in (("FCFS", 1.36, 1.7), ("EDD", 1.19, 1.4), ("LLF", 1.008, 1.01), ("PREIS", 2.99, 3.5))}
    grid = [{"runs": {r: {1.1: (0.0 if (r == "LLF" or i < 3) and r != "FCFS" else 5.0, 1.0, 1.0)} for r in C.RULES}} for i in range(20)]
    kind, text = E.verdict_grenze(summ, grid, 1.1)
    assert kind == "success"
    assert "1,36" in text and "1,19" in text and "1,01" in text and "2,99" in text and "höchstens 1,010" in text
    assert "FCFS 0, EDD 3, LLF 20, PREIS 3" in text
    summ["LLF"]["max"] = 1.2
    assert E.verdict_grenze(summ, grid, 1.1)[0] == "info"


def _lp_sweep():
    ws = [0.0, 0.3, 0.4]
    rows = {0.0: {"PREIS": 0.2, "LLF": 32.7, "EDD": 37.9, "FCFS": 43.9}, 0.3: {"PREIS": 15.0, "LLF": 14.0, "EDD": 21.4, "FCFS": 31.0}, 0.4: {"PREIS": 25.9, "LLF": 12.8, "EDD": 19.6, "FCFS": 29.9}}
    return {"w": ws, "m": 20, "rows": {w: {"lp_peak_ratio": 1.0, "lp_energy_rise_pct": 0.0, "rules": {r: {"extra_pct": v, "c_median": 1.0, "m": 20} for r, v in rr.items()}} for w, rr in rows.items()}}


def test_verdict_leistungspreis_rangfolge_und_kippstelle():
    lp = _lp_sweep()
    assert E.tipping_w(lp) == 0.3
    kind, text = E.verdict_leistungspreis(lp, 0.0)
    assert "Billigste Slots (0,2 %) < Geringster Spielraum zuerst (32,7 %)" in text
    assert "bis w = 0,00 vor LLF und ab w = 0,30 dahinter" in text
    kind, text = E.verdict_leistungspreis(lp, 0.4)
    assert text.index("Geringster Spielraum zuerst (12,8 %)") < text.index("Billigste Slots (25,9 %)")


def test_verdict_leistungspreis_ohne_kippstelle():
    lp = _lp_sweep()
    for w in lp["w"]:
        lp["rows"][w]["rules"]["PREIS"]["extra_pct"] = 1.0
    assert E.tipping_w(lp) is None
    assert "nicht" in E.verdict_leistungspreis(lp, 0.0)[1]


def _lead_sweep(feasible_mpc, llf=10):
    leads = [0.0, 4.0]
    return {"leads_h": leads, "m": 10, "llf_feasible": llf, "hindsight_mean": 0.0,
            "per_lead": {h: {"feasible": f, "cost_vs_llf": [-9.0, -9.2], "short": [0.0]} for h, f in zip(leads, feasible_mpc)}}


def test_verdict_vorlauf_erfolg_warnung_info():
    kind, text = E.verdict_vorlauf(_lead_sweep((0, 10)))
    assert kind == "success" and "0 h: 0, 4 h: 10" in text and "LLF: 10" in text and "9,1 % unter" in text
    assert E.verdict_vorlauf(_lead_sweep((0, 5)))[0] == "warning"
    assert E.verdict_vorlauf(_lead_sweep((0, 10), llf=7))[0] == "info"


def test_verdict_spread_nennt_vorlauf_und_verhaeltnis():
    res = {0.75: {"feasible": {0.0: 0, 2.0: 10}, "m": 10, "needed_h": 2.0}, 1.5: {"feasible": {0.0: 0, 2.0: 5}, "m": 10, "needed_h": None}}
    kind, text = E.verdict_spread(res)
    assert "σ = 0,75 h: 2 h;" in text and "σ = 1,50 h: auch beim größten geprüften Vorlauf nicht alle zulässig" in text and "alle 10 Instanzen" in text


def test_zahlenformat_dezimalkomma():
    assert E.de(1.5, 2) == "1,50"
    assert E.de(1234.56, 1) == "1234,6"
    assert E.hours(2.0) == "2" and E.hours(0.5) == "0,5"
