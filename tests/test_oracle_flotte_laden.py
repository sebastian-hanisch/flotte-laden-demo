"""Orakel-Tests flotte-laden-demo: der LP-Kern gegen andere Rechenwege (DEMO-PLAYBOOK §12).

* kleinste zulässige Grenze P* und unvermeidbarer Mangel: Maximalfluss in networkx (ganzzahlig skaliert), unabhängig vom LP;
* kostenminimaler Plan: Min-Cost-Flow (networkx.network_simplex) auf ganzzahligen Einheiten zu 0,25 kWh;
* kostenminimaler Plan auf Mini-Instanzen: Vollaufzählung aller ganzzahligen Leistungen;
* Plan mit Leistungspreis: Minimum über ein Gitter von Grenzen des Plans ohne Leistungspreis;
* Vorausschau bei Kenntnis des ganzen Tages gegen den exakten Plan; Regelkosten gegen die untere Schranke des LP.
Die angezeigten Kennzahlen (P*, Mangel, Gesamtkosten, Wert zusätzlicher Leistung) laufen durch dieselben Prüfungen."""

import itertools
import math

import numpy as np
import pytest

import fla_algorithm as A
import fla_constants as C
import fla_evaluation as E
from fla_scenario import make_fleet, price_vector, with_errors

nx = pytest.importorskip("networkx")
SCALE = 10**6          # kWh -> ganzzahlige Millionstel


def _flow_value(arr, dep, e, p, cap) -> float:
    """Größter Fluss (kWh) Quelle -> Fahrzeug -> Slot -> Senke bei Grenze cap (kW); unabhängig vom LP."""
    g = nx.DiGraph()
    for i in range(len(p)):
        g.add_edge("s", ("v", i), capacity=int(round(e[i] * SCALE)))
        for t in range(int(arr[i]), int(dep[i])):
            g.add_edge(("v", i), ("t", t), capacity=int(round(p[i] * C.DT * SCALE)))
    for t in range(C.T):
        g.add_edge(("t", t), "z", capacity=int(math.floor(cap * C.DT * SCALE)))
    return nx.maximum_flow_value(g, "s", "z") / SCALE


def test_kleinste_grenze_gegen_maximalfluss():
    for seed in range(8):
        sc = make_fleet(12, seed, "gemischt")
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        total = float(sc.e_ann.sum())
        assert _flow_value(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, ps * 1.0005) == pytest.approx(total, abs=1e-3), seed
        assert _flow_value(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, ps * 0.995) < total - 1e-3, seed


def test_unvermeidbarer_mangel_gegen_maximalfluss():
    for seed in range(8):
        ann = make_fleet(12, seed, "gemischt")
        act = with_errors(ann, seed, 2.0, 2.0, 0.15)
        ps = A.min_cap(ann.arr_ann, ann.dep_ann, ann.e_ann, ann.p)
        for c in (1.0, 1.2):
            cap = ps * c
            erwartet = float(act.e_act.sum()) - _flow_value(act.arr_act, act.dep_act, act.e_act, act.p, cap)
            assert A.min_shortfall(act.arr_act, act.dep_act, act.e_act, act.p, cap) == pytest.approx(erwartet, abs=1e-3), (seed, c)


def _ganzzahlige_instanz(rng, n, slots):
    """Mini-Instanz auf ganzen Einheiten: Leistungen und Grenze in ganzen kW, Energien in Vielfachen von 0,25 kWh, Preise in Vielfachen von 0,001 EUR/kWh."""
    arr = rng.integers(0, slots // 2, size=n)
    dep = np.array([rng.integers(a + 2, slots + 1) for a in arr])
    p = rng.integers(2, 5, size=n).astype(float)
    units = np.array([rng.integers(1, int(p[i]) * (dep[i] - arr[i]) + 1) for i in range(n)])       # Einheiten zu 0,25 kWh; p kW · 0,25 h = p Einheiten je Slot
    pr = np.zeros(C.T)
    k = rng.integers(0, 400, size=slots)                                                         # Preis in 0,001 EUR/kWh
    pr[:slots] = k / 1000.0
    return arr, dep, units * 0.25, p, pr, k


def test_kosten_gegen_min_cost_flow():
    rng = np.random.default_rng(11)
    getestet = 0
    for _ in range(15):
        n, slots = 5, 12
        arr, dep, e, p, pr, k = _ganzzahlige_instanz(rng, n, slots)
        cap = float(math.ceil(A.min_cap(arr, dep, e, p))) + float(rng.integers(0, 3))
        lp = A.lp_total(arr, dep, e, p, pr, 0.0, cap)
        assert lp is not None
        g = nx.DiGraph()
        g.add_node("s", demand=-int(round(e.sum() * 4)))
        g.add_node("z", demand=int(round(e.sum() * 4)))
        for i in range(n):
            g.add_edge("s", ("v", i), capacity=int(round(e[i] * 4)), weight=0)
            for t in range(arr[i], dep[i]):
                g.add_edge(("v", i), ("t", t), capacity=int(p[i]), weight=int(k[t]))
        for t in range(slots):
            g.add_edge(("t", t), "z", capacity=int(cap), weight=0)
        kosten = nx.network_simplex(g)[0] / 4000.0               # Einheit 0,25 kWh zu k/1000 EUR/kWh = k/4000 EUR je Einheit
        assert lp.energy_cost == pytest.approx(kosten, abs=1e-6)
        getestet += 1
    assert getestet == 15


def test_kosten_gegen_vollaufzaehlung():
    """2 Fahrzeuge, 3 Slots, ganzzahlige Leistungen: alle Pläne aufzählen."""
    rng = np.random.default_rng(5)
    geprueft = 0
    for _ in range(40):
        slots = 3
        arr = np.array([0, int(rng.integers(0, 2))])
        dep = np.array([3, 3])
        p = rng.integers(2, 4, size=2).astype(float)
        units = np.array([int(rng.integers(1, int(p[i]) * (dep[i] - arr[i]) + 1)) for i in range(2)])
        e = units * 0.25
        k = rng.integers(0, 300, size=slots)
        pr = np.zeros(C.T)
        pr[:slots] = k / 1000.0
        cap = float(rng.integers(2, 6))
        lp = A.lp_total(arr, dep, e, p, pr, 0.0, cap)
        best = None
        ranges = [range(int(p[i]) + 1) if arr[i] <= t < dep[i] else range(1) for i in range(2) for t in range(slots)]
        for x in itertools.product(*ranges):
            xm = np.array(x, float).reshape(2, slots)
            if (xm.sum(axis=0) > cap).any() or not np.allclose(xm.sum(axis=1) * C.DT, e):
                continue
            cost = float((xm * pr[:slots] * C.DT).sum())
            best = cost if best is None else min(best, cost)
        if best is None:
            assert lp is None
        else:
            assert lp is not None and lp.energy_cost == pytest.approx(best, abs=1e-9)
            geprueft += 1
    assert geprueft >= 15       # genug lösbare Fälle, sonst prüft der Test nichts


def test_plan_mit_leistungspreis_gegen_gitter_der_grenzen():
    """LP mit Spitzenvariable = Minimum über Λ von (Energiekosten bei Grenze Λ + w · Λ); das Gitter liefert eine obere Schranke, nahe am LP."""
    pv = price_vector("volatil")
    for seed in range(4):
        sc = make_fleet(12, seed, "nacht")
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        faktoren = np.linspace(1.0, 8.0, 141)
        energie = [A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, pv, 0.0, ps * f).energy_cost for f in faktoren]
        for w in (0.05, 0.3, 1.0):
            lp = A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, pv, w, None)
            gitter = [en + w * ps * f for en, f in zip(energie, faktoren)]
            assert lp.total <= min(gitter) + 1e-9, (seed, w)
            assert min(gitter) <= lp.total * 1.01, (seed, w)
            # der Plan selbst: angegebene Gesamtkosten = Energie + w · Spitze
            assert lp.total == pytest.approx(lp.energy_cost + w * lp.peak)
            assert lp.load.max() == pytest.approx(lp.peak)


