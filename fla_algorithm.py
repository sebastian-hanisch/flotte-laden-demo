"""Kern: Online-Laderegeln und exakte lineare Programme für eine Flotte unter einer Netzanschlussgrenze.

Modell (siehe README): Fahrzeug i steht in den Slots arr_i .. dep_i − 1 am Anschluss, braucht die Energie e_i und lädt mit höchstens p_i kW;
alle Fahrzeuge zusammen höchstens mit der Anschlussgrenze cap (kW). Mit stetiger Leistung ist das ein Transportproblem (Fahrzeuge → Zeit-Slots):
Zulässigkeit ist ein Maximalfluss, die kleinste zulässige Grenze P* und der kostenminimale Plan sind lineare Programme (scipy.optimize.linprog, HiGHS).

Online-Regeln sehen je Slot nur die schon angekommenen Fahrzeuge (Ausnahme: die Vorausschau, die jedes Fahrzeug `lead` Slots vor der Ankunft kennt) und
planen mit den ANGEKÜNDIGTEN Werten (Abfahrt, Energie), die von der Wirklichkeit abweichen dürfen; ob ein Fahrzeug schon voll ist, sehen sie.
"""

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

import fla_constants as C
from fla_scenario import Scenario

T, DT = C.T, C.DT


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Exakte lineare Programme
# ---------------------------------------------------------------------------------------------------------------------------------------------
def _columns(arr, dep):
    """Je Fahrzeug und Slot der Standzeit eine Ladevariable: (Fahrzeugindex, Slot)."""
    vi, vt = [], []
    for i in range(len(arr)):
        for t in range(int(arr[i]), int(dep[i])):
            vi.append(i)
            vt.append(t)
    return np.array(vi, dtype=int), np.array(vt, dtype=int)


def min_cap(arr, dep, e, p) -> float:
    """Kleinste Anschlussgrenze P*, für die ein zulässiger Ladeplan existiert (LP: min P, Last_t ≤ P, Energie je Fahrzeug exakt)."""
    n = len(p)
    vi, vt = _columns(arr, dep)
    m = len(vi)
    c = np.zeros(m + 1)
    c[m] = 1.0
    a_ub = coo_matrix((np.concatenate([np.ones(m), -np.ones(T)]), (np.concatenate([vt, np.arange(T)]), np.concatenate([np.arange(m), np.full(T, m)]))),
                      shape=(T, m + 1)).tocsr()
    a_eq = coo_matrix((np.full(m, DT), (vi, np.arange(m))), shape=(n, m + 1)).tocsr()
    res = linprog(c, A_ub=a_ub, b_ub=np.zeros(T), A_eq=a_eq, b_eq=e, bounds=[(0, p[i]) for i in vi] + [(0, None)], method="highs")
    if res.status != 0:
        return float("nan")
    return float(res.x[m])


@dataclass
class PlanResult:
    total: float          # Arbeitskosten + w · Spitze (EUR)
    energy_cost: float    # Arbeitskosten (EUR)
    peak: float           # Spitze (kW)
    load: np.ndarray      # Leistung je Slot (kW)


def lp_total(arr, dep, e, p, price, w: float = 0.0, cap: float | None = None) -> PlanResult | None:
    """Kostenminimaler Plan: min Arbeitskosten + w · Spitze, mit der Nebenbedingung Spitze ≤ cap (cap = None: keine Grenze).

    Ist w = 0, ist das der reine Arbeitskosten-Plan bei Grenze cap. None, wenn es keinen zulässigen Plan gibt."""
    n = len(p)
    vi, vt = _columns(arr, dep)
    m = len(vi)
    c = np.concatenate([price[vt] * DT, [w]])
    a_ub = coo_matrix((np.concatenate([np.ones(m), -np.ones(T)]), (np.concatenate([vt, np.arange(T)]), np.concatenate([np.arange(m), np.full(T, m)]))),
                      shape=(T, m + 1)).tocsr()
    a_eq = coo_matrix((np.full(m, DT), (vi, np.arange(m))), shape=(n, m + 1)).tocsr()
    bounds = [(0, p[i]) for i in vi] + [(0, cap)]
    res = linprog(c, A_ub=a_ub, b_ub=np.zeros(T), A_eq=a_eq, b_eq=e, bounds=bounds, method="highs")
    if res.status != 0:
        return None
    x = res.x[:m]
    load = np.zeros(T)
    np.add.at(load, vt, x)
    energy_cost = float((price[vt] * DT * x).sum())
    peak = float(load.max())
    return PlanResult(energy_cost + w * peak, energy_cost, peak, load)


