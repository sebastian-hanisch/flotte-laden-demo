"""Konstanten: Regler-Grenzen, feste Annahmen, Farben und Presets.

Alle Generatorparameter (Ankunft, Abfahrt, Energiebedarf, Ladeleistungen, Fehlerverteilungen) sind ANNAHMEN, keine Messung aus einem echten Depot
(siehe README, „Annahmen und Grenzen“)."""

# --- Zeitraster: 96 Viertelstunden ab 14:00 Uhr, Horizont 24 Stunden --------------------------------------------------------------------------
T = 96
DT = 0.25              # Stunden je Slot
T0_HOUR = 14           # Slot 0 = 14:00 Uhr
SLOTS_PER_HOUR = 4

# --- Strompreise (Großhandel, EUR/MWh je Stunde 0 bis 23) aus battery-arbitrage-demo (drei Beispieltage), zyklisch ab 14 Uhr gelegt ----------
PRICE_PRESETS = {
    "volatil": [
        143.42, 142.72, 144.92, 157.40, 174.23, 171.10, 156.80, 135.65,
        109.59, 51.73, 2.81, 0.00, 2.52, 44.44, 111.48, 150.01,
        204.00, 326.60, 338.86, 270.01, 213.48, 176.17, 158.87, 151.86],
    "negativ": [
        145.24, 145.92, 143.87, 145.69, 146.26, 137.70, 115.03, 62.55,
        3.86, -1.52, -5.99, -11.00, -12.15, -7.01, -0.56, 68.16,
        140.00, 167.87, 184.66, 179.50, 170.85, 154.42, 145.27, 139.34],
    "ruhig": [
        163.90, 160.28, 159.07, 174.97, 197.40, 205.15, 208.61, 198.79,
        175.49, 166.97, 154.28, 150.19, 141.30, 139.88, 140.09, 152.02,
        177.10, 204.10, 213.40, 210.00, 197.71, 179.92, 173.57, 159.79],
}
FLAT_PRICE_EUR_PER_MWH = 150.0
PRICE_FORMS = ("volatil", "negativ", "ruhig", "flach")
PRICE_LABELS = {"volatil": "Volatiler Tag", "negativ": "Tag mit negativen Preisen", "ruhig": "Ruhiger Tag", "flach": "Flach (150 EUR/MWh)"}

# --- Flotte ----------------------------------------------------------------------------------------------------------------------------------
FAMILIES = ("nacht", "gemischt", "gleichzeitig")
FAMILY_LABELS = {
    "nacht": "Nachtparker (Ankunft am Abend, Abfahrt am Morgen)",
    "gemischt": "Gemischt (je Fahrzeug 40 % Kurzparker)",
    "gleichzeitig": "Alle kommen um 18:00 (Kontrolle)",
}
P_LOW_KW, P_HIGH_KW, SHARE_LOW = 11.0, 22.0, 0.6      # Ladeleistung je Fahrzeug: 11 kW (60 %) oder 22 kW (40 %)
E_LOW_KWH, E_HIGH_KWH = 20.0, 70.0                    # Energiebedarf gleichverteilt
E_SHARE_OF_FULL = 0.8                                 # Bedarf höchstens 80 % von Leistung · Standzeit
ARR_MEAN_H, ARR_SIGMA_H = 17.5, 1.5                   # Ankunft N(17,5; 1,5) h
DEP_MEAN_H, DEP_SIGMA_H, DEP_DAY_SHIFT = 6.5, 1.0, 24  # Abfahrt N(6,5; 1,0) h am Folgetag
SHORT_PARKER_SHARE = 0.4                              # Familie „gemischt“
RESIDUAL_PLAN_SHARE = 0.1                             # Planrest, wenn das Fahrzeug die angekündigte Energie schon erhalten hat

