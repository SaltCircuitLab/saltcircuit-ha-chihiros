import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import _load  # noqa: E402,F401

from chihiros import protocol as pr  # noqa: E402
from chihiros.dosing import DoseControl, DoseRefused  # noqa: E402


class FrameTest(unittest.TestCase):
    def test_documented_example(self):
        self.assertEqual(pr.manual_dose((0, 6), 0, 2.0).hex(), "a5010a00061b000002001400")

    def test_large_volume_uses_two_bytes(self):
        self.assertEqual(pr.manual_dose((0, 1), 3, 100.0)[9:11], bytes([3, 232]))

    def test_limits(self):
        for channel, ml in ((4, 1.0), (-1, 1.0), (0, 0.1), (0, 100.1)):
            with self.assertRaises(ValueError):
                pr.manual_dose((0, 1), channel, ml)


class ControlTest(unittest.TestCase):
    def setUp(self):
        self.control = DoseControl()

    def refused(self, now):
        with self.assertRaises(DoseRefused):
            self.control.press(0, now)

    def ready(self):
        self.control.set_limit(5)
        self.control.set_amount(0, 2)

    def test_locked_without_limit(self):
        self.control.set_amount(0, 2)
        self.refused(0)
        self.refused(2)

    def test_two_presses_dose_once(self):
        self.ready()
        self.refused(100)
        self.assertEqual(self.control.press(0, 102), 2.0)
        self.assertEqual(self.control.amount(0), 0.0)
        self.refused(104)

    def test_too_fast_and_too_late(self):
        self.ready()
        self.refused(100)
        self.refused(100.3)
        self.refused(120)
        self.assertEqual(self.control.press(0, 122), 2.0)

    def test_changed_amount_needs_new_confirmation(self):
        self.ready()
        self.refused(100)
        self.control.set_amount(0, 3)
        self.refused(102)

    def test_above_own_limit(self):
        self.ready()
        self.control.set_amount(0, 6)
        self.refused(100)
        self.refused(102)

    def test_channels_are_confirmed_separately(self):
        self.ready()
        self.control.set_amount(1, 2)
        self.refused(100)
        with self.assertRaises(DoseRefused):
            self.control.press(1, 102)


if __name__ == "__main__":
    unittest.main()
