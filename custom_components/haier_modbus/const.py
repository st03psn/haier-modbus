"""Konstanten und Modbus-Registerkarte der Haier Brauchwasserwärmepumpe.

Registerkarte aus der offiziellen Hersteller-Doku
"Haier-Haustechnik.de Brauchwasser-WP MODBUS Einstellung" (Holding-Register, FC 0x03).
"""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "haier_modbus"

# --- Config-Flow Keys (Einrichtung) ----------------------------------------
CONF_HOST: Final = "host"
CONF_PORT: Final = "port"
CONF_SLAVE: Final = "slave"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_MODEL: Final = "model"

DEFAULT_PORT: Final = 502
DEFAULT_SLAVE: Final = 1
DEFAULT_SCAN_INTERVAL: Final = 5  # Sekunden

# Verbindungsart (#16): Modbus-TCP über RTU↔TCP-Konverter (Standard, Bestand) oder
# direkt seriell (Modbus RTU über USB/RS-485-Adapter). Bestehende Einträge ohne
# den Key sind TCP.
CONF_CONNECTION_TYPE: Final = "connection_type"
CONNECTION_TCP: Final = "tcp"
CONNECTION_SERIAL: Final = "serial"
DEFAULT_CONNECTION_TYPE: Final = CONNECTION_TCP
CONF_SERIAL_PORT: Final = "serial_port"   # z. B. /dev/serial/by-id/usb-FTDI_…
CONF_BAUDRATE: Final = "baudrate"
# Native Schnittstelle laut Hersteller-Doku: 9600 bps, 8N1 (docs/register-map.md).
# Nur die Baudrate ist einstellbar, Datenbits/Parität/Stoppbits sind fest.
DEFAULT_BAUDRATE: Final = 9600
SERIAL_BYTESIZE: Final = 8
SERIAL_PARITY: Final = "N"
SERIAL_STOPBITS: Final = 1

# --- Options-Flow Keys (COP / Energiequellen, alles über die UI) -----------
CONF_COP_ENABLED: Final = "cop_enabled"
# Quelle ergibt sich aus der Entität: leer = Modbus-Register, gesetzt = extern.
CONF_COP_ELEC_ENTITY: Final = "cop_elec_entity"   # externer Stromzähler (kWh); leer = Modbus
CONF_COP_HEAT_ENTITY: Final = "cop_heat_entity"   # externer Wärmemengenzähler (kWh); leer = Modbus
# Legacy (nur noch für die einmalige Options-Migration in __init__.py):
CONF_COP_ELEC_SOURCE: Final = "cop_elec_source"   # alt: "modbus" | "external"
CONF_COP_HEAT_SOURCE: Final = "cop_heat_source"   # alt: "modbus" | "external"
CONF_ENERGY_SCALE: Final = "energy_scale"         # kWh-Register-Skalierung (1.0 / 0.1 / ...)
# #27: Das Wärmeregister zählt ≈ 2 kWh je Verdichterstunde statt der echten Wärme.
CONF_COP_HEAT_FACTOR: Final = "cop_heat_factor"            # fester Korrekturfaktor
CONF_COP_HEAT_FACTOR_AUTO: Final = "cop_heat_factor_auto"  # im Betrieb ermitteln
CONF_COP_REF_DATE: Final = "cop_ref_date"         # Bezugsdatum (Wärmezähler-Reset) für COP seit Datum
CONF_AMBIENT_OFFSET: Final = "ambient_offset"     # Korrektur-Offset für die Umgebungstemperatur (°C)

DEFAULT_AMBIENT_OFFSET: Final = 0.0

SOURCE_MODBUS: Final = "modbus"
SOURCE_EXTERNAL: Final = "external"

DEFAULT_ENERGY_SCALE: Final = 1.0
# Gemessen an einer HP200M7-F9 (docs/register-map.md); für andere Modelle geschätzt.
DEFAULT_COP_HEAT_FACTOR: Final = 0.6
DEFAULT_COP_HEAT_FACTOR_AUTO: Final = True

# --- PV-Überschuss-Steuerung (optional, in der Integration) -----------------
# Betriebsmodus (Dropdown, ersetzt den alten Bool-Haken "PV-Überschuss aktiv"):
#  - off          : pv.py inert; nur die rohen Stell-Entitäten + 38°-Guard.
#  - coordinator  : die Integration regelt selbst nach Roh-Überschuss + Morgen-Start.
#  - executor     : externes HEMS regelt; die Integration stellt nur die Programme
#                   bereit (select.haier_hwhp_pv_program), pv.py regelt NICHT.
CONF_PV_MODE: Final = "pv_mode"
PV_MODE_OFF: Final = "off"
PV_MODE_COORDINATOR: Final = "coordinator"
PV_MODE_EXECUTOR: Final = "executor"
DEFAULT_PV_MODE: Final = PV_MODE_OFF

