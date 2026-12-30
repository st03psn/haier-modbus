"""Number: Solltemperatur (Register 6, RW) + PV-Schwellen als Config-Entities.

Die PV-Schwellen/Zieltemperaturen liegen weiterhin **allein** in ``entry.options``
(eine Quelle der Wahrheit, identisch mit dem „Konfigurieren"-Dialog) – diese Entitäten
sind nur eine Bedien-/Sicht-Fassade darauf, damit die Werte direkt auf der Geräteseite
einsehbar und änderbar sind, ohne durch den mehrstufigen Options-Dialog zu müssen.

Wichtig: Ein Schreibzugriff löst **keinen** Integration-Reload aus – der Update-Listener
überspringt die Keys aus ``LIVE_OPTION_KEYS`` bewusst (siehe ``__init__.py``), weil
``pv.py`` sie ohnehin bei jedem Poll frisch liest und ein Reload interne Besitzstände
(Boost-Bit, ELEC-Rückschaltung, manueller Sollwert-Schutz) verwerfen würde.
"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
import homeassistant.util.dt as dt_util

from . import visit
from .const import (
    CONF_EMERGENCY_CRITICAL,
    CONF_EMERGENCY_RECOVER,
    CONF_LEGIONELLA_BOTTOM,
    CONF_LEGIONELLA_HOLD,
    CONF_LEGIONELLA_INTERVAL,
    CONF_LEGIONELLA_TARGET,
    CONF_PV_BATTERY_SOC_LIMIT,
    CONF_PV_COLDSTART,
    CONF_PV_COLDSTART_DELTA,
    CONF_PV_DEBOUNCE,
    CONF_PV_GOAL_RATE,
    CONF_PV_HEATER_POWER,
    CONF_PV_HIGH,
    CONF_PV_HOLD,
    CONF_PV_MAX_STARTS,
    CONF_PV_MIN_OFF,
    CONF_PV_MIN_RUN,
    CONF_PV_MODE,
    CONF_PV_TEMP_BASE,
    CONF_PV_TEMP_HIGH,
    CONF_PV_TEMP_NORMAL,
    CONF_VISIT_DAYS,
    CONF_VISIT_TEMP,
    DEFAULT_EMERGENCY_CRITICAL,
    DEFAULT_EMERGENCY_RECOVER,
    DEFAULT_LEGIONELLA_BOTTOM,
    DEFAULT_LEGIONELLA_HOLD,
    DEFAULT_LEGIONELLA_INTERVAL,
    DEFAULT_LEGIONELLA_TARGET,
    DEFAULT_PV_BATTERY_SOC_LIMIT,
    DEFAULT_PV_COLDSTART,
    DEFAULT_PV_COLDSTART_DELTA,
    DEFAULT_PV_DEBOUNCE,
    DEFAULT_PV_GOAL_RATE,
    DEFAULT_PV_HEATER_POWER,
    DEFAULT_PV_HIGH,
    DEFAULT_PV_HOLD,
    DEFAULT_PV_MAX_STARTS,
    DEFAULT_PV_MIN_OFF,
    DEFAULT_PV_MIN_RUN,
    DEFAULT_PV_TEMP_BASE,
    DEFAULT_PV_TEMP_HIGH,
    DEFAULT_PV_TEMP_NORMAL,
    DEFAULT_VISIT_DAYS,
    DOMAIN,
    PV_MODE_COORDINATOR,
    PV_MODE_EXECUTOR,
    REG_SET_TEMP,
    SET_TEMP_MAX,
    SET_TEMP_MIN,
    VISIT_DAYS_MAX,
    WP_MAX_TEMP,
)
from .entity import HaierModbusEntity, HaierVisitEntity


@dataclass(frozen=True, kw_only=True)
class OptionNumber:
    """Beschreibung einer Number-Fassade auf einen Options-Schlüssel."""

    key: str
    default: float
    min_value: float
    max_value: float
    step: float = 1
    unit: str | None = None
    icon: str | None = None


# Zieltemperaturen: auch im **Executor**-Modus wirksam – das Programm-Select
# (select.py) übersetzt seine Programme über genau diese Werte in Sollwerte.
# Normal/Erhöht muss der **Verdichter allein** schaffen -> auf WP_MAX_TEMP begrenzt.
# S. docs/geraete-grenzen.md
PV_TEMP_NUMBERS: tuple[OptionNumber, ...] = (
    OptionNumber(key=CONF_PV_TEMP_BASE, default=DEFAULT_PV_TEMP_BASE,
                 min_value=SET_TEMP_MIN, max_value=WP_MAX_TEMP,
                 unit=UnitOfTemperature.CELSIUS, icon="mdi:thermometer-low"),
    OptionNumber(key=CONF_PV_TEMP_NORMAL, default=DEFAULT_PV_TEMP_NORMAL,
                 min_value=SET_TEMP_MIN, max_value=WP_MAX_TEMP,
                 unit=UnitOfTemperature.CELSIUS, icon="mdi:thermometer"),
)

# Boost-Zieltemperatur: seit v1.16.0 nur noch für das Executor-Programm relevant
# (``select.PV_PROGRAM_BOOST``) – im Coordinator-Modus ist Boost eine Leistungssenke
# und nutzt dieselbe Zieltemperatur wie Erhöht (AP2). Daher hier bewusst NICHT mehr im
# Coordinator-Modus angezeigt (sonst ein wirkungsloses Bedienelement).
PV_TEMP_HIGH_NUMBER = OptionNumber(
    key=CONF_PV_TEMP_HIGH, default=DEFAULT_PV_TEMP_HIGH,
    min_value=SET_TEMP_MIN, max_value=SET_TEMP_MAX,
    unit=UnitOfTemperature.CELSIUS, icon="mdi:thermometer-high",
)

# Watt-Schwellen: nur im **Coordinator**-Modus relevant (gleicher Split wie im
# Options-Dialog, wo sie ebenfalls nur für Coordinator angeboten werden).
PV_WATT_NUMBERS: tuple[OptionNumber, ...] = (
    OptionNumber(key=CONF_PV_HOLD, default=DEFAULT_PV_HOLD,
                 min_value=0, max_value=10000, step=50, unit="W", icon="mdi:solar-power"),
    OptionNumber(key=CONF_PV_HIGH, default=DEFAULT_PV_HIGH,
                 min_value=0, max_value=10000, step=50, unit="W", icon="mdi:radiator"),
)

# Tagesplan-Kennzahlen (v1.16.4): Kaltstart-Schwelle/-Defizit, Tageskontingent,
# Mindestlaufzeit. Nur im **Coordinator**-Modus relevant – der Executor überlässt den
# Tagesplan dem HEMS. Bewusst als eigene Entities (statt nur im Options-Dialog), weil
# sie im Betrieb erfahrungsgemäß häufiger nachjustiert werden als die Basiswerte.
# Grenzen identisch zu den Selectors im Options-Flow (config_flow.py: _WATT/_KELVIN/
# _STARTS/_MINUTES), damit beide Wege dieselben Werte zulassen.
PV_TAGESPLAN_NUMBERS: tuple[OptionNumber, ...] = (
    OptionNumber(key=CONF_PV_COLDSTART, default=DEFAULT_PV_COLDSTART,
                 min_value=0, max_value=10000, step=50, unit="W", icon="mdi:weather-sunny"),
    OptionNumber(key=CONF_PV_COLDSTART_DELTA, default=DEFAULT_PV_COLDSTART_DELTA,
                 min_value=0, max_value=30, step=1, unit="K", icon="mdi:thermometer-minus"),
    OptionNumber(key=CONF_PV_MAX_STARTS, default=DEFAULT_PV_MAX_STARTS,
                 min_value=1, max_value=5, step=1, icon="mdi:counter"),
    OptionNumber(key=CONF_PV_MIN_RUN, default=DEFAULT_PV_MIN_RUN,
                 min_value=1, max_value=180, step=1, unit="min", icon="mdi:timer-play-outline"),
    # v2.3.0: angenommene Aufheizrate für den spätesten Start zum Tagesziel.
    OptionNumber(key=CONF_PV_GOAL_RATE, default=DEFAULT_PV_GOAL_RATE,
                 min_value=1, max_value=10, step=0.1, unit="K/h", icon="mdi:thermometer-chevron-up"),
)

# Timing-Feinheiten: bislang nur im Options-Dialog erreichbar, dort sogar ohne Grenzen
# (bare ``int``, config_flow.py). Nur im **Coordinator**-Modus relevant. ``pv_min_off``
# ist das symmetrische Gegenstück zu ``pv_min_run`` (Mindest-Stillstand statt
# Mindestlaufzeit) – dieselben Grenzen wie dort. ``pv_debounce`` bekommt hier erstmals
# überhaupt eine Obergrenze (60 min); der Dialog selbst validiert weiterhin nicht.
PV_TIMING_NUMBERS: tuple[OptionNumber, ...] = (
    OptionNumber(key=CONF_PV_MIN_OFF, default=DEFAULT_PV_MIN_OFF,
                 min_value=1, max_value=180, step=1, unit="min", icon="mdi:timer-off-outline"),
    OptionNumber(key=CONF_PV_DEBOUNCE, default=DEFAULT_PV_DEBOUNCE,
                 min_value=1, max_value=60, step=1, unit="min", icon="mdi:timer-sand"),
    OptionNumber(key=CONF_PV_HEATER_POWER, default=DEFAULT_PV_HEATER_POWER,
                 min_value=0, max_value=10000, step=50, unit="W", icon="mdi:radiator"),
    # v1.20.0: Akku-Vorrang bis Ladestand. Wirkt nur mit gesetztem SoC-Sensor; die
    # Entität existiert trotzdem im Coordinator-Modus, weil das Setzen des Sensors
    # (Live-Option) keinen Reload auslöst und sie sonst erst nach einem Neustart käme.
    OptionNumber(key=CONF_PV_BATTERY_SOC_LIMIT, default=DEFAULT_PV_BATTERY_SOC_LIMIT,
                 min_value=0, max_value=100, step=1, unit="%", icon="mdi:battery-charging-high"),
)

# Notheizung: unabhängig vom PV-Modus (läuft auch bei pv_mode=off), daher unconditional
# in async_setup_entry. Grenzen identisch zum Options-Flow-Selector ``_TEMP`` (35-75 °C) –
# bewusst nicht auf WP_MAX_TEMP verengt, das wäre eine Verhaltensänderung gegenüber dem
# Dialog und nicht Gegenstand dieser Entity-Freischaltung.
EMERGENCY_NUMBERS: tuple[OptionNumber, ...] = (
    OptionNumber(key=CONF_EMERGENCY_CRITICAL, default=DEFAULT_EMERGENCY_CRITICAL,
                 min_value=SET_TEMP_MIN, max_value=SET_TEMP_MAX,
                 unit=UnitOfTemperature.CELSIUS, icon="mdi:thermometer-alert"),
    OptionNumber(key=CONF_EMERGENCY_RECOVER, default=DEFAULT_EMERGENCY_RECOVER,
                 min_value=SET_TEMP_MIN, max_value=SET_TEMP_MAX,
                 unit=UnitOfTemperature.CELSIUS, icon="mdi:thermometer-check"),
)

# Legionellen-Watchdog: ebenfalls unabhängig vom PV-Modus, unconditional.
LEGIONELLA_NUMBERS: tuple[OptionNumber, ...] = (
    OptionNumber(key=CONF_LEGIONELLA_TARGET, default=DEFAULT_LEGIONELLA_TARGET,
                 min_value=SET_TEMP_MIN, max_value=SET_TEMP_MAX,
                 unit=UnitOfTemperature.CELSIUS, icon="mdi:bacteria-outline"),
    OptionNumber(key=CONF_LEGIONELLA_INTERVAL, default=DEFAULT_LEGIONELLA_INTERVAL,
                 min_value=1, max_value=30, step=1, unit="d", icon="mdi:calendar-refresh"),
    OptionNumber(key=CONF_LEGIONELLA_BOTTOM, default=DEFAULT_LEGIONELLA_BOTTOM,
                 min_value=SET_TEMP_MIN, max_value=SET_TEMP_MAX,
                 unit=UnitOfTemperature.CELSIUS, icon="mdi:thermometer-low"),
    OptionNumber(key=CONF_LEGIONELLA_HOLD, default=DEFAULT_LEGIONELLA_HOLD,
                 min_value=1, max_value=180, step=1, unit="min", icon="mdi:timer-outline"),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[NumberEntity] = [HaierSetTemperature(coordinator)]

    mode = entry.options.get(CONF_PV_MODE)
    if mode in (PV_MODE_COORDINATOR, PV_MODE_EXECUTOR):
        entities += [HaierPvOptionNumber(coordinator, d) for d in PV_TEMP_NUMBERS]
    if mode == PV_MODE_EXECUTOR:
        entities.append(HaierPvOptionNumber(coordinator, PV_TEMP_HIGH_NUMBER))
    if mode == PV_MODE_COORDINATOR:
        entities += [HaierPvOptionNumber(coordinator, d) for d in PV_WATT_NUMBERS]
        entities += [HaierPvOptionNumber(coordinator, d) for d in PV_TAGESPLAN_NUMBERS]
        entities += [HaierPvOptionNumber(coordinator, d) for d in PV_TIMING_NUMBERS]
    entities += [HaierPvOptionNumber(coordinator, d) for d in EMERGENCY_NUMBERS]
    entities += [HaierPvOptionNumber(coordinator, d) for d in LEGIONELLA_NUMBERS]
    entities += [HaierVisitTemp(coordinator), HaierVisitDays(coordinator)]

    async_add_entities(entities)


class HaierSetTemperature(HaierModbusEntity, NumberEntity):
    _attr_translation_key = "set_temp"
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_min_value = SET_TEMP_MIN
    _attr_native_max_value = SET_TEMP_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:thermometer-water"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_set_temp"

    @property
    def native_value(self) -> float | None:
        return self._regs.get(REG_SET_TEMP)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write_register(REG_SET_TEMP, int(value))


class HaierPvOptionNumber(HaierModbusEntity, NumberEntity):
    """Bedien-Fassade auf einen PV-Schwellenwert in ``entry.options``.

    Bewusst ``NumberMode.BOX`` statt SLIDER: Ein Slider-Zug würde bei jedem
    Zwischenschritt schreiben; die Box schreibt einmal beim Bestätigen.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, desc: OptionNumber) -> None:
        super().__init__(coordinator)
        self._desc = desc
        self._attr_translation_key = desc.key
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{desc.key}"
        self._attr_native_min_value = desc.min_value
        self._attr_native_max_value = desc.max_value
        self._attr_native_step = desc.step
        self._attr_native_unit_of_measurement = desc.unit
        self._attr_icon = desc.icon

    @property
    def available(self) -> bool:
        """Config-Entity: auch bei Modbus-Störung einsehbar/änderbar."""
        return True

    @property
    def native_value(self) -> float | None:
        return self.coordinator.entry.options.get(self._desc.key, self._desc.default)

    async def async_set_native_value(self, value: float) -> None:
        entry = self.coordinator.entry
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, self._desc.key: value}
        )
        # Ohne Reload bleibt diese Entität bestehen -> Zustand selbst nachziehen.
        self.async_write_ha_state()


