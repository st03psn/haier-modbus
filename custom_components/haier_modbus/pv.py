"""Optionale PV-Überschuss-Steuerung (Coordinator-Modus) innerhalb der Integration.

Seit v1.16.0 **drei Stufen** (``base`` -> ``Erhöht`` -> ``Boost``, ELEC ist keine
PV-Eskalation mehr, s. u.), geregelt nach PV-Überschuss (``sensor.pv_uberschuss_watt``,
kappt bei 0):

**Schicht 1 — WP-Zyklus, 2-stufig (Normal 50 -> Erhöht 60), auf dem *rohen* Überschuss:**
Das Anheben des Sollwerts erzeugt keine Zusatzlast, daher braucht diese Schicht keine
Normalisierung.
- **Fixer Morgen-Start (1×/Tag):** zur Uhrzeit, wenn Wasser unter Basis liegt, Sollwert
  auf **Basis** in **ECO** -> die WP macht eine effiziente Grundladung. Bewusst *nicht*
  Erhöht/AUTO: der Morgen-Start ist der garantierte Tagesstart, keine Überschuss-Reaktion
  (sonst käme an trüben Tagen die volle Ladung aus dem Netz). Die Anhebung auf Erhöht +
  AUTO folgt bei Überschuss über den Piggyback-Zweig – ohne neues Startkontingent.
- **Tages-Kaltstart:** überschussgetrieben, mit **Mindestdefizit** – Wasser ≤
  ``Erhöht-Ziel − pv_coldstart_delta`` (Default 10 K), voll entprellter Überschuss ≥
  ``pv_coldstart``, Anti-Takt erfüllt UND das Tageskontingent (``pv_max_starts``,
  Default 3) noch nicht ausgeschöpft. Das Defizit verhindert Starts für wenige Grad im
  schlechtesten Teil der Kennlinie; das Kontingent ist nur noch Notbremse, denn die
  eigentliche Taktbremse ist ``pv_min_off``.
- **Anheben Normal->Erhöht nur bei LAUFENDER WP** (Piggyback) + Überschuss ≥ Halte-Puffer.
- **Mindestlaufzeit** (``pv_min_run``, Default 30 min): ein einmal gestarteter Zyklus wird
  garantiert so lange gehalten, unabhängig vom Überschuss – eine durchziehende Wolke darf
  ihn nicht abwürgen. Symmetrisch zu ``pv_min_off`` (Mindest-Stillstand vor dem nächsten
  Start).
- **Rückfall auf Basis + ECO, sobald ein Zyklus endet** (AP6b) – auch mitten am Tag, damit
  der Tagesplan hält. Ein erneutes Anheben muss Anti-Takt und Tageskontingent erneut
  passieren.
- **Nachts gilt schlicht die Basis-Zieltemperatur in ECO** – es gibt bewusst *keine*
  zusätzliche Nachtabsenkung. Der Rückfall auf Basis+ECO (oben) ist bereits das
  Nachtverhalten; ein noch tieferer Boden brächte PV-seitig nichts (den Fall „Speicher
  morgens voll bei 50 °C, Sonne kommt" deckt der Tages-Kaltstart ab) und nähme nur die
  Reserve für ungewöhnlich hohen Warmwasserbedarf. Fällt die Temperatur nachts unter die
  Basis, heizt das Gerät regulär nach; wird es kritisch, eskaliert ``emergency.py``.

**Tagesziel mit Frist (v2.3.0, optional ``pv_goal_enabled``):** Einmal am Tag soll der
Speicher die Normal-Zieltemperatur erreichen – Warmwasser geht dabei vor Akku.
- **Offen** ab der Morgen-Uhrzeit, bis Reg 7 das Ziel zeigt. Jede Quelle zählt, auch der
  Selbststart des Geräts im ECO-Programm (startet bei Tank oben ≤ Soll − 5 K); dann folgt
  kein weiterer Start.
- **PV-Start** ab ``pv_coldstart`` auf dem *rohen* Überschuss, also auch, wenn der Akku lädt.
- **Start zur Frist** ``Frist − Defizit / Aufheizrate``, unabhängig von PV, Akku und
  Vorrang-Sperre. Das fängt Tage ab, an denen der Speicher oben noch warm, unten aber kalt
  ist – das ECO-Programm startet dann nicht (Live-Fall 28.12.: oben 52, unten 35 °C).
- **Sollwert zum Starten (v2.8.1):** die Normal-Zieltemperatur, wenn Tank oben schon 5 K darunter
  liegt; sonst Erhöht als Starthilfe (s. ``_start_goal``).
- **Nachheizen (v2.8.2):** Fällt das Wasser danach auf Ziel − ``_GOAL_RESERVE_K``, ist das Ziel
  einmal am Tag wieder offen, jetzt bis Mitternacht (nach der Frist startet es sofort). Das Gerät
  selbst sieht nur Tank oben und bliebe aus: Vor den drei kältesten Morgen vom 20.11. bis
  27.12.2026 stand er abends bei 46–48 °C, das Mittel bei höchstens 44 °C. Der Lauf zieht Strom
  fast nur vor: Nach allen fünf betroffenen Abenden lief die WP ohnehin nachts oder früh morgens.
- Danach gilt unverändert die Leiter mit Akku-Vorrang. Das Tagesziel ersetzt den Morgen-Start.

**Abbruch-Schutz (v2.3.0, immer aktiv):** Ein laufender Erhöht-Zyklus wird nicht auf Normal
zurückgeschaltet, solange das Wasser unter der Normal-Zieltemperatur liegt. Der Wechsel auf
Normal/ECO stoppt den Verdichter auch weit unter dem Ziel, und ein Neustart bleibt aus,
solange der Speicher oben noch warm ist (28.12.: zwei Abbrüche bei 43 und 44 °C).

**Besuch und Notheizung (v2.8.0, ``_heater_assist``):** Die Leiter pausiert dort. Solange
nachgeheizt wird, darf der Heizstab bei hohem Überschuss trotzdem mithelfen, mit derselben Schwelle
und Entprellung wie in Schicht 2 (Schalter ``visit_heater`` oder Eskalation „Boost“). Anders als
dort muss die WP nicht laufen: Der Speicher braucht die Wärme ohnehin.

**Schicht 2 — Heizstab/Boost, auf dem *normalisierten* Überschuss ("verfügbar"):**
- Der Überschusssensor ist einspeisungsbasiert (Eigenaufnahme bereits abgezogen) – der
  Heizstab senkt beim Einschalten seinen eigenen Messwert. ``verfügbar`` macht das Signal
  invariant gegen die eigene Schalthandlung:
  ``verfügbar = roher_Überschuss + (Heizstab an ? P_heizstab : 0)``. ``P_heizstab`` ist der
  Nennwert (Datenblatt, 1500 W) oder – optional – der real gemessene Einschalt-Zuwachs.
- **Boost** (WP+Heizstab, Reg 2 bit1): heißt, was der Name sagt – beide **gemeinsam**, nur
  bei bereits laufender WP. Boost ist eine **Leistungssenke, keine eigene Temperaturstufe**
  – die Zieltemperatur bleibt die der Erhöht-Stufe (``pv_temp_normal``).
- **Ein/Aus – eine einzige Schwelle** ``pv_high`` auf ``verfügbar``: **Ein** entprellt
  (volle Zeit, schützt gegen Sensor-Ausreißer), **Aus sofort** (ein Poll) – asymmetrisch,
  weil Bezug beim Heizstab strikt vermieden werden soll. ``pv_high`` wird gegen die
  Heizstab-Leistung geklemmt (``pv_high >= P_heizstab + 50``), sonst schaltete der
  Heizstab in den Netzbezug hinein ab.
- Optional an einen Negativpreis-Sensor koppelbar (Gate, kein Schwellensenker): ist
  ``pv_boost_only_negative_price`` gesetzt, feuert Boost nur, wenn der Sensor aktiv ist.
- Fällt der Überschuss unter die Schwelle: nur der Heizstab geht weg; die WP läuft
  unverändert weiter (Schicht 1 unberührt).

**Vorrang anderer Senken (v1.20.0):** Vor beiden Schichten wird der Sensorwert zum
*effektiven* Überschuss (``_effective_surplus``):
- **Vorrang-Sperre** (optionale Entität) ``on`` -> Überschuss = 0, Heizstab aus.
- **Akku-Vorrang** (optionaler Akku-Leistungssensor): ``Überschuss − Akku-Ladung``, außer
  der Ladestand liegt auf/über ``pv_battery_soc_limit``. Akku-Sensor nicht lesbar ->
  Überschuss = 0 (fail-safe: lieber kein Anheben als den Akku leerziehen).
- **Nur über der Normal-Zieltemperatur (v2.3.1):** Darunter geht Warmwasser vor Akku, die
  WP-Stufen rechnen mit dem rohen Überschuss. Der Heizstab (COP ≈ 1) wartet weiter.
- **Nur bei PV-Ladung (v2.3.1):** Lädt der Akku aus dem Netz (z. B. Notstrom-Reserve), gibt
  es keinen Vorrang – die Ladung hat mit dem PV-Überschuss nichts zu tun.
Der Morgen-Start hängt nicht am Überschuss und bleibt in allen Fällen unberührt – bei
Vorrang fährt die WP also nur die Grundladung auf Basis in ECO. Eine laufende
Mindestlaufzeit wird respektiert (Verdichterschutz, max. ``pv_min_run``).

**Modus (AP4):** ``base`` -> ECO, ``Erhöht``/``Boost`` -> AUTO, idempotent. Harte
Invariante: AUTO nur, wenn der geschriebene Sollwert ≤ ``WP_MAX_TEMP`` ist – oberhalb
zieht das Gerät laut Datenblatt selbsttätig den Heizstab (unbelegter Teil der
Nutzerannahme). Mit Boost == Erhöht-Ziel ist das konstruktiv erfüllt. Rangfolge: Die
Leiter tritt bei Modus-Schreibzugriffen zurück, wenn Legionellen-Schutz oder Notheizung
aktiv sind – beide besitzen dann den Modus.

**ELEC** ist seit v1.16.0 **keine PV-Eskalation mehr** – reine Notfall-Option in
``emergency.py`` (``CONF_EMERGENCY_MODE``), weil Reg 1 ein *Wert* ist (kein Bitfeld) und
"ELEC als Bit schalten" nicht existiert.

Nur im **Coordinator**-Modus aktiv; in **Aus**/**Executor** steigt ``async_evaluate``
sofort aus. Schreibzugriffe sind idempotent (nur bei Abweichung).

**Config-Änderungen mitten im Lauf:** Jede Options-Änderung außerhalb ``LIVE_OPTION_KEYS``
lädt die Integration komplett neu (auch dieser Controller wird neu instanziiert). Läuft die
WP dabei gerade, wird der vorgefundene Sollwert für den Rest dieses Zyklus **gehalten** –
eine z. B. reduzierte Normaltemperatur senkt einen bereits laufenden Erhöht-Zyklus nicht
mitten drin ab. Erst wenn die WP wieder aus ist, greift die (ggf. neue) Config normal ab
dem nächsten Zyklus.
"""

from __future__ import annotations

import logging
from datetime import time, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
import homeassistant.util.dt as dt_util