CONF_PV_SENSOR: Final = "pv_sensor"            # Sensor PV-Überschuss in W (roh, ≥0)
CONF_PV_HIGH: Final = "pv_high"                # Boost-Schwelle "verfügbar" (W) -> Heizstab-Schicht
CONF_PV_HOLD: Final = "pv_hold"                # Halte-/Piggyback-Puffer: darüber WP-Zyklus halten (W)
# Optionaler Sensor (binary_sensor/input_boolean), der die aktuelle Viertelstunde als
# Negativ-/Null-Preis markiert (Solarspitzengesetz/§51 EEG). Ist er an, entfällt der
# Effizienz-Vorteil des Wartens -> der Heizstab darf schon vor dem Deckel zuschalten.
CONF_PV_NEGATIVE_PRICE_SENSOR: Final = "pv_negative_price_sensor"
CONF_PV_MORNING_ENABLED: Final = "pv_morning_enabled"      # fixer Morgen-Start aktiv (bool)
CONF_PV_MORNING_TIME: Final = "pv_morning_time"            # Uhrzeit Morgen-Start ("HH:MM")
CONF_PV_TEMP_HIGH: Final = "pv_temp_high"      # Boost-Zieltemp (nur noch Executor-Programm, s. select.py)
CONF_PV_TEMP_NORMAL: Final = "pv_temp_normal"  # Erhöht-Zieltemp (= Boost-Zieltemp im Coordinator, AP2)
CONF_PV_TEMP_BASE: Final = "pv_temp_base"      # Normal-Zieltemp (ohne Überschuss)
CONF_PV_DEBOUNCE: Final = "pv_debounce"        # Entprellzeit (Minuten)
CONF_PV_MIN_OFF: Final = "pv_min_off"          # Anti-Takt: Mindest-Stillstand vor jeder Anhebung bei stehender WP (min)
# Eskalation bei hohem Überschuss – gegenseitig ausschließend (ein Dropdown):
CONF_PV_ESCALATION: Final = "pv_escalation"    # "none" | "boost" (frueher zusaetzlich "elec", s. u.)
PV_ESC_NONE: Final = "none"
PV_ESC_BOOST: Final = "boost"                  # Boost: WP + Heizstab gleichzeitig, gleiche Zieltemp wie Erhöht
# Alt-Wert, nur noch für die einmalige Options-Migration in __init__.py relevant: ELEC ist
# seit v1.16.0 keine PV-Eskalation mehr, sondern eine Notfall-Option in emergency.py
# (CONF_EMERGENCY_MODE). Alte "elec"-Konfigurationen werden auf "boost" abgebildet.
PV_ESC_ELEC: Final = "elec"
DEFAULT_PV_ESCALATION: Final = PV_ESC_NONE

# --- Strikte Bezugsvermeidung Heizstab (v1.16.0) ----------------------------
# Normalisierung des Überschusssignals: der Sensor ist einspeisungsbasiert (Eigenaufnahme
# bereits abgezogen), daher zieht der Heizstab beim Einschalten seinen eigenen Messwert nach
# unten. "verfügbar" macht das Signal invariant gegen die eigene Schalthandlung:
#   verfügbar = roher_Überschuss + (Heizstab an ? P_heizstab : 0)
CONF_PV_HEATER_POWER: Final = "pv_heater_power"      # Nennleistung Heizstab (W, Datenblatt)
# Optionale Verfeinerung: Geräte-Gesamtleistung (W), um P_heizstab aus dem realen
# Einschalt-Zuwachs zu bestimmen statt aus dem Nennwert. Nie Voraussetzung.
CONF_PV_POWER_ENTITY: Final = "pv_power_entity"
# True + Sensor gesetzt -> Boost nur im Negativpreisfenster; True ohne Sensor -> Boost
# feuert nie (s. Options-Flow-Hinweis). _negative_price() ist damit ein Gate, kein
# Schwellensenker mehr.
CONF_PV_BOOST_ONLY_NEGATIVE_PRICE: Final = "pv_boost_only_negative_price"
DEFAULT_PV_HEATER_POWER: Final = 1500
DEFAULT_PV_BOOST_ONLY_NEGATIVE_PRICE: Final = False

# --- Vorrang anderer Senken vor der WP (v1.20.0) ----------------------------
# Die Integration erwartet einen einspeisungsbasierten Überschuss. Viele Templates
# rechnen aber ``PV − Hausverbrauch`` – die Akku-Ladung steckt bei Hybrid-Wechselrichtern
# (Fronius, SMA, Huawei …) NICHT im Hausverbrauch, sondern ist ein eigener Zweig der
# Bilanz. Folge: der Ladestrom des Akkus erscheint als „Überschuss" und die WP startet,
# während der Akku eigentlich lädt (Live-Fall 14.10.: Kaltstart bei 400–950 W
# „Überschuss" = exakt die Akku-Ladeleistung, Einspeisung ≈ 0).
#
# 1) Optionaler Akku-Leistungssensor (W). Gesetzt -> ``Überschuss − Akku-Ladung``.
#    Vorzeichen wählbar, weil es reine Ladesensoren (≥ 0) und Netto-Sensoren mit
#    beiden Konventionen gibt. NICHT setzen, wenn der Überschuss-Sensor schon die
#    Netzeinspeisung ist (Akku sonst doppelt abgezogen).
CONF_PV_BATTERY_SENSOR: Final = "pv_battery_sensor"
CONF_PV_BATTERY_SIGN: Final = "pv_battery_sign"
BATTERY_SIGN_CHARGE_POSITIVE: Final = "charge_positive"   # Laden > 0 (auch reine Ladesensoren)
BATTERY_SIGN_CHARGE_NEGATIVE: Final = "charge_negative"   # Laden < 0 (z. B. Fronius „Battery Power")
DEFAULT_PV_BATTERY_SIGN: Final = BATTERY_SIGN_CHARGE_POSITIVE
# 2) Optional: Akku-Vorrang nur bis zu einem Ladestand. Ab ``pv_battery_soc_limit`` zählt
#    die Akku-Ladung wieder als Überschuss (die WP darf den Rest vor dem Akku nehmen).
#    100 % = Vorrang immer (Default; ein voller Akku lädt ohnehin nicht mehr).
CONF_PV_BATTERY_SOC_SENSOR: Final = "pv_battery_soc_sensor"
CONF_PV_BATTERY_SOC_LIMIT: Final = "pv_battery_soc_limit"
DEFAULT_PV_BATTERY_SOC_LIMIT: Final = 100
# 3) Optionale Vorrang-Sperre (binary_sensor/input_boolean/switch): ``on`` -> der
#    Überschuss gilt als 0. Kein Kaltstart, kein Anheben, kein Heizstab; der Morgen-Start
#    auf Basis/ECO bleibt. Generisch für „Auto steckt und wartet auf PV", HEMS-Sperren,
#    manuellen Schalter.
CONF_PV_PRIORITY_LOCK: Final = "pv_priority_lock"