class HaierVisitTemp(HaierVisitEntity, NumberEntity):
    """Besuchstemperatur: hält der Verdichter allein, daher höchstens ``WP_MAX_TEMP``.

    Nach unten begrenzt die Normal-Zieltemperatur (``visit.temp_min``).
    """

    _attr_mode = NumberMode.BOX
    _attr_native_max_value = WP_MAX_TEMP
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, CONF_VISIT_TEMP, "mdi:thermometer-plus")

    @property
    def native_min_value(self) -> float:
        return visit.temp_min(self.coordinator.entry.options)

    @property
    def native_value(self) -> float | None:
        return visit.temp(self.coordinator.entry.options)

    async def async_set_native_value(self, value: float) -> None:
        await self._change(lambda o: {CONF_VISIT_TEMP: int(value)})


class HaierVisitDays(HaierVisitEntity, NumberEntity):
    """Dauer in Tagen; verschiebt bei laufendem oder geplantem Besuch das Ende."""

    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 1
    _attr_native_max_value = VISIT_DAYS_MAX
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "d"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, CONF_VISIT_DAYS, "mdi:calendar-range")

    @property
    def native_value(self) -> float | None:
        return self.coordinator.entry.options.get(CONF_VISIT_DAYS, DEFAULT_VISIT_DAYS)

    async def async_set_native_value(self, value: float) -> None:
        await self._change(visit.set_days, value, dt_util.now())
