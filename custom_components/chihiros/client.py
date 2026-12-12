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


class DoseError(Exception):
    """Dosierung nicht gesendet (sent=False) oder gesendet, aber nicht bestätigt (sent=True)."""

    def __init__(self, message: str, sent: bool) -> None:
        super().__init__(message)
        self.sent = sent


@dataclass(frozen=True)
class PumpData:
    totals_ml: tuple[float, ...] | None
    today_ml: tuple[float, ...] | None
    firmware: str | None = None
    modes: tuple[str | None, ...] | None = None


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
    snapshot = pr.SnapshotAssembler()
    modes: list[tuple[str | None, ...]] = []

    def on_data(_char, data: bytearray) -> None:
        _LOGGER.debug("%s: Antwort %s", name, bytes(data).hex())
        frame = snapshot.feed(data)
        if frame is not None:
            _LOGGER.debug("%s: Statusmeldung %s", name, frame.hex())
            if channels == pr.CHANNELS:  # Aufbau nur für die DYDOSE belegt
                parsed_modes = pr.parse_modes(frame)
                if parsed_modes is not None:
                    modes.append(parsed_modes)
            return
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
    return PumpData(
        values.get(pr.KIND_TOTALS), values.get(pr.KIND_TODAY), firmware, modes[-1] if modes else None
    )


VERIFY_TRIES = 3


async def dose(device: BLEDevice, name: str, channel: int, ml: float) -> tuple[float, ...]:
    """Dosiert genau einmal und prüft den Gesamtzähler. Gibt die neuen Gesamtstände zurück.

    Der Dosierbefehl wird nie wiederholt: Nach einem Funkfehler ist offen, ob die Pumpe
    ihn angenommen hat, und eine Wiederholung könnte doppelt dosieren.
    """
    replies = asyncio.Event()
    totals: list[tuple[float, ...]] = []

    def on_data(_char, data: bytearray) -> None:
        _LOGGER.debug("%s: Antwort %s", name, bytes(data).hex())
        parsed = pr.parse_notification(data)
        if parsed is not None and parsed.kind == pr.KIND_TOTALS:
            totals.append(parsed.ml)
            replies.set()

    try:
        client = await establish_connection(
            BleakClientWithServiceCache, device, name, max_attempts=3
        )
    except (BleakError, TimeoutError) as err:
        raise DoseError(f"Verbindung fehlgeschlagen: {err}", sent=False) from err

    sent = False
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

        async def read_totals() -> tuple[float, ...] | None:
            replies.clear()
            await send(pr.query_totals)
            try:
                await asyncio.wait_for(replies.wait(), REPLY_WAIT)
            except TimeoutError:
                return None
            return totals[-1]

        await send(pr.query_info)
        await asyncio.sleep(INFO_WAIT)
        before = await read_totals()
        if before is None:
            raise DoseError("Kein Zählerstand vor der Dosis, es wurde nichts gesendet", sent=False)
        sent = True  # ab hier gilt die Dosis als möglicherweise ausgeführt
        await send(lambda current: pr.manual_dose(current, channel, ml))
        for _ in range(VERIFY_TRIES):
            await asyncio.sleep(INFO_WAIT)
            after = await read_totals()
            if after is not None and after[channel] - before[channel] >= ml - 0.05:
                return after
        raise DoseError("Der Gesamtzähler ist nicht um die Dosis gestiegen", sent=True)
    except (BleakError, TimeoutError, ReadError) as err:
        raise DoseError(f"Bluetooth-Fehler: {err}", sent=sent) from err
    finally:
        try:
            await client.disconnect()
        except (BleakError, TimeoutError):
            pass
