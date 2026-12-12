# Chihiros Dosierpumpe für Home Assistant (inoffiziell)

Zeigt Chihiros-Dosierpumpen in Home Assistant an: DYDOSE (4 Kanäle) und Dosing Pump Mate (`DYTDOS…`, 2 Kanäle). Nur lesend, lokal per Bluetooth LE, ohne Cloud. Inoffiziell und nicht mit Chihiros verbunden.

**Status: 0.3.0, experimentell.** DYDOSE und Mate liefern an echter Hardware Werte; bei der Mate ist die Umrechnung noch nicht mit der App verglichen. Das Protokoll stammt aus dem Reverse-Engineering von [TheMicDiet/chihiros-led-control](https://github.com/TheMicDiet/chihiros-led-control).

| Wert | Quelle |
|---|---|
| Gesamtmenge je Kanal (ml) | aus App-Mitschnitt, ungeprüft an echter Pumpe |
| Menge heute je Kanal (ml) | aus App-Mitschnitt, Kanal 3 und 4 unklar |

Steuern ist bewusst nicht eingebaut: kein Dosieren, keine Zeitpläne, keine Uhrzeit setzen. Die Chihiros-App funktioniert parallel weiter, weil die Integration nur alle 5 Minuten kurz verbindet. Ist die App gerade verbunden, fällt ein Abruf aus und die letzten Werte bleiben stehen.

## Restmenge und Reichweite
Die Pumpe kennt ihre Behälter nicht. Nach dem Nachfüllen die Füllmenge in **Kanal n Restmenge** eintragen (vorher ist sie unbekannt). Home Assistant zieht den Zuwachs der Gesamtmenge ab, alle 5 Minuten. Die **Reichweite** erscheint, sobald ein voller Tag beobachtet wurde, also frühestens am übernächsten Tag. Wird der Zähler in der App zurückgesetzt, zählt die Rechnung ab diesem Stand weiter.

## Voraussetzung
Ein Bluetooth-Adapter oder ESPHome-BLE-Proxy von Home Assistant in Reichweite der Pumpe.

## Installation (HACS / Marketplace)
1. Einstellungen → Marketplace (bzw. HACS) → Menü → **Benutzerdefiniertes Repository / Add from link**.
2. `https://github.com/SyfKoJin/saltcircuit-ha-chihiros`, Typ **Integration**.
3. Herunterladen, Home Assistant neu starten.
4. Die Pumpe wird bei Bluetooth-Empfang automatisch erkannt. Sonst: Einstellungen → Geräte & Dienste → **Integration hinzufügen** → *Chihiros Dosierpumpe (inoffiziell)*. Angezeigt werden nur selbst gefundene Pumpen, ohne Adressfeld.

## Technik
Frames und Antworten stehen in [docs/protokoll.md](docs/protokoll.md). Die Tests laufen ohne Home Assistant: `python3 -m unittest discover -s tests`. Rohantworten einer Pumpe vom Rechner aus: `python3 tools/probe.py` (braucht `bleak`).

Der Code hier ist eigenständig geschrieben.

## Lizenz
MIT
