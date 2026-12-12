from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory, UnitOfTime, UnitOfVolume
from homeassistant.util import dt as dt_util

from .entity import ChihirosEntity
from .protocol import MODES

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
    channels = range(1, coordinator.channels + 1)
    async_add_entities(
        [
            *(ChihirosCounterSensor(coordinator, kind, channel) for channel in channels for kind in KINDS),
            *(ChihirosDaysLeftSensor(coordinator, channel) for channel in channels),
            *(ChihirosModeSensor(coordinator, channel) for channel in channels if coordinator.can_dose),
            ChihirosSignalSensor(coordinator),
            ChihirosLastContactSensor(coordinator),
        ]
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


class ChihirosDaysLeftSensor(ChihirosEntity, SensorEntity):
    """Reichweite des Behälters; wird in Home Assistant berechnet."""

    _attr_translation_key = "days_left"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.DAYS
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, channel: int) -> None:
        super().__init__(coordinator, f"days_left_{channel}")
        self._index = channel - 1
        self._attr_translation_placeholders = {"channel": str(channel)}

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> float | None:
        return self.coordinator.tracker.days_left(self._index, dt_util.now().date())

    @property
    def extra_state_attributes(self) -> dict:
        return {"verbrauch_pro_tag_ml": self.coordinator.tracker.daily_average(self._index, dt_util.now().date())}


class ChihirosModeSensor(ChihirosEntity, SensorEntity):
    """Betriebsart des Kanals laut Statusmeldung der Pumpe (nur DYDOSE, nur lesend)."""

    _attr_translation_key = "mode"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(MODES.values())

    def __init__(self, coordinator, channel: int) -> None:
        super().__init__(coordinator, f"mode_{channel}")
        self._index = channel - 1
        self._attr_translation_placeholders = {"channel": str(channel)}

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data
        if data is None or data.modes is None:
            return None
        return data.modes[self._index]


class ChihirosSignalSensor(ChihirosEntity, SensorEntity):
    _attr_translation_key = "signal"
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "signal")

    @property
    def available(self) -> bool:
        return self.coordinator.rssi is not None

    @property
    def native_value(self) -> int | None:
        return self.coordinator.rssi


class ChihirosLastContactSensor(ChihirosEntity, SensorEntity):
    """Letzter erfolgreicher Abruf; bleibt auch sichtbar, wenn die Pumpe nicht erreichbar ist."""

    _attr_translation_key = "last_contact"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "last_contact")

    @property
    def available(self) -> bool:
        return self.coordinator.last_contact is not None

    @property
    def native_value(self):
        return self.coordinator.last_contact
