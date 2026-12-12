"""Kurze Bluetooth-Verbindung zur Pumpe: Zähler abfragen, wieder trennen.

Die Pumpe nimmt nur eine Verbindung gleichzeitig an. Damit die Chihiros-App
weiter funktioniert, wird die Verbindung nach jedem Abruf sofort geschlossen.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from bleak import BleakClient
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from . import protocol as pr

_LOGGER = logging.getLogger(__name__)

REPLY_WAIT = 3.0  # Sekunden Wartezeit je Antwort
INFO_WAIT = 1.0
# Standard-Kennung "Firmware Revision" (Device Information Service), falls die Pumpe sie anbietet
FIRMWARE_UUID = "00002a26-0000-1000-8000-00805f9b34fb"


class ReadError(Exception):
    """Pumpe nicht erreichbar oder ohne brauchbare Antwort."""


@dataclass(frozen=True)
class PumpData:
    totals_ml: tuple[float, ...] | None
    today_ml: tuple[float, ...] | None
    firmware: str | None = None


def _find_chars(client: BleakClient):
    services = client.services
    write = services.get_characteristic(pr.HM10_UUID) or services.get_characteristic(pr.UART_WRITE_UUID)
    if write is None:
        raise ReadError("Keine passende Bluetooth-Kennung gefunden")
    if write.uuid.lower() == pr.UART_WRITE_UUID:
        notify = services.get_characteristic(pr.UART_NOTIFY_UUID)
        if notify is None:
            raise ReadError("Keine Notification-Kennung gefunden")
    else:
        notify = write
    return write, notify


async def _read_firmware(client: BleakClient) -> str | None:
    char = client.services.get_characteristic(FIRMWARE_UUID)
    if char is None:
        return None
    try:
        raw = await client.read_gatt_char(char)
    except (BleakError, TimeoutError):
        return None
    return bytes(raw).decode("utf-8", "replace").strip("\x00 ") or None


async def read_counters(device: BLEDevice, name: str, channels: int = pr.CHANNELS) -> PumpData:
    """Verbindet, fragt Gesamt- und Tagesmenge ab und trennt wieder."""
    replies: dict[int, asyncio.Event] = {pr.KIND_TOTALS: asyncio.Event(), pr.KIND_TODAY: asyncio.Event()}
    values: dict[int, tuple[float, ...]] = {}

    def on_data(_char, data: bytearray) -> None:
        _LOGGER.debug("%s: Antwort %s", name, bytes(data).hex())
        parsed = pr.parse_notification(data, channels)
        if parsed is not None:
            values[parsed.kind] = parsed.ml
            replies[parsed.kind].set()

    try:
        client = await establish_connection(
            BleakClientWithServiceCache, device, name, max_attempts=3
        )
    except (BleakError, TimeoutError) as err:
        raise ReadError(f"Verbindung fehlgeschlagen: {err}") from err

    firmware = None
    try:
        write, notify = _find_chars(client)
        await client.start_notify(notify, on_data)
        use_response = "write" in write.properties
        msg_id = (0, 0)

        async def send(build) -> None:
            nonlocal msg_id
            msg_id = pr.next_msg_id(msg_id)
            frame = build(msg_id)
            _LOGGER.debug("%s: Sende %s", name, frame.hex())
            await client.write_gatt_char(write, frame, response=use_response)

        # Reihenfolge wie die App: erst Info, dann je Abfrage die Antwort abwarten.
        await send(pr.query_info)
        await asyncio.sleep(INFO_WAIT)
        for kind, build in ((pr.KIND_TOTALS, pr.query_totals), (pr.KIND_TODAY, pr.query_today)):
            await send(build)
            try:
                await asyncio.wait_for(replies[kind].wait(), REPLY_WAIT)
            except TimeoutError:
                _LOGGER.debug("%s: Keine Antwort auf Abfrage 0x%02x", name, kind)
        firmware = await _read_firmware(client)
    except (BleakError, TimeoutError) as err:
        raise ReadError(f"Abruf fehlgeschlagen: {err}") from err
    finally:
        try:
            await client.disconnect()
        except (BleakError, TimeoutError):
            pass

    if not values:
        raise ReadError("Die Pumpe hat nicht geantwortet")
    return PumpData(values.get(pr.KIND_TOTALS), values.get(pr.KIND_TODAY), firmware)
