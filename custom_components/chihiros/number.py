"""Restmenge, Dosiermenge und Höchstmenge. Eintragen allein sendet nichts an die Pumpe."""
from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import EntityCategory, UnitOfVolume

from . import protocol as pr
from .entity import ChihirosEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    channels = range(1, coordinator.channels + 1)
    entities = [ChihirosRemaining(coordinator, channel) for channel in channels]
    if coordinator.can_dose:
        entities += [ChihirosDoseAmount(coordinator, channel) for channel in channels]
        entities.append(ChihirosDoseLimit(coordinator))
    async_add_entities(entities)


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


class _DoseNumber(ChihirosEntity, NumberEntity):
    _attr_device_class = NumberDeviceClass.VOLUME
    _attr_native_unit_of_measurement = UnitOfVolume.MILLILITERS
    _attr_native_min_value = 0
    _attr_native_max_value = pr.DOSE_MAX_ML
    _attr_native_step = 0.1
    _attr_mode = NumberMode.BOX

    @property
    def available(self) -> bool:
        return True


class ChihirosDoseAmount(_DoseNumber):
    """Menge der nächsten Handdosierung; steht nach dem Dosieren und nach Neustarts auf 0."""

    _attr_translation_key = "dose_amount"

    def __init__(self, coordinator, channel: int) -> None:
        super().__init__(coordinator, f"dose_amount_{channel}")
        self._index = channel - 1
        self._attr_translation_placeholders = {"channel": str(channel)}

    @property
    def native_value(self) -> float:
        return self.coordinator.control.amount(self._index)

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.set_dose_amount(self._index, value)


class ChihirosDoseLimit(_DoseNumber):
    """Höchstmenge je Dosis; 0 sperrt das Dosieren."""

    _attr_translation_key = "dose_limit"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "dose_limit")

    @property
    def native_value(self) -> float:
        return self.coordinator.control.limit

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.set_dose_limit(value)
