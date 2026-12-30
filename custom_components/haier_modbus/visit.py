"""Besuchsmodus (v2.6.0): für einen Zeitraum durchgehend mehr Warmwasser.

Im Besuchszeitraum hält die Integration den Speicher rund um die Uhr auf der
Besuchstemperatur, auch mit Netzstrom. Unabhängig vom PV-Modus.

**Heizen (nur Verdichter):**
- Nachgeheizt wird ab ``_REHEAT_K`` unter der Besuchstemperatur, zu Beginn und nach einer
  geänderten Besuchstemperatur schon ab ``_START_K``.
- Der Sollwert ist die Besuchstemperatur. Ausnahme (``_setpoint``): Das Gerät startet erst, wenn
  Tank oben 5 K unter dem Sollwert liegt (s. docs/geraete-grenzen.md). Ist es unten schon kalt,
  oben aber noch zu warm dafür, steht der Sollwert für diesen Lauf auf ``WP_MAX_TEMP``, bis die
  Besuchstemperatur erreicht ist (Reg 7).
- Modus durchgehend AUTO. Damit löst die Notheizung nicht aus (sie wartet auf ECO).

**Heizstab-Hilfe (abschaltbar, ``visit_heater``):** Fällt die Temperatur trotzdem auf die
Notfall-Schwelle (``emergency_critical``, am dort gewählten Fühler), heizt der Heizstab per
Boost-Bit mit, bis ``_HEATER_SPAN_K`` darüber. Beginn und Ende werden gemeldet
(``visit_notify``, sonst Benachrichtigung in Home Assistant).

**Rangfolge:** ``legionella > visit > emergency > pv``. Während eines Legionellen-Laufs pausiert
der Besuchsmodus; PV-Leiter und Notheizung pausieren, solange er aktiv ist.

**Ende:** Sollwert und Modus gehen zurück auf den Stand vor dem Besuch, mit PV-Regelung auf
Normal/ECO. Ein laufender Zyklus wird vorher bis zu diesem Sollwert zu Ende geheizt. Freigegeben
wird erst, wenn das Register die alten Werte zeigt – sonst hielte die PV-Leiter den
Besuchs-Sollwert für einen Eingriff von Hand.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
import homeassistant.util.dt as dt_util

from .const import (
    BIT_BOOST,
    CONF_EMERGENCY_CRITICAL,
    CONF_EMERGENCY_SENSOR,
    CONF_PV_MODE,
    CONF_PV_TEMP_BASE,
    CONF_VISIT_DAYS,
    CONF_VISIT_ENABLED,
    CONF_VISIT_END,
    CONF_VISIT_HEATER,
    CONF_VISIT_NOTIFY,
    CONF_VISIT_START,
    CONF_VISIT_TEMP,
    DEFAULT_EMERGENCY_CRITICAL,
    DEFAULT_EMERGENCY_SENSOR,
    DEFAULT_PV_TEMP_BASE,
    DEFAULT_VISIT_DAYS,
    DEFAULT_VISIT_HEATER,
    DEFAULT_VISIT_TEMP,
    DOMAIN,
    EMERGENCY_SENSOR_TOP,
    MODE_AUTO,
    MODE_ECO,
    PV_MODE_COORDINATOR,
    PV_MODE_OFF,
    REG_FUNCTION,
    REG_MODE,
    REG_SET_TEMP,
    REG_STATUS,
    REG_TANK_TOP,
    REG_WATER_TEMP,
    SET_TEMP_MIN,
    STATUS_HEATPUMP,
    VISIT_TEMP_MIN,
    WP_MAX_TEMP,
    localized_title,
)

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION = 1
_REHEAT_K = 5        # so weit darf das Wasser unter die Besuchstemperatur fallen
_DEVICE_START_K = 5  # so weit muss Tank oben unter dem Sollwert liegen, damit das Gerät startet
_START_K = 2         # Mindestdefizit zu Beginn; darunter lohnt kein Verdichterstart
_HEATER_SPAN_K = 5   # Heizstab aus bei Notfall-Schwelle + 5 K

_NOTIFY_TEXT = {
    "de": {
        "on": "Besuchsmodus: Das Warmwasser ist auf {temp} °C gefallen. "
              "Der Heizstab hilft jetzt bis {limit} °C mit.",
        "off": "Besuchsmodus: Der Heizstab ist wieder aus, das Warmwasser hat {temp} °C.",
    },
    "en": {
        "on": "Visit mode: the hot water dropped to {temp} °C. "
              "The electric heater now helps up to {limit} °C.",
        "off": "Visit mode: the electric heater is off again, the hot water is at {temp} °C.",
    },
}


# --- Besuchstemperatur -------------------------------------------------------
def _base(o: dict) -> int:
    """Normal-Zieltemperatur, begrenzt auf das, was der Verdichter schafft."""
    base = int(o.get(CONF_PV_TEMP_BASE, DEFAULT_PV_TEMP_BASE))
    return min(max(base, SET_TEMP_MIN), WP_MAX_TEMP)


def temp_min(o: dict) -> int:
    """Kleinste einstellbare Besuchstemperatur: nie unter Normal.

    Ohne PV-Modus gibt es keine Normal-Zieltemperatur; dort begrenzt ``_hold`` auf den Sollwert
    von vor dem Besuch.
    """
    if o.get(CONF_PV_MODE, PV_MODE_OFF) == PV_MODE_OFF:
        return VISIT_TEMP_MIN
    return max(VISIT_TEMP_MIN, _base(o))


def temp(o: dict) -> int:
    """Eingestellte Besuchstemperatur; steigt mit, wenn Normal später höher gestellt wird."""
    return min(max(int(o.get(CONF_VISIT_TEMP, DEFAULT_VISIT_TEMP)), temp_min(o)), WP_MAX_TEMP)


# --- Zeitraum (reine Funktionen: Optionen -> geänderte Optionen) -------------
class VisitPeriodError(ValueError):
    """Unmöglicher Zeitraum; ``key`` = Übersetzungsschlüssel der Fehlermeldung."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


