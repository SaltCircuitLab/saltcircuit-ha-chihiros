"""Chihiros-Dosierpumpe (DYDOSE) über Bluetooth LE: Frames bauen und Antworten lesen.

Lesende Abfragen und als einziger schreibender Befehl die Handdosierung. Es gibt bewusst keinen
Befehl, der Zeitpläne schreibt, kalibriert, Zähler zurücksetzt oder die Uhrzeit setzt.
"""
from __future__ import annotations

from dataclasses import dataclass

CHANNELS = 4

# Nordic UART Service (Schreiben auf RX, Antworten kommen als Notification auf TX)
UART_WRITE_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
UART_NOTIFY_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"
# Ältere Module (HM-10): eine Kennung für beides
HM10_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

CMD_INFO = 90
CMD_QUERY = 165
MODE_QUERY = 4
ARG_INFO = 1
ARG_TOTALS = 4
ARG_TODAY = 5
MODE_DOSE = 0x1B
DOSE_EXTRA = 2  # Zusatzdosis: zählt in Tages- und Gesamtmenge
DOSE_MIN_ML = 0.2
DOSE_MAX_ML = 100.0  # feste Obergrenze dieser Integration, unabhängig von der eigenen Höchstmenge

NOTIFY_HEADER = 0x5B
KIND_TOTALS = 0x1E
KIND_TODAY = 0x22

_RESERVED = 0x5A  # darf nicht als Zählerbyte vorkommen


def next_msg_id(current: tuple[int, int] = (0, 0)) -> tuple[int, int]:
    """Nächste Nachrichtennummer (zwei Bytes, ohne 0x5A)."""
    high, low = current
    while True:
        if high == 255 and low == 255:
            high, low = 0, 1
        elif low == 255:
            high = (high + 1) % 256
            low = 0
        else:
            low += 1
        if high != _RESERVED and low != _RESERVED:
            return high, low


def checksum(frame: bytes | bytearray) -> int:
    """XOR über alle Bytes ab dem zweiten."""
    if len(frame) < 7:
        raise ValueError("Ein Frame braucht mindestens 7 Bytes")
    value = frame[1]
    for byte in frame[2:]:
        value ^= byte
    return value


def build_frame(cmd: int, mode: int, msg_id: tuple[int, int], params: list[int]) -> bytes:
    frame = bytearray([cmd, 1, len(params) + 5, *msg_id, mode, *params])
    frame.append(checksum(frame))
    return bytes(frame)


def query_info(msg_id: tuple[int, int]) -> bytes:
    """Geräteinfo (lesend, die App fragt sie beim Verbinden ab)."""
    return build_frame(CMD_INFO, MODE_QUERY, msg_id, [ARG_INFO])


def query_totals(msg_id: tuple[int, int]) -> bytes:
    """Gesamtmenge je Kanal seit Inbetriebnahme."""
    return build_frame(CMD_QUERY, MODE_QUERY, msg_id, [ARG_TOTALS])


def query_today(msg_id: tuple[int, int]) -> bytes:
    """Heute dosierte Menge je Kanal."""
    return build_frame(CMD_QUERY, MODE_QUERY, msg_id, [ARG_TODAY])


def manual_dose(msg_id: tuple[int, int], channel: int, ml: float) -> bytes:
    """Einmalige Dosis auf einem Kanal (0 bis 3) der DYDOSE, Menge in 0,1 ml."""
    if channel not in range(CHANNELS):
        raise ValueError("Kanal muss 0 bis 3 sein")
    if not DOSE_MIN_ML <= ml <= DOSE_MAX_ML:
        raise ValueError(f"Menge muss zwischen {DOSE_MIN_ML} und {DOSE_MAX_ML} ml liegen")
    high, low = divmod(int(round(ml * 10)), 256)
    return build_frame(CMD_QUERY, MODE_DOSE, msg_id, [channel, 0, DOSE_EXTRA, high, low])


@dataclass(frozen=True)
class Counters:
    kind: int  # KIND_TOTALS oder KIND_TODAY
    ml: tuple[float, ...]


def parse_notification(data: bytes | bytearray, channels: int = CHANNELS) -> Counters | None:
    """Zählerantwort lesen: 0x5B-Kopf, Art in Byte 5, je Kanal 16 Bit in 0,1 ml ab Byte 6."""
    if len(data) < 6 + 2 * channels or data[0] != NOTIFY_HEADER:
        return None
    if data[5] not in (KIND_TOTALS, KIND_TODAY):
        return None
    values = tuple(
        round(((data[6 + 2 * i] << 8) | data[7 + 2 * i]) / 10, 1) for i in range(channels)
    )
    return Counters(data[5], values)
