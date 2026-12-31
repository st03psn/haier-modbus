# Changelog

Nennenswerte Änderungen dieser Integration. Format lose nach
[Keep a Changelog](https://keepachangelog.com/de/). Versionierung: **große Umbauten =
1. Stelle**, **Feature = 2. Stelle**, **Bugfix/Verfeinerung = 3. Stelle**. Vollständige Notizen auch in den
[GitHub-Releases](https://github.com/st03psn/haier-modbus/releases).

## [2.9.0] - Vorabversion

**USB/RS485-Adapter an einem ESPHome-Gerät, z. B. Home Assistant Connect AUX-2 (#42).**

- Die Verbindungsart „Seriell“ öffnet jetzt auch Ports von ESPHome-Geräten mit Serial Proxy
  (`esphome-hass://…`). Bisher kam dafür „Keine Antwort über den seriellen Adapter“. Nötig ist
  Home Assistant 2026.5 oder neuer; auf älteren Versionen nennt der Dialog den Grund.
- **Portauswahl:** Einrichtung und Optionen zeigen ab Home Assistant 2026.5 dessen eigene
  Portliste. ESPHome-Ports stehen dort mit Namen, freie Eingabe bleibt möglich.
- Andere serielle Adressen (`socket://`, `rfc2217://`) laufen dort ebenfalls über die neue
  Bibliothek `serialx`. Direkt angeschlossene USB-Adapter und TCP-Konverter sind unverändert.
- Getestet wird das seit der Vorabversion 2.5.0b1. Die
  Neuerungen bis 2.8.4 sind mit dabei. Die Nummer 2.7.0 gab es nur als Vorabversion.

## [2.8.4] - 2026-12-31

**Besuchsmodus heizt sparsamer: einmal am Tag statt rund um die Uhr.**

- Der Speicher wird zu Beginn des Besuchs und danach einmal am Tag auf die Besuchstemperatur geheizt:
  ab der Morgen-Uhrzeit mit PV-Überschuss, sonst rechtzeitig zur Frist des Tagesziels (Vorgabe
  15 Uhr). Liegt das Wasser dann weniger als 5 °C darunter, fällt die Ladung aus.
- Dazwischen wird erst nachgeheizt, wenn das Wasser auf 45 °C fällt, dann auch nachts. Sonst gelten
  Sollwert und Modus wie ohne Besuch.
- Bisher hielt der Besuchsmodus die Temperatur durchgehend. Das kostete zusätzliche Läufe, gerade
  zwischen 55 und 60 °C, wo die Wärmepumpe je Grad am meisten Strom braucht. In der Simulation mit dem
  Duschverhalten eines echten Besuchstags halbieren sich die Starts.
- Den Start bestimmt weiter das Gerät. Ist es oben noch deutlich wärmer als in der Mitte, z. B. nach
  dem Duschen, kann er sich verzögern.

## [2.8.3] - 2026-12-31

- **Besuchsmodus:** Der Sollwert bleibt durchgehend auf der Besuchstemperatur (z. B. 60 °C) und
  springt zum Nachheizen nicht mehr auf 65 °C. Seit 2.6.1 sollte das nur noch selten passieren,
  tatsächlich passierte es fast bei jedem Nachheizen, weil es oben im Speicher immer etwas wärmer ist
  als in der Mitte.
- **Nachheizen** beginnt jetzt immer erst 5 °C unter der Besuchstemperatur, auch zu Beginn des Besuchs
  und nach einer geänderten Besuchstemperatur (bisher dort schon ab 2 °C).
- Den Start bestimmt das Gerät selbst. Ist es oben noch deutlich wärmer, z. B. nach dem Duschen, kann
  er sich verzögern. Der Status zeigt so lange „Startet gleich“.

## [2.8.2] - 2026-12-30

**Tagesziel: einmal nachheizen, wenn der Speicher wieder abkühlt.**

- Fällt die Wassertemperatur nach erreichtem Tagesziel 6 °C unter die Normal-Zieltemperatur (z. B.
  auf 44 °C), heizt die Wärmepumpe noch einmal bis dorthin. Vor der Frist wartet sie möglichst auf
  Sonne, danach startet sie sofort, notfalls mit Netzstrom. Höchstens einmal am Tag, letzter Start
  vor Mitternacht.
- Der Grund: Das Gerät selbst beachtet nur den oberen Fühler. War es oben noch warm und unten schon
  kühl, blieb es aus, und die nächste große Zapfung wurde kalt. Ein erreichtes Tagesziel verhinderte
  bisher ebenfalls einen neuen Start.
- Der Stromverbrauch steigt dadurch kaum. Mit den Messdaten von 38 Tagen nachgerechnet löst
  es zusammen mit dem Tagesziel an 3 Tagen aus, und die Wärmepumpe lief danach ohnehin meist noch
  in der Nacht oder am frühen Morgen.
- Gilt nur bei eingeschaltetem Tagesziel. Der Grund `reserve` steht im Attribut `goal_reason`.

## [2.8.1] - 2026-12-30

**Tagesziel startet ohne Umweg über 65 °C, wenn das Gerät das zulässt.**

- Liegt „Tank oben“ schon 5 °C unter der Normal-Zieltemperatur, startet der Lauf für das Tagesziel
  direkt mit dieser, wie im Besuchsmodus seit 2.6.1. Bisher stand der Sollwert dafür immer auf der
  erhöhten Zieltemperatur (z. B. 65 °C).
- Ist der Speicher oben noch wärmer, bleibt es bei der erhöhten Zieltemperatur als Starthilfe, weil
  das Gerät sonst nicht startet. Das ist der häufigere Fall: Bei kühlem oberen Bereich startet das
  Gerät ab 10 Uhr meist schon von selbst. Läuft das Gerät beim direkten Start nicht
  innerhalb von 10 Minuten an, folgt sofort die Starthilfe.
- Ziel und Ende des Laufs sind unverändert, ebenso die Erhöhung bei PV-Überschuss.
- **Behoben:** Wurde der PV-Modus während eines solchen Laufs abgeschaltet, konnte das Gerät in AUTO
  stehen bleiben.

## [2.8.0] - 2026-12-30

**Heizstab automatisch nur noch mit PV-Überschuss.**

- **Neuer Schalter „Heizstab bei PV-Überschuss“ (Vorgabe aus):** Im Besuch und während einer
  Notheizung hilft der Heizstab beim Nachheizen mit, solange der Überschuss über der Boost-Schwelle
  liegt. An normalen Tagen bleibt er aus. Hausakku und Vorrang-Sperre gehen wie bisher vor. Nötig ist
  die PV-Regelung (Coordinator) mit Überschuss-Sensor.
- **Geändert:** Die Heizstab-Hilfe aus 2.6.0 schaltete den Heizstab bei knappem Warmwasser auch mit
  Netzstrom ein. Das entfällt. Stattdessen kommt eine Nachricht, und du entscheidest selbst mit dem
  Schalter *Boost*. Eine zweite Nachricht meldet, wenn das Wasser wieder warm ist.
- Steht die *Eskalation bei hohem Überschuss* auf *Boost*, hilft der Heizstab jetzt auch im Besuch
  und bei Notheizung. Bisher pausierte er dort.
- **Behoben:** Lief der Heizstab mit PV-Überschuss, als die Notheizung ansprang, blieb er bis zu
  deren Ende an, auch ohne Überschuss.
- Angepasste Dashboards bekommen wegen des umbenannten Schalters den üblichen Hinweis unter
  Reparaturen.

Die serielle Anbindung über ESPHome-Geräte (#42, Vorabversion 2.7.0b1) ist hier **nicht** enthalten.

## [2.6.1] - 2026-12-30

- **Besuchsmodus:** Der Sollwert geht jetzt direkt auf die Besuchstemperatur statt zum Starten immer
  auf 65 °C. Die 65 °C stellt die Integration nur noch ein, wenn der Speicher unten schon kalt, oben
  aber noch zu warm für den Start ist, z. B. nach dem Duschen. Geheizt wird wie bisher nur bis zur
  Besuchstemperatur.
- **Untergrenze:** Mit PV-Modus lässt sich die Besuchstemperatur nicht mehr unter die
  Normal-Zieltemperatur stellen. Liegt sie schon darunter, gilt die Normal-Zieltemperatur, und die
  Anzeige zeigt das auch so.

## [2.6.0] - 2026-12-30

**Besuchsmodus: für ein paar Tage mehr Warmwasser.**

Haben Gäste sich angekündigt, hält die Integration den Speicher für einen Zeitraum rund um die Uhr
auf einer höheren Temperatur, z. B. 3 Tage auf 60 oder 65 °C. Das funktioniert in jedem PV-Modus,
notfalls mit Netzstrom. Vorgabe aus.
- **Einschalten:** Entweder nur die Dauer in Tagen einstellen und den Schalter „Besuchsmodus“
  einschalten, oder vorher Beginn und Ende eintragen. Am Ende schaltet er sich selbst aus, danach
  gilt wieder die normale Regelung bzw. die vorherige Einstellung.
- **Nachheizen** ab 5 °C unter der Besuchstemperatur, auch nachts und auch dann, wenn der Speicher
  oben noch warm, unten aber schon kalt ist. Es heizt die Wärmepumpe allein, höchstens bis 65 °C.
- **Heizstab-Hilfe (abschaltbar):** Fällt die Temperatur trotzdem auf die kritische Temperatur der
  Notheizung, hilft der Heizstab mit, bis sie 5 °C darüber liegt. Beginn und Ende meldet die
  Integration aufs Telefon. Das Ziel wählst du unter *Konfigurieren → Besuchsmodus*, sonst
  erscheint die Meldung in Home Assistant.
- **Dashboard:** neuer Abschnitt „Besuch“. Angepasste Dashboards bekommen den üblichen Hinweis unter
  Reparaturen.
- PV-Regelung und Notheizung pausieren währenddessen, der Legionellen-Schutz läuft weiter.

Die Vorabversion 2.5.0b1 (serielle Ports an ESPHome-Geräten, #42) ist hier **nicht** enthalten. Wer
sie testet, bleibt bitte vorerst dabei.

## [2.4.1] - 2026-12-28

- **Dashboard:** Die Skala für COP pro Monat und JAZ pro Jahr reicht jetzt bis 4 statt 5. Seit
  der Korrektur aus 2.4.0 liegen die Werte meist zwischen 2 und 3. Höhere Werte erweitern die
  Skala weiterhin.
- **Speicher-Grafik:** Ein Tipp auf die Temperaturen im Speicher öffnet jetzt auch in Chrome und
  Edge den Verlauf. Bisher reagierte stattdessen die ganze Karte, und im Log stand ein
  `stopPropagation`-Fehler.

## [2.4.0] - 2026-12-28

**COP und JAZ realistischer: Wärmeregister wird korrigiert (#27).**

Ohne externen Wärmemengenzähler fielen COP und JAZ zu hoch aus. Das Geräteregister misst keine
Wärme, es zählt rund 2 kWh je Verdichterstunde; tatsächlich sind es etwa 1,1–1,3 kWh.
- **Korrekturfaktor**, Vorgabe 0,6. **Angezeigte COP- und JAZ-Werte sinken dadurch deutlich**,
  auch für vergangene Monate und Jahre. Am Betrieb der Wärmepumpe ändert sich nichts.
- **Selbstermittlung im Betrieb** (Vorgabe an): In Läufen ohne Zapfung misst die Integration
  den Faktor aus Speicherinhalt und Temperaturanstieg und nutzt ihn ab drei Messungen. Nicht
  bei HP160, HP260 und „Haier BWWP“, dort ist der Speicherinhalt nicht bekannt.
- **Neuer Diagnose-Sensor** „Korrekturfaktor Wärmeregister“ mit den letzten Messungen.
- `Wärmemenge (gesamt)` zählt erst ab dem Update korrigiert, damit die Langzeitstatistik nicht
  springt. `Wärmemenge (akt. Jahr)` zeigt weiter den Rohwert des Geräts.
- Mit externem Wärmemengenzähler ändert sich nichts.
- Das Dashboard nennt den Faktor statt der bisherigen Warnung. Angepasste Dashboards bekommen
  den üblichen Hinweis unter Reparaturen.

## [2.3.1] - 2026-12-28

**Akku-Vorrang nur noch bei PV-Ladung und nur über der Normal-Zieltemperatur.**

- **Netzladung ist kein Vorrang:** Lud der Akku aus dem Netz (z. B. für eine Notstrom-Reserve),
  zeigte die Regelung „Vorrang: Akku lädt“ und zog die Ladeleistung vom PV-Überschuss ab. Jetzt
  wird Netzladung erkannt und ignoriert. Der Status-Sensor meldet sie als Attribut
  `battery_grid_charge`. Ohne PV-Überschuss erscheint der Vorrang nicht mehr.
- **Warmwasser vor Akku auch ohne Tagesziel:** Unter der Normal-Zieltemperatur bremst der Akku
  die Wärmepumpe nicht mehr. Der Heizstab wartet weiterhin auf echten Überschuss.
- **Tagesziel verständlicher angezeigt:** Das Dashboard nennt das Ziel („Tagesziel: heizt bis
  50 °C“), denn der Sollwert steht zum Starten auf Erhöht. Der Wert in Watt heißt jetzt
  „Überschuss“ und entfällt beim Tagesziel, wenn er 0 ist. Das Ziel steht auch als Attribut
  `goal_temp_c` bereit, `goal_reason` schon während des Verdichteranlaufs.

## [2.3.0] - 2026-12-28

**Tägliches Warmwasser-Ziel, kein Abbruch mitten im Aufheizen, Notheizung nach Tank oben.**

Neu, Vorgabe aus:
- **Tagesziel mit Frist** (Coordinator): Einmal am Tag soll der Speicher die
  Normal-Zieltemperatur erreichen, bis dahin geht Warmwasser vor Hausakku. Der Selbststart des
  Geräts im ECO-Programm zählt mit. Sonst startet die Wärmepumpe bei PV-Überschuss, auch wenn
  der Akku lädt, oder rechtzeitig zur Frist (Vorgabe 15:00), notfalls mit Netzstrom. Ersetzt den
  fixen Morgen-Start. Schalter, Frist und Aufheizrate stehen im Dialog und auf der Geräteseite;
  der PV-Status zeigt „Tagesziel: offen“ bzw. „heizt“ und den spätesten Start als Attribut.
- **Notheizung nach Tank oben:** Der Auslöser ist wählbar. Die Wassertemperatur ist der
  Mittelwert aus oben und unten; bei 38 °C hat der Speicher oben oft noch 43–44 °C.

Geändert, gilt auch ohne Tagesziel:
- **Kein Abbruch unter der Normal-Zieltemperatur:** Fiel der Überschuss weg, schaltete die
  Regelung einen Erhöht-Zyklus auf Normal/ECO zurück und stoppte damit den Verdichter, auch bei
  43 °C. Jetzt läuft der Zyklus bis zur Normal-Zieltemperatur weiter, nötigenfalls mit Netzstrom.
- **Akku-Vorrang flattert nicht mehr:** Nach Erreichen der Ladestand-Grenze gilt der Vorrang erst
  5 Prozentpunkte darunter wieder. Vorher sprang er an der Grenze hin und her.

Dazu: Simulationstests für die Regelung (`tests/`), gemessenes Startverhalten des Geräts in
`docs/geraete-grenzen.md`.

## [2.2.1] - 2026-11-06

**Speicher-Grafik: aussagekräftigerer Farbverlauf.**
- Liegt der Speicher über dem Soll, reicht die Farbskala jetzt bis zum heißesten
  Messpunkt (sonst wie bisher bis zum Soll). Vorher war z. B. 58/49 °C bei Soll 50
  einheitlich rot; jetzt rot oben, orange unten.
- Verlauf über drei Messpunkte (oben → Wasser → unten) statt einer Kante an der
  Füllstandsgrenze. Damit bleibt der Unterschied auch bei 100 % Füllstand sichtbar.

## [2.2.0] - 2026-11-06

**Haier M8 wählbar (ungetestet, #37).**
- Neue Modelle **HP80M8-9, HP110M8-9, HP150M8-9** in der Auswahl, gekennzeichnet als
  „ungetestet“: Haier-Haustechnik nennt die M8 Modbus-fähig und verweist auf dieselbe
  Modbus-Anleitung wie bei der M7, die Registerkarte ist an einer M8 aber noch nicht
  geprüft. Rückmeldungen bitte in #37.
- **Speicher-Grafik** mit eigener M8-Bauform (Wandgerät, 492 mm breit, Bedienfeld unter
  der Trennfuge, ohne Sockel, zwei Luftstutzen; Höhe je Modell laut Katalog).
- **Heizstab-Nennleistung** wird je Modell vorbelegt: M8 1200 W, sonst 1500 W. Beim
  Modellwechsel zieht sie nach, solange sie noch der Vorgabe des alten Modells entspricht.
- Für bestehende M7-Installationen ändert sich nichts.

## [2.1.2] - 2026-11-05

- **Verlauf direkt aus dem Speicher-Bereich:** Ein Tipp auf eine Anzeige öffnet das
  Detailfenster der Entität mit Verlauf – Statusleiste (Modbus, Fehler, Geräteuhr,
  Notheizung), Statusspalte (Wärmepumpe, Heizstab, Solar/Kessel, Betrieb, Boost, Leise,
  Sterilisation, Regelung, Legionellen, Umgebung) und die Temperaturen in der Grafik
  (oben, Wasser, unten). Seit 2.0 war dort nur der aktuelle Stand zu sehen. Ein Tipp
  daneben öffnet wie bisher den Warmwasserbereiter.

## [2.1.1] - 2026-11-05

- **Speicher-Grafik:** Die gestrichelte Füllstandslinie entfällt. Stattdessen geht die
  Warmzone (Farbe „Tank oben“) an der Füllstandsgrenze in die Kaltzone (Farbe „Tank unten“)
  über – **sanft bei kleinem Unterschied** (durchmischter Speicher), **fast als Kante ab
  ~10 K** (klare Schichtung). Bei gleicher Temperatur oben/unten ist der Speicher damit
  einfarbig (vorher ein blasser Streifen, z. B. bei 62 °C oben und unten). Die Farbskala
  bleibt an die Solltemperatur gebunden (Rot = Soll erreicht).

## [2.1.0] - 2026-11-05

**Speicher-Grafik als Geräteabbild (#29).**
- Statt der generischen Tonne zeigt das Dashboard eine eigene, schematische Zeichnung der
  M7 in der Bauform des gewählten Modells (200er: 1694 mm, 250er/HP260: 1989 mm hoch; Maße
  laut Haier-Datenblatt).
- **Füllstand als Schichtung:** Das Warmwasser liegt oben (Füllstand = Anteil von oben),
  darunter die kalte Zone, je Zone eine Farbe (nach Tank oben bzw. unten). Neue Farbskala
  **Blau (unter kritischer Schwelle) → Gelb (warm) → Rot (heiß, ab Soll)** statt Rot → Grün;
  Temperaturen oben/unten ohne Beschriftung, dafür kontrastreicher; die Prozentangabe
  entfällt in der Grafik (Schichtgrenze zeigt den Füllstand, Sensor bleibt).
  Keine Haier-Fotos – Begründung und Quellen in `docs/m7-modelle.md`.
- **Wärmetauscher:** Die Varianten mit Solar-/Kessel-Register heißen laut Haier
  „…M7**C**-F9“. Eine Rohrschlange im Speicher leuchtet, solange Solar oder Kessel heizt
  (Reg 3 bit2/bit3), mit sichtbarem Durchfluss. Neue Option *Optionen → Dashboard → „Wärmetauscher zeigen“*:
  Automatisch (nach Modell) / Ja / Nein.
- **Heizstab** sichtbar: seitlich eingeschraubt mit Stopfen am Gehäuse, leuchtet orange,
  solange der Heizstab läuft.
- **Eigenes Gerätebild** (optional, *Optionen → Dashboard*): z. B. ein Foto unter
  `/local/…`; Füllstand als Säule und Werte liegen darüber.
- Neue Modelle in der Auswahl (laut Haier-Datenblatt): **HP250M7-F9** sowie die
  Register-Varianten **HP200M7C-F9** und **HP250M7C-F9**. HP160/HP260 bleiben wählbar,
  sind in den Haier-Unterlagen aber nicht auffindbar.
- **Hinweis auch bei Modell-/Optionswechsel:** Ändert sich durch Modell oder
  Dashboard-Optionen die Speicher-Grafik, fragt der Reparatur-Hinweis auch bei einem
  angepassten Dashboard (Ja / Erst vergleichen / Nein; „Nein“ gilt für diese Einstellung).
- Dashboard-Layout-Generation 3: unveränderte Dashboards ziehen automatisch nach,
  angepasste bekommen den Reparatur-Hinweis (Ja / Erst vergleichen / Nein).

## [2.0.3] - 2026-11-05

- **Optionen → Verbindung & Gerät** in zwei Schritten: erst die Verbindungsart, danach nur
  deren Felder (TCP: Host/Port · seriell: Port/Baudrate) plus Slave-ID, Modell,
  Abfrageintervall und Umgebungs-Offset. Vorher standen TCP- und Seriell-Felder gemeinsam
  im Formular (HA-Formulare können Felder nicht abhängig von einer Auswahl ausblenden).
- HACS-Name an die Integration angeglichen: „Haier HWHP (Modbus)“.
- README: Ein-Klick-Installation über My Home Assistant (Repository in HACS hinzufügen,
  Einrichtung starten).

## [2.0.2] - 2026-11-05

- **Reparatur-Hinweis „Neues Dashboard-Layout übernehmen?“ bietet jetzt auch „Erst
  vergleichen“.** Das legt das neue Layout zusätzlich als „Haier BWWP (neu)“ an; der
  Hinweis bleibt stehen. Beim nächsten Öffnen fragt er „Vergleichs-Dashboard
  übernehmen?“ (samt deiner Änderungen daran), „Neues Layout frisch übernehmen“ oder
  „Nein, behalten“.

## [2.0.1] - 2026-11-05

**Neues Dashboard-Layout: Rückfrage statt versteckter Buttons.**
- **Neu: Reparatur-Hinweis mit Ja/Nein.** Ist das Haier-Dashboard angepasst oder stammt aus
  einer Version vor 2.0.0, fragt *Einstellungen → Reparaturen*: „Neues Dashboard-Layout
  übernehmen?“. **Ja** übernimmt das neue Layout (eigene Anpassungen gehen verloren; ein
  vorher angelegtes Vergleichs-Dashboard wird samt Änderungen übernommen). **Nein** behält
  das Dashboard; der Hinweis kommt für dieses Layout nicht wieder. Ersetzt die einmalige
  Benachrichtigung aus 2.0.0 (eine noch offene wird entfernt).
- **Neu:** Optionen → *Dashboard* hat eine **Aktion**: *Neues Dashboard zum Vergleich
  anlegen*, *Vergleichs-Dashboard übernehmen* oder *Haier-Dashboard durch neues Layout
  ersetzen*. Bisher gab es das nur als Buttons auf der Geräteseite, die man dort kaum fand.
  Die Aktion wird nicht gespeichert und lädt die Integration nicht neu.
- Update „Dashboard“: Gibt es ein Vergleichs-Dashboard, übernimmt *Aktualisieren* dieses
  (samt eigener Änderungen) statt das Layout neu aufzubauen. Der Update-Text war zu lang
  (HA kürzt auf 255 Zeichen) und nennt jetzt den Weg zum Vergleich.
- COP-Hinweis in der Karte „Jahresarbeitszahl & COP“: Text steht jetzt bündig links neben
  dem Warnsymbol.

## [2.0.0] - 2026-11-05

Großes Update: neues Dashboard, neu aufgebauter Einrichtungsassistent und Options-Dialog.
**Benötigt Home Assistant ab 2025.1** (vorher 2024.2). Entwickelt und geprüft auf
HA 2026.10/2026.11.

**Neu: Einrichtungsassistent und Optionen übersichtlicher.**
- Ablauf: Verbindungsart → Verbindung → Energie & COP → **Schutzfunktionen** (neu:
  Notfall-Nachheizung und Legionellen-Schutz direkt bei der Einrichtung, mit Erklärung)
  → PV-Modus → PV-Einstellungen.
- **PV-Einstellungen:** oben nur Überschuss-Sensor und Zieltemperaturen, die übrigen
  Felder in einklappbaren Abschnitten *Hausakku & Vorrang*, *Heizstab & Strompreis* und
  *Zeiten & Starts (Experte)* – statt 24 Feldern auf einer Seite.
- **Optionen als Menü:** *Verbindung & Gerät · Energie & COP · PV-Überschuss ·
  Schutzfunktionen · Dashboard*. Jeder Bereich speichert nur seine eigenen Felder.
- Expertenfelder (Abfrageintervall, Skalierung der kWh-Register, COP-Bezugsdatum) nur
  noch in den Optionen, nicht in der Ersteinrichtung.
- Verständlichere Texte: PV-Modi heißen jetzt „Integration regelt“ bzw. „Energiemanager
  regelt (z. B. evcc)“; Hinweis zum Modell (nur Anzeige; HP250 & Co. → „Anderes Modell“);
  Hinweis im COP-Schritt zum vermutlich zu hohen Wärmeregister.

**Neu: Dashboard im neuen Design.** Eine Seite in drei Spalten, Deutsch/Englisch nach
Systemsprache:
- **Speicher-Grafik** mit Füllstand (Warmwasser %), oben/unten-Temperatur und Farbe von
  Rot (an/unter der kritischen Schwelle der Notheizung) bis Grün (ab Solltemperatur);
  daneben alle Betriebszustände (Wärmepumpe, Heizstab, Solar, externe Wärmequelle,
  Boost, Leise, Sterilisation, aktive Regelung inkl. PV-Stufe und Überschuss, nächster
  Legionellen-Termin, Umgebung), Problemfälle (Gerät aus) zuerst.
- **Statusleiste** unter der Speicher-Grafik, einzeilig: Modbus, Fehler, Geräteuhr
  (als „+63 min“), Notheizung („bereit <38°“).
- **Betrieb:** Schalter (Betrieb, Boost, Leise, Sterilisation) schalten erst **nach
  Rückfrage** – ein versehentlicher Tipp schaltet das Gerät nicht mehr aus. Im
  Executor-Modus (z. B. evcc) zusätzlich das **PV-Programm** als Auswahl.
- Solltemperatur (+/–) und Modus als kleine Kacheln,
  PV-Regelung (nur mit PV), **Regelverlauf** (Logbuch für Sollwert, Modus, Boost,
  Legionellen, Notheizung, PV).
- **Jahresarbeitszahl & COP:** Kennzahlen (JAZ laufendes Jahr, COP Monat, Wärme und
  Strom des Jahres), COP pro Monat (bis 12 Monate), JAZ pro Jahr ab dem zweiten Jahr.
  Kommt die Wärme aus dem Geräteregister, weist die Karte darauf hin, dass COP/JAZ
  vermutlich zu hoch sind (Korrektur geplant, [#27](https://github.com/st03psn/haier-modbus/issues/27)).
- **Verlauf (7 Tage)** und Energie pro Tag/Monat.

Gebaut mit HA-Bordmitteln und **button-card**; ApexCharts und card-mod werden nicht
mehr benötigt.

**Dashboard bleibt künftig automatisch aktuell – solange du es nicht anpasst.** Die
Integration merkt sich einen Fingerabdruck des zuletzt geschriebenen Dashboards. Ist es
beim nächsten Start unverändert, wird es still auf das aktuelle Layout gebracht (neue
Versionen, PV an/aus, Sprache). Angepasste Dashboards bleiben unangetastet; für sie meldet
die neue Update-Entität **„Dashboard“** (`update.haier_hwhp_dashboard`) ein Update. Es steht
dauerhaft unter *Einstellungen* (wie andere Updates) und im neuen Layout zusätzlich als
Kachel im Dashboard, bis es installiert ist – eine weggeklickte Benachrichtigung geht so nicht
verloren. *Installieren* übernimmt das neue Layout (ersetzt eigene Anpassungen am
Haier-Dashboard); dasselbe macht der Dienst `haier_modbus.rebuild_dashboard`.
**Erst vergleichen:** Der Button „Neues Dashboard zum Vergleich anlegen“ legt das neue
Layout zusätzlich als „Haier BWWP (neu)“ an, das alte bleibt. Gefällt es (gern auch
angepasst), macht „Vergleichs-Dashboard übernehmen“ es zum Standard – inklusive der
Änderungen daran. Dashboards aus
Versionen vor 2.0.0 haben noch keinen Fingerabdruck und gelten als angepasst – dort bitte
einmal über das Update übernehmen, danach läuft es automatisch.

**HA 2026.11 / Marketplace:** HACS wird dort durch den eingebauten Marketplace ersetzt.
Fehlt button-card, installiert die Integration sie dann nicht selbst (der Marketplace
verlangt je Nutzer eine Bestätigung), sondern zeigt einen Reparatur-Hinweis mit dem Weg
über *Einstellungen → Marketplace*. Bis HA 2026.10 bleibt die automatische Installation
über HACS.

**Kleinigkeiten:**
- Optionen „Schutzfunktionen“: Die Notheizung erscheint bei Bestandsinstallationen ohne
  gesetzten Wert korrekt als aus (sonst hätte Speichern sie still eingeschaltet).
- Veraltete Reparatur-Hinweise für ApexCharts/card-mod werden entfernt.
- Diagrammfarben je Linie im Dashboard benötigen HA 2026.6; ältere Versionen zeigen
  Standardfarben.
- Uhr-Abweichung ohne Nachkommastellen (vorher „3.762,00 s“).
- PV-Meldung „Leerlauf-Start“ hängt jetzt am Sollwert und erscheint damit im
  Regelverlauf.
- README: Screenshot des Dashboards; Hinweis, dass das Geräte-Wärmeregister nach
  ersten Messungen etwa 2- bis 3,7-mal zu viel Wärme meldet (COP/JAZ entsprechend zu
  hoch) – Korrektur folgt nach weiteren Messungen.

## [1.23.1] - 2026-11-05

**Fix: editierbares Dashboard bei Neuinstallation (#18).** Home Assistant (mindestens seit
2026.2) hält die interne Dashboard-Liste nicht mehr dort, wo die Integration sie suchte.
Neue Installationen bekamen deshalb immer das nicht editierbare YAML-Dashboard (Log:
„keine Dashboard-Collection an LovelaceData“). Die Liste wird jetzt über den Lovelace-
Websocket-Befehl gefunden (im HA-Quellcode 2026.2.3 und 2026.11.0 geprüft). Wer bisher
das YAML-Dashboard hatte, bekommt nach dem nächsten **Neustart** das editierbare. Bestehende
editierbare Dashboards bleiben unangetastet.

**Fix: Warnungen der Warmwasser-Entität ab HA 2026.11.** HA 2026.11 meldet
`_attr_temperature_unit`, `current_temperature` und `target_temperature` als veraltet
(entfallen mit 2027.11). Die Entität nutzt jetzt `native_*`. Ältere HA-Versionen, die die
neuen Namen noch nicht kennen, bekommen weiterhin die alten.

**Fix: keine Statistik-Ausreißer mehr bei erneutem Vorbefüllen (#3).** Die Gesamtzähler
„Wärmemenge (gesamt)“ und „Stromverbrauch (gesamt)“ wurden bei jedem erneuten Vorbefüllen
der Energie-Eimer überschrieben (neue interne Speicherversion oder geändertes COP-
Bezugsdatum). Als `total_increasing` wertete HA einen Rückgang als Zählerwechsel, einen
Anstieg als Verbrauch – ein einmaliger Ausreißer in der Langzeitstatistik. Die Gesamtzähler
werden jetzt nur beim allerersten Mal gesetzt; danach wachsen sie nur noch über neue
Messwerte. Monats- und Jahreswerte für COP/JAZ werden wie bisher neu befüllt.

## [1.23.0] - 2026-11-05

**Neu: Direktanschluss per USB/RS485-Adapter (#16).** Neben dem Modbus-RTU→TCP-Konverter
kann die Wärmepumpe jetzt direkt seriell angebunden werden (Modbus RTU, 8N1).
- Einrichtung: erst **Verbindungsart** wählen (TCP oder Seriell), dann die passenden
  Felder. Seriell: Port (Auswahlliste der gefundenen Adapter, bevorzugt
  `/dev/serial/by-id/…`, freie Eingabe möglich), Baudrate (Standard 9600), Slave-ID.
- Unter „Konfigurieren“ lässt sich die Verbindungsart später umstellen.
- Modbus-Status kennt den neuen Zustand **„Serieller Adapter nicht verfügbar“**
  (Port lässt sich nicht öffnen).
- Bestehende Einrichtungen bleiben unverändert TCP.
- Benötigt `pyserial`; das bringt Home Assistant selbst mit, keine zusätzliche Installation.

**Fix: Slave-ID bei älteren pymodbus-Versionen.** Die Integration übergab die Slave-ID als
`device_id=` und fiel nur bei einem `TypeError` auf `slave=` zurück. Ältere pymodbus-Versionen
(z. B. 3.6.x) werfen dort aber keinen Fehler, sondern senden stillschweigend an Adresse 0
(Broadcast). Der Parametername wird jetzt aus der Signatur ermittelt. Mit einem Pseudo-
Terminal und einem simulierten RTU-Gerät für pymodbus 3.6.9 und 3.16.2 geprüft (Lesen FC 0x03,
Schreiben FC 0x10, jeweils Adresse 1). Welche pymodbus-Version Home Assistant mitbringt, hängt
von der HA-Version ab.

## [1.22.0] - 2026-11-03

**Neu: Abweichung der Geräteuhr (#21).** Die Geräteuhr (Reg 11–17) wurde bisher mitgelesen,
aber nicht ausgewertet. Neu sind zwei Diagnose-Entitäten:
- **Uhr-Abweichung** (Sekunden, Geräteuhr − HA-Ortszeit, positiv = Gerät geht vor), mit den
  Attributen `device_time` und `dst_suspected` (Abweichung ≈ ±1 h → Sommer-/Winterzeit
  am Gerät nicht umgestellt).
- **Geräteuhr weicht ab** (Problem-Binärsensor) ab 5 min Abweichung – als Auslöser für
  eine Benachrichtigung per Automation.

Unplausible Uhrwerte (z. B. Monat 0 nach Stromausfall) ergeben „unbekannt“ statt einer
falschen Abweichung. Die Geräteuhr ist laut Hersteller-Doku nur lesbar; stellen lässt
sie sich weiterhin nur am Bedienteil.

**Fix: Warmwasser-Anteil erreicht jetzt 100 %.** Reg 4 meldet einen vollen Speicher als
**96**, nicht 100 (Verlauf über 91 Tage: Tagesmaximum stets 96, Werte in 8er-Stufen
64/72/80/88/96). Der Sensor „Warmwasser“ rechnet daher `Rohwert × 100 / 96` (gerundet, max.
100): 96 → 100 %, 88 → 92 %, 80 → 83 %, 72 → 75 %, 64 → 67 %. Der Rohwert steht im Attribut
`raw`. Bestehende Automationen mit festen Schwellen (z. B. „< 90 %“) ggf. anpassen.

**Dashboard (#18):**
- Greift der nicht editierbare YAML-Rückfall, steht der Grund jetzt als **Warnung** im Log
  (bisher nur INFO ohne Grund).
- Neue Option **„Dashboard automatisch anlegen“** (Standard: an). Aus: Es wird kein
  Dashboard mehr angelegt, ein YAML-Rückfall der Integration wird abgemeldet. Ein bereits
  angelegtes editierbares Dashboard bleibt bestehen.
- Neu angelegte Dashboards zeigen die Uhr-Abweichung im Status-Abschnitt.

## [1.21.0] - 2026-10-14

**Neu: Leerlauf-Schutz für Starts.** Hebt die Leiter den Sollwert an (Kaltstart oder
Morgen-Start), während das Wasser noch innerhalb der Wiedereinschalt-Hysterese des Geräts
liegt, läuft der Verdichter nicht an. Bisher blieb dann Erhöht/AUTO stehen und der Start
war vom Tageskontingent abgezogen – ohne jede Wärme. Jetzt nach 10 min ohne Anlauf: zurück
auf Normal/ECO, Start zurück ins Kontingent, Logbuch-Eintrag mit Wasser/Sollwert, und ein
neuer Kaltstart verlangt heute mindestens 2 K tieferes Wasser (sonst Endlosschleife aus
Leerlauf-Starts). Anlass: Wunsch, einen unterbrochenen Zyklus (z. B. bei 60 °C, weil
Akku/Auto Vorrang hatten) nachmittags fortzusetzen – dafür wird das Mindestdefizit kleiner
gesetzt, und der Schutz macht das gefahrlos, auch ohne die Geräte-Hysterese genau zu kennen.

**Fix: doppelter Kaltstart.** Lief der Verdichter nach einem Kaltstart nicht innerhalb der
Entprellzeit an (Abtauen, Leerlauf), feuerte der Kaltstart erneut und zählte einen weiteren
Start – zwei Starts in 10 min, Kontingent verbrannt. Kein Kaltstart mehr, solange die Leiter
schon auf Erhöht steht oder ein Start auf den Anlauf wartet. Bestand schon vorher; fiel mit
7 K Mindestdefizit kaum auf, weil der Verdichter real nach 3–3,5 min anläuft.

README: Default des Mindestdefizits korrigiert (7 K, nicht 10 K). Per Simulation geprüft;
alle übrigen Szenarien unverändert.

## [1.20.0] - 2026-10-14

**Neu: Vorrang für Hausakku und andere Senken.** Live-Fall 14.10.: Die WP lief um 08:50
per überschussgetriebenem Kaltstart auf Erhöht/AUTO los, obwohl nichts eingespeist wurde –
der „Überschuss" (400–950 W) war exakt die Ladeleistung des Hausakkus (SoC 30 %). Ursache:
Der Überschuss-Sensor war als `PV − Hausverbrauch` gerechnet; bei Hybrid-Wechselrichtern
ist die Akku-Ladung ein eigener Zweig der Bilanz und nicht im Hausverbrauch enthalten.
Die Regelung erwartet aber einen einspeisungsbasierten Wert. Drei optionale Felder im
PV-Schritt (Wizard + Konfigurieren), alle Live-Optionen ohne Reload:

- **Akku-Leistungssensor** + **Vorzeichen** (Laden positiv/negativ): Die Regelung arbeitet
  auf `max(0, Überschuss − Akku-Ladung)`. Sensor unlesbar → Überschuss 0 (fail-safe).
- **Akku-Ladestand-Sensor** + **Akku-Vorrang bis Ladestand (%)** (auch als Number-Entity):
  ab der Grenze zählt die Akku-Ladung wieder als Überschuss. SoC unlesbar → Vorrang bleibt.
- **Vorrang-Sperre** (binary_sensor/input_boolean/switch): `an` → Überschuss 0, Heizstab
  sofort aus; der Morgen-Start auf Normal/ECO bleibt. Z. B. für „Auto wartet auf PV".

Eine laufende Mindestlaufzeit wird in allen Fällen respektiert. Ohne die neuen Felder ist
das Verhalten unverändert. Der Status-Sensor zeigt neu `surplus_raw_w`, `battery_charge_w`
und `priority`. Per Simulation der echten `pv.py` geprüft (kein automatisiertes Testsetup).

**Fixes aus einer Tages-Simulation aller Regelungsoptionen** (echte Controller in
Coordinator-Reihenfolge + Geräte-/Haus-/Akkumodell, ~40 Szenarien). Alle drei Fehler
bestanden schon vorher und traten nur bei Grenzwerten auf, die die Number-Entities
zulassen (keine Cross-Field-Validierung):

- **Kaltstart-Schwelle 0 W** → Kaltstarts mitten in der Nacht aus Akku/Netz
  (`Überschuss ≥ 0` war immer wahr). Ein Kaltstart verlangt jetzt zusätzlich Überschuss > 0.
- **Halte-Puffer 0 W** → jeder laufende Zyklus (auch der der Notheizung) wurde ohne
  Überschuss auf Erhöht/AUTO angehoben. Mit Akku-Vorrang ist der effektive Überschuss oft
  exakt 0 – dort schlug das direkt durch. Halten/Anheben verlangt jetzt Überschuss > 0.
- **Normal- ≥ Erhöht-Zieltemperatur** → Status „Erhöht" und Modus AUTO rund um die Uhr
  (auch nachts). Ohne echte Erhöht-Stufe bleibt die Leiter jetzt auf Normal/ECO.

Außerdem: Leistungssensoren in **kW/MW** werden in W umgerechnet (Überschuss- und
Akku-Sensor) – bislang wurde z. B. 2,7 kW als 2,7 W gelesen.

**Verlassen der PV-Regelung räumt auf.** Bisher blieb das Gerät nach dem Umschalten auf
„Aus"/„Executor" mitten in einem Zyklus auf Erhöht/AUTO stehen. Jetzt wird einmalig auf
Normal/ECO zurückgestellt – nur, wenn der Sollwert noch der selbst geschriebene ist (neu
persistiert, überlebt den Reload des Moduswechsels). Manueller Sollwert bleibt; läuft
Legionellen-Schutz oder Notheizung, wird danach zurückgestellt.

**Vorrang als Status sichtbar.** `PV-Regelung Status` zeigt neu „Vorrang: Akku lädt",
„Vorrang: Sperre aktiv" bzw. „Vorrang: Akku-Sensor fehlt" statt nur „Normal" – Kachel und
Logbuch erklären damit, *warum* nicht angehoben wird. Die Anzeige hält einen Vorrang eine
Entprellzeit lang nach (kein Flattern in der Dämmerung); die Regelung selbst ist davon
unberührt.

## [1.19.1] - 2026-09-19

**Fix: Legionellen-Selbst-Reset griff nie vor Fälligkeit.** Live-Fall: Der Speicher
wurde vom 13.–18.09. an sechs von sieben Tagen per PV-Boost für mehrere Stunden auf
65 °C durchgeheizt (`Tank unten` weit über der Nachweis-Schwelle), trotzdem löste der
Watchdog am 19.09. stur nach Ablauf der vollen 7 Tage einen erzwungenen Lauf aus.
Ursache: Ein Hitze-Ausschlag zählte nur als Erfolg, wenn der Schutz zugleich `due`
war oder gerade selbst aktiv lief (`held and (self.active or due)`) – der im
Modul-Docstring beschriebene Selbst-Reset ("wird der Speicher ohnehin voll
durchgeheizt, zählt das als Desinfektion") griff dadurch faktisch nie vor dem
Fälligkeitstag. Jetzt zählt jeder Hitze-Ausschlag unabhängig von `due`/`active`,
sobald `Tank unten` die Nachweis-Schwelle für die Haltezeit hält; ein neues
`_streak_marked`-Flag verhindert weiterhin, dass ein dauerhaft heißer Speicher bei
jedem Poll erneut als neuer Erfolg gezählt wird (ein Hitze-Ausschlag = höchstens ein
Erfolg). Im sonnenreichen Sommerbetrieb mit regelmäßigem PV-Boost sollte der
erzwungene Lauf damit kaum noch anspringen; im sonnenarmen Winter mit überwiegendem
ECO-Betrieb bei 50 °C bleibt er als Absicherung aktiv (per Simulation geprüft,
s. `docs/`-Review – kein automatisiertes Testsetup vorhanden).

## [1.19.0] - 2026-08-24

**Alle besprochenen Regelungs-Schwellwerte jetzt als Entity auf der Geräteseite** –
Anlass war eine Live-Diagnose (Historie zeigte eine echte Geräte-Hysterese im
ECO-Modus, unabhängig von der Regelung; als Reaktion darauf u. a. `pv_coldstart` live
auf 450 W abgesenkt). Ziel: keine der besprochenen Stellschrauben soll künftig noch
einen Code-Deploy brauchen.

- **9 neue Number-Entities:** `pv_min_off` (Mindest-Stillstand, Gegenstück zum
  bereits vorhandenen `pv_min_run`), `pv_debounce`, `pv_heater_power`,
  `emergency_critical`, `emergency_recover`, `legionella_target`,
  `legionella_interval_days`, `legionella_bottom_min`, `legionella_hold_min`. Grenzen
  identisch zu den bestehenden Options-Flow-Selectors; `pv_min_off`/`pv_debounce`
  hatten dort bislang gar keine Grenzen (bare `int`) – bekommen hier erstmals welche.
- **3 neue Switch-Entities:** `emergency_enabled`, `legionella_enabled`,
  `pv_morning_enabled`.
- **2 neue Select-Entities**, erstmals eine Options-Fassade auf enum-artige
  Schlüssel (`HaierOptionSelect`, analog zu `HaierPvOptionNumber`):
  `emergency_mode` (auto/elec) und `pv_escalation` (none/boost, bewusst ohne den
  Altwert `elec` – der ist nur Migrationsziel für Altbestand).
- **Neue `time`-Plattform** (erste der Integration): `legionella_window_start`/
  `legionella_window_end` als Uhrzeit-Entities, Speicherformat weiterhin der
  bestehende `"HH:MM"`-String in `entry.options`.
- Notheizung/Legionellen-Entities sind **unconditional** (unabhängig vom PV-Modus,
  laufen auch bei `pv_mode: off`); die reinen PV-Timing-Werte weiterhin nur im
  Coordinator-Modus, wie die bestehenden PV-Entities.
- `LIVE_OPTION_KEYS` musste nicht geändert werden – alle 16 neuen Schlüssel waren
  bereits vollständig enthalten (Ergebnis der v1.17.0/v1.18.0-Reload-Fixe). Keine der
  neuen Entities löst also einen Integration-Reload aus.
- **Nicht Teil dieser Änderung:** Entity-Referenz-Picker (`pv_sensor`,
  `pv_power_entity`, `pv_negative_price_sensor`, `cop_*_entity`) bleiben im
  Options-Dialog – strukturell kein Number/Switch/Select, ändern zudem
  Setup-relevante Verdrahtung. Ebenso `ambient_offset`/`energy_scale`/`cop_ref_date`
  (Kalibrierung/Energie-Buchhaltung, nicht Teil der besprochenen
  Regelungs-Schwellwerte) und die geräteeigene ECO-Hysterese selbst (Firmware-Logik
  ohne zugehöriges Modbus-Register, nicht steuerbar).

## [1.18.0] - 2026-08-19

Vollständiger Review-Durchgang gegen v1.17.0 (zwei unabhängige Review-Runden, alle
Befunde gegen den Code verifiziert, neue Fälle in einer Simulation gegenprobiert –
Details siehe PR). Schwerpunkt: Besitzstand-Verlust bei Neustart/Reload und
Rangfolge-Konflikte zwischen den drei Controllern.

**Kritisch – Besitzstand überlebt jetzt einen Neustart/Reload (Store-Persistenz):**
- `emergency._forced`, `pv._boost_applied` sowie der komplette Zustand eines laufenden
  Legionellen-Desinfektionslaufs (`active`, `_saved_setpoint`, `_saved_mode`,
  `_releasing`) sind jetzt im HA-Store persistiert – Vorbild ist das bestehende Muster
  für `pv._last_kick_day` und `legionella._last_success`. Vorher: ein HA-Neustart,
  HACS-Update oder „Integration neu laden" ließ das Gerät je nach Situation dauerhaft in
  AUTO/ELEC hängen (COP ≈ 1), den Heizstab dauerhaft mitlaufen, oder den Speicher
  dauerhaft auf dem 65-°C-Desinfektionssollwert stehen.
- **Legionellenlauf über einer forcierten Notheizung fror deren Modus dauerhaft ein:**
  sicherte `legionella` beim Start eines Laufs den (durch die Notheizung erzwungenen)
  Modus als vermeintlichen Ausgangszustand, schrieb ihr eigener `_restore()` nach
  Laufende genau diesen erzwungenen Modus zurück – die Notheizung hatte ihren Besitz
  aber schon beim Zurücktreten für den Lauf aufgegeben und konnte ihn nie wieder
  übernehmen. `legionella` fragt jetzt `emergency.active` ab und sichert in diesem Fall
  den wahren Ausgangszustand (ECO).
- **Notheizung deaktivieren mitten in einem forcierten Lauf** ließ das Gerät in
  AUTO/ELEC stehen (kein Rückschreiben) – jetzt inkl. Retry im Folgepoll bei
  Schreibfehler, analog zum bestehenden Legionellen-Handshake.
- **Boost-Bit blieb während eines gesamten (ausdrücklich timeoutlosen) Legionellenlaufs
  gesetzt**, wenn der Heizstab beim Start gerade lief – widersprach der eigenen
  Zusicherung „Aus sofort" (ein Poll). Wird jetzt beim Eintritt in die Pause geräumt.
- **PV-Modus auf „Aus" wechseln ließ ein gesetztes Boost-Bit endgültig verwaisen**
  (weder `_reset()` noch der anschließende Reload räumten es auf). Wird jetzt vor dem
  Rücktritt geräumt.

**Kritisch – Regelungskern:**
- Eine verletzte Invariante in `pv._apply_mode` (Sollwert > `WP_MAX_TEMP` bei AUTO) warf
  bisher eine `AssertionError`, die bis zum Coordinator durchschlug: **alle Entitäten
  „nicht verfügbar" UND die Notheizung wurde im selben Poll gar nicht mehr ausgewertet.**
  Ersetzt durch Klemmung + Fehlerprotokoll – eine Regelverletzung in der PV-Leiter darf
  die Notheizung nicht mit abschalten.

**Wichtig:**
- `LIVE_OPTION_KEYS` um `pv_sensor` und `pv_negative_price_sensor` ergänzt (beide werden
  je Poll frisch gelesen, fehlten aber – ein Sensorwechsel löste einen unnötigen Reload
  mit den oben beschriebenen Risiken aus).
- Legionellen-Zieltemperatur ist jetzt auf `WP_MAX_TEMP` (65 °C) begrenzt statt auf die
  Registergrenze (75 °C) – der Lauf eskaliert auf AUTO (reine WP), ein höheres Ziel wäre
  dort ohnehin nie erreichbar gewesen (stundenlanger Heizstabbetrieb bei COP ≈ 1 bis zu
  einem unerreichbaren Ziel).
- PV-Kaltstart/Morgen-Start respektieren jetzt `emergency.active` und pausieren
  vollständig, solange die Notheizung den Modus besitzt – vorher konnte ein
  überschussgetriebener Kaltstart den Sollwert auf 65 °C heben, während das Gerät gerade
  wegen kritischer Temperatur auf ELEC forciert war, und damit den Rückschalt-Zielwert
  der Notheizung selbst anheben (`recover_at = max(recover, Sollwert)`).
- Anti-Takt-/Mindestlaufzeit-Zeitstempel laufen jetzt auch während einer
  Legionellen-/Notheizungs-Pause weiter, statt einzufrieren.
- `select.py`: der Rückgabewert von `write_value()` wird jetzt ausgewertet – lehnt das
  Gerät einen Schreibzugriff ab, zeigt das PV-Programm-Select das nicht mehr
  fälschlich als erfolgreich an (relevant für HEMS/evcc-Integrationen).
- `select.py`/`switch.py`: ein noch nicht gelesenes Funktionsregister führt nicht mehr
  zum stillschweigenden Löschen aller anderen Bits (Betrieb/Leise/Sterilisation) beim
  ersten Boost-/Bit-Toggle nach dem Start.
- Boost-Programm im Executor-Modus klemmt Basis-/Erhöht-/Boost-Zieltemperatur jetzt in
  der richtigen Reihenfolge (Basis ≤ Erhöht ≤ Boost, Basis/Erhöht zusätzlich auf
  `WP_MAX_TEMP`) – eine verdrehte Einzelfeld-Änderung über die Number-Entities konnte den
  Sollwert sonst unter „Überschuss" absenken statt anzuheben.
- Dashboard: Kachel „Wärmemenge (gesamt)" und der „Erfasst seit …"-Hinweis fehlten wegen
  eines Tippfehlers (`heat_total` statt der tatsächlichen unique_id `total_heat`).
- Reparaturdienst `haier_modbus.reset_energy_statistics` deckt jetzt zusätzlich die drei
  geräteseitigen Jahreszähler ab (nicht nur die Gesamt-Zähler) – relevant nach einer
  Änderung der Register-Skalierung (`energy_scale`), die sonst einen dauerhaften
  Ausreißer in der Langzeitstatistik verankert.
- COP-Re-Seed-Signatur berücksichtigt jetzt auch die gewählten Zähler-Entities, nicht nur
  das Bezugsdatum – ein Wechsel von `cop_elec_entity`/`cop_heat_entity` löst jetzt
  denselben Re-Seed aus wie ein geändertes Bezugsdatum.

**Kosmetisch:** Entity-Kategorien bereinigt (`fault`/`mode_text` → Diagnose,
`pv_status`/`legionella_status` bewusst NICHT Diagnose, `connection` → Diagnose), neuer
Diagnose-Sensor `emergency_status` (bislang war ein in ELEC hängendes Gerät nur an der
Stromrechnung erkennbar), `select.pv_program` überlebt jetzt einen Reload
(`RestoreEntity`), `pv._temps()` klemmt Basis/Erhöht jetzt symmetrisch, `cop_prev_year`
bleibt bei Modbus-Störung verfügbar (rein historischer Wert), Dashboard zeigt im
Executor-Modus jetzt eine Kachel für `select.pv_program`, tote Konstante `CONF_PV_PROGRAM`
entfernt, `pv_high`-Klemm-Warnung wiederholt sich nicht mehr nach jedem Neustart.

**Testbarkeit (Voraussetzung für die obigen Fixe):** `now` ist jetzt in
`pv.async_evaluate`/`legionella.async_evaluate` injizierbar (ein gemeinsames `now` pro
Poll statt dreier `dt_util.now()`-Aufrufe), Stores sind über einen `store_factory`-
Parameter injizierbar, die Rangfolge-Auswertung ist als `coordinator._run_controllers()`
isoliert, und `pv`/`emergency` liefern jetzt öffentliche Status-Objekte (`wp_target`,
`manual_hold`, `boost_owned`, `starts_today` bzw. `forced_mode`, `water`) statt nur
private Attribute.

## [1.17.0] - 2026-08-18
- **Vier Tagesplan-Kennzahlen als Number-Entities auf der Geräteseite:**
  Kaltstart-Schwelle (`pv_coldstart`), Kaltstart-Mindestdefizit (`pv_coldstart_delta`),
  Tageskontingent (`pv_max_starts`) und Mindestlaufzeit (`pv_min_run`) – bislang nur über
  den mehrstufigen Options-Dialog erreichbar, jetzt direkt auf der Geräteseite änderbar
  (Kategorie *Konfiguration*), analog zu den bereits vorhandenen Number-Entities für
  Zieltemperaturen und Überschuss-Schwellen. Kein Reload beim Ändern – alle vier Keys
  waren bereits in `LIVE_OPTION_KEYS`.
- **Neuer Switch `pv_boost_only_negative_price`:** schaltet das Negativpreis-Gate für
  Boost direkt um, ohne den Options-Dialog. Ohne konfigurierten Negativpreis-Sensor
  bleibt der Schalter wirkungslos, wenn aktiviert – das ist kein Fehler, sondern folgt
  aus dem bestehenden Gate in `pv.py`.
- **Fünf Optionen fehlten in `LIVE_OPTION_KEYS`, obwohl `pv.py` sie längst bei jedem Poll
  frisch liest:** `pv_debounce`, `pv_min_off`, `pv_morning_enabled`, `pv_morning_time`,
  `pv_escalation`. Eine Änderung dieser Werte über den Options-Dialog löste dadurch bisher
  einen **unnötigen Reload** aus – mit demselben Risiko, das `LIVE_OPTION_KEYS` eigentlich
  verhindern soll (Boost-Bit-Ownership, manueller Sollwert-Schutz u. a. gehen beim Reload
  verloren). Nachgetragen; betrifft auch, wer diese Werte bislang nur über den Dialog
  änderte, nicht nur die neuen Entities.
- **Dieselbe Lücke bestand vollständig für `emergency.py` (3 von 4 Keys fehlten) und
  `legionella.py` (alle 7 Keys fehlten).** Ein Reload während einer forcierten
  Notheizung oder eines laufenden Legionellen-Desinfektionslaufs verwarf den jeweiligen
  Besitz-Merker (`_forced`, `_saved_setpoint`/`_saved_mode`) – das Gerät blieb dauerhaft in
  AUTO/ELEC bzw. auf dem 65-°C-Desinfektionssollwert stehen, ohne dass eine Rückgabe
  erfolgte. Alle elf fehlenden Keys sind jetzt in `LIVE_OPTION_KEYS` ergänzt.
- **`coordinator.write_value()` wertet jetzt den Schreib-Erfolg aus** (`resp.isError()`)
  und gibt ihn als `bool` zurück, statt Fehler stillschweigend zu verschlucken. Alle drei
  Controller setzen ihre Besitz-Merker (`_forced`, `_boost_applied`, `_last_written`,
  Legionellen-Freigabe) jetzt nur noch nach **erfolgreichem** Schreiben – ein abgelehnter
  Zugriff (z. B. kurzer Modbus-Aussetzer) führt sonst dazu, dass In-Memory-Zustand und
  Gerätezustand auseinanderlaufen. Ein fehlgeschlagener Versuch wird beim nächsten Poll
  automatisch wiederholt; der Poll selbst bricht dabei nicht ab.
- **README (DE + EN) auf den v1.16.0-Stand gebracht:** Der Architekturabschnitt zur
  PV-Regelung beschrieb noch die vor v1.16.0 gültige 3-stufige Leiter mit „Solar-Boost"
  als eigener Temperaturstufe und ELEC als PV-Eskalation. Neu gefasst entlang des
  `pv.py`-Docstrings: 2-stufige Leiter (Normal → Erhöht), Tages-Kaltstart mit
  Mindestdefizit und Tageskontingent, Mindestlaufzeit, sofortiger Rückfall auf
  Normal+ECO bei Zyklusende, Boost als Leistungssenke ohne eigene Zieltemperatur,
  Negativpreis-Sensor als Gate statt Schwellensenker, korrekter `pv_high`-Default
  (1600 statt 1550 W) und die aktuelle Statuswert-Liste.

## [1.16.4] - 2026-08-14
- **Mindestlaufzeit ersetzt die Abbruch-Entprellung aus 1.16.3.** `pv_abort_debounce`
  entfällt, neu **`pv_min_run`** (Default **30 min**): ein einmal gestarteter Zyklus wird
  garantiert so lange gehalten, unabhängig vom Überschuss. Symmetrisch zu `pv_min_off`
  (Mindest-Stillstand vor dem nächsten Start) – zwei einfache, klar benannte Zeiten statt
  einer verlängerten Entprellung. **Erneut real belegt am 14.08.:** derselbe Ablauf wie am
  13.08. (Kaltstart, Wolke nach wenigen Minuten, Abbruch) – weil das Release zu diesem
  Zeitpunkt noch den 1.16.2-Stand auslieferte (s. u.), griff der 1.16.3-Fix nicht.
- **Kaltstart-Mindestdefizit `pv_coldstart_delta` von 10 auf 7 K gesenkt.** Bei Ziel 65 °C
  liegt die Schwelle jetzt bei 58 °C statt 55 °C – mehr vom Speicherbereich zwischen Basis
  und Erhöht-Ziel wird für den überschussgetriebenen Kaltstart nutzbar, auf Kosten von
  etwas näher an die schlechteste Kennlinie heranreichenden Nachladungen.

> **Hinweis zu `v1.16.3`:** Auch dieses Release wurde vor dem Merge des zugehörigen PRs
> getaggt und enthielt bis zur Korrektur nur den Stand von **1.16.2** – Mindestdefizit,
> Wolkenschutz und das gelockerte Startkontingent fehlten. Wer `v1.16.3` bereits installiert
> hat, sollte auf **1.16.4** aktualisieren.

## [1.16.3] - 2026-08-13
- **Kaltstart braucht jetzt ein Mindestdefizit** (neue Option `pv_coldstart_delta`,
  Default **10 K**). Die bisherige Bedingung `Wasser < Erhöht-Ziel` war fast immer wahr,
  weil das Erhöht-Ziel typischerweise auf der Verdichtergrenze (65 °C) steht und der
  Speicher dort nie liegt – er verliert ständig Wärme. **Real belegt am 12.08.:** Bei
  Wasser 61 °C und Ziel 65 °C wurde der Verdichter für **4 K** angeworfen, keine zwei
  Stunden nach einem vollen Zyklus. Das ist die schlechteste Wärme des Tages – oberhalb
  60 °C fällt die Aufheizrate von 6,0 auf 3,9 K/h (schlechtester COP), die obersten Grad
  haben den höchsten Stillstandsverlust, und die Anlaufverluste verteilen sich auf sehr
  wenig Ertrag. Mit 10 K liegt die Auslöseschwelle bei 55 °C; der Fall, für den der
  Kaltstart gedacht ist (Speicher mittags halbleer, Sonne da), bleibt abgedeckt.
- **Eine durchziehende Wolke bricht keinen laufenden Zyklus mehr ab** (neue Option
  `pv_abort_debounce`, Default **20 min**). **Real belegt am 13.08.:** Kaltstart um 10:53,
  Wärmepumpe läuft ab 10:56 – um 11:00 bricht der Überschuss von 10 kW auf null ein. Nach
  der normalen Entprellzeit von 5 Minuten fiel der Sollwert auf die Basis (50 °C) unter die
  Wassertemperatur (60 °C), und der Zyklus war nach zehn Minuten beendet. Ab 11:05 lag der
  Überschuss wieder bei 2 700 W im Mittel – die **beste Stunde des Tages** blieb ungenutzt,
  weil das Startkontingent bereits verbraucht war. Läuft der Verdichter, ist sein Start
  bereits bezahlt; ihn wegen einer Wolke abzubrechen verschenkt genau diese Investition.
  Der Abbruch eines laufenden Zyklus braucht deshalb jetzt eine eigene, viel längere
  Wartezeit – ein echter Sonnenuntergang beendet ihn weiterhin. Gegenstück zur
  Heizstab-Asymmetrie: dort ist Ausschalten sofort (Netzbezug vermeiden), hier ist
  Abbrechen bewusst träge (Start nicht verschenken).
- **`pv_max_starts` von 1 auf 3 angehoben.** Die Begrenzung auf einen Lauf pro Tag war zu
  streng begründet: Bei wenigen langen Zyklen täglich ist die Verdichterlebensdauer nicht
  die begrenzende Größe – schädlich ist **Takten** (viele Starts je Stunde), und davor
  schützt bereits `pv_min_off` (30 min, deckelt hart bei zwei Starts/Stunde). Der Zähler
  bleibt als Notbremse gegen Fehlkonfiguration erhalten.

## [1.16.2] - 2026-08-12
- **Nachtabsenkung (`pv_night_floor`) wieder entfernt.** Sie war eine Fehlentscheidung:
  Der Rückfall auf Basis + ECO nach jedem Zyklus **ist** bereits das Nachtverhalten. Ein
  zusätzlicher, tieferer Boden brachte PV-seitig nichts — den Fall „Speicher steht
  morgens auf 50 °C und die Sonne kommt" deckt der Tages-Kaltstart ab — nahm aber die
  Reserve für ungewöhnlich hohen Warmwasserbedarf. Bei 45 °C Boden und mehreren
  Duschvorgängen mehr als üblich hätte das Gerät keinen Bedarf gesehen und die
  Notheizung erst bei 38 °C eingegriffen. Nachts gilt jetzt schlicht die
  Basis-Zieltemperatur in ECO; fällt die Temperatur darunter, heizt das Gerät regulär
  nach. Die Option entfällt ersatzlos und wird aus bestehenden Konfigurationen entfernt.
- **Morgen-Start verbraucht das Tageskontingent nur noch bei echter Anhebung.** Ohne die
  Nachtabsenkung steht der Sollwert nachts ohnehin schon auf der Basis. Der Morgen-Start
  hätte dann 50 auf 50 geschrieben — wirkungslos — dabei aber den einen Tagesstart
  verbraucht, sodass der überschussgetriebene Kaltstart den ganzen Tag nicht mehr zum Zug
  gekommen wäre. Ein Start wird jetzt nur gezählt, wenn der Sollwert tatsächlich steigt.

## [1.16.1] - 2026-08-12
- **Morgen-Start heizt nicht mehr aus dem Netz auf Erhöht.** Der fixe Morgen-Start schrieb
  bedingungslos die Erhöht-Zieltemperatur (65 °C) und schaltete auf AUTO – ohne den
  Überschuss anzusehen. An trüben Tagen kam damit die gesamte Ladung aus dem Netz.
  Neu: Der Morgen-Start schreibt die **Basis-Zieltemperatur in ECO** und macht damit eine
  effiziente Grundladung. Die Anhebung auf Erhöht + AUTO folgt erst bei Überschuss über
  den bestehenden Piggyback-Zweig – und **ohne** ein weiteres Startkontingent zu
  verbrauchen, weil die Wärmepumpe dann bereits läuft (kein neuer Verdichterstart).
  *(Ergänzung 1.16.2: Da die Nachtabsenkung wieder entfallen ist, greift der
  Morgen-Start nur noch, wenn der Sollwert tatsächlich angehoben wird — siehe unten.)*
- **Temperatur-Diagramm zeigt die Umgebungstemperatur wieder.** Die Y-Achse hatte eine
  harte Untergrenze von 35 °C – die Umgebungskurve lag damit vollständig unterhalb des
  sichtbaren Bereichs und stand nur noch in der Legende. Neu sind weiche Grenzen
  (`~0` bis `~75`): 0–75 °C sind immer sichtbar, die Achse wächst aber mit, wenn Werte
  darüber oder darunter liegen (z. B. Frost). **Hinweis:** Das Dashboard wird nur
  **einmalig** angelegt, damit eigene Anpassungen erhalten bleiben – bestehende
  Dashboards übernehmen die neue Achse nicht automatisch (Karte von Hand anpassen oder
  das Dashboard löschen, damit es neu erzeugt wird).
- **Kaltstart-Schwelle `pv_coldstart` auf 600 W** (vorher 500 W) – maximale
  Verdichteraufnahme mit etwas Puffer. Gemessen wird dabei der Überschuss **ohne**
  laufende Wärmepumpe, weil der Verdichter beim Kaltstart noch steht.
- **Manueller Eingriff schützt jetzt auch den Modus, nicht nur den Sollwert.** Ein
  Eingriff am Display oder in HA umfasst in der Praxis beides in einem Zug (belegt:
  Sollwert 50→62 und ECO→AUTO in derselben Sekunde). Die Leiter ließ den Sollwert
  korrekt in Ruhe, zog das von Hand gesetzte AUTO aber wieder auf ECO zurück – der
  Schutz war damit nur halb wirksam. Die Modus-Schreibzugriffe unterliegen jetzt
  denselben Sperren wie der Sollwert (`_manual_hold`, `_hold_run`). Der Heizstab bleibt
  bewusst weiter überschussgeführt, weil er nicht am manuellen Sollwert hängt.

> **Hinweis zum Release `v1.16.0`:** Das GitHub-Release mit diesem Tag wurde versehentlich
> auf einem älteren Commit (Stand 1.14.0) erzeugt, bevor der zugehörige PR gemergt war –
> es enthält **nicht** die unten beschriebenen Änderungen und kann übersprungen werden.
> Der vollständige Stand von 1.16.0 ist in **1.16.1** enthalten.

## [1.16.0] - 2026-08-12
- **PV-Regelstufen überarbeitet: vier klar getrennte Stufen** (`base` -> `Erhöht` ->
  `Boost`, ELEC separat als Notfall). Grundlage: Code-Analyse + 10 Tage Verlaufsdaten
  einer realen HP200M7-F9.
  - **Solar-Boost-Stufe entfernt** (AP1): In der Praxis-Konfiguration war ihr Ziel
    identisch mit Erhöht (`min(pv_temp_high, 65) == pv_temp_normal`) – eine wirkungslose
    Stufe. `CONF_PV_SOLAR_BOOST`/die zugehörige Number-Entität entfallen.
  - **Boost ist jetzt eine Leistungssenke, keine eigene Temperaturstufe** (AP2): Die
    Zieltemperatur bei Boost ist dieselbe wie bei Erhöht. `pv_temp_high` bleibt nur noch
    für das Executor-Programm relevant.
  - **Strikte Bezugsvermeidung für den Heizstab** (AP3, der inhaltliche Kern): Der
    Überschusssensor ist einspeisungsbasiert – der Heizstab senkte beim Einschalten
    seinen eigenen Messwert und taktete dadurch potenziell mit der doppelten
    Entprellzeit. Neu: `verfügbar = roher Überschuss + (Heizstab an ? P_heizstab : 0)`,
    macht das Signal invariant gegen die eigene Schalthandlung. `pv_high` bekommt dadurch
    eine einzige, klare Bedeutung (Nennleistung + Reserve, Default jetzt **1600 W** statt
    1550 W) und wird laufzeitgeklemmt, falls die Konfiguration das unterschreitet. Neue
    Optionen `pv_heater_power` (Nennleistung, Default 1500 W) und optional
    `pv_power_entity` (Geräte-Gesamtleistung, für eine gemessene statt geschätzte
    Heizstableistung). Zusätzlich **asymmetrische Entprellung**: Einschalten weiter mit
    voller Entprellzeit (Schutz gegen Sensor-Ausreißer bis 13 kW, real belegt),
    Ausschalten sofort (ein Poll) – kein Bezug soll entstehen, während der Überschuss
    schon unter der Schwelle liegt.
  - **Modusführung ECO/AUTO** (AP4): `base` schreibt jetzt aktiv ECO, `Erhöht`/`Boost`
    aktiv AUTO (statt sich auf das geräteeigene ECO-Zeitfenster zu verlassen). Harte
    Invariante: AUTO nur mit Sollwert ≤ 65 °C (oberhalb zieht das Gerät laut Datenblatt
    selbsttätig den Heizstab) – mit Boost == Erhöht-Ziel konstruktiv erfüllt. Tritt
    zurück, wenn Legionellen-Schutz oder Notheizung den Modus besitzen.
  - **ELEC raus aus der PV-Eskalation** (AP5): Reg 1 ist ein Modus-*Wert*, kein Bitfeld –
    "ELEC als Bit schalten" gibt es nicht. ELEC ist jetzt ausschließlich eine
    Notfall-Option in `emergency.py` (neue Option `emergency_mode`: `auto` [Standard] |
    `elec`). Alte `pv_escalation: elec`-Konfigurationen werden automatisch auf `boost`
    migriert.
  - **Tagesplan: ein Lauf, Nachtabsenkung, Verdichterschonung** (AP6): Neuer
    überschussgetriebener **Tages-Kaltstart** (`pv_coldstart`, Default 500 W) ergänzt den
    fixen Morgen-Start – beide teilen sich ein Tageskontingent (`pv_max_starts`, Default
    1: "möglichst ein Lauf/Tag"). Der Anti-Takt-Guard gilt jetzt für **jede** Anhebung bei
    stehender WP, nicht mehr nur für den Morgen-Start. Endet ein Zyklus, fällt der
    Sollwert **sofort** auf die Basis-Zieltemperatur zurück (auch mitten am Tag) – der
    Tagesplan bleibt so verbindlich. Neue **Nachtabsenkung** (`pv_night_floor`, Default
    45 °C): ab dem Rückfall bis zum nächsten Start ein Sollwert-Boden statt der
    Basis-Zieltemperatur, damit das Gerät nicht mehr ohne Sonne in die Nacht nachheizt
    (belegt: Nachheizung um 4 Uhr ohne jeden Überschuss). Der harte Boden bleibt
    unverändert die Notheizung (kritische Temperatur).
  - **PV-Status kennt nur noch** `off` / `base` / `normal` (Erhöht) / `boost` / `manual` /
    `held` – `solar_boost` und `high_elec` entfallen, `high_boost` heißt jetzt `boost`.

## [1.15.0] - 2026-08-11
- **Stufen folgen jetzt der echten Gerätegrenze (65 °C WP / 75 °C mit Heizstab).**
  Aufbauend auf der in 1.14.1 dokumentierten Datenblatt-Angabe:
  - **Normal- und Erhöht-Zieltemperatur sind auf 65 °C begrenzt** (Auswahl im Dialog und
    an den `number`-Entitäten) — diese Stufen muss der **Verdichter allein** erreichen.
  - **Die Boost-Zieltemperatur bleibt bis 75 °C wählbar** — nur dort hilft der Heizstab.
  - **Die Solar-Boost-Stufe zielt jetzt auf `min(Boost-Ziel, 65 °C)`** statt stur auf die
    Boost-Zieltemperatur. Vorher hätte die WP bei einem Boost-Ziel von 75 °C ein Ziel
    angesteuert, das sie **nie allein erreichen kann**.
  - Ergebnis ist eine saubere 4-Stufen-Kaskade, z. B. bei **50 / 60 / 75 °C**:
    `Normal 50 → Erhöht 60 → Solar-Boost 65 (WP allein an der Grenze) → Boost 75
    (Heizstab schiebt darüber)`. Beim Absenken fällt zuerst der Heizstab weg, dann Stufe
    für Stufe. Der Heizstab verbraucht damit **keine kWh mehr für eine Spanne, die der
    Verdichter auch geschafft hätte**.
- **Plausibilitätsprüfung der Zieltemperaturen:** Der Konfigurationsdialog weist
  `Erhöht ≤ Normal` und `Boost < Erhöht` jetzt mit einer verständlichen Meldung zurück,
  statt die Stufen stillschweigend kollabieren zu lassen (die Laufzeit-Klemmung in `pv.py`
  bleibt als zweites Netz bestehen).
- **Boost ist wieder das, was der Name sagt: WP + Heizstab gemeinsam.** Die in 1.14.0
  eingeführte Wartebedingung („Heizstab erst, wenn die WP ihre Grenze erreicht hat")
  entfällt — ab der Boost-Schwelle wird der deutliche Überschuss **direkt der laufenden
  WP zugeschaltet**, ohne Verzögerung. Damit ist die Stufenfolge durchgängig:
  **base** (Standard) → **Erhöht** (leichter Überschuss) → **Solar-Boost** (mehr
  Überschuss, WP allein bis 65 °C) → **Boost** (deutlicher Überschuss, WP + Heizstab bis
  75 °C). *Nur Heizstab (ELEC)* bleibt davon getrennt die Schnellaufheiz-/Notfall-Option
  bei **stehender** WP.
- **Negativpreis-Sensor mit neuer Rolle:** Ist er „an", greift **Boost bereits ab der
  Solar-Boost-Schwelle** statt erst ab der Boost-Schwelle (Einspeisung ist im Fenster
  unvergütet). Neu dokumentierter Vorbehalt: **nur mit dynamischem Stromtarif sinnvoll** —
  ein negativer Börsenpreis senkt den Einspeiseerlös, nicht automatisch den Bezugspreis;
  reicht der Überschuss nicht für den Heizstab (~1500 W), kommt der Rest aus dem Netz.

## [1.14.1] - 2026-08-11
- **Doku: Gerätegrenzen dokumentiert** (neu: [`docs/geraete-grenzen.md`](docs/geraete-grenzen.md)).
  Kernpunkt: Das Hersteller-Datenblatt der M7-Reihe nennt zwei **getrennte** Zeilen —
  **Einstellbereich *mit Heizstab* 35–75 °C** gegenüber **max. Temperaturausgabe *nur
  Wärmepumpe* 65 °C**. Der Bereich 65–75 °C ist also nur mit dem **1500-W-Heizstab**
  (COP ≈ 1) erreichbar; die geräteeigene Sterilisation heizt 1×/Woche auf 75 °C.
  Damit ist die **Boost-Zieltemperatur** praktisch auf **65 °C** zu
  setzen, sonst kann die Solar-Boost-Stufe (Verdichter allein) ihr Ziel nie erreichen.
  Empfohlene Staffelung **50 / 58–60 / 65 °C**; für den Legionellen-Schutz
  `legionella_bottom_min` **60 °C** statt 65 (Nachweis an der kältesten Schicht).
  Enthält außerdem Feldmessungen: 4 Monate Maximum 65 °C, und ein messbarer
  Kapazitätsabfall von ≈ 6,0 K/h (53→59 °C) auf ≈ 3,9 K/h (60→65 °C).
  Hinweise dazu jetzt auch im README (DE/EN) und als Kommentar an
  `DEFAULT_PV_TEMP_HIGH`. **Keine Verhaltensänderung** — reine Dokumentation.
- **Neu: `CLAUDE.md`** mit Architektur-Überblick, harten Regeln (kein zweiter Bus-Master,
  nur FC 0x10, eine Quelle der Wahrheit, `LIVE_OPTION_KEYS` statt Reload) und den
  Regelungs-Fallstricken, die in der Vergangenheit reale Fehler verursacht haben.

## [1.14.0] - 2026-08-11
- **Verdichter vor Heizstab („Solar-Boost"):** Der WP-Zyklus (Schicht 1, Coordinator) ist
  jetzt **3-stufig** — Normal → Erhöht → **Solar-Boost**. Über der neuen Schwelle
  **„Solar-Boost"** (Default 600 W, konfigurierbar) klettert der Zyklus — weiterhin nur bei
  bereits laufender WP (Piggyback, kein zusätzlicher Kaltstart) — selbst bis auf die
  **Boost-Zieltemperatur** (Default 75 °C), rein über den Verdichter. Der **Heizstab**
  (Schicht 2, Variante *Boost*) schaltet erst zu, wenn die WP diese Stufe **bereits selbst
  erreicht** hat und weiterhin genug Überschuss übrig ist; bisher sprang er beim
  Überschreiten der Boost-Schwelle sofort mit an. Hintergrund: Der Heizstab wandelt
  Überschuss 1:1 um (COP ≈ 1), der Verdichter erreicht dasselbe Ziel mit COP i. d. R. 3–4×
  — und der von der WP nicht gezogene Überschuss bleibt (vergütet) einspeisbar.
  *Nebenwirkung: Der Heizstab startet dadurch bis zu zwei Entprellzeiten später — gewollt.*
  **Absenken** erfolgt jetzt schrittweise über die mittlere Stufe (Solar-Boost → Erhöht →
  Normal). **ELEC** (Heizstab bei stehender WP, Dump nach dem Tageszyklus) bleibt
  unverändert. Neuer Diagnose-Zustand **„Solar-Boost (nur WP)"** im Status-Sensor.
- **Optionaler Negativpreis-Sensor:** Neues (leer lassbares) Feld für einen
  `binary_sensor`/`input_boolean`, der die aktuelle Viertelstunde als Negativ-/Null-Preis
  kennzeichnet (Solarspitzengesetz/§51 EEG; z. B. eigenes Template über Tibber/aWATTar/
  Nordpool — die Integration berechnet den Preis nicht selbst). Ist er „an", darf der
  Heizstab schon **vor** Erreichen der Solar-Boost-Stufe zuschalten: Einspeisung ist in dem
  Fenster ohnehin unvergütet, und der schneller volle Speicher lässt später am Tag mehr
  **vergüteten** Überschuss übrig. Leer = unverändertes Verhalten.
- **PV-Schwellen direkt auf der Geräteseite:** Zieltemperaturen (Normal/Erhöht/Boost) und
  Überschuss-Schwellen (Halte/Solar-Boost/Heizstab) gibt es zusätzlich als eigene Entitäten
  (`number.haier_hwhp_pv_*`, Kategorie *Konfiguration*) — dieselbe Quelle wie der
  „Konfigurieren"-Dialog, nur ohne Umweg über den mehrstufigen Dialog. Die
  Zieltemperaturen erscheinen auch im **Executor**-Modus (das Programm-Select nutzt sie),
  die Watt-Schwellen nur im **Coordinator**-Modus. Sie bleiben auch bei Modbus-Störung
  bedienbar.
- **Kein Reload mehr bei reinen Schwellen-Änderungen:** Diese Werte liest die PV-Steuerung
  ohnehin bei jedem Poll frisch; ein Reload war unnötig und **schädlich** — er verwarf
  interne Besitzstände ohne Persistenz und konnte dadurch das **Boost-Bit dauerhaft gesetzt**
  bzw. das Gerät **in ELEC hängen** lassen, den manuellen Sollwert-Schutz vergessen und
  einen laufenden Legionellen-Lauf abbrechen. Änderungen an diesen Schwellen laufen jetzt
  reload-frei; alle anderen Options-Änderungen laden weiterhin normal neu.
- **Robustheit gegen verdrehte Schwellen:** Zieltemperaturen und Überschuss-Schwellen werden
  intern in eine gültige Reihenfolge geklemmt, und ein Sicherheitsventil verhindert, dass
  eine Konfiguration, in der die Leiter den Deckel nie erreicht, den Heizstab **dauerhaft
  aussperrt**.
- Dashboard: Temperatur-Diagramm reicht jetzt bis **80 °C** (vorher 60 °C — der Sollwert
  klippte bereits bei 65 °C).

## [1.13.2] - 2026-08-10
- **Config-Änderung unterbricht keinen laufenden PV-Zyklus mehr:** Jede
  Options-Änderung lädt die Integration komplett neu, wodurch auch die
  PV-Steuerung (Coordinator-Modus) neu startet. Bisher hat sie dabei den
  vorgefundenen Sollwert anhand der (ggf. gerade geänderten) Zieltemperaturen
  neu einsortiert — reduzierte man z. B. die Normaltemperatur, während gerade
  ein Erhöht-Zyklus lief, wurde dieser **mitten im Lauf** auf den neuen,
  niedrigeren Wert abgesenkt statt zu Ende zu fahren. Der beim Reload
  vorgefundene Sollwert wird jetzt unverändert übernommen; läuft die WP zu dem
  Zeitpunkt bereits, bleibt er für den **gesamten Rest dieses Laufs** stehen —
  eine (ggf. neue) Config greift erst normal, sobald die WP wieder aus ist.
  Neuer Zwischenzustand **„Laufender Zyklus gehalten"** im Diagnose-Sensor
  „PV-Regelung Status".

## [1.13.1] - 2026-08-10
- **Manueller Sollwert-Eingriff (PV-Coordinator) wird jetzt zuverlässig erkannt:**
  Die seit v1.12.0 bestehende „manueller Eingriff wird respektiert"-Erkennung
  griff nicht, wenn die PV-Steuerung seit dem letzten Neustart/Reload noch nie
  selbst einen Sollwert geschrieben hatte (z. B. weil der Sollwert ohnehin schon
  beim PV-Ziel stand). In dem Fall blieb die interne Baseline (`_last_written`)
  dauerhaft leer, wodurch der **allererste** manuelle Eingriff (Display/HA) nicht
  als „manuell" galt und beim nächsten Poll-Zyklus (Default 5 s, oft konfiguriert
  auf mehr) **stillschweigend überschrieben** wurde – beobachtet als: Sollwert
  manuell erhöht, WP läuft kurz an, dann schreibt die PV-Steuerung sofort wieder
  auf ihr eigenes Ziel zurück, WP geht wieder aus. Die Baseline wird jetzt beim
  ersten Auswerten nach dem Start/Reload aus dem aktuellen Register-Sollwert
  gesetzt, sodass auch der erste manuelle Eingriff korrekt erkannt und bis zum
  nächsten Morgen-Start in Ruhe gelassen wird.

## [1.13.0] - 2026-07-30
- **Legionellen-Schutz (periodische thermische Desinfektion):** Neue optionale
  Funktion nach dem **Watchdog-Prinzip** – überwacht wird nur die eine
  sicherheitsrelevante Größe: *wie lange ist die letzte vollständige Durchheizung
  her?* Erreicht der Speicher nicht innerhalb des Intervalls (Default **7 Tage**)
  am **Boden** (`Tank unten`, kälteste Schicht) die Zieltemperatur, wird ein
  Desinfektionslauf erzwungen: Sollwert temporär auf **65 °C**, bevorzugt im
  **ECO-Fenster** (Default 10–18 Uhr) effizient mitheizend, mit Eskalation auf
  **AUTO**, damit das Ziel garantiert erreicht wird (**kein Timeout/Abbruch** –
  der Lauf endet nur bei nachgewiesenem Erfolg). Erfolg = `Tank unten` hält die
  Nachweis-Schwelle (Default 60 °C) für die Haltezeit (Default 30 min); danach
  wird der vorherige Sollwert/Modus wiederhergestellt.
  - **Selbst-Reset:** Wird der Speicher zwischendurch ohnehin voll durchgeheizt
    (z. B. PV-Boost auf 65/75 °C), zählt das als Desinfektion und der Timer
    springt zurück – im Alltag mit täglicher Nutzung läuft also kaum ein
    Extra-Zyklus, der Schutz greift v. a. bei Stagnation (Urlaub).
  - **Neuer Diagnose-Sensor** „Legionellen-Schutz" (`sensor.haier_hwhp_legionella_status`):
    Geschützt / Fällig / Desinfektion läuft / Haltephase, plus Attribute (letzte
    Volldurchheizung, Tage seither, nächste Fälligkeit, Tank unten, Ziel).
  - **Koordination:** Während eines Laufs pausiert die PV-Sollwert-Regelung und
    die Notheizung tritt zurück (kein Schreibkonflikt); danach übernehmen sie
    wieder normal. Persistiert (letzte Volldurchheizung übersteht HA-Neustarts).
  - Alles im „Konfigurieren"-Dialog einstellbar (Intervall, Ziel, Nachweis-
    Schwelle Tank unten, Haltezeit, bevorzugtes Fenster). **Verbrühgefahr:** bei
    65 °C ein thermostatisches Mischventil vorsehen.

## [1.12.2] - 2026-07-30
- **Notfall-Nachheizung erreicht jetzt die Zieltemperatur:** Die Rück-Schwelle
  `recover` (Standard 48 °C) wurde als fester Absolutwert ausgewertet – unabhängig
  vom Sollwert. Lag sie *unter* dem Sollwert (z. B. 48 °C bei Sollwert 50 °C bzw.
  60 °C in der PV-Regelung), gab die Notheizung schon **vor** Erreichen der
  Zieltemperatur von AUTO an ECO zurück – und zwar genau in die **ECO-Totzone**
  (knapp unter dem Sollwert, aber über der geräteinternen Wiedereinschaltschwelle).
  ECO sprang dann **trotz offenem Zeitfenster** nicht wieder an, die Wärmepumpe
  blieb aus und das Warmwasser kühlte über Stunden aus (beobachtet: Rückschaltung
  bei 48 °C mitten im 10–18-Uhr-Fenster, danach Absinken bis ~32 °C). Die
  Rück-Schwelle wird jetzt nie unter den aktuellen Sollwert (Reg 6) gelegt
  (`max(recover, Sollwert)`), sodass die Notheizung bis mindestens zur
  Zieltemperatur in AUTO nachheizt. `recover` bleibt als eigenes Feld erhalten und
  wirkt unverändert, sobald es ≥ Sollwert konfiguriert ist.

## [1.12.1] - 2026-07-20
- **COP/Energie stürzt nach Zähler-Aussetzer nicht mehr ab:** Kehrte ein externer
  Strom-/Wärmezähler aus `unavailable` mit einem minimal kleineren (gerundeten)
  Wert zurück — z. B. `547.315837` → `547.315` —, wertete die interne
  Delta-Akkumulation diesen winzigen Rückschritt fälschlich als **Zähler-Reset**
  und rechnete den **gesamten Zählerstand** als Verbrauch ein. Ein einzelner
  0,0008-kWh-Blip blähte so die Strom-Eimer um mehrere hundert kWh auf und ließ
  den COP (Monat/Jahr) auf physikalisch unmögliche Werte (< 1) einbrechen. Ein
  Rückschritt gilt jetzt — wie in HA für `total_increasing` üblich — erst ab
  über 10 % Einbruch als echter Reset; kleinere Rückschritte (Rundung, Rückkehr
  aus „nicht verfügbar", Mess-Jitter) werden als 0 verworfen.
- **Einmalige Neu-Baseline:** Bereits verfälschte Monats-/Jahres-/Gesamt-Eimer
  werden beim ersten Start dieser Version einmalig aus den (sauberen) Quell-
  Statistiken bzw. Geräteregistern neu geseedet, sodass COP und Energiewerte
  sich sofort erholen. Der bestehende Dienst `haier_modbus.reset_energy_statistics`
  bereinigt zusätzlich den Ausreißer in der Langzeitstatistik der Gesamt-Zähler
  (Energie-Dashboard / „Energie pro Tag").

## [1.12.0] - 2026-07-10
- **Manueller Temperatur-Eingriff wird respektiert:** Ändert man die Solltemperatur
  von Hand — am Gerätedisplay oder über HA — überschreibt die PV-Steuerung
  (Coordinator-Modus) sie nicht mehr sofort zurück. Der Eingriff gilt **bis zum
  nächsten Morgen-Start**, dann übernimmt die Regelung wieder. Erkannt wird jeder
  Wert, der von der PV-Steuerung nicht selbst geschrieben wurde (Display **und** HA).
  Die Heizstab-/Boost-Schicht läuft weiter — nur der Sollwert bleibt in Ruhe. Der
  Diagnose-Sensor „PV-Regelung Status" zeigt währenddessen `Manueller Eingriff`.
- **PV-Regelungsstufen umbenannt** in **Normal / Erhöht / Boost** (vorher
  Grund / Normal / Hoch): betrifft die Anzeigetexte des Diagnose-Sensors
  „PV-Regelung Status" (`Boost` bzw. `Boost (ELEC)` für die beiden Heizstab-
  Mechaniken) sowie die Zieltemperatur-Felder im Options-Dialog
  („Normal-/Erhöht-/Boost-Zieltemperatur"). Interne Zustände/Keys und die
  Executor-Programme (`select`) bleiben unverändert.

## [1.11.1] - 2026-07-03
- **Fehlercode als Klartext:** Der Sensor „Fehlercode" zeigt jetzt statt der rohen
  Registerzahl (z. B. `0`) einen lesbaren Text — `Kein Fehler` bzw. `E3 – Tank-
  Temperaturfühler: Kurzschluss/Unterbrechung`. Anzeige-Code (`code`) und Rohwert
  (`raw`) bleiben als Attribute erhalten, damit Automationen sprachunabhängig darauf
  triggern können. Icon wechselt fehlerfrei→Fehler. Entity-ID unverändert.

## [1.11.0] - 2026-06-28
- **PV-Steuerung mit Betriebsmodi** statt Bool-Haken: **Aus / Coordinator / Executor
  (HEMS-Client)** (Dropdown „PV-Modus"). Zweistufiger Dialog: erst der Modus, dann
  genau die Felder des gewählten Modus.
  - **Coordinator:** Integration regelt selbst nach **rohem** PV-Überschuss
    (`sensor.pv_uberschuss_watt`).
  - **Executor:** neue Entität `select.haier_hwhp_pv_program`
    (Aus/Grund/Überschuss/Boost) — ein externes HEMS (z. B. evcc) triggert die Programme;
    `pv.py` regelt nicht.
  - **Zweischichtige Regelung (gegen Takten):**
    - *WP-Zyklus* (Sollwert Grund↔Normal): fixer **Morgen-Start** (Default 10:00) als
      **einziger Kaltstart**/Tag; tagsüber Anhebung auf Normal **nur bei laufender WP**
      (Piggyback, über der **Halte-Schwelle** 50 W) → keine kurzen Nachmittags-Kaltstarts
      mehr. **Absenken** nach Entprellung (5 min), solange auch der Heizstab aus ist.
    - *Heizstab* (ad-hoc ab **Hoch-Schwelle**, **stoppt nie die WP**): **Boost** nur bei
      laufender WP, **ELEC** nur bei stehender WP (Dump nach dem Tageszyklus, danach zurück
      auf ECO + Grund-Sollwert). Geht der Überschuss weg, fällt nur der Heizstab weg
      (Sollwert Hoch→Normal/Grund); die WP läuft unverändert weiter.
    - Hoch-Schwelle-Default **1550 W** (Heizstab ~1500 W + Puffer); kein „Wiederanlauf"
      mehr (durch Piggyback ersetzt).
  - **Neuer Live-Status:** Diagnose-Sensor **„PV-Regelung Status"**
    (`sensor.haier_hwhp_pv_status`) — Aus / Grund / Normal (Piggyback) / Hoch + Boost /
    Hoch + ELEC, plus Attribute (Überschuss, Sollwert, WP läuft, Heizstab an). Im
    mitgelieferten Dashboard als **PV-Sektion** (Status-Kachel + Überschuss + Logbuch-
    Verlauf der Sollwert-Wechsel).
  - Entfernt: „verfügbar"-Modell mit BWWP-Leistungssensor + Hysterese (`pv_bwwp_sensor`,
    `pv_normal`, `pv_hysteresis`). **Migration:** alter Haken „an" → Coordinator, sonst Aus;
    alte Wiederanlauf-Schlüssel (`pv_reraise_threshold`/`pv_reraise_enabled`) werden entfernt.
  - `CONF_PV_HIGH`-Default 1500 → **1550 W** (jetzt Roh-Überschuss = Heizstab-Schwelle).
- Behoben: wiederkehrendes „Removing unknown panel haier-bwwp"-WARNING bei jedem Start
  (das alte Legacy-Panel wird nur noch entfernt, wenn es wirklich registriert ist).
- evcc-/HEMS-Anbindung (Executor) mit Beispiel-Automation: [`docs/pv-executor-evcc.md`](docs/pv-executor-evcc.md).

## [1.10.6] - 2026-06-26
- Eigenes Integrations-Icon mitgeliefert (`custom_components/haier_modbus/brand/`); HA 2026.3+
  lädt lokale Brand-Bilder bevorzugt — kein `home-assistant/brands`-PR mehr nötig.

## [1.10.5] - 2026-06-26
- PV-Hochstufe standardmäßig **75 °C** (Geräte-Maximum, Reg 6), zuvor 70.

## [1.10.4] - 2026-06-26
- Doppelte Erklärung bei der Notfall-Nachheizung entfernt (Feld-Labels gekürzt).

## [1.10.3] - 2026-06-26
- PV-Eskalation als **ein Dropdown** (Keine / Boost / Nur Heizstab) statt zwei sich
  widersprechender Haken; einmalige Options-Migration.

## [1.10.2] - 2026-06-26
- Doku/Hinweis: PV-Steuerung setzt externe **Watt-Sensoren** voraus; BWWP-Leistungssensor
  von „optional" auf „empfohlen".

## [1.10.1] - 2026-06-26
- COP-Quellenwahl vereinfacht: ergibt sich aus der gewählten Zähler-Entität
  (leer = integriertes Modbus-Register) — die zwei Quellen-Dropdowns entfallen; einmalige Migration.
- `pv.py` schreibt **HA-Logbuch-Einträge** bei jedem Stufenwechsel.

## [1.10.0] - 2026-06-26
- PV-Überschuss-Steuerung **in die Integration konsolidiert** (`pv.py`): „verfügbarer
  Solarstrom"-Modell (PV + WP-Aufnahme) mit Hysterese + Anti-Takt, komplett im
  „Konfigurieren"-Dialog einstellbar. Mitgelieferter PV-**Blueprint entfernt**.

## [1.9.0] - 2026-06-26
- PV-Blueprint überarbeitet: dynamisches „verfügbarer Solarstrom"-Modell + Hysterese +
  **Anti-Kurztakt-Schutz** (Mindest-Stillstand + Piggyback). Fix: kaputter `!input`-Trigger
  im Blueprint. (Kumulativ aus den Zwischenständen 1.7.2/1.8.0.)

## [1.7.1] und früher (≤ 2026-06-25)
- Siehe die [GitHub-Releases](https://github.com/st03psn/haier-modbus/releases) (u. a. v1.7.1
  Log-Spam-Filter, v1.7.0 Auto-Install card-mod, v1.6.x dynamisches Quellen-Icon, COP/JAZ-Akkumulator).