# --- Tagesplan: Kaltstart + Rückfall auf Basis/ECO (v1.16.0) ----------------
CONF_PV_COLDSTART: Final = "pv_coldstart"      # Überschuss (W), ab dem tagsüber kalt gestartet wird
CONF_PV_MAX_STARTS: Final = "pv_max_starts"    # max. von der Leiter ausgelöste Starts/Tag
# Mindestdefizit (K) unter der Erhöht-Zieltemperatur, ab dem der Kaltstart feuern darf.
CONF_PV_COLDSTART_DELTA: Final = "pv_coldstart_delta"
# Mindestlaufzeit (min): ein einmal gestarteter Zyklus wird garantiert so lange
# gehalten, unabhängig vom Überschuss (v1.16.4, ersetzt die Abbruch-Entprellung aus
# 1.16.3 – zwei einfache, symmetrische Zeiten statt einer verlängerten Entprellung).
# Läuft der Verdichter, ist sein Start bereits bezahlt; eine durchziehende Wolke soll
# ihn nicht abwürgen (Beleg: 13.08., Zyklus nach 10 min beendet, danach 2700 W Mittel
# ungenutzt). Symmetrisch zu ``pv_min_off`` (Mindest-Stillstand vor dem nächsten Start).
CONF_PV_MIN_RUN: Final = "pv_min_run"
# 600 W = maximale Verdichteraufnahme mit etwas Puffer (Feldwert). Gemessen wird
# beim Kaltstart der Überschuss OHNE laufende WP – der Verdichter steht ja noch,
# seine Aufnahme ist im einspeisungsbasierten Sensor also noch nicht enthalten.
DEFAULT_PV_COLDSTART: Final = 600
# 7 K: Der Kaltstart soll einen spürbar entleerten Speicher laden, nicht die letzten
# Grad nachpolieren. Bei 200 l sind 7 K rund 1,6 kWh Wärme; 4 K wären nur 0,9 kWh –
# und die im schlechtesten Teil der Kennlinie (oberhalb 60 °C nur noch 3,9 statt
# 6,0 K/h, s. docs/geraete-grenzen.md) mit dem höchsten Stillstandsverlust.
DEFAULT_PV_COLDSTART_DELTA: Final = 7
# 3 statt 1: Verdichterlebensdauer ist bei wenigen langen Zyklen pro Tag NICHT die
# begrenzende Größe – schädlich ist Takten (viele Starts je Stunde), und davor schützt
# ``pv_min_off``. Der Zähler bleibt als Notbremse gegen Fehlkonfiguration.
DEFAULT_PV_MAX_STARTS: Final = 3
DEFAULT_PV_MIN_RUN: Final = 30

# --- Tagesziel mit Frist (v2.3.0) -------------------------------------------
# Einmal am Tag soll der Speicher die Normal-Zieltemperatur (``pv_temp_base``) erreichen:
# per Selbststart des Geräts, per PV (auch wenn der Akku lädt) oder passend zur Frist.
# Konzept: docs/superpowers/specs/2026-12-28-warmwasser-tagesziel-design.md
CONF_PV_GOAL_ENABLED: Final = "pv_goal_enabled"
CONF_PV_GOAL_DEADLINE: Final = "pv_goal_deadline"   # "HH:MM": bis dahin soll das Ziel erreicht sein
CONF_PV_GOAL_RATE: Final = "pv_goal_rate"           # K/h, angenommene Aufheizrate unter dem Ziel
DEFAULT_PV_GOAL_ENABLED: Final = False
DEFAULT_PV_GOAL_DEADLINE: Final = "15:00"
# Gemessen (HP200M7, Nov/Dez 2026, unter 50 °C): Median 3,5 K/h, unteres Viertel 2,8 K/h.
DEFAULT_PV_GOAL_RATE: Final = 2.5

# Executor: Regelprogramme, die ein HEMS (oder der Nutzer) setzt; die Integration
# übersetzt das Programm idempotent in die Mechanik (Sollwert/Modus/Boost).
# (C6: kein eigener Options-Key - select.HaierPvProgramSelect ist ein reines
# Kommando-Select ohne Register-/Options-Speicher, s. dortiger Docstring.)
PV_PROGRAM_OFF: Final = "aus"                  # Integration fasst den Sollwert nicht an
PV_PROGRAM_GRUND: Final = "grund"              # Sollwert = 50 °C, Modus ECO
PV_PROGRAM_UEBERSCHUSS: Final = "ueberschuss"  # Sollwert = 65 °C, Modus AUTO
PV_PROGRAM_BOOST: Final = "boost"              # Sollwert = 75 °C + Boost (WP+Heizstab)

# Legacy (nur noch für die einmalige Options-Migration in __init__.py):
CONF_PV_ENABLED: Final = "pv_enabled"          # alt: bool, "PV-Überschuss-Steuerung aktiv"
CONF_PV_BOOST: Final = "pv_boost"              # alt: bool, "zusätzlich Boost"
CONF_PV_FORCE_ELEC: Final = "pv_force_elec"    # alt: bool, "Modus ELEC"

DEFAULT_PV_HOLD: Final = 50
DEFAULT_PV_MORNING_ENABLED: Final = True
DEFAULT_PV_MORNING_TIME: Final = "10:00"
DEFAULT_PV_MIN_OFF: Final = 30