def min_shortfall(arr, dep, e, p, cap: float) -> float:
    """Unvermeidbarer Mangel (kWh) bei Grenze cap mit den tatsächlichen Daten (LP mit Schlupf je Fahrzeug); 0, wenn die Grenze reicht."""
    n = len(p)
    vi, vt = _columns(arr, dep)
    m = len(vi)
    c = np.concatenate([np.zeros(m), np.ones(n)])
    a_ub = coo_matrix((np.ones(m), (vt, np.arange(m))), shape=(T, m + n)).tocsr()
    a_eq = coo_matrix((np.concatenate([np.full(m, DT), np.ones(n)]), (np.concatenate([vi, np.arange(n)]), np.concatenate([np.arange(m), m + np.arange(n)]))),
                      shape=(n, m + n)).tocsr()
    res = linprog(c, A_ub=a_ub, b_ub=np.full(T, cap), A_eq=a_eq, b_eq=e, bounds=[(0, p[i]) for i in vi] + [(0, None)] * n, method="highs")
    return float(res.fun)


# ---------------------------------------------------------------------------------------------------------------------------------------------
# Online-Regeln
# ---------------------------------------------------------------------------------------------------------------------------------------------
@dataclass
class RunResult:
    shortfall: float            # Summe des Mangels bei der tatsächlichen Abfahrt (kWh)
    shortfall_by_vehicle: np.ndarray
    energy_cost: float          # Arbeitskosten (EUR)
    peak: float                 # Spitze (kW)
    load: np.ndarray            # Leistung je Slot (kW)
    delivered: np.ndarray       # gelieferte Energie je Fahrzeug (kWh)
    fallbacks: int = 0          # Slots, in denen die Vorausschau auf LLF zurückfiel (LP unzulässig)

    @property
    def feasible(self) -> bool:
        return self.shortfall <= C.FEASIBLE_TOL_KWH

    @property
    def vehicles_short(self) -> int:
        return int((self.shortfall_by_vehicle > C.FEASIBLE_TOL_KWH).sum())


def _plan_of(sc: Scenario, i: int, t: int, delivered, m: int, rho: float):
    """Was die Regel über Fahrzeug i glaubt: (geplante Abfahrt, geplanter Restbedarf). Aus den angekündigten Werten, mit Reserve."""
    dep_plan = max(int(sc.dep_ann[i]) - m, t + 1)
    rest = sc.e_ann[i] * (1.0 + rho) - delivered[i]
    if rest <= 1e-9:
        rest = C.RESIDUAL_PLAN_SHARE * sc.e_ann[i]   # angekündigte Energie geliefert, das Fahrzeug nimmt aber noch Energie
    return dep_plan, rest


def _order(rule: str, pres, plan, t, price, sc: Scenario):
    """Prioritätsreihenfolge der anwesenden Fahrzeuge (Liste von Indizes) für die Regeln FCFS, EDD, LLF, PREIS."""
    p = sc.p
    lax = {i: (plan[i][0] - t) * DT - plan[i][1] / p[i] for i in pres}      # Spielraum in Stunden
    if rule == "FCFS":
        return sorted(pres, key=lambda i: (sc.arr_act[i], i))
    if rule == "EDD":
        return sorted(pres, key=lambda i: (plan[i][0], i))
    if rule == "LLF":
        return sorted(pres, key=lambda i: (lax[i], plan[i][0], i))
    if rule == "PREIS":
        want, crit = [], {}
        for i in pres:
            dep_p, rest = plan[i]
            left = dep_p - t
            crit[i] = rest > (left - 1) * p[i] * DT + 1e-9               # ohne volle Leistung jetzt nicht mehr zu schaffen
            k = min(math.ceil(rest / (p[i] * DT) - 1e-9), left)
            window = price[t:dep_p]
            cheapest = np.lexsort((np.arange(len(window)), window))[:k]   # k billigste Slots des Restfensters, Gleichstand: früher
            if crit[i] or 0 in cheapest:
                want.append(i)
        return sorted(want, key=lambda i: (0 if crit[i] else 1, lax[i], i))
    raise ValueError(rule)