# --- Regler ----------------------------------------------------------------------------------------------------------------------------------
N_MIN, N_MAX, DEFAULT_N = 6, 40, 30
SIGMA_MIN, SIGMA_MAX, DEFAULT_SIGMA = 0.5, 2.5, 1.5   # Streuung der Ankunftszeit in Stunden
C_MIN, C_MAX, DEFAULT_C = 1.0, 2.0, 1.10              # Anschlussgrenze als Faktor der kleinsten zulässigen Grenze
W_MIN, W_MAX, DEFAULT_W = 0.0, 2.0, 0.0               # Leistungspreis in EUR je kW und Nacht
LEAD_MIN_H, LEAD_MAX_H, DEFAULT_LEAD_H = 0.0, 8.0, 0.0
ERR_ARR_MAX_MIN, ERR_DEP_MAX_MIN, ERR_ENERGY_MAX_PCT = 90, 120, 20
RESERVE_ENERGY_MAX_PCT, RESERVE_TIME_MAX_H = 20, 4
SEED_MAX, DEFAULT_SEED = 999999, 17
RULES = ("FCFS", "EDD", "LLF", "PREIS")
RULE_LABELS = {"FCFS": "Sofort laden (FCFS)", "EDD": "Früheste Abfahrt zuerst (EDD)", "LLF": "Geringster Spielraum zuerst (LLF)",
               "PREIS": "Billigste Slots (Preisregel)", "MPC": "Vorausschau-LP (MPC)", "LP": "Exakt (LP, Voraussicht)"}

# --- Sweeps: feste Instanzen, nie ein einzelner Seed als Befund ---------------------------------------------------------------------------------
SWEEP_SEEDS = tuple(range(100000, 100020))            # 20 Zufalls-Seeds
SWEEP_SEEDS_MPC = SWEEP_SEEDS[:10]                    # die teuren Vorausschau-Läufe: die ersten 10
C_GRID = (1.0, 1.02, 1.05, 1.1, 1.2, 1.3, 1.5, 1.75, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0)
W_GRID = (0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0)
LEAD_GRID_H = (0.0, 1.0, 2.0, 4.0, 6.0)
FEASIBLE_TOL_KWH = 1e-6
BISECTION_TOL = 0.002
BISECTION_HI = 8.0

# --- Farben ----------------------------------------------------------------------------------------------------------------------------------
COLOR_LOAD = "#2F6B65"
COLOR_LP = "#e45756"
COLOR_CAP = "#444444"
COLOR_PRICE = "rgba(160,160,160,0.55)"
RULE_COLORS = {"FCFS": "#9c755f", "EDD": "#b279a2", "LLF": "#2F6B65", "PREIS": "#f58518", "MPC": "#4c78a8", "LP": "#e45756"}

# --- Presets: nur die Regler, die das Szenario ändert; alles andere bleibt Standard --------------------------------------------------------------
PRESETS = {
    "Standard: 30 Nachtparker, Grenze 1,10": {},
    "Enge Grenze: wer schafft es noch?": {"c": 1.0},
    "Reichlich Anschluss, Preis zählt": {"c": 1.5},
    "Leistungspreis: die Spitze kostet mit": {"c": 1.5, "w": 0.5},
    "4 Stunden Vorlauf der Ankündigung": {"c": 1.1, "lead_h": 4.0},
    "Vorlauf, aber ungenaue Ankündigung": {"c": 1.2, "lead_h": 4.0, "err_arr": 30, "err_energy": 10},
    "Alle gleichzeitig (Kontrolle)": {"family": "gleichzeitig", "c": 1.1},
}
PRESET_HELP = {
    "Standard: 30 Nachtparker, Grenze 1,10": "30 Fahrzeuge kommen am Abend und fahren am Morgen; die Anschlussgrenze liegt 10 % über der kleinsten, bei der überhaupt ein zulässiger Plan existiert.",
    "Enge Grenze: wer schafft es noch?": "Anschlussgrenze genau an der kleinsten zulässigen (Faktor 1,00): kein Spielraum, jede Viertelstunde zählt.",
    "Reichlich Anschluss, Preis zählt": "Anschlussgrenze 50 % über der kleinsten zulässigen: Es bleibt Spielraum, in dem sich der Strompreis ausnutzen lässt.",
    "Leistungspreis: die Spitze kostet mit": "Anschlussgrenze 1,5-fach, Leistungspreis 0,50 EUR je kW und Nacht: die Spitze kostet jetzt mit. Kernfrage 2 zeigt, wie sich die Rangfolge der Regeln dabei verschiebt.",
    "4 Stunden Vorlauf der Ankündigung": "Die Vorausschau kennt jedes Fahrzeug 4 Stunden vor seiner Ankunft (genau angekündigt).",
    "Vorlauf, aber ungenaue Ankündigung": "4 Stunden Vorlauf, aber die Ankunftsmeldung streut um 30 Minuten und der Energiebedarf um 10 %.",
    "Alle gleichzeitig (Kontrolle)": "Alle Fahrzeuge kommen um 18:00: Sobald sie da sind, kennt jede Regel die ganze Flotte, die Ankündigung ändert nichts.",
}