# --- Notfall-Nachheizung (ECO -> AUTO/ELEC bei kritisch niedriger Temperatur) ----
CONF_EMERGENCY_ENABLED: Final = "emergency_enabled"
CONF_EMERGENCY_CRITICAL: Final = "emergency_critical"   # °C: darunter ECO->AUTO/ELEC
CONF_EMERGENCY_RECOVER: Final = "emergency_recover"     # °C: darüber zurück AUTO/ELEC->ECO
# Wonach eskaliert wird: "auto" (bisheriges Verhalten, WP-Vorrang) oder "elec" (nur
# Heizstab, schnellste Aufheizung). Reg 1 ist ein Wert (kein Bitfeld) -> echter
# Moduswechsel, kein Boost-Bit (s. Plan "Zwei Annahmen, die die Prüfung nicht bestanden").
CONF_EMERGENCY_MODE: Final = "emergency_mode"
EMERGENCY_MODE_AUTO: Final = "auto"
EMERGENCY_MODE_ELEC: Final = "elec"
DEFAULT_EMERGENCY_CRITICAL: Final = 38
DEFAULT_EMERGENCY_RECOVER: Final = 48
DEFAULT_EMERGENCY_MODE: Final = EMERGENCY_MODE_AUTO
# Auslöser (v2.3.0): Reg 7 ist der Mittelwert aus oben und unten. Bei 38 °C Mittel hat der
# Speicher oben real noch 43–44 °C – "top" (Reg 8) wartet daher länger.
CONF_EMERGENCY_SENSOR: Final = "emergency_sensor"
EMERGENCY_SENSOR_WATER: Final = "water"
EMERGENCY_SENSOR_TOP: Final = "top"
DEFAULT_EMERGENCY_SENSOR: Final = EMERGENCY_SENSOR_WATER

# --- Besuchsmodus (v2.6.0, visit.py) ---------------------------------------
# Für einen Zeitraum rund um die Uhr auf Besuchstemperatur halten, auch mit Netzstrom.
CONF_VISIT_ENABLED: Final = "visit_enabled"   # geplant oder aktiv
CONF_VISIT_START: Final = "visit_start"       # ISO-Zeitpunkt
CONF_VISIT_END: Final = "visit_end"           # ISO-Zeitpunkt
CONF_VISIT_DAYS: Final = "visit_days"         # Dauer, wenn kein Zeitraum eingetragen ist
CONF_VISIT_TEMP: Final = "visit_temp"         # °C, vom Verdichter allein -> max. WP_MAX_TEMP
# Heizstab hilft ab der Notfall-Schwelle (``emergency_critical``) bis 5 K darüber.
CONF_VISIT_HEATER: Final = "visit_heater"     # Heizstab bei PV-Überschuss, auch bei Notheizung (pv.py)
CONF_VISIT_NOTIFY: Final = "visit_notify"     # Liste: notify-Dienste und/oder -Entitäten
DEFAULT_VISIT_DAYS: Final = 3
DEFAULT_VISIT_TEMP: Final = 60
DEFAULT_VISIT_HEATER: Final = False
VISIT_TEMP_MIN: Final = 45
VISIT_DAYS_MAX: Final = 60

# --- Legionellen-Schutz (periodische thermische Desinfektion) --------------
# Watchdog: erreicht der Speicher nicht innerhalb des Intervalls am Boden
# (Reg 9) die Zieltemperatur, wird ein Desinfektionslauf erzwungen.
CONF_LEGIONELLA_ENABLED: Final = "legionella_enabled"
CONF_LEGIONELLA_INTERVAL: Final = "legionella_interval_days"    # max. Tage zwischen Volldurchheizungen
CONF_LEGIONELLA_TARGET: Final = "legionella_target"            # °C Sollwert für den Desinfektionslauf
CONF_LEGIONELLA_BOTTOM: Final = "legionella_bottom_min"        # °C: ab Tank-unten gilt der Lauf als erreicht
CONF_LEGIONELLA_HOLD: Final = "legionella_hold_min"            # min: so lange muss Tank-unten das Ziel halten
CONF_LEGIONELLA_WINDOW_START: Final = "legionella_window_start"  # bevorzugtes ECO-Fenster (Start "HH:MM")
CONF_LEGIONELLA_WINDOW_END: Final = "legionella_window_end"      # bevorzugtes ECO-Fenster (Ende "HH:MM")

DEFAULT_LEGIONELLA_INTERVAL: Final = 7
DEFAULT_LEGIONELLA_TARGET: Final = 65
DEFAULT_LEGIONELLA_BOTTOM: Final = 60
DEFAULT_LEGIONELLA_HOLD: Final = 30
DEFAULT_LEGIONELLA_WINDOW_START: Final = "10:00"
DEFAULT_LEGIONELLA_WINDOW_END: Final = "18:00"

# Schwellen auf den *rohen* PV-Überschuss (sensor.pv_uberschuss_watt, kappt bei 0), außer
# wo "verfügbar" (normalisiert, s. o.) angegeben ist:
#  - Halte/Piggyback 50 W = kleiner Puffer; solange noch Überschuss da ist, WP-Zyklus
#    halten/auf Erhöht verlängern (die WP läuft eh schon, kostet keine Extra-Leistung)
#  - Boost 1600 W = Heizstab-Schwelle auf "verfügbar" (Heizstab 1500 W + 100 W Reserve).
#    pv_high hat damit genau eine Bedeutung: pv_high = P_heizstab + Reserve, die Reserve
#    ist zugleich der Export, bei dem abgeschaltet wird (immer > 0, nie Bezug). Die
#    Laufzeit-Klemme in pv.py hebt einen zu knapp gesetzten Wert notfalls an.
DEFAULT_PV_HIGH: Final = 1600
# ACHTUNG Registergrenze != Gerätegrenze. Das Hersteller-Datenblatt der M7-Reihe nennt
# beides getrennt: "Temperatureinstellbereich MIT HEIZSTAB 35..75 °C" gegenüber
# "max. Temperaturausgabe NUR WÄRMEPUMPE 65 °C". Der Bereich 65..75 °C ist also nur mit
# dem 1500-W-Heizstab (COP ~1) erreichbar. Für die Erhöht-Stufe (WP allein) daher
# praktisch 65 °C konfigurieren.
# Datenblatt-Belege + Feldmessungen: docs/geraete-grenzen.md
DEFAULT_PV_TEMP_HIGH: Final = 75    # Registermaximum (Reg 6, 35..75) – s. Hinweis oben
DEFAULT_PV_TEMP_NORMAL: Final = 65
DEFAULT_PV_TEMP_BASE: Final = 50
DEFAULT_PV_DEBOUNCE: Final = 5

