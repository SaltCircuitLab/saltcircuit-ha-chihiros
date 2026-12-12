"""Fragt die Pumpe regelmäßig kurz ab (Bluetooth-Verbindung nur für den Abruf)."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import PumpData, ReadError, read_counters
from .const import CONF_CHANNELS, DEFAULT_CHANNELS, DOMAIN

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(minutes=5)
TOLERATED_FAILURES = 3  # so viele verpasste Abrufe in Folge bleiben ohne Auswirkung (z. B. App verbunden)


class ChihirosCoordinator(DataUpdateCoordinator[PumpData]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.address: str = entry.unique_id
        self.channels: int = entry.data.get(CONF_CHANNELS, DEFAULT_CHANNELS)
        self._failures = 0

    async def _async_update_data(self) -> PumpData:
        name = self.config_entry.data[CONF_NAME]
        device = bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)
        try:
            if device is None:
                raise ReadError("Die Pumpe ist über Bluetooth gerade nicht zu sehen")
            data = await read_counters(device, name, self.channels)
        except ReadError as err:
            self._failures += 1
            if self.data is not None and self._failures <= TOLERATED_FAILURES:
                _LOGGER.debug("Abruf %d fehlgeschlagen, behalte letzte Werte: %s", self._failures, err)
                return self.data
            raise UpdateFailed(str(err)) from err
        self._failures = 0
        return data
