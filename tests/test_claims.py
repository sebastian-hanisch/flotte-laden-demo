"""Zahlen der README, nachgerechnet über dieselben Auswertungsfunktionen wie in der App und über die festen Zufalls-Seeds (`C.SWEEP_SEEDS`, nie ein einzelner Seed).

Neu gerechnet wird als Band, nicht bitgenau (DEMO-PLAYBOOK §5: Linux und Windows weichen an der letzten Binärstelle ab; Gleichstände können eine Flotte kippen).
Grenzfälle (0 von 20, 20 von 20) stehen exakt, Zahlen nahe einer Schwelle als Band. Die Spalte „Test“ der README nennt die Funktionen dieser Datei."""

import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

import fla_algorithm as A
import fla_constants as C
import fla_evaluation as E
from fla_scenario import make_fleet, price_vector
from fla_texts import ASSUMPTIONS_MARKDOWN

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def _grid(family="nacht"):
    return E.sweep_grid(E.Settings(family=family))


@lru_cache(maxsize=None)
def _cstar(family="nacht"):
    return E.summarize_cstar(E.sweep_cstar(E.Settings(family=family)))


@lru_cache(maxsize=None)
def _lp():
    return E.sweep_leistungspreis(E.Settings(), grid_rows=_grid())


@lru_cache(maxsize=None)
def _lead():
    return E.sweep_lead(E.Settings(c=1.1))


def _count(rule, c, family="nacht"):
    return E.feasible_share(_grid(family), rule, c)[0]


# --- 1. Grenze ---------------------------------------------------------------------------------------------------------------------------------
def test_c_star_nacht_median_und_maximum():
    s = _cstar()
    assert s["LLF"]["m"] == 20 and len(C.SWEEP_SEEDS) == 20
    assert s["LLF"]["median"] == pytest.approx(1.008, abs=0.005) and s["LLF"]["max"] <= 1.02
    assert s["EDD"]["median"] == pytest.approx(1.19, abs=0.03) and s["EDD"]["max"] == pytest.approx(1.37, abs=0.05)
    assert s["FCFS"]["median"] == pytest.approx(1.36, abs=0.03) and s["FCFS"]["max"] == pytest.approx(1.72, abs=0.05)
    assert s["PREIS"]["median"] == pytest.approx(2.99, abs=0.05) and s["PREIS"]["max"] == pytest.approx(3.54, abs=0.1)
    assert all(v["n_inf"] == 0 for v in s.values())
    assert s["LLF"]["median"] < s["EDD"]["median"] < s["FCFS"]["median"] < s["PREIS"]["median"]


def test_zulaessige_flotten_je_grenzfaktor_nacht():
    assert [_count(r, 1.0) for r in C.RULES] == [0, 0, 0, 0]
    assert _count("LLF", 1.02) == 20 and _count("LLF", 1.1) == 20
    assert _count("FCFS", 1.1) == 0 and _count("PREIS", 1.1) == 0
    assert 1 <= _count("EDD", 1.1) <= 6
    assert _count("EDD", 1.5) == 20 and 10 <= _count("FCFS", 1.5) <= 18 and _count("PREIS", 1.5) == 0
    assert _count("FCFS", 2.0) == 20 and _count("PREIS", 2.0) == 0
    assert 8 <= _count("PREIS", 3.0) <= 14 and _count("PREIS", 5.0) == 20


def test_llf_bei_kleinster_grenze_fehlt_wenig():
    anteile = []
    for seed in C.SWEEP_SEEDS:
        sc = make_fleet(30, seed, "nacht")
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        anteile.append(100.0 * A.run(sc, ps, price_vector("volatil"), "LLF").shortfall / float(sc.e_ann.sum()))
    assert 0.1 <= np.mean(anteile) <= 0.35 and max(anteile) <= 0.5


def test_c_star_gemischt_und_gleichzeitig():
    g, z = _cstar("gemischt"), _cstar("gleichzeitig")
    assert (g["FCFS"]["median"], g["EDD"]["median"], g["LLF"]["median"], g["PREIS"]["median"]) == pytest.approx((2.77, 1.29, 1.009, 1.75), abs=0.08)
    assert g["LLF"]["max"] <= 1.05
    assert (z["FCFS"]["median"], z["EDD"]["median"], z["LLF"]["median"], z["PREIS"]["median"]) == pytest.approx((1.46, 1.245, 1.009, 2.30), abs=0.08)
    assert g["PREIS"]["median"] < g["FCFS"]["median"]          # die Rangfolge FCFS gegen Preisregel dreht sich bei Kurzparkern
    assert z["PREIS"]["median"] > z["FCFS"]["median"]
    assert all(f["LLF"]["median"] == min(v["median"] for v in f.values()) for f in (g, z, _cstar()))


