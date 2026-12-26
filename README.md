# Flotte laden: Anschlussgrenze, Leistungspreis, Vorlauf – Streamlit-Demo

**[→ Demo live ausprobieren](https://sebastianhanisch-flotte-laden-demo.streamlit.app/)**

Fall-Demo für die Website „Sebastian Hanisch – Operations Research und Machine Learning“ (`demos.html`, Themenseite Energie und Elektromobilität). Eine **Flotte** lädt über Nacht im Depot unter einer festen
**Netzanschlussgrenze**; jedes Fahrzeug kommt zu einer anderen Zeit, braucht bis zur Abfahrt eine Energiemenge, der Strom kostet je Stunde etwas anderes, und auf die Spitze kann ein **Leistungspreis** (Demand Charge) kommen. Verglichen werden
vier Online-Regeln (sofort laden, früheste Abfahrt zuerst, geringster Spielraum zuerst, billigste Slots), eine Vorausschau mit angekündigten Ankünften und der exakte Plan als LP. Drei Kernfragen mit je einer Messung über feste
Zufalls-Seeds: **Wie klein darf die Grenze sein? Was ändert ein Leistungspreis? Wie viel Vorlauf der Ankündigung braucht die Vorausschau, und was kosten Fehler?**

## Warum dieses Problem

Ein Depot lädt seine Elektrofahrzeuge über Nacht an einem Netzanschluss mit begrenzter Leistung. Die naheliegende Frage ist, ob eine einfache Regel die Flotte bis zur Abfahrt voll bekommt, wenn die Grenze eng ist. Dazu kommen
zwei weitere: **Ein Leistungspreis** bestraft die Spitze statt der Energie und verändert, was die billigste Ladezeit wert ist; und **wer bei knapper Grenze (Faktor 1,10) den Strom nach Preis steuert, braucht die Ankünfte im Voraus**: Ohne Ankündigung verliert die Vorausschau in der Messung die Zulässigkeit (die Preisregel braucht bei großer Grenze, ab Faktor 4,0, keine Ankündigung: 20 von 20 Flotten zulässig). „Geringster Spielraum zuerst“ (Least Laxity First) für die Zulässigkeit und „früheste Abfahrt zuerst“ als schwächere Regel sind Literaturstand (siehe unten), **kein
eigener Fund dieser Demo**; neu gemessen ist hier ihr Zusammenspiel mit Preis, Leistungspreis und Vorlauf.

**Abgrenzung zu den Nachbarn:** `reefer-spitzenlast-demo` untersucht die Spitze eines festen Kühlcontainer-Blocks mit Temperaturzustand und ohne Preis, Kosten oder Ankünfte (ihre README nennt Strompreisverlauf, Ankünfte und
Abgänge ausdrücklich als nicht umgesetzt und verzichtet auf eine Kostenrechnung). `battery-arbitrage-demo` legt einen Speicher in die billigen Stunden (LP mit Zustandsgleichung, ohne Fristen und ohne Anschlussgrenze).
`edd-scheduling-demo` und `moore-hodgson-demo` behandeln eine Maschine; in der EDD-Demo ist „früheste Frist zuerst“ für die größte Verspätung optimal, hier mit mehreren Fahrzeugen und Höchstleistung ist es als Zulässigkeitsregel nicht die beste (siehe Befunde).
Die Preise der drei Beispieltage stammen aus `battery-arbitrage-demo`.

## Modell

Fahrzeug *i* steht in den Viertelstunden *a<sub>i</sub>* bis *d<sub>i</sub>* − 1 am Anschluss (Abfahrt exklusiv), braucht die Energie *e<sub>i</sub>* und lädt mit höchstens *p<sub>i</sub>* kW; zusammen höchstens mit der Grenze *P*.
Die Leistung ist stetig, ohne Mindestleistung, das Laden darf unterbrochen werden. Dann ist die Aufgabe ein **Transportproblem** (Fahrzeuge → Viertelstunden): Zulässigkeit ist ein **Maximalfluss**, die kleinste zulässige Grenze
*P*\* und der kostenminimale Plan sind **lineare Programme** (`scipy.optimize.linprog`, HiGHS). Grenzen werden als Faktor *c* = *P* / *P*\* angegeben. Die Kosten sind Energie mal Großhandelspreis, bei einem Leistungspreis *w*
(EUR je kW) kommt *w* mal die Spitze der Nacht dazu. Der Formelblock steht im Expander „📐 Mathematische Formulierung“ der App (mit Lesehilfe und Symboltabelle).

Alle **Online-Regeln** sehen je Viertelstunde nur die schon angekommenen Fahrzeuge und planen mit den **angekündigten** Werten (Abfahrt, Energie), die von der Wirklichkeit abweichen dürfen; ob ein Fahrzeug schon voll ist, sehen sie.
Die **Vorausschau (Model Predictive Control, MPC)** kennt jedes Fahrzeug den gewählten Vorlauf vor seiner Ankunft.

## Methodik

| Verfahren | Reihenfolge der Fahrzeuge je Viertelstunde |
|---|---|
| **FCFS** (sofort laden) | wer zuerst ankam |
| **EDD** (früheste Abfahrt zuerst) | früheste Abfahrt zuerst |
| **LLF** (geringster Spielraum zuerst) | kleinster Spielraum: Restzeit minus Restenergie geteilt durch Höchstleistung |
| **Preisregel** | lädt, wenn die aktuelle Viertelstunde zu den für das Fahrzeug billigsten seines Restfensters gehört; kritische Fahrzeuge (Spielraum 0) zuerst |
| **Vorausschau (MPC)** | je Viertelstunde ein LP über alle bis zum Vorlauf angekündigten Fahrzeuge, nur der erste Schritt zählt; fällt auf LLF zurück, wenn das LP unzulässig ist |
| **Exakter Plan (LP)** | optimaler Plan für die ganze Nacht mit Voraussicht auf alle Ankünfte; die Referenz |

Jede Online-Regel gibt die Anschlussgrenze der Reihe nach weiter, jedes Fahrzeug mit höchstens seiner Ladeleistung und seinem Restbedarf. **Kleinster Grenzfaktor c\*** je Regel: Bisektion (Toleranz 0,002), also ein per Bisektion gefundener zulässiger Faktor, nicht streng der kleinste; sie setzt voraus, dass
Zulässigkeit mit größerer Grenze nicht verloren geht. Das stimmt für FCFS, EDD und LLF in der Messung unten auf dem 0,01-Raster (Flottentyp gemischt), **für die Preisregel nicht**; bei LLF zeigte ein Nachlauf des Aussagenprüfers auf einem Raster von 0,001 zwischen 1,00 und 1,05 kleine Rückfälle dicht an der Schwelle (bei 8 bis 10 von 20 Flotten, höchstens 1,3 kWh; nicht in `tools/`). **Zulässig** heißt: Mangel höchstens 10<sup>−6</sup> kWh (bei Fehlern: höchstens der
unvermeidbare Mangel, ein LP mit den tatsächlichen Daten bei derselben Grenze, plus diese Toleranz).

## Befunde (gemessen, keine Behauptungen)

Alle Zahlen: Standard (30 Fahrzeuge, Nachtparker, Ankunftsstreuung 1,5 Stunden, Preis „volatil“), **20 feste Zufalls-Seeds** 100000 bis 100019 (`SWEEP_SEEDS`), genaue Ankündigung, soweit nichts anderes steht; die Vorausschau ist teuer und
läuft über die **ersten 10** dieser Zufalls-Seeds. Median, wo „Median“ steht, sonst Mittel über die Flotten. „Test“ nennt die Funktion in `tests/test_claims.py` (Band; die Zufalls-Seeds sind fest, die Grenzen lassen die
Abweichung zwischen Windows und Linux zu); Grenzfälle (0 von 20, 20 von 20) stehen exakt.

| Frage | Befund | Test |
|---|---|---|
| **Wie klein darf die Grenze sein?** Kleinster Faktor c\*, Median (Maximum) über 20 Flotten | **LLF 1,008 (1,010)**, EDD 1,19 (1,37), FCFS 1,36 (1,72), Preisregel 2,99 (3,54): Reihenfolge LLF < EDD < FCFS < Preisregel | `test_c_star_nacht_median_und_maximum` |
| **Zulässige Flotten bei festem Faktor** (von 20) | Faktor 1,00: **0** bei allen vier Regeln. Faktor 1,10: LLF **20**, EDD 3, FCFS 0, Preisregel 0. Faktor 1,50: LLF 20, EDD 20, FCFS 14, Preisregel 0. Faktor 3,0: Preisregel 11, bei 5,0: 20 | `test_zulaessige_flotten_je_grenzfaktor_nacht` (EDD, FCFS, Preisregel bei 1,10, 1,50 und 3,0 als Band) |
| **Und LLF bei Faktor 1,00?** | Es fehlen im Mittel 0,20 % der Energie (Median 0,22 %, Maximum 0,30 %); ab Faktor 1,02 sind 20 von 20 Flotten zulässig. Vermutete Ursache (nicht gesondert gemessen): Teilslot-Rundung der Verteilung | `test_llf_bei_kleinster_grenze_fehlt_wenig` |
| **Hängt die Rangfolge an den Ankunftszeiten?** c\*, Median (je 20 Flotten) | Gemischt (40 % Kurzparker): FCFS 2,77, EDD 1,29, LLF 1,009, **Preisregel 1,75**; alle gleichzeitig: FCFS 1,46, EDD 1,25, LLF 1,009, Preisregel 2,30. LLF ist bei allen drei Flottentypen die Regel mit dem kleinsten Median; die Preisregel liegt **bei Kurzparkern vor FCFS, bei den anderen beiden dahinter** | `test_c_star_gemischt_und_gleichzeitig` |
| **Wie sieht die Kurve Arbeitspreis gegen Leistungspreis aus?** Exakter Plan, Spitze als Faktor von P\* (Median) und Aufschlag der Arbeitskosten gegen *w* = 0 (Mittel) | *w* = 0: Spitze **5,3**, Aufschlag 0 %; 0,10: 2,13 und +3,4 %; 0,30: 1,48 und +7,8 %; 1,0: 1,25 und +12,9 %; 2,0: 1,08 und +22,2 %; ab 3,0: **1,00** und +31,8 %. Mit wachsendem *w* steigt die Spitze des Plans nie und sinken die Arbeitskosten nie (auf dem Gitter der 15 Leistungspreise) | `test_leistungspreis_kurve_des_exakten_plans` |
| **Wann kippt die Rangfolge der Regeln?** Mehrkosten gegen den exakten Plan (Mittel; jede Regel mit der je Flotte und *w* besten zulässigen Grenze des Gitters `C_GRID`, günstig für die Regeln) | *w* = 0: Preisregel **0,2 %** < LLF 32,7 % < EDD 37,9 % < FCFS 43,9 %. **Kippstelle: Die Preisregel liegt bis *w* = 0,30 vor LLF (12,7 % gegen 14,9 %) und ab 0,40 dahinter (17,6 % gegen 12,8 %).** Ab *w* = 0,4 liegt LLF vor allen anderen Regeln (geprüft bis 5; Preis „volatil“, Nachtparker) | `test_rangfolge_beim_leistungspreis_und_kippstelle` (Kippstelle 0,30 bis 0,50 als Band) |
| **Wie weit kommt eine Spielraumregel bei hohem Leistungspreis?** | Bei *w* = 2: LLF **1,5 %** über dem exakten Plan, EDD 12,9 %, FCFS 26,5 %, Preisregel 73,1 % | `test_bei_hohem_leistungspreis_liegt_llf_nahe_am_exakten_plan` |
| **Wie viel Vorlauf braucht die Vorausschau?** Zulässige Flotten von 10 bei Faktor 1,10, genaue Ankündigung | Vorlauf 0 h: **0**, 1 h: 1, 2 h: 5, **4 h: 10**, 6 h: 10; LLF: 10. Arbeitskosten gegen LLF (Mittel): −24,1 % bei 0 h, −9,1 % bei 4 h und bei 6 h. Der unvermeidbare Mangel ist in allen 10 Flotten null. **Bei 0 h und 1 h fehlt der Vorausschau Energie (im Mittel 169 und 86 kWh je Flotte, `messung_C.txt`); die Kosten dort sind nicht mit denen von LLF vergleichbar** | `test_vorlauf_der_vorausschau` (Zahlen nahe der Schwelle als Band) |
| **Hängt der nötige Vorlauf an der Streuung der Ankunft?** | Kleinster geprüfter Vorlauf (Raster 0, 1, 2, 4, 6 h), bei dem alle 10 Flotten zulässig sind: σ = 0,75 h: **2 h**, σ = 1,5 h: **4 h**, σ = 2,25 h: **6 h** (die jeweils kleinere geprüfte Stufe reicht nicht). Er wächst mit σ; das Verhältnis hängt am Raster: ein Nachlauf des Aussagenprüfers mit Raster 0,5 h (nicht in `tools/`) fand etwa das Doppelte von σ (1,5 / 3,0 / 4,5 h), nicht das 2,7-fache des groben Rasters | `test_vorlauf_haengt_an_der_streuung_gekuerzte_pruefung` (gekürzt: σ = 0,75 und 2,25 h) und Messung unten |
| **Was kosten ungenaue Ankündigungen?** Vorausschau, Vorlauf 4 h, Faktor 1,2, 10 Flotten | Ohne Fehler 10 von 10 zulässig bei −15,5 % Kosten gegen LLF. **Energiefehler 10 %: 0 von 10 (−17,5 %), LLF 10 von 10.** Ankunftsfehler 30 min: 8 von 10, 60 min: 6 von 10 (beide etwa −15 %) | `test_ungenaue_ankuendigung_und_reserve_gekuerzte_pruefung` (gekürzt: Energiefehler 10 %) und Messung unten |
| **Hilft eine Reserve?** (Planung mit 5 % mehr Energie und 1 Stunde früherer Abfahrt) | Bei Energiefehler 10 %: **10 von 10 zulässig, aber nur noch −5,5 % Kosten** gegen LLF (ohne Fehler −5,5 %); mit 10 % Reserve nur −1,2 % (Ankunftsfehler 30 min und Energiefehler 10 %). Von den 15,5 % Ersparnis ohne Fehler und ohne Reserve bleibt mit dieser Reserve etwa ein Drittel | `test_ungenaue_ankuendigung_und_reserve_gekuerzte_pruefung` (Energiefehler 10 %) und Messung unten |
| **Ist die Zulässigkeit der Preisregel monoton in der Grenze?** Gitter 1,00 bis 2,50 in 0,01, Flottentyp gemischt, 20 Flotten | **Nein**: bei 9 von 20 Flotten ist sie bei einem Faktor zulässig und bei einem größeren nicht (52 Gitterpunkte, größter Mangel 1,53 kWh); FCFS, EDD und LLF 0 von 20 (Raster 0,01). Beispiel: Zufalls-Seed 100003, zulässig bei 1,86, unzulässig bei 1,87 (0,7 kWh bei einem Fahrzeug); der exakte Plan existiert bei beiden Grenzen | `test_nicht_monotonie_der_preisregel_beispiel` (das Beispiel; die Zählung 9 von 20 ist eine Messung, siehe unten) |

**Messungen dieser README, nicht im Test** (zu langsam oder Rohausgabe; die Läufe stehen in `tools/messung.py`, die Ausgaben in `tools/messung_*.txt`): die volle Streuungsmessung (S: 3 Streuungen × 5 Vorlaufstufen × 10 Flotten, 
`messung_S.txt`: zulässig je Vorlauf 0/9/10/10/10 bei σ = 0,75 h, 0/1/5/10/10 bei 1,5 h, 0/0/1/7/10 bei 2,25 h); die Fehlertabelle (G, `messung_G.txt`) und die Reserve-Reihe (F, `messung_F.txt`: ρ = 15 % ohne Vorverlegung 3 von 10 zulässig bei −4,3 %,
ρ = 5 % mit 1 Stunde Vorverlegung 10 von 10); die Zählung der Nicht-Monotonie (M, `messung_M.txt`); die Robustheit der Kippstelle (R, `messung_R.txt`; bei Preis „negativ“ fand der Nachlauf des Aussagenprüfers 0,1, nicht in `tools/`): **0,4 EUR je kW und Nacht** (erstes *w* des Gitters, bei dem LLF vorn liegt) in
fünf von sechs Varianten bei Preis „volatil“ (anderes Gitter der Grenzen: 81 Faktoren von 1,00 bis 5,00 in 0,05; andere Zufalls-Seeds 200000 bis 200019; Flottentyp gemischt, jeweils beide Gitter), **0,5** bei anderen Zufalls-Seeds mit dem
feinen Gitter, **0,2** bei Preis „ruhig“ (beide Gitter). Das Gitter der Leistungspreise ist grob (0,05 bis 0,10 Schritte); die Kippstelle liegt jeweils zwischen dem genannten Wert und seinem Vorgänger im Gitter.

### Befunde und Korrekturen gegenüber der Vormessung

Die Vormessung (`energie-planung/messreihe_flotte_laden`, 360 Instanzen mit n = 10 und 30, drei Flottentypen) wurde im Bau mit dem Generator dieser Demo neu gemessen; Abweichungen:

* **Kippband des Leistungspreises:** Vormessung 0,1 bis 0,3 EUR je kW und Nacht (Gitter der Grenzen mit 10 Stufen und nur 3,0 und 5,0 oberhalb 2,0); neu gemessen mit 14 Stufen (zusätzlich 1,75, 2,5, 3,5, 4,0) **0,3 bis 0,4**. Die Preisregel wurde durch das grobe Gitter zu schlecht bewertet. Eine Kippstelle gilt nur für das gewählte Gitter der Grenzen (siehe Robustheitsmessung R: 0,4 bis 0,5 bei „volatil“).
* **Preisregel c\*-Median:** Vormessung 2,38 (alle Flottentypen, n = 10 und 30), hier 2,99 (nur Nachtparker, n = 30): andere Grundgesamtheit, keine Widerlegung.
* **„Fast die ganze Preisersparnis ist der Preis für die Robustheit“** (Vormessung, 40 Flotten, Energiefehler 10 %): hier bleiben mit einer einfachen Reserve etwa **ein Drittel** der Ersparnis (−5,5 % gegen −15,5 % ohne Fehler und ohne Reserve), bei Ankunftsfehlern 30 min ebenfalls (−5,0 %). Der Satz gilt in dieser Schärfe nicht; geprüft ist nur diese eine Reserveform und 10 Flotten.
* **Nicht-Monotonie der Preisregel:** Vormessung 22 von 60 Instanzen (drei Flottentypen); hier 9 von 20 beim Flottentyp gemischt. Die Größenordnung stimmt, die Zahlen sind verschiedene Zählungen.
* **Nötiger Vorlauf „2,7 · σ“** (Vormessung): hier ein Artefakt des groben Rasters (0, 1, 2, 4, 6 h); mit Raster 0,5 h etwa 2 · σ (Nachlauf des Aussagenprüfers). Der Satz mit festem Verhältnis ist gestrichen.
* **LLF:** Vormessung c\* ≤ 1,035 in 360 von 360 Instanzen; hier höchstens 1,010 (Nachtparker) und 1,027 (gemischt, `messung_A_gemischt.txt`).

## Literaturstand (Zahlen daraus nicht übernommen)

* Chen, Kurniawan, Nakahira, Chen, Low: *Smoothed Least-Laxity-First Algorithm for EV Charging*, arXiv:2102.08610 (2021): Laden als Zulässigkeitsproblem mit Höchstrate je Fahrzeug und Gesamtgrenze, ohne Kenntnis künftiger Ankünfte; vorgeschlagen wird eine geglättete Spielraumregel (sLLF). In Tabelle III braucht „früheste Frist zuerst“ auf den dortigen Daten mehr zusätzliche Leistung als LLF, um alle Instanzen zu erfüllen.
* Xu, Pan, Tong: *Dynamic Scheduling for Charging Electric Vehicles: A Priority Rule*, arXiv:1602.00372 (2016): Dynamische Programmierung mit zufälligen Ladekosten und Strafe für nicht gelieferten Bedarf; Vorrang für Fahrzeuge mit weniger Spielraum und längerer Restladezeit, bei gleichem Spielraum also für die spätere Abfahrt (die LLF-Regel hier nimmt bei Gleichstand die frühere). Regeln wie „früheste Frist zuerst“ können erhebliche Verluste haben.
* Lauro, Mihalák, Schlembach, Smirnov: *Scheduling Electric-Vehicle Charging Under Grid Capacity and Minimum Charge Rates*, ATMOS 2026, OASIcs Vol. 147: feste Netzgrenze, Höchst- und Mindestladerate; Ziel ist zuerst, möglichst viele Fahrzeuge auf mindestens 90 % ihrer Energie zu bringen. Dieses Offline-Problem ist NP-schwer (Satz 1); ein MILP dient als obere Schranke für Online-Regeln.
* Kuvvetli, Sundström, Kharrazi, Frisk: *Grid-Constrained Smart Charging of Large EV Fleets*, arXiv:2603.20067 (2026): Laden großer Flotten mit Netzgrenze, zeitabhängigen Preisen und Leistungspreis, eine heuristische sequentielle dynamische Programmierung gegen einen Löser für die ganze Flotte.

Der Befund „LLF stark, EDD schwächer“ deckt sich mit den ersten beiden Quellen und ist **kein eigener Fund**. Eine Kippstelle der Regeln beim Leistungspreis oder den nötigen Vorlauf der Ankündigung haben wir in den gelesenen Stellen dieser Arbeiten nicht gefunden (nicht gleichbedeutend mit „gibt es nicht“).

## Annahmen und Grenzen

Dieser Text steht wörtlich auch im Expander „⚠️ Annahmen und Grenzen“ der App (ein Test vergleicht beide Fassungen).

- **Alle Verteilungen sind Annahmen, keine Messung aus einem echten Depot.** Ankunft normalverteilt um 17:30 Uhr (Streuung einstellbar, Standard 1,5 Stunden, auf 15 bis 21 Uhr begrenzt; die Begrenzung senkt die tatsächliche Streuung etwas), Abfahrt normalverteilt um 6:30 Uhr (Streuung 1 Stunde, auf 5 bis 9 Uhr begrenzt), Energiebedarf gleichverteilt zwischen 20 und 70 kWh (höchstens 80 % von Ladeleistung mal Standzeit), Ladeleistung 11 kW oder 22 kW (je Fahrzeug mit Wahrscheinlichkeit 60 % bzw. 40 %; der Anteil einer Flotte schwankt). Diese Verteilungen sind nicht an Daten geeicht; ein Preprint zu Depots schwerer Batterie-Lkw (Decher u. a. 2026) simuliert ein Depot mit Ankunft gegen 15:00 Uhr und Abfahrt um 07:00 Uhr: gleiche Größenordnung, aber kein Beleg für diese Werte.
- **Preise:** drei Beispieltage der Demo `battery-arbitrage-demo` (Großhandelspreis je Stunde), zyklisch auf die 24 Stunden ab 14:00 Uhr gelegt, also kein echter Folgetag; dazu ein flacher Preis von 150 EUR/MWh. Kosten sind nur Energie mal Großhandelspreis, kein Netzentgelt, keine Steuern.
- **Leistungspreis:** ein Parameter *w* in EUR je kW und Nacht, kein Tarif. Real wird meist die höchste Spitze eines Monats oder Jahres abgerechnet, nicht die einer Nacht. Zur Größenordnung die Preisblätter 2026 von Stromnetz Berlin und Netz Leipzig (netto, Mittelspannung): 5,14 bis 101,62 EUR je kW und Jahr im Jahresmodell (je nach Netzbetreiber und Jahresbenutzungsdauer), 8,52 bis 16,94 EUR je kW und Monat im Monatsmodell. Auf eine Nacht umgerechnet, wenn jede Nacht dieselbe Spitze erreicht: etwa 0,01 bis 0,28 EUR je kW und Nacht (Jahresmodell, 365 Nächte) bzw. 0,28 bis 0,56 (Monatsmodell, 30 Nächte). Der Regler reicht bis 2.
- **Ankündigung und Fehler:** Die Vorausschau kennt jedes Fahrzeug den gewählten Vorlauf vor seiner Ankunft. Abweichungen der Wirklichkeit von der Ankündigung sind normalverteilt (Ankunft und Abfahrt in Viertelstunden gerundet und auf den Horizont begrenzt, Energiebedarf als Anteil, begrenzt auf 50 bis 150 % der Ankündigung); andere Fehlerformen, etwa seltene große Ausfälle, sind nicht gemessen.
- **Modell:** stetige Ladeleistung ohne Mindestrate (mit einer Mindestrate, also entweder aus oder mindestens diese Leistung, wäre es kein LP mehr; für ein anderes Offline-Ziel, möglichst viele Fahrzeuge auf mindestens 90 % ihrer Energie zu bringen, ist das Problem mit Mindest- und Höchstladerate NP-schwer, Lauro u. a. 2026), Viertelstunden-Raster, ein Netzanschluss, jedes Fahrzeug lädt innerhalb seiner Standzeit (das Laden darf unterbrochen werden). Nicht enthalten: Ladekurve mit Abregeln bei hohem Ladestand, Zuordnung der Fahrzeuge auf einzelne Ladepunkte, Rückspeisung ins Netz, Batteriealterung, Monats- oder Jahresspitze.

Weitere Grenzen der Messungen: **Die Aussagen gelten für diese Generatoren und Zufalls-Seeds**; mit anderen Verteilungen können Zahlen und Kippstellen abweichen. Die Regeln der Leistungspreis-Messung wählen die Grenze je Flotte und *w* im Nachhinein (günstig für die Regeln); eine
Betreiberin ohne Rückblick wählt schlechter. Die Vorausschau-Messungen laufen über 10 Flotten: Zahlen wie „5 von 10“ sind grobe Anhaltspunkte, kein Beleg für Anteile. Die Reserve ist **eine** einfache Form (feste Aufschläge); Szenarioplanung, Chance-Constraints und nichtnormale Fehler sind nicht gemessen.
Ursachen („Teilslot-Rundung“, „alle Fahrzeuge wählen dieselben billigen Slots“) sind Deutungen, nicht nachgewiesen.

## Verifikation

- **Kern:** Handrechnungen an Mini-Instanzen (`tests/test_algorithm.py`): kleinste Grenze, Kosten, Leistungspreis-Verteilung, ein Beispiel, in dem EDD scheitert und LLF nicht, FCFS, Preisregel, Fehler und unvermeidbarer Mangel.
- **Orakel** (`tests/test_oracle_flotte_laden.py`, anderer Rechenweg): P\* und unvermeidbarer Mangel gegen **Maximalfluss** in `networkx` (8 Flotten bei zwei Grenzen), Plankosten gegen **Min-Cost-Flow** (`network_simplex`, 15 ganzzahlige Instanzen) und gegen **Vollaufzählung** aller ganzzahligen Leistungen (40 Mini-Instanzen), der Plan mit Leistungspreis gegen das Minimum über ein Gitter von Grenzen, die Vorausschau mit dem ganzen Tag gegen den exakten Plan, untere Schranke der Regelkosten und Gleichheit bei flachem Preis, die in der App angezeigten Kennzahlen.
- **Zahlen der README:** `tests/test_claims.py` rechnet die Tabelle oben nach (Spalte „Test“).
- **Verdikte:** reine Funktionen in `fla_evaluation.py`, Schwellen und jede Zahl im Text an handgesetzten Werten (`tests/test_verdicts.py`), je Preset die Zählung im Verdikt (`test_jedes_preset_verdikt_nennt_nur_was_die_rechnung_zeigt`).
- **Randfälle:** ein Fahrzeug, Gleichstand, Grenze genau P\*, riesige Grenze, alle Regler am Rand (`tests/test_edge_cases.py`).
- **Presets, Layout, Oberfläche:** Presets vollständig und auf dem Raster der Regler; Schnellstart oben in der Seitenleiste, fester Kopf, aktives Preset hervorgehoben, jede Änderung eines Reglers hebt die Markierung auf; AppTest-Rauchtest (jeder Knopf, jeder Regler am Minimum und Maximum), Footer, Laufzeit-Importe, `modul_frisch` (eigene Testdatei).
- 102 Tests insgesamt.

## Dateistruktur

| Datei | Zweck |
|---|---|
| `.github/workflows/tests.yml` | CI: Push, Pull Request, wöchentlicher Canary |
| `.gitignore` | venv, Caches, Streamlit-Secrets |
| `.streamlit/config.toml` | Streamlit-Einstellungen (keine Nutzungsstatistik) |
| `app.py` | Streamlit-App (Gerüst nach DEMO-PLAYBOOK §2): Ergebnis der Nacht, drei Kernfragen, Methodenvergleich, Formeln, Annahmen |
| `fla_algorithm.py` | Kern: LPs (kleinste Grenze, Plan mit Leistungspreis, unvermeidbarer Mangel), Online-Regeln, Vorausschau, Bisektion |
| `fla_constants.py` | Regler-Grenzen, feste Annahmen, Preise, Farben, Presets, Sweep-Raster |
| `fla_evaluation.py` | Einzelnacht, Sweeps (Grenze, Leistungspreis, Vorlauf, Streuung), Verdikte |
| `fla_layout.py` | Fester Kopf (Stylesheet) |
| `fla_presets.py` | Permalink (Begrenzen), Presets (Schnellstart in der Seitenleiste, aktives Preset hervorgehoben), Zufalls-Seed-Knopf |
| `fla_scenario.py` | Flotte (Generator), Preisvektoren, Abweichungen der Wirklichkeit von der Ankündigung |
| `fla_texts.py` | Annahmen-Text (App und README) |
| `fla_visualization.py` | Plotly-Abbildungen (Achsen gesperrt) |
| `modul_frisch.py` | lädt geänderte Hilfsmodule nach einem Update neu (DEMO-PLAYBOOK §3) |
| `tools/messung.py`, `tools/messung_*.txt` | Messläufe der README (A, B, C, S, M, R, F, G) und ihre Ausgaben |
| `requirements-dev.txt` | Laufzeit plus pytest und networkx (nur Orakel) |
| `requirements.txt` | Laufzeit-Bibliotheken (ungepinnt) |
| `tests/` | Kern, Orakel, Zahlen der README, Verdikte, Randfälle, Presets, Layout, AppTest-Smoke-Test, Footer, Laufzeit-Importe |

## Bewusst nicht umgesetzt

- **Nichtlineare Ladekurve (Abregeln):** Ist die höchste Leistung eine konkave, stückweise lineare Funktion der schon geladenen Energie, bleibt der Plan ein LP, aber kein Flussproblem mehr (nicht gebaut); als Reiter möglich, trägt aber keine eigene Aussage.
- **Zuordnung der Fahrzeuge auf mehrere Ladepunkte und Ladegruppen:** ein klassisches Lastausgleichsproblem; nicht gebaut.
- **Monats- oder Jahresspitze statt einer Nacht, echte Tarife, Netzentgelte:** ohne Tarif gäbe es nur eine erfundene Zahl (siehe Annahmen).
- **Mindestladeleistung, Rückspeisung, Batteriealterung, Szenarioplanung:** siehe Annahmen und Grenzen.
- **PDF-Export:** nicht gebaut.

## Lokal ausführen

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Gebaut mit Streamlit, Plotly, NumPy, SciPy und pandas.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html).
