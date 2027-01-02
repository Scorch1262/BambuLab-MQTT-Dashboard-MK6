# Aenderungen

## 4.13.0

- Netzschalter: bis zu 10 weitere Topics mit eigener Nachricht fuer Ein und Aus.
- Netzschalter: "Ein" wird gruen, "Aus" rot, passend zum Status-Topic (ohne dieses zum Topic zum Schalten).
- Druckfortschritt: "retained" ist je Drucker waehlbar.
- Druckfortschritt: eigene Nachricht, wenn der Drucker nicht erreichbar ist.

## 4.12.0

- Je Drucker kann der Druckfortschritt in Prozent an den MQTT-Broker gesendet werden (eigenes Topic im
  Drucker-Dialog unter "Druckfortschritt senden").

## 4.11.1

- README: Uebersicht aller fuenf Reiter mit Verweisen ins Handbuch.

## 4.11.0

- Betrieb mit Docker: `Dockerfile`, `docker-compose.yml` (amd64 und arm64), Daten in einem eigenen Volume.
- Im Container installiert der Update-Knopf nichts, sondern nennt den Befehl zum Neubauen.
- GitHub Actions baut und startet das Image bei jedem Push zur Probe.

## 4.10.0

- Netzschalter und MQTT-Schalter: Die Nachricht kann mehrfach hintereinander gesendet werden ("Wie oft senden",
  1 bis 20, mit einstellbarer Pause). Ein neuer Befehl desselben Schalters beendet ausstehende Wiederholungen.

## 4.9.1

- macOS: Das Release-Zip enthaelt jetzt eine `DruckerDashboard.app` statt loser Programmdateien. Die
  Hilfsprogramme liegen in der App; ein Doppelklick oeffnet das Dashboard in einem Terminal-Fenster.
- macOS: Liegt die App im Ordner einer bisherigen Installation (neben `config.json`), werden die Daten weiter
  benutzt, sonst liegen sie in `~/Library/Application Support/DruckerDashboard`.
- macOS: Die Update-Funktion tauscht die ganze App.

## 4.9.0

- Drucker anlegen: zuerst den Hersteller waehlen, darunter den Drucker. Bei Bambu Lab ersetzt die Drucker-Auswahl
  das bisherige Feld "Druckerfamilie".
- Materiallager: Bambu-Materialien tragen "Bambu Lab" im Namen (z. B. "Bambu Lab PLA Matte"), auch bei der Suche.

## 4.8.2

- macOS-Zip: FFmpeg war nicht enthalten (alte Quelle liefert nichts mehr). Jetzt FFmpeg fuer Apple Silicon von
  ffmpeg.martin-riedl.de.
- PreFormServer: Windows im Unterordner `PreFormServer` statt vieler loser Dateien; zusaetzliche Rueckfall-Links.
- Der Build bricht ab, wenn FFmpeg oder der PreFormServer fehlen.

## 4.8.1

- GitHub Actions: Der Testlauf brach mit "No module named 'drucker_dashboard'" ab, dadurch wurden keine
  Programme gebaut. Keine Aenderung am Programmverhalten.

## 4.8.0

- Neues, umschaltbares Aussehen nach Dashboard-Design v2.1.0: Einstellungen -> Design. Standard bleibt das bisherige
  (V1.0.0). Die Auswahl gilt fuer alle Geraete.
- Im neuen Design: Stoerungszaehler und Verbindungsanzeige in der Kopfzeile, Zustand je Drucker als Farbstreifen mit
  Wort, Stoerungskarte mit Ursache in der Druckerkachel.
- Schriften Inter und JetBrains Mono liegen bei (SIL Open Font License), kein Internet noetig.

## 4.7.2

- README: Download-Links zum aktuellsten Release fuer Windows und macOS. Ein Test prueft, dass die Version in den
  Links zu APP_VERSION passt. Keine Aenderung am Programmverhalten.

## 4.7.1

- README gekuerzt und neu gegliedert; die ausfuehrliche Beschreibung steht jetzt in docs/handbuch.md.
  Keine Aenderung am Programmverhalten.

## 4.7.0

- Neu: Materialfaecher in der Druckerkachel (Sorte, Farbe, aktives Fach; je nach Geraet auch Restmenge,
  Temperatur und Feuchte) fuer Anycubic ACE, Snapmaker U1, Flashforge (AD5X, Creator 5), QIDI Box und
  Creality CFS. Nach Community-Dokumentation umgesetzt, nicht an echten Geraeten getestet.
- Moonraker-Drucker: die Objekterkennung wird wiederholt, wenn der Drucker beim Start nicht erreichbar war
  (bisher fehlte dann dauerhaft z. B. die Bauraumtemperatur).

## 4.6.2

Korrekturen aus dem Test mit dem 3D-Drucker-Simulator (nicht an echten Geraeten getestet):

- Anycubic Kobra: Druckende, Fehler und Abbruch werden erkannt ("last_project").
- Anycubic Kobra 4 / X: Kamera startet wie im Slicer und nutzt die vom Drucker genannte Adresse.
- Prusa XL+: fuer die XL+ gesclicte Dateien (XLP...) werden angenommen.
- Snapmaker U1: Bild der eingebauten Kamera (Original-Firmware) und Bauraumtemperatur.
- QIDI (3er-Reihe): Bauraumtemperatur.
- Elegoo-Resin-Drucker: Fortschritt, Restzeit und Kamera (RTSP ueber FFmpeg).
- MakerBot-Kamera: ohne Dauerstrom werden Einzelbilder angefordert; Fehler werden gemeldet statt verschluckt.

