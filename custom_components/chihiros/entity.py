from __future__ import annotations

from homeassistant.const import CONF_NAME
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_MODEL, DOMAIN
from .coordinator import ChihirosCoordinator


class ChihirosEntity(CoordinatorEntity[ChihirosCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: ChihirosCoordinator, key: str) -> None:
        super().__init__(coordinator)
        address = coordinator.address
        self._attr_unique_id = f"{address}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            connections={(CONNECTION_BLUETOOTH, address)},
            name=coordinator.config_entry.data[CONF_NAME],
            manufacturer="Chihiros",
            sw_version=coordinator.firmware,
            model=coordinator.config_entry.data.get(CONF_MODEL, "Dosierpumpe (DYDOSE)"),
        )
