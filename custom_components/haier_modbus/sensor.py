"""Sensoren: Temperaturen, Status, Energie und berechneter COP."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_AMBIENT_OFFSET,
    CONF_COP_ELEC_ENTITY,
    CONF_COP_ENABLED,
    CONF_COP_HEAT_ENTITY,
    CONF_ENERGY_SCALE,
    DEFAULT_ENERGY_SCALE,
    DOMAIN,
    FAULT_CODES,
    HOTWATER_PCT_FULL,
    fault_code,
    MODE_TO_TEXT,
    REG_AMBIENT,
    REG_FAULT,
    REG_HEAT_YEAR,
    REG_HEATER_ELEC_YEAR,
    REG_HOTWATER_PCT,
    REG_HP_ELEC_YEAR,
    REG_MODE,
    REG_STATUS,
    REG_TANK_BOTTOM,
    REG_TANK_TOP,
    REG_TARGET_TEMP,
    REG_WATER_TEMP,
    STATUS_BOILER,
    STATUS_EHEATER,
    STATUS_HEATPUMP,
    STATUS_SOLAR,
)
from .entity import HaierModbusEntity


@dataclass(frozen=True, kw_only=True)
class RegSensor:
    key: str
    register: int
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    icon: str | None = None
    factor: float = 1.0
    offset_key: str | None = None   # Options-Key eines additiven Korrektur-Offsets
    full_scale: int | None = None   # Rohwert, der 100 % entspricht (Prozent-Register)


TEMP_SENSORS: tuple[RegSensor, ...] = (
    RegSensor(key="water_temp", register=REG_WATER_TEMP,
              unit=UnitOfTemperature.CELSIUS, device_class=SensorDeviceClass.TEMPERATURE,
              state_class=SensorStateClass.MEASUREMENT),
    RegSensor(key="target_temp", register=REG_TARGET_TEMP,
              unit=UnitOfTemperature.CELSIUS, device_class=SensorDeviceClass.TEMPERATURE,
              state_class=SensorStateClass.MEASUREMENT),
    RegSensor(key="tank_top", register=REG_TANK_TOP,
              unit=UnitOfTemperature.CELSIUS, device_class=SensorDeviceClass.TEMPERATURE,
              state_class=SensorStateClass.MEASUREMENT),
    RegSensor(key="tank_bottom", register=REG_TANK_BOTTOM,
              unit=UnitOfTemperature.CELSIUS, device_class=SensorDeviceClass.TEMPERATURE,
              state_class=SensorStateClass.MEASUREMENT),
    RegSensor(key="ambient", register=REG_AMBIENT,
              unit=UnitOfTemperature.CELSIUS, device_class=SensorDeviceClass.TEMPERATURE,
              state_class=SensorStateClass.MEASUREMENT, offset_key=CONF_AMBIENT_OFFSET),
    RegSensor(key="hotwater_pct", register=REG_HOTWATER_PCT,
              unit=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT, icon="mdi:water-percent",
              full_scale=HOTWATER_PCT_FULL),
)

ENERGY_SENSORS: tuple[RegSensor, ...] = (
    RegSensor(key="hp_elec_year", register=REG_HP_ELEC_YEAR,
              unit=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY,
              state_class=SensorStateClass.TOTAL_INCREASING),
    RegSensor(key="heater_elec_year", register=REG_HEATER_ELEC_YEAR,
              unit=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY,
              state_class=SensorStateClass.TOTAL_INCREASING),
    RegSensor(key="heat_year", register=REG_HEAT_YEAR,
              unit=UnitOfEnergy.KILO_WATT_HOUR, device_class=SensorDeviceClass.ENERGY,
              state_class=SensorStateClass.TOTAL_INCREASING),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [HaierRegSensor(coordinator, d) for d in TEMP_SENSORS]
    entities.append(HaierFaultText(coordinator))
    entities.append(HaierModeText(coordinator))
    entities.append(HaierCurrentSource(coordinator))
    entities += [HaierEnergySensor(coordinator, entry, d) for d in ENERGY_SENSORS]
    entities.append(HaierAccEnergy(coordinator, "total_heat", "heat_total"))
    entities.append(HaierAccEnergy(coordinator, "total_elec", "elec_total"))
    entities.append(HaierCopSensor(coordinator, entry, "month"))
    entities.append(HaierCopSensor(coordinator, entry, "year"))
    entities.append(HaierPrevYearCop(coordinator))
    entities.append(HaierHeatFactor(coordinator))
    entities.append(HaierLinkStatus(coordinator))
    entities.append(HaierClockDrift(coordinator))
    entities.append(HaierPvStatus(coordinator))
    entities.append(HaierLegionellaStatus(coordinator))
    entities.append(HaierEmergencyStatus(coordinator))
    entities.append(HaierVisitStatus(coordinator))
    async_add_entities(entities)


class HaierClockDrift(HaierModbusEntity, SensorEntity):
    """Abweichung der Geräteuhr (Reg 11..17) von der HA-Ortszeit in Sekunden (#21).

    Positiv = Geräteuhr geht vor. Die Geräteuhr ist laut Hersteller-Doku nur
    lesbar – stellen lässt sie sich nur am Bedienteil. Eine Abweichung von etwa
    ±3600 s deutet auf eine verpasste Sommer-/Winterzeit-Umstellung hin
    (Attribut ``dst_suspected``).
    """

    _attr_translation_key = "clock_drift"
    _attr_device_class = SensorDeviceClass.DURATION
    # Ganze Sekunden – vorher zeigte HA z. B. „3.762,00 s“.
    _attr_suggested_display_precision = 0
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:clock-alert-outline"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_clock_drift"

    @property
    def native_value(self):
        return self.coordinator.clock_drift_s

    @property
    def extra_state_attributes(self):
        dev = self.coordinator.device_time
        drift = self.coordinator.clock_drift_s
        return {
            "device_time": dev.isoformat() if dev is not None else None,
            "dst_suspected": drift is not None and abs(abs(drift) - 3600) <= 600,
        }


class HaierLinkStatus(HaierModbusEntity, SensorEntity):
    """Modbus-Verbindungsstatus: ok / Konverter nicht erreichbar / Gerät stumm.

    Eigener Grundtest je Zyklus (TCP zum Konverter vs. RTU-Antwort des Geräts).
    Bleibt bewusst immer verfügbar – auch wenn die Datenentitäten (nach Ablauf
    der Karenzzeit) auf „nicht verfügbar" gehen.
    """

    _attr_translation_key = "link_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["ok", "no_converter", "no_adapter", "no_device"]
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:lan-connect"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_link_status"

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self.coordinator.link_status


class HaierPvStatus(HaierModbusEntity, SensorEntity):
    """Live-Status der PV-Überschuss-Regelung (Coordinator-Modus).

    Zeigt bei jedem Poll, was ``pv.py`` gerade tut — die WP-Zyklus-Stufe (Basis /
    Erhöht) und ob Boost (WP + Heizstab gemeinsam) läuft. Als Attribute: aktueller
    Überschuss, effektiver Sollwert, „WP läuft", „Heizstab an". Im Modus Aus/Executor:
    ``off``.
    """

    # C2: KEIN DIAGNOSTIC - Betriebszustand, nicht Diagnose (gleicher Charakter
    # wie ``HaierCurrentSource``, das korrekt keine Kategorie trägt). Widersprach
    # bislang auch ``dashboard.py``, wo derselbe Sensor als prominente Kachel liegt.
    _attr_translation_key = "pv_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["off", "base", "normal", "boost", "manual", "held",
                     "priority_battery", "priority_lock", "priority_sensor",
                     "goal_open", "goal_heat", "visit"]
    _attr_icon = "mdi:solar-power-variant"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_pv_status"

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self.coordinator.pv.status.get("state")

    @property
    def extra_state_attributes(self) -> dict:
        s = self.coordinator.pv.status
        return {
            "surplus_w": s.get("surplus"),
            "setpoint_c": s.get("setpoint"),
            "hp_running": s.get("running"),
            "heater_on": s.get("heater"),
            # v1.20.0: Zerlegung des Überschusses - warum (nicht) angehoben wird.
            "surplus_raw_w": s.get("surplus_raw"),
            "battery_charge_w": s.get("battery_charge"),
            "priority": s.get("priority"),
            "battery_grid_charge": s.get("grid_charge"),   # v2.3.1: Akku lädt aus dem Netz
            # v2.3.0: Tagesziel - Stand, spätester Start und Grund des laufenden Zyklus
            # (device = Selbststart des Geräts, pv, deadline).
            "goal_reached": s.get("goal_reached"),
            "goal_latest_start": s.get("goal_latest_start"),
            "goal_reason": s.get("goal_reason"),
            "goal_temp_c": s.get("goal_temp"),
        }


class HaierLegionellaStatus(HaierModbusEntity, SensorEntity):
    """Live-Status des Legionellen-Schutzes (Watchdog auf letzte Volldurchheizung).

    Zeigt, ob der Speicher innerhalb des Intervalls voll durchgeheizt wurde und
    ob gerade ein Desinfektionslauf läuft. Attribute: letzte Volldurchheizung,
    Tage seither, nächste Fälligkeit, Tank-unten und Ziel. Deaktiviert: ``off``.
    """

    # C2: KEIN DIAGNOSTIC - Betriebszustand, nicht Diagnose (s. HaierPvStatus).
    _attr_translation_key = "legionella_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["off", "idle", "due", "running", "holding"]
    _attr_icon = "mdi:bacteria-outline"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_legionella_status"

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self.coordinator.legionella.status.get("state")

    @property
    def extra_state_attributes(self) -> dict:
        s = self.coordinator.legionella.status
        return {
            "last_disinfection": s.get("last_success"),
            "days_since": s.get("days_since"),
            "next_due": s.get("next_due"),
            "tank_bottom_c": s.get("tank_bottom"),
            "target_c": s.get("target"),
        }


class HaierEmergencyStatus(HaierModbusEntity, SensorEntity):
    """Live-Status der Notfall-Nachheizung (C12/T4).

    Vorher gab es dafür KEINEN Sensor - ``_forced`` war nirgends sichtbar; ein
    dauerhaft in AUTO/ELEC hängendes Gerät (K1/K4) fiel bislang nur an der
    Stromrechnung auf. Betriebszustand, daher bewusst KEIN DIAGNOSTIC (s.
    ``HaierPvStatus``).
    """

    _attr_translation_key = "emergency_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["disabled", "idle", "forced"]
    _attr_icon = "mdi:fire-alert"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_emergency_status"

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self.coordinator.emergency.status.get("state")

    @property
    def extra_state_attributes(self) -> dict:
        s = self.coordinator.emergency.status
        return {
            "forced_mode": s.get("forced_mode"),
            "water_temp_c": s.get("water"),
        }


class HaierVisitStatus(HaierModbusEntity, SensorEntity):
    """Live-Status des Besuchsmodus (v2.6.0). Betriebszustand, daher kein DIAGNOSTIC."""

    _attr_translation_key = "visit_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["off", "draft", "planned", "waiting", "heating", "ready", "heater",
                     "paused", "ending"]
    _attr_icon = "mdi:account-group"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_visit_status"

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self):
        return self.coordinator.visit.status.get("state")

    @property
    def extra_state_attributes(self) -> dict:
        s = self.coordinator.visit.status
        return {
            "start": s.get("start"),
            "end": s.get("end"),
            "target_c": s.get("target"),
            "heater_help": s.get("heater"),
        }


# Reg-3-Bits -> (Schlüssel, Reihenfolge = Anzeigereihenfolge).
_SOURCE_BITS: tuple[tuple[int, str], ...] = (
    (STATUS_HEATPUMP, "heat_pump"),
    (STATUS_SOLAR, "solar"),
    (STATUS_BOILER, "boiler"),
    (STATUS_EHEATER, "electric_heater"),
)

# Klartext-Labels je Quelle, zweisprachig (DE für deutsche HA-Instanz, sonst EN).
# Direkt im Code, weil HA-State-Übersetzung keine "WP + Heizstab"-Kombis kann.
_SOURCE_LABELS: dict[str, dict[str, str]] = {
    "de": {
        "idle": "Aus",
        "heat_pump": "Wärmepumpe",
        "solar": "Solar",
        "boiler": "Externe Wärmequelle",
        "electric_heater": "Heizstab",
    },
    "en": {
        "idle": "Off",
        "heat_pump": "Heat pump",
        "solar": "Solar",
        "boiler": "External heat source",
        "electric_heater": "Electric heater",
    },
}


def _scale(entry: ConfigEntry) -> float:
    return entry.options.get(CONF_ENERGY_SCALE, DEFAULT_ENERGY_SCALE)


class HaierRegSensor(HaierModbusEntity, SensorEntity):
    def __init__(self, coordinator, desc: RegSensor) -> None:
        super().__init__(coordinator)
        self._desc = desc
        self._attr_translation_key = desc.key
        self._attr_native_unit_of_measurement = desc.unit
        self._attr_device_class = desc.device_class
        self._attr_state_class = desc.state_class
        self._attr_icon = desc.icon
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{desc.key}"

    @property
    def native_value(self):
        raw = self._regs.get(self._desc.register)
        if raw is None:
            return None
        if self._desc.full_scale:
            # Gerät meldet „voll“ nicht als 100 (s. HOTWATER_PCT_FULL) -> auf 0..100 umrechnen.
            return min(100, round(raw * 100 / self._desc.full_scale))
        val = raw * self._desc.factor if self._desc.factor != 1.0 else raw
        if self._desc.offset_key:
            offset = self.coordinator.entry.options.get(self._desc.offset_key, 0.0)
            if offset:
                val = round(val + offset, 1)
        return val

    @property
    def extra_state_attributes(self):
        # Rohwert mitführen, wo skaliert wird – nachvollziehbar und für Automationen.
        if not self._desc.full_scale:
            return None
        return {"raw": self._regs.get(self._desc.register)}


class HaierFaultText(HaierModbusEntity, SensorEntity):
    """Fehlercode (Reg 18) als Klartext: „Kein Fehler" bzw. „E1 – <Beschreibung>".

    Anzeige-Code und Rohwert stehen in den Attributen, damit Automationen
    sprachunabhängig darauf zugreifen können.
    """

    # C1: DIAGNOSTIC (analog ``link_status``/``pv_status``/``legionella_status`` -
    # gleichrangig, standen aber fälschlich im Hauptblock zwischen den Temperaturen
    # und wurden dadurch auch Sprachassistenten angeboten, die DIAGNOSTIC-Entities
    # per HA-Konvention standardmäßig ausblenden).
    _attr_translation_key = "fault"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    # Fixe Zustandstexte, zweisprachig – die Codetabelle selbst ist deutsch.
    _TEXTS = {
        "de": {"none": "Kein Fehler", "unknown": "Unbekannter Code"},
        "en": {"none": "No fault", "unknown": "Unknown code"},
    }

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_fault"

    def _texts(self) -> dict[str, str]:
        lang = (self.hass.config.language or "en").split("-")[0]
        return self._TEXTS.get(lang, self._TEXTS["en"])

    @property
    def icon(self) -> str:
        code = fault_code(self._regs.get(REG_FAULT))
        return "mdi:alert-circle" if code else "mdi:check-circle-outline"

    @property
    def native_value(self) -> str | None:
        raw = self._regs.get(REG_FAULT)
        if raw is None:
            return None
        code = fault_code(raw)
        if not code:
            return self._texts()["none"]
        return f"{code} – {FAULT_CODES.get(code, self._texts()['unknown'])}"

    @property
    def extra_state_attributes(self):
        raw = self._regs.get(REG_FAULT)
        return {"code": fault_code(raw), "raw": raw}


class HaierModeText(HaierModbusEntity, SensorEntity):
    """Aktueller Modus als Text (read-only, Reg 1)."""

    # C1: DIAGNOSTIC (s. HaierFaultText).
    _attr_translation_key = "mode_text"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:tune-variant"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_mode_text"

    @property
    def native_value(self):
        return MODE_TO_TEXT.get(self._regs.get(REG_MODE, -1))


class HaierCurrentSource(HaierModbusEntity, SensorEntity):
    """Aktuell genutzte Erzeugerquelle(n) aus dem Betriebsstatus (Reg 3).

    Mehrere Bits können gleichzeitig aktiv sein (z. B. WP + Heizstab); dann
    werden alle aktiven Quellen aufgelistet. Keine aktive Quelle -> "idle".
    Der Rohwert (Bitmaske) und die Liste der aktiven Keys stehen in den
    Attributen, damit Automationen sprachunabhängig darauf zugreifen können.
    """

    _attr_translation_key = "current_source"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_current_source"

    @property
    def icon(self) -> str:
        """Dynamisches Icon je nach aktiver Quelle (Heizstab dominiert optisch)."""
        keys = self._active_keys() or []
        if "electric_heater" in keys:
            return "mdi:radiator"        # Heizstab (allein oder WP+Heizstab)
        if "heat_pump" in keys:
            return "mdi:heat-pump"
        if "solar" in keys:
            return "mdi:solar-power"
        if "boiler" in keys:
            return "mdi:water-boiler"
        return "mdi:power-standby"       # nichts aktiv

    def _active_keys(self) -> list[str] | None:
        raw = self._regs.get(REG_STATUS)
        if raw is None:
            return None
        return [key for bit, key in _SOURCE_BITS if raw & bit]

    @property
    def native_value(self) -> str | None:
        keys = self._active_keys()
        if keys is None:
            return None
        lang = (self.hass.config.language or "en").split("-")[0]
        labels = _SOURCE_LABELS.get(lang, _SOURCE_LABELS["en"])
        if not keys:
            return labels["idle"]
        return " + ".join(labels.get(k, k) for k in keys)

    @property
    def extra_state_attributes(self):
        keys = self._active_keys()
        raw = self._regs.get(REG_STATUS)
        return {
            "active_sources": keys or [],
            "status_register": raw,
        }


class HaierEnergySensor(HaierModbusEntity, SensorEntity):
    """kWh-Register mit konfigurierbarer Skalierung."""

    def __init__(self, coordinator, entry: ConfigEntry, desc: RegSensor) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._desc = desc
        self._attr_translation_key = desc.key
        self._attr_native_unit_of_measurement = desc.unit
        self._attr_device_class = desc.device_class
        self._attr_state_class = desc.state_class
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{desc.key}"

    @property
    def native_value(self):
        raw = self._regs.get(self._desc.register)
        if raw is None:
            return None
        return round(raw * _scale(self._entry), 3)


class HaierAccEnergy(HaierModbusEntity, SensorEntity):
    """Monoton akkumulierte Gesamt-Energie (kWh) – speist das Energie-Dashboard.

    Im Gegensatz zu den geräteseitigen „dieses Jahr"-Registern (die zu eigenen
    Zeitpunkten resetten) zählt dieser Wert über HA-kontrollierte positive
    Deltas nur aufwärts – ideal als ``total_increasing`` für Verbrauchs-/
    Erzeugungskurven mit automatischer Tages-/Monats-/Jahres-Aufschlüsselung.
    """

    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, coordinator, key: str, translation_key: str) -> None:
        super().__init__(coordinator)
        self._key = key  # 'total_heat' | 'total_elec'
        self._attr_translation_key = translation_key
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"

    @property
    def native_value(self):
        return self.coordinator.energy.value(self._key)

    @property
    def extra_state_attributes(self):
        # "seit Inbetriebnahme": Datum, ab dem dieser Gesamtwert akkumuliert.
        started = self.coordinator.energy.started_at()
        return {"seit": started[:10]} if started else {}


class HaierCopSensor(HaierModbusEntity, SensorEntity):
    """COP über ein kalender-ausgerichtetes Fenster: Monat oder Jahr (JAZ).

    Quelle ist der interne Energie-Akkumulator: Wärme und Strom werden in HA in
    gemeinsamen Monats-/Jahres-Eimern gezählt – beide also immer über dasselbe
    Fenster, unabhängig davon, wann ein Geräteregister intern zurückgesetzt
    wird. Strom-/Wärmequelle bleiben im Setup/Options-Flow wählbar.
    """

    _attr_icon = "mdi:gauge"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, entry: ConfigEntry, period: str) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._period = period  # 'month' | 'year'
        self._attr_translation_key = "cop_month" if period == "month" else "cop_year"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_cop_{period}"

    @property
    def native_value(self):
        if not self._entry.options.get(CONF_COP_ENABLED, True):
            return None
        return self.coordinator.energy.cop(self._period)

    @property
    def extra_state_attributes(self):
        o = self._entry.options
        e = self.coordinator.energy
        attrs = {
            "heat_source": "external" if o.get(CONF_COP_HEAT_ENTITY) else "modbus",
            "electricity_source": "external" if o.get(CONF_COP_ELEC_ENTITY) else "modbus",
            "heat_kwh": e.heat(self._period),
            "electricity_kwh": e.value(f"{self._period}_elec"),
        }
        if e.heat_from_register:
            attrs["heat_kwh_register"] = e.value(f"{self._period}_heat")
            attrs["heat_factor"] = e.heat_factor
        if self._period == "year":
            # Abgeschlossene Jahre für den Jahr-zu-Jahr-Vergleich (z. B. ApexCharts).
            attrs["jaz_per_year"] = e.history()
        else:
            # Abgeschlossene Monate für den Monat-zu-Monat-Vergleich.
            attrs["cop_per_month"] = e.month_history()
        return attrs


class HaierPrevYearCop(HaierModbusEntity, SensorEntity):
    """JAZ des zuletzt abgeschlossenen Jahres (für den Jahresvergleich).

    Wird beim Jahreswechsel aus dem dann abgeschlossenen Jahr gesetzt; die
    vollständige Jahresliste steht als Attribut der JAZ-(Jahr-)Entität.
    """

    _attr_translation_key = "cop_prev_year"
    _attr_icon = "mdi:gauge"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_cop_prev_year"

    @property
    def available(self) -> bool:
        """C7: rein historischer Wert aus dem Energie-Store - eine Modbus-Störung
        (die die geerbte ``CoordinatorEntity.available`` an ``coordinator.data``
        hängt) darf den Rückblick auf ein abgeschlossenes Jahr nicht verdecken."""
        return True

    @property
    def native_value(self):
        return self.coordinator.energy.previous_year_cop()

    @property
    def extra_state_attributes(self):
        return {"jaz_per_year": self.coordinator.energy.history()}


class HaierHeatFactor(HaierModbusEntity, SensorEntity):
    """Wirksamer Korrekturfaktor des Wärmeregisters samt Messungen (#27)."""

    _attr_translation_key = "heat_factor"
    _attr_icon = "mdi:tune-variant"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_heat_factor"

    @property
    def native_value(self):
        energy = self.coordinator.energy
        return energy.register_factor if energy.heat_from_register else None

    @property
    def extra_state_attributes(self):
        learned = self.coordinator.heat_factor_learned
        samples = self.coordinator.energy.factor_samples()
        return {
            "learned": learned,
            "source": "learned"
            if learned is not None and self.native_value == learned
            else "option",
            "sample_count": len(samples),
            "samples": samples[-5:],
        }