def test_lp_kosten_sinken_mit_der_grenze():
    pv = price_vector("volatil")
    sc = make_fleet(12, 4, "gemischt")
    ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
    kosten = [A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, pv, 0.0, ps * f).energy_cost for f in (1.0, 1.05, 1.1, 1.3, 1.6, 2.0, 4.0)]
    assert all(b <= a + 1e-9 for a, b in zip(kosten, kosten[1:]))
    assert A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, pv, 0.0, ps * 0.99) is None


def test_vorausschau_mit_dem_ganzen_tag_gleicht_dem_exakten_plan():
    pv = price_vector("volatil")
    for seed in range(3):
        sc = make_fleet(12, seed, "nacht")
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        cap = ps * 1.2
        exakt = A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, pv, 0.0, cap)
        r = A.run(sc, cap, pv, "MPC", lead=C.T)
        assert r.feasible and r.fallbacks == 0
        assert r.energy_cost == pytest.approx(exakt.energy_cost, rel=1e-3), seed


def test_regelkosten_nie_unter_der_unteren_schranke_und_bei_flachem_preis_gleich():
    pv, flach = price_vector("volatil"), price_vector("flach")
    for seed in range(4):
        sc = make_fleet(14, seed, "nacht")
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        cap = ps * 1.4
        opt = A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, pv, 0.0, cap).energy_cost
        opt_flach = A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, flach, 0.0, cap).energy_cost
        for rule in C.RULES:
            r = A.run(sc, cap, pv, rule)
            if r.feasible:
                assert r.energy_cost >= opt - 1e-7, (seed, rule)
            rf = A.run(sc, cap, flach, rule)
            if rf.feasible:
                assert rf.energy_cost == pytest.approx(opt_flach, abs=1e-6), (seed, rule)


def test_angezeigte_kennzahlen_der_einzelnacht():
    """P*, Grenze, Gesamtkosten und Mehrkosten der App-Auswertung gegen die Bausteine."""
    s = E.Settings(n=12, c=1.3, w=0.2, seed=3)
    a = E.analyse(s)
    assert a.cap == pytest.approx(1.3 * a.p_star)
    lp = A.lp_total(a.act.arr_act, a.act.dep_act, a.act.e_act, a.act.p, a.price, 0.2, a.cap)
    assert a.lp.total == pytest.approx(lp.total)
    for rule, row in a.rows.items():
        assert row.total == pytest.approx(row.run.energy_cost + 0.2 * row.run.peak)
        if row.run.feasible:
            assert row.extra_vs_lp_pct == pytest.approx(100.0 * (row.total - lp.total) / lp.total)
            assert row.total >= lp.total - 1e-7        # kein zulässiger Plan unterbietet den exakten Plan bei derselben Grenze
        else:
            assert row.extra_vs_lp_pct is None
    wert = E.marginal_value(a)
    hoeher = A.lp_total(a.act.arr_act, a.act.dep_act, a.act.e_act, a.act.p, a.price, 0.0, a.cap * 1.02).energy_cost
    tiefer = A.lp_total(a.act.arr_act, a.act.dep_act, a.act.e_act, a.act.p, a.price, 0.0, a.cap).energy_cost
    assert wert == pytest.approx((tiefer - hoeher) / (a.cap * 0.02)) and wert >= 0
