# Drucker Dashboard (MK6)

Lokales Web-Dashboard fuer 3D-/Resin-Drucker im eigenen Netzwerk. Ein
Python-Skript (`app.py`), keine Cloud, kein Account. Aktueller Stand:
**v2.34.2**.

| Druckertyp | Anbindung | Kamera | Druck per Drag & Drop |
|---|---|:-:|:-:|
| **Bambu Lab** (X1/A1/H2/P1/P2/X2) | MQTT/TLS | ✅ | ✅ (`.gcode.3mf`, mit Material-Dialog) |
| **Ultimaker** (UM3, S-Serie, Factor 4) | REST-API | ✅ | ✅ (`.gcode`, nach Kopplung) |
| **OctoPrint** | REST-API | ✅ | – |
| **Creality** (K1/K1C/K1 Max/K1 SE, Klipper) | Moonraker | ✅ | – |
| **Formlabs** (Drucker/Wash L/Cure L) | Local API | – | – |

![Dashboard-Beispielansicht (generiert mit Demo-Daten)](Bilder.png)

*Beispielansicht mit erfundenen Demo-Daten - alle Namen/Werte sind Beispiele.*

> Architektur, Codestellen und die vollstaendige Entwicklungshistorie
> stehen in `UEBERGABE.md`. Diese README beschreibt nur den aktuellen Stand.

### Drei Reiter im Ueberblick

| Reiter | Wofuer | Kapitel |
|---|---|---|
| **Drucker** | Karten aller Drucker: Status, Temperaturen, AMS, Kamera, Druck per Drag & Drop, Verlauf, Warteschlangen, FarmBot, eigene MQTT-Sensoren | 2-8 |
| **Materiallager** | Filament-Bestand, Vergleich, Nachbestellung, Offline-Datenbank (Bambu Lab + UltiMaker), Anzeige der gerade eingelegten Rollen | 11 |
| **DruckerFarm** | Gezeichnete Werkstatt mit Regalen, Druckern und AMS in Echtzeit-Status, frei baubar, mit Abluft/Sensor-Anzeigen/Kameras per MQTT, als PNG/SVG exportierbar | 12 |

## Inhalt

