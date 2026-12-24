# Änderungen

## 0.6.2
- GitHub-Konto umbenannt von SyfKoJin in SaltCircuitLab. Links, README und Lizenz zeigen auf die neue Adresse.
- Keine Änderung an der Funktion.

## 0.6.1
- Name der Integration: „SaltCircuit – Chihiros (inoffiziell)“ (HACS/Marketplace, Integrationsliste, Dialog, README). Domain `chihiros`, Entity-IDs und Geräte-Hersteller bleiben unverändert.

## 0.6.0
- Neu: Textfeld „Kanal N Name“ je Kanal (zum Beispiel KH, CA, Jod). Der Name gilt nur in Home Assistant und wird dort gespeichert, die Pumpe kennt keine Kanalnamen.
- Die Betriebsarten heißen jetzt wie in der Chihiros-App: Einzeldosierung, 24 Stunden, Benutzerdefiniert, Timer. Die Zuordnung von „Benutzerdefiniert“ (frei) und „Timer“ ist nicht an einer Pumpe geprüft.

## 0.5.1
- Der Sensor „Kanal N Betriebsart“ gilt jetzt auch für die Mate (2 Kanäle). Ein Mitschnitt der Statusmeldung beider Pumpen zeigt denselben Aufbau.

## 0.5.0
- Neu, nur lesend: Sensor „Kanal N Betriebsart“ je Kanal der DYDOSE (Einmalig, Automatisch, Timer, Frei, Inaktiv), gelesen aus der Statusmeldung der Pumpe.
- Zeiten und Mengen des Dosierplans liest die Pumpe laut Protokoll nicht aus; sie sind weiter nur in der Chihiros-App sichtbar.
- Ungeprüft an echter Hardware: bleibt die Betriebsart „unbekannt“, steht die Rohmeldung im Debug-Log („Statusmeldung …“).

## 0.4.0
- Die Integration heißt jetzt „Chihiros (inoffiziell)“; bisher werden nur Dosierpumpen unterstützt.
- Manuelles Dosieren für die DYDOSE (4 Kanäle): Menge eintragen und den Knopf zweimal drücken. Die Mate bleibt nur lesend.
- Sicherungen: Höchstmenge je Dosis (ab Werk 0 = gesperrt), feste Obergrenze 100 ml, keine Wiederholung nach Funkfehlern, Menge steht danach wieder auf 0.
- Nach der Dosis wird der Gesamtzähler gelesen; steigt er nicht, erscheint eine Meldung.
- An echter Pumpe noch nicht geprüft: zuerst mit Wasser in einen Messbecher testen.

## 0.3.0
- Restmenge je Kanal: Füllmenge nach dem Nachfüllen eintragen, der Zuwachs der Gesamtmenge wird abgezogen.
- Reichweite je Kanal in Tagen, aus dem Verbrauch der letzten vollen Tage (höchstens 7).
- Diagnose: Signalstärke, letzter Kontakt; Firmware am Gerät, falls die Pumpe sie über die Standard-Kennung meldet.
- SaltCircuit-Icon.
- Weiterhin nur lesend: Es wird nichts an der Pumpe verändert.

## 0.2.0
- Zweites Modell: Chihiros Dosing Pump Mate (Bluetooth-Name `DYTDOS…`, 2 Kanäle). Die Kanalzahl wird je Pumpe beim Einrichten aus dem Namen bestimmt; die Mate legt nur die Sensoren für Kanal 1 und 2 an.
- Bereits eingerichtete DYDOSE-Pumpen bleiben unverändert (4 Kanäle).
- Die Mate ist an echter Hardware noch nicht geprüft; ihr Akkustand wird nicht gelesen.

## 0.1.0
- Erste Version, nur lesend, noch nicht an echter Hardware geprüft.
- Anbindung per Bluetooth LE über den Bluetooth-Adapter oder die BLE-Proxys von Home Assistant, Auto-Erkennung über den Gerätenamen `DYDOSE*`, Zuordnung über die Bluetooth-Adresse.
- Abruf alle 5 Minuten mit kurzer Verbindung (danach sofort getrennt), damit die Chihiros-App parallel weiter funktioniert.
- Entitäten: je Kanal (1 bis 4) die heute dosierte Menge und die Gesamtmenge in ml.