def _parse(raw):
    """ISO-Text -> Ortszeit (Tage zählen damit auch über die Zeitumstellung richtig)."""
    value = dt_util.parse_datetime(raw) if raw else None
    return None if value is None else dt_util.as_local(value)


def period(o: dict):
    """(Beginn, Ende) des Besuchs, je None wenn nicht gesetzt."""
    return _parse(o.get(CONF_VISIT_START)), _parse(o.get(CONF_VISIT_END))


def _days(o: dict) -> timedelta:
    return timedelta(days=float(o.get(CONF_VISIT_DAYS, DEFAULT_VISIT_DAYS)))


def turn_on(o: dict, now) -> dict:
    """Einschalten: eingetragenen Zeitraum nutzen, sonst ab jetzt für die eingestellten Tage."""
    start, end = period(o)
    if start is not None and start > now:
        if end is None:
            end = start + _days(o)
        elif end <= start:
            raise VisitPeriodError("visit_end_before_start")
    else:
        start = now
        if end is None or end <= now:
            end = now + _days(o)
    return {CONF_VISIT_ENABLED: True, CONF_VISIT_START: start.isoformat(),
            CONF_VISIT_END: end.isoformat()}


def turn_off(o: dict, now) -> dict:
    """Ausschalten. Ein begonnener Besuch endet jetzt (nächstes Einschalten zählt neu),
    ein erst geplanter bleibt eingetragen."""
    start, end = period(o)
    changes: dict = {CONF_VISIT_ENABLED: False}
    if (start is None or start <= now) and end is not None and end > now:
        changes[CONF_VISIT_END] = now.isoformat()
    return changes


def set_start(o: dict, value) -> dict:
    """Beginn setzen; ein Ende, das nicht mehr danach liegt, rückt um die Tage nach."""
    _, end = period(o)
    changes = {CONF_VISIT_START: value.isoformat()}
    if end is None or end <= value:
        changes[CONF_VISIT_END] = (value + _days(o)).isoformat()
    return changes


def set_end(o: dict, value, now) -> dict:
    """Ende setzen. Bei eingeschaltetem Besuchsmodus muss es nach Beginn und jetzt liegen."""
    if o.get(CONF_VISIT_ENABLED):
        start, _ = period(o)
        if start is not None and value <= start:
            raise VisitPeriodError("visit_end_before_start")
        if value <= now:
            raise VisitPeriodError("visit_end_past")
    return {CONF_VISIT_END: value.isoformat()}


