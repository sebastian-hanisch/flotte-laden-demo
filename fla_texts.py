"""Langtexte der App, die auch in der README stehen (`tests/test_claims.py` prüft, dass die README sie enthält)."""

ASSUMPTIONS_MARKDOWN = """\
- **Alle Verteilungen sind Annahmen, keine Messung aus einem echten Depot.** Ankunft normalverteilt um 17:30 Uhr (Streuung einstellbar, Standard 1,5 Stunden, auf 15 bis 21 Uhr begrenzt; die Begrenzung senkt die tatsächliche Streuung etwas), Abfahrt normalverteilt um 6:30 Uhr (Streuung 1 Stunde, auf 5 bis 9 Uhr begrenzt), \
Energiebedarf gleichverteilt zwischen 20 und 70 kWh (höchstens 80 % von Ladeleistung mal Standzeit), Ladeleistung 11 kW oder 22 kW (je Fahrzeug mit Wahrscheinlichkeit 60 % bzw. 40 %; der Anteil einer Flotte schwankt). \
Die Quellensuche fand keine Veröffentlichung, an der sich diese Verteilungen eichen ließen (nur Suchauszüge, keine Volltexte gelesen); ein Preprint zu Depots schwerer Batterie-Lkw (Decher u. a. 2026) nennt im Auszug \
ein Beispiel mit Ankunft 15:00 Uhr und Abfahrt 07:00 Uhr: gleiche Größenordnung, aber kein Beleg für diese Werte.
- **Preise:** drei Beispieltage der Demo `battery-arbitrage-demo` (Großhandelspreis je Stunde), zyklisch auf die 24 Stunden ab 14:00 Uhr gelegt, also kein echter Folgetag; dazu ein flacher Preis von 150 EUR/MWh. \
Kosten sind nur Energie mal Großhandelspreis, kein Netzentgelt, keine Steuern.
- **Leistungspreis:** ein Parameter *w* in EUR je kW und Nacht, kein Tarif. Real wird meist die höchste Spitze eines Monats oder Jahres abgerechnet, nicht die einer Nacht. Größenordnung aus Netzentgelt-Preisblättern \
(nur Suchergebnisse gelesen, nicht die Blätter selbst): Mittelspannung 12 bis 184 EUR je kW und Jahr im Jahresmodell (je nach Jahresbenutzungsdauer), 16 bis 22 EUR je kW und Monat im Monatsmodell. \
Auf eine Nacht umgerechnet, wenn jede Nacht dieselbe Spitze erreicht: etwa 0,03 bis 0,50 EUR je kW und Nacht (Jahresmodell) bzw. 0,5 bis 0,7 (Monatsmodell). Der Regler reicht bis 2.
- **Ankündigung und Fehler:** Die Vorausschau kennt jedes Fahrzeug den gewählten Vorlauf vor seiner Ankunft. Abweichungen der Wirklichkeit von der Ankündigung sind normalverteilt (Ankunft und Abfahrt in Viertelstunden gerundet und auf den Horizont begrenzt, \
Energiebedarf als Anteil, begrenzt auf 50 bis 150 % der Ankündigung); andere Fehlerformen, etwa seltene große Ausfälle, sind nicht gemessen.
- **Modell:** stetige Ladeleistung ohne Mindestrate (mit Mindestrate wäre es kein LP mehr; Lauro u. a. 2026 nennen das Problem mit Mindest- und Höchstladerate NP-schwer, nur Abstract gelesen), Viertelstunden-Raster, ein Netzanschluss, jedes Fahrzeug lädt innerhalb seiner Standzeit \
(das Laden darf unterbrochen werden). Nicht enthalten: Ladekurve mit Abregeln bei hohem Ladestand, Zuordnung der Fahrzeuge auf einzelne Ladepunkte, Rückspeisung ins Netz, Batteriealterung, Monats- oder Jahresspitze.
"""
