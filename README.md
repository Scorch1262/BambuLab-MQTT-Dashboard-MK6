# Drucker Dashboard (MK6)

Lokales Web-Dashboard fuer 3D-/Resin-Drucker im eigenen Netzwerk. Ein
Python-Skript (`app.py`), keine Cloud, kein Account. Aktueller Stand:
**v2.24.0**.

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

## Inhalt

1. [Installation & Start](#1-installation--start)
2. [Drucker hinzufuegen & bearbeiten](#2-drucker-hinzufuegen--bearbeiten)
3. [Oberflaeche: Modi, Raeume, Kameras, Sprache](#3-oberflaeche-modi-raeume-kameras-sprache)
4. [Bambu Lab: Druck per Drag & Drop](#4-bambu-lab-druck-per-drag--drop)
5. [Verlauf, Warteschlangen & FarmBot](#5-verlauf-warteschlangen--farmbot)
6. [Anzeigen auf der Drucker-Karte](#6-anzeigen-auf-der-drucker-karte)
7. [Eigene MQTT-Sensoren/Schalter](#7-eigene-mqtt-sensorenschalter)
8. [Einstellungen: Update, Log, App-Symbol](#8-einstellungen-update-log-app-symbol)
9. [Build & Release (GitHub Actions)](#9-build--release-github-actions)
10. [Fehlersuche & Grenzen](#10-fehlersuche--grenzen)
11. [Materiallager (Bestand, Vergleich, Nachbestellung, Datenbank)](#11-materiallager-bestand-vergleich-nachbestellung-datenbank)
12. [DruckerFarm (virtuelle Werkstatt)](#12-druckerfarm-virtuelle-werkstatt)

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

## 8. Einstellungen: Update, Log, App-Symbol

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

**Log** (ganz unten in den Einstellungen): Konsolenausgabe der letzten 2000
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

## 11. Materiallager (Bestand, Vergleich, Nachbestellung, Datenbank)

Oben in der Kopfzeile stehen dauerhaft zwei Reiter: **Drucker** und **Materiallager**
(seit v2.21.0, auch aus dem Einstellungen-Modus erreichbar; ab v2.21.1
immer an derselben, mittigen Stelle). Seit v2.22.0 gibt es einen dritten
Reiter **DruckerFarm** (Kapitel 12).

![Materiallager mit Kasten "In Druckern eingelegt" und Bestandskacheln](docs/material_loaded.png)

*Eingelegte Rollen (seit v2.28.0): Die Kacheln im Bestand tragen oben links eine kleine orange Markierung mit der Anzahl der Rollen, die gerade im AMS eines Druckers stecken; beim Darueberfahren erscheint die Liste (Drucker, AMS, Fach, Restmenge). Eingelegte Rollen ohne Bestandseintrag werden in einer kurzen Zeile oberhalb genannt.*

Das Materiallager hat die Ansichten:

- **Mein Bestand** - deine Rollen, nach Materialtyp gruppiert, bevorzugte Typen
  (Stern am Typ) und Farben (Stern an der Farbe) oben. Standardmaessig zeigt
  jede Karte nur Farbrolle, Bezeichnung und Lagerbestand; die technischen
  **Parameter** sind eingeklappt. Die Zahl neben dem Typ ist die Anzahl der
  Farben *im Bestand*. Die Reihenfolge ist aenderbar: ▲/▼ am Typ verschiebt den Typ, ◀/▶ an der
  Farbe die Farbe innerhalb des Typs (wird gespeichert). Zur Nachbestellung
  markierte Rollen werden im Bestand bewusst nicht hervorgehoben - sie stehen
  im Reiter „Nachbestellung“. Pro Farbe: Rollenzahl (direkt tippbar, auch **0** fuer
  frueher vorhandenes/aufgebrauchtes Material), Stern, Warenkorb, optional
  eigenes Foto.
- **Vergleich** - zwei Materialien als Tabelle, der bessere Wert ist gruen.
- **Nachbestellung** - alle markierten Rollen, mit „Liste kopieren“.
- **Bestand bearbeiten** - nur hier erscheint die **Datenbank** (der komplette
  Bambu-Lab-Stock offline, 46 Produktlinien/ca. 300 Farben, Suche, Typfilter,
  „In Bestand“, „Eigenes Material anlegen“); „Fertig“ kehrt zurueck.
- **Export** - „JSON (komplett)“ enthaelt Bestand, Favoriten, Fotos und alle
  selbst angelegten Materialien; „CSV“ ist eine Tabelle fuer Excel
  (Semikolon, UTF-8). Einen Import gibt es bisher nicht.

Die Datenbank liefert je Linie Schmelztemperatur, Glasuebergang, Vicat, HDT,
Dichte, Zug-/Biegefestigkeit, Bruchdehnung, Biege-E-Modul, Schlagzaehigkeit,
Druck-/Betttemperatur, Trocknen, Duese, Gehaeuse und Besonderheiten; je Farbe
Vorschau, Name und **Bambu-Nummer** (Filament-Code · Variant-ID).

Der Bestand liegt in `material_stock.json` neben der `config.json`
(Schnittstellen: `GET /api/materials/db`, `GET`/`PUT /api/materials/stock`).

**Eigene Materialien (v2.20.0).** In der Datenbank legt „Eigenes Material anlegen“
ein Material mit allen Eigenschaftsfeldern (Temperaturen, Festigkeiten, Dichte,
Shore-Haerte, Druck-/Bett-/Trockenwerte, Besonderheiten) und beliebig vielen
Farben (Name, Farbwahl, optionale Nummer) an. Eigene Materialien lassen sich
bearbeiten, loeschen, vergleichen und in den Bestand uebernehmen.

**Lagerbestand & Nachbestellung (v2.20.0).** Jede Bestandsfarbe hat einen
Rollenzaehler (+/−, auch 0 moeglich). Das Warenkorb-Symbol markiert eine
Farbe zur Nachbestellung (auch fuer Farben, die noch nicht im Bestand sind).
Der Reiter **Nachbestellung** listet alle markierten Rollen mit Nummer und
Bestand; „Liste kopieren“ legt sie als Text in die Zwischenablage.

**Ehrliche Grenzen:** Die Vorschaubilder sind *generierte Spulen-Illustrationen*
(Farbe + Oberflaechen-Effekt), keine Produktfotos - eigene Fotos koennen pro
Bestandsfarbe hinterlegt werden. Die Eigenschaftswerte sind Typwerte aus den
Bambu-Lab-Datenblaettern/dem Filament Guide; **leere Felder sind im Datenblatt
nicht verifiziert** (fuer 13 von 46 Linien (PLA Lite/Pure/Palette/Translucent, PETG Matte,
ASA Aero, TPU 75A/85A/90A, PPA-CF, Support for PLA/ABS/PLA-PETG) liegen nur
Temperatur-/Handhabungsdaten vor - dort bitte ggf. eigene Werte pflegen). Einzelne Datenblaetter
enthalten offensichtliche Druckfehler; Werte koennen sich zwischen
Datenblattversionen unterscheiden. Farbwerte: SpoolmanDB (MIT), Nummern:
Bambu-Lab-RFID-Library (GPL-3.0, nur Fakten uebernommen).

### UltiMaker-Materialien und Filamentdurchmesser (seit v2.22.0)

Die Datenbank enthaelt neben den Bambu-Lab-Materialien (1,75 mm) jetzt auch die
UltiMaker-Materialien (2,85 mm): PLA, Tough PLA, ABS, CPE, CPE+, PC, Nylon, PP,
TPU 95A, PVA, Breakaway, PETG, PET CF und PPS CF. Quellen: UltiMaker-
Datenblaetter (TDS) und Support-Artikel; Farben sind RAL-Nummern, die Hex-Werte
sind daraus **angenaehert**. Fehlende Datenblattwerte sind leer gelassen
(nichts geschaetzt) - die Liste kann unvollstaendig sein, eigene Materialien
lassen sich jederzeit ergaenzen.

- Die **Datenbank**-Ansicht hat einen Hersteller-Filter (Alle / Bambu Lab / UltiMaker / Eigene).
- Der **Bestand** ist in die Abschnitte **1,75 mm** und **2,85 mm** unterteilt;
  die Reihenfolge laesst sich innerhalb eines Abschnitts aendern.
- Eigene Materialien haben ein Feld **Filamentdurchmesser** (1,75 / 2,85 mm).

---

## 12. DruckerFarm (virtuelle Werkstatt)

Der dritte Reiter **DruckerFarm** zeigt eine gezeichnete Werkstatt in
**Frontalansicht** (seit v2.25.0 im Stil eines Spiele-Regals: Wand mit
Deckenlampen, orange Regalboeden, graue Pfosten mit Schrauben; seit v2.26.1 dunkel) mit Regalen,
Arbeitsplatten, Druckern und AMS-Einheiten. Alle Zeichnungen sind eigene
Grafiken; die Demo-Daten auf den Bildern sind erfunden.

![DruckerFarm in Frontalansicht mit Fortschrittsbalken am Regalboden](docs/farm_front.png)

*Frontalansicht: Je Drucker zeigt der Balken am Regalboden den Fortschritt und die
Restzeit (orange = druckt, gelb = pausiert, rot = Fehler, gruen = bereit, grau = offline).
Das AMS zeigt die Spulen in der echten Farbe des geladenen Materials.*

- **Zwei Schritte (seit v2.26.0)**: Das Einstellungsmenue hat zwei Reiter.
  **1 · Werkstatt bauen**: nur Regale und Arbeitsplatten - frei platzieren (per Maus ziehen oder Pfeiltasten),
  Breite/Tiefe/Regalboeden einstellen, **Duplizieren**, Loeschen. Drucker und AMS sind dabei gesperrt
  (ausgegraut), sodass man die Werkstatt in Ruhe bauen kann, **bevor** Geraete platziert werden.
  **2 · Geraete platzieren**: Drucker und AMS hinzufuegen und auf Regalboeden/Platten ziehen; Regale und Platten
  sind dann gesperrt, damit nichts versehentlich verrutscht. Ohne Geraete startet das Menue in Schritt 1, mit
  Geraeten in Schritt 2; man kann jederzeit wechseln. Wird ein Regal/eine Platte in Schritt 1 verschoben, **wandern
  die daraufstehenden Drucker/AMS mit**.

**Export (seit v2.28.0)**: Oberhalb der Szene exportieren die Knoepfe **PNG** und **SVG** die Werkstatt als Bild
(ohne Bearbeitungshilfen, mit Druckernamen; PNG in hoher Aufloesung, SVG verlustfrei mit eingebettetem Stil). Dateiname
`Werkstatt-JJJJ-MM-TT`.

![Exportiertes Bild der Werkstatt (PNG)](docs/farm_export.png)

**AMS auf Regalboden ueber dem Drucker (seit v2.28.0)**: Beim Ablegen ueber einem Drucker auf demselben Boden steht das AMS
auf dem Drucker. Waehlt man in den Eigenschaften des AMS einen **anderen Regalboden** (z. B. den direkt darueber), bleibt es
auf diesem Boden stehen und springt nicht mehr auf den Drucker; die Wahl wird gespeichert.

![AMS auf dem Drucker (unten) und auf dem Regalboden darueber (oben)](docs/farm_ams_board.png)

**Regalboeden frei platzieren (seit v2.27.0)**: In Schritt 1 laesst sich jeder Regalboden einzeln in der Hoehe setzen
- per Maus (Boden nach oben/unten ziehen, Raster 5 cm) oder ueber die Felder "Boden n: Hoehe (cm)" im Auswahl-Bereich.
Daraufstehende Drucker/AMS wandern mit dem Boden. Ein Regal als Ganzes verschiebt man an den Pfosten/freier Flaeche
oder mit gedrueckter Umschalttaste (Shift) an einem Boden.

**Ganzer Raum auf einen Blick (seit v2.27.0)**: Die Szene passt sich der Fensterhoehe an, sodass die komplette Werkstatt
auf einem normalen Bildschirm ohne Scrollen sichtbar ist (Zoom weiterhin moeglich).

![Schritt 1 - Werkstatt bauen: Regale und Arbeitsplatten frei platzieren](docs/farm_build.png)

- **Aufbau**: Button **Einstellungen** (im Reiter) oeffnet das Bearbeiten-Menue:
  Regale (1-5 Boeden) und Arbeitsplatten hinzufuegen, per Maus ziehen oder mit
  den Pfeiltasten verschieben (Entf = loeschen), Groesse/Boeden einstellen.
- **Drucker**: Bambu Lab X1 Carbon, X1E, P1S, P2S, P1P, A1, A1 mini, H2D sowie
  UltiMaker S7, S5, S3, Ultimaker 3 und Ultimaker 2+. Beim Platzieren legt man
  Typ/Modell fest und weist den **realen Drucker** aus dem Dashboard zu
  (Auswahl nach Hersteller gefiltert). Liegt ein Drucker ueber einem Regal oder
  einer Platte, steht er darauf (Regalboden waehlbar).
- **AMS** (AMS, AMS 2 Pro, AMS lite, AMS HT) sind frei platzierbar, einem
  Bambu-Drucker und einer AMS-Nummer zugeordnet und zeigen in jedem Fach eine
  Spule in der **echten Farbe** des geladenen Materials (Restmenge = Spulengroesse,
  leeres Fach = gestrichelt).
- **Animationen**: *Druckt* (bewegte Achsen, wachsendes Teil nach Fortschritt,
  Innenlicht, gruene Lampe), *Leerlauf* (Innenlicht, atmende blaue Lampe),
  *Pausiert* (gelbe Lampe), *Fehler* (rot blinkend, Warndreieck), *Offline*
  (ausgegraut, dunkel).
- **Tooltip**: Mit der Maus ueber einem Drucker erscheinen Status, Datei,
  Fortschritt, Restzeit, Temperaturen; ueber dem AMS die Fach-Belegung.
- Das Layout wird in `farm_layout.json` gespeichert (in `.gitignore`).

![Einstellungsmenue der DruckerFarm (Hinzufuegen, Auswahl, Regalboden)](docs/farm_edit.png)

*Einstellungen: Moebel, Drucker und AMS hinzufuegen, Modell/realen Drucker/Regalboden waehlen.
Im Bearbeiten-Modus erscheinen die Druckernamen unter den Balken, sonst beim Ueberfahren mit der Maus.*

**Eingelegte Rollen im Materiallager (seit v2.24.0, Darstellung seit v2.28.0)**: Das Programm liest die per MQTT
gemeldeten AMS-Faecher (`/api/status`, alle 5 s, nur verbundene Drucker, leere Faecher ignoriert) und ordnet sie dem
Katalog zu (Sorte + Farbe). Im Reiter "Mein Bestand" erscheint an der jeweiligen Rolle (Kachel) eine **kleine Markierung**
mit Anzahl und Tooltip (Drucker, AMS-Fach, Restmenge) - es gibt keinen eigenen Abschnitt mehr. Die Bestandsmengen werden
dadurch NICHT veraendert.

**Abgerundete Drucker (seit v2.24.0)**: Gehaeuse, Rahmen, Scheiben und Sockel mit Rundungen statt scharfer Kanten.

**Dunkle Umgebung (seit v2.26.1)**: Wand, Seitenwand und Boden sind wieder dunkel im Dashboard-Design (Lichtkegel der Lampen dezent, Regale gedaempft); die Bilder in `docs/` zeigen diesen Stand.

**Neuer Zeichenstil (seit v2.25.0)**: Orientierung an einem Spiele-Screenshot: reine Frontansicht, duenne dunkle
Konturen, weicher Glanz auf den Flaechen, Kontaktschatten unter den Druckern, orange Regalboeden mit heller
Vorderkante, graue Pfosten mit Schrauben, Deckenlampen mit Lichtkegel ueber jedem Regal und ein
**Fortschrittsbalken je Drucker** auf der Vorderkante des Bodens (Fuellstand = Fortschritt, Text = Restzeit
bzw. Zustand "Bereit/Fehler/Offline"). Die Druckernamen werden nur beim Ueberfahren und im Bearbeiten-Modus gezeigt.

**Frontalansicht + Zoom (seit v2.23.0)**: Die Regale werden fast direkt von vorne gezeigt (flache
Schraegprojektion, nur leichter Tiefenversatz). Frontflaechen der Drucker sind unverzerrt, dadurch viel
mehr Details aus den Herstellerfotos (Tuerrahmen, Schrauben, Griffe, Display-Oberflaechen, Schriftzuege,
Bowdenschlaeuche, Spulen im AMS). Zoom 100-400 % ueber die Schaltflaechen oberhalb der Szene.

![Zoom auf zwei Drucker mit AMS (abgerundete Gehaeuse, Fortschrittsbalken)](docs/farm_zoom.png)

**Modelle (seit v2.22.2 nach Herstellerfotos)**: Gehaeuse in Herstellermassen.
Bambu X1C/X1E silber mit dunkler Glasfront, Glasdeckel, aufgesetztem Display
oben links, Seitenwand mit Logo; P1S schwarz mit kleinem LCD; P2S grau;
X2D/H2D/H2S/H2C dunkel mit Seitenfenster bzw. hellen Saeulen/Seitenteil und
Doppelkopf; A1 und A2L mit zwei Saeulen und Querbalken, A1 mini mit einer
Saeule rechts (Portal steigt mit dem Teil); UltiMaker S5/S7/S3 weiss mit
hellblauem Glas, Display unten, Bowdenschlaeuchen oben (S5 Doppeltuer);
Ultimaker 2+ weisser offener Rahmen mit rotem Display und Drehknopf.
**AMS** (AMS, AMS 2 Pro, AMS lite, AMS HT): dunkle Box mit Haube und Spulen in
den echten Farben; liegt ein AMS ueber einem Drucker, steht es auf ihm und
uebernimmt dessen Zuordnung. Neue Modelle: A2L, H2S, H2C, X2D (Massen geschaetzt).

**Grenzen**: Die Modelle sind selbst gezeichnete, stilisierte Nachbauten nach
Abmessungen und Beschreibungen (keine Fotos oder CAD-Daten). Einzelne Details
(Massen von A2L/H2S/H2C/X2D, Aussehen von S7, S3, UM3, P1P, H2C) sind nicht verifiziert. Der Status wird alle 3 s aktualisiert.