from .const import (
    BATTERY_SIGN_CHARGE_NEGATIVE,
    BIT_BOOST,
    CONF_PV_BATTERY_SENSOR,
    CONF_PV_BATTERY_SIGN,
    CONF_PV_BATTERY_SOC_LIMIT,
    CONF_PV_BATTERY_SOC_SENSOR,
    CONF_PV_BOOST_ONLY_NEGATIVE_PRICE,
    CONF_PV_COLDSTART,
    CONF_PV_COLDSTART_DELTA,
    CONF_PV_DEBOUNCE,
    CONF_PV_ESCALATION,
    CONF_PV_GOAL_DEADLINE,
    CONF_PV_GOAL_ENABLED,
    CONF_PV_GOAL_RATE,
    CONF_PV_HEATER_POWER,
    CONF_PV_HIGH,
    CONF_PV_HOLD,
    CONF_PV_MAX_STARTS,
    CONF_PV_MIN_OFF,
    CONF_PV_MIN_RUN,
    CONF_PV_MODE,
    CONF_PV_MORNING_ENABLED,
    CONF_PV_MORNING_TIME,
    CONF_PV_NEGATIVE_PRICE_SENSOR,
    CONF_PV_POWER_ENTITY,
    CONF_PV_PRIORITY_LOCK,
    CONF_PV_SENSOR,
    CONF_PV_TEMP_BASE,
    CONF_PV_TEMP_NORMAL,
    CONF_VISIT_HEATER,
    DEFAULT_PV_BATTERY_SIGN,
    DEFAULT_PV_BATTERY_SOC_LIMIT,
    DEFAULT_PV_COLDSTART,
    DEFAULT_PV_COLDSTART_DELTA,
    DEFAULT_PV_DEBOUNCE,
    DEFAULT_PV_GOAL_DEADLINE,
    DEFAULT_PV_GOAL_ENABLED,
    DEFAULT_PV_GOAL_RATE,
    DEFAULT_PV_HEATER_POWER,
    DEFAULT_PV_HIGH,
    DEFAULT_PV_HOLD,
    DEFAULT_PV_MAX_STARTS,
    DEFAULT_PV_MIN_OFF,
    DEFAULT_PV_MIN_RUN,
    DEFAULT_PV_MORNING_ENABLED,
    DEFAULT_PV_MORNING_TIME,
    DEFAULT_PV_TEMP_BASE,
    DEFAULT_PV_TEMP_NORMAL,
    DEFAULT_VISIT_HEATER,
    DEVICE_START_K,
    DOMAIN,
    MODE_AUTO,
    MODE_ECO,
    PV_ESC_BOOST,
    PV_ESC_NONE,
    PV_MODE_COORDINATOR,
    REG_FUNCTION,
    REG_MODE,
    REG_SET_TEMP,
    REG_STATUS,
    REG_TANK_TOP,
    REG_WATER_TEMP,
    SET_TEMP_MAX,
    SET_TEMP_MIN,
    STATUS_HEATPUMP,
    WP_MAX_TEMP,
)
from .energy import state_float

_LOGGER = logging.getLogger(__name__)

# HA-Logbuch-Event (entkoppelt vom logbook-Component, stabiler String).
_EVENT_LOGBOOK_ENTRY = "logbook_entry"

# Der Morgen-Start ist auf **einmal pro Kalendertag** begrenzt. Das „heute schon
# gefeuert"-Datum wird in einer Statusdatei (HA-Store) persistiert, damit ein
# HA-Neustart es nicht erneut auslöst (im RAM wäre es nach dem Neustart leer).
# Zusätzlich ein Zeitfenster ab der Morgen-Uhrzeit als Absicherung: war HA den
# ganzen Vormittag aus und kommt erst abends hoch, soll kein Abend-Kaltstart als
# „Morgen-Start" laufen.
_STORAGE_VERSION = 1
_MORNING_WINDOW_H = 3

# Leerlauf-Schutz (v1.21.0): Läuft der Verdichter nach einem von der Leiter ausgelösten
# Start (Morgen-Start/Kaltstart) nicht innerhalb dieser Zeit an, lag das Wasser innerhalb
# der geräteeigenen Wiedereinschalt-Hysterese. Real lief er bislang 3–3,5 min nach dem
# Anheben an; 10 min lassen genug Luft für Abtau-/Anlaufverzögerungen.
_DEAD_START_S = 10 * 60

# Tagesziel (v2.3.0): so lange nach der Frist wird noch gestartet (z. B. HA war aus),
# danach gilt das Ziel für den Tag als verpasst.
_GOAL_GRACE_H = 3
# Mindestdefizit (K) für einen eigenen Start: per PV bzw. zur Frist. 1 K unter dem Ziel
# lohnt keinen Verdichterstart.
_GOAL_DELTA_PV = 3
_GOAL_DELTA_DEADLINE = 2
# Nachheizen nach erreichtem Tagesziel (v2.8.2), K unter dem Ziel, bezogen auf Reg 7 (Mittelwert).
# Bei 5 K löste es öfter aus, ohne einen kalten Morgen mehr abzufangen; bei 7 K zu selten.
_GOAL_RESERVE_K = 6

# Akku-Vorrang (v2.3.0): einmal aufgehoben, gilt er erst so viele Prozentpunkte unter
# ``pv_battery_soc_limit`` wieder – sonst springt er an der Grenze im Minutentakt.
_SOC_HYSTERESIS = 5

# Netzladung (v2.3.1): Bei PV-Ladung kann der Akku nicht mehr aufnehmen als den Überschuss
# (PV − Haus). Liegt die Ladung länger als die Entprellzeit um so viel W darüber, kommt sie
# aus dem Netz. Gemessen 28.12.: PV-Ladung höchstens 234 W darüber und nur für einzelne
# Messwerte (Sensoren melden versetzt), Netzladung dauerhaft ~3700 W. Der Anteil fängt
# Wandlungsverluste und Messfehler großer Akkus ab.
_GRID_CHARGE_MARGIN_W = 300
_GRID_CHARGE_MARGIN_SHARE = 0.1


# Leistungssensoren dürfen in W, kW oder MW vorliegen (device_class power). Ohne
# Umrechnung würde ein Akku-Sensor mit 2,7 kW als 2,7 W abgezogen (praktisch wirkungslos).
_POWER_FACTOR = {"W": 1.0, "kW": 1000.0, "MW": 1_000_000.0}

# Vorrang-Grund (``_effective_surplus``) -> Status-Zustand, wenn die Leiter auf Normal steht.
_PRIORITY_STATES = {
    "battery": "priority_battery",
    "lock": "priority_lock",
    "battery_unknown": "priority_sensor",
}


def _parse_time(raw, default: time = time(10, 0)) -> time:
    """"HH:MM" / "HH:MM:SS" -> time; bei Unsinn ``default``."""
    try:
        parts = str(raw).split(":")
        return time(int(parts[0]), int(parts[1]))
    except (ValueError, IndexError):
        return default


