"""Gemeinsame Entity-Basis mit Geräteinfo."""

from __future__ import annotations

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_MODEL, DOMAIN, MANUFACTURER, MODEL, MODELS, localized_title
from .coordinator import HaierModbusCoordinator
from .visit import VisitPeriodError


class HaierModbusEntity(CoordinatorEntity[HaierModbusCoordinator]):
    """Basisklasse – bündelt alle Entitäten unter einem Gerät."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: HaierModbusCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.entry
        model_key = entry.options.get(CONF_MODEL, entry.data.get(CONF_MODEL))
        model = MODELS.get(model_key) or model_key or MODEL
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=localized_title(coordinator.hass.config.language),
            manufacturer=MANUFACTURER,
            model=model,
        )

    @property
    def _regs(self) -> dict[int, int]:
        return self.coordinator.data or {}


class HaierVisitEntity(HaierModbusEntity):
    """Bedien-Fassade auf den Besuchsmodus; mehrere Entitäten hängen am selben Zeitraum."""

    def __init__(self, coordinator: HaierModbusCoordinator, key: str, icon: str) -> None:
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        self._attr_icon = icon

    @property
    def available(self) -> bool:
        """Auch bei Modbus-Störung einsehbar und änderbar."""
        return True

    async def _change(self, func, *args) -> None:
        """Zeitraum-Regel aus ``visit.py`` anwenden und sofort auswerten."""
        try:
            changes = func(self.coordinator.entry.options, *args)
        except VisitPeriodError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=err.key
            ) from err
        self.coordinator.set_options(changes)
        self.coordinator.async_update_listeners()   # auch Beginn/Ende/Schalter nachziehen
        await self.coordinator.async_request_refresh()