# --- 2. Leistungspreis -------------------------------------------------------------------------------------------------------------------------
def test_leistungspreis_kurve_des_exakten_plans():
    lp = _lp()["rows"]
    assert lp[0.0]["lp_peak_ratio"] == pytest.approx(5.3, abs=0.3) and lp[0.0]["lp_energy_rise_pct"] == 0.0
    assert lp[0.1]["lp_peak_ratio"] == pytest.approx(2.13, abs=0.15) and lp[0.1]["lp_energy_rise_pct"] == pytest.approx(3.4, abs=1.0)
    assert lp[0.3]["lp_peak_ratio"] == pytest.approx(1.48, abs=0.1) and lp[0.3]["lp_energy_rise_pct"] == pytest.approx(7.8, abs=1.0)
    assert lp[1.0]["lp_peak_ratio"] == pytest.approx(1.25, abs=0.08) and lp[1.0]["lp_energy_rise_pct"] == pytest.approx(12.9, abs=1.5)
    assert lp[2.0]["lp_peak_ratio"] == pytest.approx(1.08, abs=0.05) and lp[2.0]["lp_energy_rise_pct"] == pytest.approx(22.2, abs=2.0)
    assert lp[3.0]["lp_peak_ratio"] == pytest.approx(1.0, abs=0.01) and lp[3.0]["lp_energy_rise_pct"] == pytest.approx(31.8, abs=2.5)
    ratios = [lp[w]["lp_peak_ratio"] for w in sorted(lp)]
    assert all(b <= a + 1e-6 for a, b in zip(ratios, ratios[1:]))      # mehr Leistungspreis, nie höhere Spitze
    rises = [lp[w]["lp_energy_rise_pct"] for w in sorted(lp)]
    assert all(b >= a - 1e-6 for a, b in zip(rises, rises[1:]))        # und nie niedrigere Arbeitskosten


def test_rangfolge_beim_leistungspreis_und_kippstelle():
    lp = _lp()
    r0 = lp["rows"][0.0]["rules"]
    assert [k for k, _ in E.ranking_at(lp, 0.0)] == ["PREIS", "LLF", "EDD", "FCFS"]
    assert r0["PREIS"]["extra_pct"] < 1.0 and r0["LLF"]["extra_pct"] == pytest.approx(32.7, abs=2.0) and r0["FCFS"]["extra_pct"] == pytest.approx(43.9, abs=2.5)
    assert E.tipping_w(lp) in (0.3, 0.4, 0.5)
    r03, r04 = lp["rows"][0.3]["rules"], lp["rows"][0.4]["rules"]
    assert r03["PREIS"]["extra_pct"] < r03["LLF"]["extra_pct"] + 4.0           # bei 0,30 noch (fast) gleichauf oder vorn
    assert r04["LLF"]["extra_pct"] < r04["PREIS"]["extra_pct"] + 1.0
    assert E.ranking_at(lp, 1.0)[0][0] == "LLF" and E.ranking_at(lp, 5.0)[0][0] == "LLF"


def test_bei_hohem_leistungspreis_liegt_llf_nahe_am_exakten_plan():
    r2 = _lp()["rows"][2.0]["rules"]
    assert r2["LLF"]["extra_pct"] == pytest.approx(1.5, abs=1.0)
    assert r2["PREIS"]["extra_pct"] == pytest.approx(73.0, abs=10.0)
    assert r2["EDD"]["extra_pct"] == pytest.approx(12.9, abs=2.5) and r2["FCFS"]["extra_pct"] == pytest.approx(26.5, abs=3.0)
    assert all(v["m"] == 20 for v in r2.values())                              # alle 20 Flotten haben eine zulässige Grenze im Gitter


def test_nicht_monotonie_der_preisregel_beispiel():
    """Seed 100003 (gemischt, n = 30, Preis volatil): zulässig bei Faktor 1,86, unzulässig bei 1,87; LLF, EDD, FCFS nicht (Messung `tools/messung.py M`)."""
    sc = make_fleet(30, 100003, "gemischt")
    ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
    pv = price_vector("volatil")
    assert A.run(sc, ps * 1.86, pv, "PREIS").feasible
    r = A.run(sc, ps * 1.87, pv, "PREIS")
    assert not r.feasible and r.vehicles_short == 1 and r.shortfall == pytest.approx(0.7, abs=0.1)
    lp_cost = A.lp_total(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, pv, 0.0, ps * 1.87)
    assert lp_cost is not None                                                 # ein zulässiger Plan existiert bei beiden Grenzen (der exakte Plan ist monoton)
    for rule in ("FCFS", "EDD", "LLF"):
        assert A.run(sc, ps * 1.87, pv, rule).feasible or not A.run(sc, ps * 1.86, pv, rule).feasible


