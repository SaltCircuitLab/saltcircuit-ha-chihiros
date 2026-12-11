# Änderungen

## 0.1.0
- Erste Version, nur lesend, noch nicht an echter Hardware geprüft.
- Anbindung per Bluetooth LE über den Bluetooth-Adapter oder die BLE-Proxys von Home Assistant, Auto-Erkennung über den Gerätenamen `DYDOSE*`, Zuordnung über die Bluetooth-Adresse.
- Abruf alle 5 Minuten mit kurzer Verbindung (danach sofort getrennt), damit die Chihiros-App parallel weiter funktioniert.
- Entitäten: je Kanal (1 bis 4) die heute dosierte Menge und die Gesamtmenge in ml.
