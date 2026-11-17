"""Szenario: Flotte mit Ankunft, Abfahrt, Energiebedarf und Ladeleistung je Fahrzeug; Preisvektoren; Abweichungen der Wirklichkeit von der Ankündigung.

Alle Verteilungen sind Annahmen (fla_constants.py). Jede Größe in Slots zu 15 Minuten ab 14:00 Uhr; die Abfahrt ist exklusiv (das Fahrzeug lädt in den
Slots arr .. dep-1)."""

from dataclasses import dataclass

import numpy as np

import fla_constants as C


@dataclass
class Scenario:
    """Angekündigte Werte (ann) und tatsächliche Werte (act) je Fahrzeug. Ohne Fehler sind beide gleich."""

    arr_ann: np.ndarray
    dep_ann: np.ndarray
    e_ann: np.ndarray
    p: np.ndarray
    arr_act: np.ndarray
    dep_act: np.ndarray
    e_act: np.ndarray

    @property
    def n(self) -> int:
        return len(self.p)

    def announced(self) -> "Scenario":
        """Dasselbe Szenario ohne Abweichungen (tatsächlich = angekündigt)."""
        return Scenario(self.arr_ann, self.dep_ann, self.e_ann, self.p, self.arr_ann.copy(), self.dep_ann.copy(), self.e_ann.copy())


def price_vector(name: str) -> np.ndarray:
    """Preis je Slot in EUR/kWh; „flach“ ist konstant."""
    if name == "flach":
        return np.full(C.T, C.FLAT_PRICE_EUR_PER_MWH / 1000.0)
    hourly = C.PRICE_PRESETS[name]
    return np.array([hourly[(C.T0_HOUR + t // C.SLOTS_PER_HOUR) % 24] / 1000.0 for t in range(C.T)])


def _slot(hours_since_14: float) -> int:
    return int(round(hours_since_14 * C.SLOTS_PER_HOUR))


def make_fleet(n: int, seed: int, family: str = "nacht", sigma_h: float = C.ARR_SIGMA_H) -> Scenario:
    """n Fahrzeuge, deterministisch aus (n, seed, Familie, Streuung). Ankündigung = Wirklichkeit.

    nacht:        Ankunft N(17,5; sigma) h, begrenzt auf [max(14; 17,5 − 2,5·k), 17,5 + 3,5·k] mit k = sigma/1,5 (k = 1: 15 bis 21 Uhr);
                  Abfahrt N(6,5; 1,0) h am Folgetag, begrenzt auf [5; 9].
    gemischt:     wie nacht, aber 40 % Kurzparker: Ankunft U[15; 19] h, Standzeit U[3; 6] h.
    gleichzeitig: alle kommen um 18:00, Abfahrt wie nacht.
    Energiebedarf U(20; 70) kWh, höchstens 80 % von Leistung · Standzeit; Ladeleistung 11 kW (60 %) oder 22 kW (40 %)."""
    if family not in C.FAMILIES:
        raise ValueError(family)
    k = sigma_h / C.ARR_SIGMA_H
    rng = np.random.default_rng(seed)
    p = np.where(rng.random(n) < C.SHARE_LOW, C.P_LOW_KW, C.P_HIGH_KW)
    arr = np.zeros(n, int)
    dep = np.zeros(n, int)
    e = np.zeros(n)
    for i in range(n):
        short = (family == "gemischt") and (rng.random() < C.SHORT_PARKER_SHARE)
        if short:
            a = rng.uniform(15, 19)
            d = a + rng.uniform(3, 6)
        else:
            if family == "gleichzeitig":
                a = 18.0
            else:
                lo, hi = max(14.0, C.ARR_MEAN_H - 2.5 * k), C.ARR_MEAN_H + 3.5 * k
                a = float(np.clip(rng.normal(C.ARR_MEAN_H, sigma_h), lo, hi))
            d = float(np.clip(rng.normal(C.DEP_MEAN_H, C.DEP_SIGMA_H), 5, 9)) + C.DEP_DAY_SHIFT
        sa = _slot(a - C.T0_HOUR)
        sd = min(C.T, _slot(d - C.T0_HOUR))
        arr[i], dep[i] = sa, sd
        e[i] = min(rng.uniform(C.E_LOW_KWH, C.E_HIGH_KWH), C.E_SHARE_OF_FULL * p[i] * (sd - sa) * C.DT)
    return Scenario(arr, dep, e, p, arr.copy(), dep.copy(), e.copy())


def with_errors(sc: Scenario, seed: int, err_arr_slots: float = 0.0, err_dep_slots: float = 0.0, err_energy: float = 0.0) -> Scenario:
    """Wirklichkeit weicht von der Ankündigung ab (Annahme: normalverteilt, ein Zufallsvektor je Größe, mit der Fehlergröße skaliert).

    arr_act = arr_ann + round(sa · z), dep_act = dep_ann + round(sd · z), e_act = e_ann · clip(1 + se · z; 0,5; 1,5). Die Fehlergrößen sind
    Standardabweichungen (Slots bzw. Anteil); gleiche Zufallszahlen für jede Fehlergröße, damit Stufen vergleichbar bleiben."""
    rng = np.random.default_rng(seed + 99_000_017)
    n = sc.n
    za, zd, ze = rng.normal(size=n), rng.normal(size=n), rng.normal(size=n)
    arr_act = np.clip(sc.arr_ann + np.round(err_arr_slots * za).astype(int), 0, C.T - 2)
    dep_act = np.clip(sc.dep_ann + np.round(err_dep_slots * zd).astype(int), 1, C.T)
    dep_act = np.maximum(dep_act, arr_act + 1)
    e_act = sc.e_ann * np.clip(1 + err_energy * ze, 0.5, 1.5)
    return Scenario(sc.arr_ann, sc.dep_ann, sc.e_ann, sc.p, arr_act, dep_act, e_act)
