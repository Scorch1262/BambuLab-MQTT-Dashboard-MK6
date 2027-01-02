# Drucker Dashboard – Handbuch

Alle Einzelheiten zur Bedienung. Kurzfassung: [README](../README.md).

## Inhalt

1. [Installation & Start](#1-installation--start)
2. [Drucker einrichten](#2-drucker-einrichten)
3. [Reiter Drucker](#3-reiter-drucker) – Oberflaeche, Karte, Druck per Drag & Drop, Verlauf/Warteschlangen/FarmBot, MQTT-Sensoren
4. [Reiter Standardteile](#4-reiter-standardteile)
5. [Reiter Materiallager](#5-reiter-materiallager) – Filament, Ersatzteile
6. [Reiter Wartungsbuch](#6-reiter-wartungsbuch-seit-v310-eigener-reiter-seit-v311)
7. [Reiter DruckerFarm](#7-reiter-druckerfarm)
8. [Einstellungen & Betrieb](#8-einstellungen--betrieb)
9. [Build & Release](#9-build--release)
10. [Fehlersuche & Grenzen](#10-fehlersuche--grenzen)

---

## 1. Installation & Start

**Fertige Programme:** unter *Releases* im GitHub-Repo liegt je ein Zip fuer Windows und macOS (Apple Silicon) mit `DruckerDashboard(.exe)`,
`FtpsUploadHelper(.exe)`, `ffmpeg(.exe)` und dem Formlabs-**PreFormServer** (Windows: Unterordner `PreFormServer`, macOS: `PreFormServer.app`). **Alles im selben Ordner lassen**, weitere Installation ist
nicht noetig. Starten, dann im Browser `http://<IP-des-PCs>:8000` oeffnen. Die `config.json` entsteht beim ersten Start.

**macOS:** Das Zip enthaelt nur `DruckerDashboard.app` (FFmpeg, FtpsUploadHelper und PreFormServer liegen darin). Die App ist nicht von Apple signiert. Vor dem ersten Start entweder im Terminal `xattr -dr com.apple.quarantine <Pfad zur DruckerDashboard.app>` ausfuehren, oder einmal zu oeffnen versuchen und dann unter Systemeinstellungen → Datenschutz & Sicherheit auf "Dennoch oeffnen" klicken. Ein Doppelklick oeffnet ein Terminal-Fenster; Fenster schliessen beendet das Dashboard.

**Daten unter macOS:** `~/Library/Application Support/DruckerDashboard`. **Wer schon eine Installation hat:** die App in deren Ordner (neben `config.json`) legen, dann werden die bisherigen Daten benutzt. Vorher die `xattr`-Zeile ausfuehren, sonst startet macOS die App aus einem Zwischenordner und findet die Daten nicht.

### Docker

Voraussetzung: Docker mit Compose auf einem 64-Bit-System (amd64 oder arm64, z. B. Linux-PC, NAS, Raspberry Pi 4/5).

```bash
docker compose up -d --build                 # bauen und starten (im Repo-Ordner)
git pull && docker compose up -d --build     # aktualisieren
docker compose logs -f                       # Meldungen ansehen
docker compose down                          # beenden, Daten bleiben erhalten
```

Danach `http://<IP-des-Rechners>:8000`. Anderer Port: `DASHBOARD_PORT=8080 docker compose up -d`. Die Zeitzone ist `Europe/Berlin` (Variable `TZ`).

- **Daten** (Konfiguration, Verlaeufe, Lager, Projekte) liegen im Volume `drucker-dashboard-data`. `docker compose down -v` loescht sie.
- **Umzug von einer bisherigen Installation:** dort unter Einstellungen die Sicherung herunterladen und im Container wieder einspielen.
- **Update** nur wie oben; der Update-Knopf installiert im Container nichts.
- **Netzwerk:** Die Drucker werden ueber ihre IP-Adresse erreicht, das normale Bridge-Netz genuegt dafuer. Nur unter Linux ist bei Bedarf `network_mode: host` moeglich (dann `ports` entfernen).
- **Formlabs:** Den PreFormServer gibt es nur fuer Windows und macOS, er ist nicht im Container. Moeglich sind die Formlabs Cloud oder ein PreFormServer auf einem anderen Rechner (`preform_server` in `/data/config.json`, nicht geprueft).
- **Eigener Speicherort** fuer Druckdateien muss ein eingebundener Ordner sein (`volumes`), sonst geht er beim Neuanlegen verloren. Bei einem Ordner statt Volume muss er der Benutzer-ID 1000 gehoeren.

**Aus dem Quellcode** (Python 3.9+):
```bash
python -m venv venv && venv\Scripts\activate   # Windows
pip install -r requirements.txt                # flask, paho-mqtt (1.6.1!), pyinstaller
python app.py                                  # -> http://<IP-des-PCs>:8000
```
Die Kamera der X1/P1/P2/H2/X2-Serie und externe RTSP-Kameras brauchen **FFmpeg** (im Release-Zip enthalten, sonst ueber `PATH`).
Linux/OpenWrt (Autostart, FFmpeg fuer musl): siehe [LINUX-INSTALL.md](../LINUX-INSTALL.md). Auf dem GL.iNet Brume 2 erledigt `brume2/install.sh` Installation, Update, Sicherung und Wiederherstellung; ein Offline-Update geht mit ZIP in `/tmp` und dem Befehl `dashboard-update` (LINUX-INSTALL.md, Abschnitt 0). Fuer Zugriff aus dem LAN ggf. Port `8000` in der Firewall freigeben.

## 2. Drucker einrichten

Einstellungen → "Drucker verwalten".

| Typ | Angaben | Voraussetzung |
|---|---|---|
| **Bambu Lab** | Name, IP, Access Code, Seriennummer (Druckerfamilie ergibt sich aus dem gewaehlten Drucker) | LAN-Modus + **Developer Mode** (am Drucker, pro Geraet; die Verbindung zur Bambu-App ist dann gekappt). H2-Serie/P2S: **USB-Stick muss stecken** (sonst `553 Could not create file`); X1/P1/A1 brauchen eine microSD. |
| **Ultimaker** | Name, IP | Einmalige Kopplung: "Jetzt koppeln", am Display bestaetigen. |
| **OctoPrint** | IP, API-Key, optional Port/HTTPS/Webcam-URL | – |
| **Creality** | IP, Moonraker-Port (7125), optional API-Key/Webcam-URL | Moonraker muss laufen (z. B. [Creality-Helper-Script](https://github.com/Guilouz/Creality-Helper-Script-Wiki)); "Creality OS" ohne Klipper geht nicht. |
| **Prusa** | Name, IP, PrusaLink-Passwort, optional Benutzer (`maker`), Port (80), Webcam-URL | PrusaLink am Drucker aktiv (Einstellungen → Netzwerk → PrusaLink). Status, Fortschritt, Temperaturen, Abbrechen und Upload mit Druckstart. **Nicht an echter Hardware geprueft** (umgesetzt nach der PrusaLink-API-Beschreibung von Prusa). |
| **Elegoo Centauri Carbon** | Name, IP | Netzwerkzugriff am Drucker aktiv. Centauri Carbon 2 wird nicht unterstuetzt. |
| **Flashforge** | Name, IP, Seriennummer, Check Code | LAN-Modus am Drucker. |
| **Anycubic Kobra** | Name, IP | Am Drucker den **LAN-Modus** einschalten. Nur eine LAN-Verbindung gleichzeitig (Slicer vorher trennen). Gedruckt wird ohne ACE von der externen Spule. Kamera braucht FFmpeg. Resin-Drucker (Photon) werden nicht angebunden. |
| **Snapmaker 2.0** | Name, IP | Beim ersten Verbinden am Touchscreen bestaetigen. J1 und Artisan werden nicht unterstuetzt. |
| **MakerBot** | Name, IP | Kopplung am Drucker bestaetigen; Protokoll aus einer Community-Bibliothek, vom Hersteller nicht dokumentiert. |
| **QIDI, Snapmaker U1, Elegoo Neptune, Anycubic (Rinkhals)** | wie Creality (Moonraker) | – |
| **Formlabs** | Name, IP | Laufender **PreFormServer** (`--port 44388`), vollstaendig offline, kein Login. Das Dashboard kann ihn selbst starten/stoppen (Einstellungen → "PreFormServer": Pfad, optional Autostart); im Release-Zip liegt er bereits bei. Angezeigt werden Status, Restzeit und Material. Form Wash/Cure ohne "L" haben keine Netzwerkfunktion. **Alternative (nur Drucker): Formlabs Cloud** – Einstellungen → "Formlabs Cloud" mit Client-ID/-Secret; dann ist kein PreFormServer noetig. |

**Bearbeiten:** je Drucker *Bearbeiten* (Typ nicht aenderbar). Access Code/API-Key werden nicht angezeigt – **leer lassen = unveraendert**.

Beim Anlegen zuerst den **Hersteller**, darunter den **Drucker** waehlen.

**Bambu-Druckerfamilie** (X1, A1, H2, P1, P2, X2 = X2D, A2 = A2L) bestimmt FTPS-/Druckstart-Profil und Kamera-Protokoll:
- **A1-Serie:** Kamera ohne weitere Einstellung (MJPEG, Port 6000).
- **Offene Rahmen (A1, A1 mini, A2):** Zusatz- und Kammerlüfter gibt es nicht und werden in der Kachel nicht angezeigt (nur Bauteil- und Hotend-Lüfter).
- **A2-Serie (A2L, offener Rahmen wie A1):** keine Kammertemperatur/AMS-Lite-Feuchte-Anzeige; Kamera RTSPS, falls der Drucker eine `rtsp…`-URL meldet, sonst MJPEG Port 6000; FTPS-Profil A1 mit automatischem Fallback X1. **Nicht an echter Hardware geprueft.** X2D/A2L werden anhand des Modellnamens erkannt (Modell-IDs unbekannt).
- **X1/P1/P2/H2/X2:** am Drucker zusaetzlich **"LAN Only Liveview"** aktivieren und FFmpeg bereitstellen.

## 3. Reiter Drucker

### 3.1 Oberflaeche

- **Bedien-Modus** (Standard): Karten, Kameras, Verlauf, Warteschlangen, Druckfunktionen; Layout 1–4 Spalten (pro Browser gemerkt).
- **Einstellungen-Modus:** Drucker, Raeume, Kameras, MQTT-Geraete, FarmBot, globale Warteschlange, Verlaufslimit, Sprache, Update, Log.
- **Raeume:** rein organisatorische Gruppen fuer Drucker, Kameras und MQTT-Kacheln; Reihenfolge per ▲/▼. Ein geloeschter Raum loescht nichts.
- **Externe RTSP-Kameras:** `rtsp://`/`rtsps://`, optional Raum und Zugangsdaten (Sonderzeichen werden kodiert). Braucht FFmpeg.
- **Sprache:** Deutsch, Englisch, Franzoesisch, Spanisch, Chinesisch, Japanisch, Tuerkisch; wirkt sofort fuer alle Geraete. Serverseitige Fehlermeldungen bleiben deutsch.
- **Kleine Bildschirme** (bis 760 px, z. B. 5"-Display hochkant): kompakte Kopfzeile, eine Karte pro Zeile, Dialoge passen sich an, kein seitliches Scrollen.

![Drucker-Reiter auf einem schmalen Display](mobile_printers.png)

### 3.2 Anzeigen auf der Karte

- **Materialfaecher ausser Bambu (seit v4.7.0):** Anycubic ACE, Snapmaker U1 (Druckkoepfe), Flashforge (Materialstation), QIDI Box und Creality CFS
  (eine K2 als "Creality (sonstiger Klipper-Drucker)" anlegen). Gelesen wird nur; nicht an echter Hardware geprueft.
- **Temperaturen:** Duese, Bett, Kammer jeweils Ist/Soll ("215 / 220°C") mit kleinem Verlaufsdiagramm (nur im Browser). Kammer: nicht bei A1 (kein Sensor).
- **AMS:** Faecher je Einheit gruppiert (inkl. AMS HT), mit Feuchte (AMS 2 Pro in %, aeltere AMS Stufe 1–5, AMS lite keine) und – falls gemeldet – Temperatur.
  Das gerade geladene Fach traegt einen ▶-Pfeil; bei externer Spule steht ein Hinweis.
- **Druckzeit und Bild:** geschaetzte Druckzeit aus der Datei (Bambu `slice_info.config`, Ultimaker `;TIME:`), Vorschaubild neben dem Fortschrittsbalken.
- **Abbrechen:** Knopf neben dem Fortschrittsbalken (mit Rueckfrage) fuer Bambu, Ultimaker, OctoPrint und Creality; nicht fuer Formlabs.
- **Beleuchtung (Bambu):** Schalter "Beleuchtung Ein/Aus" (`ledctrl` an die per `lights_report` gemeldeten Lichter; A1: Arbeitslicht, sonst Kammerlicht).
- **Luefter (Bambu):** neben dem Lichtschalter in Prozent: Bauteil, Zusatz, Kammer, Hotend (nur was der Drucker meldet). Jeder Luefter hat ein Propeller-Symbol,
  das sich je nach Prozentwert dreht (0 % = Stillstand; bei "Bewegung reduzieren" im Betriebssystem ohne Animation). Die Drucker melden Stufen 0–15; Umrechnung Stufe/15·100 ist eine Annahme.

### 3.3 Bambu Lab: Druck per Drag & Drop

Fertig gesclicte **`.gcode.3mf`** (Bambu Studio/OrcaSlicer) auf die Drucker-Karte ziehen (Voraussetzung: Developer Mode).

**Dialog "Druck zuweisen":**
- **Material:** je benoetigtem Filament (Plate 1, bei einzeln exportierten Platten die jeweilige Platte) eine Karte; darunter alle AMS-Faecher als Kacheln
  (Farbe, Sorte, Restmenge), nach Einheit gruppiert, plus **"Extern"**. Leere Faecher sind nicht waehlbar.
- **Vorschlag:** aus Farbe und Typ vorgewaehlt und markiert. Es wird nie geraten: Verbundwerkstoffe (z. B. `PLA-CF`) werden nicht mit der Grundsorte verwechselt; ohne Treffer ist "Extern" gewaehlt.
- **Optionen:** Zeitraffer (Standard aus), Bettnivelierung (an), Fluss-Kalibrierung (an) und bei Mehrduesen-Druckern (H2D, H2D Pro, H2C, X2D) Duesenversatz-Kalibrierung (an).

**Ablauf:** Upload per FTPS (Port 990), danach MQTT-Kommando `project_file`. Schlaegt der Upload fehl, bleiben Datei und Zuordnung erhalten – einfach erneut klicken.
Waehrend des Uploads pausieren Status/Kamera/AMS kurz. Nicht bestaetigte Auftraege werden nach 20 Minuten aufgeraeumt.
Der Zeitraffer wird ueber eine getrennte Kamera-Einstellung gesteuert, die das Dashboard vor jedem Start passend setzt. Externe Spule: `ams_id 255 / slot_id 0`, `use_ams` aus (bei H2 immer).

**Druckertyp-Pruefung (seit v3.0.0):** Beim Hochladen (Drag & Drop **und** Warteschlange) liest das Dashboard aus der Datei, fuer welchen Bambu-Drucker sie gesliced wurde
(`printer_model` in `project_settings.config`; Rueckfaelle: `printer_model_id` in `slice_info.config`, Config-Block der Plate-G-Code-Datei).
Gehoert sie zu einer **anderen Familie** als der gewaehlte Drucker, erscheint ein Popup mit je einem Knopf **"Auf <Drucker> hochladen"** pro passendem Drucker im Dashboard,
**"Trotzdem hochladen"** und **"Abbrechen"**. Laesst sich das Ziel nicht erkennen (z. B. anderer Slicer), wird nicht gewarnt.

> Nicht an echter Hardware verifiziert: Wirkung von `nozzle_offset_cali` auf jeder Firmware, der linke externe Halter (vermutlich `ams_id 254`) bei Zwei-Duesen-Geraeten,
> die Modell-IDs N2S/O1D/O1S/O1E/O1C der Typpruefung (nur Rueckfall; BL-P001, C11, C12, C13, N1, N7 sind belegt). Details: `historie.md`.

### 3.4 Verlauf, Warteschlangen & FarmBot

- **Verlauf** (Uhr-Symbol): jeder gesendete Auftrag mit Zeit, Vorschaubild (Bambu) und Druckzeit. Aktionen: *Erneut drucken*, *In Warteschlange*, *Zuweisen* (an anderen Drucker gleichen Typs/Familie),
  *Loeschen*, **☆ Standardteil**. Limit pro Drucker: `history_max_jobs` (Standard 30; leer/`0`/`null`/`"unendlich"` = unbegrenzt), auch in den Einstellungen aenderbar.
- **Warteschlange** (Listen-Symbol, alle Drucker ausser Formlabs): beschaeftigte oder **offline** Drucker nehmen zugewiesene Dateien automatisch in die Warteschlange. Aeltester Auftrag oben, ▲/▼ sortiert,
  *Datei hinzufuegen* (auch per Drag & Drop), *Druckraum leer – naechsten senden* startet den obersten Auftrag. Auch hier gibt es **☆ Standardteil**.
- **G-Code-Drucker (seit v3.9.0: auch OctoPrint, Creality, Prusa):** Datei auf die Karte ziehen oder ueber *Datei auswaehlen*. Freie Drucker starten sofort, beschaeftigte reihen ein.
- **Modellpruefung fuer G-Code:** gelesen wird `; printer_model` (PrusaSlicer/OrcaSlicer, auch `.bgcode`), `M862.3` oder `;TARGET_MACHINE.NAME` (Cura). Passt das Modell nicht, erscheint dasselbe Popup wie bei Bambu Lab
  (passenden Drucker waehlen, trotzdem hochladen, abbrechen). Bei OctoPrint, "Creality (andere)" und "Prusa (andere)" das Feld **Druckermodell** im Drucker eintragen. Ohne erkennbares Modell wird nicht gewarnt.
- Formlabs hat keine Warteschlange: Druckauftraege laufen ueber PreForm, einen dokumentierten Weg fuer Uploads ueber das Dashboard nutzt dieses nicht.
- **Globale Warteschlange** (Einstellungen): alle Drucker teilen sich eine Warteschlange, der naechste freie Drucker nimmt den aeltesten Auftrag. Nur bei mindestens 2 Druckern desselben Typs
  (Bambu: derselben Familie; G-Code-Drucker: desselben Modells). Beim Ein-/Ausschalten werden Eintraege zusammengefuehrt bzw. in die Warteschlange des ersten Druckers uebernommen – nichts geht verloren.
- **FarmBot** (Einstellungen → "FarmBot", nur Bambu/Ultimaker, mehrere moeglich): eigene Warteschlange, die selbst einen freien, passenden Drucker sucht.
  Einrichten: Namenszusatz, Hersteller + Familie, Arbeitstag (von/bis), maximale Wartezeit. Datei per Drag & Drop in das FarmBot-Feld ziehen.
  Reihenfolge automatisch: ueberfaellige Auftraege zuerst, dann kuerzeste Druckzeit, ohne Zeitangabe ans Ende (Handsortierung ▲/▼ gilt bis zum naechsten Auftrag).
  Der Arbeitstag begrenzt nur das *Starten*. "Naechsten Druck starten" sucht einen freien Drucker mit Lastverteilung und zeigt bei Bedarf dessen Kamerabild ("Druckraum frei"/"Anderer Drucker"); danach der gewohnte Material-Dialog.

### 3.5 Eigene MQTT-Sensoren/Schalter

Einstellungen → "MQTT-Geraete": ueber einen zweiten, von den Druckern unabhaengigen Broker (z. B. Home Assistant/Mosquitto) lassen sich Sensoren (Anzeige) und Schalter (Ein/Aus) einbinden.

1. Broker-Adresse/Port/Zugangsdaten eintragen und speichern.
2. *+ Sensor/Schalter hinzufuegen*: Drucker oder **"Kein Drucker (eigenstaendig)"**, Art, Topic + Einheit bzw. Befehls-Topic + Payloads. Zuletzt empfangene Topics lassen sich per Klick uebernehmen.
3. **Anzeigebereich:** "Generisch" (Bereich "Sensoren & Schalter"), "Temperatur" oder "Luftfeuchtigkeit" (Temperaturzeile der Karte). Jeder Sensor hat eine Sparkline;
   eigenstaendige Eintraege sind eigene Kacheln und einem Raum zuweisbar.

Alternativ per Hand in `config.json` (Beispiel: `config.example.json`, Felder `extras_mqtt` global und `extras` je Drucker).

**Mehrfach senden:** Bei Schaltern (3.5) und Netzschaltern (3.6) laesst sich einstellen, wie oft die Nachricht gesendet wird (1 bis 20) und wie lang die Pause ist (100 bis 10000 ms, Vorgabe 500). Ein neuer Befehl desselben Schalters bricht ausstehende Wiederholungen ab. Nicht bei Umschalt-Befehlen wie `TOGGLE` verwenden.

### 3.6 Netzschalter je Drucker

Schaltet die Stromversorgung eines Druckers ueber eine externe MQTT-Steckdose oder ein Relais. Benutzt denselben Broker wie die MQTT-Geraete (3.5).

1. Unter Einstellungen → "MQTT-Geraete" den Broker eintragen.
2. Drucker bearbeiten → **Netzschalter (MQTT)** aufklappen: Topic zum Schalten, Nachricht fuer Ein und Aus; optional ein Status-Topic samt Werten.
3. Erst dann zeigt die Kachel die Knoepfe **Ein / Aus**.

**Farbe der Knoepfe (seit v4.13.0):** **Ein** ist gruen bzw. **Aus** rot, wenn das Status-Topic diesen Zustand meldet. Ohne Status-Topic zaehlt die letzte Nachricht auf dem Topic zum Schalten (auch von anderen Geraeten). Ist nichts Passendes bekannt - z. B. nach einem Neustart ohne "retained" Wert -, bleiben beide neutral.

**Weitere Nachrichten (seit v4.13.0):** Ueber **+ Weitere Nachricht** lassen sich bis zu 10 zusaetzliche Topics mit eigener Nachricht fuer Ein und Aus verknuepfen. Ein leeres Feld heisst: bei diesem Knopf nichts senden. "Wie oft senden" gilt fuer alle; die Farbe richtet sich nur nach dem ersten Topic bzw. dem Status-Topic.

Beispiel Tasmota: Topic `cmnd/drucker1/POWER`, Nachrichten `ON` / `OFF`, Status-Topic `stat/drucker1/POWER`.

Ausschalten wird immer nachgefragt, waehrend eines Drucks mit einer zweiten, deutlichen Warnung. Das Dashboard schaltet **nie von selbst**.

### 3.7 Druckfortschritt an einen MQTT-Broker senden (seit v4.12.0)

Je Drucker kann der Fortschritt in Prozent an denselben Broker gesendet werden wie bei den MQTT-Geraeten (3.5).

1. Unter Einstellungen → "MQTT-Geraete" den Broker eintragen und aktivieren.
2. Drucker bearbeiten → **Druckfortschritt senden (MQTT)** aufklappen und ein Topic eintragen, z. B. `drucker/x1/fortschritt`.

Gesendet wird nur die Zahl (`0` bis `100`, ohne Prozentzeichen), auf Wunsch "retained" (Vorgabe): bei jeder Aenderung und nach jedem neuen Verbindungsaufbau, auch ohne geoeffnete Webseite. Nach Druckende steht dort, was der Drucker selbst meldet (je nach Typ `100` oder `0`). Ist der Drucker laenger als 10 Sekunden nicht erreichbar, wird einmal die eingetragene **Offline-Nachricht** gesendet (z. B. `offline`); ist das Feld leer, bleibt der letzte Wert stehen.

Ein bereits als "retained" gespeicherter Wert bleibt im Broker, auch wenn das Haekchen, das Topic oder der Drucker entfernt wird.

### Kosten je Druckteil (seit v4.4.0)

Angezeigt werden Material, Strom und Summe im Verlauf, in Warteschlangen, und bei Standardteilen (mit Projektsumme); auf den Druckerkacheln seit v4.5.0 nicht mehr.

- **Material:** Verbrauch aus der Druckdatei x Preis je kg bzw. Liter. Die Preisliste (`drucker_dashboard/resources/material_prices.json`, Stand 30.12.2026) ist mitgeliefert und wird nicht automatisch aktualisiert. UltiMaker, Flashforge und Formlabs: Haendlerpreise; Prusa: US-Listenpreis 1:1 als EUR. Ein "≈" markiert Richtwerte (Material oder Preis unbekannt). Vorrang: Preis aus dem Materiallager (gleicher Hersteller wie der Drucker), dann eigener Preis in den Einstellungen, dann die Liste; fehlt ein Listenpreis des Herstellers, gilt ein Lagerpreis desselben Materials.
- **Strom:** Druckzeit (laut Slicer) x Leistung x Strompreis. Die Leistung ist ein Richtwert je Modell und je Drucker aenderbar.
- **Grenzen:** Der Preis richtet sich nach dem Hersteller des Druckers, nicht nach der tatsaechlich eingelegten Spule. Ohne Verbrauchsangabe in der Datei (z. B. Formlabs) gibt es keine Materialkosten.

### Design umschalten (seit v4.8.0)

Unter *Einstellungen → Design* stehen zwei Aussehen zur Wahl: **V1.0.0** (bisher, Standard) und **V2.1.0**
(Dashboard-Design). Die Wahl gilt für alle Geräte, die Seite lädt danach neu. Die Funktionen sind in beiden gleich.

Nur im Design V2.1.0:

- Kopfzeile mit Störungszähler (Antippen springt zum ersten gestörten Drucker), Anzahl verbundener Drucker und Uhr.
- Zustand je Kachel als Farbstreifen und Wort: läuft, pausiert, fertig, bereit, Störung.
- Störung = Drucker nicht erreichbar oder Fehlermeldung. Ein über den Netzschalter ausgeschalteter Drucker zählt nicht.

Die 3D-Ansicht der DruckerFarm und die selbst gewählten Projektfarben sehen in beiden Designs weitgehend gleich aus.

## 4. Reiter Standardteile

Dauerhaft aufbewahrte Druckdateien (seit v3.0.0), gespeichert in `standard_parts/`.

- **Markieren:** je Auftrag in Warteschlange und Verlauf der Knopf **☆ Standardteil**. Identischer Inhalt wird nicht doppelt angelegt. **Keine Maximalanzahl.**
- **Projekte:** Teile ankreuzen → **Zu Projekt zusammenfassen** → Projektname. Zusammengehoerige Teile stehen nebeneinander in einem **farbigen Rahmen** (je Projekt eine Farbe).
  Teile lassen sich zu einem Projekt hinzufuegen oder herausloesen; Projekte lassen sich umbenennen oder aufloesen (die Teile bleiben). Teile ohne Projekt stehen als **Einzelteile** darunter.
- **Drucken:** je Teil **"In Warteschlange von..."** (nur kompatible Drucker: gleicher Typ, bei Bambu gleiche Familie; bei G-Code wird zusaetzlich das Modell der Datei geprueft). Ein ganzes Projekt auf einmal einzureihen ist nicht moeglich.

## 5. Reiter Materiallager

Seit v3.7.0: **KEXCELLED K5** in 2,85 mm und **PrimaCreator PrimaSelect** in 1,75 und 2,85 mm (u. a. ABS+, Silber, Glow in the Dark). Farbwerte sind angenaehert; nicht jede Farbe ist in jeder Spulengroesse lieferbar.

Verwaltet das Filament (auch aus dem Einstellungen-Modus erreichbar). Der Bestand liegt in `material_stock.json` neben der `config.json`.

**Preise (seit v4.5.0):** unter *Bestand bearbeiten* hat jede Sorte ein Feld **Preis** (€/kg, Resin €/l); *Mein Bestand* zeigt den Preis nur an (seit v4.6.1). Leer = Listenpreis. Der Preis gilt fuer alle Farben der Sorte; bei mehreren Sorten desselben Herstellers und Materials zaehlt der Mittelwert.

### 5.1 Ansichten

| Ansicht | Inhalt |
|---|---|
| **Mein Bestand** | Rollen nach Typ gruppiert (1,75 mm, 2,85 mm, **Resin (SLA)**, **Pulver (SLS)**); Favoriten oben |
| **Vergleich** | Zwei Materialien als Tabelle, der bessere Wert ist gruen; Bestandsmaterial steht oben |
| **Nachbestellung** | Alle markierten Rollen, "Liste kopieren" |
| **Bestand bearbeiten** | Datenbank mit Suche, Typ-/Herstellerfilter, "In Bestand", "Eigenes Material anlegen" |
| **Export** | "JSON (komplett)" (Bestand, Favoriten, Fotos, eigene Materialien) oder "CSV" (Semikolon, UTF-8). Einen Import gibt es nicht. |

### 5.2 Mein Bestand

![Bestandskacheln mit Markierung fuer eingelegte Rollen](material_loaded.png)

- Pro Farbe: Rollenzahl (direkt tippbar, auch **0**), Stern, Warenkorb (zur Nachbestellung), **Mindestmenge**. Faellt die Rollenzahl darunter, kommt das Material automatisch in die Nachbestellung (Kachel rot umrandet).
- Typen mit bis zu 5 Farben stehen nebeneinander, Karten einer Zeile sind gleich hoch. Reihenfolge per ▲/▼ (Typ) bzw. ◀/▶ (Farbe). Die technischen **Parameter** sind standardmaessig eingeklappt.
- **Eingelegte Rollen:** alle 5 s werden die gemeldeten AMS-Faecher verbundener Drucker dem Katalog zugeordnet (Sorte + Farbe). Die passende Kachel zeigt eine **orange Markierung mit der Anzahl**
  (Tooltip: Drucker, AMS, Fach, Restmenge); nicht eingetragene Rollen erscheinen als Zeile ueber der Liste. Bestandsmengen werden dadurch **nie veraendert**.

### 5.3 Datenbank (offline)

- **Hersteller:** Bambu Lab (46 Linien, ca. 300 Farben), UltiMaker (2,85 mm), eSUN, Polymaker, SUNLU, PrimaCreator PrimaSelect, Creality, Recreus (Filaflex, Foamy) und
  **Formlabs** (66 Eintraege: SLA-Resins und SLS-Pulver; Resin = Flaschen-, Pulver = Dosen-Symbol). Filter *Alle Hersteller* und Herstellermarke je Karte.
- **Eigenschaften je Linie:** Schmelztemperatur, Glasuebergang (Tg), Vicat, HDT, Dichte, Zug-/Biegefestigkeit, Bruchdehnung, Biege-E-Modul, Schlagzaehigkeit, Druck-/Betttemperatur, Trocknen, Duese, Gehaeuse.
  Je Farbe: Vorschau, Name und **Bambu-Nummer**.
- **Temperaturstabilitaet:** die Kartenzeile zeigt *Formstabil bis X °C* (Reihenfolge HDT, Vicat, Tg, Tm); aufgeklappt eine **Skala 0–300 °C**. Fehlen HDT/Vicat im Datenblatt, wird ein typischer
  Familienwert mit "~" ergaenzt; echte Datenblattwerte haben Vorrang. Amorphe Materialien (PETG, ABS, ASA, PC) haben keinen ausgepraegten Schmelzpunkt.
- **Empfohlene Druckeinstellungen:** Duesen-/Betttemperatur, Trocknen, gehaertete Duese, Gehaeuse, Bauteilluefter, Geschwindigkeit, Bauplatte (typisch je Materialfamilie).
- **Eigene Materialien:** alle Eigenschaftsfelder, Filamentdurchmesser und beliebig viele Farben; bearbeiten, loeschen, vergleichen, in den Bestand uebernehmen.

![Temperaturskala im Materiallager](material_temp.png)

### 5.4 Grenzen

- Vorschaubilder sind generierte Spulen-Illustrationen, keine Produktfotos. UltiMaker-Farben sind RAL-Nummern, die Hex-Werte daraus angenaehert.
- Werte sind Typwerte aus Datenblaettern; **leere Felder sind nicht verifiziert**. Fuer 13 von 46 Bambu-Linien liegen nur Temperatur-/Handhabungsdaten vor. Einzelne Datenblaetter enthalten Druckfehler.
- **eSUN/Polymaker/SUNLU/PrimaSelect/Creality/Recreus:** Naeherungen aus dem Gedaechtnis, nicht gegen aktuelle Datenblaetter geprueft; Farben sind generische Paletten.
- **Formlabs:** Namen/Kategorien/Farben von formlabs.com (Stand 18.12.2026); Zahlenwerte nur, wo in Formlabs-Quellen gefunden (Tg fuer 14 Resins laut Supportseite, HDT nur wo genannt), sonst leer. Aeltere Harze und Starter-Packs fehlen.
- Quellen: Bambu-Lab-Datenblaetter/Filament Guide, UltiMaker-TDS, Formlabs-Produkt- und Supportseiten, SpoolmanDB (MIT, Farbwerte), Bambu-Lab-RFID-Library (GPL-3.0, nur Fakten).

### 5.5 Ersatzteile (seit v3.1.0, modellgenau seit v3.3.0)

Ansicht **Ersatzteile** im Materiallager. Wie beim Filament zeigt die Liste **nur lagernde Teile**; ueber **✎ Bestand bearbeiten** erscheint der komplette Katalog, aus dem Teile per *In Bestand* aufgenommen bzw. entfernt werden (*Fertig* kehrt zurueck).

**Katalog je Druckermodell (194 Teile):** Ein Teil gilt nur fuer die Modelle, die an der Karte stehen. Modelle: A1 mini, A1, A2L, P1P, P1S, X1/X1C, X1E, P2S, X2D, H2D, H2S, H2C sowie AMS, AMS lite, AMS 2 Pro, AMS HT. Teile mit anderer Groesse oder Bauform sind getrennt, z. B.:
- **Druckplatten:** A1 mini 180×180 mm (FAP008/FAP009/FAP012), A1/P1/X1 256×256 mm, H2D/H2S 350×320 mm, H2C/A2L 330×320 mm - jeweils Smooth, Textured, Dual-Texture, Cool Plate SuperTack, Engineering Plate.
- **Hotends/Duesen:** A1-Serie (A1 mini/A1/A2L, FAH018-FAH021), X1- und P1-Serie getrennt (X1E eigenes Hotend), H2/P2S/X2D (Quick-Swap, FAH023-FAH026, High Flow; beim H2C nur linker Hotend), H2C-Induktions-Hotends (rechts).
- Heatbed, Extruder, Boards, Display, Luefter, Motoren usw. je Serie/Modell.

**Filter:** Suche (Name/Artikelnr.), **Modell** (einzeln oder "Alle Modelle <Serie>"), Kategorie, "Nur vorraetig". Jedes Teil zeigt Symbol (schematisch, kein Foto), Modell-Chips, Artikelnummer (nur wo belegt) und ggf. Hinweise (z. B. "nicht fuer X1E").

**⚠ Passung pruefen:** Zuordnungen, die nur nach Bauart angenommen und **nicht** durch Bambu-Store oder Haendlerseiten belegt sind (62 Teile), tragen diese Markierung - vor dem Kauf im Store pruefen. A2L/X2D sind nur so weit abgedeckt, wie Teile belegt waren.

- **Bestand:** je Teil Stueckzahl (− / + oder tippen), **Mindestmenge** und Warenkorb-Markierung zur Nachbestellung; unter der Mindestmenge wird die Karte rot.
- **Eigene Teile:** *Eigenes Teil anlegen* (Name, Kategorie, Modelle, Symbol, Artikelnr.), loeschbar.
- **Preise in Euro:** Katalogpreise ("ab" = ab-Preis) nur, wo sie fuer genau dieses Modell vom Bambu-EU-Store belegt sind; eigener Preis je Teil ueberschreibt sie; *Lagerwert* oben.
- **Migration:** Bestaende aus v3.1/v3.2 (allgemeine Teile) erscheinen als eigene Teile *(alt)* mit unveraenderter Stueckzahl/Preis/Notiz; durch das passende Modellteil ersetzen und den alten Eintrag loeschen.

## 6. Reiter Wartungsbuch (seit v3.1.0, eigener Reiter seit v3.1.1)

Je Drucker ein eigenes Log fuer Reparaturen, Wartungen, Erweiterungen, Teiletausch und Kalibrierungen (alle Druckertypen, nicht nur Bambu).
Erreichbar ueber den Reiter **Wartungsbuch** oder ueber den Knopf **🔧 Wartung** in der Kopfzeile jeder Druckerkarte - der Knopf oeffnet direkt das Wartungsbuch dieses Druckers.

### Wartungszustand (seit v3.6.0)

Oben im Reiter steht je Drucker ein farbiger Balken. Er **fuellt sich** mit den Druckstunden seit der letzten Wartung; die Farbe wandert dabei stufenlos von Gruen ueber Gelb und Orange nach Rot (voll und rot = faellig oder ueberfaellig). Er zeigt die dringendste Aufgabe, die Prozentzahl den verbrauchten Anteil; daneben stehen die **Druckstunden**. Darunter laesst sich die Aufgabenliste aufklappen, jede Aufgabe mit Intervall, Restzeit und eigenem Balken (fuellt sich ebenso).

- **Druckstunden:** Creality/Klipper liefert die Gesamtzeit selbst (Moonraker). Bambu, Prusa, Ultimaker, OctoPrint und Formlabs liefern sie ueber die genutzten Schnittstellen nicht: Das Dashboard zaehlt selbst, solange es laeuft. Den Zaehlerstand vom Drucker kann man als Startwert eintragen.
- **Erledigt (seit v3.8.0):** ein Klick setzt die Aufgabe auf heute zurueck und schreibt sie ins Wartungsbuch. Noch nie eingetragene Aufgaben werden ab dem ersten Aufruf gerechnet und so gekennzeichnet.
- **Faellig nach Druckstunden (seit v3.8.0):** Kalenderangaben der Hersteller sind mit 3 Druckstunden pro Tag umgerechnet (7 Tage = 20 h, 30 = 90 h, 91 = 270 h, 365 = 1100 h). Intervalle sind aenderbar; alte Tages-Werte werden automatisch umgestellt.
- **Intervalle:** nach Herstellerangaben je Wartungsprofil (Link unter der Liste), aenderbar; eigene Aufgaben moeglich. Profil wird automatisch gewaehlt (bei A1 mini/H2C/H2D anhand des Druckernamens) und ist umstellbar.
- **Grenzen:** Fuer A2L, H3C/P3C, MK3.5, OctoPrint, Formlabs und allgemeine Creality-Drucker sind keine Herstellerintervalle hinterlegt. H2C (und teils X1/P1) stammen aus Drittquellen. Zustandsabhaengige Arbeiten ohne Zeitangabe haben keinen Balken.
- Gespeichert in `maintenance_state.json`.

### Wartungsbuch

- **Teileauswahl im Formular:** nach Druckerfamilie gefiltert, bei mehreren Modellen (z. B. A1/A1 mini) zusaetzlich nach **Modell** waehlbar.
- **Liste:** schmale Spalten fuer Datum, Druckstunden und Art, breite Spalte *Bezeichnung* (Notiz, Teile, Kosten darunter).
- **Eintragen** ueber ein Formular (*+ Neuer Eintrag*): Datum, **Druckstunden** (Zaehlerstand, von Hand - sie werden nicht automatisch aus dem Drucker gelesen), Art, Bezeichnung, Beschreibung, optional Kosten
  und **verwendete Teile** aus dem Ersatzteilkatalog (standardmaessig nur zur Druckerfamilie passende) oder als Freitext. Haken "vom Ersatzteilbestand abziehen" verringert den Bestand beim Anlegen.
- **Einsicht:** fortlaufende Liste, neueste zuerst, mit Datum, Stunden, Art, Text, Teilen und Kosten; Eintraege lassen sich bearbeiten und loeschen. Die Kopfzeile zeigt Anzahl, letzten Stand und Kosten gesamt.
- **Geloeschte Drucker:** Jeder Drucker wird beim Oeffnen des Wartungsbuchs und vor dem Loeschen gemerkt; sein Log bleibt danach lesbar (Anzeige "(geloescht)").
  Drucker, die vor v3.1.0 geloescht wurden, sind nicht mehr bekannt.
- Gespeichert in `maintenance_log.json` (Programmordner, steht in `.gitignore`).

## 7. Reiter DruckerFarm

Gezeichnete **Frontalansicht** der Werkstatt mit Regalen, Druckern und AMS; der Status der echten Drucker wird alle 3 s uebernommen. Alle Grafiken sind selbst gezeichnet.

![DruckerFarm in Frontalansicht](farm_front.png)

### 7.1 Schnellstart und Bedienung

1. Reiter **DruckerFarm** → **Einstellungen**.
2. **Schritt 1 · Werkstatt bauen:** Regale, Arbeitsplatten, Trennwaende und Textfelder platzieren.
3. **Schritt 2 · Geraete platzieren:** Drucker, AMS und Raumobjekte auf Boeden/Platten ziehen, dem echten Drucker zuweisen.
4. **Fertig** – die Szene zeigt den Live-Status. Das Layout liegt in `farm_layout.json`.

| Aktion | So geht es |
|---|---|
| Auswaehlen | Anklicken; **Rahmen aufziehen** waehlt mehrere Objekte des Schritts (Umschalt + Klick fuegt hinzu) |
| Verschieben | Ziehen oder Pfeiltasten (gemeinsam bei Mehrfachauswahl; Regalinhalt wandert mit) |
| Loeschen / Duplizieren | Entf bzw. Knopf im Auswahl-Bereich (Duplizieren in Schritt 1) |
| Regalboden | Boden ziehen (Raster 5 cm) oder Hoehenfeld (0–270 cm); ganzes Regal: an Pfosten ziehen oder Shift + Boden |
| Zoom | 100–400 % oberhalb der Szene |

### 7.2 Werkstatt bauen (Schritt 1)

- **Regale** (1–5 Boeden, frei platzierbar) und **Arbeitsplatten**; Drucker/AMS sind in diesem Schritt gesperrt.
- **Trennwaende** (Knoepfe *Trennwand |* und *Trennwand —*) mit Laenge, Hoehe, Ausrichtung und optionaler **Tuer**, damit lassen sich mehrere Raeume darstellen. **Textfelder** (*+ Text*) fuer Beschriftungen.
- **Raumgroesse automatisch:** der Raum passt sich dem Umriss aller Objekte an (mind. 12×7, max. 60×30 Zellen), die Ansicht fuellt die Seite.

![Einstellungsmenue der DruckerFarm](farm_edit.png)

### 7.3 Geraete platzieren (Schritt 2)

- **Drucker:** Bambu Lab, UltiMaker, Creality, Snapmaker, Anycubic, Elegoo, QIDI, Flashforge, MakerBot, Prusa, Formlabs (inkl. Studio 1 und Wash+Cure), Phrozen, Asiga u. a. Beim Platzieren wird das Modell gewaehlt und der **reale Drucker** zugewiesen
  (Zuordnung: Bambu/UltiMaker/Creality/Formlabs jeweils ueber den eigenen Typ, die uebrigen Hersteller ueber OctoPrint). Resin-Drucker haben eine getoente Haube.
- **AMS** (AMS, 2 Pro, lite, HT): einem Drucker und einer AMS-Nummer zugeordnet, zeigt Spulen in der **echten Farbe**. Auf demselben Boden steht es auf dem Drucker; ueber die AMS-Eigenschaften laesst sich ein anderer Boden waehlen.
- **Raum & Technik** (haengt an der Rueckwand): **Abluft**, **Leuchte**, **Sensor-Anzeige** (bis zu zwei Werte mit Graph) und **Kamera**.

| Objekt | Anbindung |
|---|---|
| **Abluft / Leuchte** | **Schalter (MQTT)** aus den eigenen Sensoren/Schaltern (3.5); optionale **Statusquelle** zeigt den echten Zustand ("Werte fuer Ein", Standard `on,1,true,ein,an`) |
| **Sensor-Anzeige** | Sensor aus der Liste oder beliebiges Topic des zweiten Brokers; Art (Temperatur/Luftfeuchte/Sonstiges) bestimmt die Farbe |
| **Kamera** | Kamera eines Druckers oder **externe RTSP-Kamera**; Tooltip mit Live-Bild, Klick oeffnet den Stream; Blickrichtung einstellbar |

![Werkstatt mit Abluft, Sensor-Anzeige, Kamera und Leuchte](farm_room.png)

### 7.4 Anzeige im Betrieb

| Zustand | Balken am Regalboden | Darstellung |
|---|---|---|
| Druckt | orange, Fuellstand = Fortschritt, Text = Restzeit | bewegte Achsen, wachsendes Teil, gruene Lampe |
| Pausiert | gelb | gelbe Lampe |
| Fehler | rot, "Fehler" | rot blinkend, Warndreieck |
| Bereit | gruen, "Bereit" | atmende blaue Lampe |
| Offline | grau, "Offline" | ausgegraut |

- **Tooltips:** Drucker: Status, Datei, Fortschritt, Restzeit, Temperaturen; AMS: Fachbelegung, Temperatur und Feuchte. Klick auf Abluft/Leuchte schaltet, Klick auf die Kamera oeffnet das Live-Bild.
- **G-Code per Drag & Drop:** eine Datei auf einen Drucker (oder sein AMS) ziehen verhaelt sich **wie auf der Drucker-Karte** (3.3). Fuer nicht zugewiesene Drucker oder andere Typen erscheint ein Hinweis.
- **Export:** *PNG* (hohe Aufloesung) und *SVG* (verlustfrei) speichern die Werkstatt ohne Bearbeitungshilfen als `Werkstatt-JJJJ-MM-TT`; Animationen sind statisch.
- Eingelegte Rollen erscheinen zusaetzlich als Markierung im Materiallager (5.2).

### 7.5 Grenzen

- Modelle sind **stilisierte Eigenzeichnungen**; Masse der meisten Modelle ab v2.34.0 sind geschaetzt (Namen wie H3C, P3C, K3, K2 SE nicht gegen Herstellerdaten geprueft). Combos = Drucker + AMS einzeln platzieren.
  Snapmaker U1 hat vier Werkzeugkoepfe, dargestellt wird ein Doppelkopf. Trennwaende sind nur Darstellung.
- Nicht verifiziert: Massen von A2L/H2S/H2C/X2D, Aussehen von S7, S3, UM3, P1P und H2C. Der PNG-Export wurde nur in Chromium getestet.
- Die Raum-Objekte brauchen den zweiten MQTT-Broker (sonst "–"). Schalter sind *Fire-and-forget*: ohne Statusquelle kennt die Anzeige nur den zuletzt im Browser geschalteten Zustand.
  Graphen entstehen im Browser (alle 3 s, max. 90 Punkte) und gehen beim Neuladen verloren.

## 8. Einstellungen & Betrieb

- **Programm-Update:** prueft das GitHub-Repo des Projekts (Branch `main`) auf eine neuere Version und installiert nach Rueckfrage; `config.json` und alle Daten bleiben unberuehrt.
  *Quellcode:* `app.py`, `ftps_upload_helper.py` und der Ordner `drucker_dashboard/` werden geladen und geprueft, die vorige Version bleibt als `*.bak` erhalten. *exe/Binary:* das Release-Zip wird geladen, die laufende Datei zu `*.old` umbenannt und ersetzt
  (`ffmpeg` und PreFormServer bleiben). Ist das Release noch nicht gebaut, spaeter erneut versuchen.
- **Speicherort der Druckdateien:** legt fest, wo `print_history/`, `print_queue/`, `farmbot_queue/` und `standard_parts/` liegen (Standard: Programmordner).
  Ordner per **Durchsuchen...** waehlen (zeigt die Ordner des Rechners, auf dem das Dashboard laeuft) oder Pfad tippen (auch Netzlaufwerke/UNC). Mit Haken **"Vorhandene Dateien verschieben"** (Standard an) wird zuerst kopiert,
  kurz gesperrt, nachgezogen, geprueft und erst dann am alten Ort geloescht; bei Fehlern oder Platzmangel bleibt alles unveraendert. **Standard** setzt den Ordner zurueck.
  `config.json`, Materiallager und DruckerFarm bleiben im Programmordner. Ist der Ordner spaeter nicht erreichbar, nutzt das Dashboard vorlaeufig den Programmordner (Warnung im Log, nichts wird geloescht). Gespeichert in `config.json` unter `storage_dir`.
- **Sicherung** (ganz unten): laedt `config.json`, Lager, Wartung, Farm-Layout, Fotos, Verlauf, Warteschlangen und Standardteile als Zip herunter, auch von einem eigenen Speicherort. **Sicherung einspielen** ersetzt alle Einstellungen und Daten durch den Stand der Datei und startet neu; Port und Speicherort dieses Geraets bleiben. Der Stand davor liegt im Ordner `vor_wiederherstellung` (bei eigenem Speicherort liegen die Druckdateien im gleichnamigen Ordner dort) und wird beim naechsten Einspielen ersetzt. **Das Zip enthaelt alle Zugangsdaten**, und das Dashboard hat keinen Login: jeder mit Zugriff auf die Seite kann es herunterladen.
- **Dienst neu starten**: startet das Dashboard nach Rueckfrage neu; die Seite wartet und laedt sich selbst neu. Laufende Uploads und Kamerastreams werden kurz unterbrochen.
- **Log** (unten): letzte 2000 Zeilen, alle 2 s aktualisiert; *Kopieren*, *Leeren*, *Automatisch scrollen*.
- **App-Symbol:** als Web-App auf iPad/iPhone gespeichert (Safari → Teilen → *Zum Home-Bildschirm*) erscheint ein 3D-Drucker-Symbol im Vollbild; auch Favicon und Android/Chrome. Alte Verknuepfungen loeschen und neu anlegen.

![Einstellungen: Speicherort der Druckdateien](settings_storage.png)

## 9. Build & Release

`.github/workflows/build-exe.yml` baut bei **jedem Push** auf `main` Windows- und macOS-arm64-Zips (`DruckerDashboard-v<Version>-windows.zip` / `-macos-arm64.zip`, macOS als `DruckerDashboard.app`, jeweils mit `DruckerDashboard`, `FtpsUploadHelper`,
`ffmpeg`, `PreFormServer`) und veroeffentlicht sie als **GitHub Release** (Name = `APP_VERSION`). Der Mac-Build laeuft auf `macos-15`.

```bash
git init && git add . && git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main
```
Danach unter **Actions** 2–4 Min warten, die Zips liegen unter **Releases**. Kein Tag, kein Secret noetig. Bei `403 Resource not accessible by integration`: Settings → Actions → General → Workflow permissions → "Read and write permissions".

- **PreFormServer:** wird bei jedem Build in der aktuellsten Version von <https://formlabs.com/support/Formlabs-API-downloads-and-release-notes/> geladen (Stand 01.01.2027: 3.66.1; feste Links dienen nur als Rueckfall)
  und neben die Dashboard-exe gelegt (Windows im Unterordner `PreFormServer`); das Dashboard startet ihn automatisch, sobald ein Formlabs-Drucker eingerichtet ist. Formlabs nennt keine Weitergabebedingungen – die Verantwortung fuers Weitergeben liegt beim Repo-Inhaber.
  Ein Dashboard-Update ersetzt ihn nicht; fuer eine neuere Version das Release-Zip neu laden.
- **FFmpeg:** wird automatisch geladen (Windows: GyanD-Build, macOS: Apple-Silicon-Build von <https://ffmpeg.martin-riedl.de>). Fehlt FFmpeg oder der PreFormServer, bricht der Build dieser Plattform ab, statt ein unvollstaendiges Zip zu veroeffentlichen.
- **Versionierung:** `APP_VERSION` steht in `app.py`, `drucker_dashboard/version.py` und `pyproject.toml` (ein Test prueft, dass sie gleich sind): PATCH = Bugfix, MINOR = Feature, MAJOR = Breaking Change.

## Sicherheitshinweise (seit v3.3.2)

- Das Dashboard hat **keinen Login** und ist fuer das **vertrauenswuerdige Heimnetz** gedacht: nie per Port-Weiterleitung ins Internet stellen; Zugriff sonst ueber VPN oder einen vorgeschalteten Proxy mit Anmeldung.
- Schreibende Aufrufe (POST/PUT/DELETE) mit fremdem `Origin` werden abgelehnt (Schutz vor Cross-Site-Anfragen aus dem Browser). Abschalten nur bei Bedarf: Umgebungsvariable `MK6_ALLOW_CROSS_ORIGIN=1`.
- Zugangsdaten (Access Code, API-Keys, Kamera-Passwoerter) stehen in `config.json` (Klartext, Dateirechte 600 wo moeglich) und werden von der Oberflaeche nie zurueckgegeben.
- Verbindungen zu Druckern nutzen deren selbstsignierte Zertifikate (keine Pruefung moeglich); das gilt nur im eigenen LAN.

### Entwickeln und testen

```bash
pip install -r requirements.txt pytest ruff
ruff check . && ruff format --check .
pytest            # laeuft mit nachgebauten Druckern, ohne Hardware
```

## 10. Fehlersuche & Grenzen

- Bambu-Kamera und Drag-&-Drop-Druck nutzen von der Community reverse-engineerte, inoffizielle Protokolle – ein Firmware-Update kann das aendern. Bambu-MQTT laeuft nur lokal (TLS, kein Cloud-Account).
- `FtpsUploadHelper` und `ffmpeg` muessen neben `DruckerDashboard` liegen (sonst langsamerer Fallback bzw. keine X1/P1/P2/H2/X2-Kamera).
- **Kamera ohne Bild:** im Log nach `[MK6-FFMPEG]` suchen. Erscheint nicht einmal "FFmpeg-Prozess gestartet", blockiert vermutlich ein Virenscanner die frisch geladene `ffmpeg.exe`.
- **Status-Punkt eines Bambu-Druckers dauerhaft rot:** zeigt nur die MQTT-Verbindung des Dashboards (unabhaengig von der Kamera); Temperaturen bleiben als "zuletzt bekannt" stehen.
  Diagnose ueber `[MK6-MQTT]`: `rc=0` = verbunden; "not authorised" = falscher Access Code/Seriennummer; "Verbindungsfehler" = Netzwerk/Firewall (Port `8883`); "unerwartet getrennt (rc=7)" = Socket geschlossen.
  Bei der A1/A1 mini wird das Abo des eigenen "request"-Topics bewusst nicht gesetzt (fuehrte sonst zum Verbindungsabbruch).
- **Kammertemperatur** ab 60 °C: Bambu meldet Ist und Soll in einem 32-Bit-Wert; das Dashboard dekodiert ihn (nicht an jeder Hardware verifiziert).
- **Formlabs:** braucht den PreFormServer (oder Cloud); fuer Form Studio 1 und Wash+Cure ist die Netzwerkanbindung von Formlabs nicht dokumentiert und ungeprueft. **Creality** braucht Moonraker.
- **Typpruefung beim Upload** warnt nur bei Bambu-Druckern und nur, wenn sich die Zielfamilie erkennen laesst.