# --- 3. Vorlauf, Fehler, Reserve ----------------------------------------------------------------------------------------------------------------
def test_vorlauf_der_vorausschau():
    sw = _lead()
    f = {h: sw["per_lead"][h]["feasible"] for h in sw["leads_h"]}
    assert sw["m"] == 10 and sw["llf_feasible"] == 10 and len(C.SWEEP_SEEDS_MPC) == 10
    assert f[0.0] == 0 and f[1.0] <= 3 and 3 <= f[2.0] <= 7 and f[4.0] >= 9 and f[6.0] >= 9
    assert np.mean(sw["per_lead"][0.0]["cost_vs_llf"]) == pytest.approx(-24.1, abs=3.0)
    assert np.mean(sw["per_lead"][4.0]["cost_vs_llf"]) == pytest.approx(-9.1, abs=1.5)
    assert np.mean(sw["per_lead"][6.0]["cost_vs_llf"]) == pytest.approx(-9.1, abs=1.5)
    assert sw["hindsight_mean"] == 0.0
    assert f == dict(sorted(f.items(), key=lambda kv: kv[0])) and list(f.values()) == sorted(f.values())      # mehr Vorlauf, nie weniger zulässige Flotten


def test_vorlauf_haengt_an_der_streuung_gekuerzte_pruefung():
    """Gekürzte Fassung der Messung S (README): je Streuung die Vorlaufstufen um den nötigen Wert; die volle Messung steht in tools/messung_S.txt."""
    s = E.Settings(c=1.1)
    sw = E.sweep_spread(s, sigmas_h=(0.75, 2.25), leads_h=(1.0, 2.0, 4.0, 6.0))
    a, b = sw[0.75]["feasible"], sw[2.25]["feasible"]
    assert a[2.0] >= 9 and a[1.0] <= 9            # 2 h reichen bei σ = 0,75 h (≥ 9 von 10), 1 h nicht für alle
    assert b[6.0] >= 9 and b[4.0] <= 8            # 6 h reichen bei σ = 2,25 h, 4 h nicht
    assert b[2.0] <= a[2.0] and b[4.0] <= a[4.0]  # mehr Streuung, nie weniger Vorlauf nötig


def test_ungenaue_ankuendigung_und_reserve_gekuerzte_pruefung():
    """Gekürzte Fassung der Messung G: Energiefehler 10 %, Vorlauf 4 h, Faktor 1,2; die volle Messung steht in tools/messung_G.txt."""
    fehler = dict(c=1.2, lead_h=4.0, err_energy_pct=10)
    roh = E.sweep_lead(E.Settings(**fehler), leads_h=(4.0,))
    res = E.sweep_lead(E.Settings(res_energy_pct=5, res_time_h=1, **fehler), leads_h=(4.0,))
    assert roh["llf_feasible"] == 10 and roh["per_lead"][4.0]["feasible"] <= 2
    assert res["per_lead"][4.0]["feasible"] >= 9
    assert np.mean(roh["per_lead"][4.0]["cost_vs_llf"]) == pytest.approx(-17.5, abs=3.0)
    assert np.mean(res["per_lead"][4.0]["cost_vs_llf"]) == pytest.approx(-5.5, abs=2.0)
    assert np.mean(res["per_lead"][4.0]["cost_vs_llf"]) > np.mean(roh["per_lead"][4.0]["cost_vs_llf"])        # die Reserve kostet Ersparnis


# --- Texte -------------------------------------------------------------------------------------------------------------------------------------
def test_readme_enthaelt_den_annahmen_text_der_app():
    assert ASSUMPTIONS_MARKDOWN.strip() in README


def test_jedes_preset_verdikt_nennt_nur_was_die_rechnung_zeigt():
    felder = {"err_arr": "err_arr_min", "err_dep": "err_dep_min", "err_energy": "err_energy_pct", "res_energy": "res_energy_pct", "res_time": "res_time_h"}
    for name, preset in C.PRESETS.items():
        s = E.Settings(**{felder.get(k, k): v for k, v in preset.items()})
        a = E.analyse(s)
        kind, text = E.verdict_nacht(a)
        zulaessig = [r for r in C.RULES + ("MPC",) if a.rows[r].run.feasible]
        assert f"{len(zulaessig)} von 5 Regeln" in text or a.lp is None or not zulaessig, name
        assert ("keine der Regeln" in text) == (not zulaessig and a.lp is not None), name
        assert "-0,0" not in text, name


def test_readme_testzahl_stimmt_mit_der_suite():
    import subprocess
    import sys
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests", "-p", "no:cacheprovider"], capture_output=True, text=True, cwd=ROOT).stdout
    zahl = int(re.search(r"(\d+) tests? collected", out).group(1))
    assert f"{zahl} Tests" in README
