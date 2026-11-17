"""Auswertung: Einzelnacht, Sweeps über feste Instanzen und Verdikte (reine Funktionen: Art, Text).

Alle Sweeps laufen über feste Zufalls-Seeds (`C.SWEEP_SEEDS`, nie ein einzelner Seed als Befund). Die Zahlen der README stammen aus diesen Funktionen
(`tests/test_claims.py`)."""

from dataclasses import dataclass, field

import numpy as np

import fla_algorithm as A
import fla_constants as C
from fla_scenario import Scenario, make_fleet, price_vector, with_errors


@dataclass(frozen=True)
class Settings:
    """Alle Regler. Immer per Schlüsselwort anlegen (ein eingefügtes Feld darf nie still Werte verschieben)."""

    n: int = C.DEFAULT_N
    family: str = "nacht"
    sigma_h: float = C.DEFAULT_SIGMA
    price: str = "volatil"
    c: float = C.DEFAULT_C
    w: float = C.DEFAULT_W
    lead_h: float = C.DEFAULT_LEAD_H
    err_arr_min: int = 0
    err_dep_min: int = 0
    err_energy_pct: int = 0
    res_energy_pct: int = 0
    res_time_h: int = 0
    rule_view: str = "LLF"
    seed: int = C.DEFAULT_SEED

    @property
    def lead(self) -> int:
        return int(round(self.lead_h * C.SLOTS_PER_HOUR))

    @property
    def reserve_slots(self) -> int:
        return int(round(self.res_time_h * C.SLOTS_PER_HOUR))

    @property
    def reserve_energy(self) -> float:
        return self.res_energy_pct / 100.0


def scenario_of(s: Settings, seed: int | None = None) -> tuple[Scenario, Scenario]:
    """(angekündigtes Szenario, Szenario mit tatsächlichen Abweichungen) zu den Reglern."""
    sd = s.seed if seed is None else seed
    ann = make_fleet(s.n, sd, s.family, s.sigma_h)
    act = with_errors(ann, sd, s.err_arr_min / 15.0, s.err_dep_min / 15.0, s.err_energy_pct / 100.0)
    return ann, act


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Einzelnacht
# ---------------------------------------------------------------------------------------------------------------------------------------------
@dataclass
class RuleRow:
    name: str
    run: A.RunResult
    total: float                  # Arbeitskosten + w · Spitze
    extra_vs_lp_pct: float | None  # Mehrkosten gegen den exakten Plan in %, nur wenn die Regel zulässig ist und der exakte Plan existiert


@dataclass
class Analysis:
    settings: Settings
    ann: Scenario
    act: Scenario
    price: np.ndarray
    p_star: float
    cap: float
    rows: dict = field(default_factory=dict)       # Regelname -> RuleRow
    lp: A.PlanResult | None = None                 # exakter Plan mit den tatsächlichen Daten bei Grenze cap (None: unzulässig)
    hindsight_short: float = 0.0                   # unvermeidbarer Mangel bei Grenze cap mit den tatsächlichen Daten


def extra_pct(total: float, reference: float) -> float | None:
    """Mehrkosten gegenüber der Referenz in Prozent der Referenz; ohne positive Referenz gibt es keine Prozentzahl."""
    if reference is None or reference <= 1e-12:
        return None
    return 100.0 * (total - reference) / reference


def analyse(s: Settings) -> Analysis:
    ann, act = scenario_of(s)
    price = price_vector(s.price)
    p_star = A.min_cap(ann.arr_ann, ann.dep_ann, ann.e_ann, ann.p)
    cap = s.c * p_star
    lp = A.lp_total(act.arr_act, act.dep_act, act.e_act, act.p, price, s.w, cap)
    hind = 0.0 if lp is not None else A.min_shortfall(act.arr_act, act.dep_act, act.e_act, act.p, cap)
    a = Analysis(s, ann, act, price, p_star, cap, {}, lp, hind)
    for rule in C.RULES + ("MPC",):
        r = A.run(act, cap, price, rule, lead=s.lead, m=s.reserve_slots, rho=s.reserve_energy)
        total = r.energy_cost + s.w * r.peak
        ref = lp.total if lp is not None else None
        a.rows[rule] = RuleRow(rule, r, total, extra_pct(total, ref) if (r.feasible and ref is not None) else None)
    return a


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Sweep A und B: Regeln über das Gitter der Grenzen, Leistungspreis
# ---------------------------------------------------------------------------------------------------------------------------------------------
def _fleet_args(s: Settings):
    return dict(n=s.n, family=s.family, sigma_h=s.sigma_h)


