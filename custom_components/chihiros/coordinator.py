"""Fragt die Pumpe regelmäßig kurz ab (Bluetooth-Verbindung nur für den Abruf)."""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .client import DoseError, PumpData, ReadError, dose, read_counters
from .const import CONF_CHANNELS, DEFAULT_CHANNELS, DOMAIN
from .consumption import Tracker
from .dosing import DoseControl, DoseRefused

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
        self.control = DoseControl()
        self.names: dict[str, str] = {}  # eigene Kanalnamen (Index als Text), nur in Home Assistant gespeichert
        self._radio = asyncio.Lock()  # nur eine Verbindung zur Pumpe gleichzeitig

    @property
    def can_dose(self) -> bool:
        """Handdosierung nur für die DYDOSE mit 4 Kanälen."""
        return self.channels == 4

    async def async_load(self) -> None:
        stored = await self._store.async_load() or {}
        self.tracker = Tracker(stored.get("channels"))
        self.control.limit = stored.get("dose_limit", 0.0)
        self.last_contact = dt_util.parse_datetime(stored.get("last_contact") or "")
        names = stored.get("names")
        self.names = {str(k): str(v) for k, v in names.items()} if isinstance(names, dict) else {}

    def _data_to_save(self) -> dict:
        return {
            "channels": self.tracker.state,
            "dose_limit": self.control.limit,
            "last_contact": self.last_contact.isoformat() if self.last_contact else None,
            "names": self.names,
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

    def channel_name(self, index: int) -> str:
        return self.names.get(str(index), "")

    @callback
    def set_channel_name(self, index: int, name: str) -> None:
        name = name.strip()
        if name:
            self.names[str(index)] = name
        else:
            self.names.pop(str(index), None)
        self._store.async_delay_save(self._data_to_save, 1)
        self.async_update_listeners()

    @callback
    def set_dose_amount(self, index: int, ml: float) -> None:
        self.control.set_amount(index, ml)
        self.async_update_listeners()

    @callback
    def set_dose_limit(self, ml: float) -> None:
        self.control.set_limit(ml)
        self._store.async_delay_save(self._data_to_save, 1)
        self.async_update_listeners()

    async def async_press_dose(self, index: int) -> None:
        """Erster Druck merkt vor, der zweite dosiert."""
        try:
            ml = self.control.press(index, time.monotonic())
        except DoseRefused as err:
            raise ServiceValidationError(str(err)) from err
        self.async_update_listeners()  # Menge steht wieder auf 0
        name = self.config_entry.data[CONF_NAME]
        async with self._radio:
            device = bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)
            if device is None:
                raise HomeAssistantError("Die Pumpe ist über Bluetooth nicht zu sehen. Es wurde nichts gesendet.")
            try:
                totals = await dose(device, name, index, ml)
            except DoseError as err:
                if err.sent:
                    raise HomeAssistantError(
                        f"{err}. Ob dosiert wurde, ist offen: nicht wiederholen, erst an der Pumpe "
                        "oder in der Chihiros-App prüfen."
                    ) from err
                raise HomeAssistantError(f"{err}. Es wurde nichts dosiert.") from err
        today = dt_util.now().date()
        for channel, total in enumerate(totals[: self.channels]):
            self.tracker.update(channel, total, today)
        self._store.async_delay_save(self._data_to_save, 1)
        self.async_set_updated_data(PumpData(
                totals,
                self.data.today_ml if self.data else None,
                self.firmware,
                self.data.modes if self.data else None,
            ))
        await self.async_request_refresh()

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
            async with self._radio:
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