## 4.6.1

- Geaendert: der Materialpreis laesst sich nur noch unter *Bestand bearbeiten* aendern; *Mein Bestand* zeigt ihn nur an.

## 4.6.0

- Neu (Brume 2): **Offline-Update mit einem Befehl** - ZIP nach `/tmp` kopieren, `dashboard-update` aufrufen (`brume2/update.sh`).

## 4.5.1

- Behoben (H2S + AMS): Laeuft die Rolle leer, springt der Zeiger nicht mehr auf ein Fach mit anderem Material. Bis passendes Material gemeldet wird, ist kein Fach markiert.
- **Nicht an echter Hardware geprueft.**

## 4.5.0

- Neu: **Anycubic** Kobra 3 / S1 / 4 / X im LAN-Modus (Status, Temperaturen, Pause/Abbruch-Erkennung, Drucken, Kamera ueber FFmpeg) und Anycubic mit Rinkhals (Moonraker).
- Neu: **Preise im Materiallager** je Sorte; sie haben bei der Kostenberechnung Vorrang.
- Neu: DruckerFarm-Modelle fuer Anycubic, Elegoo, QIDI, Flashforge, Snapmaker 2.0 und MakerBot.
- Geaendert: keine Kosten mehr auf den Druckerkacheln.
- Behoben: Richtwertpreise bei Druckern ohne bekannten Hersteller sind jetzt mit "≈" markiert.
- Die Anycubic-Anbindung ist **nicht an echter Hardware geprueft**.

## 4.4.0

- Neu: **Kosten je Druckteil** (Material, Strom, Summe) in Verlauf, Warteschlange, Standardteilen/Projekten und auf der Druckerkachel, auch fuer bereits gespeicherte Auftraege. Strompreis, Leistung je Drucker und eigene Materialpreise unter Einstellungen -> Kosten.
- Neu: Drucker von **Elegoo** (Centauri Carbon, Neptune), **Flashforge**, **QIDI**, **Snapmaker** (2.0, U1) und MakerBot; weitere Prusa-Modelle.
- Behoben (Pruefbericht zu v4.3.1): Bambu (AMS-/Fachanzeige, Filament, Druckstart, P1-Kamera, A2/H2-Modellkennungen), UltiMaker (Pause/Fertig/Abbruch, Bauraum nicht geraeumt), Creality (Restzeit, Kammerfuehler, WebRTC-Kamera).
- Die neuen Anbindungen und die Bambu-Aenderungen sind **nicht an echter Hardware geprueft**.

## 4.3.1

- Behoben: `brume2/install.sh` erkannte einen Autostart-Eintrag nicht, der den Pfad ueber Variablen (`$DIR/app.py`) angibt, und konnte das Dashboard deshalb nicht beenden.

## 4.3.0

- Neu: eine heruntergeladene Sicherung in den Einstellungen wieder einspielen. Der Stand davor bleibt im Ordner `vor_wiederherstellung`.

## 4.2.0

- Neu: in den Einstellungen ganz unten die gesamte Konfiguration und alle gespeicherten Daten als Zip herunterladen.

## 4.1.1

- Behoben: Standardteile zogen beim Wechsel des Speicherorts der Druckdateien nicht mit um. Bereits im Programmordner zurueckgebliebene Teile werden beim ersten Start einmalig uebernommen.

## 4.1.0

- Neu: `brume2/install.sh` installiert und aktualisiert das Dashboard auf dem GL.iNet Brume 2; vor einem Update werden alle Daten gesichert und danach wieder eingespielt. Befehle zum Sichern und Wiederherstellen.
- `Bilder.png` liegt jetzt in `docs/`.
- Update-Funktion: fehlender Import `urllib.request` ergaenzt.

## 4.0.1

- `LINUX-INSTALL.md`: Hinweis auf ein nicht zu diesem Projekt gehoerendes Installationsskript entfernt. Programm unveraendert.

## 4.0.0

### Neu
- **Netzschalter je Drucker** (MQTT): Ein/Aus auf der Kachel, nur wenn konfiguriert; optionales Status-Topic; Warnung beim Ausschalten waehrend eines Drucks. Kein automatisches Schalten.

### Umbau (ohne Funktionsaenderung)
- Die eine grosse `app.py` ist in das Paket `drucker_dashboard` aufgeteilt; Oberflaeche in eigenen HTML-, CSS-, JavaScript- und Sprachdateien.
- Automatische Tests mit nachgebauten Druckern, Lint und Formatpruefung im GitHub-Build.
- `UEBERGABE.md` liegt jetzt unter `docs/historie.md`.

### Update von 3.x
- Die eingebaute Update-Funktion genuegt; beim ersten Start wird das neue Paket nachgeladen (Internet noetig). Schlaegt das fehl, laeuft die vorige Version weiter.
- Einstellungen und Daten bleiben an derselben Stelle und im selben Format.

Fruehere Versionen: [docs/historie.md](docs/historie.md)