def sweep_grid(s: Settings, seeds=C.SWEEP_SEEDS, c_grid=C.C_GRID) -> list[dict]:
    """Je Instanz: P*, und je Regel und Grenzfaktor (Mangel, Arbeitskosten, Spitze). Fehler und Reserve bleiben außen vor (A und B messen die Regeln
    mit genauer Ankündigung)."""
    price = price_vector(s.price)
    rows = []
    for seed in seeds:
        sc = make_fleet(seed=seed, **_fleet_args(s))
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        row = {"seed": seed, "p_star": ps, "runs": {}}
        for rule in C.RULES:
            row["runs"][rule] = {c: _short_cost_peak(A.run(sc, ps * c, price, rule)) for c in c_grid}
        rows.append(row)
    return rows


def _short_cost_peak(r: A.RunResult) -> tuple[float, float, float]:
    return (r.shortfall, r.energy_cost, r.peak)


def sweep_cstar(s: Settings, seeds=C.SWEEP_SEEDS) -> dict:
    """Kleinster Grenzfaktor je Regel und Instanz (Bisektion): {Regel: [c*]}."""
    price = price_vector(s.price)
    out = {rule: [] for rule in C.RULES}
    for seed in seeds:
        sc = make_fleet(seed=seed, **_fleet_args(s))
        ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
        for rule in C.RULES:
            out[rule].append(A.min_cap_factor(sc, price, rule, ps))
    return out


def summarize_cstar(cstar: dict) -> dict:
    """Median, 90-%-Quantil und Maximum von c* je Regel (inf zählt als unendlich groß) und die Zahl der Instanzen."""
    out = {}
    for rule, vals in cstar.items():
        arr = np.array(vals, float)
        out[rule] = {"median": float(np.median(arr)), "q90": float(np.quantile(arr, 0.9)), "max": float(arr.max()), "m": len(arr), "n_inf": int(np.isinf(arr).sum())}
    return out


def feasible_share(grid_rows: list[dict], rule: str, c: float) -> tuple[int, int]:
    """(zulässige Instanzen, Instanzen) der Regel bei Grenzfaktor c (aus dem Gitter)."""
    k = sum(1 for r in grid_rows if r["runs"][rule][c][0] <= C.FEASIBLE_TOL_KWH)
    return k, len(grid_rows)


def sweep_leistungspreis(s: Settings, seeds=C.SWEEP_SEEDS, w_grid=C.W_GRID, grid_rows: list[dict] | None = None) -> dict:
    """Arbeitspreis gegen Leistungspreis. LP je w mit freier Spitze (Referenz); Regeln mit der je Instanz und w besten zulässigen Grenze des Gitters
    (optimistisch für die Regeln: der Betreiber wählt die Spitzengrenze). Rückgabe je w: Spitze des LP / P* (Median), Arbeitskosten-Aufschlag des LP
    gegen w = 0 (Mittel in %), Mehrkosten je Regel gegen die LP-Gesamtkosten (Mittel in %, n Instanzen mit zulässiger Grenze)."""
    price = price_vector(s.price)
    grid_rows = sweep_grid(s, seeds) if grid_rows is None else grid_rows
    ws = sorted(set(w_grid) | {0.0, s.w})
    lp = {w: [] for w in ws}       # je w: Liste (total, peak, energy) je Instanz
    p_stars = []
    for seed in seeds:
        sc = make_fleet(seed=seed, **_fleet_args(s))
        p_stars.append(A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p))
        for w in ws:
            res = A.lp_total(sc.arr_act, sc.dep_act, sc.e_act, sc.p, price, w, None)
            lp[w].append((res.total, res.peak, res.energy_cost))
    out = {"w": ws, "rows": {}, "m": len(seeds), "p_star_median": float(np.median(p_stars))}
    for w in ws:
        row = {"lp_peak_ratio": float(np.median([lp[w][i][1] / p_stars[i] for i in range(len(seeds))])),
               "lp_energy_rise_pct": float(np.mean([100.0 * (lp[w][i][2] / lp[0.0][i][2] - 1.0) if lp[0.0][i][2] > 1e-12 else 0.0 for i in range(len(seeds))])),
               "rules": {}}
        for rule in C.RULES:
            ex, cs = [], []
            for i, gr in enumerate(grid_rows):
                best, best_c = None, None
                for c, (short, energy, peak) in gr["runs"][rule].items():
                    if short <= C.FEASIBLE_TOL_KWH:
                        tot = energy + w * peak
                        if best is None or tot < best:
                            best, best_c = tot, c
                if best is not None and lp[w][i][0] > 1e-12:
                    ex.append(100.0 * (best - lp[w][i][0]) / lp[w][i][0])
                    cs.append(best_c)
            row["rules"][rule] = {"extra_pct": float(np.mean(ex)) if ex else float("nan"), "c_median": float(np.median(cs)) if cs else float("nan"), "m": len(ex)}
        out["rows"][w] = row
    return out


