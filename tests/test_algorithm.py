"""Kern gegen Handrechnung: kleinste zulässige Grenze, kostenminimaler Plan, Regeln an Mini-Instanzen von Hand (DEMO-PLAYBOOK §1b)."""

import numpy as np
import pytest

import fla_algorithm as A
import fla_constants as C
from fla_scenario import Scenario, make_fleet, price_vector, with_errors


def klein(arr, dep, e, p) -> Scenario:
    a, d, e, p = np.array(arr), np.array(dep), np.array(e, float), np.array(p, float)
    return Scenario(a, d, e, p, a.copy(), d.copy(), e.copy())


def preis(werte):
    v = np.zeros(C.T)
    v[: len(werte)] = werte
    return v


def test_kleinste_grenze_handrechnung():
    # zwei Fahrzeuge, gleiches Fenster von 4 Slots (1 Stunde), je 5 kWh, Höchstleistung 100: zusammen 10 kWh in 1 h = 10 kW
    sc = klein([0, 0], [4, 4], [5.0, 5.0], [100.0, 100.0])
    assert A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p) == pytest.approx(10.0)


def test_kleinste_grenze_wird_von_der_hoechstleistung_bestimmt():
    # ein Fahrzeug 10 kWh in 4 Slots (1 h) mit Höchstleistung 10 kW: braucht volle Leistung, P* = 10 kW (nicht 10 kWh / 1 h bei mehr Leistung)
    sc = klein([0], [4], [10.0], [10.0])
    assert A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p) == pytest.approx(10.0)
    # dasselbe Fahrzeug mit 20 kW Höchstleistung: 10 kWh in 1 h, P* ebenfalls 10 kW (gleichmäßig verteilt)
    sc = klein([0], [4], [10.0], [20.0])
    assert A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p) == pytest.approx(10.0)


def test_kosten_handrechnung():
    # ein Fahrzeug, 2 kWh, Slots 0 bis 3 mit Preisen 0,04 / 0,03 / 0,02 / 0,01 EUR/kWh, Grenze 4 kW: je Slot höchstens 1 kWh
    # billigste zwei Slots: 2 (0,02) und 3 (0,01): Kosten 1 · 0,02 + 1 · 0,01 = 0,03 EUR
    sc = klein([0], [4], [2.0], [100.0])
    res = A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, preis([0.04, 0.03, 0.02, 0.01]), 0.0, 4.0)
    assert res.energy_cost == pytest.approx(0.03)
    assert res.load[3] == pytest.approx(4.0) and res.load[2] == pytest.approx(4.0)
    assert res.peak == pytest.approx(4.0)


def test_leistungspreis_verteilt_die_last():
    # 2 kWh in 2 Slots zu 0,10 EUR/kWh, Höchstleistung 100: ohne Leistungspreis ist alles gleich teuer (0,20 EUR), mit w = 1 EUR/kW lohnt Verteilen:
    # in einem Slot 8 kW (Spitze 8): 0,20 + 8 = 8,20; auf zwei Slots je 4 kW: 0,20 + 4 = 4,20
    sc = klein([0], [2], [2.0], [100.0])
    pv = preis([0.10, 0.10])
    res = A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, pv, 1.0, None)
    assert res.peak == pytest.approx(4.0)
    assert res.total == pytest.approx(4.20)
    assert res.energy_cost == pytest.approx(0.20)


def test_edd_scheitert_und_llf_nicht():
    # Fahrzeug A: 4 Slots (1 h), braucht 10 kWh bei 10 kW Höchstleistung, also Spielraum 0; Fahrzeug B: früher fällig (2 Slots), 2,5 kWh bei 10 kW.
    # Grenze 15 kW: EDD bedient B zuerst (10 kW), A bekommt nur 5 kW im ersten Slot und holt es nie ein; LLF bedient A zuerst.
    sc = klein([0, 0], [4, 2], [10.0, 2.5], [10.0, 10.0])
    pv = price_vector("flach")
    assert A.run(sc, 15.0, pv, "LLF").feasible
    assert not A.run(sc, 15.0, pv, "EDD").feasible
    assert A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p) <= 15.0 + 1e-9


