# PLAN: flotte-laden-demo (Stand 2026-11-17)

Arbeitsnotiz zum Bau, keine Nutzerdokumentation (die steht in `README.md`).

## Auftrag
Fall-Demo „Flotte laden: Anschlussgrenze, Leistungspreis, Vorlauf“ für die Themenseite Energie und Elektromobilität, Vorlage: Vormessung `energie-planung/messreihe_flotte_laden/ERGEBNIS.md` (Ampel grün mit Vorbehalt).
Kern: Ladeplan als LP/Transportproblem, vier Online-Regeln (FCFS, EDD, LLF, Preisregel), Vorausschau (MPC), exakter Plan; Grenze als Faktor c = P_max / P\*; Hooks: Leistungspreis, Vorlauf der Ankündigung, Rangfolge der Regeln bei kleinster Grenze.

## AP 0 (Ergebnis)
* **Verteilungen für Ankunft, Standzeit, Energiebedarf:** WebSearch (standard, drei Suchen). Keine gelesene Quelle mit angepasster Verteilung gefunden; gelesen: Decher u. a. 2026 (HAW Hamburg, Preprint; simuliertes Depot mit Ankunft gegen 15:00, Abfahrt 07:00). Verteilungen bleiben Annahmen und stehen so in README und App.
* **Leistungspreis:** Preisblätter 2026 von Stromnetz Berlin und Netz Leipzig (netto, Mittelspannung): Jahresmodell 5,14 bis 101,62 EUR je kW und Jahr, **Monatsmodell 8,52 bis 16,94 EUR je kW und Monat**. Die Monatsspitze ergibt umgerechnet 0,28 bis 0,56 EUR je kW und Nacht (30 Nächte). Folge: Der Regler reicht bis 2 EUR je kW und Nacht, die Annahmen nennen beide Modelle. Abrechnung nach Monatsspitze (Spitze über viele Nächte) **nicht gebaut**; eine Nacht bleibt Annahme.

## Abweichungen vom Plan (mit Grund)
1. **Abschnitte statt Reiter für die Kernfragen.** DEMO-PLAYBOOK §2: Kernfragen nicht in einem Tab verstecken. Die drei Reiter der Vormessung sind drei Unterabschnitte der Seite „Kernfragen“; Tabs gibt es nur im Methodenvergleich (Regelübersicht, exakter Plan).
2. **Reiter „Abregeln“ und „Zuordnung“ weggelassen**, wie im Auftrag erlaubt (Vormessung: Hook schwach bis mittel; Zuordnung ist Lastausgleich). Die Nicht-Monotonie der Preisregel steht als eine Zeile der Befundtabelle mit einem Beispiel-Test, keine eigene Abbildung.
3. **Kern neu geschrieben**, nicht aus `kern.py` kopiert: eine einzige Simulation (`run`) für alle Regeln, die mit angekündigten und tatsächlichen Daten rechnet (die Vormessung hatte `kern.simulate` ohne Fehler und `ext_unsicher.run` mit Fehlern). Gegenprobe im Scratch-Lauf: ohne Fehler stimmt sie mit dem Kern der Vormessung auf 1,2·10⁻¹³ kWh bzw. EUR überein (3 Flottentypen × 5 Zufalls-Seeds × 2 Preise × 4 Regeln × 3 Grenzen), die Vorausschau bei Vorlauf 0 und 16 Viertelstunden ebenfalls. Im Repo steht die Orakel-Prüfung gegen Maximalfluss, Min-Cost-Flow und Vollaufzählung.
4. **Preisregel PREIS_R (75 % Reserve)** der Vormessung nicht übernommen: die Reservefrage wird in der App allgemein über „Reserve“ (Energie, Fälligkeit) gestellt.
5. **Messraster neu:** 20 Zufalls-Seeds statt 360 Instanzen, Gitter der Grenzen 14 statt 10 Stufen (die Preisregel braucht Faktoren bis 3 und mehr, das grobe Gitter bewertete sie zu schlecht); Vorausschau über 10 Flotten (Rechenzeit). Gemessene Abweichungen von der Vormessung stehen in der README („Befunde und Korrekturen“): Kippband 0,3 bis 0,4 statt 0,1 bis 0,3, „fast die ganze Ersparnis ist der Preis der Robustheit“ gilt nur zu etwa zwei Dritteln.
6. **Teure Messungen auf Knopfdruck:** Vorlauf-Messung (etwa eine Minute) und Streuungsvergleich (ein bis drei Minuten) starten per Knopf mit Spinner; Grenze und Leistungspreis rechnen beim Laden (etwa eine halbe Minute beim ersten Mal, danach zwischengespeichert).
7. **Kein PDF-Export** (Zeit; kein Muss laut Auftrag). **Keine Erklärseite** und kein Expander „In einfachen Worten“ (kommt mit der Website-Einbindung).
8. **Footer** zeigt auf `demos.html` (Platzhalter): die Themenseite gibt es noch nicht; nach Einbindung `set_demo_footer.py --only flotte-laden-demo --apply`.
9. **`modul_frisch.py`** aus `taktik-muster-demo` übernommen (Standard für neue Demos seit 2026-11-16).

## Technik
Port 9987, Präfix `fla`, Eintrag in `.claude/launch.json`. Laufzeit: streamlit, numpy, scipy, pandas, plotly; Test: pytest, networkx.

## Offen (nicht Teil dieser Session)
Commit, GitHub-Repo, Push, Deploy, Website-Einbindung (Karte auf `demos.html`, Themenseite Energie, Footer, Erklärseite), Linux-Prüfung mit `demo_linux_check.py`, unabhängiger Aussagenprüfer (`claim_review.py pack`) vor dem ersten Push.