def set_days(o: dict, days: float, now) -> dict:
    """Dauer setzen; bei laufendem oder geplantem Besuch rückt das Ende mit."""
    start, _ = period(o)
    changes: dict = {CONF_VISIT_DAYS: int(days)}
    if start is not None and (o.get(CONF_VISIT_ENABLED) or start > now):
        changes[CONF_VISIT_END] = (start + timedelta(days=int(days))).isoformat()
    return changes


class VisitController:
    """Hält im Besuchszeitraum die Besuchstemperatur; besitzt so lange Reg 1 und Reg 6."""

    def __init__(self, hass: HomeAssistant, store_factory=Store) -> None:
        self.hass = hass
        self._store_factory = store_factory
        self._store: Store | None = None
        self._loaded = False
        # Alles Folgende ist persistiert: Nach einem Neustart muss klar sein, was vor dem
        # Besuch galt und ob das Boost-Bit uns gehört.
        self.active = False                       # besitzen wir Sollwert und Modus?
        self._saved_setpoint: int | None = None
        self._saved_mode: int | None = None
        self._heating = False                     # Nachheizen angefordert (Hysterese)
        self._target: int | None = None
        self.heater_owned = False                 # Boost-Bit von uns gesetzt?
        self.status: dict = {"state": "off"}

    async def _ensure_loaded(self, coordinator) -> None:
        if self._loaded:
            return
        self._loaded = True
        self._store = self._store_factory(
            self.hass, _STORAGE_VERSION, f"{DOMAIN}_visit_{coordinator.entry.entry_id}"
        )
        try:
            data = await self._store.async_load()
        except Exception:  # noqa: BLE001
            data = None
        if data:
            self.active = bool(data.get("active", False))
            self._saved_setpoint = data.get("saved_setpoint")
            self._saved_mode = data.get("saved_mode")
            self._heating = bool(data.get("heating", False))
            self._target = data.get("target")
            self.heater_owned = bool(data.get("heater_owned", False))

    async def _save_store(self) -> None:
        if self._store is None:
            return
        await self._store.async_save({
            "active": self.active,
            "saved_setpoint": self._saved_setpoint,
            "saved_mode": self._saved_mode,
            "heating": self._heating,
            "target": self._target,
            "heater_owned": self.heater_owned,
        })

    async def remember(self, setpoint: int, mode: int) -> None:
        """Während des Besuchs gewählter Stand (Executor-Programm), gilt danach."""
        self._saved_setpoint, self._saved_mode = int(setpoint), int(mode)
        await self._save_store()

    def _return_to(self, o: dict) -> tuple[int, int]:
        """(Sollwert, Modus) nach dem Besuch."""
        if o.get(CONF_PV_MODE) == PV_MODE_COORDINATOR or self._saved_setpoint is None:
            return _base(o), MODE_ECO
        return int(self._saved_setpoint), int(self._saved_mode)

    async def async_evaluate(self, coordinator, data: dict[int, int], now=None) -> None:
        o = coordinator.entry.options
        await self._ensure_loaded(coordinator)
        now = now or dt_util.now()

        start, end = period(o)
        enabled = bool(o.get(CONF_VISIT_ENABLED, False)) and start is not None and end is not None
        in_period = enabled and start <= now < end
        over = enabled and now >= max(start, end)

        if not self.active and not in_period:
            if over:
                coordinator.set_options({CONF_VISIT_ENABLED: False})
                enabled = False
            planned = start is not None and start > now
            self._set_status(
                ("planned" if enabled else "draft") if planned else "off", start, end)
            return

        water = data.get(REG_WATER_TEMP)
        setpoint = data.get(REG_SET_TEMP)
        mode = data.get(REG_MODE)
        if water is None or setpoint is None or mode is None:
            return

        if coordinator.legionella.active:
            # Heizt ohnehin auf 65 °C und stellt danach unseren Stand wieder her.
            await self._set_heater(coordinator, data, False, water)
            self._set_status("paused", start, end, water)
            return

        if in_period and not self.active:
            if o.get(CONF_PV_MODE) == PV_MODE_COORDINATOR:
                # Nicht der Registerwert: Der kann gerade die Erhöht-Stufe sein.
                self._saved_setpoint, self._saved_mode = _base(o), MODE_ECO
            else:
                # Forciert die Notheizung gerade, ist ECO der wahre Ausgangsmodus.
                self._saved_setpoint = int(setpoint)
                self._saved_mode = MODE_ECO if coordinator.emergency.active else int(mode)
            self.active = True
            self._heating, self._target = False, None
            await self._save_store()
            _LOGGER.info("Besuchsmodus aktiv bis %s", end)

        if in_period:
            await self._hold(coordinator, o, data, start, end)
        else:
            await self._finish(coordinator, o, data, now, start, end)

    async def _hold(self, coordinator, o: dict, data: dict[int, int], start, end) -> None:
        """Im Besuch: Temperatur halten, bei Bedarf mit Heizstab."""
        water = data[REG_WATER_TEMP]
        target = min(max(temp(o), self._return_to(o)[0]), WP_MAX_TEMP)
        running = bool((data.get(REG_STATUS) or 0) & STATUS_HEATPUMP)
        heating = was_heating = self._heating
        if target != self._target:
            heating = water <= target - _START_K
        elif water >= target:
            heating = False
        elif water <= target - _REHEAT_K:
            heating = True
        if (heating, target) != (self._heating, self._target):
            self._heating, self._target = heating, target
            await self._save_store()
        setpoint = self._setpoint(data, target, running, was_heating) if heating else target
        await self._write(coordinator, data, setpoint, MODE_AUTO)

        sensed = water
        if (o.get(CONF_EMERGENCY_SENSOR, DEFAULT_EMERGENCY_SENSOR) == EMERGENCY_SENSOR_TOP
                and data.get(REG_TANK_TOP) is not None):
            sensed = data[REG_TANK_TOP]
        # Geklemmt, damit eine hohe Notfall-Schwelle den Heizstab nicht dauernd anlässt.
        critical = min(float(o.get(CONF_EMERGENCY_CRITICAL, DEFAULT_EMERGENCY_CRITICAL)),
                       target - _HEATER_SPAN_K)
        limit = critical + _HEATER_SPAN_K
        want = bool(o.get(CONF_VISIT_HEATER, DEFAULT_VISIT_HEATER)) and (
            sensed <= critical or (self.heater_owned and sensed < limit))
        await self._set_heater(coordinator, data, want, sensed, limit)

        state = ("heater" if self.heater_owned else "heating" if running
                 else "waiting" if heating else "ready")
        self._set_status(state, start, end, water, target)

    @staticmethod
    def _setpoint(data: dict[int, int], target: int, running: bool, was_heating: bool) -> int:
        """Sollwert zum Nachheizen: Besuchstemperatur, sonst ``WP_MAX_TEMP`` als Starthilfe.

        Einmal gesetzt (oder aus einem laufenden PV-Zyklus übernommen) bleibt die Starthilfe bis
        zum Ende des Laufs: Ob der Verdichter ein Absenken im Lauf übersteht, ist nicht gemessen.
        """
        if data[REG_SET_TEMP] == WP_MAX_TEMP and (running or was_heating):
            return WP_MAX_TEMP
        top = data.get(REG_TANK_TOP)
        if not running and (top is None or top > target - _DEVICE_START_K):
            return WP_MAX_TEMP
        return target

    async def _finish(self, coordinator, o: dict, data: dict[int, int], now, start, end) -> None:
        """Besuch vorbei: laufenden Zyklus abschließen, dann alten Stand wiederherstellen."""
        water = data[REG_WATER_TEMP]
        await self._set_heater(coordinator, data, False, water)
        setpoint, mode = self._return_to(o)
        self._set_status("ending", start, end, water, setpoint)
        running = bool((data.get(REG_STATUS) or 0) & STATUS_HEATPUMP)
        if running and water < min(setpoint, WP_MAX_TEMP):
            return   # Umschalten auf ECO stoppte den Verdichter mitten im Aufheizen
        if data[REG_SET_TEMP] != setpoint or data[REG_MODE] != mode or self.heater_owned:
            await self._write(coordinator, data, setpoint, mode)
            return   # Freigabe erst, wenn das Register die Werte zeigt
        self.active = False
        self._saved_setpoint = self._saved_mode = self._target = None
        self._heating = False
        await self._save_store()
        _LOGGER.info("Besuchsmodus beendet: Sollwert %d °C", setpoint)
        planned = start is not None and start > now
        enabled = bool(o.get(CONF_VISIT_ENABLED, False))
        if enabled and not planned:
            coordinator.set_options({CONF_VISIT_ENABLED: False})
        self._set_status(("planned" if enabled else "draft") if planned else "off", start, end)

    @staticmethod
    async def _write(coordinator, data: dict[int, int], setpoint: int, mode: int) -> None:
        """Nur Abweichungen schreiben; ein Fehlversuch wiederholt sich im nächsten Poll."""
        if data[REG_SET_TEMP] != setpoint:
            await coordinator.write_value(REG_SET_TEMP, setpoint)
        if data[REG_MODE] != mode:
            await coordinator.write_value(REG_MODE, mode)

    async def _set_heater(self, coordinator, data: dict[int, int], want: bool,
                          temp: float, limit: float = 0) -> None:
        """Boost-Bit setzen/räumen. Ein fremd gesetztes Bit (Nutzer, HEMS) bleibt unberührt."""
        func = data.get(REG_FUNCTION)
        if func is None or not (want or self.heater_owned):
            return
        bit = bool(func & BIT_BOOST)
        if want and not bit:
            if not await coordinator.write_value(REG_FUNCTION, func | BIT_BOOST):
                return
            if not self.heater_owned:
                self.heater_owned = True
                await self._save_store()
                _LOGGER.info("Besuchsmodus: Heizstab an (%.0f °C)", temp)
                await self._notify(coordinator, "on", temp, limit)
        elif not want:
            if bit and not await coordinator.write_value(REG_FUNCTION, func & ~BIT_BOOST):
                return
            self.heater_owned = False
            await self._save_store()
            _LOGGER.info("Besuchsmodus: Heizstab aus (%.0f °C)", temp)
            await self._notify(coordinator, "off", temp, limit)

    async def _notify(self, coordinator, event: str, temp: float, limit: float) -> None:
        """Meldung ans Telefon; ohne (gültiges) Ziel als Benachrichtigung in Home Assistant.

        Darf die Regelung nie aufhalten: ``blocking=False``, Fehler nur ins Log.
        """
        lang = "de" if (self.hass.config.language or "en").startswith("de") else "en"
        title = localized_title(lang)
        message = _NOTIFY_TEXT[lang][event].format(temp=round(temp), limit=round(limit))
        tag = f"{DOMAIN}_visit_heater"   # die zweite Meldung ersetzt die erste
        calls = []
        for target in coordinator.entry.options.get(CONF_VISIT_NOTIFY) or []:
            domain, _, name = str(target).partition(".")
            if self.hass.states.get(target) is not None:
                calls.append(("send_message", {"entity_id": target,
                                               "message": f"{title}: {message}"}))
            elif domain == "notify" and self.hass.services.has_service(domain, name):
                payload = {"title": title, "message": message}
                if name.startswith("mobile_app_"):
                    payload["data"] = {"tag": tag, "ttl": 0, "priority": "high"}
                calls.append((name, payload))
            else:
                _LOGGER.warning("Besuchsmodus: Benachrichtigungsziel %s nicht gefunden", target)
        try:
            for service, payload in calls:
                await self.hass.services.async_call("notify", service, payload, blocking=False)
            if not calls:
                await self.hass.services.async_call(
                    "persistent_notification", "create",
                    {"notification_id": tag, "title": title, "message": message}, blocking=False)
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Besuchsmodus: Benachrichtigung fehlgeschlagen")

    def _set_status(self, state: str, start, end, water=None, target=None) -> None:
        self.status = {
            "state": state,
            "start": None if start is None else start.isoformat(),
            "end": None if end is None else end.isoformat(),
            "water": water,
            "target": target,
            "heater": self.heater_owned,
        }
