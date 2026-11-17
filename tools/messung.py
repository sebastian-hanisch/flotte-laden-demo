"""Messläufe für die README (alle Zahlen dort stammen aus diesen Läufen): python tools/messung.py <A|B|C|S|M|F|all> [Familie]

A: kleinster Grenzfaktor c* je Regel (Bisektion) und zulässige Instanzen bei festen Faktoren.
B: Leistungspreis (Kurve, Kippstelle).
C: Vorlauf der Ankündigung und Fehler (Vorausschau gegen LLF).
S: Vorlauf bei drei Streuungen der Ankunft.
M: Monotonie der Zulässigkeit in der Grenze (Randnotiz).
F: Fehler und Reserve (Zielkonflikt).
Ausgabe: Text auf der Standardausgabe; mit `> tools/messung_X.txt` ablegen."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fla_algorithm as A  # noqa: E402
import fla_constants as C  # noqa: E402
import fla_evaluation as E  # noqa: E402
from fla_scenario import make_fleet, price_vector  # noqa: E402


def mess_a(family="nacht", price="volatil"):
    s = E.Settings(family=family, price=price)
    cstar = E.sweep_cstar(s)
    summ = E.summarize_cstar(cstar)
    print(f"A: n={s.n}, Familie {family}, Preis {price}, {len(C.SWEEP_SEEDS)} Instanzen (Zufalls-Seeds {C.SWEEP_SEEDS[0]} bis {C.SWEEP_SEEDS[-1]})")
    for rule, d in summ.items():
        print(f"  c* {rule:6s} Median {d['median']:.3f}  q90 {d['q90']:.3f}  max {d['max']:.3f}  nicht zulässig bis c=8: {d['n_inf']}")
    grid = E.sweep_grid(s)
    for c in C.C_GRID:
        print(f"  c={c:4.2f} zulässig: " + "  ".join(f"{r} {E.feasible_share(grid, r, c)[0]}/{len(grid)}" for r in C.RULES))
    return grid


def mess_b(family="nacht", price="volatil"):
    s = E.Settings(family=family, price=price)
    lp = E.sweep_leistungspreis(s)
    print(f"B: n={s.n}, Familie {family}, Preis {price}, {lp['m']} Instanzen; P* Median {lp['p_star_median']:.1f} kW")
    for w in lp["w"]:
        r = lp["rows"][w]
        print(f"  w={w:5.2f} Pk/P*={r['lp_peak_ratio']:.3f} Arbeitskosten +{r['lp_energy_rise_pct']:.1f}% | " +
              " | ".join(f"{k} {v['extra_pct']:.1f}% (c~{v['c_median']:.2f}, m={v['m']})" for k, v in r["rules"].items()))
    print("  Kippstelle PREIS gegen LLF:", E.tipping_w(lp))
    return lp


def mess_c(**kw):
    s = E.Settings(**kw)
    r = E.sweep_lead(s)
    print(f"C: {s}")
    print(f"  LLF zulässig {r['llf_feasible']}/{r['m']}, unvermeidbarer Mangel Mittel {r['hindsight_mean']:.2f} kWh")
    for h in r["leads_h"]:
        d = r["per_lead"][h]
        print(f"  Vorlauf {h} h: MPC zulässig {d['feasible']}/{r['m']}, Kosten gegen LLF Mittel {np.mean(d['cost_vs_llf']):.1f} %, regelbedingter Mangel Mittel {np.mean(d['short']):.2f} kWh")


def mess_s(**kw):
    s = E.Settings(**kw)
    r = E.sweep_spread(s)
    print(f"S: {s}")
    for sig, d in r.items():
        print(f"  Streuung {sig} h: zulässig je Vorlauf {d['feasible']} (von {d['m']}), nötig {d['needed_h']} h, Verhältnis {None if d['needed_h'] is None else d['needed_h'] / sig}")


def mess_m(family="gemischt", price="volatil", n=30):
    """Monotonie: Gitter c = 1,00 bis 2,50 in 0,01; Zahl der Instanzen, in denen eine Regel bei kleinerem c zulässig ist und bei größerem nicht."""
    pv = price_vector(price)
    grid = np.round(np.arange(1.0, 2.5001, 0.01), 2)
    viol = {r: 0 for r in C.RULES}
    pts = {r: 0 for r in C.RULES}
    maxshort = {r: 0.0 for r in C.RULES}
    seeds = C.SWEEP_SEEDS
    for seed in seeds:
        sc = make_fleet(n, seed, family)
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        for rule in C.RULES:
            ok_before = False
            bad = False
            for c in grid:
                r = A.run(sc, ps * c, pv, rule)
                if r.feasible:
                    ok_before = True
                elif ok_before:
                    bad = True
                    pts[rule] += 1
                    maxshort[rule] = max(maxshort[rule], r.shortfall)
            viol[rule] += int(bad)
    print(f"M: n={n}, Familie {family}, Preis {price}, {len(seeds)} Instanzen, Gitter 1,00..2,50 in 0,01")
    for r in C.RULES:
        print(f"  {r}: Instanzen mit Verletzung {viol[r]}/{len(seeds)}, Gitterpunkte {pts[r]}, größter Mangel dort {maxshort[r]:.2f} kWh")


def mess_f(**kw):
    """Zielkonflikt: Vorausschau mit Vorlauf 4 h, Energiefehler 10 %, verschiedene Reserven."""
    base = dict(c=1.2, lead_h=4.0, err_energy_pct=10)
    base.update(kw)
    print("F:", base)
    for rho, mres in ((0, 0), (5, 0), (10, 0), (15, 0), (5, 4), (10, 4), (20, 4)):
        s = E.Settings(res_energy_pct=rho, res_time_h=mres // 4 if mres else 0, **base)
        r = E.sweep_lead(s, leads_h=(4.0,))
        d = r["per_lead"][4.0]
        print(f"  Reserve ρ={rho} %, m={mres // 4 if mres else 0} h: MPC zulässig {d['feasible']}/{r['m']}, Kosten gegen LLF {np.mean(d['cost_vs_llf']):.1f} %, LLF zulässig {r['llf_feasible']}/{r['m']}")


def mess_r():
    """Robustheit der Kippstelle (Preisregel gegen LLF): anderes Gitter der Grenzen, andere Zufalls-Seeds, anderer Flottentyp und Preis."""
    fine = tuple(round(1.0 + 0.05 * i, 2) for i in range(0, 81))     # 1,00 bis 5,00 in 0,05
    seeds2 = tuple(range(200000, 200020))
    print("R: Kippstelle = kleinstes w des Gitters, bei dem LLF im Mittel weniger Mehrkosten hat als die Preisregel (Gitter der w: C.W_GRID)")
    for label, kw, grid, seeds in (
        ("Standard (nacht, volatil, C_GRID, Seeds 100000..)", {}, C.C_GRID, C.SWEEP_SEEDS),
        ("feines c-Gitter 1,00..5,00 in 0,05", {}, fine, C.SWEEP_SEEDS),
        ("andere Seeds 200000..200019, C_GRID", {}, C.C_GRID, seeds2),
        ("andere Seeds, feines Gitter", {}, fine, seeds2),
        ("gemischt, C_GRID", {"family": "gemischt"}, C.C_GRID, C.SWEEP_SEEDS),
        ("gemischt, feines Gitter", {"family": "gemischt"}, fine, C.SWEEP_SEEDS),
        ("ruhig, C_GRID", {"price": "ruhig"}, C.C_GRID, C.SWEEP_SEEDS),
        ("ruhig, feines Gitter", {"price": "ruhig"}, fine, C.SWEEP_SEEDS),
    ):
        s = E.Settings(**kw)
        g = E.sweep_grid(s, seeds, grid)
        lp = E.sweep_leistungspreis(s, seeds, grid_rows=g)
        tw = E.tipping_w(lp)
        r0 = lp["rows"][0.0]["rules"]
        print(f"  {label}: Kippstelle {tw}; Mehrkosten bei w=0: " + ", ".join(f"{k} {v['extra_pct']:.1f}%" for k, v in r0.items()) +
              "; bei w=0.3: " + ", ".join(f"{k} {v['extra_pct']:.1f}%" for k, v in lp["rows"][0.3]["rules"].items()))


def mess_g():
    """Ungenaue Ankündigung: Vorausschau mit Vorlauf 4 h, Fehler der Ankunftsmeldung und des Energiebedarfs, ohne und mit Reserve (Grenzfaktor 1,2)."""
    print("G: n=30, nacht, volatil, c=1,2, Vorlauf 4 h, 10 Flotten (SWEEP_SEEDS_MPC)")
    for ea, ee in ((0, 0), (30, 0), (60, 0), (0, 10), (30, 10)):
        for rho, mres in ((0, 0), (5, 1), (10, 1)):
            if (ea, ee) in ((0, 0), (30, 0), (60, 0), (0, 10)) and (rho, mres) == (10, 1):
                continue
            s = E.Settings(c=1.2, lead_h=4.0, err_arr_min=ea, err_energy_pct=ee, res_energy_pct=rho, res_time_h=mres)
            r = E.sweep_lead(s, leads_h=(4.0,))
            d = r["per_lead"][4.0]
            print(f"  Fehler Ankunft {ea} min, Energie {ee} %, Reserve ρ={rho} %, m={mres} h: MPC zulässig {d['feasible']}/{r['m']}, Kosten gegen LLF {np.mean(d['cost_vs_llf']):.1f} %, LLF zulässig {r['llf_feasible']}/{r['m']}")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    fam = sys.argv[2] if len(sys.argv) > 2 else "nacht"
    if which in ("A", "all"):
        mess_a(fam)
    if which in ("B", "all"):
        mess_b(fam)
    if which in ("C", "all"):
        mess_c(family=fam, c=1.1)
    if which in ("S", "all"):
        mess_s(family=fam, c=1.1)
    if which == "M":
        mess_m(fam)
    if which == "R":
        mess_r()
    if which == "G":
        mess_g()
    if which == "F":
        mess_f(family=fam)
