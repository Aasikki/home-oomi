"""Sensor platform for OmaOomi."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import CURRENCY, CONF_METERING_POINT, DOMAIN, SIGNAL_UPDATED


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the consumption and cost sensors."""
    async_add_entities(
        [
            OmaOomiEnergySensor(hass, entry, daily=False),
            OmaOomiEnergySensor(hass, entry, daily=True),
            OmaOomiEnergySensor(hass, entry, daily=False, cost=True),
            OmaOomiEnergySensor(hass, entry, daily=True, cost=True),
        ]
    )


class OmaOomiEnergySensor(SensorEntity):
    """Electricity consumption (or cost): the running total or today's value."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, daily: bool, cost: bool = False
    ) -> None:
        """Initialize the sensor."""
        mp = entry.data[CONF_METERING_POINT]
        self._entry_id = entry.entry_id
        self._state: dict[str, Any] = hass.data[DOMAIN][entry.entry_id]["state"]
        self._daily = daily
        self._cost = cost
        if cost:
            self._attr_device_class = SensorDeviceClass.MONETARY
            self._attr_native_unit_of_measurement = CURRENCY
            suffix = "cost"
            digits = 2
        else:
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
            suffix = "kwh"
            digits = 3
        if daily:
            self._attr_translation_key = "today_cost" if cost else "today_consumption"
            self._attr_unique_id = f"{mp}_today_{suffix}"
            self._attr_state_class = (
                SensorStateClass.TOTAL
                if cost
                else SensorStateClass.TOTAL_INCREASING
            )
        else:
            self._attr_translation_key = "total_cost" if cost else "total_consumption"
            self._attr_unique_id = f"{mp}_total_{suffix}"
            self._attr_state_class = (
                SensorStateClass.TOTAL
                if cost
                else SensorStateClass.TOTAL_INCREASING
            )
        self._digits = digits
        self._attr_device_info = {
            "identifiers": {(DOMAIN, mp)},
            "name": f"OmaOomi ({mp})",
            "manufacturer": "Oomi",
            "model": "OmaOomi",
        }

    async def async_added_to_hass(self) -> None:
        """Refresh the state whenever new usage data has been imported."""
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_UPDATED, self._handle_update)
        )

    @callback
    def _handle_update(self, entry_id: str) -> None:
        if entry_id == self._entry_id:
            self.async_write_ha_state()

    @property
    def last_reset(self) -> datetime | None:
        """Return the start of the local day for the daily cost sensor."""
        if self._daily and self._cost:
            return dt_util.start_of_local_day()
        return None

    @property
    def native_value(self) -> float:
        """Return the running total, or the value completed so far today."""
        if not self._daily:
            value = self._state["cost_sum"] if self._cost else self._state["sum"]
            return round(value, self._digits)
        daily = self._state.get("daily")
        today = dt_util.now().date().isoformat()
        if daily and daily["date"] == today:
            value = daily.get("cost", 0.0) if self._cost else daily["kwh"]
            return round(value, self._digits)
        return 0.0
