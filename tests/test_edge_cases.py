"""Randfälle: ein Fahrzeug, zwei Fahrzeuge, Gleichstände, Grenze genau P*, riesige Grenze, Extremwerte der Regler."""

import numpy as np
import pytest

import fla_algorithm as A
import fla_constants as C
import fla_evaluation as E
from fla_scenario import Scenario, make_fleet, price_vector


def klein(arr, dep, e, p) -> Scenario:
    a, d, e, p = np.array(arr), np.array(dep), np.array(e, float), np.array(p, float)
    return Scenario(a, d, e, p, a.copy(), d.copy(), e.copy())


def test_ein_fahrzeug():
    sc = klein([4], [20], [30.0], [11.0])
    ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
    assert ps == pytest.approx(30.0 / (16 * C.DT))      # gleichmäßig über 16 Slots = 4 h: 7,5 kW (unter der Höchstleistung)
    for rule in C.RULES + ("MPC",):
        r = A.run(sc, ps * 1.0001, price_vector("volatil"), rule)
        assert r.delivered[0] <= 30.0 + 1e-9
    assert A.run(sc, ps * 1.5, price_vector("flach"), "LLF").feasible


def test_zwei_gleiche_fahrzeuge_gleichstand():
    sc = klein([0, 0], [8, 8], [10.0, 10.0], [11.0, 11.0])
    pv = price_vector("flach")
    for rule in C.RULES:
        r = A.run(sc, 11.0, pv, rule)
        assert r.delivered.sum() <= 20.0 + 1e-9
    # zusammen 20 kWh in 2 Stunden bei 11 kW Grenze (22 kWh möglich): zulässig mit jeder Regel, die Last verteilt, LLF und EDD ordnen nach Index
    assert A.run(sc, 11.0, pv, "LLF").feasible


def test_grenze_genau_pstar_llf_hoechstens_geringer_mangel():
    for seed in range(3):
        sc = make_fleet(15, seed, "gemischt")
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        r = A.run(sc, ps, price_vector("flach"), "LLF")
        assert r.shortfall <= 0.02 * float(sc.e_ann.sum())    # Teilslot-Rundung, kein Totalausfall


def test_riesige_grenze_alle_online_regeln_zulaessig_und_gleich_teuer_bei_flachem_preis():
    sc = make_fleet(10, 2, "nacht")
    pv = price_vector("flach")
    kosten = []
    for rule in ("FCFS", "EDD", "LLF"):
        r = A.run(sc, 1e6, pv, rule)
        assert r.feasible
        kosten.append(r.energy_cost)
    assert max(kosten) - min(kosten) < 1e-9


def test_extreme_regler_werte_laufen_durch():
    for kw in ({"n": C.N_MIN, "c": C.C_MIN}, {"n": C.N_MAX, "c": C.C_MAX, "w": C.W_MAX}, {"sigma_h": C.SIGMA_MIN}, {"sigma_h": C.SIGMA_MAX, "family": "gemischt"},
               {"family": "gleichzeitig", "price": "negativ"}, {"err_arr_min": 90, "err_dep_min": 120, "err_energy_pct": 20, "res_energy_pct": 20, "res_time_h": 4, "lead_h": 8.0},
               {"price": "flach", "w": 2.0, "lead_h": 0.0}):
        a = E.analyse(E.Settings(**kw))
        assert a.cap > 0 and set(a.rows) == set(C.RULES) | {"MPC"}
        kind, text = E.verdict_nacht(a)
        assert kind in ("success", "info", "warning") and text


def test_mit_fehlern_kann_der_exakte_plan_fehlen_und_der_mangel_ist_unvermeidbar():
    a = E.analyse(E.Settings(n=20, c=1.0, err_dep_min=120, err_energy_pct=20, seed=4))
    if a.lp is None:
        assert a.hindsight_short > 0
        for r in a.rows.values():
            assert r.run.shortfall >= a.hindsight_short - 1e-6        # keine Regel unterbietet den unvermeidbaren Mangel
            assert r.extra_vs_lp_pct is None


def test_prozent_ohne_referenz():
    assert E.extra_pct(5.0, 0.0) is None and E.extra_pct(5.0, None) is None
    assert E.extra_pct(110.0, 100.0) == pytest.approx(10.0)
    assert E.extra_pct(90.0, 100.0) == pytest.approx(-10.0)