# Options, die ``pv.py``, ``emergency.py`` bzw. ``legionella.py`` bei JEDEM Poll frisch
# aus ``entry.options`` lesen. Eine Änderung braucht daher KEINEN Integration-Reload –
# im Gegenteil: ein Reload würde In-Memory-Besitzstände verwerfen (Boost-Bit-Ownership in
# pv.py, ELEC-Ownership in emergency.py, manueller Sollwert-Schutz, Tagesplan-Zähler
# außerhalb der Store-Persistenz, laufender Legionellen-Lauf) und den Heizstab bzw. den
# ELEC-Modus dauerhaft anlassen.
#
# Faustregel für neue Optionen: Wird sie in einem ``async_evaluate`` gelesen, gehört sie
# hierher. Ausgenommen bleiben Keys, die Setup-Struktur ändern (Host/Port/Slave/
# Scan-Intervall/``pv_mode``) – dort ist der Reload gerade der Zweck.
# Siehe ``_async_update_listener`` in __init__.py.
LIVE_OPTION_KEYS: Final = frozenset({
    # v2.4.0 (#27): je Poll in ``coordinator._update_heat_factor`` gelesen.
    CONF_COP_HEAT_FACTOR,
    CONF_COP_HEAT_FACTOR_AUTO,
    # Nachtrag v1.18.0 (W2): beide werden in ``pv.py`` je Poll frisch gelesen
    # (``state_float(self.hass, o.get(CONF_PV_SENSOR))`` bzw. der Negativpreis-Gate),
    # fehlten hier aber - ein Sensorwechsel im Dialog löste denselben unnötigen
    # Reload mit Besitzstand-Verlust-Risiko aus wie die Keys unten.
    CONF_PV_SENSOR,
    CONF_PV_NEGATIVE_PRICE_SENSOR,
    # v1.20.0: Vorrang anderer Senken - alle je Poll in ``pv._effective_surplus``.
    CONF_PV_BATTERY_SENSOR,
    CONF_PV_BATTERY_SIGN,
    CONF_PV_BATTERY_SOC_SENSOR,
    CONF_PV_BATTERY_SOC_LIMIT,
    CONF_PV_PRIORITY_LOCK,
    CONF_PV_TEMP_BASE,
    CONF_PV_TEMP_NORMAL,
    CONF_PV_TEMP_HIGH,
    CONF_PV_HOLD,
    CONF_PV_HIGH,
    CONF_PV_HEATER_POWER,
    CONF_PV_POWER_ENTITY,
    CONF_PV_BOOST_ONLY_NEGATIVE_PRICE,
    CONF_PV_COLDSTART,
    CONF_PV_MAX_STARTS,
    CONF_PV_COLDSTART_DELTA,
    CONF_PV_MIN_RUN,
    # Nachtrag v1.17.0: fünf Keys, die pv.py schon seit Längerem bei JEDEM Poll frisch
    # liest (o.get(...) in async_evaluate), aber hier fehlten – eine Änderung über den
    # Options-Dialog löste dadurch bislang einen unnötigen Reload aus, mit demselben
    # Besitzstand-Verlust-Risiko wie oben beschrieben.
    CONF_PV_DEBOUNCE,
    CONF_PV_MIN_OFF,
    CONF_PV_MORNING_ENABLED,
    CONF_PV_MORNING_TIME,
    CONF_PV_ESCALATION,
    # v2.3.0: Tagesziel - je Poll in ``pv.py``.
    CONF_PV_GOAL_ENABLED,
    CONF_PV_GOAL_DEADLINE,
    CONF_PV_GOAL_RATE,
    # --- Notheizung (emergency.py) -----------------------------------------
    # Alle fünf Keys werden in ``EmergencyController.async_evaluate`` je Poll gelesen.
    # Ohne sie hier war der Schaden konkret: Ein Reload während eines forcierten Laufs
    # setzt ``_forced`` auf False. Reg 1 steht dann auf AUTO/ELEC – damit greift weder
    # der Arm-Zweig (verlangt MODE_ECO) noch der Rückgabe-Zweig (verlangt _forced), und
    # das Gerät bleibt dauerhaft in AUTO bzw. ELEC (COP ≈ 1).
    CONF_EMERGENCY_ENABLED,
    CONF_EMERGENCY_CRITICAL,
    CONF_EMERGENCY_RECOVER,
    CONF_EMERGENCY_MODE,
    CONF_EMERGENCY_SENSOR,
    # --- Besuchsmodus (visit.py), alle je Poll gelesen ----------------------
    CONF_VISIT_ENABLED,
    CONF_VISIT_START,
    CONF_VISIT_END,
    CONF_VISIT_DAYS,
    CONF_VISIT_TEMP,
    CONF_VISIT_HEATER,
    CONF_VISIT_NOTIFY,
    # --- Legionellen-Watchdog (legionella.py) ------------------------------
    # Ebenfalls alle je Poll gelesen. Ein Reload während eines laufenden Desinfektions-
    # laufs verwirft ohne diese Keys ``_saved_setpoint``/``_saved_mode``; ``_restore()``
    # wird nie aufgerufen, das Gerät bleibt auf dem 65-°C-Sollwert in AUTO stehen -
    # NICHT weil die PV-Leiter das fälschlich als manuellen Eingriff werten würde
    # (``_last_written`` wird beim Reload ebenfalls neu gebootstrappt, es entsteht
    # kein ``_manual_hold``), sondern schlicht, weil niemand mehr zuständig ist.
    # (K3, v1.18.0: ``active``/``_saved_setpoint``/``_saved_mode`` liegen inzwischen
    # ebenfalls im Store - ein Neustart/Reload außerhalb dieser Liste heilt sich damit
    # beim nächsten Poll selbst. Diese Keys bleiben trotzdem live, damit ein
    # Options-Reload während eines Laufs erst gar nicht nötig ist.)
    CONF_LEGIONELLA_ENABLED,
    CONF_LEGIONELLA_TARGET,
    CONF_LEGIONELLA_INTERVAL,
    CONF_LEGIONELLA_BOTTOM,
    CONF_LEGIONELLA_HOLD,
    CONF_LEGIONELLA_WINDOW_START,
    CONF_LEGIONELLA_WINDOW_END,
})

