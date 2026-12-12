"""Restmenge je Behälter: nach dem Nachfüllen eintragen. Es wird nichts an die Pumpe gesendet."""
from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfVolume

from .entity import ChihirosEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(ChihirosRemaining(coordinator, channel) for channel in range(1, coordinator.channels + 1))


class ChihirosRemaining(ChihirosEntity, NumberEntity):
    _attr_translation_key = "remaining"
    _attr_device_class = NumberDeviceClass.VOLUME_STORAGE
    _attr_native_unit_of_measurement = UnitOfVolume.MILLILITERS
    _attr_native_min_value = 0
    _attr_native_max_value = 20000
    _attr_native_step = 0.1
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, channel: int) -> None:
        super().__init__(coordinator, f"remaining_{channel}")
        self._index = channel - 1
        self._attr_translation_placeholders = {"channel": str(channel)}

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> float | None:
        return self.coordinator.tracker.remaining(self._index)

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.set_remaining(self._index, value)
