#!/usr/bin/env python3
"""Nur lesender Test: sucht eine Chihiros-Dosierpumpe (DYDOSE) per Bluetooth und gibt die Rohantworten aus.

Vorher in der Chihiros-App trennen (die Pumpe nimmt nur eine Verbindung an).
Benötigt: pip install bleak. Aufruf: python3 tools/probe.py [Bluetooth-Adresse]
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "custom_components"))
import types

pkg = types.ModuleType("chihiros")
pkg.__path__ = [os.path.join(os.path.dirname(__file__), "..", "custom_components", "chihiros")]
sys.modules["chihiros"] = pkg
from chihiros import protocol as pr  # noqa: E402

from bleak import BleakClient, BleakScanner  # noqa: E402


async def main() -> None:
    address = sys.argv[1] if len(sys.argv) > 1 else None
    if address is None:
        print("Suche 10 s nach DYDOSE ...")
        devices = await BleakScanner.discover(timeout=10)
        found = [d for d in devices if (d.name or "").startswith("DYDOSE")]
        for d in found:
            print("gefunden:", d.name, d.address)
        if not found:
            sys.exit("Keine Pumpe gefunden")
        address = found[0].address

    async with BleakClient(address) as client:
        write = client.services.get_characteristic(pr.HM10_UUID) or client.services.get_characteristic(pr.UART_WRITE_UUID)
        notify = client.services.get_characteristic(pr.UART_NOTIFY_UUID) if write.uuid.lower() == pr.UART_WRITE_UUID else write
        await client.start_notify(notify, lambda _c, data: print("<-", bytes(data).hex(" "), pr.parse_notification(data)))
        msg_id = (0, 0)
        for build in (pr.query_info, pr.query_totals, pr.query_today):
            msg_id = pr.next_msg_id(msg_id)
            frame = build(msg_id)
            print("->", frame.hex(" "))
            await client.write_gatt_char(write, frame, response="write" in write.properties)
            await asyncio.sleep(3)


asyncio.run(main())
