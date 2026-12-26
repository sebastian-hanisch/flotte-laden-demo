"""Langtexte der App, die auch in der README stehen (`tests/test_claims.py` prüft, dass die README sie enthält)."""

ASSUMPTIONS_MARKDOWN = """\
- **Alle Verteilungen sind Annahmen, keine Messung aus einem echten Depot.** Ankunft normalverteilt um 17:30 Uhr (Streuung einstellbar, Standard 1,5 Stunden, auf 15 bis 21 Uhr begrenzt; die Begrenzung senkt die tatsächliche Streuung etwas), Abfahrt normalverteilt um 6:30 Uhr (Streuung 1 Stunde, auf 5 bis 9 Uhr begrenzt), \
Energiebedarf gleichverteilt zwischen 20 und 70 kWh (höchstens 80 % von Ladeleistung mal Standzeit), Ladeleistung 11 kW oder 22 kW (je Fahrzeug mit Wahrscheinlichkeit 60 % bzw. 40 %; der Anteil einer Flotte schwankt). \
Diese Verteilungen sind nicht an Daten geeicht; ein Preprint zu Depots schwerer Batterie-Lkw (Decher u. a. 2026) simuliert ein Depot \
mit Ankunft gegen 15:00 Uhr und Abfahrt um 07:00 Uhr: gleiche Größenordnung, aber kein Beleg für diese Werte.
- **Preise:** drei Beispieltage der Demo `battery-arbitrage-demo` (Großhandelspreis je Stunde), zyklisch auf die 24 Stunden ab 14:00 Uhr gelegt, also kein echter Folgetag; dazu ein flacher Preis von 150 EUR/MWh. \
Kosten sind nur Energie mal Großhandelspreis, kein Netzentgelt, keine Steuern.
- **Leistungspreis:** ein Parameter *w* in EUR je kW und Nacht, kein Tarif. Real wird meist die höchste Spitze eines Monats oder Jahres abgerechnet, nicht die einer Nacht. Zur Größenordnung die Preisblätter 2026 von Stromnetz Berlin und Netz Leipzig \
(netto, Mittelspannung): 5,14 bis 101,62 EUR je kW und Jahr im Jahresmodell (je nach Netzbetreiber und Jahresbenutzungsdauer), 8,52 bis 16,94 EUR je kW und Monat im Monatsmodell. \
Auf eine Nacht umgerechnet, wenn jede Nacht dieselbe Spitze erreicht: etwa 0,01 bis 0,28 EUR je kW und Nacht (Jahresmodell, 365 Nächte) bzw. 0,28 bis 0,56 (Monatsmodell, 30 Nächte). Der Regler reicht bis 2.
- **Ankündigung und Fehler:** Die Vorausschau kennt jedes Fahrzeug den gewählten Vorlauf vor seiner Ankunft. Abweichungen der Wirklichkeit von der Ankündigung sind normalverteilt (Ankunft und Abfahrt in Viertelstunden gerundet und auf den Horizont begrenzt, \
Energiebedarf als Anteil, begrenzt auf 50 bis 150 % der Ankündigung); andere Fehlerformen, etwa seltene große Ausfälle, sind nicht gemessen.
- **Modell:** stetige Ladeleistung ohne Mindestrate (mit einer Mindestrate, also entweder aus oder mindestens diese Leistung, wäre es kein LP mehr; für ein anderes Offline-Ziel, möglichst viele Fahrzeuge auf mindestens 90 % ihrer Energie zu bringen, ist das Problem mit Mindest- und Höchstladerate NP-schwer, Lauro u. a. 2026), Viertelstunden-Raster, ein Netzanschluss, jedes Fahrzeug lädt innerhalb seiner Standzeit \
(das Laden darf unterbrochen werden). Nicht enthalten: Ladekurve mit Abregeln bei hohem Ladestand, Zuordnung der Fahrzeuge auf einzelne Ladepunkte, Rückspeisung ins Netz, Batteriealterung, Monats- oder Jahresspitze.
"""
