from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfVolume

from .entity import ChihirosEntity
from .protocol import CHANNELS

KINDS = ("today", "total")


def _description(kind: str, channel: int) -> SensorEntityDescription:
    return SensorEntityDescription(
        key=f"{kind}_{channel}",
        translation_key=kind,
        device_class=SensorDeviceClass.VOLUME,
        native_unit_of_measurement=UnitOfVolume.MILLILITERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=1,
    )


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(
        ChihirosCounterSensor(coordinator, kind, channel)
        for channel in range(1, CHANNELS + 1)
        for kind in KINDS
    )


class ChihirosCounterSensor(ChihirosEntity, SensorEntity):
    def __init__(self, coordinator, kind: str, channel: int) -> None:
        self.entity_description = _description(kind, channel)
        super().__init__(coordinator, self.entity_description.key)
        self._kind = kind
        self._index = channel - 1
        self._attr_translation_placeholders = {"channel": str(channel)}

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        if data is None:
            return None
        values = data.today_ml if self._kind == "today" else data.totals_ml
        return None if values is None else values[self._index]