class PvController:
    """Coordinator-Modus: WP-Zyklus (Schicht 1) + Heizstab/Boost (Schicht 2)."""

    def __init__(self, hass: HomeAssistant, store_factory=Store) -> None:
        self.hass = hass
        self._store_factory = store_factory
        # Schicht 1 (WP-Zyklus): entprellter Ziel-Zustand (Basis/Erhöht).
        self._wp_target: float | None = None   # aktueller WP-Zyklus-Sollwert (Basis/Erhöht)
        self._wp_cand: float | None = None      # entprellter Kandidat
        self._wp_since = None
        # Schicht 2 (Heizstab/Boost): asymmetrisch entprellter An/Aus-Zustand
        # (Ein = volle Entprellzeit, Aus = sofort, s. Modul-Docstring AP3).
        self._heater_on = False
        self._heater_cand: bool | None = None
        self._heater_since = None
        self._boost_applied = False            # Boost-Bit von uns gesetzt?
        # Geräte-Gesamtleistung unmittelbar vor dem letzten Heizstab-Einschalten
        # (optionale Verfeinerung der Heizstab-Leistungsschätzung, AP3).
        self._power_baseline: float | None = None
        # Tages-Kaltstart (AP6a): eigener Entpreller (Wasser < Erhöht + Überschuss).
        self._coldstart_cand: bool | None = None
        self._coldstart_since = None
        self._coldstart_ready = False
        # Anti-Takt (jetzt für jede Anhebung bei stehender WP relevant, nicht mehr
        # nur für den Morgen-Start).
        self._off_since = None
        self._was_running: bool | None = None
        # Mindestlaufzeit (v1.16.4): Zeitpunkt, seit dem die WP UNUNTERBROCHEN läuft.
        self._run_since = None
        # Lief die WP schon beim (Neu-)Start/Reload dieses Controllers, wird der
        # dann vorgefundene Sollwert für den Rest dieses Laufs gehalten – eine
        # zeitgleiche Config-Änderung (z. B. reduzierte Normaltemperatur) darf
        # einen bereits laufenden Zyklus nicht mitten drin absenken/anheben.
        # Löst sich, sobald die WP wieder aus ist; danach gilt die (ggf. neue)
        # Config normal ab dem nächsten Zyklus.
        self._hold_run = False
        # Logbuch.
        self._last_logged: int | None = None
        self._setpoint_eid: str | None = None
        # Manueller Eingriff (Display/HA): Sollwert-Schutz bis zum nächsten Morgen-Start.
        self._last_written: int | None = None  # zuletzt SELBST geschriebener Sollwert
        self._manual_hold = False              # manueller Eingriff aktiv -> Sollwert nicht überschreiben
        self._manual_day = None                # Kalendertag, an dem der Override begann (Fallback-Release)
        self._last_kick_day = None             # Datum des letzten Morgen-Starts (1×/Tag)
        self._starts_day = None                # Datum, für das _starts_count zählt (AP6a)
        self._starts_count = 0                 # von der Leiter ausgelöste Starts an _starts_day
        self._store: Store | None = None       # Persistenz für _last_kick_day/_starts_*
        self._loaded = False                   # Store schon einmal geladen?
        self._pv_high_clamped_warned = False   # einmalige Warnung bei verdrehtem pv_high
        # Zuletzt von der Leiter geschriebener Sollwert, PERSISTIERT (v1.20.0). Anders als
        # ``_last_written`` (Manuell-Erkennung, nur RAM) überlebt er den Reload, den ein
        # Wechsel des PV-Modus auslöst – nur so kann der frische Controller beim Verlassen
        # des Coordinator-Modus erkennen, dass der Erhöht-Sollwert noch seiner ist.
        self._owned_setpoint: int | None = None
        # Leerlauf-Schutz (v1.21.0): Zeitpunkt + Tag des letzten Starts, dessen Anlauf noch
        # aussteht, und die Wassertemperatur, bei der heute ein Start leer lief (ein neuer
        # Kaltstart verlangt dann tieferes Wasser – sonst Endlosschleife aus Leerlauf-Starts).
        self._start_pending = None
        self._start_pending_day = None
        self._dead_start_water: int | None = None
        self._dead_start_day = None
        # Tagesziel (v2.3.0). Persistiert: Tag, an dem das Ziel erreicht wurde, und Grund
        # des laufenden, von uns dafür gestarteten Zyklus ("pv"/"deadline"/"reserve"). Ohne Letzteren
        # hielte ``_hold_run`` nach einem Neustart 65 °C bis zum Laufende, auch aus dem Netz.
        self._goal_day = None
        self._reserve_day = None               # Tag, an dem das Ziel wieder geöffnet wurde
        self._goal_run: str | None = None
        self._goal_cand: bool | None = None    # Entprellung des PV-Starts (``_track_sun``)
        self._goal_since = None
        self.goal_ready = False
        self._goal_retry_at = None             # frühester neuer Versuch nach Leerlauf-Start
        self._goal_info: dict = {}             # Status-Attribute
        # Akku-Vorrang gerade aufgehoben? (Hysterese, v2.3.0)
        self._soc_released = False
        # v2.3.1: Beginn der vermuteten Netzladung; Wasser unter Normal -> kein Akku-Vorrang.
        self._grid_since = None
        self._water_first: bool | None = None
        # Live-Status (vom Diagnose-Sensor gelesen): aktueller Regel-Zustand.
        #   state: off | base | normal | boost | manual | held
        #          | goal_open | goal_heat (Tagesziel offen bzw. Lauf dafür, v2.3.0)
        #          | visit (Besuchsmodus regelt, v2.6.0)
        #   (interne Keys – die Anzeigetexte lauten Normal/Erhöht/Boost, s. Übersetzungen)
        self.status: dict = {
            "state": "off", "surplus": None, "setpoint": None,
            "running": None, "heater": False,
            "wp_target": None, "manual_hold": False, "boost_owned": False,
            "starts_today": 0,
            "surplus_raw": None, "battery_charge": None, "priority": None, "grid_charge": None,
            "goal_reached": None, "goal_latest_start": None, "goal_reason": None, "goal_temp": None,
        }
        # Zerlegung des effektiven Überschusses (v1.20.0) für den Status-Sensor.
        self._surplus_info: dict = {}
        # Angezeigter Vorrang-Grund + Zeitpunkt, zu dem er zuletzt galt (nur Anzeige):
        # hält den Status eine Entprellzeit lang, damit er in der Dämmerung nicht im
        # Poll-Takt zwischen „Normal" und „Vorrang" springt (Logbuch-Flut).
        self._prio_shown: str | None = None
        self._prio_seen = None

    def _set_status(self, state, surplus, setpoint, running, heater) -> None:
        self.status = {
            "state": state,
            "surplus": None if surplus is None else round(float(surplus)),
            "setpoint": None if setpoint is None else int(setpoint),
            "running": running,
            "heater": heater,
            # T4: für die Simulation/Diagnose direkt einsehbare Besitzstände
            # (sonst nur über private Attribute prüfbar).
            "wp_target": self._wp_target,
            "manual_hold": self._manual_hold,
            "boost_owned": self._boost_applied,
            "starts_today": self._starts_today(self._starts_day) if self._starts_day else 0,
            "surplus_raw": self._surplus_info.get("surplus_raw"),
            "battery_charge": self._surplus_info.get("battery_charge"),
            "priority": self._surplus_info.get("priority"),
            "grid_charge": self._surplus_info.get("grid_charge"),
            "goal_reached": self._goal_info.get("reached"),
            "goal_latest_start": self._goal_info.get("latest_start"),
            "goal_reason": self._goal_info.get("reason"),
            "goal_temp": self._goal_info.get("temp"),
        }

    async def _ensure_loaded(self, coordinator) -> None:
        """Persistierten Tagesplan-Stand einmalig aus der Statusdatei laden.

        Überlebt HA-Neustarts UND Reloads: sowohl der Morgen-Start-Tag als auch der
        Tages-Startzähler (AP6a) hängen an dieser Datei, nicht am In-Memory-Zustand des
        Controllers – ein Reload (z. B. durch eine nicht-live Options-Änderung) darf das
        Tageskontingent nicht zurücksetzen.
        """
        if self._loaded:
            return
        self._loaded = True
        self._store = self._store_factory(
            self.hass, _STORAGE_VERSION, f"{DOMAIN}_pv_{coordinator.entry.entry_id}"
        )
        try:
            data = await self._store.async_load()
        except Exception:  # noqa: BLE001
            data = None
        if data:
            if data.get("last_kick_day"):
                self._last_kick_day = dt_util.parse_date(data["last_kick_day"])
            if data.get("starts_day"):
                self._starts_day = dt_util.parse_date(data["starts_day"])
            self._starts_count = int(data.get("starts_count") or 0)
            # K2: Boost-Bit-Besitz laden, BEVOR irgendein früher Rückzugspfad
            # (pv_mode != coordinator, Legionellenlauf) greift - sonst kann ein
            # frisch instanziierter Controller (Neustart/Reload) einen von ihm
            # selbst gesetzten Heizstab-Bit nie wieder erkennen und aufräumen.
            self._boost_applied = bool(data.get("boost_applied", False))
            # C13: sonst wiederholt sich die pv_high-Warnung nach jedem Neustart.
            self._pv_high_clamped_warned = bool(data.get("pv_high_clamped_warned", False))
            if data.get("owned_setpoint") is not None:
                self._owned_setpoint = int(data["owned_setpoint"])
            if data.get("goal_day"):
                self._goal_day = dt_util.parse_date(data["goal_day"])
            self._goal_run = data.get("goal_run")
            if data.get("reserve_day"):
                self._reserve_day = dt_util.parse_date(data["reserve_day"])

    async def _save_store(self) -> None:
        if self._store is None:
            return
        await self._store.async_save({
            "last_kick_day": self._last_kick_day.isoformat() if self._last_kick_day else None,
            "starts_day": self._starts_day.isoformat() if self._starts_day else None,
            "starts_count": self._starts_count,
            "boost_applied": self._boost_applied,
            "pv_high_clamped_warned": self._pv_high_clamped_warned,
            "owned_setpoint": self._owned_setpoint,
            "goal_day": self._goal_day.isoformat() if self._goal_day else None,
            "goal_run": self._goal_run,
            "reserve_day": self._reserve_day.isoformat() if self._reserve_day else None,
        })

    async def _mark_kicked(self, day) -> None:
        """Morgen-Start-Tag setzen und in die Statusdatei schreiben."""
        self._last_kick_day = day
        await self._save_store()

    def _starts_today(self, day) -> int:
        """Anzahl der von der Leiter ausgelösten Starts am gegebenen Tag (AP6a)."""
        return self._starts_count if self._starts_day == day else 0

    async def _register_start(self, day) -> None:
        """Einen von der Leiter ausgelösten Start zählen (Morgen-Start ODER Kaltstart
        teilen sich dieses Kontingent – zusammen i. d. R. ein Lauf/Tag)."""
        if self._starts_day != day:
            self._starts_day = day
            self._starts_count = 0
        self._starts_count += 1
        await self._save_store()

    def _reset(self) -> None:
        self._wp_cand = None
        self._wp_since = None
        self._heater_cand = None
        self._heater_since = None
        self._coldstart_cand = None
        self._coldstart_since = None
        self._coldstart_ready = False
        self._goal_cand = None
        self._goal_since = None
        self.goal_ready = False
        self._goal_retry_at = None
        self._goal_info = {}
        self._hold_run = False
        self._run_since = None
        self._start_pending = None
        # Manuellen Sollwert-Schutz beim Verlassen des Coordinator-Modus lösen.
        self._manual_hold = False
        self._manual_day = None
        self._last_written = None

    async def _write_setpoint(self, coordinator, target: int) -> bool:
        """Sollwert schreiben und als zuletzt SELBST geschriebenen Wert merken.

        Nur über diesen Pfad geschriebene Werte aktualisieren ``_last_written``;
        User-Wege (Number-/Water-Heater-Entity) laufen über
        ``coordinator.async_write_register`` und fassen ihn nicht an – so lässt
        sich ein fremder (manueller) Eingriff sicher unterscheiden.

        ``_last_written`` wird **nur bei erfolgreichem Schreiben** fortgeschrieben:
        Bei einem abgelehnten Zugriff bliebe sonst der alte Registerwert stehen,
        während ``_last_written`` schon den neuen Zielwert trüge – die nächste
        Auswertung hielte die Abweichung für einen manuellen Eingriff und die
        Leiter würde sich für den Rest des Tages zurückziehen.
        """
        ok = await coordinator.write_value(REG_SET_TEMP, target)
        if ok:
            self._last_written = target
            if self._owned_setpoint != target:
                self._owned_setpoint = target
                await self._save_store()
        return ok

    def _announce(self, coordinator, target: int, surplus: float, up: bool) -> None:
        """Sollwert-Wechsel ins HA-Logbuch (Dedup auf den Zielwert -> wenige Einträge)."""
        if target == self._last_logged:
            return
        self._last_logged = target
        if self._setpoint_eid is None:
            self._setpoint_eid = er.async_get(self.hass).async_get_entity_id(
                "number", DOMAIN, f"{coordinator.entry.entry_id}_set_temp"
            )
        verb = "angehoben" if up else "abgesenkt"
        payload = {
            "name": "BWWP PV-Überschuss",
            "message": f"Ziel {verb} auf {target} °C (Überschuss {surplus:.0f} W)",
            "domain": DOMAIN,
        }
        if self._setpoint_eid:
            payload["entity_id"] = self._setpoint_eid
        self.hass.bus.async_fire(_EVENT_LOGBOOK_ENTRY, payload)

    def _temps(self, o: dict) -> tuple[float, float]:
        """(Erhöht-Zieltemp, Basis-Zieltemp), Gerätegrenze erzwungen.

        Erhöht ist seit AP2 zugleich die Boost-Zieltemperatur (Boost ist eine
        Leistungssenke, keine eigene Temperaturstufe) und muss daher unabhängig von
        ``pv_temp_high`` (nur noch für den Executor relevant) auf ``WP_MAX_TEMP``
        begrenzt werden – das ist die harte Invariante aus AP4.

        C11: beide Stufen fährt der Verdichter allein (Regel 3) - vorher klemmte
        nur ``t_normal``, ``t_base`` kam ungeklemmt zurück (asymmetrisch zur
        eigenen Begründung oben). Beide gehören auf ``WP_MAX_TEMP``.
        """
        t_normal = float(o.get(CONF_PV_TEMP_NORMAL, DEFAULT_PV_TEMP_NORMAL))
        t_base = float(o.get(CONF_PV_TEMP_BASE, DEFAULT_PV_TEMP_BASE))
        t_base = min(max(t_base, float(SET_TEMP_MIN)), float(WP_MAX_TEMP))
        t_normal = min(max(t_normal, t_base), float(WP_MAX_TEMP))
        return t_normal, t_base

    async def _clamp_pv_high(self, hoch: float, p_heater_nominal: float) -> float:
        """``pv_high`` gegen die Heizstab-Nennleistung klemmen (AP3, Sicherheitsventil).

        Verletzt die Konfiguration ``pv_high >= P_heizstab + 50``, schaltet der Heizstab
        in den Netzbezug hinein ab (die Reserve wird negativ). Hochklemmen + einmalig
        warnen statt stillschweigend takten lassen. Die Warn-Flagge ist persistiert
        (C13) - sonst wiederholt sie sich nach jedem Neustart.
        """
        min_hoch = p_heater_nominal + 50
        if hoch >= min_hoch:
            return hoch
        if not self._pv_high_clamped_warned:
            _LOGGER.warning(
                "PV: pv_high (%.0f W) liegt unter Heizstableistung + 50 W (%.0f W) -> "
                "auf %.0f W hochgeklemmt, sonst schaltet der Heizstab in den Netzbezug "
                "hinein ab",
                hoch, min_hoch, min_hoch,
            )
            self._pv_high_clamped_warned = True
            await self._save_store()
        return min_hoch

    def _heater_power_watts(self, o: dict, nominal: float) -> float:
        """Geschätzte Heizstab-Leistung für die Verfügbar-Normalisierung (AP3).

        Ohne konfigurierte Leistungs-Entität: der Nennwert (Datenblatt, ohmsche Last,
        exakt – ein Messsensor ist nicht erforderlich). Mit Entität: der real gemessene
        Einschalt-Zuwachs (Ist-Leistung minus Baseline unmittelbar vor dem Einschalten),
        plausibilitätsgeklemmt auf [0,7·Nennwert, 1,3·Nennwert]; außerhalb -> Rückfall auf
        den Nennwert (z. B. beim allerersten Einschalten, wenn noch keine Baseline vorliegt).
        """
        entity = o.get(CONF_PV_POWER_ENTITY)
        if not entity:
            return nominal
        power_now = state_float(self.hass, entity)
        if not self._heater_on:
            # Heizstab aus: Baseline für die nächste Einschaltung nachführen.
            if power_now is not None:
                self._power_baseline = power_now
            return nominal
        if power_now is None or self._power_baseline is None:
            return nominal
        measured = power_now - self._power_baseline
        if 0.7 * nominal <= measured <= 1.3 * nominal:
            return measured
        return nominal

    def _negative_price(self, o: dict) -> bool:
        """True, wenn ein optionaler Negativpreis-Sensor konfiguriert und aktiv ist.

        Kein Sensor konfiguriert -> immer False (sicherer Fallback: kein fälschliches
        Zuschalten). Erwartet einen ``binary_sensor``/``input_boolean``, der die aktuelle
        Viertelstunde als Negativ-/Null-Preis markiert (z. B. eigenes Template über
        Tibber/aWATTar/Nordpool – die Integration berechnet den Preis nicht selbst).
        """
        entity_id = o.get(CONF_PV_NEGATIVE_PRICE_SENSOR)
        if not entity_id:
            return False
        state = self.hass.states.get(entity_id)
        return state is not None and state.state == "on"

    def _power_w(self, entity_id: str | None) -> float | None:
        """Zustand eines Leistungssensors in **W** (``kW``/``MW`` werden umgerechnet,
        fehlende/unbekannte Einheit gilt als W – Verhalten wie bis v1.19)."""
        value = state_float(self.hass, entity_id)
        if value is None:
            return None
        state = self.hass.states.get(entity_id)
        unit = getattr(state, "attributes", {}).get("unit_of_measurement") if state else None
        return value * _POWER_FACTOR.get(unit, 1.0)

    def _below_normal(self, water, t_base: float, running: bool) -> bool:
        """Warmwasser vor Akku? Ab ``_GOAL_DELTA_PV`` unter Normal, bis Normal erreicht ist.

        Ohne Abstand würde jedes Grad unter Normal einen eigenen Verdichterstart auslösen.
        Nach einem Neustart fehlt die Vorgeschichte: Eine laufende WP heizt dann zu Ende.
        """
        if water is None:
            return False
        if water >= t_base:
            self._water_first = False
        elif water <= t_base - _GOAL_DELTA_PV:
            self._water_first = True
        elif self._water_first is None:
            self._water_first = running
        return self._water_first

    def _effective_surplus(self, o: dict, raw: float, now, below_normal: bool) -> tuple[float, float]:
        """Rohen Sensorwert in den *effektiven* Überschuss übersetzen (v1.20.0).

        Rückgabe ``(WP-Stufen, Heizstab)``. Beide sind gleich, außer Warmwasser hat Vorrang
        oder der Akku lädt aus dem Netz (v2.3.1): Dann rechnen die WP-Stufen mit dem rohen
        Wert, der Heizstab weiter abzüglich der Akku-Ladung.

        Hintergrund: Die Regelung erwartet einen einspeisungsbasierten Überschuss.
        Ein Template ``PV − Hausverbrauch`` enthält bei Hybrid-Wechselrichtern aber die
        Akku-Ladung, weil der Akku in der Bilanz ein eigener Zweig ist und nicht im
        Hausverbrauch steckt. Live-Fall 14.10.: Kaltstart bei 400–950 W „Überschuss",
        der exakt der Akku-Ladeleistung entsprach (Einspeisung ≈ 0).

        Reihenfolge:
        1. Vorrang-Sperre ``on`` -> 0. Nur ``on`` sperrt; ``unavailable`` nicht (eine
           offline Wallbox lädt auch kein Auto).
        2. Kein Akku-Sensor -> roher Wert (Verhalten wie bis v1.19).
        3. Ladestand ≥ ``pv_battery_soc_limit`` -> roher Wert (Akku-Ladung zählt wieder),
           bis er ``_SOC_HYSTERESIS`` Punkte darunter fällt (v2.3.0). Live-Fall 28.12.:
           Der Vorrang sprang bei 94–95 % mehrfach um und verzögerte den Start.
           SoC nicht lesbar -> Vorrang gilt weiter (konservativ).
        4. Akku-Sensor nicht lesbar -> 0 (fail-safe, s. Modul-Docstring).
        5. Wasser unter Normal oder Netzladung -> roher Wert für die WP-Stufen.
        6. sonst ``max(0, roh − Akku-Ladung)``.

        Die Heizstab-Normalisierung (``verfügbar = Überschuss + P_heizstab``) bleibt
        damit korrekt: Solange der Akku noch Leistung aufnehmen kann, ist die Einspeisung
        0 und ``verfügbar`` liegt unter ``pv_high`` (≥ P_heizstab + 50) -> Heizstab aus.
        Erst ein gesättigter Akku (Einspeisung > 0) lässt ihn zu.
        """
        info: dict = {"surplus_raw": round(raw), "battery_charge": None, "priority": None,
                      "grid_charge": False, "heater_block": False}
        self._surplus_info = info
        grid_since, self._grid_since = self._grid_since, None

        lock = o.get(CONF_PV_PRIORITY_LOCK)
        if lock:
            state = self.hass.states.get(lock)
            if state is not None and state.state == "on":
                info["priority"] = "lock"
                info["heater_block"] = True
                return 0.0, 0.0

        battery = o.get(CONF_PV_BATTERY_SENSOR)
        if not battery:
            return raw, raw

        soc_eid = o.get(CONF_PV_BATTERY_SOC_SENSOR)
        if soc_eid:
            soc = state_float(self.hass, soc_eid)
            limit = float(o.get(CONF_PV_BATTERY_SOC_LIMIT, DEFAULT_PV_BATTERY_SOC_LIMIT))
            if soc is not None:
                self._soc_released = soc >= (
                    limit - _SOC_HYSTERESIS if self._soc_released else limit
                )
                if self._soc_released:
                    return raw, raw

        value = self._power_w(battery)
        if value is None:
            info["heater_block"] = True
            if below_normal:
                return raw, 0.0
            info["priority"] = "battery_unknown"
            return 0.0, 0.0
        if o.get(CONF_PV_BATTERY_SIGN, DEFAULT_PV_BATTERY_SIGN) == BATTERY_SIGN_CHARGE_NEGATIVE:
            value = -value
        charge = max(0.0, value)
        info["battery_charge"] = round(charge)
        strict = max(0.0, raw - charge)
        if charge - raw >= max(_GRID_CHARGE_MARGIN_W, _GRID_CHARGE_MARGIN_SHARE * charge):
            self._grid_since = grid_since or now
            debounce_s = o.get(CONF_PV_DEBOUNCE, DEFAULT_PV_DEBOUNCE) * 60
            info["grid_charge"] = (now - self._grid_since).total_seconds() >= debounce_s
        if below_normal or info["grid_charge"]:
            return raw, strict
        # Ab 50 W, damit Messrauschen eines ruhenden Akkus den Status nicht flattern lässt.
        # Ohne PV-Überschuss gibt es nichts, was der Akku der WP wegnehmen könnte.
        if charge >= 50 and raw >= 50:
            info["priority"] = "battery"
        return strict, strict

    def _start_allowed(self, o: dict, running: bool, now) -> bool:
        """Anti-Takt für JEDE Sollwert-Anhebung bei stehender WP (Morgen-Start UND
        Tages-Kaltstart, AP6a): läuft die WP -> ok; sonst nach Mindest-Stillstand."""
        if running:
            return True
        if self._off_since is None:
            return True
        min_off_s = o.get(CONF_PV_MIN_OFF, DEFAULT_PV_MIN_OFF) * 60
        return (now - self._off_since).total_seconds() >= min_off_s

    @staticmethod
    def _debounced(cand_attr, since_attr, want, now, debounce_s, controller, applied):
        """Generischer Entpreller: gibt den neuen angewandten Wert zurück.

        Ändert sich ``want``, startet der Timer neu; erst wenn ``want`` die
        Entprellzeit stabil bleibt, wird er übernommen, sonst bleibt ``applied``.
        """
        if getattr(controller, cand_attr) != want:
            setattr(controller, cand_attr, want)
            setattr(controller, since_attr, now)
            return applied
        since = getattr(controller, since_attr)
        if since is not None and (now - since).total_seconds() >= debounce_s:
            return want
        return applied

    async def _apply_mode(self, coordinator, data, want_mode: int, target: int) -> None:
        """ECO/AUTO nach WP-Zyklus-Stufe setzen (AP4), idempotent.

        Rangfolge: Die Notheizung hat Vorrang für den Modus – hier zurücktreten, wenn sie
        gerade forciert (analog zum Legionellen-Guard in ``async_evaluate``, aber nur für
        den Modus – die Notheizung besitzt kein Sollwert-Feld).
        Nur die eigene Domäne (ECO/AUTO) wird angefasst; ein fremd gesetzter Modus (ELEC =
        Notheizung im Modus "elec", VAC = Nutzer) bleibt unberührt.
        Harte Invariante: AUTO nur, wenn der Sollwert ≤ ``WP_MAX_TEMP`` ist – oberhalb
        zieht das Gerät laut Datenblatt selbsttätig den Heizstab (unbelegter Teil der
        Nutzerannahme, s. Plan). Mit Boost == Erhöht-Ziel (AP2) ist das konstruktiv
        erfüllt.

        W1: eine Verletzung wird geklemmt + geloggt, NICHT mehr per ``assert``
        geworfen. Eine ``AssertionError`` hier flog bis ``coordinator._async_update_data``
        durch (``UpdateFailed`` -> alle Entitäten „nicht verfügbar") und – schlimmer –
        verhinderte im selben Poll auch die Auswertung der Notheizung, die danach
        aufgerufen wird. Eine Invariantenverletzung in der PV-Leiter darf die
        Notheizung nicht mit abschalten. Zusätzlich ist ``assert`` unter ``python -O``
        wirkungslos und taugt ohnehin nicht als Laufzeit-Guard.
        """
        if coordinator.emergency.active:
            return
        mode = data.get(REG_MODE)
        if mode is None or mode not in (MODE_ECO, MODE_AUTO):
            return
        if want_mode == MODE_AUTO and target > WP_MAX_TEMP:
            _LOGGER.error(
                "PV: AUTO mit Sollwert %d > WP_MAX_TEMP (%d) verweigert (Invariante AP4 "
                "verletzt) - Modus bleibt unverändert, nächster Poll wird neu bewertet",
                target, WP_MAX_TEMP,
            )
            return
        if mode != want_mode and await coordinator.write_value(REG_MODE, want_mode):
            _LOGGER.debug("PV: Modus -> %s", "AUTO" if want_mode == MODE_AUTO else "ECO")

    def _detect_manual(self, current: int, now) -> None:
        """Manuellen Eingriff (Display/HA) erkennen bzw. am Tageswechsel vergessen.

        Eingriff = Ist-Sollwert weicht vom zuletzt SELBST geschriebenen Wert ab. Läuft seit
        v2.3.0 am Anfang der Auswertung, damit ein Start für das Tagesziel einen gerade
        gesetzten Wert nicht im selben Poll überschreibt.
        """
        if (self._manual_hold and self._manual_day is not None
                and now.date() != self._manual_day):
            self._manual_hold = False
            self._manual_day = None
            self._last_written = None
        if self._last_written is not None and current != int(self._last_written):
            if not self._manual_hold:
                self._manual_hold = True
                self._manual_day = now.date()
                _LOGGER.debug("PV: manueller Eingriff erkannt (Soll %d) -> Schutz bis Morgen-Start/Kaltstart",
                              current)

    async def _end_goal_run(self) -> None:
        """Merker „dieser Lauf dient dem Tagesziel“ löschen."""
        if self._goal_run is not None:
            self._goal_run = None
            await self._save_store()

    async def _track_goal(self, o: dict, data: dict[int, int], now, t_base: float) -> None:
        """Tagesziel erreicht? Läuft vor Legionellen-/Notheizungs-Rücktritt: Jede
        Wärmequelle zählt. Vor der Morgen-Uhrzeit zählt es nicht – sonst gälte Restwärme
        vom Vortag als erreicht, und nach dem Duschen heizte niemand mehr nach."""
        water = data.get(REG_WATER_TEMP)
        if water is None or water < t_base:
            return
        await self._end_goal_run()
        morning = _parse_time(o.get(CONF_PV_MORNING_TIME, DEFAULT_PV_MORNING_TIME))
        if (o.get(CONF_PV_GOAL_ENABLED, DEFAULT_PV_GOAL_ENABLED)
                and now.time() >= morning and self._goal_day != now.date()):
            self._goal_day = now.date()
            await self._save_store()
            _LOGGER.debug("PV: Tagesziel %.0f °C erreicht", t_base)

    @staticmethod
    def goal_times(o: dict, now, deficit: float):
        """(Morgen-Uhrzeit, spätester Start, Ende des Startfensters) für das Tagesziel."""
        morning = _parse_time(o.get(CONF_PV_MORNING_TIME, DEFAULT_PV_MORNING_TIME))
        morning_dt = now.replace(hour=morning.hour, minute=morning.minute,
                                 second=0, microsecond=0)
        deadline = _parse_time(o.get(CONF_PV_GOAL_DEADLINE, DEFAULT_PV_GOAL_DEADLINE), time(15, 0))
        deadline_dt = max(morning_dt, now.replace(hour=deadline.hour, minute=deadline.minute,
                                                  second=0, microsecond=0))
        rate = max(0.5, float(o.get(CONF_PV_GOAL_RATE, DEFAULT_PV_GOAL_RATE)))
        latest = max(morning_dt, deadline_dt - timedelta(hours=max(0.0, deficit) / rate))
        return morning_dt, latest, deadline_dt + timedelta(hours=_GOAL_GRACE_H)

    def _track_sun(self, o: dict, want: bool, raw: float | None, now) -> None:
        """``goal_ready`` nachführen: genug Überschuss für den Start zum Tagesziel, entprellt.

        Gerechnet wird mit dem rohen Überschuss, also auch, wenn der Akku lädt. Im Besuch nutzt
        ``visit.py`` den Merker für die tägliche Ladung.
        """
        if (want and raw is not None and raw > 0
                and raw >= float(o.get(CONF_PV_COLDSTART, DEFAULT_PV_COLDSTART))
                and self._surplus_info.get("priority") != "lock"):
            debounce_s = o.get(CONF_PV_DEBOUNCE, DEFAULT_PV_DEBOUNCE) * 60
            self.goal_ready = self._debounced(
                "_goal_cand", "_goal_since", True, now, debounce_s, self, self.goal_ready
            )
        else:
            self._goal_cand = None
            self._goal_since = None
            self.goal_ready = False

    async def _start_goal(self, coordinator, data, reason: str, temp: float,
                          t_base: float, current: int, now) -> bool:
        """Lauf für das Tagesziel starten (Sollwert ``temp``, AUTO); False = Schreibfehler.

        Das Gerät startet erst, wenn Tank oben 5 K unter dem Sollwert liegt, auch in AUTO (alle
        Starts 18.–28.12.). Ist das schon mit der Normal-Zieltemperatur erfüllt, reicht sie; bei
        Überschuss hebt die Leiter den laufenden Zyklus danach wie üblich an. Sonst ist der
        Erhöht-Sollwert die Starthilfe, ebenso wenn heute schon ein Start leer lief. Beendet wird
        der Lauf in beiden Fällen bei der Normal-Zieltemperatur.
        """
        top = data.get(REG_TANK_TOP)
        if (top is not None and top <= t_base - DEVICE_START_K
                and self._dead_start_day != now.date()):
            temp = t_base
        target = int(min(max(int(temp), SET_TEMP_MIN), SET_TEMP_MAX))
        if current != target and not await self._write_setpoint(coordinator, target):
            return False
        self._wp_target = temp
        self._wp_cand = None
        self._wp_since = None
        self._goal_run = reason
        # Auch ohne Schreibzugriff (Sollwert stand schon richtig) gehört der Lauf der Leiter –
        # sonst bliebe AUTO stehen, wenn der PV-Modus mittendrin abgeschaltet wird.
        self._owned_setpoint = target
        self._start_pending, self._start_pending_day = now, now.date()
        await self._register_start(now.date())   # speichert auch ``_goal_run``
        await self._apply_mode(coordinator, data, MODE_AUTO, target)
        self._last_logged = target
        why = {"pv": "PV-Überschuss", "reserve": "Speicher abgekühlt"}.get(reason, "Frist")
        msg = f"Tagesziel {t_base:.0f} °C: Start ({why})"
        if target > t_base:
            msg += f", Soll zum Starten {target} °C"
        _LOGGER.info("PV: %s", msg)
        payload = {"name": "BWWP PV-Überschuss", "message": msg, "domain": DOMAIN}
        if self._setpoint_eid is None:
            self._setpoint_eid = er.async_get(self.hass).async_get_entity_id(
                "number", DOMAIN, f"{coordinator.entry.entry_id}_set_temp"
            )
        if self._setpoint_eid:
            payload["entity_id"] = self._setpoint_eid
        self.hass.bus.async_fire(_EVENT_LOGBOOK_ENTRY, payload)
        return True

    async def _check_dead_start(self, coordinator, running: bool, current: int,
                                water: float, t_base: float, now) -> None:
        """Leerlauf-Schutz (v1.21.0): Start ohne Verdichteranlauf erkennen und zurücknehmen.

        Hebt die Leiter den Sollwert an, während das Wasser noch innerhalb der
        Wiedereinschalt-Hysterese des Geräts liegt, läuft der Verdichter nicht an. Bisher
        blieb dann Erhöht/AUTO stehen und der Start war vom Tageskontingent abgezogen –
        ohne jede Wärme. Jetzt nach ``_DEAD_START_S``:

        - Start zurück ins Kontingent (nur am selben Tag),
        - Leiter zurück auf Normal (Sollwert/Modus folgen in diesem Poll über Schritt 5/7),
        - die Wassertemperatur merken: ein neuer Kaltstart verlangt heute mindestens 2 K
          tieferes Wasser (sonst startete er nach ``pv_min_off`` sofort wieder leer),
        - Logbuch-Eintrag mit Wasser/Soll – liefert nebenbei die echte Geräte-Hysterese.

        Ein manueller Eingriff in der Zwischenzeit beendet die Überwachung (der Nutzer
        besitzt dann den Sollwert).
        """
        if self._start_pending is None:
            return
        if running or self._manual_hold:
            self._start_pending = None
            return
        if (now - self._start_pending).total_seconds() < _DEAD_START_S:
            return
        start_day = self._start_pending_day
        self._start_pending = None
        if self._starts_day == start_day and self._starts_count > 0:
            self._starts_count -= 1
            await self._save_store()
        self._dead_start_water = int(water)
        self._dead_start_day = now.date()
        self._wp_target = t_base
        self._wp_cand = None
        self._wp_since = None
        msg = (f"Leerlauf-Start: Verdichter lief bei Wasser {water:.0f} °C und Soll "
               f"{current} °C nicht an – zurück auf Normal, Start nicht gezählt")
        _LOGGER.info("PV: %s", msg)
        payload = {"name": "BWWP PV-Überschuss", "message": msg, "domain": DOMAIN}
        # Am Sollwert verankern wie ``_announce`` – sonst taucht der Eintrag im
        # entitätsgefilterten „Regelverlauf“ des Dashboards nicht auf.
        if self._setpoint_eid:
            payload["entity_id"] = self._setpoint_eid
        self.hass.bus.async_fire(_EVENT_LOGBOOK_ENTRY, payload)

    def _shown_priority(self, now, hold_s: float) -> str | None:
        """Vorrang-Grund für die Status-Anzeige, um ``hold_s`` nachgehalten."""
        prio = self._surplus_info.get("priority")
        if prio in _PRIORITY_STATES:
            self._prio_shown, self._prio_seen = prio, now
            return prio
        if self._prio_shown and self._prio_seen is not None \
                and (now - self._prio_seen).total_seconds() < hold_s:
            return self._prio_shown
        self._prio_shown = self._prio_seen = None
        return None

    async def _release_setpoint(self, coordinator, data: dict[int, int], o: dict) -> None:
        """Beim Verlassen des Coordinator-Modus einen eigenen Erhöht-Zustand räumen (v1.20.0).

        Vorher blieb das Gerät nach „PV-Modus: Aus" (oder Executor) mitten im Zyklus auf
        Erhöht/AUTO stehen – niemand schrieb es mehr zurück (Simulations-Befund). Jetzt
        einmalig zurück auf die Normal-Zieltemperatur und ECO, aber **nur**, wenn der
        Sollwert noch genau der ist, den die Leiter selbst geschrieben hat, und er über
        der Normal-Zieltemperatur liegt. Ein manueller Eingriff (anderer Sollwert) bleibt
        unberührt; der Modus wird nur von AUTO auf ECO gestellt (ELEC/VAC = fremd).

        Läuft Legionellen-Schutz oder Notheizung, besitzen diese Sollwert/Modus – dann
        später erneut versuchen (der Merker bleibt stehen). Ein Legionellen-Lauf stellt
        danach seinen gemerkten Sollwert wieder her; ist das der PV-Erhöht-Wert, greift
        die Rückgabe im Folgepoll.
        """
        owned = self._owned_setpoint
        if owned is None:
            return
        if (coordinator.legionella.active or coordinator.visit.active
                or coordinator.emergency.active):
            return
        current = data.get(REG_SET_TEMP)
        mode = data.get(REG_MODE)
        if current is None or mode is None:
            return
        _, t_base = self._temps(o)
        base = int(min(max(int(t_base), SET_TEMP_MIN), SET_TEMP_MAX))
        # ``_goal_run``: Lauf für das Tagesziel ohne Erhöht-Stufe steht auf Basis/AUTO.
        if int(current) == owned and (owned > base or self._goal_run is not None):
            ok = await coordinator.write_value(REG_SET_TEMP, base)
            if ok and mode == MODE_AUTO:
                ok = await coordinator.write_value(REG_MODE, MODE_ECO)
            if not ok:
                return   # nächster Poll versucht es erneut
            _LOGGER.info("PV-Regelung verlassen: Sollwert %d -> %d, Modus ECO", owned, base)
        self._owned_setpoint = None
        await self._save_store()

    def _update_heater(self, o: dict, want: bool, now) -> None:
        """``_heater_on`` nachführen: Ein = volle Entprellzeit, Aus = sofort.

        Sperre bzw. unlesbarer Akku (``heater_block``): Überschuss ist künstlich 0. Der Heizstab
        muss dann explizit aus – ``verfügbar = 0 + P_heizstab`` könnte mit gemessener Leistung
        (bis 1,3 × Nennwert) sonst über ``pv_high`` liegen und ihn halten.
        """
        only_negative = bool(o.get(CONF_PV_BOOST_ONLY_NEGATIVE_PRICE, False))
        if (want and not self._surplus_info["heater_block"]
                and (not only_negative or self._negative_price(o))):
            debounce_s = o.get(CONF_PV_DEBOUNCE, DEFAULT_PV_DEBOUNCE) * 60
            self._heater_on = self._debounced(
                "_heater_cand", "_heater_since", True, now, debounce_s, self, self._heater_on
            )
        else:
            self._heater_cand = None
            self._heater_since = None
            self._heater_on = False

    async def _heater_assist(self, coordinator, data: dict[int, int], o: dict, now,
                             t_base: float, reheating: bool) -> float | None:
        """Heizstab bei hohem Überschuss im Besuch bzw. während der Notheizung (v2.8.0).

        Rückgabe: Überschuss nach Akku-Vorrang für den Status. Ohne lesbaren PV-Sensor bleibt
        der Heizstab aus. Ein von Hand gesetztes Boost-Bit bleibt immer unberührt.
        """
        raw = self._power_w(o.get(CONF_PV_SENSOR))
        if raw is None:
            self._surplus_info = {}
            await self._release_heater(coordinator, data)
            return None
        _, surplus = self._effective_surplus(o, raw, now, self._below_normal(
            data.get(REG_WATER_TEMP), t_base, bool(self._was_running)))
        nominal = float(o.get(CONF_PV_HEATER_POWER, DEFAULT_PV_HEATER_POWER))
        high = await self._clamp_pv_high(float(o.get(CONF_PV_HIGH, DEFAULT_PV_HIGH)), nominal)
        power = self._heater_power_watts(o, nominal)
        available = surplus + (power if self._heater_on else 0.0)
        allowed = (bool(o.get(CONF_VISIT_HEATER, DEFAULT_VISIT_HEATER))
                   or o.get(CONF_PV_ESCALATION) == PV_ESC_BOOST)
        self._update_heater(o, allowed and reheating and available >= high, now)
        await self._apply_heater(coordinator, data, surplus)
        return surplus

    async def _release_heater(self, coordinator, data: dict[int, int]) -> None:
        """Heizstab-Bit (Boost) einmalig ausräumen, unabhängig vom Überschuss (K6/K7).

        Idempotent über ``_apply_heater``: schreibt nur, wenn wir das Bit laut
        ``_boost_applied`` selbst besitzen und es laut Register noch gesetzt ist.
        """
        self._heater_on = False
        self._heater_cand = None
        self._heater_since = None
        await self._apply_heater(coordinator, data, 0.0)

    def _track_running(self, data: dict[int, int], now, t_base: float) -> bool:
        """Anti-Takt-/Mindestlaufzeit-Zeitstempel pflegen (AP6b), UNABHÄNGIG von
        einer Legionellen-/Notheizungs-Pause (W6).

        Vorher lag diese Buchführung hinter dem Legionellen-Guard: über einen
        mehrstündigen Lauf alterte ``_off_since`` weiter, obwohl der Verdichter
        lief -> ``_start_allowed`` gab danach sofort frei, der Mindest-Stillstand
        war umgangen.
        """
        running = bool((data.get(REG_STATUS) or 0) & STATUS_HEATPUMP)
        if running:
            self._off_since = None
            if not self._was_running:
                self._run_since = now          # steigende Flanke: Zyklus beginnt
        elif self._was_running:
            self._off_since = now
            self._run_since = None
            self._hold_run = False
            # Zyklus abgeschlossen -> Sollwert/Modus zurück auf Basis, auch mitten am
            # Tag (AP6b). Damit gilt nachts die Basis-Zieltemperatur in ECO – bewusst
            # ohne zusätzliche Absenkung, s. Modul-Docstring.
            self._wp_target = t_base
            self._wp_cand = None
            self._wp_since = None
        self._was_running = running
        return running

    async def async_evaluate(self, coordinator, data: dict[int, int], now=None) -> None:
        o = coordinator.entry.options
        # K2/K7: Boost-Besitz (``_boost_applied``) VOR jedem frühen Rückzugspfad
        # laden - sonst kann ein frisch instanziierter Controller (Neustart/
        # Reload) sein eigenes gesetztes Bit unten nicht erkennen und aufräumen.
        await self._ensure_loaded(coordinator)
        now = now or dt_util.now()

        if o.get(CONF_PV_MODE) != PV_MODE_COORDINATOR:
            # K7: ein noch gesetztes Boost-Bit vor dem Rücktritt räumen - ``_reset()``
            # fasst ``_heater_on``/``_boost_applied`` bewusst nicht an (Sollwert-Schutz
            # ist etwas anderes), und ein Reload (``CONF_PV_MODE`` ist bewusst nicht in
            # ``LIVE_OPTION_KEYS``) würde den Heizstab sonst endgültig verwaist lassen.
            if self._boost_applied:
                await self._release_heater(coordinator, data)
            await self._release_setpoint(coordinator, data, o)
            await self._end_goal_run()
            self._reset()
            self._surplus_info = {}
            self._set_status("off", None, None, None, False)
            return

        t_normal, t_base = self._temps(o)
        # F3: Liegt Erhöht nicht über Normal (Number-Entities validieren nicht
        # gegeneinander), gibt es keine Erhöht-Stufe. Ohne diesen Merker trafen alle
        # ``>= t_normal - 0.5``-Vergleiche auch die Basis -> Status „Erhöht" und Modus
        # AUTO rund um die Uhr (auch nachts, ohne ECO-Fenster).
        elevated_ok = t_normal > t_base
        goal_enabled = bool(o.get(CONF_PV_GOAL_ENABLED, DEFAULT_PV_GOAL_ENABLED))
        await self._track_goal(o, data, now, t_base)

        # Läuft gerade die Legionellen-Desinfektion, besitzt sie Sollwert/Modus
        # (65 °C). Die PV-Sollwert-Regelung pausiert, damit sie nicht dagegen
        # schreibt (bzw. den 65-°C-Sollwert als manuellen Eingriff fehldeutet).
        if coordinator.legionella.active:
            self._track_running(data, now, t_base)   # W6: Zeitstempel laufen weiter
            self._start_pending = None   # Leerlauf-Schutz: Lauf gehört jetzt Legionellen
            await self._end_goal_run()
            # K6: lief der Heizstab beim Start des Laufs, muss das Bit SOFORT (ein
            # Poll) geräumt werden - sonst bleibt es für die gesamte, ausdrücklich
            # timeoutlose Laufdauer stehen (verletzt die eigene Zusicherung
            # "Aus sofort", s. Modul-Docstring AP3).
            if self._boost_applied:
                await self._release_heater(coordinator, data)
            return

        # v2.6.0: Im Besuchsmodus besitzt ``visit.py`` Sollwert und Modus. Danach steht das
        # Register auf Normal/ECO, die Leiter beginnt dort ohne Manuell-Erkennung neu.
        if coordinator.visit.active:
            self._track_running(data, now, t_base)
            self._start_pending = None
            await self._end_goal_run()
            surplus = await self._heater_assist(coordinator, data, o, now, t_base,
                                                coordinator.visit.reheating)
            self._wp_target = t_base
            self._wp_cand = self._wp_since = None
            self._last_written = None
            self._manual_hold = self._hold_run = False
            self._manual_day = None
            if self._owned_setpoint is not None:
                self._owned_setpoint = None
                await self._save_store()
            self._goal_info = {}
            self._track_sun(o, now >= self.goal_times(o, now, 0)[0],
                            self._surplus_info.get("surplus_raw"), now)
            self._set_status("visit", surplus, data.get(REG_SET_TEMP), self._was_running,
                             self._heater_on)
            return

        # W5: die Notheizung besitzt Sollwert UND Modus, solange sie aktiv ist (s.
        # Modul-Docstring "Rangfolge") - bislang prüfte das nur ``_apply_mode`` für
        # den Modus. Ohne diesen Guard konnte z. B. ein überschussgetriebener
        # Kaltstart trotzdem 65 °C schreiben, während das Gerät gerade wegen
        # kritischer Temperatur auf ELEC forciert ist: ``emergency.py`` hält
        # ``recover_at = max(recover, Sollwert)`` - der frische 65-°C-Sollwert
        # verlängert den ELEC-Lauf, obwohl die WP dabei aus bleibt (COP ≈ 1 bis
        # zu einem Ziel, das nur der Heizstab erreicht).
        if coordinator.emergency.active:
            running = self._track_running(data, now, t_base)   # W6: Zeitstempel laufen weiter
            self._start_pending = None
            # In ELEC heizt der Heizstab schon allein, dort gibt es nichts zuzuschalten.
            surplus = await self._heater_assist(coordinator, data, o, now, t_base,
                                                data.get(REG_MODE) == MODE_AUTO)
            self._set_status("boost" if self._heater_on else "base", surplus,
                             data.get(REG_SET_TEMP), running, self._heater_on)
            return

        raw_surplus = self._power_w(o.get(CONF_PV_SENSOR))
        if raw_surplus is None:
            if not goal_enabled:
                return
            # Der Start zur Frist darf nicht am PV-Sensor hängen: ohne Wert kein Überschuss.
            raw_surplus = 0.0
        # v1.20.0: Vorrang-Sperre / Akku-Vorrang -> effektiver Überschuss. Ab hier
        # arbeiten alle Stufen (Kaltstart, Piggyback, Halten, Heizstab) nur noch darauf –
        # Ausnahme: der PV-Start für das offene Tagesziel (roher Wert, v2.3.0).
        surplus, heater_surplus = self._effective_surplus(
            o, raw_surplus, now, self._below_normal(
                data.get(REG_WATER_TEMP), t_base,
                bool((data.get(REG_STATUS) or 0) & STATUS_HEATPUMP)))
        running = self._track_running(data, now, t_base)

        current = data.get(REG_SET_TEMP)
        if current is None:
            return
        current = float(current)
        water_known = data.get(REG_WATER_TEMP) is not None
        water = float(data.get(REG_WATER_TEMP) or 0)

        hold = float(o.get(CONF_PV_HOLD, DEFAULT_PV_HOLD))
        p_heater_nominal = float(o.get(CONF_PV_HEATER_POWER, DEFAULT_PV_HEATER_POWER))
        hoch = await self._clamp_pv_high(float(o.get(CONF_PV_HIGH, DEFAULT_PV_HIGH)), p_heater_nominal)
        choice = o.get(CONF_PV_ESCALATION, PV_ESC_NONE)
        debounce_s = o.get(CONF_PV_DEBOUNCE, DEFAULT_PV_DEBOUNCE) * 60

        # Normalisierung (AP3): "verfügbar" ist invariant gegen die eigene
        # Heizstab-Schalthandlung – Grundlage für Schicht 2 (nicht für Schicht 1, das
        # Anheben des Sollwerts erzeugt keine Zusatzlast).
        p_heater = self._heater_power_watts(o, p_heater_nominal)
        own_heater = p_heater if self._heater_on else 0.0
        available = heater_surplus + own_heater
        wp_available = surplus + own_heater

        # WP-Zyklus-Ziel aus dem Ist ableiten, falls noch nicht bekannt (frischer
        # Start/Reload). Bewusst der *unveränderte* Register-Sollwert, nicht anhand der
        # (ggf. gerade geänderten) Zieltemperaturen neu einsortiert – sonst würde z. B.
        # eine reduzierte Normaltemperatur einen laufenden Erhöht-Zyklus beim Reload
        # sofort neu bewerten und absenken.
        if self._wp_target is None:
            self._wp_target = current
            # Ein Lauf für das Tagesziel wird nicht gehalten: er endet bei der Normal-
            # Zieltemperatur, auch wenn HA zwischendurch neu gestartet ist.
            if running and self._goal_run is None:
                self._hold_run = True

        # Baseline für die Manuell-Erkennung setzen, falls noch nie selbst geschrieben.
        if self._last_written is None:
            self._last_written = int(current)
        self._detect_manual(int(current), now)

        max_starts = int(o.get(CONF_PV_MAX_STARTS, DEFAULT_PV_MAX_STARTS))

        # 1) Fixer Morgen-Start (der klassische Kaltstart): max. 1×/Tag (über die
        #    persistierte ``_last_kick_day`` – überlebt Neustarts) und nur im
        #    Zeitfenster ab der Morgen-Uhrzeit (kein Abend-Kaltstart nach Neustart).
        morning = _parse_time(o.get(CONF_PV_MORNING_TIME, DEFAULT_PV_MORNING_TIME))
        morning_dt = now.replace(hour=morning.hour, minute=morning.minute,
                                 second=0, microsecond=0)
        in_morning_window = morning_dt <= now < morning_dt + timedelta(hours=_MORNING_WINDOW_H)
        # Bei aktivem Tagesziel endet hier nur der manuelle Schutz; den Start übernimmt 1b).
        if ((goal_enabled or o.get(CONF_PV_MORNING_ENABLED, DEFAULT_PV_MORNING_ENABLED))
                and in_morning_window and self._last_kick_day != now.date()):
            await self._mark_kicked(now.date())
            # Natürlicher täglicher Reset: ein evtl. manueller Sollwert-Schutz
            # endet mit dem Morgen-Start; die PV-Steuerung übernimmt wieder.
            self._manual_hold = False
            self._manual_day = None
            self._last_written = None
            # Der Morgen-Start ist der GARANTIERTE Tagesstart, keine Überschuss-Reaktion:
            # deshalb Basis-Zieltemperatur in ECO (nicht Erhöht/AUTO). Sonst lüde er an
            # trüben Tagen den vollen Speicher aus dem Netz. Die Anhebung auf Erhöht +
            # AUTO passiert danach von selbst über den Piggyback-Zweig in Schicht 1 –
            # OHNE erneutes ``_register_start()`` (die WP läuft dann bereits).
            #
            # WICHTIG – ``int(current) != target``: Seit die Nachtabsenkung entfallen
            # ist, steht der Sollwert nachts ohnehin schon auf der Basis. Ohne diese
            # Prüfung schriebe der Morgen-Start 50 auf 50 (wirkungslos), verbrauchte
            # dabei aber das Tageskontingent – und der überschussgetriebene Kaltstart
            # käme den ganzen Tag nicht mehr zum Zug. Ein Start wird deshalb nur
            # gezählt, wenn der Sollwert tatsächlich angehoben wird.
            target = int(min(max(int(t_base), SET_TEMP_MIN), SET_TEMP_MAX))
            if (not goal_enabled
                    and water < t_base and current < t_normal and int(current) != target
                    and self._starts_today(now.date()) < max_starts
                    and self._start_allowed(o, running, now)):
                self._wp_target = t_base
                await self._write_setpoint(coordinator, target)
                await self._register_start(now.date())
                self._start_pending, self._start_pending_day = now, now.date()
                await self._apply_mode(coordinator, data, MODE_ECO, target)
                _LOGGER.debug("PV: Morgen-Start Soll -> %d (ECO, Überschuss %.0f W)", target, surplus)
                self._announce(coordinator, target, surplus, up=True)
                self._set_status("base", surplus, target, running, False)
                return

        # 2) Tages-Kaltstart (AP6a): überschussgetrieben, mit MINDESTDEFIZIT.
        #    Nutzt denselben Anti-Takt-Guard wie der Morgen-Start (``_start_allowed``
        #    gilt für jede Anhebung bei stehender WP).
        #
        #    Warum ein Mindestdefizit (v1.16.3): Die frühere Bedingung ``water < t_normal``
        #    war fast immer wahr, weil ``t_normal`` typischerweise auf der Verdichtergrenze
        #    (65 °C) steht und der Speicher nie exakt dort liegt – er verliert ständig
        #    Wärme. Real belegt am 12.08.: Bei Wasser 61 °C und Ziel 65 °C wurde der
        #    Verdichter für **4 K** angeworfen. Das ist die schlechteste Wärme des Tages:
        #    oberhalb 60 °C fällt die Aufheizrate laut Feldmessung von 6,0 auf 3,9 K/h
        #    (schlechtester COP), die obersten Grad haben den höchsten Stillstandsverlust,
        #    und die Anlaufverluste verteilen sich auf sehr wenig gewonnene Wärme.
        #    Der Kaltstart soll einen *spürbar entleerten* Speicher laden, nicht die
        #    letzten Grad nachpolieren.
        await self._check_dead_start(coordinator, running, int(current), water, t_base, now)
        coldstart_w = float(o.get(CONF_PV_COLDSTART, DEFAULT_PV_COLDSTART))

        # 1b) Tagesziel mit Frist (v2.3.0), s. Modul-Docstring.
        if self._goal_run and not running and self._start_pending is None:
            # Lauf zu Ende (oder leer gelaufen), bevor das Ziel erreicht war.
            await self._end_goal_run()
            # Lief der direkte Start (Normal-Zieltemperatur) leer, folgt sofort die Starthilfe.
            direct_failed = (elevated_ok and self._dead_start_day == now.date()
                             and current <= t_base)
            self._goal_retry_at = now if direct_failed else now + timedelta(
                minutes=float(o.get(CONF_PV_MIN_OFF, DEFAULT_PV_MIN_OFF)))
        goal_active = False
        if goal_enabled:
            deficit = t_base - water
            _, latest, goal_end = self.goal_times(o, now, deficit)
            reached = self._goal_day == now.date()
            # Nachheizen (v2.8.2): erreicht bzw. verpasst, seitdem aber deutlich abgekühlt.
            if (water_known and not running and self._start_pending is None
                    and self._goal_run is None
                    and deficit >= _GOAL_RESERVE_K and (reached or now >= goal_end)
                    and self._reserve_day != now.date()):
                self._reserve_day = now.date()
                self._goal_day = None
                reached = False
                await self._save_store()
            reserve = self._reserve_day == now.date()
            if reserve:
                goal_end = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            goal_active = (water_known and not reached
                           and (morning_dt <= now < goal_end or self._goal_run is not None))
            self._goal_info = {
                "reached": reached,
                "latest_start": (latest.isoformat() if goal_active and not running
                                 and deficit >= _GOAL_DELTA_DEADLINE else None),
                "reason": self._goal_run,
                "temp": round(t_base),
            }
            can_start = (
                goal_active and not running and not self._manual_hold
                and self._start_pending is None and now < goal_end
                and self._start_allowed(o, running, now)
                and (self._goal_retry_at is None or now >= self._goal_retry_at)
            )
            self._track_sun(o, can_start and deficit >= _GOAL_DELTA_PV, raw_surplus, now)
            reason = None
            if self.goal_ready:
                reason = "pv"
            elif can_start and deficit >= _GOAL_DELTA_DEADLINE and now >= latest:
                reason = "reserve" if reserve else "deadline"
            if reason and await self._start_goal(
                    coordinator, data, reason, t_normal if elevated_ok else t_base,
                    t_base, int(current), now):
                self._goal_cand = None
                self._goal_since = None
                self.goal_ready = False
                self._goal_info["reason"] = reason
                self._set_status("goal_heat", surplus, self._last_written, running, False)
                return
            if running and goal_active:
                self._goal_info["reason"] = self._goal_run or (
                    "pv" if elevated_ok and self._wp_target >= t_normal - 0.5 else "device")
        else:
            self._goal_info = {}

        coldstart_delta = float(o.get(CONF_PV_COLDSTART_DELTA, DEFAULT_PV_COLDSTART_DELTA))
        if self._dead_start_day != now.date():
            self._dead_start_water = None   # Tageswechsel: Sperre aus dem Leerlauf vergessen
        coldstart_eligible = (
            elevated_ok and not running and water <= t_normal - coldstart_delta
            # Kein zweiter Kaltstart, solange der erste noch auf den Verdichteranlauf wartet
            # bzw. die Leiter schon auf Erhöht steht: Lief der Verdichter nicht innerhalb der
            # Entprellzeit an, feuerte der Kaltstart bisher erneut und zählte einen weiteren
            # Start (Simulation: zwei Starts in 10 min, Kontingent verbrannt).
            and self._start_pending is None and self._wp_target < t_normal - 0.5
            and self._starts_today(now.date()) < max_starts
            # Leerlauf-Schutz: bei dieser Wassertemperatur lief heute schon ein Start leer.
            # 2 K Abstand – mit nur 1 K liefe bei langsamer Abkühlung (≈ 0,3 K/h) jedes
            # weitere Grad erneut leer an (Simulation: 62 -> 61 -> 60 °C, je 10 min AUTO).
            and (self._dead_start_water is None or water <= self._dead_start_water - 2)
        )
        coldstart_want = (
            # F1: ``> 0`` zusätzlich – sonst ist ``pv_coldstart = 0`` (Number-Entity
            # erlaubt 0) bei 0 W immer erfüllt und es wird nachts aus Akku/Netz gestartet.
            # Kaltstart gehört zu den WP-Stufen -> deren Überschuss, nicht der des Heizstabs.
            coldstart_eligible and wp_available > 0 and wp_available >= coldstart_w
            and self._start_allowed(o, running, now)
        )
        if coldstart_want:
            self._coldstart_ready = self._debounced(
                "_coldstart_cand", "_coldstart_since", True, now, debounce_s,
                self, self._coldstart_ready,
            )
        else:
            self._coldstart_cand = None
            self._coldstart_since = None
            self._coldstart_ready = False
        if self._coldstart_ready:
            self._coldstart_ready = False
            self._coldstart_cand = None
            self._coldstart_since = None
            self._manual_hold = False
            self._manual_day = None
            self._last_written = None
            self._wp_target = t_normal
            target = int(min(max(int(t_normal), SET_TEMP_MIN), SET_TEMP_MAX))
            await self._write_setpoint(coordinator, target)
            await self._register_start(now.date())
            self._start_pending, self._start_pending_day = now, now.date()
            await self._apply_mode(coordinator, data, MODE_AUTO, target)
            _LOGGER.debug("PV: Kaltstart Soll -> %d (Überschuss %.0f W)", target, surplus)
            self._announce(coordinator, target, surplus, up=True)
            self._set_status("normal", surplus, target, running, False)
            return

        # 3) Schicht 1 – WP-Zyklus-Ziel (Basis/Erhöht, entprellt, roher Überschuss). Der
        #    Zwischenwert-Zweig wird bewusst EXPLIZIT geprüft (nicht als `else`): seit
        #    v1.13.2 wird ``_wp_target`` aus dem *rohen* Register gebootstrappt (35..75,
        #    nicht zwingend eine Stufe). Ein bares `else` würde einen Bootstrap-Wert
        #    ungeprüft wie die höchste Stufe behandeln.
        #
        #    F2: ``> 0`` zusätzlich zum Halte-Puffer – bei ``pv_hold = 0`` war
        #    ``Überschuss >= 0`` sonst immer wahr und JEDER laufende Zyklus (auch der der
        #    Notheizung) wurde ohne Überschuss auf Erhöht/AUTO angehoben. Mit Akku-Vorrang
        #    ist der effektive Überschuss oft exakt 0 – dort schlug das direkt durch.
        has_surplus = surplus > 0 and surplus >= hold
        if not elevated_ok:                          # F3: keine Erhöht-Stufe konfiguriert
            wp_want = t_base
        elif self._wp_target >= t_normal - 0.5:     # aktuell Erhöht
            wp_want = t_normal if (has_surplus or self._heater_on) else t_base
        elif self._wp_target <= t_base + 0.5:       # aktuell Basis: nur Piggyback anheben
            wp_want = t_normal if (running and has_surplus) else t_base
        else:                                        # Bootstrap-Zwischenwert (kein Kaltstart!)
            wp_want = t_normal if (running and has_surplus) else t_base

        # Mindestlaufzeit (v1.16.4, ersetzt die Abbruch-Entprellung aus 1.16.3). Real
        # belegt am 13.08.: Kaltstart 10:53, WP läuft 10:56, um 11:00 bricht der
        # Überschuss von 10 kW auf null ein (Wolke), nach 5 min Entprellung fällt der
        # Sollwert auf Basis unter die Wassertemperatur -> Zyklus nach 10 Minuten
        # abgewürgt. Ab 11:05 lag der Überschuss wieder bei 2700 W im Mittel – die
        # beste Stunde des Tages blieb ungenutzt.
        #
        # Läuft der Verdichter, ist sein Start bereits bezahlt; ihn wegen einer
        # durchziehenden Wolke abzubrechen verschenkt genau diese Investition und
        # kostet sie beim Neustart erneut. Ein einmal gestarteter Zyklus wird deshalb
        # für eine garantierte Mindestdauer (``pv_min_run``, Default 30 min) gehalten –
        # unabhängig davon, wie kurz der Überschuss-Einbruch war. Danach gilt wieder
        # die normale Entprellzeit (``pv_debounce``). Symmetrisch zu ``pv_min_off``
        # (Mindest-Stillstand vor dem nächsten Start): zusammen zwei einfache, klar
        # benannte Zeiten statt einer verlängerten Entprellung.
        min_run_s = o.get(CONF_PV_MIN_RUN, DEFAULT_PV_MIN_RUN) * 60
        run_elapsed_s = (now - self._run_since).total_seconds() if self._run_since else None
        holding_min_run = (
            running and elevated_ok
            and self._wp_target >= t_normal - 0.5   # nur relevant, wenn gerade Erhöht läuft
            and run_elapsed_s is not None
            and run_elapsed_s < min_run_s
        )
        # Abbruch-Schutz (v2.3.0): unter der Normal-Zieltemperatur nicht zurückschalten – das
        # stoppte den Verdichter mitten in der Grundladung. Ein für das Tagesziel gestarteter
        # Lauf wird schon während des Anlaufs gehalten (Entprellzeit < Anlaufzeit möglich).
        holding_base = (
            elevated_ok and self._wp_target >= t_normal - 0.5
            and water_known and water < t_base
            and (running or (self._goal_run is not None and self._start_pending is not None))
        )
        if holding_min_run or holding_base:
            wp_want = t_normal   # Halten, unabhängig vom Überschuss
        self._wp_target = self._debounced(
            "_wp_cand", "_wp_since", wp_want, now, debounce_s, self, self._wp_target
        )

        # 4) Schicht 2 – Heizstab/Boost, asymmetrisch entprellt (Ein = volle Zeit, Aus =
        #    sofort, s. Modul-Docstring) auf dem normalisierten "verfügbar".
        self._update_heater(o, choice == PV_ESC_BOOST and running and available >= hoch, now)

        # 5) Effektiver Sollwert: Boost nutzt DENSELBEN Sollwert wie Erhöht (Leistungssenke,
        #    keine eigene Temperaturstufe, AP2) – der WP-Zyklus-Sollwert ist bereits das
        #    Ziel. Ein manueller Eingriff (``_detect_manual``) lässt den Sollwert bis zum
        #    nächsten Morgen-Start/Kaltstart in Ruhe.
        effective = self._wp_target
        target = int(min(max(int(effective), SET_TEMP_MIN), SET_TEMP_MAX))

        # Halte-Sperre (siehe Bootstrap oben): ein beim Reload bereits laufender
        # Zyklus wird nicht mitten drin umgeschrieben – die (ggf. neue) Config
        # greift erst normal, sobald die WP wieder aus ist.
        if not self._manual_hold and not self._hold_run and int(current) != target:
            up = target > int(current)
            await self._write_setpoint(coordinator, target)
            _LOGGER.debug("PV: Soll %d -> %d (%s, Überschuss %.0f W, Heizstab %s)",
                          int(current), target, "hoch" if up else "runter", surplus,
                          "an" if self._heater_on else "aus")
            self._announce(coordinator, target, surplus, up=up)

        # 6) Heizstab-Hardware (Boost-Bit) idempotent setzen/aufräumen.
        await self._apply_heater(coordinator, data, surplus)

        # 7) Modus ECO/AUTO nach WP-Zyklus-Stufe (AP4) – s. _apply_mode für Rangfolge
        #    und die harte Invariante.
        #    WICHTIG: dieselben Sperren wie beim Sollwert oben. Ein manueller Eingriff
        #    umfasst in der Praxis Sollwert UND Modus (am Display/in HA in einem Zug
        #    gesetzt); würde die Leiter hier weiterschreiben, zöge sie ein von Hand
        #    gesetztes AUTO wieder auf ECO zurück, während sie den Sollwert brav in Ruhe
        #    lässt – der Schutz wäre nur halb wirksam. Ebenso beim gehaltenen Zyklus
        #    (``_hold_run``): ein laufender Zyklus wird nicht mitten drin umgestellt.
        #    Der Heizstab (Schritt 6) bleibt bewusst aktiv – er ist überschussgeführt und
        #    hängt nicht am manuell gesetzten Sollwert.
        if not self._manual_hold and not self._hold_run:
            if elevated_ok and self._wp_target >= t_normal - 0.5:   # Erhöht (bzw. Boost)
                want_mode = MODE_AUTO
            elif self._goal_run is not None:         # Tagesziel ohne Erhöht-Stufe
                want_mode = MODE_AUTO
            elif self._wp_target <= t_base + 0.5:   # Basis
                want_mode = MODE_ECO
            else:                                    # Bootstrap-Zwischenwert: konservativ ECO
                want_mode = MODE_ECO
            await self._apply_mode(coordinator, data, want_mode, target)

        # 8) Live-Status für den Diagnose-Sensor ableiten.
        if self._manual_hold:
            # Manueller Eingriff aktiv: Ist-Sollwert steht, Heizstab-Schicht läuft weiter.
            self._set_status("manual", surplus, int(current), running, self._heater_on)
            return
        if self._hold_run:
            # Ein beim Reload bereits laufender Zyklus wird zu Ende gefahren,
            # bevor eine (ggf. neue) Config den Sollwert wieder anfassen darf.
            self._set_status("held", surplus, int(current), running, self._heater_on)
            return
        if self._heater_on:
            state = "boost"
        elif goal_active and (running or self._goal_run is not None):
            state = "goal_heat"
        elif goal_active:
            state = "goal_open"
        elif elevated_ok and self._wp_target >= t_normal - 0.5:
            state = "normal"
        elif (prio := self._shown_priority(now, debounce_s)) is not None:
            # v1.20.0: Grund sichtbar machen, warum nicht angehoben wird (Kachel/Logbuch).
            state = _PRIORITY_STATES[prio]
        else:
            state = "base"
        self._set_status(state, surplus, target, running, self._heater_on)

    async def _apply_heater(self, coordinator, data, surplus: float) -> None:
        """Boost-Bit (Reg 2, bit1) idempotent nach ``self._heater_on`` setzen.

        Boost fährt laut Datenblatt WP **und** Heizstab gemeinsam. ELEC (nur Heizstab,
        WP aus) ist seit v1.16.0 keine PV-Eskalation mehr, sondern eine Notfall-Option in
        ``emergency.py`` – der Modus-Besitz für ELEC liegt dort allein.
        """
        func = data.get(REG_FUNCTION)
        if func is None:
            return
        on = bool(func & BIT_BOOST)
        # Besitz-Merker nur bei erfolgreichem Schreiben umschalten: Bliebe er nach einem
        # abgelehnten Zugriff falsch stehen, würde die Leiter entweder ein Bit löschen,
        # das sie nie gesetzt hat, oder – schlimmer – vergessen, dass sie den Heizstab
        # eingeschaltet hat, und ihn nie wieder ausschalten. Ein Fehlversuch wird beim
        # nächsten Poll ohnehin wiederholt, weil sich weder ``on`` noch ``_heater_on``
        # geändert haben.
        if self._heater_on and not on:
            if await coordinator.write_value(REG_FUNCTION, func | BIT_BOOST):
                self._boost_applied = True
                await self._save_store()   # K2: Besitz überlebt einen Neustart
                _LOGGER.debug("PV: Boost an (Überschuss %.0f W)", surplus)
        elif not self._heater_on and on and self._boost_applied:
            if await coordinator.write_value(REG_FUNCTION, func & ~BIT_BOOST):
                self._boost_applied = False
                await self._save_store()
                _LOGGER.debug("PV: Boost aus")
