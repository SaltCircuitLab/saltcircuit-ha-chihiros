"""Restmenge und Reichweite je Kanal, berechnet aus dem Zuwachs der Gesamtmenge.

Die Pumpe kennt ihre Behälter nicht: Die Füllmenge trägt man in Home Assistant ein,
jeder Zuwachs der Gesamtmenge wird davon abgezogen. Ohne Home-Assistant-Importe.
"""
from __future__ import annotations

from datetime import date, timedelta

WINDOW_DAYS = 7
COUNTER_SPAN = 6553.6  # 16 Bit in 0,1 ml, danach beginnt der Zähler wieder bei 0


def consumed(last: float, new: float) -> float:
    """Verbrauch zwischen zwei Gesamtständen."""
    if new >= last:
        return round(new - last, 1)
    if last > COUNTER_SPAN - 500 and new < 500:  # Überlauf
        return round(new + COUNTER_SPAN - last, 1)
    return 0.0  # Zähler zurückgesetzt: ab hier neu zählen


class Tracker:
    """Zustand als einfaches Dict, damit Home Assistant ihn speichern kann."""

    def __init__(self, state: dict | None = None) -> None:
        self.state: dict = state if isinstance(state, dict) else {}

    def _channel(self, index: int) -> dict:
        return self.state.setdefault(str(index), {"last_total": None, "remaining": None, "since": None, "days": {}})

    def update(self, index: int, total: float, today: date) -> None:
        channel = self._channel(index)
        if channel["since"] is None:
            channel["since"] = today.isoformat()
        if channel["last_total"] is not None:
            used = consumed(channel["last_total"], total)
            key = today.isoformat()
            channel["days"][key] = round(channel["days"].get(key, 0.0) + used, 1)
            if channel["remaining"] is not None:
                channel["remaining"] = max(0.0, round(channel["remaining"] - used, 1))
        channel["last_total"] = total
        oldest = (today - timedelta(days=WINDOW_DAYS)).isoformat()
        channel["days"] = {day: ml for day, ml in channel["days"].items() if day >= oldest}

    def set_remaining(self, index: int, ml: float) -> None:
        self._channel(index)["remaining"] = round(ml, 1)

    def remaining(self, index: int) -> float | None:
        return self._channel(index)["remaining"]

    def daily_average(self, index: int, today: date) -> float | None:
        """Mittel der letzten vollen Tage (höchstens 7); der erste, angebrochene Tag zählt nicht."""
        channel = self._channel(index)
        if channel["since"] is None:
            return None
        start = max(date.fromisoformat(channel["since"]) + timedelta(days=1), today - timedelta(days=WINDOW_DAYS))
        count = (today - start).days
        if count < 1:
            return None
        total = sum(channel["days"].get((start + timedelta(days=i)).isoformat(), 0.0) for i in range(count))
        return round(total / count, 2)

    def days_left(self, index: int, today: date) -> float | None:
        remaining = self.remaining(index)
        average = self.daily_average(index, today)
        if remaining is None or not average:
            return None
        return round(remaining / average, 1)