def ranking_at(lp_sweep: dict, w: float) -> list[tuple[str, float]]:
    """Regeln nach Mehrkosten (kleinster Mittelwert zuerst) bei Leistungspreis w."""
    r = lp_sweep["rows"][w]["rules"]
    return sorted(((k, v["extra_pct"]) for k, v in r.items() if not np.isnan(v["extra_pct"])), key=lambda kv: kv[1])


def tipping_w(lp_sweep: dict, a: str = "PREIS", b: str = "LLF") -> float | None:
    """Kleinstes w des Gitters, bei dem die Regel b im Mittel weniger Mehrkosten hat als a (die Rangfolge a < b ist gekippt); None, wenn nie."""
    for w in lp_sweep["w"]:
        r = lp_sweep["rows"][w]["rules"]
        if not (np.isnan(r[a]["extra_pct"]) or np.isnan(r[b]["extra_pct"])) and r[b]["extra_pct"] < r[a]["extra_pct"]:
            return w
    return None


def marginal_value(a: Analysis, rel: float = 0.02) -> float | None:
    """Wert zusätzlicher Anschlussleistung (EUR je kW und Nacht): Rückgang der Arbeitskosten des exakten Plans, wenn die Grenze um den Anteil rel wächst,
    geteilt durch die zusätzlichen kW. None, wenn bei der Grenze kein zulässiger Plan existiert."""
    act = a.act
    lo = A.lp_total(act.arr_act, act.dep_act, act.e_act, act.p, a.price, 0.0, a.cap)
    hi = A.lp_total(act.arr_act, act.dep_act, act.e_act, act.p, a.price, 0.0, a.cap * (1.0 + rel))
    if lo is None or hi is None:
        return None
    return (lo.energy_cost - hi.energy_cost) / (a.cap * rel)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Sweep C: Vorlauf der Ankündigung, Fehler, Reserve
# ---------------------------------------------------------------------------------------------------------------------------------------------
def sweep_lead(s: Settings, seeds=C.SWEEP_SEEDS_MPC, leads_h=C.LEAD_GRID_H) -> dict:
    """Vorausschau (MPC) gegen LLF über den Vorlauf. Fehler und Reserve aus den Reglern. Zulässig heißt: Mangel ≤ unvermeidbarer Mangel (LP mit den
    tatsächlichen Daten bei derselben Grenze) + Toleranz. Kosten gegen LLF: Mittel über die Instanzen von Kosten(MPC)/Kosten(LLF) − 1 (Arbeitskosten)."""
    price = price_vector(s.price)
    m_, rho = s.reserve_slots, s.reserve_energy
    per_lead = {h: {"feasible": 0, "cost_vs_llf": [], "short": []} for h in leads_h}
    llf_feasible, hind_total = 0, []
    for seed in seeds:
        ann, act = scenario_of(s, seed)
        ps = A.min_cap(ann.arr_ann, ann.dep_ann, ann.e_ann, ann.p)
        cap = s.c * ps
        hind = A.min_shortfall(act.arr_act, act.dep_act, act.e_act, act.p, cap)
        hind_total.append(hind)
        llf = A.run(act, cap, price, "LLF", m=m_, rho=rho)
        llf_feasible += int(llf.shortfall <= hind + C.FEASIBLE_TOL_KWH)
        for h in leads_h:
            r = A.run(act, cap, price, "MPC", lead=int(round(h * C.SLOTS_PER_HOUR)), m=m_, rho=rho)
            per_lead[h]["feasible"] += int(r.shortfall <= hind + C.FEASIBLE_TOL_KWH)
            per_lead[h]["short"].append(r.shortfall - hind)
            if llf.energy_cost > 1e-12:
                per_lead[h]["cost_vs_llf"].append(100.0 * (r.energy_cost / llf.energy_cost - 1.0))
    return {"leads_h": list(leads_h), "m": len(seeds), "llf_feasible": llf_feasible, "per_lead": per_lead, "hindsight_mean": float(np.mean(hind_total))}


