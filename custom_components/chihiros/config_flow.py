"""Pumpe hinzufügen: nur Geräte, die Home Assistant per Bluetooth selbst gefunden hat (ohne Adressfeld)."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak, async_discovered_service_info
from homeassistant.config_entries import ConfigFlow
from homeassistant.const import CONF_ADDRESS, CONF_NAME

from .const import CONF_CHANNELS, CONF_MODEL, DEFAULT_NAME, DOMAIN, model_for


class ChihirosFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._discovery: BluetoothServiceInfoBleak | None = None
        self._found: dict[str, BluetoothServiceInfoBleak] = {}

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak):
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self._discovery = discovery_info
        self.context["title_placeholders"] = {"name": discovery_info.name}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        assert self._discovery is not None
        if user_input is not None:
            return self._create(self._discovery.name, user_input.get(CONF_NAME, ""))
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({vol.Optional(CONF_NAME, default=DEFAULT_NAME): str}),
            description_placeholders={"name": self._discovery.name},
        )

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address)
            self._abort_if_unique_id_configured()
            return self._create(self._found[address].name, user_input.get(CONF_NAME, ""))
        known = {entry.unique_id for entry in self._async_current_entries()}
        self._found = {
            info.address: info
            for info in async_discovered_service_info(self.hass, connectable=True)
            if model_for(info.name) and info.address not in known
        }
        if not self._found:
            return self.async_abort(reason="no_devices_found")
        options = {address: f"{info.name} ({address})" for address, info in self._found.items()}
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS, default=next(iter(options))): vol.In(options),
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                }
            ),
        )

    def _create(self, bluetooth_name: str, name: str):
        name = name.strip() or DEFAULT_NAME
        channels, model = model_for(bluetooth_name)
        return self.async_create_entry(
            title=name, data={CONF_NAME: name, CONF_CHANNELS: channels, CONF_MODEL: model}
        )
