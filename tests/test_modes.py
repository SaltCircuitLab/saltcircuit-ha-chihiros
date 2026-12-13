import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import _load  # noqa: E402,F401

from chihiros import protocol as pr  # noqa: E402


def snapshot(modes=(2, 2, 4, 4)) -> bytes:
    data = bytearray(pr.SNAPSHOT_LENGTH)
    data[0] = 0x5B
    data[1] = 0x01
    data[2] = 0x30
    data[5] = pr.KIND_SNAPSHOT
    for offset, mode in zip(pr.MODE_OFFSETS, modes):
        data[offset] = mode
    return bytes(data)


# Echte Statusmeldungen vom 2026-12-13 (Debug-Log): DYDOSE (auto, auto, single, inactive) und Mate (single, single)
DYDOSE_REAL = bytes.fromhex("5b08300001fe070c2c0100000000000000320100000000000000360008190000000000000400000000000000000a0a010000")
MATE_REAL = bytes.fromhex("5b02300001fe070c2b00081e00000000001400082d0000000000140000000000000000000000000000000000000202000000")


class ModesTest(unittest.TestCase):
    def test_parse_modes(self):
        self.assertEqual(pr.parse_modes(snapshot((0, 1, 2, 3))), ("single", "auto", "timer", "free"))
        self.assertEqual(pr.parse_modes(snapshot((4, 4, 4, 4))), ("inactive",) * 4)

    def test_real_frames(self):
        self.assertEqual(pr.parse_modes(DYDOSE_REAL), ("auto", "auto", "single", "inactive"))
        self.assertEqual(pr.parse_modes(MATE_REAL)[:2], ("single", "single"))

    def test_unknown_mode_is_none(self):
        self.assertEqual(pr.parse_modes(snapshot((9, 1, 1, 1)))[0], None)

    def test_wrong_frame(self):
        self.assertIsNone(pr.parse_modes(b"\x5b\x01\x0a\x00\x01\x1e\x00"))
        self.assertIsNone(pr.parse_modes(snapshot()[:40]))

    def test_assembler_single_packet(self):
        frame = snapshot()
        self.assertEqual(pr.SnapshotAssembler().feed(frame), frame)

    def test_assembler_split_packets(self):
        frame = snapshot((1, 3, 2, 4))
        assembler = pr.SnapshotAssembler()
        self.assertIsNone(assembler.feed(frame[:20]))
        self.assertIsNone(assembler.feed(frame[20:40]))
        self.assertEqual(assembler.feed(frame[40:]), frame)

    def test_counters_pass_through(self):
        totals = bytes.fromhex("5b 01 0a 00 02 1e 02 b2 27 7c 08 7a 07 30 84")
        self.assertIsNone(pr.SnapshotAssembler().feed(totals))

    def test_counter_reply_aborts_partial_snapshot(self):
        assembler = pr.SnapshotAssembler()
        assembler.feed(snapshot()[:20])
        totals = bytes.fromhex("5b 01 0a 00 02 1e 02 b2 27 7c 08 7a 07 30 84")
        self.assertIsNone(assembler.feed(totals))
        self.assertEqual(assembler.feed(snapshot()), snapshot())


if __name__ == "__main__":
    unittest.main()