def sweep_spread(s: Settings, sigmas_h=(0.75, 1.5, 2.25), seeds=C.SWEEP_SEEDS_MPC, leads_h=(0.0, 1.0, 2.0, 4.0, 6.0)) -> dict:
    """Wie viel Vorlauf braucht die Vorausschau bei welcher Streuung der Ankunft? Genaue Ankündigung, keine Fehler, Reserve 0. Rückgabe je Streuung: zulässige
    Instanzen je Vorlauf und der kleinste geprüfte Vorlauf, bei dem alle Instanzen zulässig sind."""
    price = price_vector(s.price)
    out = {}
    for sig in sigmas_h:
        feas = {h: 0 for h in leads_h}
        for seed in seeds:
            sc = make_fleet(s.n, seed, s.family, sig)
            ps = A.min_cap(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p)
            for h in leads_h:
                r = A.run(sc, s.c * ps, price, "MPC", lead=int(round(h * C.SLOTS_PER_HOUR)))
                feas[h] += int(r.feasible)
        needed = next((h for h in leads_h if feas[h] == len(seeds)), None)
        out[sig] = {"feasible": feas, "m": len(seeds), "needed_h": needed}
    return out


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Verdikte (reine Funktionen: Art, Text; die App ruft getattr(st, Art)(Text))
# ---------------------------------------------------------------------------------------------------------------------------------------------
def de(x: float, nd: int = 1) -> str:
    """Zahl mit Dezimalkomma (nur die Zahl wird umformatiert, nie ein ganzer Satz)."""
    text = f"{x:.{nd}f}".replace(".", ",")
    return text[1:] if text.startswith("-") and not any(ch in "123456789" for ch in text) else text   # nie „-0,0“


def verdict_nacht(a: Analysis) -> tuple[str, str]:
    """Verdikt der Einzelnacht: welche Regeln die Energie bis zur Abfahrt liefern und was sie gegen den exakten Plan kosten."""
    ok = [r for r in C.RULES + ("MPC",) if a.rows[r].run.feasible]
    names = ", ".join(C.RULE_LABELS[r] for r in ok)
    head = f"Bei einer Grenze von {de(a.cap, 0)} kW (Faktor {de(a.settings.c, 2)} der kleinsten zulässigen Grenze P* = {de(a.p_star, 0)} kW)"
    if a.lp is None:
        return "warning", (f"{head} gibt es mit den tatsächlichen Daten keinen Plan, der alle Fahrzeuge voll lädt: Mindestens {de(a.hindsight_short, 1)} kWh fehlen unvermeidbar. "
                           "Die Regeln laden, was die Grenze zulässt.")
    if not ok:
        return "warning", f"{head} liefert keine der Regeln die volle Energie bis zur Abfahrt, obwohl ein zulässiger Plan existiert (exakter Plan: {de(a.lp.total, 2)} EUR)."
    best = min((r for r in ok), key=lambda r: a.rows[r].total)
    extra = a.rows[best].extra_vs_lp_pct
    tail = f"; die billigste zulässige ist {C.RULE_LABELS[best]} mit {de(a.rows[best].total, 2)} EUR" + (f" ({de(extra, 1)} % über dem exakten Plan von {de(a.lp.total, 2)} EUR)" if extra is not None else "")
    kind = "success" if len(ok) >= 3 else "info"
    return kind, f"{head} liefern {len(ok)} von {len(C.RULES) + 1} Regeln die volle Energie: {names}{tail}."


