# Tägliches Warmwasser-Ziel – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Der Speicher erreicht täglich die Normal-Zieltemperatur, mit PV wenn möglich, sonst passend zur Frist.

**Architecture:** Die Logik kommt in `PvController` (`pv.py`), vor den Kaltstart. Der Selbststart des Geräts wird nur erkannt, nicht gesteuert. `emergency.py` bekommt einen wählbaren Auslöse-Fühler.

**Tech Stack:** Python, Home-Assistant-Custom-Integration, Tests mit `unittest` und gestubbtem HA.

**Spec:** `docs/superpowers/specs/2026-12-28-warmwasser-tagesziel-design.md`

## Global Constraints

- Schreiben nur über `coordinator.write_value` (FC 0x10); Verdichterstufen ≤ `WP_MAX_TEMP` (65 °C).
- Neue Optionen leben in `entry.options` und in `LIVE_OPTION_KEYS`.
- Texte in `strings.json`, `translations/en.json`, `translations/de.json`, je im Config- **und** Options-Flow.
- Code, Kommentare, Doku deutsch. Version 2.3.0 in `manifest.json` und `CHANGELOG.md`.
- Funktion aus: Verhalten wie v2.2.1 bis auf Abbruch-Schutz und Akku-Hysterese.

## Review Focus

- Entprellzeit kürzer als der Verdichteranlauf (3–3,5 min): Der Start zur Frist wird nicht vorher zurückgenommen.
- Schreibzugriff schlägt fehl: Start wird nicht gezählt und beim nächsten Poll wiederholt.
- Wassertemperatur fehlt: kein Start, kein dauerhaftes Halten.
- Unsinnige Frist (vor der Morgen-Uhrzeit): Frist gilt ab der Morgen-Uhrzeit.
- Verdichter läuft trotz Start nicht an: neuer Versuch erst nach dem Mindest-Stillstand.

---

### Task 1: Optionen und Tests-Gerüst

**Files:** Modify `const.py`; Create `tests/test_tagesziel.py`

**Produces:** `CONF_PV_GOAL_ENABLED="pv_goal_enabled"` (False), `CONF_PV_GOAL_DEADLINE="pv_goal_deadline"` ("15:00"), `CONF_PV_GOAL_RATE="pv_goal_rate"` (2.5), `CONF_EMERGENCY_SENSOR="emergency_sensor"` (`"water"`/`"top"`, Vorgabe `"water"`), je mit `DEFAULT_…`; alle vier in `LIVE_OPTION_KEYS`.

- [x] Gerüst mit Zwei-Zonen-Gerätemodell: ECO startet ab 10 Uhr bei oben ≤ Soll − 5, AUTO nach 3,5 min, Zurückschalten auf ECO stoppt.
- [x] Szenarien 1–11 der Spec und die fünf Punkte aus „Review Focus“ als Tests schreiben; sie schlagen fehl.

### Task 2: PV-Regelung (`pv.py`)

**Produces:** `_track_goal(o, data, now, t_base)`, `_start_goal(...)-> bool`, `_detect_manual(current, now)`; Felder `_goal_day`, `_goal_run` (persistiert als `goal_day`, `goal_run`); Status-Schlüssel `goal_reached`, `goal_latest_start`, `goal_reason`; Zustände `goal_open`, `goal_heat`.

- [x] Ziel-Erkennung vor den frühen Rücksprüngen, PV-Start, Start zur Frist.
- [x] Abbruch-Schutz unter der Zieltemperatur, Neustart-Festigkeit, Akku-Hysterese von 5 Punkten.
- [x] Tests grün.

### Task 3: Notheizung (`emergency.py`)

- [x] Auslöser `REG_TANK_TOP` bei `emergency_sensor == "top"`, sonst oder ohne Wert `REG_WATER_TEMP`. Ende unverändert.
- [x] Test: Mittel 38/oben 44 löst nicht aus, oben 40 löst aus, Ende bei 50.

### Task 4: Bedienung und Texte

**Files:** `config_flow.py`, `switch.py`, `number.py`, `select.py`, `time.py`, `sensor.py`, drei Sprachdateien

- [x] Schalter und Frist im PV-Dialog oben, Aufheizrate unter „Zeiten & Starts“, Fühler unter „Schutz“; passende Entitäten.
- [x] Prüfung: Jedes Dialogfeld hat in beiden Flows und allen drei Dateien ein Label.

### Task 5: Doku und Version

- [x] README (de/en), `docs/geraete-grenzen.md` (ECO-Startschwelle), CLAUDE.md, CHANGELOG, `manifest.json` 2.3.0.
- [x] `py_compile`, JSON-Prüfung, alle Tests.