def test_fcfs_handrechnung():
    # A kommt in Slot 0, B in Slot 1, beide brauchen 5 kWh, Höchstleistung 20 kW, Grenze 10 kW, Abfahrt Slot 3 (A und B): A lädt Slot 0 mit 10 kW (2,5 kWh),
    # Slot 1 weiter A (FCFS: A zuerst): 2,5 kWh -> A voll nach 2 Slots; B lädt ab Slot 2 mit 10 kW: nur 1 Slot bis Abfahrt = 2,5 kWh -> 2,5 kWh fehlen.
    sc = klein([0, 1], [3, 3], [5.0, 5.0], [20.0, 20.0])
    r = A.run(sc, 10.0, price_vector("flach"), "FCFS")
    assert r.delivered[0] == pytest.approx(5.0)
    assert r.delivered[1] == pytest.approx(2.5)
    assert r.shortfall == pytest.approx(2.5)
    assert r.vehicles_short == 1


def test_preisregel_verschiebt_in_billige_slots():
    # ein Fahrzeug, 2,5 kWh bei 10 kW (1 Slot nötig), Fenster Slot 0 bis 3, Preis fällt: 0,4 / 0,3 / 0,2 / 0,1: lädt im letzten Slot
    sc = klein([0], [4], [2.5], [10.0])
    r = A.run(sc, 100.0, preis([0.4, 0.3, 0.2, 0.1]), "PREIS")
    assert r.load[3] == pytest.approx(10.0) and r.load[:3].sum() == pytest.approx(0.0)
    assert r.energy_cost == pytest.approx(0.25)


def test_luecke_fehler_und_hindsight():
    # angekündigt: Abfahrt Slot 4; tatsächlich schon Slot 2: von 10 kW bei 4 Slots (10 kWh) bleiben 2 Slots = 5 kWh; unvermeidbarer Mangel 5 kWh
    ann = klein([0], [4], [10.0], [10.0])
    act = Scenario(ann.arr_ann, ann.dep_ann, ann.e_ann, ann.p, ann.arr_act, np.array([2]), ann.e_act)
    r = A.run(act, 10.0, price_vector("flach"), "LLF")
    assert r.shortfall == pytest.approx(5.0)
    assert A.min_shortfall(act.arr_act, act.dep_act, act.e_act, act.p, 10.0) == pytest.approx(5.0)


def test_regeln_halten_grenze_und_energie_ein():
    pv = price_vector("volatil")
    for seed in range(4):
        sc = make_fleet(15, seed, "gemischt")
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        for rule in C.RULES + ("MPC",):
            r = A.run(sc, ps * 1.3, pv, rule, lead=16)
            assert r.load.max() <= ps * 1.3 + 1e-9
            assert (r.delivered <= sc.e_act + 1e-9).all() and (r.delivered >= 0).all()
            assert r.peak == pytest.approx(r.load.max())


def test_generator_innerhalb_der_grenzen():
    for fam in C.FAMILIES:
        for sigma in (0.5, 1.5, 2.5):
            sc = make_fleet(40, 7, fam, sigma)
            assert (sc.arr_ann >= 0).all() and (sc.dep_ann <= C.T).all() and (sc.dep_ann > sc.arr_ann).all()
            assert (sc.e_ann <= C.E_SHARE_OF_FULL * sc.p * (sc.dep_ann - sc.arr_ann) * C.DT + 1e-9).all()
            assert set(np.unique(sc.p)) <= {C.P_LOW_KW, C.P_HIGH_KW}
    assert (make_fleet(10, 3, "gleichzeitig").arr_ann == int(round((18 - C.T0_HOUR) * 4))).all()


def test_generator_ist_deterministisch_und_die_fehler_sind_es_auch():
    a, b = make_fleet(12, 5, "nacht"), make_fleet(12, 5, "nacht")
    assert (a.arr_ann == b.arr_ann).all() and (a.e_ann == b.e_ann).all()
    x, y = with_errors(a, 5, 2, 2, 0.1), with_errors(b, 5, 2, 2, 0.1)
    assert (x.arr_act == y.arr_act).all() and np.allclose(x.e_act, y.e_act)
    null = with_errors(a, 5, 0, 0, 0.0)
    assert (null.arr_act == a.arr_ann).all() and (null.dep_act == a.dep_ann).all() and np.allclose(null.e_act, a.e_ann)


def test_preisvektoren():
    assert price_vector("flach")[0] == pytest.approx(0.15)
    v = price_vector("volatil")
    assert len(v) == C.T and v[0] == pytest.approx(C.PRICE_PRESETS["volatil"][14] / 1000.0)   # Slot 0 = 14:00 Uhr = Stunde 14
    assert v[40] == pytest.approx(C.PRICE_PRESETS["volatil"][0] / 1000.0)                      # Slot 40 = 14 + 10 = 24:00 = Stunde 0