def verdict_grenze(summ: dict, grid_rows: list[dict], c: float) -> tuple[str, str]:
    """Verdikt Kernfrage 1: Median von c* je Regel und die zulässigen Instanzen bei dem gewählten Faktor (aus dem Gitter, nächster Gitterpunkt)."""
    m = summ["LLF"]["m"]
    c_grid = min(C.C_GRID, key=lambda g: abs(g - c))
    parts = ", ".join(f"{C.RULE_LABELS[r].split(' (')[0]} {de(summ[r]['median'], 2)}" for r in C.RULES)
    shares = ", ".join(f"{r} {_share_text(grid_rows, r, c_grid)}" for r in C.RULES)
    ll = summ["LLF"]
    kind = "success" if ll["max"] <= 1.05 else "info"
    return kind, (f"Kleinster Grenzfaktor c* im Median über {m} Instanzen: {parts}. LLF liegt in allen {m} Instanzen bei höchstens {de(ll['max'], 3)}. "
                  f"Bei Faktor {de(c_grid, 2)} sind zulässig: {shares} (von je {m}).")


def _share_text(grid_rows, rule, c):
    return str(feasible_share(grid_rows, rule, c)[0])


def hours(h: float) -> str:
    return de(h, 0) if float(h).is_integer() else de(h, 1)


def verdict_leistungspreis(lp: dict, w: float) -> tuple[str, str]:
    """Verdikt Kernfrage 2: Rangfolge der Regeln beim gewählten Leistungspreis und Kippstelle zwischen Preisregel und LLF."""
    rank = ranking_at(lp, w)
    order = " < ".join(f"{C.RULE_LABELS[k].split(' (')[0]} ({de(v, 1)} %)" for k, v in rank)
    tip = tipping_w(lp)
    ws = lp["w"]
    if tip is None:
        tail = "Im geprüften Bereich überholt LLF die Preisregel nicht."
    elif tip == ws[0]:
        tail = "LLF liegt schon ohne Leistungspreis vor der Preisregel."
    else:
        prev = ws[ws.index(tip) - 1]
        tail = f"Die Preisregel liegt bis w = {de(prev, 2)} vor LLF und ab w = {de(tip, 2)} dahinter (Gitter der Leistungspreise, Regeln mit der je Instanz besten Grenze)."
    return "info", f"Mehrkosten gegen den exakten Plan bei w = {de(w, 2)} EUR je kW und Nacht, kleinste zuerst: {order}. {tail}"


def verdict_vorlauf(sw: dict) -> tuple[str, str]:
    """Verdikt Kernfrage 3: zulässige Instanzen der Vorausschau je Vorlauf gegen LLF, mit den Kosten gegen LLF beim größten Vorlauf."""
    m = sw["m"]
    cells = ", ".join(f"{hours(h)} h: {sw['per_lead'][h]['feasible']}" for h in sw["leads_h"])
    top = sw["leads_h"][-1]
    costs = sw["per_lead"][top]["cost_vs_llf"]
    cost_text = f" Beim Vorlauf {hours(top)} h liegen die Arbeitskosten der Vorausschau im Mittel {de(abs(float(np.mean(costs))), 1)} % {'unter' if np.mean(costs) < 0 else 'über'} denen von LLF." if costs else ""
    best = max(sw["per_lead"][h]["feasible"] for h in sw["leads_h"])
    kind = "success" if best == m and sw["llf_feasible"] == m else "warning" if best < sw["llf_feasible"] else "info"
    return kind, f"Zulässige Instanzen von {m} bei der Vorausschau je Vorlauf: {cells}; LLF: {sw['llf_feasible']}.{cost_text}"


def verdict_spread(res: dict) -> tuple[str, str]:
    """Verdikt Streuung: kleinster geprüfter Vorlauf, bei dem alle Instanzen zulässig sind, je Streuung der Ankunft."""
    parts = []
    for sig, d in res.items():
        if d["needed_h"] is None:
            parts.append(f"σ = {de(sig, 2)} h: auch beim größten geprüften Vorlauf nicht alle zulässig")
        else:
            parts.append(f"σ = {de(sig, 2)} h: {hours(d['needed_h'])} h")
    m = next(iter(res.values()))["m"]
    return "info", f"Kleinster geprüfter Vorlauf, bei dem alle {m} Instanzen zulässig sind (Raster 0, 1, 2, 4, 6 h): " + "; ".join(parts) + "."
