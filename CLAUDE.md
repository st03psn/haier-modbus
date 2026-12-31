# CLAUDE.md

Arbeitshinweise für Claude Code in diesem Repository.

## Projekt

Home-Assistant-Custom-Integration (HACS) für **Haier Brauchwasserwärmepumpen der
M7-Familie** (HP200/250M7-F9 und HP200/250M7C-F9 mit Wärmetauscher; HP160/260 in `const.MODELS`, aber in Haier-Unterlagen nicht auffindbar – s. `docs/m7-modelle.md`; M8 HP80/110/150M8-9 seit 2.2.0 als „ungetestet“ wählbar, s. #37) über **Modbus RTU→TCP**. Sprache im Code, in Kommentaren,
Doku und Commits: **Deutsch**.

## Aufbau

```
custom_components/haier_modbus/
  coordinator.py   Block-Read (Reg 1..90) je Intervall + Schreibzugriffe; hält die Controller
  modbus_client.py Client je Verbindungsart (TCP-Konverter / seriell RTU / serielle URL über serialx,
                   z. B. ESPHome Serial Proxy) + Slave-ID-Parametername
  pv.py            PV-Überschuss-Regelung (nur Coordinator-Modus) – 2 Schichten
  emergency.py     Notfall-Nachheizung ECO→AUTO bei kritischer Wassertemperatur
  legionella.py    Legionellen-Watchdog (periodische thermische Desinfektion)
  visit.py         Besuchsmodus (tägliche Ladung auf Besuchstemperatur, Nachricht bei knappem Warmwasser)
  energy.py        Energie-Akkumulator + COP/JAZ (Registerwärme roh gespeichert, Korrektur beim Auslesen)
  heat_factor.py   Korrekturfaktor des Wärmeregisters, im Betrieb ermittelt (#27; ohne HA-Abhängigkeit)
  config_flow.py   Setup-Assistent + Options-Flow (alles über die UI)
  number/sensor/select/switch/binary_sensor/time/datetime/water_heater.py   Entitäten
  dashboard.py     Registrierung des mitgelieferten Storage-Dashboards + Dienst rebuild_dashboard
  dashboard_layout.py  Layout (Platzhalter @E:…@ für Entitäten, §…§ für de/en-Texte);
                       Speicher-Grafik = button-card-JS aus _tank_js/coil_markup, Tipp→Verlauf via _JS_MI
  const.py         Register-Karte, Options-Keys, Defaults
tests/               Simulation der Regelung (alle Controller) und Wärmekorrektur ohne HA
docs/
  register-map.md     Modbus-Register (Quelle: Hersteller-PDF im selben Ordner)
  geraete-grenzen.md  Temperatur-/Leistungsgrenzen des Geräts – VOR Regelungsarbeit lesen
  fault-codes.md      Fehlercode-Tabelle
  pv-executor-evcc.md HEMS-Anbindung (evcc)
  m7-modelle.md       Modelle/Varianten (…M7C-F9 = Wärmetauscher), externe Wärmequelle, Quellen
  images/models/      eigene SVG-Geräteabbilder (erzeugt von tools/gen_model_svgs.py)
tools/gen_model_svgs.py  Generator der Einzelbilder (nutzt dashboard_layout.coil_markup)
```

Die vier Controller werden vom Coordinator je Poll in dieser Reihenfolge ausgewertet: Legionellen
(besitzt bei aktivem Lauf Sollwert und Modus), Besuchsmodus (`visit`, besitzt beides im
Besuchszeitraum), PV, Notheizung. Wer schreibt, tritt zurück, wenn ein höher priorisierter
Controller aktiv ist.

**Auswertungsreihenfolge ≠ Rangfolge für Reg 1 (Modus).** Für den geschriebenen Wert gilt
`legionella > visit > emergency > pv` (im Besuch lädt das Gerät täglich in AUTO, sonst gilt Normal/ECO, die
Notheizung pausiert; den Heizstab schaltet nie `visit`, nur `pv._heater_assist` bei Überschuss) — Notheizung wird zwar zuletzt ausgewertet, hat damit aber
je Poll das letzte Wort über Reg 1: `pv._apply_mode` tritt zurück, wenn `emergency.active`
gilt, `emergency` selbst kennt PV dagegen nicht und schreibt unabhängig vom PV-Zyklus,
sobald die Kritisch-Schwelle unterschritten ist. Bewusst so belassen (Entscheidung
09/2026, s. `docs/`-Review v1.18.0): kritische Wassertemperatur schlägt PV-Optimierung.
Ein Kaltstart-Sollwert während eines aktiven Notheizungslaufs wird seit v1.18.0 (W5)
zusätzlich unterdrückt, damit die Notheizung den Rückschalt-Zielwert nicht ungewollt
selbst anhebt (`recover_at = max(recover, Sollwert)`).

## Harte Regeln

1. **Kein zweiter Bus-Master.** Alles läuft über den Coordinator; niemals parallel per YAML
   `modbus:` auf dasselbe Gerät schreiben.
2. **Schreiben nur mit FC 0x10** (`write_registers`). Das Gerät weist FC 0x06 mit Ausnahme
   `0x86` zurück — siehe `docs/register-map.md`.
3. **Register-Grenzen ≠ Gerätegrenzen.** Reg 6 nimmt 35–75 °C an (`SET_TEMP_MAX`), der
   Verdichter erreicht aber nur **65 °C** (`WP_MAX_TEMP`); darüber arbeitet ausschließlich
   der 1500-W-Heizstab. Das Datenblatt führt beides als getrennte Zeilen — Belege in
   `docs/geraete-grenzen.md`. Konsequenz im Code: Stufen, die der **Verdichter allein**
   fahren muss (Normal/Erhöht, Solar-Boost-Ziel), sind auf `WP_MAX_TEMP` zu begrenzen;
   nur die Heizstab-Stufe darf bis `SET_TEMP_MAX`. Bei jeder Arbeit an Zieltemperaturen
   prüfen, in welche der beiden Klassen ein Wert gehört.
4. **Eine Quelle der Wahrheit.** Einstellungen leben in `entry.options`. Neue
   Bedien-Entitäten sind Fassaden darauf, kein Parallelspeicher.
5. **Kein Reload für Laufzeit-Optionen.** Keys in `LIVE_OPTION_KEYS` (`const.py`) werden von
   `pv.py` je Poll frisch gelesen; `_async_update_listener` überspringt dafür den Reload.
   **Grund:** Ein Reload baut die Controller neu und verwirft In-Memory-Besitzstände ohne
   Persistenz (`_boost_applied`, `_prev_mode`, `_manual_hold`, `emergency._forced`,
   `legionella._saved_setpoint`). Folge sonst: Boost-Bit bleibt dauerhaft gesetzt bzw. das
   Gerät hängt in ELEC (COP ≈ 1). Wer eine Option ergänzt, die nur zur Laufzeit gelesen wird,
   nimmt sie in `LIVE_OPTION_KEYS` auf.
6. **Übersetzungen dreifach pflegen:** `translations/de.json`, `translations/en.json` und
   `strings.json` (Letztere spiegelt die englische Fassung). Config-/Options-Flow-Felder
   stehen in **zwei** Blöcken je Datei (`config.step.pv_details` **und** `options.step.pv`) —
   `hassfest` prüft die Vollständigkeit. Seit 2.0.0 liegen PV-Feinfelder in einklappbaren
   Abschnitten (`sections.battery|heater|timing.data`), die Optionen sind ein Menü
   (`options.step.init.menu_options` → Schritte `connection`, `energy`, `pv_mode`/`pv`,
   `protection`, `dashboard`). Dashboard-Texte stehen nicht in den JSON-Dateien, sondern
   in `dashboard_layout._TEXT` (de/en).
7. **Versionierung:** Feature = 2. Stelle, Bugfix = 3. Stelle (`CHANGELOG.md`-Kopf).
   Hauptversion (1. Stelle) bei großen Umbauten, die Nutzer bemerken oder nachziehen
   müssen (z. B. 2.0.0: neues Dashboard, neuer Einrichtungs-/Options-Ablauf, höhere
   HA-Mindestversion). `manifest.json` und CHANGELOG immer gemeinsam anheben; die
   HA-Mindestversion steht in `hacs.json`.

## Regelungslogik – Fallstricke

Diese Punkte haben in der Vergangenheit reale Fehler verursacht:

- **Piggyback-Prinzip:** Der Sollwert wird tagsüber **nur bei bereits laufender WP**
  angehoben — der einzige Kaltstart pro Tag ist der Morgen-Start. Jede neue Stufe muss den
  `running`-Guard erben.
- **`_wp_target` wird aus dem *rohen* Register gebootstrappt** (beliebiger Wert 35–75, nicht
  zwingend eine Stufe). Stufen-Vergleiche deshalb **explizit** formulieren, nie per `else`
  auffangen — sonst landet ein Zwischenwert in einem Zweig ohne `running`-Guard und löst
  einen Kaltstart auf Maximum aus.
- **Schwellen werden nirgends gegeneinander validiert** (der Options-Flow hat keine
  Cross-Field-Validierung, die Number-Entities ändern je ein Feld einzeln). `pv.py` klemmt
  sie deshalb beim Einlesen und hat ein Sicherheitsventil (`ladder_reaches_ceiling`), damit
  eine verdrehte Konfiguration den Heizstab nicht dauerhaft aussperrt.
- **Schichtreihenfolge:** Schicht 1 (WP-Stufen) läuft **vor** Schicht 2 (Heizstab), damit
  dessen Deckel-Gate den Stand desselben Zyklus sieht.
- **Nie unter der Normal-Zieltemperatur zurückschalten:** 65/AUTO → 50/ECO stoppt den Verdichter
  sofort, und das ECO-Programm startet erst wieder bei Tank oben ≤ Soll − 5 K. Beides gemessen,
  s. `docs/geraete-grenzen.md` („Startverhalten“). `holding_base` in `pv.py` verhindert das.
- **Nachheizen (`_GOAL_RESERVE_K`)** öffnet das Tagesziel höchstens einmal am Tag erneut. Energie geht
  vor Komfort (Nutzervorgabe 12/2026): Schwelle nicht senken, ohne es am Verlauf nachzurechnen.
- **Tagesziel (`pv_goal_*`):** Der Selbststart des Geräts wird nur erkannt, nie gesteuert. Läuft
  ein eigener Zyklus dafür, steht das in `_goal_run` (persistiert) – sonst hielte `_hold_run` nach
  einem Neustart 65 °C bis zum Laufende, auch aus dem Netz.
- **Akku-Vorrang (`_effective_surplus`)** liefert zwei Werte: WP-Stufen und Heizstab. Unter der
  Normal-Zieltemperatur und bei Netzladung rechnen die WP-Stufen (auch der Kaltstart) mit dem
  rohen Überschuss, der Heizstab nie. Netzladung wird aus Ladung > Überschuss erkannt; einzelne
  Ausreißer sind normal, weil die Sensoren versetzt melden.
- **Heizstab automatisch nur mit PV-Überschuss** (Nutzervorgabe 12/2026), sonst nur von Hand über
  den Boost-Schalter; ein fremd gesetztes Boost-Bit nie löschen. Ausnahme ist die bewusst gewählte
  Notheizung „ELEC“.
- **Entprellung:** ein gemeinsamer `_debounced()`-Mechanismus für alle Stufen; jeder
  Stufenwechsel braucht die volle Entprellzeit.

## Dashboard-Grafik – Fallstricke

- **Keine Haier-Fotos mitliefern** (urheberrechtlich geschützt, s. `docs/m7-modelle.md`);
  eigene Zeichnung oder ein Nutzerbild per Option (`/local/…`, Regex `IMAGE_URL_RE`, landet
  in einem JS-String).
- **SVG-IDs eindeutig halten:** Verlauf/Clip-Pfad je Bauform suffixen, der von Live-Werten
  abhängige Verlauf zusätzlich je Darstellung (`${gu}`) – sonst übernimmt eine zweite Karte
  desselben Modells die Werte der ersten.
- **Rohrschlange nach Modell** (`MODELS_WITH_COIL`), nicht nach Solar-/Kessel-Sensoren: Die
  sind bei Bestandsinstallationen teils aktiv, obwohl kein Register verbaut ist.
- **Grafik-Variante** (`dashboard._variant`: Bauform, Rohrschlange, Bild) wird in der
  Layout-Meta gespeichert; ändert sie sich, bekommt ein angepasstes Dashboard den
  Reparatur-Hinweis `dashboard_variant_update`.
- Tipp→Verlauf (`_JS_MI`) stoppt Pointer-/Maus-/Touch-Ereignisse, damit die Karten-Aktion
  nicht zusätzlich auslöst. In Inline-Handlern `arguments[0]` statt `event` verwenden: In
  SVG-Elementen heißt der Parameter in Chrome/Edge `evt`, `event` ist dort undefined (v2.4.1).
- Prüfen ohne HA: `build_layout` per `importlib` laden, die custom_fields in Node mit
  gestubbten `states` ausführen und mit dem vorinstallierten Chromium rendern.

## Testen

CI fährt nur `hassfest` + HACS-Validierung. Die Regelung wird lokal in
`tests/` simuliert: echte Logik, gestubbtes HA, einfaches Gerätemodell. `test_modbus_client.py`
braucht `pip install pymodbus serialx` und wird sonst übersprungen.
Vor jedem Commit mindestens:

```bash
python -m py_compile custom_components/haier_modbus/*.py
python -m unittest discover tests
python -c "import json;[json.load(open(f'custom_components/haier_modbus/{f}',encoding='utf-8')) for f in ['manifest.json','strings.json','translations/de.json','translations/en.json']]"
```

Regelungsänderungen brauchen dort ein Szenario (Überschuss-Rampe, Entnahme, Neustart mitten
im Lauf …) — das hat mehrere Fehler vor dem Merge gefunden.

Ist eine Home-Assistant-MCP-Verbindung verfügbar, sind **echte Verlaufsdaten** das beste
Beweismittel für Regelungsfragen (Historie/Statistik der Temperatur-, Modus- und
Status-Entitäten). Erst messen, dann schlussfolgern.

## Git

Entwicklung auf einem `claude/*`-Branch, Draft-PR, CI abwarten, nach Freigabe squash-mergen.
Ist der Branch bereits gemergt, für Folgearbeit **frisch von `main` aufsetzen**
(`git checkout -B <branch> origin/main`), nicht auf gemergter Historie weiterbauen.

> **Symptom, wenn das vergessen wird: die CI startet gar nicht.** Nach einem
> Squash-Merge liegen dieselben Änderungen doppelt vor (einzeln auf dem Branch,
> gesquasht auf `main`) → der PR wird `mergeable_state: "dirty"`, und GitHub führt
> `pull_request`-Workflows nicht aus, weil der Merge-Commit nicht berechenbar ist.
> Es erscheinen **null Check-Runs** – das sieht wie ein CI-Ausfall aus, ist aber ein
> Konflikt. Prüfen mit `pull_request_read method=get` (Feld `mergeable_state`), nicht
> nur mit `get_check_runs`. Reparatur: Branch von `origin/main` neu aufsetzen und die
> eigenen Commits per `git cherry-pick` übertragen.
>
> Ist Force-Push nicht erlaubt (Cloud-Sitzung): stattdessen `git merge origin/main` in den
> gemergten Branch – der Baum entspricht dann `main`, der PR-Diff zeigt nur die neue Arbeit,
> und der Squash-Merge räumt den Zwischen-Merge wieder weg.

**HACS zieht Versionen aus GitHub-Releases, nicht aus `main`.** Nach dem Merge ist noch ein
Release mit passendem Tag (`vX.Y.Z`) nötig, sonst bleibt die Integration bei der alten
Version stehen.
