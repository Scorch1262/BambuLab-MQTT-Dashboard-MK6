# Drucker Dashboard (MK6)

Lokales Web-Dashboard für 3D- und Resin-Drucker im eigenen Netzwerk. Ein Python-Programm, keine Cloud, kein Account.

Aktueller Stand: **v4.13.0** · [Änderungen](CHANGELOG.md) · [Handbuch](docs/handbuch.md)

![Dashboard-Beispielansicht (Demo-Daten)](docs/Bilder.png)

*Alle Namen und Werte in den Bildern sind erfundene Demo-Daten.*

## Funktionen

Das Dashboard hat fünf Reiter:

| Reiter | Was er kann | Handbuch |
|---|---|---|
| **Drucker** | Status, Temperaturen, Kameras, Materialfächer, Druck per Drag & Drop, Verlauf, Warteschlangen, FarmBot, Räume, MQTT-Sensoren und -Schalter, Netzschalter, Druckfortschritt per MQTT | [Abschnitt 3](docs/handbuch.md#3-reiter-drucker) |
| **Materiallager** | Filament-, Resin- und Pulverbestand mit Preisen, Materialvergleich, Nachbestellliste, Export, Ersatzteillager | [Abschnitt 5](docs/handbuch.md#5-reiter-materiallager) |
| **DruckerFarm** | gezeichnete Werkstatt mit Regalen, Druckern und AMS, Live-Status, Abluft, Leuchte, Sensoren und Kameras, Export als PNG oder SVG | [Abschnitt 7](docs/handbuch.md#7-reiter-druckerfarm) |
| **Standardteile** | häufig gedruckte Dateien dauerhaft speichern, zu Projekten bündeln und erneut einreihen | [Abschnitt 4](docs/handbuch.md#4-reiter-standardteile) |
| **Wartungsbuch** | Wartungszustand nach Druckstunden, fällige Aufgaben, Protokoll mit Teilen und Kosten je Drucker | [Abschnitt 6](docs/handbuch.md#6-reiter-wartungsbuch-seit-v310-eigener-reiter-seit-v311) |

**Reiterübergreifend:** Druckkosten (Material und Strom), Datensicherung und Wiederherstellung, Programm-Update, 7 Sprachen und zwei umschaltbare Designs (V1.0.0 und V2.1.0).

## Unterstützte Drucker

| Hersteller | Benötigt | Materialfächer |
|---|---|---|
| Bambu Lab (X1, A1, A2, H2, P1, P2, X2) | LAN-Modus + Developer Mode, Access Code | AMS |
| Prusa | PrusaLink-Passwort | – |
| Creality | Moonraker | CFS |
| Ultimaker | einmalige Kopplung | – |
| OctoPrint | API-Key | – |
| Anycubic Kobra | LAN-Modus oder Rinkhals | ACE (LAN-Modus) |
| Elegoo (Centauri Carbon, Neptune 4) | Netzwerkzugriff bzw. Moonraker | – |
| Flashforge | Seriennummer + Check Code | Materialstation |
| QIDI | Moonraker | QIDI Box |
| Snapmaker (U1, 2.0) | Moonraker bzw. Freigabe am Drucker | U1: 4 Druckköpfe |
| MakerBot | Kopplung | – |
| Formlabs | PreFormServer oder Cloud | – |

Nicht alle Modelle sind an echter Hardware geprüft. Kamera, Dateiformate und Einschränkungen je Drucker: [Handbuch](docs/handbuch.md#2-drucker-einrichten).

## Installation

**Fertige Programme (aktuellstes Release):**

- [Download für Windows](../../releases/latest/download/DruckerDashboard-v4.13.0-windows.zip)
- [Download für macOS (Apple Silicon)](../../releases/latest/download/DruckerDashboard-v4.13.0-macos-arm64.zip)

Zip entpacken (alle Dateien im selben Ordner lassen) und starten. [Zur Release-Seite](../../releases/latest)

**Aus dem Quellcode** (Python 3.9+):

```bash
pip install -r requirements.txt
python app.py
```

**Docker** (Linux, NAS, Raspberry Pi mit 64 Bit):

```bash
git clone <Repo-Adresse> drucker-dashboard && cd drucker-dashboard
docker compose up -d --build
```

Mehr dazu im [Handbuch](docs/handbuch.md#docker).

**Linux, OpenWrt, GL.iNet Brume 2:** [LINUX-INSTALL.md](LINUX-INSTALL.md)

Danach im Browser `http://<IP-des-Rechners>:8000` öffnen und unter *Einstellungen → Drucker verwalten* die Drucker anlegen.

## Sicherheit

Das Dashboard hat **keinen Login**. Nur im vertrauenswürdigen Heimnetz betreiben und nie ins Internet freigeben (Zugriff von außen über VPN).
Zugangsdaten stehen im Klartext in `config.json` und in der Sicherungsdatei.

## Mehr

| Thema | Dokument |
|---|---|
| Bedienung und Einstellungen | [docs/handbuch.md](docs/handbuch.md) |
| Fehlersuche und Grenzen | [Handbuch, Abschnitt 10](docs/handbuch.md#10-fehlersuche--grenzen) |
| Build und Release | [Handbuch, Abschnitt 9](docs/handbuch.md#9-build--release) |
| Aufbau des Quellcodes | [docs/architektur.md](docs/architektur.md) |
| Frühere Versionen | [docs/historie.md](docs/historie.md) |
