# Protokoll der Chihiros-Dosierpumpen (DYDOSE und Mate, Bluetooth LE)

Quelle: das Reverse-Engineering im Community-Projekt `TheMicDiet/chihiros-led-control` (MIT) und dessen Mitschnitte der Chihiros-App. **Nicht** an einer echten Pumpe von diesem Projekt gemessen. Der Code hier ist eigenständig geschrieben.

## Verbindung

- Nordic UART Service: Schreiben auf `6e400002-b5a3-f393-e0a9-e50e24dcca9e`, Antworten als Notification auf `6e400003-...`. Ältere Module (HM-10) nutzen eine Kennung `0000ffe1-...` für beides.
- Es ist nur eine Verbindung gleichzeitig möglich. Deshalb verbindet die Integration kurz und trennt sofort wieder.

## Frame (App → Pumpe)

`Befehl | 01 | Länge | Nr hoch | Nr tief | Modus | Parameter... | Prüfbyte`

- Länge = Anzahl Parameter + 5.
- Prüfbyte = XOR aller Bytes ab dem zweiten (Byte 1) bis vor das Prüfbyte.
- Die Nachrichtennummer (zwei Bytes) überspringt den Wert `0x5A`.

## Abfragen (nur lesend)

| Abfrage | Befehl | Modus | Parameter |
|---|---|---|---|
| Geräteinfo | `0x5A` | 4 | `01` |
| Gesamtmenge je Kanal | `0xA5` | 4 | `04` |
| Menge heute je Kanal | `0xA5` | 4 | `05` |

Die App-Verbindung beginnt zusätzlich mit einem Befehl, der die Uhrzeit setzt (Befehl `0x5A`, Modus 9). Den sendet diese Integration bewusst nicht.

## Handdosierung (einziger schreibender Befehl)

Befehl `0xA5`, Modus `0x1B`, Parameter `Kanal (0-3) | 0 | 2 | Menge hoch | Menge tief` (0,1 ml). `2` = Zusatzdosis, zählt in Tages- und Gesamtmenge. Beispiel 2,0 ml auf Kanal 1 mit Nummer 6: `A5 01 0A 00 06 1B 00 00 02 00 14 00`. Im Community-Projekt an einer DYDOSE (Firmware 07.25.18) mitgeschnitten.

## Antwort (Pumpe → App)

`5B 01 0A | Nr hoch | Nr tief | Art | 4 × 16 Bit (hoch, tief) | Prüfbyte` (15 Byte)

- Art `0x1E`: Gesamtmenge, `0x22`: Menge heute.
- Je Kanal ein Wert in 0,1 ml (Hex `02 B2` = 690 = 69,0 ml).

## Statusmeldung (nur DYDOSE, seit 0.5.0)

Auf die Geräteinfo (`0x5A`, Modus 4, `01`) antwortet die DYDOSE laut Community-Projekt mit einer 50-Byte-Meldung (`5B` ... Byte 5 = `0xFE`, Längenbyte `0x30`). An den Byte-Offsets 9, 18, 27 und 36 steht die Betriebsart je Kanal in der Reihenfolge der Firmware: 0 einmalig, 1 automatisch, 2 Timer, 3 frei, 4 inaktiv. Uhrzeiten und Mengen des Plans stehen darin nicht. Kommt die Meldung in mehreren Notifications, setzt die Integration sie zusammen. Ungeprüft an einer echten Pumpe dieses Projekts.

## Offen

- Der Mitschnitt der Tagesmenge enthält für Kanal 3 und 4 auffällige Werte. Bei den Gerätemodellen DYDOSE scheint das Prüfbyte der Tagesantwort nur die Bytes 1 bis 10 zu decken. Die Integration prüft das Prüfbyte der Antworten deshalb nicht und zeigt die Tageswerte aller vier Kanäle an. Ob das an einer echten Pumpe stimmt, ist noch zu prüfen (Rohantworten mit `tools/probe.py` oder im Debug-Log).
- Ob die Pumpe ohne vorherigen Zeitbefehl antwortet, ist ungeprüft.

## Modelle

| Bluetooth-Name beginnt mit | Modell | Kanäle |
|---|---|---|
| `DYDOSE` | Dosing Pump (4 Köpfe) | 4 |
| `DYTDOS` | Dosing Pump Mate (2 Köpfe, Akku) | 2 |

Die Antwort wird je Modell auf die ersten Kanäle gekürzt. Bei der Mate ist offen, ob sie dasselbe Antwortformat liefert wie die DYDOSE (Länge, Prüfbyte); Rohantworten stehen im Debug-Log.