def _mpc_loads(sc: Scenario, t: int, delivered, price, cap: float, lead: int, m: int, rho: float):
    """Vorausschau: kostenminimaler Plan über alle bis Slot t + lead angekündigten Fahrzeuge für den Rest des Horizonts; Rückgabe {Fahrzeug: Leistung jetzt}
    oder None, wenn das LP unzulässig ist."""
    p = sc.p
    vis = [i for i in range(sc.n) if delivered[i] < sc.e_act[i] - 1e-9 and (sc.arr_act[i] <= t < sc.dep_act[i] or (t < sc.dep_act[i] and sc.arr_ann[i] - lead <= t))]
    plan = {i: _plan_of(sc, i, t, delivered, m, rho) for i in vis}
    cols = []
    for k, i in enumerate(vis):
        s0 = t if sc.arr_act[i] <= t else max(t, int(sc.arr_ann[i]))
        for s in range(s0, max(plan[i][0], s0 + 1)):
            if s < T:
                cols.append((k, i, s))
    if not cols:
        return {}
    mm = len(cols)
    vk = np.array([c[0] for c in cols])
    vi = np.array([c[1] for c in cols])
    vs = np.array([c[2] for c in cols])
    cost = price[vs] * DT + 1e-7 * (vs - t) * DT          # winzige Vorliebe für früh (Gleichstände)
    a_ub = coo_matrix((np.ones(mm), (vs - t, np.arange(mm))), shape=(T - t, mm)).tocsr()
    a_eq = coo_matrix((np.full(mm, DT), (vk, np.arange(mm))), shape=(len(vis), mm)).tocsr()
    b_eq = np.array([plan[i][1] for i in vis])
    res = linprog(cost, A_ub=a_ub, b_ub=np.full(T - t, cap), A_eq=a_eq, b_eq=b_eq, bounds=[(0, p[i]) for i in vi], method="highs")
    if res.status != 0:
        return None
    return {int(vi[k]): float(res.x[k]) for k in range(mm) if vs[k] == t and res.x[k] > 1e-12 and sc.arr_act[vi[k]] <= t}


def run(sc: Scenario, cap: float, price: np.ndarray, rule: str, lead: int = 0, m: int = 0, rho: float = 0.0) -> RunResult:
    """Eine Nacht mit einer Online-Regel (FCFS, EDD, LLF, PREIS) oder der Vorausschau (MPC); Reserve: m Slots früher fällig, rho mehr Energie geplant.

    Je Slot werden die anwesenden Fahrzeuge in der Reihenfolge der Regel bedient, jedes mit höchstens p kW und höchstens seinem tatsächlichen Restbedarf,
    bis die Anschlussgrenze cap ausgeschöpft ist. Die Vorausschau löst ein LP über alle bis `lead` Slots vor der Ankunft angekündigten Fahrzeuge und
    fällt auf LLF zurück, wenn es unzulässig ist."""
    n = sc.n
    delivered = np.zeros(n)
    load = np.zeros(T)
    cost = 0.0
    fallbacks = 0
    for t in range(T):
        pres = [i for i in range(n) if sc.arr_act[i] <= t < sc.dep_act[i] and delivered[i] < sc.e_act[i] - 1e-9]
        if not pres:
            continue
        plan = {i: _plan_of(sc, i, t, delivered, m, rho) for i in pres}
        x_now = None
        if rule == "MPC":
            x_now = _mpc_loads(sc, t, delivered, price, cap, lead, m, rho)
            if x_now is None:
                fallbacks += 1
        if x_now is None:
            order = _order("LLF" if rule == "MPC" else rule, pres, plan, t, price, sc)
            x_now, budget = {}, cap
            for i in order:
                if budget <= 1e-12:
                    break
                x = min(sc.p[i], budget, (sc.e_act[i] - delivered[i]) / DT)
                if x > 0:
                    x_now[i] = x
                    budget -= x
        for i, x in x_now.items():
            x = min(x, (sc.e_act[i] - delivered[i]) / DT)
            if x <= 0:
                continue
            delivered[i] += x * DT
            load[t] += x
            cost += x * DT * price[t]
    short = np.maximum(sc.e_act - delivered, 0.0)
    short[short < C.FEASIBLE_TOL_KWH] = 0.0
    return RunResult(float(short.sum()), short, float(cost), float(load.max()), load, delivered, fallbacks)


def min_cap_factor(sc: Scenario, price: np.ndarray, rule: str, p_star: float, tol: float = C.BISECTION_TOL, hi: float = C.BISECTION_HI) -> float:
    """Kleinster Faktor c = cap / P*, bei dem die Regel (ohne Fehler, ohne Reserve) zulässig ist, per Bisektion; inf, wenn auch bei c = hi nicht.

    Annahme der Bisektion: Zulässigkeit ist monoton in der Grenze. Für FCFS, EDD und LLF gilt das in der Messung der README, für die Preisregel nicht:
    dort ist das Ergebnis die kleinste auf dem Bisektionspfad gefundene zulässige Grenze."""
    lo = 1.0
    if run(sc, p_star * lo, price, rule).feasible:
        return lo
    if not run(sc, p_star * hi, price, rule).feasible:
        return float("inf")
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if run(sc, p_star * mid, price, rule).feasible:
            hi = mid
        else:
            lo = mid
    return hi