# Gerät
MANUFACTURER: Final = "Haier"
MODEL: Final = "HP200M7-F9"          # Standard-/Fallback-Modell

# Anzeigename nach Systemsprache: Deutsch -> "Haier BWWP"
# (Brauchwasserwärmepumpe), alle anderen Sprachen -> Fallback Englisch
# "Haier HWHP" (Hot Water Heat Pump). Zentral, damit alle Ebenen (Gerät,
# Eintrag, Dashboard, Hinweise) konsistent benannt sind.
TITLE_DE: Final = "Haier BWWP"
TITLE_EN: Final = "Haier HWHP"


def localized_title(language: str | None) -> str:
    """Sprachabhängiger Anzeigename (DE = BWWP, sonst Fallback EN = HWHP)."""
    lang = (language or "en").split("-")[0].lower()
    return TITLE_DE if lang == "de" else TITLE_EN


# Mitgeliefertes Dashboard (Storage-Modus = im UI editierbar)
DASHBOARD_URL_PATH: Final = "haier-hwhp"
# Vergleichs-Dashboard: neues Layout neben dem bestehenden (Button „vergleichen“),
# per Button „übernehmen“ wird es zum Standard (inkl. eigener Änderungen daran).
DASHBOARD_COMPARE_URL_PATH: Final = "haier-hwhp-new"
DASHBOARD_LEGACY_URL_PATH: Final = "haier-bwwp"  # altes, gesperrtes YAML-Dashboard
DASHBOARD_ICON: Final = "mdi:water-boiler"
# #18: mitgeliefertes Dashboard abschaltbar (z. B. wenn HA nur den nicht
# editierbaren YAML-Rückfall zulässt). Nur beim Setup gelesen -> Reload ok.
CONF_DASHBOARD_ENABLED: Final = "dashboard_enabled"
DEFAULT_DASHBOARD_ENABLED: Final = True

# #29: Speicher-Grafik als Geräteabbild. Eigene, schematische Zeichnung je Bauform
# (keine Haier-Fotos, s. docs/m7-modelle.md); optional ein eigenes Bild des Nutzers.
# Beide nur beim Bauen des Layouts gelesen (Setup/Reload) -> Reload ok.
CONF_DASHBOARD_IMAGE: Final = "dashboard_image"          # "" = eigene Zeichnung
CONF_HEAT_EXCHANGER: Final = "heat_exchanger"            # Rohrschlange zeigen?
HEAT_EXCHANGER_AUTO: Final = "auto"   # nach Modell (…M7C-F9 = mit Register)
HEAT_EXCHANGER_YES: Final = "yes"
HEAT_EXCHANGER_NO: Final = "no"
HEAT_EXCHANGER_OPTIONS: Final = [HEAT_EXCHANGER_AUTO, HEAT_EXCHANGER_YES, HEAT_EXCHANGER_NO]
DEFAULT_HEAT_EXCHANGER: Final = HEAT_EXCHANGER_AUTO
# Gesamthöhe laut Haier-Datenblatt (mm) je Modell-Schlüssel -> Proportion der Zeichnung.
# HP160/HP260 sind in den Haier-Unterlagen nicht auffindbar (docs/m7-modelle.md);
# zugeordnet nach Größe: 160 -> 200er-Bauform, 260 -> 250er-Bauform.
MODEL_HEIGHT_MM: Final = {
    "hp160m7_f9": 1694,
    "hp200m7_f9": 1694,
    "hp200m7c_f9": 1694,
    "hp250m7_f9": 1989,
    "hp250m7c_f9": 1989,
    "hp260m7_f9": 1989,
    # M8 (#37, ungetestet): Haier-Katalog 2024/25, Produktmaße 492 × 537 × H
    "hp80m8_9": 1170,
    "hp110m8_9": 1320,
    "hp150m8_9": 1680,
    "other": 1694,
}
# Bauform der Zeichnung: "m7" (Standgerät Ø 600, Bedienfeld im Kopf, Sockel) oder
# "m8" (Wandgerät 492 mm breit, Bedienfeld unter der Trennfuge, ohne Sockel).
MODELS_M8: Final = frozenset({"hp80m8_9", "hp110m8_9", "hp150m8_9"})
# M8: laut Haier-Haustechnik-FAQ Modbus-fähig, Registerkarte aber nicht verifiziert,
# und die M8-Anleitung (11/2025) nennt keinen Modbus-Anschluss -> „ungetestet“ (#37).
MODELS_UNTESTED: Final = MODELS_M8
# Heizstab-Nennleistung laut Datenblatt, wenn abweichend von DEFAULT_PV_HEATER_POWER
# (M7: 1500 W). Nur Vorgabe – der Nutzer kann ``pv_heater_power`` frei setzen.
MODEL_HEATER_POWER: Final = {key: 1200 for key in MODELS_M8}


def model_shape(model: str | None) -> str:
    """Bauform der Speicher-Grafik für einen Modell-Schlüssel."""
    return "m8" if model in MODELS_M8 else "m7"


