import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import _load  # noqa: E402,F401

from chihiros import const  # noqa: E402
from chihiros import protocol as pr  # noqa: E402

# Aufgezeichnete Antworten (Chihiros-App-Mitschnitt aus dem Community-Projekt TheMicDiet/chihiros-led-control)
TOTALS = bytes.fromhex("5b 01 0a 00 02 1e 02 b2 27 7c 08 7a 07 30 84")
TODAY = bytes.fromhex("5b 01 0a 00 01 22 02 58 08 04 01 53 00 c3 7f")


class FrameTest(unittest.TestCase):
    def test_query_totals(self):
        self.assertEqual(pr.query_totals((0, 1)).hex(), "a50106000104040" "6")

    def test_query_today(self):
        self.assertEqual(pr.query_today((0, 1)).hex(), "a501060001040507")

    def test_query_info(self):
        self.assertEqual(pr.query_info((0, 1)).hex(), "5a01060001040103")

    def test_checksum_is_xor_from_second_byte(self):
        frame = pr.query_totals((7, 9))
        value = 0
        for byte in frame[1:-1]:
            value ^= byte
        self.assertEqual(frame[-1], value)

    def test_length_byte(self):
        self.assertEqual(pr.query_totals((0, 1))[2], 6)

    def test_msg_id_skips_reserved_byte(self):
        self.assertEqual(pr.next_msg_id((0, 0x59)), (0, 0x5B))
        self.assertEqual(pr.next_msg_id((0x59, 255)), (0x5B, 0))
        self.assertEqual(pr.next_msg_id((255, 255)), (0, 1))

    def test_msg_id_never_reserved(self):
        msg_id = (0, 0)
        for _ in range(70000):
            msg_id = pr.next_msg_id(msg_id)
            self.assertNotIn(0x5A, msg_id)

    def test_no_write_commands(self):
        """Nur Abfragen: kein Dosierbefehl (0x1B), keine Zeitsetzung (Modus 9)."""
        for build in (pr.query_info, pr.query_totals, pr.query_today):
            frame = build((0, 1))
            self.assertEqual(frame[5], pr.MODE_QUERY)


class ParseTest(unittest.TestCase):
    def test_totals(self):
        parsed = pr.parse_notification(TOTALS)
        self.assertEqual(parsed.kind, pr.KIND_TOTALS)
        self.assertEqual(parsed.ml, (69.0, 1010.8, 217.0, 184.0))

    def test_today(self):
        parsed = pr.parse_notification(TODAY)
        self.assertEqual(parsed.kind, pr.KIND_TODAY)
        self.assertEqual(parsed.ml[0], 60.0)
        self.assertEqual(len(parsed.ml), pr.CHANNELS)

    def test_ignores_other_frames(self):
        self.assertIsNone(pr.parse_notification(bytes.fromhex("5b 01 0a 00 01 30") + bytes(9)))
        self.assertIsNone(pr.parse_notification(bytes.fromhex("a5 01 0a 00 01 22") + bytes(9)))

    def test_two_channel_pump_reads_only_its_channels(self):
        parsed = pr.parse_notification(TOTALS, channels=2)
        self.assertEqual(parsed.ml, (69.0, 1010.8))

    def test_ignores_short_frames_for_channel_count(self):
        self.assertIsNone(pr.parse_notification(TOTALS[:11], channels=4))
        self.assertIsNotNone(pr.parse_notification(TOTALS[:11], channels=2))

    def test_ignores_short_frames(self):
        self.assertIsNone(pr.parse_notification(TOTALS[:10]))
        self.assertIsNone(pr.parse_notification(b""))


class ModelTest(unittest.TestCase):
    def test_known_models(self):
        self.assertEqual(const.model_for("DYDOSEFE0B469BEC3E")[0], 4)
        self.assertEqual(const.model_for("DYTDOSF72810C0DA48")[0], 2)

    def test_unknown_names(self):
        self.assertIsNone(const.model_for("Shelly-123"))
        self.assertIsNone(const.model_for(None))
        self.assertIsNone(const.model_for(""))


if __name__ == "__main__":
    unittest.main()
