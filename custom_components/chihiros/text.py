"""Eigener Name je Kanal (zum Beispiel KH, CA, Jod). Gilt nur in Home Assistant, die Pumpe kennt keine Namen."""
from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode
from homeassistant.const import EntityCategory

from .entity import ChihirosEntity

MAX_LENGTH = 30


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(ChihirosChannelName(coordinator, channel) for channel in range(1, coordinator.channels + 1))


class ChihirosChannelName(ChihirosEntity, TextEntity):
    _attr_translation_key = "channel_name"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = TextMode.TEXT
    _attr_native_min = 0
    _attr_native_max = MAX_LENGTH

    def __init__(self, coordinator, channel: int) -> None:
        super().__init__(coordinator, f"name_{channel}")
        self._index = channel - 1
        self._attr_translation_placeholders = {"channel": str(channel)}

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        return self.coordinator.channel_name(self._index)

    async def async_set_value(self, value: str) -> None:
        self.coordinator.set_channel_name(self._index, value)
