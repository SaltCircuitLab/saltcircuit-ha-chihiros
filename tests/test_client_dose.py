"""Ablauf der Dosierung gegen eine simulierte Pumpe (braucht bleak, sonst übersprungen)."""
import asyncio
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import _load  # noqa: E402,F401

try:
    from bleak.exc import BleakError
    from chihiros import client
except ImportError:
    client = None
from chihiros import protocol as pr  # noqa: E402


class Pump:
    """Antwortet auf Zählerabfragen; behavior: ok, ignore, drop, silent."""

    def __init__(self, behavior):
        self.behavior, self.total, self.doses = behavior, 1000, 0
        self.services = self

    def get_characteristic(self, uuid):
        if uuid == pr.HM10_UUID:
            return None
        return type("C", (), {"uuid": uuid, "properties": ["write"]})()

    async def start_notify(self, _char, callback):
        self.callback = callback

    async def write_gatt_char(self, _char, frame, response):
        if frame[0] == pr.CMD_QUERY and frame[5] == pr.MODE_DOSE:
            self.doses += 1
            if self.behavior == "drop":
                raise BleakError("weg")
            if self.behavior == "ok":
                self.total += frame[10]
        elif frame[0] == pr.CMD_QUERY and self.behavior != "silent":
            data = bytearray([0x5B, 1, 10, 0, 0, pr.KIND_TOTALS]) + self.total.to_bytes(2, "big") * 4 + bytes(1)
            self.callback(None, data)

    async def disconnect(self):
        pass


@unittest.skipIf(client is None, "bleak fehlt")
class DoseFlowTest(unittest.TestCase):
    def run_dose(self, behavior):
        pump = Pump(behavior)

        async def connect(*_args, **_kwargs):
            return pump

        client.establish_connection = connect
        client.INFO_WAIT = 0
        client.REPLY_WAIT = 0.05
        try:
            return pump, asyncio.run(client.dose(None, "DYDOSE", 0, 2.0)), None
        except client.DoseError as err:
            return pump, None, err

    def test_confirmed(self):
        pump, totals, err = self.run_dose("ok")
        self.assertIsNone(err)
        self.assertEqual(totals[0], 102.0)
        self.assertEqual(pump.doses, 1)

    def test_not_confirmed_is_not_repeated(self):
        for behavior in ("ignore", "drop"):
            pump, _totals, err = self.run_dose(behavior)
            self.assertTrue(err.sent)
            self.assertEqual(pump.doses, 1)

    def test_nothing_sent_without_counter(self):
        pump, _totals, err = self.run_dose("silent")
        self.assertFalse(err.sent)
        self.assertEqual(pump.doses, 0)


if __name__ == "__main__":
    unittest.main()