**Einrichtung:** [1 Installation & Start](#1-installation--start) ·
[2 Drucker hinzufuegen](#2-drucker-hinzufuegen--bearbeiten) ·
[3 Oberflaeche](#3-oberflaeche-modi-raeume-kameras-sprache)

**Drucker-Reiter:** [4 Druck per Drag & Drop](#4-bambu-lab-druck-per-drag--drop) ·
[5 Verlauf, Warteschlangen, FarmBot](#5-verlauf-warteschlangen--farmbot) ·
[6 Anzeigen der Karte](#6-anzeigen-auf-der-drucker-karte) ·
[7 MQTT-Sensoren/Schalter](#7-eigene-mqtt-sensorenschalter) · [7a Kleine Bildschirme](#7a-bedienung-auf-kleinen-bildschirmen)

**Betrieb:** [8 Einstellungen](#8-einstellungen-update-speicherort-log-neustart-app-symbol) ·
[9 Build & Release](#9-build--release-github-actions) ·
[10 Fehlersuche & Grenzen](#10-fehlersuche--grenzen)

**Weitere Reiter:** [11 Materiallager](#11-materiallager) ·
[12 DruckerFarm](#12-druckerfarm-virtuelle-werkstatt)

---

## 1. Installation & Start

**Fertige Programme:** unter *Releases* im GitHub-Repo gibt es je ein Zip
fuer Windows und macOS (Apple Silicon) mit `DruckerDashboard(.exe)`,
`FtpsUploadHelper(.exe)` und `ffmpeg(.exe)` - **alle drei im selben Ordner
halten**. Starten, dann im Browser `http://<IP-des-PCs>:8000` oeffnen.
Die `config.json` entsteht beim ersten Start automatisch.

macOS-Binaries sind unsigniert: Finder → Rechtsklick → "Oeffnen" →
"Trotzdem oeffnen", oder `xattr -dr com.apple.quarantine <Datei>`.

**Aus dem Quellcode** (Python 3.9 oder neuer):
```bash
python -m venv venv && venv\Scripts\activate   # Windows
pip install -r requirements.txt                # flask, paho-mqtt (1.6.1!), pyinstaller
python app.py                                  # -> http://<IP-des-PCs>:8000
```
Fuer die Kamera der X1/P1/P2/H2/X2-Serie und externe RTSP-Kameras wird
**FFmpeg** benoetigt (im Release-Zip enthalten; im Quellcode-Betrieb genuegt
eine ueber `PATH` erreichbare Installation). Eine vollstaendige Anleitung
fuer Linux/OpenWrt (Autostart, FFmpeg fuer musl) steht in `LINUX-INSTALL.md`.
Fuer Zugriff aus dem ganzen LAN ggf. Port `8000` in der Firewall freigeben.

**Eigene exe bauen** (optional, sonst siehe Abschnitt 9):
```bash
pyinstaller --onefile --name DruckerDashboard --console app.py
pyinstaller --onefile --name FtpsUploadHelper --console ftps_upload_helper.py
```

## 2. Drucker hinzufuegen & bearbeiten

Einstellungen → "Drucker verwalten".

| Typ | Benoetigte Angaben | Voraussetzung |
|---|---|---|
| **Bambu Lab** | Name, IP, Access Code, Seriennummer, Druckerfamilie | LAN-Modus + **Developer Mode** (lokal am Drucker, pro Geraet; im reinen LAN-Modus ist die Verbindung zur Bambu-Handy-App gekappt). H2-Serie/P2S: **USB-Stick muss stecken** (sonst `553 Could not create file`); X1/P1/A1 brauchen eine microSD. |
| **Ultimaker** | Name, IP | Einmalige Kopplung: "Jetzt koppeln", am Drucker-Display bestaetigen. |
| **OctoPrint** | IP, API-Key, optional Port/HTTPS/Webcam-URL | - |
| **Creality** (K1-Serie, Klipper) | IP, Moonraker-Port (7125), optional API-Key/Webcam-URL | Moonraker muss installiert sein (z. B. per [Creality-Helper-Script](https://github.com/Guilouz/Creality-Helper-Script-Wiki)). "Creality OS" ohne Klipper wird nicht unterstuetzt. |
| **Formlabs** (Drucker/Wash L/Cure L) | Name, IP | Laufender **PreFormServer** (`PreFormServer.exe --port 44388`) im selben Netz. Form Wash/Cure ohne "L" haben keine Netzwerkfunktion. |

**Bearbeiten:** in der Liste jedes Druckers *Bearbeiten* - Formular mit den
aktuellen Werten (Typ nicht aenderbar). Access Code/API-Key werden nicht
angezeigt: **leer lassen = unveraendert**. Danach verbindet sich der Drucker neu.

**Bambu-Druckerfamilie** (X1, A1, H2, P1, P2, X2) bestimmt das FTPS-/
Druckstart-Profil sowie das Kamera-Protokoll:
- **A1-Serie:** Kamera ohne weitere Einstellung (MJPEG, Port 6000).
- **X1/P1/P2/H2/X2:** am Drucker zusaetzlich **"LAN Only Liveview"**
  aktivieren (je nach Firmware auch "LAN Mode Liveview") und FFmpeg
  bereitstellen. Fehlt eines davon, zeigt das Kamera-Fenster einen Hinweis.

## 3. Oberflaeche: Modi, Raeume, Kameras, Sprache

**Zwei Modi** (Schaltflaeche oben rechts):
- **Bedien-Modus** (Standard): Drucker, Kameras, Verlauf, Warteschlange und
  alle Druckfunktionen. Kartenlayout **1/2/3/4 Spalten** (pro Browser
  gemerkt, bei schmalem Fenster automatisch reduziert).
- **Einstellungen-Modus:** Drucker, Raeume, Kameras, MQTT-Geraete,
  FarmBot, globale Warteschlange, Verlaufslimit, Sprache, Update und Log.
  Der *Speichern*-Knopf sitzt in der Kopfzeile.

**Raeume:** rein organisatorische Gruppen. Drucker, externe Kameras und
eigenstaendige MQTT-Kacheln werden (sobald ein Raum existiert) nach Raum
gruppiert; Nicht-zugewiesene stehen unter "Ohne Raum". Ein geloeschter Raum
loescht nichts. Reihenfolge von Druckern und Raeumen per ▲/▼ aenderbar.

**Externe RTSP-Kameras:** beliebige zusaetzliche `rtsp://`/`rtsps://`-Kameras
(Name, URL, optional Raum, Benutzername/Passwort als eigene Felder -
Sonderzeichen im Passwort werden automatisch kodiert). Benoetigt FFmpeg.

**Sprache:** Deutsch, Englisch, Franzoesisch, Spanisch, Chinesisch,
Japanisch, Tuerkisch (Einstellungen → "Sprache", wirkt sofort, gilt fuer alle
Geraete). Beim allerersten Start erscheint die Auswahl als erstes Fenster.
Meldungen, die der Server selbst erzeugt (z. B. Verbindungsfehler), bleiben
immer deutsch.

## 4. Bambu Lab: Druck per Drag & Drop

Fertig gesclicte **`.gcode.3mf`**-Datei (Bambu Studio/OrcaSlicer) auf die
Drucker-Karte ziehen. Voraussetzung: Developer Mode (siehe Abschnitt 2).

**Der Dialog "Druck zuweisen"** hat einen festen Kopf (Dateiname), einen
scrollbaren Mittelteil und einen festen Fuss mit den Knoepfen:
- **Material:** je auf Plate 1 benoetigtem Filament eine Karte mit
  gewuenschter Farbe/Sorte. Darunter alle AMS-Faecher als antippbare Kacheln
  (Farbpunkt, Sorte, Farbname, Restmenge), bei mehreren AMS-Einheiten
  (inkl. AMS HT) nach Einheit gruppiert, plus **"Extern"** (externe Spule).
  **Leere Faecher** werden als "Leer" markiert und sind nicht waehlbar.
- **Vorschlag:** aus Farbe und Typ der Datei vorgewaehlt und mit
  "Vorschlag" markiert; oben rechts in der Karte steht die aktuelle Wahl.
  Es wird nie geraten: Verbundwerkstoffe (z. B. `PLA-CF`) werden nicht mit
  der Grundvariante verwechselt; ohne Treffer ist "Extern" vorgewaehlt.
- **Farbnamen** werden aus Farbton/Saettigung/Helligkeit gebildet (Braun,
  Hellbraun, Dunkelbraun, Beige, Rosa, ...). Meldet das AMS die genaue Sorte
  (z. B. "PLA Matte"), wird sie angezeigt.
- **Optionen fuer diesen Druck:** Zeitraffer (Standard aus),
  Bettnivelierung (an), Fluss-Kalibrierung (an) und - nur bei Druckern mit
  mehreren Duesen (H2D, H2D Pro, H2C, X2D) - **Duesenversatz-Kalibrierung**
  (an; abwaehlen = ueberspringen). Wer nichts aendert, bekommt das
  Standardverhalten.

**Ablauf:** Upload per FTPS (Port 990), danach MQTT-Kommando
`project_file`. Schlaegt der Upload fehl, bleiben Datei und Zuordnung
erhalten - einfach erneut klicken. Waehrend des Uploads pausiert Status/
Kamera/AMS kurz (MQTT wird bewusst getrennt und neu verbunden). Nicht
bestaetigte Auftraege werden nach 20 Minuten aufgeraeumt.

**Zeitraffer:** das Feld im Druckstart-Befehl ist nur ein Hinweis; ob der
Drucker aufnimmt, steuert eine getrennte, persistente Kamera-Einstellung.
Das Dashboard setzt sie vor jedem Start passend zur Checkbox.

**Externe Spule:** wird als `ams_id 255 / slot_id 0` gesendet (ungenutzt
`255/255`), `use_ams` aus - bei H2 immer, bei X1/A1/P1/P2 nur wenn ein
benutztes Filament extern liegt.

**Druck abbrechen:** *Abbrechen*-Knopf neben dem Fortschrittsbalken (mit
Rueckfrage) fuer Bambu Lab, Ultimaker, OctoPrint und Creality. Nicht fuer
Formlabs (keine Fernabbruch-Schnittstelle).

> Nicht an echter Hardware verifiziert: die Wirkung von
> `nozzle_offset_cali` auf jeder Firmware, der linke externe Halter
> (vermutlich `ams_id 254`) bei Zwei-Duesen-Geraeten. Die Erkennung
> "mehrere Duesen" klappt erst, wenn der Drucker seine Duesendaten gemeldet
> hat. Details und Quellen: `UEBERGABE.md`.

## 5. Verlauf, Warteschlangen & FarmBot

**Verlauf** (Uhr-Symbol je Karte): jeder gesendete Auftrag mit Zeitstempel,
Vorschaubild (Bambu) und geschaetzter Druckzeit. Aktionen: *Erneut drucken*,
*In Warteschlange*, *Zuweisen* (an anderen Drucker gleichen Typs/Familie),
*Loeschen*. Limit pro Drucker: `history_max_jobs` (Standard 30; leer/`0`/
`null`/`"unendlich"` = unbegrenzt) - auch in den Einstellungen aenderbar.

**Warteschlange** (Listen-Symbol, Bambu/Ultimaker): beschaeftigte oder
**offline** Drucker nehmen zugewiesene Dateien automatisch in die
Warteschlange (Toast nennt den Grund). Aeltester Auftrag oben, ▲/▼ sortiert
um, *Datei hinzufuegen* (auch per Drag & Drop), *Druckraum leer - naechsten
senden* startet den obersten Auftrag, sobald der Drucker fertig ist.

**Globale Warteschlange** (Einstellungen): alle Drucker teilen sich eine
Warteschlange; der naechste freie Drucker uebernimmt den aeltesten Auftrag.
Nur waehlbar bei mindestens 2 Druckern desselben Typs (bei Bambu: derselben
Familie), sonst ausgegraut mit Hinweis. Beim Ein-/Ausschalten (auch
automatisch, wenn die Voraussetzung wegfaellt) werden Eintraege
zusammengefuehrt bzw. in die Warteschlange des ersten Druckers
uebernommen - nichts geht verloren.

**FarmBot** (Einstellungen → "FarmBot"): eigene Warteschlange, die sich bei
Bedarf selbst einen freien, passenden Drucker sucht (nur Bambu Lab/
Ultimaker). Mehrere FarmBots moeglich.
- *Einrichten:* Namenszusatz, Hersteller + Familie, Arbeitstag (von/bis),
  maximale Wartezeit in Tagen.
- *Bedienung:* Datei per Drag & Drop in das FarmBot-Feld ziehen; "Warteschlange"
  zeigt die Reihenfolge.
- *Reihenfolge:* automatisch nach jedem Hinzufuegen - ueberfaellige Auftraege
  (max. Wartezeit) zuerst, dann kuerzeste Druckzeit zuerst; ohne erkennbare
  Druckzeit ans Ende. Handsortierung per ▲/▼ gilt bis zum naechsten
  hinzugefuegten Auftrag. Der Arbeitstag begrenzt nur das *Starten* neuer
  Auftraege.
- *"Naechsten Druck starten":* sucht einen freien Drucker (mit Lastverteilung).
  Hat er zuvor etwas gedruckt, erscheint sein Kamerabild mit "Druckraum frei"
  bzw. "Anderer Drucker". Danach der gewohnte Material-Dialog. Der Druck
  erscheint auch im Verlauf des Druckers.
- FarmBot ist unabhaengig von der direkten Zuweisung an einzelne Drucker.

## 6. Anzeigen auf der Drucker-Karte

- **Temperaturen:** Duese/Bett/Kammer mit Ist- und Soll-Wert ("215 / 220°C")
  und kleinem Verlaufsdiagramm (nur im Browser, geht beim Neuladen
  verloren). Kammer: bei A1 nicht verfuegbar (kein Sensor).
- **AMS:** Faecher je Einheit gruppiert (AMS 0/1/HT ...). Je Einheit
  Feuchte (AMS 2 Pro: Prozentwert; aeltere AMS: Stufe 1-5; A1/AMS Lite: keine)
  und - nur wenn der Drucker sie meldet - Temperatur, nebeneinander und bei
  engem Platz gestaucht statt scrollend.
- **Aktives Fach:** das gerade in den Druckkopf geladene Fach traegt einen
  ▶-Pfeil direkt hinter dem Farbquadrat; bei externer Spule steht ein Hinweis
  unter der AMS-Anzeige. Bei Mehrduesen-Druckern werden zusaetzlich
  Pro-Duesen-Felder ausgewertet (nicht an eigener Hardware verifiziert).
- **Geschaetzte Druckzeit** (Verlauf/Warteschlange): aus der Datei gelesen
  (Bambu `slice_info.config`, Ultimaker `;TIME:`); ohne Wert, wenn nichts
  extrahierbar ist.
- **Druckbild** neben dem Fortschrittsbalken: Vorschau des zuletzt
  gesendeten Auftrags.

## 7. Eigene MQTT-Sensoren/Schalter

Einstellungen → "MQTT-Geraete": ueber einen zweiten, von den Druckern
unabhaengigen Broker (z. B. Home Assistant/Mosquitto) lassen sich Sensoren
(Anzeige) und Schalter (Ein/Aus) einbinden.

1. Broker-Adresse/Port/Zugangsdaten eintragen und speichern (Verbindung sofort).
2. *+ Sensor/Schalter hinzufuegen*: Drucker oder **"Kein Drucker
   (eigenstaendig)"**, Art, Topic + Einheit bzw. Befehls-Topic + Payloads.
   Im Dialog erscheinen die zuletzt empfangenen Topics zum Uebernehmen per Klick.
3. **Anzeigebereich** eines Sensors: "Generisch" (Bereich "Sensoren &
   Schalter"), "Temperatur" oder "Luftfeuchtigkeit" (in der Temperaturen-
   Zeile der Karte). Jeder Sensor zeigt eine Sparkline. Eigenstaendige
   Eintraege erscheinen als eigene Kachel und koennen einem Raum
   zugewiesen werden.

Alternativ per Hand in `config.json` (Beispiel: `config.example.json`, Felder
`extras_mqtt` global und `extras` je Drucker).

## 7a. Bedienung auf kleinen Bildschirmen

**Kleine Bildschirme** (seit v2.33.0): Bei Fensterbreiten bis 760 px (z. B. ein 5"-Display hochkant mit ca. 360-480 px) schaltet die
Oberflaeche automatisch auf eine kompakte Ansicht: zweizeilige Kopfzeile (Titel und Einstellungen oben, die drei Reiter ueber die
volle Breite darunter), eine Karte pro Zeile, weniger Randabstand und groessere Bedienflaechen. Der Layout-Umschalter 1-4 entfaellt
dort (es gibt ohnehin nur eine Spalte). **Alle Dialoge** (AMS-Zuordnung/Zuweisen, Auftrag zuweisen, Verlauf, Warteschlange, Drucker
anlegen, MQTT, FarmBot, Ordner waehlen) passen sich der Bildschirmbreite an, scrollen bei Bedarf innen und haben den Fuss mit den
Knoepfen immer im Bild. Die Listen in den Einstellungen brechen um. Es gibt kein seitliches Scrollen mehr. Die Kamera-Vollansicht
bleibt unveraendert.

![Drucker-Reiter auf einem schmalen Display](docs/mobile_printers.png)
![AMS-Zuordnung auf einem schmalen Display](docs/mobile_ams.png)

## 8. Einstellungen: Update, Speicherort, Log, Neustart, App-Symbol

**Programm-Update** (Einstellungen): prueft das GitHub-Repo
(`Scorch1262/BambuLab-MQTT-Dashboard-MK6`, Branch `main`) auf eine neuere
Version, hebt sich bei einem Fund hervor und installiert nach Rueckfrage;
danach Neustart und Neuladen der Seite, `config.json` bleibt unberuehrt.
- *Quellcode-Betrieb:* `app.py` (+ `ftps_upload_helper.py`) werden geladen,
  auf Syntax geprueft, die alte Datei als `.bak` gesichert, atomar ersetzt.
- *Windows-EXE/macOS-Binary:* das Release-Zip wird geladen, die laufende
  Datei zu `*.old` umbenannt und ersetzt (`ffmpeg` bleibt), `.old` wird beim
  naechsten Start geloescht. Ist das Release noch nicht gebaut, meldet der
  Button das - spaeter erneut versuchen. Der Download ist gross.

**Speicherort der Druckdateien** (seit v2.32.0, Einstellungen): Legt fest, wo die gesendeten Druckdateien liegen - Druckverlauf
(`print_history/`), Drucker-Warteschlangen (`print_queue/`) und FarmBot-Warteschlangen (`farmbot_queue/`). Standard ist der
Programmordner. Ablauf:
1. Ordner ueber **Durchsuchen...** waehlen (Ordner-Dialog mit Laufwerken/Wurzel, Pfadfeld, "Neuer Ordner") oder den Pfad eintippen.
   Der Dialog zeigt die Ordner des Rechners, auf dem das Dashboard laeuft (bei Betrieb auf einem Server also dessen Ordner,
   nicht die des Browser-PCs); Netzlaufwerke/UNC-Pfade koennen eingetippt werden.
2. Haken **"Vorhandene Dateien an den neuen Ort verschieben"** (Standard: an): Die Dateien werden zuerst kopiert, waehrend das Dashboard
   normal weiterlaeuft (Fortschrittsbalken), dann kurz gesperrt, nachgezogen, geprueft (Dateigroesse) und erst danach am alten
   Ort geloescht. Schlaegt etwas fehl oder fehlt Speicherplatz, bleibt alles unveraendert am alten Ort. Liegen am Ziel schon
   Verlauf-/Warteschlangen-Eintraege, werden die `index.json` zusammengefuehrt. Ohne Haken wird nur umgeschaltet; die alten
   Dateien bleiben liegen und sind dann nicht mehr sichtbar.
3. **Standard** setzt den Ordner neben dem Programm zurueck (mit Verschieben holt man die Dateien zurueck).
`config.json`, Materiallager und DruckerFarm bleiben immer im Programmordner. Ist der gewaehlte Ordner spaeter nicht erreichbar
(z. B. getrenntes Netzlaufwerk), meldet das Log eine Warnung und das Dashboard nutzt vorlaeufig den Programmordner - es werden
keine Daten verschoben oder geloescht. Gespeichert wird der Pfad in `config.json` unter `storage_dir` (leer = Standard).

![Einstellungen: Speicherort der Druckdateien](docs/settings_storage.png)

**Dienst neu starten** (seit v2.31.0, ab v2.32.0 ganz unten in den Einstellungen): Der Knopf startet das Dashboard neu - z. B. nach Aenderungen an der
`config.json` oder wenn eine Verbindung haengt. Nach einer Rueckfrage startet der Prozess neu, die Seite wartet, bis der Server
wieder antwortet (erkannt an einer neuen Prozess-Kennung), und laedt sich dann selbst neu. Laufende Uploads und Kamerastreams
werden kurz unterbrochen. Es ist derselbe Mechanismus wie nach einem Programm-Update (Quellcode und EXE/Binary; bei Betrieb als
Systemdienst bleibt der Prozess dieselbe PID).

![Einstellungen: Dienst neu starten](docs/settings_restart.png)

**Log** (unten in den Einstellungen, ueber "Dienst neu starten"): Konsolenausgabe der letzten 2000
Zeilen (nur im Arbeitsspeicher), aktualisiert alle 2 s. *Kopieren* (fuer
Fehlermeldungen), *Leeren*, *Automatisch scrollen*.

**App-Symbol:** als Web-App auf dem iPad/iPhone gespeichert (Safari →
Teilen → *Zum Home-Bildschirm*) erscheint ein 3D-Drucker-Symbol, Name
"Drucker", Vollbild ohne Safari-Leisten; auch Favicon und Android/Chrome
("App installieren"). Eine frueher gespeicherte Verknuepfung loeschen und neu
anlegen - iOS aktualisiert das Symbol nicht.

## 9. Build & Release (GitHub Actions)

`.github/workflows/build-exe.yml` baut bei **jedem Push** auf `main`
Windows- und macOS-arm64-Zips (`DruckerDashboard-v<Version>-windows.zip` /
`-macos-arm64.zip`, je `DruckerDashboard` + `FtpsUploadHelper` + `ffmpeg`)
und veroeffentlicht sie als **GitHub Release** (Name = `APP_VERSION`).
Der Mac-Build laeuft auf `macos-15` (arm64); `macos-14` wurde von GitHub am
02.11.2026 abgeschaltet.

```bash
git init && git add . && git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main
```
Danach Tab **Actions** abwarten (2-4 Min), fertige Zips unter **Releases**.
Kein manueller Tag, kein zusaetzliches Secret. Bei `403 Resource not
accessible by integration`: Settings → Actions → General → Workflow
permissions → "Read and write permissions".

**FFmpeg** wird vom Workflow automatisch geladen und eingepackt. Fuer macOS
gibt es keine native arm64-Variante; es wird die Intel-Version mitgeliefert,
die unter **Rosetta 2** laeuft (macOS bietet die Installation bei Bedarf an).
Ist die Download-Quelle beim Build nicht erreichbar, wird das macOS-Zip
ohne FFmpeg veroeffentlicht (Warnung im Workflow-Log); dann funktioniert nur
die X1/P1/P2/H2/X2-Kamera nicht.

**Versionierung:** `APP_VERSION` in `app.py` (`MAJOR.MINOR.PATCH`) ist die
einzige Quelle der Wahrheit: PATCH = Bugfix, MINOR = Feature,
MAJOR = Breaking Change.

## 10. Fehlersuche & Grenzen

- Bambu-Kamera und Drag-&-Drop-Druck nutzen von der Community
  reverse-engineerte, inoffizielle Protokolle - ein Firmware-Update kann das
  aendern. Bambu-MQTT laeuft ausschliesslich lokal (TLS, kein Cloud-Account).
- `FtpsUploadHelper` und `ffmpeg` muessen neben `DruckerDashboard` liegen
  (sonst langsamerer Fallback bzw. keine X1/P1/P2/H2/X2-Kamera).
- **Kamera bleibt ohne Bild:** in der Konsole (oder im Log der Einstellungen)
  nach `[MK6-FFMPEG]` suchen. Erscheint nicht einmal "FFmpeg-Prozess
  gestartet", blockiert vermutlich ein Virenscanner die frisch geladene
  `ffmpeg.exe` - Schutzverlauf pruefen und `ffmpeg -version` testweise im
  selben Ordner starten.
- **Status-Punkt eines Bambu-Druckers dauerhaft rot:** der Punkt zeigt nur, ob
  die MQTT-Verbindung des Dashboards steht (unabhaengig von der Kamera).
  Temperaturwerte bleiben bei getrennter Verbindung als "zuletzt bekannt"
  stehen. Diagnose ueber `[MK6-MQTT]`: `rc=0` = verbunden; "not authorised" =
  falscher Access Code/Seriennummer; "Verbindungsfehler" = Netzwerk/Firewall
  (Port `8883`); "unerwartet getrennt (rc=7)" = Socket geschlossen. Bei der
  A1/A1 mini wird das diagnostische Abo des eigenen "request"-Topics bewusst
  nicht gesetzt (fuehrte sonst zum sofortigen Verbindungsabbruch).
- **AMS HT** wird wie jedes andere Fach behandelt (eigene Geraete-ID 128,
  nur 1 Fach) - die Fach-Numerierung wurde gegen einen echten Bambu-Studio-
  Befehl verifiziert.
- Formlabs braucht PreFormServer, Creality braucht Moonraker (Hersteller-
  Einschraenkungen).
- Fehlermeldungen des Servers sind immer deutsch (siehe Abschnitt 3).

Fuer Architektur-Details, Codestellen und die vollstaendige
Entwicklungshistorie (inkl. MK5) siehe `UEBERGABE.md`.

---

## 11. Materiallager

Der Reiter **Materiallager** (Kopfzeile, mittig neben *Drucker* und *DruckerFarm*) verwaltet das Filament.
Er ist auch aus dem Einstellungen-Modus erreichbar. Der Bestand liegt in `material_stock.json` neben der
`config.json` (Schnittstellen: `GET /api/materials/db`, `GET`/`PUT /api/materials/stock`).

### 11.1 Ansichten

| Ansicht | Inhalt |
|---|---|
| **Mein Bestand** | Rollen nach Materialtyp gruppiert, Abschnitte **1,75 mm** und **2,85 mm**; Favoriten (Stern) oben |
| **Vergleich** | Zwei Materialien als Tabelle, der bessere Wert ist gruen |
| **Nachbestellung** | Alle markierten Rollen mit Nummer und Bestand, "Liste kopieren" |
| **Bestand bearbeiten** | Datenbank (Suche, Typ- und Herstellerfilter, "In Bestand", "Eigenes Material anlegen"); "Fertig" kehrt zurueck |
| **Export** | "JSON (komplett)": Bestand, Favoriten, Fotos, eigene Materialien. "CSV": Tabelle fuer Excel (Semikolon, UTF-8). Einen Import gibt es bisher nicht. |

### 11.2 Mein Bestand

![Materiallager: Bestandskacheln mit Markierung fuer eingelegte Rollen](docs/material_loaded.png)

*Die orange Markierung oben links an einer Kachel zeigt, wie viele Rollen dieser Farbe gerade in einem Drucker stecken.*

**Kompaktes Layout (seit v2.29.0):** Materialtypen mit wenigen Farben (bis 5) stehen **nebeneinander in einer Zeile**, statt
jeweils eine ganze Zeile zu belegen; Typen mit vielen Farben behalten die volle Breite. **Alle Karten einer Zeile sind gleich hoch und ihre Kacheln beginnen auf einer Linie** (seit v2.30.0, Kopfzeilen seit v2.31.1 angeglichen, auch wenn eine Kopfzeile umbricht), die Zeile "Parameter" steht jeweils unten. Klappt man die **Parameter** einer
schmalen Karte auf, nimmt sie voruebergehend die ganze Zeile ein.

![Mein Bestand: Typen mit wenigen Farben stehen nebeneinander](docs/material_compact.png)

- Pro Farbe: Rollenzahl (direkt tippbar, auch **0** fuer aufgebrauchtes Material), Stern, Warenkorb
  (zur Nachbestellung markieren, auch fuer Farben ausserhalb des Bestands). Den frueheren Foto-Knopf gibt es seit v2.30.0 nicht mehr; bereits hinterlegte Fotos werden weiter angezeigt und lassen sich mit dem Knopf ⊘ entfernen.
- Die Zahl neben dem Typ ist die Anzahl der Farben *im Bestand*.
- Reihenfolge: ▲/▼ am Typ verschiebt den Typ, ◀/▶ an der Farbe die Farbe innerhalb des Typs (wird gespeichert).
- Standardmaessig zeigt eine Karte nur Farbrolle, Bezeichnung und Lagerbestand; die technischen **Parameter** sind eingeklappt.
- Zur Nachbestellung markierte Rollen werden im Bestand nicht hervorgehoben - sie stehen im Reiter "Nachbestellung".

### 11.3 Eingelegte Rollen (Markierung, seit v2.24.0 / Darstellung seit v2.28.0)

Das Dashboard liest alle 5 s die per MQTT gemeldeten AMS-Faecher der **verbundenen** Drucker (leere Faecher werden ignoriert)
und ordnet sie dem Katalog zu (Sorte + Farbe, Farbabstand-Toleranz).

- An der passenden Bestandskachel erscheint eine **kleine Markierung mit der Anzahl**; der Tooltip nennt Drucker, AMS, Fach und Restmenge.
- Eingelegte Rollen, die **nicht im Bestand** stehen, erscheinen nur als kurze Zeile oberhalb der Liste.
- Die Bestandsmengen werden dadurch **nie veraendert** - die Markierung ist reine Anzeige.

### 11.4 Datenbank

Offline, ohne Internet: **Bambu Lab** (46 Produktlinien, ca. 300 Farben, 1,75 mm) und **UltiMaker** (PLA, Tough PLA, ABS, CPE,
CPE+, PC, Nylon, PP, TPU 95A, PVA, Breakaway, PETG, PET CF, PPS CF; 2,85 mm).

- Je Linie: Schmelztemperatur, Glasuebergang, Vicat, HDT, Dichte, Zug-/Biegefestigkeit, Bruchdehnung, Biege-E-Modul,
  Schlagzaehigkeit, Druck-/Betttemperatur, Trocknen, Duese, Gehaeuse, Besonderheiten.
- Je Farbe: Vorschau, Name und **Bambu-Nummer** (Filament-Code · Variant-ID).
- **Hersteller (seit v2.34.0):** zusaetzlich **eSUN**, **Polymaker**, **SUNLU** und **PrimaCreator PrimaSelect** (je PLA-/PETG-/ABS-/TPU-Linien,
  1,75 mm, 29 Linien). Filter *Alle Hersteller* und Herstellermarke auf jeder Karte.
- **Temperaturstabilitaet des fertigen Teils (seit v2.34.0, ab v2.34.1 statt Duesentemperatur):** jede Karte zeigt ein Kennzeichen *Formstabil bis X °C*
  (Reihenfolge: HDT, sonst Vicat, sonst Tg, sonst Tm) und den Schmelzpunkt, aufgeklappt eine **Skala 0-300 °C** mit HDT, Vicat, Tg und Tm. Die Zeilen
  HDT, Vicat, Tg und Schmelztemperatur sind hervorgehoben. Amorphe Materialien (PETG, ABS, ASA, PC) haben keinen ausgepraegten Schmelzpunkt.
- **Erweichungstemperaturen (v2.34.2):** Fehlen HDT/Vicat im Datenblatt, wird ein **typischer Familienwert** ergaenzt (z. B. PLA HDT ~55, Vicat ~58 °C) und mit "~" bzw.
  "typisch fuer die Familie" gekennzeichnet; das Kennzeichen zeigt zusaetzlich *Vicat*. Echte Datenblattwerte haben Vorrang.
- **Creality und Recreus (seit v2.34.1):** Creality Hyper/CR/Ender PLA, CR-Silk, Hyper/CR-PETG, CR-ABS, HP-ASA, CR-TPU, CR-Nylon; Recreus Filaflex 60A/70A/82A/95A und Foamy.

![Temperaturskala im Materiallager](docs/material_temp.png)

- **Eigene Materialien:** "Eigenes Material anlegen" mit allen Eigenschaftsfeldern, **Filamentdurchmesser** (1,75 / 2,85 mm)
  und beliebig vielen Farben (Name, Farbwahl, optionale Nummer); bearbeiten, loeschen, vergleichen, in den Bestand uebernehmen.

### 11.5 Grenzen

- Vorschaubilder sind *generierte Spulen-Illustrationen* (Farbe + Oberflaechen-Effekt), keine Produktfotos.
- Eigenschaftswerte sind Typwerte aus Datenblaettern; **leere Felder sind nicht verifiziert**. Fuer 13 von 46 Bambu-Linien
  (PLA Lite/Pure/Palette/Translucent, PETG Matte, ASA Aero, TPU 75A/85A/90A, PPA-CF, Support for PLA/ABS/PLA-PETG) liegen nur
  Temperatur-/Handhabungsdaten vor. Einzelne Datenblaetter enthalten offensichtliche Druckfehler.
- UltiMaker-Farben sind RAL-Nummern; die Hex-Werte sind daraus **angenaehert**. Die Liste kann unvollstaendig sein.
- **eSUN/Polymaker/SUNLU/PrimaSelect:** Werte sind **Naeherungen/Typwerte aus dem Gedaechtnis**, nicht gegen aktuelle Datenblaetter geprueft
  (v. a. Schmelzpunkt, HDT und Temperaturen; gilt auch fuer Creality/Recreus); Farben sind generische Paletten, keine offiziellen Farbnamen/-codes.
- Quellen: Bambu-Lab-Datenblaetter/Filament Guide, UltiMaker-TDS und Support-Artikel, SpoolmanDB (MIT, Farbwerte),
  Bambu-Lab-RFID-Library (GPL-3.0, nur Fakten uebernommen).

---

## 12. DruckerFarm (virtuelle Werkstatt)

Der Reiter **DruckerFarm** zeigt die Werkstatt als gezeichnete **Frontalansicht**: dunkler Raum, Lampen mit Lichtkegel,
orange Regalboeden, graue Pfosten, Arbeitsplatten, Drucker und AMS. Der Status der echten Drucker wird alle 3 s uebernommen.
Alle Grafiken sind selbst gezeichnet; die Namen und Werte auf den Bildern sind erfundene Demo-Daten.

![DruckerFarm in Frontalansicht mit Fortschrittsbalken am Regalboden](docs/farm_front.png)

### 12.1 Schnellstart

1. Reiter **DruckerFarm** → **Einstellungen**.
2. **Schritt 1 · Werkstatt bauen:** Regale und Arbeitsplatten hinzufuegen und platzieren.
3. **Schritt 2 · Geraete platzieren:** Drucker und AMS hinzufuegen, auf Boeden/Platten ziehen, dem echten Drucker zuweisen.
4. **Fertig** - die Szene zeigt jetzt den Live-Status. **PNG**/**SVG** exportieren die Szene.

Das Layout wird in `farm_layout.json` gespeichert (steht in `.gitignore`).

### 12.2 Bedienung

| Aktion | So geht es |
|---|---|
| Objekt auswaehlen | Anklicken (Bambu-Drucker ebenso wie Regale) |
| Verschieben | Mit der Maus ziehen oder Pfeiltasten |
| Loeschen | Entf oder Knopf im Auswahl-Bereich |
| Duplizieren | Knopf im Auswahl-Bereich (Schritt 1) |
| Regalboden hoehenverstellen | Boden ziehen (Raster 5 cm) oder Feld "Boden n: Hoehe (cm)" |
| Ganzes Regal verschieben | An Pfosten/freier Flaeche ziehen, oder **Shift** + Ziehen an einem Boden |
| Zoom | 100-400 % ueber die Schaltflaechen oberhalb der Szene |

Die Szene passt sich der Fensterhoehe an, sodass die **komplette Werkstatt ohne Scrollen** auf einem normalen Bildschirm
sichtbar ist (Zoom weiterhin moeglich).

### 12.3 Schritt 1: Werkstatt bauen

![Schritt 1 - Werkstatt bauen](docs/farm_build.png)

- **Regale** (1-5 Boeden) und **Arbeitsplatten** hinzufuegen, Breite/Tiefe/Boeden einstellen.
- **Regalboeden frei platzieren** (seit v2.27.0): jeder Boden hat eine eigene Hoehe (0-270 cm).
- Drucker und AMS sind in diesem Schritt **gesperrt** (ausgegraut), damit nichts verrutscht.
- Wird ein Regal/eine Platte oder ein Boden verschoben, **wandern daraufstehende Drucker/AMS mit**.

- **Trennwaende (seit v2.34.0):** Knoepfe *Trennwand |* (in die Tiefe) und *Trennwand —* (quer). Laenge (Zellen), Hoehe (cm), Ausrichtung und optional
  eine **Tuer** (4 Zellen Luecke) sind einstellbar; die Wand wird halbtransparent gezeichnet. So lassen sich mehrere Raeume darstellen.
- **Raumgroesse automatisch (seit v2.34.0):** der Raum passt sich dem Umriss aller Objekte an (+2 Zellen Rand, mind. 12x7, max. 60x30 Zellen); beim Ziehen
  waechst er nur, beim Loslassen schrumpft er wieder. Die Raumhoehe richtet sich nach dem hoechsten Objekt (mind. 215 cm). Die Ansicht ist
  zugeschnitten und fuellt die Seite besser aus.

### 12.4 Schritt 2: Geraete platzieren

![Einstellungsmenue der DruckerFarm](docs/farm_edit.png)

- **Drucker:** Bambu Lab (X1 Carbon, X1E, P1S, P1P, P2S, A1, A1 mini, A2L, H2D, H2S, H2C, X2D) und UltiMaker (S7, S5, S3, Ultimaker 3, Ultimaker 2+).
  Beim Platzieren wird das Modell gewaehlt und der **reale Drucker** aus dem Dashboard zugewiesen (Liste nach Hersteller gefiltert).
  Liegt ein Drucker ueber einem Regal oder einer Platte, steht er darauf (Boden waehlbar).
- **AMS** (AMS, AMS 2 Pro, AMS lite, AMS HT): einem Bambu-Drucker und einer AMS-Nummer zugeordnet, zeigt in jedem Fach eine Spule
  in der **echten Farbe** des geladenen Materials (Restmenge = Spulengroesse, leeres Fach = gestrichelt).
- Regale und Platten sind in diesem Schritt gesperrt.
- Ohne Geraete startet das Menue in Schritt 1, sonst in Schritt 2; ein Wechsel ist jederzeit moeglich.

**AMS auf dem Drucker oder auf dem Boden darueber (seit v2.28.0):** Wird ein AMS ueber einem Drucker auf **demselben Boden**
abgelegt, steht es auf dem Drucker und erbt dessen Zuordnung. Waehlt man in den AMS-Eigenschaften einen **anderen Regalboden**
(z. B. den direkt darueber), bleibt es dort stehen und springt nicht mehr auf den Drucker. Diese Wahl wird gespeichert.

![AMS auf dem Drucker (unten) und auf dem Regalboden darueber (oben)](docs/farm_ams_board.png)

- **Mehrfachauswahl (seit v2.34.0):** im Bearbeiten-Modus auf freier Flaeche einen **Rahmen aufziehen** waehlt alle Objekte des aktuellen Schritts aus
  (Schritt 1: Regale/Platten/Waende, Schritt 2: Drucker/AMS/Raumobjekte); *Umschalt + Klick* fuegt hinzu/entfernt. Ziehen mit der Maus oder Pfeiltasten verschiebt
  alle gemeinsam (Regalinhalt wandert mit), *Entf* loescht die Auswahl.

![Trennwand, Raumgroesse und Auswahlrahmen](docs/farm_walls.png)

- **Kamera = RTSP-Stream (v2.34.2):** Das Kamera-Objekt waehlt zuerst aus den **RTSP-Kameras des Dashboards** (Gruppe oben), danach aus den Drucker-Kameras.
  Beim Ueberfahren mit der Maus erscheint nach kurzer Verzoegerung ein **Live-Bild** im Tooltip, ein Klick oeffnet den Stream gross.

### 12.5 Anzeige im Betrieb

| Zustand | Balken am Regalboden | Darstellung |
|---|---|---|
| Druckt | orange, Fuellstand = Fortschritt, Text = Restzeit | bewegte Achsen, wachsendes Teil, Innenlicht, gruene Lampe |
| Pausiert | gelb | gelbe Lampe |
| Fehler | rot, "Fehler" | rot blinkend, Warndreieck |
| Bereit | gruen, "Bereit" | Innenlicht, atmende blaue Lampe |
| Offline | grau, "Offline" | ausgegraut |

- **Tooltip:** Mit der Maus ueber einem Drucker: Status, Datei, Fortschritt, Restzeit, Temperaturen; ueber dem **AMS** die Fach-Belegung sowie **Temperatur und Feuchte** der AMS-Einheit (seit v2.30.0; AMS 2 Pro: Prozentwert, aeltere AMS: Stufe 1-5; AMS lite meldet keine Werte, dann entfaellt die Zeile).
- **Namen:** unter den Balken im Bearbeiten-Modus, sonst beim Ueberfahren.

![Zoom auf zwei Drucker mit AMS](docs/farm_zoom.png)

### 12.5a G-Code per Drag & Drop drucken (seit v2.30.0)

Eine Datei kann direkt auf einen **Drucker (oder dessen AMS) in der Werkstatt** gezogen werden. Das Verhalten ist **identisch** zum Ablegen
auf dem Hochlade-Feld der Drucker-Karte (Kapitel 4): Bambu Lab nimmt `.gcode.3mf` (Material-Dialog, bei belegtem Drucker automatisch in
die Warteschlange), Ultimaker nimmt `.gcode`. Beim Ueberfahren mit der Datei leuchtet der Drucker gruen auf. Ist dem Drucker in der Werkstatt
noch kein echter Drucker zugewiesen, ein anderer Druckertyp (OctoPrint, Creality, Formlabs) oder wurde neben einen Drucker gezogen, erscheint ein Hinweis.

### 12.6 Export (seit v2.28.0)

Die Knoepfe **PNG** und **SVG** oberhalb der Szene speichern die Werkstatt als Bild - ohne Bearbeitungshilfen, mit Druckernamen.
PNG in hoher Aufloesung, SVG verlustfrei (Stil eingebettet, Systemschrift Arial/Helvetica). Dateiname `Werkstatt-JJJJ-MM-TT`.
Animationen sind im Export statisch.

![Exportiertes Bild der Werkstatt (PNG)](docs/farm_export.png)

### 12.7 Raum & Technik (seit v2.29.0)

In Schritt 2 gibt es unter **Raum & Technik** weitere Objekte, die an der **Rueckwand** haengen: **Abluft**,
**Sensor-Anzeige**, **Kamera** und **Leuchte**. Verschieben per Maus oder Pfeiltasten (←/→ seitlich in halben Zellen,
↑/↓ Hoehe in 5 cm); Hoehe, Position und Beschriftung stehen auch im Auswahl-Bereich.

![Werkstatt mit Abluft, Sensor-Anzeige, Kamera und Leuchte](docs/farm_room.png)

| Objekt | Darstellung | Anbindung |
|---|---|---|
| **Abluft** | Luefter mit drehenden Fluegeln und Abluftkanal zur Decke; Luftstrom-Pfeile und gruene LED, solange sie laeuft | **Schalter (MQTT)** aus den eigenen Sensoren/Schaltern (Kapitel 7) zum Ein-/Ausschalten per Klick; optionale **Statusquelle** (Sensor oder freies Topic) zeigt den echten Zustand, "Werte fuer Ein" (Standard `on,1,true,ein,an`) |
| **Leuchte** | Wandlampe, leuchtet mit Lichtkegel, wenn sie an ist | wie Abluft |
| **Sensor-Anzeige** | Tafel mit bis zu **zwei Werten** (z. B. Temperatur und Luftfeuchte): Zahl, Einheit und kleiner **Graph** | Sensor aus der Liste uebernehmen oder ein beliebiges Topic des zweiten MQTT-Brokers eintragen; Art (Temperatur/Luftfeuchte/Sonstiges) bestimmt die Farbe |
| **Kamera** | Wandkamera mit Linse und roter Aufnahme-LED | Kamera eines Druckers oder eine **externe RTSP-Kamera**; Klick oeffnet das Live-Bild |

Im Betrieb (nicht im Bearbeiten-Modus): **Klick auf Abluft/Leuchte** schaltet, **Klick auf die Kamera** oeffnet das Live-Bild,
der Tooltip zeigt Zustand bzw. Werte.

![Eigenschaften einer Sensor-Anzeige](docs/farm_room_edit.png)

**Voraussetzungen und Grenzen:** Die Anbindung nutzt den zweiten MQTT-Broker aus Kapitel 7 (Einstellungen → "MQTT-Geraete");
ohne ihn bleiben Werte leer ("–"). Schalter sind *Fire-and-forget*: ohne Statusquelle kennt die Anzeige nur den zuletzt im Browser
geschalteten Zustand (Tooltip: "Zustand unbekannt"). Die Graphen entstehen im Browser (alle 3 s ein Punkt, max. 90) und gehen beim
Neuladen verloren. Die Objekte haengen nur an der Rueckwand; hinter einem Regal sind sie teilweise verdeckt. Beim Export sind sie enthalten.

### 12.8 Zusammenspiel mit dem Materiallager

Die in den AMS-Einheiten erkannten Rollen erscheinen zusaetzlich als Markierung im Materiallager (siehe 11.3).

### 12.9 Modelle und Zeichenstil

- **Stil:** reine Frontansicht (leichter Tiefenversatz), duenne dunkle Konturen, weicher Glanz, Kontaktschatten, abgerundete Gehaeuse,
  Tueren der Bambu-Drucker mit scharfen Ecken. Frontflaechen sind unverzerrt, dadurch viele Details (Tuerrahmen, Schrauben, Griffe,
  Displays, Schriftzuege, Bowdenschlaeuche, Spulen).
- **Bambu Lab:** X1C/X1E silber mit dunkler Glasfront und Display; P1S schwarz mit kleinem LCD; P2S grau; H2D/H2S/H2C/X2D dunkel mit
  Seitenfenster und Doppelkopf; A1/A2L mit zwei Saeulen und Querbalken; A1 mini mit einer Saeule.
- **UltiMaker:** S5/S7/S3 weiss mit hellblauem Glas, Display unten, Bowdenschlaeuche oben (S5 Doppeltuer); Ultimaker 2+ weisser offener
  Rahmen mit rotem Display und Drehknopf.

- **Weitere Hersteller (seit v2.34.0):** Creality (K1C, K1 Max, K2, K2 Pro, K2 Plus, K2 SE, K3, SPARKX i7, Ender-3 V3 Neo/SE/KE/Mega, Ender-5 Max), Snapmaker U1,
  Anycubic (Kobra 2 Max, Kobra 3 Combo), Elegoo (Centauri Carbon 2, OrangeStorm Giga), Flashforge (Adventurer 5M Pro, LCD Foto 13.3), Prusa MK4S, Formlabs
  (Form 4/4B/4L/4BL, Studio 1), Phrozen (Sonic Mini 8K, Sonic Mighty 4K), Asiga Ultra 50 sowie Bambu H2D Pro, H3C, P3C und UltiMaker S5 Pro. Resin-Drucker
  haben eine getoente Haube. Zuordnung echter Drucker: Creality-Typen und OctoPrint, Formlabs-Drucker bei Formlabs; Snapmaker/Anycubic/Elegoo/Flashforge/Prusa/Phrozen/Asiga ueber OctoPrint.

### 12.10 Grenzen

- Die Modelle sind **stilisierte Eigenzeichnungen** nach Abmessungen und Beschreibungen (keine Fotos/CAD-Daten).
- **Alle Modelle ab v2.34.0 sind Naeherungen:** Masse und Aussehen aus eigener Kenntnis geschaetzt (im Namen "Maße geschätzt"), nicht aus CAD-Daten; Namen wie H3C, P3C,
  Studio 1, K3, K2 SE konnten nicht gegen Herstellerdaten geprueft werden. Combos (z. B. P1S Combo, X1C + AMS 2 Pro) = Drucker + AMS einzeln platzieren.
  Snapmaker U1 hat vier Werkzeugkoepfe, dargestellt wird ein Doppelkopf. Trennwaende sind nur Darstellung (keine Kollisionspruefung).
- Nicht verifiziert: Massen von A2L/H2S/H2C/X2D, Aussehen von S7, S3, UM3, P1P und H2C.
- Der PNG-Export wurde nur in Chromium getestet.

### 12.11 Versionsverlauf der DruckerFarm

| Version | Neu |
|---|---|
| 2.22 | Reiter DruckerFarm, Modelle nach Herstellerfotos |
| 2.23 | Frontalansicht, Zoom, mehr Details |
| 2.24 | Abgerundete Drucker, eingelegte Rollen im Materiallager |
| 2.25 | Zeichenstil nach Spiele-Vorbild, Fortschrittsbalken |
| 2.26 | Zwei Schritte (Werkstatt bauen / Geraete platzieren), Duplizieren; 2.26.1 dunkle Umgebung |
| 2.27 | Freie Regalboeden, Raum passt auf den Bildschirm, Bambu-Drucker waehlbar, scharfe Tueren |
| 2.28 | Export (PNG/SVG), AMS auf Boden ueber Drucker, Markierung statt Abschnitt im Materiallager |
| 2.29 | Raum & Technik: Abluft, Sensor-Anzeige, Kamera, Leuchte (MQTT); kompaktes Layout im Bestand |
| 2.30 | AMS-Tooltip mit Temperatur/Feuchte, G-Code per Drag & Drop auf Drucker, gleich hohe Bestandskarten, Foto-Knopf entfernt |
| 2.33.1 | AMS-Balken: alle Faecher gleich lang, auch beim geladenen Fach (Marker verkuerzt nicht mehr den Balken) |
| 2.33 | Kleinbildschirm-Ansicht (5"-Display hochkant): kompakte Kopfzeile, Dialoge und Einstellungslisten passen sich der Breite an |
| 2.32 | Speicherort der Druckdateien frei waehlbar (Durchsuchen-Dialog, Dateien verschieben); "Dienst neu starten" ganz unten in den Einstellungen |
| 2.31 | Knopf "Dienst neu starten" in den Einstellungen; 2.31.1: Kacheln im Bestand liegen zeilenweise exakt auf einer Linie |
| 2.34 | Trennwaende (mehrere Raeume), Raumgroesse automatisch, groessere Ansicht, Auswahlrahmen + Mehrfachverschieben, ca. 30 weitere Drucker-Modelle; Materiallager: Temperaturskala/Schmelzpunkt-Kennzeichen, eSUN/Polymaker/SUNLU/PrimaSelect |
| 2.34.1 | Materiallager: Kennzeichnung der Temperaturstabilitaet des Teils (HDT/Vicat/Tg) statt Duesentemperatur; Hersteller Creality und Recreus |
| 2.34.2 | Materiallager: typische Erweichungstemperaturen (HDT/Vicat) auch fuer PLA & Co.; DruckerFarm: Kamera nutzt RTSP-Kameras des Dashboards, Live-Bild im Tooltip |
