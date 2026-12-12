import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))
import _load  # noqa: E402,F401

from chihiros.consumption import Tracker, consumed  # noqa: E402

DAY = date(2026, 12, 12)


class ConsumedTest(unittest.TestCase):
    def test_increase(self):
        self.assertEqual(consumed(1636.5, 1638.2), 1.7)

    def test_overflow(self):
        self.assertEqual(consumed(6553.0, 1.4), 2.0)

    def test_reset_counts_nothing(self):
        self.assertEqual(consumed(1000.0, 0.0), 0.0)


class TrackerTest(unittest.TestCase):
    def test_first_reading_counts_nothing(self):
        tracker = Tracker()
        tracker.set_remaining(0, 500)
        tracker.update(0, 1000.0, DAY)
        self.assertEqual(tracker.remaining(0), 500)

    def test_remaining_falls_and_stops_at_zero(self):
        tracker = Tracker()
        tracker.update(0, 1000.0, DAY)
        tracker.set_remaining(0, 5)
        tracker.update(0, 1002.0, DAY)
        self.assertEqual(tracker.remaining(0), 3.0)
        tracker.update(0, 1010.0, DAY)
        self.assertEqual(tracker.remaining(0), 0.0)

    def test_average_skips_partial_first_day_and_today(self):
        tracker = Tracker()
        tracker.update(0, 100.0, DAY)
        tracker.update(0, 101.0, DAY)
        tracker.set_remaining(0, 100)
        self.assertIsNone(tracker.days_left(0, DAY))
        self.assertIsNone(tracker.days_left(0, DAY + timedelta(days=1)))
        tracker.update(0, 105.0, DAY + timedelta(days=1))
        today = DAY + timedelta(days=2)
        self.assertEqual(tracker.daily_average(0, today), 4.0)
        self.assertEqual(tracker.days_left(0, today), 24.0)

    def test_window_is_seven_days(self):
        tracker = Tracker()
        total = 0.0
        for offset in range(20):
            total += 2.0 if offset > 10 else 10.0
            tracker.update(0, total, DAY + timedelta(days=offset))
        self.assertEqual(tracker.daily_average(0, DAY + timedelta(days=20)), 2.0)
        self.assertLessEqual(len(tracker.state["0"]["days"]), 8)

    def test_state_survives_reload(self):
        tracker = Tracker()
        tracker.update(1, 10.0, DAY)
        tracker.set_remaining(1, 50)
        again = Tracker(tracker.state)
        again.update(1, 12.0, DAY)
        self.assertEqual(again.remaining(1), 48.0)


if __name__ == "__main__":
    unittest.main()
