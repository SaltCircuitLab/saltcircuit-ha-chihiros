"""Dosieren: zweimal drücken (nur DYDOSE mit 4 Kanälen)."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity

from .entity import ChihirosEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    if coordinator.can_dose:
        async_add_entities(ChihirosDoseButton(coordinator, channel) for channel in range(1, 5))


class ChihirosDoseButton(ChihirosEntity, ButtonEntity):
    _attr_translation_key = "dose"

    def __init__(self, coordinator, channel: int) -> None:
        super().__init__(coordinator, f"dose_{channel}")
        self._index = channel - 1
        self._attr_translation_placeholders = {"channel": str(channel)}

    async def async_press(self) -> None:
        await self.coordinator.async_press_dose(self._index)