def heater_power_default(model: str | None) -> int:
    """Vorgabe der Heizstab-Nennleistung (W) je Modell."""
    return MODEL_HEATER_POWER.get(model or "", DEFAULT_PV_HEATER_POWER)


# Modelle mit Solar-/Kessel-Register (Haier: Suffix „C“, Datenblatt 09/2025).
# Bewusst über das Modell und nicht über die Solar-/Kessel-Sensoren: die sind bei
# Bestandsinstallationen teils aktiviert, ohne dass ein Register verbaut ist.
MODELS_WITH_COIL: Final = frozenset({"hp200m7c_f9", "hp250m7c_f9"})

# Bekannte Modelle der Haier-BWWP-M7-Familie (gleiche Modbus-Registerkarte), dazu die
# M8 als „ungetestet“ (Haier-Haustechnik nennt dieselbe Modbus-Anleitung, s. #37).
# Schlüssel slug-konform (hassfest-Anforderung an Selector-Keys) -> Anzeigename.
# "other" = generisch.
MODELS: Final = {
    "hp160m7_f9": "HP160M7-F9",
    "hp200m7_f9": "HP200M7-F9",
    "hp200m7c_f9": "HP200M7C-F9",
    "hp250m7_f9": "HP250M7-F9",
    "hp250m7c_f9": "HP250M7C-F9",
    "hp260m7_f9": "HP260M7-F9",
    "hp80m8_9": "HP80M8-9",
    "hp110m8_9": "HP110M8-9",
    "hp150m8_9": "HP150M8-9",
    "other": "Haier BWWP",
}
DEFAULT_MODEL_KEY: Final = "hp200m7_f9"
# Speicherinhalt in Litern laut Datenblatt (docs/m7-modelle.md; M8: Haier-Katalog 2024/25).
# Ohne Eintrag (HP160/HP260: kein Datenblatt, "other") gibt es keine Faktor-Ermittlung.
MODEL_VOLUME_L: Final = {
    "hp200m7_f9": 194,
    "hp200m7c_f9": 185,
    "hp250m7_f9": 250,
    "hp250m7c_f9": 240,
    "hp80m8_9": 82,
    "hp110m8_9": 102,
    "hp150m8_9": 149,
}

# --- Block-Read ------------------------------------------------------------
# Ein Read über Adresse 1..90 (90 Register <= 125 Limit von FC 0x03).
# HINWEIS: pymodbus adressiert PDU-basiert. Falls alle Werte um 1 verschoben
# erscheinen, READ_START / die Adressen unten um 1 anpassen und mit dem
# bisher funktionierenden YAML abgleichen.
READ_START: Final = 1
READ_COUNT: Final = 90

# --- Steuer-/Statusregister (1..18) ---------------------------------------
REG_MODE: Final = 1            # RW  0 AUTO | 1 ECO | 2 ELEC | 3 VAC
REG_FUNCTION: Final = 2       # RW  Bitfeld: bit0 active, bit1 boost, bit2 mute, bit3 sterilize
REG_STATUS: Final = 3         # R   Bitfeld: bit0 WP, bit1 E-Heizstab, bit2 Solar, bit3 Kessel
REG_HOTWATER_PCT: Final = 4   # R   %
# Reg 4 meldet einen vollen Speicher als 96 (nicht 100): Feldmessung 08–11/2026,
# 91 Tage lang Tagesmaximum stets 96, Werte in 8er-Stufen (64/72/80/88/96).
# Der Sensor skaliert daher raw·100/96 und klemmt auf 100.
HOTWATER_PCT_FULL: Final = 96
REG_TARGET_TEMP: Final = 5    # R   °C (geräteinterne Zieltemperatur)
REG_SET_TEMP: Final = 6       # RW  °C (Sollwert, 35..75)
REG_WATER_TEMP: Final = 7     # R   °C (Ist)
REG_TANK_TOP: Final = 8       # R   °C
REG_TANK_BOTTOM: Final = 9    # R   °C
REG_AMBIENT: Final = 10       # R   °C, vorzeichenbehaftet (int16, -50..100)
# 11..17  RTC (Jahr/Monat/Tag/Woche/Stunde/Minute/Sekunde) – laut Hersteller-PDF
# NUR lesbar (0x03); ein Stellen der Geräteuhr per Modbus ist nicht dokumentiert.
REG_RTC_YEAR: Final = 11      # R   YY (24 = 2024)
REG_RTC_MONTH: Final = 12     # R   1..12
REG_RTC_DAY: Final = 13       # R   1..31
REG_RTC_WEEKDAY: Final = 14   # R   1..7 (ungenutzt)
REG_RTC_HOUR: Final = 15      # R   0..23
REG_RTC_MINUTE: Final = 16    # R   0..59
REG_RTC_SECOND: Final = 17    # R   0..59

# Ab dieser Abweichung Geräteuhr ↔ HA-Ortszeit meldet der Problem-Sensor (#21).
# Fest statt Option: Diagnose, keine Regelgröße.
CLOCK_DRIFT_WARN_S: Final = 300
REG_FAULT: Final = 18         # R   Fehlercode 0..64

SET_TEMP_MIN: Final = 35
SET_TEMP_MAX: Final = 75

# Höchste Wassertemperatur, die der **Verdichter allein** erreicht. Das
# Hersteller-Datenblatt der M7-Reihe führt beides getrennt:
#   "Temperatureinstellbereich mit Heizstab"   35..75 °C  (= SET_TEMP_MAX)
#   "max. Temperaturausgabe nur Wärmepumpe"    65 °C      (= WP_MAX_TEMP)
# Der Bereich dazwischen ist nur mit dem 1500-W-Heizstab erreichbar.
# Belege: docs/geraete-grenzen.md
WP_MAX_TEMP: Final = 65

