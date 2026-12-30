"""DateTime: Beginn und Ende des Besuchsmodus (v2.6.0) als Options-Fassade.

Gespeichert wird ein ISO-Zeitpunkt in ``entry.options``; die Regeln für den Zeitraum stehen
in ``visit.py``.
"""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
import homeassistant.util.dt as dt_util

from . import visit
from .const import CONF_VISIT_END, CONF_VISIT_START, DOMAIN
from .entity import HaierVisitEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        HaierVisitTime(coordinator, CONF_VISIT_START, "mdi:calendar-start"),
        HaierVisitTime(coordinator, CONF_VISIT_END, "mdi:calendar-end"),
    ])


class HaierVisitTime(HaierVisitEntity, DateTimeEntity):
    """Beginn bzw. Ende des Besuchs. Eingeschaltet wird mit dem Schalter „Besuchsmodus“."""

    def __init__(self, coordinator, key: str, icon: str) -> None:
        super().__init__(coordinator, key, icon)
        self._index = 0 if key == CONF_VISIT_START else 1

    @property
    def native_value(self) -> datetime | None:
        return visit.period(self.coordinator.entry.options)[self._index]

    async def async_set_value(self, value: datetime) -> None:
        value = dt_util.as_local(value)
        if self._index == 0:
            await self._change(visit.set_start, value)
        else:
            await self._change(visit.set_end, value, dt_util.now())
