"""Fragt die Pumpe regelmäßig kurz ab (Bluetooth-Verbindung nur für den Abruf)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .client import PumpData, ReadError, read_counters
from .const import CONF_CHANNELS, DEFAULT_CHANNELS, DOMAIN
from .consumption import Tracker

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
SAVE_DELAY = 30  # Sekunden


def store_for(hass: HomeAssistant, entry: ConfigEntry) -> Store:
    return Store(hass, STORE_VERSION, f"{DOMAIN}_{entry.entry_id}")


UPDATE_INTERVAL = timedelta(minutes=5)
TOLERATED_FAILURES = 3  # so viele verpasste Abrufe in Folge bleiben ohne Auswirkung (z. B. App verbunden)


class ChihirosCoordinator(DataUpdateCoordinator[PumpData]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.address: str = entry.unique_id
        self.channels: int = entry.data.get(CONF_CHANNELS, DEFAULT_CHANNELS)
        self._failures = 0
        self._store = store_for(hass, entry)
        self.tracker = Tracker()
        self.last_contact: datetime | None = None
        self.firmware: str | None = None

    async def async_load(self) -> None:
        stored = await self._store.async_load() or {}
        self.tracker = Tracker(stored.get("channels"))
        self.last_contact = dt_util.parse_datetime(stored.get("last_contact") or "")

    def _data_to_save(self) -> dict:
        return {
            "channels": self.tracker.state,
            "last_contact": self.last_contact.isoformat() if self.last_contact else None,
        }

    async def async_save(self) -> None:
        await self._store.async_save(self._data_to_save())

    @property
    def rssi(self) -> int | None:
        info = bluetooth.async_last_service_info(self.hass, self.address, connectable=True)
        return None if info is None else info.rssi

    @callback
    def set_remaining(self, index: int, ml: float) -> None:
        self.tracker.set_remaining(index, ml)
        self._store.async_delay_save(self._data_to_save, 1)
        self.async_update_listeners()

    @callback
    def _set_firmware(self, firmware: str) -> None:
        dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.config_entry.entry_id,
            identifiers={(DOMAIN, self.address)},
            sw_version=firmware,
        )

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
        self.last_contact = dt_util.utcnow()
        if data.totals_ml is not None:
            today = dt_util.now().date()
            for index, total in enumerate(data.totals_ml[: self.channels]):
                self.tracker.update(index, total, today)
        self._store.async_delay_save(self._data_to_save, SAVE_DELAY)
        if data.firmware:
            self.firmware = data.firmware
            self._set_firmware(data.firmware)
        return data
