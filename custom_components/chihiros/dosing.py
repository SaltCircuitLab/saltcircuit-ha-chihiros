"""Sicherungen für die Handdosierung, ohne Home-Assistant-Importe."""
from __future__ import annotations

from . import protocol as pr

CONFIRM_MIN = 1.0  # Sekunden; schneller gilt als versehentlicher Doppeltipp
CONFIRM_MAX = 10.0


class DoseRefused(Exception):
    """Es wird (noch) nicht dosiert; der Text erklärt warum."""


class DoseControl:
    def __init__(self) -> None:
        self.limit = 0.0  # 0 = Dosieren gesperrt
        self._amounts: dict[int, float] = {}
        self._armed: dict[int, float] = {}

    def amount(self, index: int) -> float:
        return self._amounts.get(index, 0.0)

    def set_amount(self, index: int, ml: float) -> None:
        self._amounts[index] = round(ml, 1)
        self._armed.pop(index, None)

    def set_limit(self, ml: float) -> None:
        self.limit = round(ml, 1)
        self._armed.clear()

    def press(self, index: int, now: float) -> float:
        """Gibt beim bestätigenden Druck die Menge zurück und setzt sie auf 0."""
        ml = self.amount(index)
        if self.limit <= 0:
            raise DoseRefused("Zuerst die Höchstmenge je Dosis eintragen.")
        if ml < pr.DOSE_MIN_ML:
            raise DoseRefused(f"Zuerst eine Menge ab {pr.DOSE_MIN_ML} ml eintragen.")
        if ml > min(self.limit, pr.DOSE_MAX_ML):
            raise DoseRefused(f"{ml} ml liegen über der Höchstmenge von {self.limit} ml.")
        armed = self._armed.get(index)
        if armed is None or now - armed > CONFIRM_MAX:
            self._armed[index] = now
            raise DoseRefused(
                f"{ml} ml auf Kanal {index + 1}: zum Bestätigen innerhalb von 10 Sekunden noch einmal drücken."
            )
        if now - armed < CONFIRM_MIN:
            raise DoseRefused("Zu schnell gedrückt: nach einer Sekunde noch einmal drücken.")
        self._armed.pop(index)
        self._amounts[index] = 0.0
        return ml