# So weit muss Tank oben (Reg 8) unter dem Sollwert liegen, damit das Gerät startet – in ECO wie
# in AUTO gemessen, s. docs/geraete-grenzen.md („Startverhalten“).
DEVICE_START_K: Final = 5

# --- Energie-/Wärmeregister (kWh) -----------------------------------------
# Jeder Block: 7 Tageswerte + 12 Monatswerte + 5 Jahreswerte.
# "dieses Jahr" = letztes Register des jeweiligen Blocks.
REG_HP_ELEC_YEAR: Final = 42        # Kompressor-/WP-Strom, dieses Jahr
REG_HEATER_ELEC_YEAR: Final = 66    # Heizstab-Strom, dieses Jahr
REG_HEAT_YEAR: Final = 90           # akkumulierte Wärmemenge, dieses Jahr

# Monatsarrays (Jan..Dez) – Startadressen, je 12 Register
REG_HP_ELEC_MONTHS: Final = 26      # 26..37
REG_HEATER_ELEC_MONTHS: Final = 50  # 50..61
REG_HEAT_MONTHS: Final = 74         # 74..85

# --- Mode-Mapping ----------------------------------------------------------
MODE_AUTO: Final = 0
MODE_ECO: Final = 1
MODE_ELEC: Final = 2
MODE_VAC: Final = 3
MODE_TO_TEXT: Final = {MODE_AUTO: "AUTO", MODE_ECO: "ECO", MODE_ELEC: "ELEC", MODE_VAC: "VAC"}
TEXT_TO_MODE: Final = {v: k for k, v in MODE_TO_TEXT.items()}

# --- Funktionsregister-Bits (Reg 2) ---------------------------------------
BIT_ACTIVE: Final = 1 << 0
BIT_BOOST: Final = 1 << 1
BIT_MUTE: Final = 1 << 2
BIT_STERILIZE: Final = 1 << 3

# --- Statusregister-Bits (Reg 3) ------------------------------------------
STATUS_HEATPUMP: Final = 1 << 0
STATUS_EHEATER: Final = 1 << 1
STATUS_SOLAR: Final = 1 << 2
STATUS_BOILER: Final = 1 << 3

# --- Fehlercodes -----------------------------------------------------------
# Reg 18 liefert eine Zahl, die laut Modbus-Doku gruppenweise auf Anzeige-Codes
# abbildet: 0 = keiner; 1–15 = E1–EF; 16–31 = L0–LF; 32–47 = F0–FF;
# 48–63 = P0–PF; 64 = PP (Buchstabengruppe + Hex-Ziffer). fault_code() rechnet
# die Zahl in den Anzeige-Code um, FAULT_CODES liefert den Klartext dazu.
FAULT_CODES: Final = {
    "F2": "Verdichterschutz: Betriebstemperatur",
    "F3": "Verdichterschutz: Abluft-Temperatur",
    "F5": "Verdichterschutz: Verdampfer-Übertemperatur",
    "E1": "Stromableitung: zu niedrige elektrische Isolation",
    "E2": "Übertemperatur: Wassertemperatur ≥ 88 °C",
    "E3": "Tank-Temperaturfühler: Kurzschluss/Unterbrechung",
    "E4": "Umgebungs-Temperaturfühler: Kurzschluss/Unterbrechung",
    "E5": "Verdampfer-Temperaturfühler: Kurzschluss/Unterbrechung",
    "E6": "Verdichter-Abluft-Temperaturfühler: Kurzschluss/Unterbrechung",
    "ED": "Verdichter-Ansaug-Temperaturfühler: Kurzschluss/Unterbrechung",
    "E7": "Kommunikationsfehler Hauptplatine ↔ Anzeige",
    "E9": "Umgebungstemperatur-Schutz: < -7 °C oder > 43 °C",
    "EF": "Off-Peak-Signal nicht empfangen",
    "E8": "Druckschalter-Schutz (Auslass)",
    "LB": "Externer Wärmequellen-Temperaturfühler: Kurzschluss/Unterbrechung",
    "L7": "Lüfterfehler: blockiert oder Kommunikationsfehler",
    "F0": "WiFi-Kommunikationsfehler (Konfig-Modus)",
    "P1": "Umrichter: Phasenstrom Hardware-Überstrom",
    "P2": "Umrichter: Phasenstrom Software-Überstrom",
    "P3": "Umrichter: IPM-Temperaturanomalie",
    "P4": "Umrichter: Überlast",
    "P5": "Umrichter: Unterspannungsschutz",
    "P6": "Umrichter: Überspannungsschutz",
    "P7": "Kommunikation Hauptsteuerung ↔ Treiber",
    "P8": "Umrichter: Stromerkennungsschaltung fehlerhaft",
    "PB": "Schrittverlust-Erkennung (out of step)",
    "PD": "Gleichrichter: Software-Überstrom",
    "PF": "Gleichrichter: Hardware-Überstrom",
}


def fault_code(value: int | None) -> str | None:
    """Rohwert von Reg 18 in den Anzeige-Code umrechnen (None = kein Fehler).

    Gruppen laut Modbus-Doku: 1–15 E.., 16–31 L.., 32–47 F.., 48–63 P..,
    64 PP – jeweils Buchstabe + Hex-Ziffer (z. B. 34 -> F2, 27 -> LB, 59 -> PB).
    """
    if value is None or value == 0:
        return None
    if value == 64:
        return "PP"
    if 1 <= value <= 15:               # E-Gruppe: E1..EF (ohne 0)
        return f"E{value:X}"
    for base, letter in ((16, "L"), (32, "F"), (48, "P")):   # L0..LF / F0..FF / P0..PF
        if base <= value <= base + 15:
            return f"{letter}{value - base:X}"
    return None

PLATFORMS: Final = [
    "water_heater",
    "sensor",
    "number",
    "select",
    "switch",
    "binary_sensor",
    "time",
    "datetime",
    "update",
    "button",
]
