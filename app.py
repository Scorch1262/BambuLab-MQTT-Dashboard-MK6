"""
3D-Drucker Dashboard
=====================
Ein lokal laufendes Web-Dashboard fuer 3D-Drucker im eigenen Netzwerk.

Unterstuetzte Geraetetypen:

- Bambu Lab (P1/X1/A1 Serie, LAN-/Developer-Modus): Verbindung per MQTT.
  Fortschritt, Datei, Kamera, AMS-Filamente, Temperaturen.
- Formlabs Drucker (Form 3/4/Fuse Serie): Verbindung ueber die offizielle
  "Formlabs Local API" (siehe Klasse FormlabsLocalApiConnection unten fuer
  Details/Voraussetzungen). Fortschritt, Druckauftrag, Material.
- Formlabs Wash L / Formlabs Cure L: gleiche Anbindung wie Formlabs
  Drucker, Fortschritt + aktueller Zyklus. (Die "kleinen" Form Wash/Form
  Cure OHNE "L" haben keinerlei Netzwerkfunktion und koennen technisch
  nicht eingebunden werden.)
- OctoPrint: Verbindung per REST-API (X-Api-Key). Fortschritt, Datei,
  Temperaturen, Kamera - wird optisch/funktional wie ein Bambu Lab
  Drucker dargestellt.

Zusaetzlich: ueber einen zweiten, unabhaengigen MQTT-Broker koennen frei
definierte Sensoren (Anzeige eines Werts) und Schaltflaechen (senden
fester An-/Aus-Nachrichten) konfiguriert und einer beliebigen Drucker-
karte angehaengt werden (siehe ExtrasMqttManager unten sowie die
"extras_mqtt"/"extras"-Abschnitte in config.json).

Start (Entwicklung):   python app.py
Erreichbar unter:      http://<IP-DES-PCS>:8000
Konfiguration:         config.json (liegt im selben Ordner wie das Skript
                        bzw. wie die von PyInstaller erzeugte .exe)
"""

# Versionsnummer (semantische Versionierung, siehe UEBERGABE.md
# Abschnitt "Versionierung"). Einzige Quelle der Wahrheit fuer die
# Version - wird vom GitHub-Actions-Workflow per Regex ausgelesen, um
# Release-Tag und Datei-Namen zu erzeugen. Bei jeder ausgelieferten
# Aenderung hier erhoehen (siehe Abschnitt in UEBERGABE.md fuer die
# Regeln, was Major/Minor/Patch bedeutet).
#
# MK6: Versionszaehlung startet bewusst neu bei 1.0.0 (siehe UEBERGABE.md
# Abschnitt 9) - die Detail-Historie von MK5 (1.0.0-1.6.8) bleibt in der
# MK5-UEBERGABE.md dokumentiert, gilt aber technisch unveraendert weiter
# fort (MK6 ist ein additiver Fortsatz von MK5 v1.6.8, kein Rewrite).
#
# Sprung 1.2.0 -> 2.0.1: auf ausdruecklichen Wunsch des Nutzers, als
# Gesamtsumme mehrerer MK6-Aenderungen (nicht nach der ansonsten in
# README Abschnitt 0a beschriebenen Automatik hergeleitet).
#
# v2.3.0: auf ausdruecklichen Wunsch des Nutzers als MINOR (nicht PATCH)
# erhoeht, da der Funktionsumfang umfangreich ist (Bedien-/Einstellungs-
# Modus, Raeume/Gruppen, frei konfigurierbare externe RTSP-Kameras,
# Drucker-/Raum-Reihenfolge) - siehe UEBERGABE.md v2.3.0 fuer Details.
#
# v2.4.0: erneut MINOR - externe RTSP-Kameras koennen jetzt eine eigene
# Anmeldung (Benutzername/Passwort) sowie einen Raum haben, Kartenlayout
# erlaubt zusaetzlich 4 Spalten, und die Kameras erscheinen direkt als
# eigene Kacheln in der (Raum-)Ansicht statt hinter einem gemeinsamen
# Knopf - siehe UEBERGABE.md v2.4.0.
#
# v2.5.0: MQTT-Sensoren/Schalter koennen jetzt auch OHNE Druckerzuordnung
# angelegt werden ("eigenstaendige" Extras, siehe DashboardApp.
# add_standalone_extra()); behebt den gemeldeten Fehler, dass das
# Hinzufuegen-Formular ohne Drucker-Auswahl wortlos nichts tat.
# Ausserdem: der "Speichern"-Knopf fuer die Druckverlauf-Einstellung
# wurde aus dem "Druckverlauf"-Abschnitt in die Kopfzeile des
# Einstellungen-Modus verschoben (neben "Zur Bedienung"), da seine
# vorherige Position faelschlich wie ein Teil des Druckverlaufs wirkte -
# siehe UEBERGABE.md v2.5.0.
#
# v2.5.1: PATCH, auf ausdruecklichen Nutzerwunsch (reine Fehlerbehebung/
# Anpassung, daher nur die letzte Versionsstelle erhoeht): ALLE
# MQTT-Sensoren zeigen jetzt ein Verlaufsdiagramm (vorher nur die mit
# "display": "temperature"/"humidity"), und der komplette MQTT-Bereich
# im Einstellungen-Modus wurde vom bisherigen Einzel-Modal auf dieselbe
# inline Darstellung wie "Drucker verwalten"/"Raeume"/"Externe RTSP-
# Kameras" umgestellt - siehe UEBERGABE.md v2.5.1.
#
# v2.5.2: PATCH - Diagnose/Fehlerbehebung fuer den gemeldeten Fall
# "Status-Punkt bleibt bei einem Bambu-Drucker (A1 mini) dauerhaft rot,
# obwohl Kamera und Sensorwerte angezeigt werden": (1) MQTT-Verbindungs-
# versuche/-ergebnisse werden jetzt in der Konsole protokolliert
# (Praefix "[MK6-MQTT]", analog zu "[MK6-FFMPEG]"), damit sich eine
# abgelehnte Anmeldung von einem reinen Netzwerkproblem unterscheiden
# laesst; (2) die Temperaturanzeige zeigt jetzt einen Hinweis, wenn die
# Werte wegen fehlender Verbindung nicht mehr aktuell sind, statt
# stillschweigend die letzten bekannten Werte wie Live-Daten aussehen zu
# lassen - siehe UEBERGABE.md v2.5.2.
#
# v2.5.3: PATCH - Weiterfuehrende Diagnose fuer denselben A1-mini-Fall:
# Nutzer-Rueckmeldung mit [MK6-MQTT]-Log (v2.5.2) zeigt "Verbindung
# erfolgreich (rc=0)" gefolgt von "Verbindung unerwartet getrennt (rc=7)"
# - rc=7 ist in der verwendeten MQTT-Client-Bibliothek MQTT_ERR_CONN_LOST
# (ein unerwartet geschlossener Socket, KEINE vom Drucker gesendete
# regulaere Abmeldung und KEIN vom MQTT-Protokoll selbst definierter
# CONNACK-Code). Um ohne Spekulation einzugrenzen, OB der Abbruch sofort
# nach einer bestimmten Aktion (Subscribe auf "report"/"request"-Topic,
# Senden der "pushall"-Anfrage) oder erst nach Ablauf des Keepalive-
# Intervalls (30s) auftritt, wird jetzt (1) jeder dieser Schritte
# einzeln protokolliert und (2) beim Abbruch die Standzeit seit dem
# erfolgreichen Connect mit ausgegeben - siehe UEBERGABE.md v2.5.3.
#
# v2.5.4: PATCH - Nutzer-Rueckmeldung mit v2.5.3 zeigt reproduzierbar
# "Standzeit seit Connect: 0.0s" beim A1 mini - die Trennung (rc=7) folgt
# also SOFORT, nicht erst nach Ablauf des Keepalive-Intervalls. Als
# kontrollierter, einfach umkehrbarer Test wird das rein diagnostische
# Abo des eigenen "request"-Topics (siehe _on_connect()) jetzt fuer
# bambu_family=="a1" probeweise ausgesetzt, um einzugrenzen, ob genau
# dieses Subscribe die sofortige Trennung ausloest - essenzielle
# Funktionen (Status-Report-Abo, "pushall"-Anfrage) sind davon nicht
# betroffen. Siehe UEBERGABE.md v2.5.4 fuer Details und offene Fragen.
#
# v2.5.5: PATCH - Nutzer-Rueckmeldung bestaetigt den v2.5.4-Test: mit
# ausgesetztem Abo des "request"-Topics haelt die Verbindung zum A1 mini
# dauerhaft (Test UND Produktivbetrieb); ein Vergleichstest mit v2.2.19
# (vor Einfuehrung dieses Subscribes) bestaetigt zusaetzlich, dass die
# Drucker-Firmware selbst in Ordnung ist. Keine Code-Aenderung noetig -
# nur Kommentare/Log-Text/Dokumentation von "Experiment"/"probeweise" auf
# bestaetigten, dauerhaften Fix aktualisiert. Siehe UEBERGABE.md v2.5.5.
#
# v2.5.6: PATCH, auf ausdruecklichen Nutzerwunsch: ein eigenstaendiger
# (keinem Drucker zugeordneter) MQTT-Sensor mit "display": "humidity"
# zeigte sein Verlaufsdiagramm bisher in der Default-Farbe (temp-spark,
# rot) statt wie sein druckergebundenes Gegenstueck (siehe extraChip())
# in Blau (humidity-spark) - cardForStandaloneExtra() hat die Sparkline-
# Klasse schlicht nicht anhand von "display" gewaehlt. Fix: dieselbe
# Logik wie in extraChip() ergaenzt. Siehe UEBERGABE.md v2.5.6.
APP_VERSION = "2.33.1"

import os
import sys
import json
import ssl
import ipaddress
import socket
import struct
import shutil
import threading
import time
import uuid
import tempfile
import zipfile
import ftplib
import hashlib
import secrets
import re
import subprocess
import json
import xml.etree.ElementTree as ET
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime
from typing import Optional

from flask import Flask, jsonify, request, Response, render_template_string, redirect, send_file
from werkzeug.utils import secure_filename
import paho.mqtt.client as mqtt

# v2.2.8: Nutzer-gemeldet: die eigens fuer Fehlerdiagnose eingebauten
# print()-Konsolenzeilen (u. a. "[MK6] Druckstart angefordert: ...", seit
# v2.2.7) erschienen im OpenWrt-Systemlog (logread) eines per procd-
# Autostart betriebenen Routers ueberhaupt nicht, obwohl Flasks eigene
# Zugriffs-Logzeilen (GET /api/status usw.) zuverlaessig ankamen. Ursache
# (Python-Standardverhalten, keine Vermutung): schreibt ein Python-
# Programm auf eine Standardausgabe, die KEIN Terminal ist (z. B. weil
# procd sie in eine Pipe/den Log-Daemon umleitet), puffert Python
# `sys.stdout` standardmaessig BLOCKWEISE (mehrere KB) statt zeilenweise
# - print()-Aufrufe koennen dadurch lange im Puffer haengen bleiben, statt
# sofort geschrieben zu werden. Flasks Zugriffs-Log laeuft dagegen ueber
# das `logging`-Modul auf `sys.stderr`, das von dieser Umstellung nicht
# betroffen war und deshalb schon vorher zuverlaessig ankam. Fix: direkt
# beim Programmstart `sys.stdout`/`sys.stderr` explizit auf zeilenweise
# Pufferung umgestellt (`reconfigure()`, seit Python 3.7 verfuegbar) -
# betrifft ALLE bestehenden und kuenftigen print()-Diagnosezeilen im
# gesamten Programm, nicht nur die neuen aus v2.2.7, und aendert am
# Verhalten sonst nichts (nur WANN eine Zeile geschrieben wird, nicht WAS).
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except (AttributeError, ValueError):
    # z. B. wenn stdout/stderr umgeleitet und kein TextIOWrapper mehr ist
    # (kommt bei manchen eingebetteten/eingefrorenen Umgebungen vor) -
    # dann lieber ohne Zeilenpufferung weiterlaufen als abzustuerzen.
    pass


# ----------------------------------------------------------------------
# Pfade: Config liegt neben der EXE (bzw. neben app.py im Dev-Betrieb)
# ----------------------------------------------------------------------
def base_dir() -> str:
    if getattr(sys, "frozen", False):          # laeuft als PyInstaller-EXE
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


# v2.32.0: frei waehlbarer Speicherort fuer Druckdateien (Druckverlauf,
# Warteschlangen, FarmBot-Warteschlange). Leer = Ordner neben dem Programm
# (wie bisher). config.json, Materiallager und Farm-Layout bleiben immer
# neben dem Programm.
STORAGE_SUBDIRS = ("print_history", "print_queue", "farmbot_queue")
_STORAGE_DIR = ""
_storage_warned = False


def set_storage_dir(path) -> None:
    global _STORAGE_DIR
    _STORAGE_DIR = (path or "").strip() if isinstance(path, str) else ""


def files_root() -> str:
    """Wurzelordner fuer die Druckdateien: der gewaehlte Speicherort oder,
    wenn keiner gesetzt (oder nicht anlegbar) ist, base_dir()."""
    global _storage_warned
    if _STORAGE_DIR:
        try:
            os.makedirs(_STORAGE_DIR, exist_ok=True)
            if os.path.isdir(_STORAGE_DIR):
                return _STORAGE_DIR
        except Exception:
            pass
        if not _storage_warned:
            _storage_warned = True
            print(f"[MK6] Warnung: Speicherort {_STORAGE_DIR!r} ist nicht erreichbar - "
                  f"verwende vorübergehend den Programmordner.")
    return base_dir()


def _find_ftps_upload_helper():
    """Sucht nach einer separat mitgelieferten FtpsUploadHelper-exe im
    selben Ordner wie das Hauptprogramm. Siehe ausfuehrliche Begruendung
    bei PrinterConnection._ftps_upload_once() (v1.5.3): eine separate
    Helfer-exe statt eines Selbstaufrufs mit verstecktem Kommandozeilen-
    Flag, um Sicherheitssoftware-Heuristiken nicht zu triggern. Gibt
    None zurueck, wenn keine gefunden wird - der Aufrufer faellt dann
    auf den Selbstaufruf-Mechanismus zurueck (z. B. im Entwicklungs-
    betrieb ohne vorherigen Build der Helfer-exe)."""
    name = "FtpsUploadHelper.exe" if os.name == "nt" else "FtpsUploadHelper"
    candidate = os.path.join(base_dir(), name)
    return candidate if os.path.isfile(candidate) else None


def _find_ffmpeg_binary():
    """Sucht eine FFmpeg-Programmdatei fuer den RTSPS-Kamera-Stream der
    X1/P1/P2/H2/X2-Serie (siehe bambu_rtsp_mjpeg_generator(), v2.2.22).

    FFmpeg ist bewusst KEIN Python-Paket (es gibt dafuer keins - ein
    'pip install ffmpeg-python' o.ae. waere nur ein duenner Wrapper, der
    im Hintergrund trotzdem dieses eigenstaendige, in C geschriebene
    Programm braucht), sondern eine separate ausfuehrbare Datei. Analog
    zu _find_ftps_upload_helper() oben wird sie zuerst NEBEN der
    Haupt-exe gesucht - dorthin legt sie der GitHub-Actions-Workflow
    (build-exe.yml, v2.2.22) beim Bauen automatisch mit hinein, siehe
    dortiger Kommentar. Im Entwicklungsbetrieb (direkter Start per
    "python3 app.py", keine gebaute exe) wird zusaetzlich auf eine
    bereits separat installierte, ueber PATH erreichbare ffmpeg-
    Installation zurueckgegriffen (z. B. per Paketmanager installiert) -
    das ist reine Entwickler-Bequemlichkeit, am Ausgelieferten Verhalten
    (gebuendeltes FFmpeg neben der exe) aendert das nichts.

    Gibt None zurueck, wenn nichts gefunden wird - der Aufrufer zeigt
    dann eine klare Fehlermeldung statt eines kryptischen Absturzes."""
    name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    candidate = os.path.join(base_dir(), name)
    if os.path.isfile(candidate):
        return candidate
    return shutil.which("ffmpeg")


CONFIG_PATH = os.path.join(base_dir(), "config.json")
LOCK = threading.Lock()

# v2.2.21: nach oben vorgezogen (war urspruenglich erst nach DEFAULT_CONFIG
# definiert), damit DEFAULT_CONFIG unten direkt darauf verweisen kann statt
# den Wert 30 ein zweites Mal hart zu codieren.
PRINT_HISTORY_MAX_JOBS = 30  # Standardwert, ueber config.json ueberschreibbar (siehe _resolve_history_max_jobs())

DEFAULT_CONFIG = {
    "server": {
        "host": "0.0.0.0",
        "port": 8000
    },
    "preform_server": "http://localhost:44388",
    # v2.8.0: Oberflaechensprache (siehe SUPPORTED_LANGUAGES weiter unten
    # und den Abschnitt "Mehrsprachigkeit" in UEBERGABE.md) - "de" als
    # Standardwert, damit bestehende config.json-Dateien ohne dieses Feld
    # (siehe load_config()-Migration) unveraendert auf Deutsch weiterlaufen.
    "language": "de",
    # v2.2.21: ueber config.json einstellbar (siehe _resolve_history_max_jobs()
    # und README Abschnitt 3) - Standardwert unveraendert wie zuvor fest
    # codiert (PRINT_HISTORY_MAX_JOBS = 30).
    "history_max_jobs": PRINT_HISTORY_MAX_JOBS,
    "extras_mqtt": {
        "enabled": False,
        "host": "",
        "port": 1883,
        "username": "",
        "password": "",
        "tls": False
    },
    # v2.3.0: Raeume/Gruppen (siehe DashboardApp.add_group() etc.) - jede
    # Gruppe nur {"id","name","order"}, die Zuordnung eines Druckers zu
    # einer Gruppe steht beim jeweiligen Drucker selbst ("group_id",
    # siehe load_config()-Migration unten), nicht umgekehrt bei der
    # Gruppe - vermeidet zwei Quellen der Wahrheit fuer dieselbe Relation.
    "groups": [],
    # v2.3.0: frei benennbare, vom Drucker UNABHAENGIGE RTSP(S)-Kameras
    # (z. B. eine Raumuebersichtskamera) - siehe DashboardApp.
    # add_rtsp_camera()/generic_rtsp_mjpeg_generator().
    "rtsp_cameras": [],
    # v2.5.0: MQTT-Sensoren/Schalter, die KEINEM Drucker zugeordnet sind
    # (z. B. ein Raumthermometer) - vorher musste jeder Sensor/Schalter
    # zwingend an einen bestehenden Drucker haengen ("extras" je Drucker),
    # siehe DashboardApp.add_standalone_extra()/README Abschnitt 8.
    "standalone_extras": [],
    "printers": [],
    # v2.6.0: eigenstaendige Druckauftrags-Warteschlangen mit automatischer
    # Terminierung und Drucker-Zuweisung - siehe DashboardApp.add_farmbot()
    # und den Abschnitt "FarmBot" weiter unten.
    "farmbots": []
}

FORMLABS_TYPES = ("formlabs", "formlabs_wash", "formlabs_cure")
# Alle Creality-"Versionen" nutzen technisch dieselbe Anbindung (Moonraker-
# API, siehe CrealityConnection) - die verschiedenen Typwerte dienen nur
# der Beschriftung/Auswahl im Formular, nicht einer unterschiedlichen
# technischen Anbindung.
CREALITY_TYPES = ("creality_k1", "creality_k1c", "creality_k1max", "creality_k1se", "creality_other")
GLOBAL_QUEUE_KEY = "__global__"  # v2.16.0: Schluessel der globalen Warteschlange im PrintQueueStore
KNOWN_TYPES = ("bambu",) + FORMLABS_TYPES + ("octoprint",) + CREALITY_TYPES + ("ultimaker",)

# v2.6.0: FarmBot unterstuetzt bewusst nur Druckertypen, fuer die bereits
# ein automatisierter Upload+Druckstart ohne Nutzer-Interaktion am
# Drucker selbst existiert (siehe prepare_print_job()/send_ultimaker_
# print_now()) - OctoPrint und Creality/Klipper haben aktuell KEINEN
# solchen Pfad (nur manuelle Bedienung), waeren also fuer eine
# automatische Warteschlange nicht sinnvoll nutzbar. Siehe UEBERGABE.md
# v2.6.0 fuer die bewusste Entscheidung, das vorerst NICHT zusaetzlich
# nachzuruesten.
FARMBOT_MANUFACTURERS = ("bambu", "ultimaker")

# v2.8.0: Mehrsprachigkeit - die eigentlichen Uebersetzungen liegen
# vollstaendig im Frontend (siehe I18N-Objekt im <script>-Block von
# INDEX_HTML); das Backend kennt nur die gueltigen Sprachcodes zur
# Validierung von config.json/PUT /api/settings. Server-Fehlermeldungen
# (jsonify({"error": ...})) bleiben bewusst auf Deutsch - siehe
# UEBERGABE.md v2.8.0 fuer die Begruendung dieser Abgrenzung.
SUPPORTED_LANGUAGES = ("de", "en", "fr", "es", "zh", "ja", "tr")

# v2.8.0: True, solange seit dem Start dieses Prozesses noch KEINE
# config.json existierte (vor dem allerersten load_config()-Aufruf unten)
# UND seitdem noch keine Einstellung gespeichert wurde - siehe
# get_settings()/update_language() sowie den Sprachauswahl-Dialog, der
# serverseitig genau in diesem Fall beim Oeffnen der Seite als Erstes
# angezeigt werden soll (auf ausdruecklichen Nutzerwunsch). Wird beim
# ersten erfolgreichen PUT /api/settings wieder auf False gesetzt, damit
# der Dialog in diesem Prozess danach nicht erneut erscheint.
CONFIG_WAS_FRESH = False


# ----------------------------------------------------------------------
# MK6 NEUES FEATURE: Druckauftrags-Verlauf pro Drucker
#
# Fuer JEDEN im Dashboard angelegten Drucker (unabhaengig vom Typ) wird
# automatisch ein eigener Ordner neben der exe/dem Skript angelegt
# (siehe base_dir()), in dem die zuletzt ueber das Dashboard an ihn
# GESENDETEN Druckauftraege abgelegt werden - Datei, Zeitstempel und
# (falls extrahierbar) ein Vorschaubild. Tatsaechlich befuellt wird der
# Verlauf aktuell nur fuer Druckertypen, die ueberhaupt Druckauftraege
# per Drag & Drop senden koennen (Bambu Lab, Ultimaker - siehe
# DashboardApp.start_confirm_print_job()/send_ultimaker_print_now());
# fuer alle anderen Typen bleibt der angelegte Ordner leer, das
# Untermenue zeigt dann "noch keine Druckauftraege" an. Der Ordner wird
# bewusst bereits beim Anlegen/Start jedes Druckers erzeugt (nicht erst
# beim ersten Druck), damit er zuverlaessig vorhanden ist, sobald der
# Nutzer manuell hineinschauen moechte.
#
# v2.2.21: die maximale Anzahl aufbewahrter Eintraege pro Drucker ist
# jetzt ueber "history_max_jobs" in config.json einstellbar (Zahl, oder
# null/"unendlich" fuer unbegrenzt) - PRINT_HISTORY_MAX_JOBS (oben, vor
# DEFAULT_CONFIG definiert) ist dabei nur noch der Standardwert, falls
# das Feld in config.json fehlt. Siehe _resolve_history_max_jobs().
# ----------------------------------------------------------------------

# MK6 v1.2.0: Zustaende, in denen ein Drucker als "beschaeftigt" gilt (ein
# Druckauftrag belegt gerade den Druckraum) - dieselbe Zustandsmenge wie
# stateClass() im Frontend fuer den "running"/"paused"-Badge verwendet,
# hier aber fuer eine Backend-Entscheidung: neue Druckauftraege werden in
# diesem Zustand NICHT an den Drucker geschickt, sondern in dessen
# Warteschlange gelegt (siehe PrintQueueStore, DashboardApp.
# is_printer_busy()/enqueue_upload()/start_next_queued_print()). PAUSE/
# PAUSED zaehlt bewusst mit dazu - der vorherige Auftrag ist dann noch
# nicht abgeschlossen, der Druckraum also weiterhin belegt.
PRINTER_BUSY_STATES = {
    "RUNNING", "PRINTING", "WASHING", "CURING", "BUSY", "OPERATIONAL",
    "PAUSE", "PAUSED",
}

# v2.0.1: Fuer Bambu Lab reicht "nicht in PRINTER_BUSY_STATES" allein NICHT
# aus, um die Warteschlange fortzusetzen ("Druckraum leer") - dazwischen
# liegende Uebergangszustaende wie z. B. "PREPARE"/"SLICING" (Drucker
# bereitet bereits den naechsten, ihm intern bekannten Vorgang vor bzw.
# raeumt noch auf) sind zwar nicht in PRINTER_BUSY_STATES, aber ebenfalls
# NICHT "fertig". DashboardApp.is_ready_for_next_print() verlangt bei
# Bambu deshalb EXPLIZIT einen dieser Zustaende: "FINISH" (Druck soeben
# abgeschlossen), "IDLE" (Drucker war zuvor gar nicht am Drucken - z. B.
# frisch gestarteter/verbundener Drucker mit bereits vorbefuellter
# Warteschlange) oder "FAILED" (Druck abgebrochen/fehlgeschlagen - seit
# v2.1.1: der Druckraum ist dann GENAUSO frei wie nach "FINISH", der
# Nutzer muss nur wie gewohnt selbst pruefen/aufraeumen, bevor er
# "Druckraum leer" klickt. Ohne diesen Zustand blieb die Warteschlange
# nach einem fehlgeschlagenen Druck dauerhaft blockiert, da der Drucker
# in "FAILED" verharrt, bis der naechste Druckauftrag gestartet wird -
# ein tatsaechlicher Bug, kein Uebergangszustand wie "PREPARE"/"SLICING").
BAMBU_READY_FOR_NEXT_STATES = {"FINISH", "IDLE", "FAILED"}


def _extract_thumbnail(local_path: str, filename: str):
    """Versucht, ein Vorschaubild fuer einen Verlaufseintrag zu gewinnen.
    Rein informativ (siehe PrintHistoryStore) - liefert bewusst None statt
    eine Ausnahme zu werfen, wenn nichts Passendes gefunden wird.

    Bambu (.gcode.3mf, ein ZIP-Container): Bambu Studio/OrcaSlicer legen
    dort ein Plate-Vorschaubild ab, ueblicherweise unter
    "Metadata/plate_1.png" (Plate 1 - dieses Dashboard druckt immer
    "Metadata/plate_1.gcode", siehe PrinterConnection._request_print()),
    bei manchen Slicer-/Profilversionen alternativ unter
    "Metadata/top_1.png". Community-Tools, die dieselben .gcode.3mf-
    Dateien auswerten, nutzen dieselben Pfade zur Anzeige einer
    Druckvorschau - keine geratenen Felder.

    Ultimaker (.gcode, reiner Cura-Textexport): anders als beim klar
    dokumentierten ZIP-Format von Bambu gibt es fuer eingebettete
    Vorschaubilder in .gcode-Kommentaren keine einheitlich verifizierte
    Struktur ueber alle Cura-Versionen/Profile hinweg. Es wird deshalb
    bewusst KEIN Versuch unternommen, hier zu raten - Eintraege ohne
    Bild zeigen im Verlauf stattdessen ein generisches Datei-Icon, das
    ist kein Fehler."""
    lower = filename.lower()
    if lower.endswith(".gcode.3mf"):
        try:
            with zipfile.ZipFile(local_path) as zf:
                names = zf.namelist()
                for cand in ("Metadata/plate_1.png", "Metadata/top_1.png"):
                    if cand in names:
                        return zf.read(cand)
                # Fallback: irgendein Plate-Vorschaubild, falls die
                # bekannten Namen nicht passen (z. B. abweichende
                # Plate-Nummer bei aelteren/neueren Slicer-Versionen).
                for n in names:
                    if n.startswith("Metadata/plate_") and n.lower().endswith(".png"):
                        return zf.read(n)
        except Exception:
            return None
    return None


# v2.2.14: geschaetzte Druckzeit fuer Verlaufs-/Warteschlangeneintraege
# (siehe README Abschnitt 3h/3j sowie UEBERGABE.md). Rein informativ, wie
# schon bei _extract_thumbnail() oben - ein Fehlschlag liefert bewusst
# None statt eine Ausnahme, der Eintrag wird dadurch nicht ungueltig.
_CURA_TIME_RE = re.compile(rb"^\s*;\s*TIME\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*$", re.MULTILINE)
_CURA_TIME_SCAN_BYTES = 65536  # das Zeitkommentar steht bei Cura im Kopfbereich


def _extract_print_duration_seconds(local_path: str, filename: str):
    """Versucht, die vom Slicer geschaetzte Druckzeit (in Sekunden) aus
    der Datei zu lesen. Rein informativ (siehe PrintHistoryStore/
    PrintQueueStore) - liefert None statt einer Ausnahme, wenn nichts
    Passendes gefunden wird.

    Bambu (.gcode.3mf): "Metadata/slice_info.config" (dieselbe XML-Datei,
    die bereits fuer die Filamentzuordnung ausgewertet wird, siehe
    _parse_plate1_used_filament_indices()) enthaelt pro <plate> ein
    <metadata key="prediction" value="..."/> - dokumentiert als
    geschaetzte Druckzeit in SEKUNDEN fuer diese Plate (Community-
    dokumentiertes 3mf-Format, siehe UEBERGABE.md). Es wird gezielt die
    Plate mit index=1 verwendet (dieselbe, die das Dashboard tatsaechlich
    druckt, siehe PrinterConnection._request_print()).

    Ultimaker (.gcode, Cura-Export): Cura schreibt im Kopfbereich des
    gcode unabhaengig von der gewaehlten Gcode-Variante eine Zeile
    ";TIME:<sekunden>" (die von CuraEngine berechnete Gesamtdruckzeit,
    von der zeilenweisen ";TIME_ELAPSED:..."-Fortschrittsangabe
    innerhalb des Codes zu unterscheiden). Es werden defensiv nur die
    ersten 64 KB der Datei durchsucht (der Kommentar steht im
    Kopfbereich, ein voller Scan waere bei grossen Dateien unnoetig
    teuer) - wird dort nichts gefunden, wird NICHT im gesamten Rest der
    Datei weitergesucht, sondern None zurueckgegeben (kein Ratefeld)."""
    lower = filename.lower()
    if lower.endswith(".gcode.3mf"):
        try:
            with zipfile.ZipFile(local_path) as zf:
                with zf.open("Metadata/slice_info.config") as f:
                    root = ET.parse(f).getroot()
        except Exception:
            return None
        for plate in root.findall("plate"):
            index_val = None
            prediction_val = None
            for meta in plate.findall("metadata"):
                key = meta.get("key")
                if key == "index":
                    index_val = meta.get("value")
                elif key == "prediction":
                    prediction_val = meta.get("value")
            if index_val == "1" and prediction_val is not None:
                try:
                    return int(round(float(prediction_val)))
                except (TypeError, ValueError):
                    return None
        return None
    if lower.endswith(".gcode"):
        try:
            with open(local_path, "rb") as f:
                head = f.read(_CURA_TIME_SCAN_BYTES)
        except Exception:
            return None
        m = _CURA_TIME_RE.search(head)
        if not m:
            return None
        try:
            return int(round(float(m.group(1))))
        except (TypeError, ValueError):
            return None
    return None


def _format_duration_hm(seconds):
    """Formatiert Sekunden als 'Xh Ymin'-Kurzform fuers Backend-Logging
    (das Frontend formatiert dieselben Rohsekunden fuer die Anzeige
    unabhaengig selbst, siehe formatDuration() im <script>-Block)."""
    if seconds is None:
        return "unbekannt"
    total_min = max(0, int(round(seconds / 60)))
    h, m = divmod(total_min, 60)
    return f"{h}h {m}min" if h else f"{m}min"


class PrintHistoryStore:
    """Verwaltet pro Drucker einen eigenen Ordner mit den zuletzt ueber
    das Dashboard an ihn gesendeten Druckauftraegen, damit sie spaeter
    ueber das Untermenue der jeweiligen Drucker-Kachel eingesehen,
    erneut gestartet oder aus dem Zwischenspeicher geloescht werden
    koennen (siehe Kommentarblock oberhalb dieser Klasse).

    Ablage: "<Ordner der exe/des Skripts>/print_history/<drucker_id>/"
    (siehe base_dir()). Jeder Eintrag besteht aus bis zu zwei Dateien
    mit gemeinsamem "<job_id>"-Praefix im jeweiligen Drucker-Ordner:
      <job_id><endung>  - die urspruenglich gesendete Datei (".gcode.3mf"
                          bzw. ".gcode"), unveraendert - wird bei
                          "Erneut drucken" wiederverwendet (siehe
                          DashboardApp.reprint_from_history())
      <job_id>.png      - optionales Vorschaubild (siehe
                          _extract_thumbnail() oben); fehlt, wenn keins
                          gefunden/extrahiert werden konnte
    plus EINEM gemeinsamen "index.json" je Drucker-Ordner (Liste aller
    Eintraege, neueste zuerst)."""

    # v2.2.21: Instanz-Attribut statt fester Klassenkonstante - wird beim
    # Anlegen aus config.json ("history_max_jobs") gespeist, siehe
    # _resolve_history_max_jobs(). None bedeutet "kein Limit".
    def __init__(self, max_jobs_per_printer: Optional[int] = PRINT_HISTORY_MAX_JOBS):
        self._lock = threading.Lock()
        self.max_jobs_per_printer = max_jobs_per_printer

    def dir_for(self, printer_id: str) -> str:
        d = os.path.join(files_root(), "print_history", printer_id)
        os.makedirs(d, exist_ok=True)
        return d

    def ensure_dir(self, printer_id: str) -> None:
        self.dir_for(printer_id)

    def _index_path(self, printer_id: str) -> str:
        return os.path.join(self.dir_for(printer_id), "index.json")

    def _load_index(self, printer_id: str) -> list:
        path = self._index_path(printer_id)
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_index(self, printer_id: str, entries: list) -> None:
        path = self._index_path(printer_id)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entries, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)

    def list_entries(self, printer_id: str) -> list:
        with self._lock:
            return self._load_index(printer_id)

    def get_entry(self, printer_id: str, job_id: str):
        for e in self.list_entries(printer_id):
            if e.get("job_id") == job_id:
                return e
        return None

    def add_entry(self, printer_id: str, local_path: str, filename: str):
        """Kopiert die soeben gesendete Datei in den Verlaufsordner des
        Druckers, versucht ein Vorschaubild zu extrahieren (best effort)
        und traegt den neuen Eintrag ganz oben (neuester zuerst) in
        index.json ein. Entfernt anschliessend die aeltesten Eintraege
        ueber MAX_JOBS_PER_PRINTER hinaus (samt Dateien) - der Ordner
        waechst dadurch nicht unbegrenzt. Ein Fehler hier wird bewusst
        nur geloggt (still verworfen) - der Verlauf ist ein
        Komfortfeature, ein Problem dabei darf einen bereits erfolgreich
        gestarteten Druck nicht nachtraeglich als Fehler erscheinen
        lassen."""
        try:
            job_id = uuid.uuid4().hex
            job_dir = self.dir_for(printer_id)
            ext = ".gcode.3mf" if filename.lower().endswith(".gcode.3mf") else (os.path.splitext(filename)[1] or ".job")
            stored_path = os.path.join(job_dir, f"{job_id}{ext}")
            shutil.copyfile(local_path, stored_path)

            has_image = False
            try:
                thumb = _extract_thumbnail(local_path, filename)
                if thumb:
                    with open(os.path.join(job_dir, f"{job_id}.png"), "wb") as f:
                        f.write(thumb)
                    has_image = True
            except Exception:
                has_image = False

            try:
                duration_sec = _extract_print_duration_seconds(local_path, filename)
            except Exception:
                duration_sec = None

            entry = {
                "job_id": job_id,
                "filename": filename,
                "file_ext": ext,
                "sent_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "has_image": has_image,
                "duration_sec": duration_sec,
            }
            with self._lock:
                entries = self._load_index(printer_id)
                entries.insert(0, entry)
                # v2.2.21: self.max_jobs_per_printer kann jetzt None sein
                # ("unendlich", siehe _resolve_history_max_jobs()) - ACHTUNG,
                # kein simples entries[self.max_jobs_per_printer:] mehr
                # moeglich: Python wertet "liste[None:]" als "liste[:]" (die
                # GESAMTE Liste), nicht als "nichts" - das haette bei
                # "unendlich" versehentlich ALLE Eintraege als "removed"
                # markiert und ihre Dateien geloescht, obwohl sie im Index
                # behalten werden sollten. Deshalb der explizite Fall.
                if self.max_jobs_per_printer is None:
                    removed = []
                else:
                    removed = entries[self.max_jobs_per_printer:]
                    entries = entries[:self.max_jobs_per_printer]
                self._save_index(printer_id, entries)
            for old in removed:
                self._delete_files(printer_id, old)
            return entry
        except Exception:
            return None

    def get_job_file_path(self, printer_id: str, job_id: str):
        entry = self.get_entry(printer_id, job_id)
        if not entry:
            return None, None
        path = os.path.join(self.dir_for(printer_id), f"{job_id}{entry['file_ext']}")
        return (path, entry["filename"]) if os.path.exists(path) else (None, None)

    def get_thumbnail_path(self, printer_id: str, job_id: str):
        entry = self.get_entry(printer_id, job_id)
        if not entry or not entry.get("has_image"):
            return None
        path = os.path.join(self.dir_for(printer_id), f"{job_id}.png")
        return path if os.path.exists(path) else None

    def delete_entry(self, printer_id: str, job_id: str) -> bool:
        with self._lock:
            entries = self._load_index(printer_id)
            match = next((e for e in entries if e.get("job_id") == job_id), None)
            if not match:
                return False
            entries = [e for e in entries if e.get("job_id") != job_id]
            self._save_index(printer_id, entries)
        self._delete_files(printer_id, match)
        return True

    def _delete_files(self, printer_id: str, entry: dict) -> None:
        job_dir = self.dir_for(printer_id)
        job_id = entry.get("job_id")
        for suffix in (entry.get("file_ext", ".job"), ".png"):
            try:
                os.remove(os.path.join(job_dir, f"{job_id}{suffix}"))
            except Exception:
                pass

    def touch_entry(self, printer_id: str, job_id: str) -> bool:
        """MK6 v1.2.0: Aktualisiert einen BESTEHENDEN Verlaufseintrag auf
        "jetzt gesendet" und verschiebt ihn an die oberste (=neueste)
        Stelle, OHNE einen zusaetzlichen Eintrag anzulegen oder Dateien
        erneut zu kopieren. Wird verwendet, wenn ein bereits im Verlauf
        vorhandener Auftrag ERNEUT an DENSELBEN Drucker gesendet wird
        (direktes "Erneut drucken" oder ueber die Warteschlange mit
        gesetztem history_ref) - ohne dies wuerde derselbe Druckauftrag ein
        zweites Mal in der Liste auftauchen (siehe DashboardApp.
        _record_history_after_send())."""
        with self._lock:
            entries = self._load_index(printer_id)
            match = next((e for e in entries if e.get("job_id") == job_id), None)
            if not match:
                return False
            match["sent_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            entries = [e for e in entries if e.get("job_id") != job_id]
            entries.insert(0, match)
            self._save_index(printer_id, entries)
        return True


# ----------------------------------------------------------------------
# MK6 v1.2.0 NEUES FEATURE: Warteschlange je Drucker - wird beim
# Hochladen eines Druckauftrags befuellt, wenn der Ziel-Drucker gerade
# beschaeftigt ist (siehe PRINTER_BUSY_STATES/DashboardApp.
# is_printer_busy()), statt den Auftrag sofort zu senden. Der Nutzer kann
# die Warteschlange einsehen, umsortieren, Eintraege loeschen, manuell
# weitere Auftraege (auch aus dem Verlauf, auch fuer einen ANDEREN
# Drucker) hinzufuegen, und nach Fertigstellung des laufenden Drucks per
# Schaltflaeche ("Druckraum leer") den jeweils aeltesten Auftrag an den
# Drucker senden lassen. Siehe README Abschnitt 3j und UEBERGABE.md
# Abschnitt 5 fuer die vollstaendige Beschreibung.
# ----------------------------------------------------------------------
class PrintQueueStore:
    """Verwaltet pro Drucker eine Warteschlange noch nicht gesendeter
    Druckauftraege. Ablage-Struktur bewusst identisch zu
    PrintHistoryStore (job_id-Praefix je Datei + ein gemeinsames
    index.json je Drucker-Ordner), mit EINEM wichtigen Unterschied in der
    Reihenfolge: neue Eintraege werden hier am ENDE der Liste angehaengt
    (nicht vorne eingefuegt wie beim Verlauf), so dass Position 0 immer
    der AELTESTE und damit naechste zu druckende Auftrag ist - passend
    zur gewuenschten Anzeige-Reihenfolge "aeltester/naechster zuerst".

    Jeder Eintrag kann optional ein "history_ref"-Feld tragen
    ({"printer_id":..., "job_id":...}), gesetzt, wenn der Auftrag
    urspruenglich aus einem Verlaufseintrag stammt (Reprint waehrend der
    Zieldrucker beschaeftigt war, oder bewusst per "In Warteschlange
    legen"/"Zuweisen" aus dem Verlauf hinzugefuegt). Beim tatsaechlichen
    Senden wertet DashboardApp._record_history_after_send() dieses Feld
    aus, damit derselbe Auftrag nicht doppelt im Verlauf auftaucht.

    Ablage: "<Ordner der exe/des Skripts>/print_queue/<drucker_id>/".

    v2.6.0: `root` waehlt den obersten Ablageordner (Default weiterhin
    "print_queue", unveraendertes Verhalten fuer alle bestehenden
    Aufrufer) - FarmBot (siehe DashboardApp.farmbot_queue) nutzt eine
    ZWEITE, unabhaengige Instanz mit `root="farmbot_queue"` und FarmBot-
    IDs statt Drucker-IDs als Schluessel, um dieselbe bereits getestete
    Ablage-/Index-/Dauer-Schaetzungs-Logik (inkl. _extract_print_
    duration_seconds()) ohne Code-Duplizierung wiederzuverwenden, ohne
    mit echten Drucker-Warteschlangen im selben Ordner zu kollidieren."""

    def __init__(self, root: str = "print_queue"):
        self._lock = threading.Lock()
        self._root = root

    def dir_for(self, printer_id: str) -> str:
        d = os.path.join(files_root(), self._root, printer_id)
        os.makedirs(d, exist_ok=True)
        return d

    def ensure_dir(self, printer_id: str) -> None:
        self.dir_for(printer_id)

    def _index_path(self, printer_id: str) -> str:
        return os.path.join(self.dir_for(printer_id), "index.json")

    def _load_index(self, printer_id: str) -> list:
        path = self._index_path(printer_id)
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_index(self, printer_id: str, entries: list) -> None:
        path = self._index_path(printer_id)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entries, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)

    def list_entries(self, printer_id: str) -> list:
        """Aeltester (=naechster) Auftrag zuerst - siehe Klassenkommentar."""
        with self._lock:
            return self._load_index(printer_id)

    def get_entry(self, printer_id: str, job_id: str):
        for e in self.list_entries(printer_id):
            if e.get("job_id") == job_id:
                return e
        return None

    def add_entry(self, printer_id: str, local_path: str, filename: str, history_ref: dict = None):
        """Kopiert `local_path` in den Warteschlangen-Ordner (das Original
        wird hier NICHT geloescht/verschoben - das entscheidet die
        aufrufende Stelle, siehe DashboardApp.enqueue_upload() vs.
        reprint_from_history()) und haengt den neuen Eintrag am ENDE der
        Liste an. Best effort wie PrintHistoryStore.add_entry() - ein
        Fehler wird nur geloggt (still verworfen), damit ein bereits
        erfolgreich hochgeladenes/laufendes Verhalten nicht nachtraeglich
        als Fehler erscheint."""
        try:
            job_id = uuid.uuid4().hex
            job_dir = self.dir_for(printer_id)
            ext = ".gcode.3mf" if filename.lower().endswith(".gcode.3mf") else (os.path.splitext(filename)[1] or ".job")
            stored_path = os.path.join(job_dir, f"{job_id}{ext}")
            shutil.copyfile(local_path, stored_path)

            has_image = False
            try:
                thumb = _extract_thumbnail(local_path, filename)
                if thumb:
                    with open(os.path.join(job_dir, f"{job_id}.png"), "wb") as f:
                        f.write(thumb)
                    has_image = True
            except Exception:
                has_image = False

            try:
                duration_sec = _extract_print_duration_seconds(local_path, filename)
            except Exception:
                duration_sec = None

            entry = {
                "job_id": job_id,
                "filename": filename,
                "file_ext": ext,
                "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "has_image": has_image,
                "history_ref": history_ref,
                "duration_sec": duration_sec,
            }
            with self._lock:
                entries = self._load_index(printer_id)
                entries.append(entry)
                self._save_index(printer_id, entries)
            return entry
        except Exception:
            return None

    def get_job_file_path(self, printer_id: str, job_id: str):
        entry = self.get_entry(printer_id, job_id)
        if not entry:
            return None, None
        path = os.path.join(self.dir_for(printer_id), f"{job_id}{entry['file_ext']}")
        return (path, entry["filename"]) if os.path.exists(path) else (None, None)

    def get_thumbnail_path(self, printer_id: str, job_id: str):
        entry = self.get_entry(printer_id, job_id)
        if not entry or not entry.get("has_image"):
            return None
        path = os.path.join(self.dir_for(printer_id), f"{job_id}.png")
        return path if os.path.exists(path) else None

    def delete_entry(self, printer_id: str, job_id: str) -> bool:
        with self._lock:
            entries = self._load_index(printer_id)
            match = next((e for e in entries if e.get("job_id") == job_id), None)
            if not match:
                return False
            entries = [e for e in entries if e.get("job_id") != job_id]
            self._save_index(printer_id, entries)
        self._delete_files(printer_id, match)
        return True

    def reorder(self, printer_id: str, ordered_job_ids: list) -> bool:
        """Setzt eine vollstaendig neue Reihenfolge (z. B. nach Verschieben
        eines Eintrags per Pfeil-Buttons im Frontend). `ordered_job_ids`
        muss GENAU dieselbe Menge an job_ids enthalten wie die aktuelle
        Warteschlange, sonst wird NICHTS geaendert - verhindert, dass ein
        veralteter/unvollstaendiger Reorder-Request (z. B. zwei Browser-
        Tabs gleichzeitig offen) Eintraege verliert."""
        with self._lock:
            entries = self._load_index(printer_id)
            by_id = {e.get("job_id"): e for e in entries}
            if set(by_id.keys()) != set(ordered_job_ids) or len(ordered_job_ids) != len(entries):
                return False
            new_entries = [by_id[jid] for jid in ordered_job_ids]
            self._save_index(printer_id, new_entries)
        return True

    def _delete_files(self, printer_id: str, entry: dict) -> None:
        job_dir = self.dir_for(printer_id)
        job_id = entry.get("job_id")
        for suffix in (entry.get("file_ext", ".job"), ".png"):
            try:
                os.remove(os.path.join(job_dir, f"{job_id}{suffix}"))
            except Exception:
                pass


def load_config() -> dict:
    global CONFIG_WAS_FRESH
    if not os.path.exists(CONFIG_PATH):
        # v2.8.0: merken, dass config.json beim Start dieses Prozesses
        # noch nicht existierte - siehe CONFIG_WAS_FRESH/get_settings().
        CONFIG_WAS_FRESH = True
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    cfg.setdefault("server", DEFAULT_CONFIG["server"])
    cfg.setdefault("preform_server", DEFAULT_CONFIG["preform_server"])
    # v2.8.0: ungueltiger/fehlender Sprachcode faellt defensiv auf Deutsch
    # zurueck (unveraendertes Verhalten fuer bestehende config.json-Dateien
    # ohne dieses Feld).
    if cfg.get("language") not in SUPPORTED_LANGUAGES:
        cfg["language"] = DEFAULT_CONFIG["language"]
    cfg.setdefault("history_max_jobs", DEFAULT_CONFIG["history_max_jobs"])
    cfg.setdefault("storage_dir", "")  # v2.32.0
    cfg.setdefault("extras_mqtt", json.loads(json.dumps(DEFAULT_CONFIG["extras_mqtt"])))
    cfg.setdefault("groups", [])
    cfg.setdefault("rtsp_cameras", [])
    cfg.setdefault("standalone_extras", [])
    cfg.setdefault("printers", [])
    cfg.setdefault("farmbots", [])  # v2.6.0, siehe DashboardApp-Abschnitt "FarmBot"
    # v2.3.0: bestehende config.json-Dateien (vor Einfuehrung von Raeumen/
    # Reihenfolge) haben weder "group_id" noch "order" je Drucker/Gruppe/
    # Kamera - hier defensiv ergaenzt, damit aeltere Konfigurationen ohne
    # manuellen Eingriff weiterlaufen (additiv, wie im ganzen Projekt
    # ueblich). "order" wird anhand der bisherigen Listenreihenfolge in
    # config.json vergeben, damit sich an der bisher gezeigten Reihenfolge
    # durch das Update selbst nichts aendert.
    for idx, p in enumerate(cfg["printers"]):
        p.setdefault("extras", [])
        if p.get("type") == "bambu":
            p.setdefault("bambu_family", "x1")
        p.setdefault("group_id", None)
        p.setdefault("order", idx)
    for idx, g in enumerate(cfg["groups"]):
        g.setdefault("order", idx)
    for idx, c in enumerate(cfg["rtsp_cameras"]):
        c.setdefault("order", idx)
        # v2.4.0: Anmeldedaten und Raum-Zuordnung - siehe add_rtsp_camera().
        c.setdefault("username", "")
        c.setdefault("password", "")
        c.setdefault("group_id", None)
    for idx, e in enumerate(cfg["standalone_extras"]):
        e.setdefault("order", idx)
        e.setdefault("group_id", None)
    # v2.6.0: siehe add_farmbot() fuer die Bedeutung der einzelnen Felder.
    for idx, fb in enumerate(cfg["farmbots"]):
        fb.setdefault("order", idx)
        fb.setdefault("enabled", True)
        fb.setdefault("name_suffix", "")
        fb.setdefault("manufacturer", "bambu")
        if fb["manufacturer"] == "bambu":
            fb.setdefault("bambu_family", "x1")
        fb.setdefault("work_start", "08:00")
        fb.setdefault("work_end", "18:00")
        fb.setdefault("max_queue_days", 3)
    return cfg


# v2.2.21: siehe README Abschnitt 3 und Kommentar bei PRINT_HISTORY_MAX_JOBS.
# "history_max_jobs" in config.json darf sein:
#   - eine positive ganze Zahl  -> genau dieses Limit je Drucker
#   - 0, null ODER der String "unendlich" (Gross-/Kleinschreibung egal)
#     -> KEIN Limit, der Verlauf waechst unbegrenzt (Nutzer ist dafuer
#     selbst verantwortlich, den Ordner "print_history/" im Auge zu
#     behalten - siehe README)
# Jeder andere Wert (negative Zahl, Text, der nicht "unendlich" ist, ...)
# gilt als ungueltig: faellt defensiv auf PRINT_HISTORY_MAX_JOBS zurueck,
# statt entweder zu raten oder den Verlauf kaputtzumachen - wird EINMALIG
# beim Start geloggt, damit ein Tippfehler in config.json auffaellt statt
# still ignoriert zu werden.
_history_max_jobs_warned = False


def _resolve_history_max_jobs(raw_value) -> Optional[int]:
    """Wandelt den rohen "history_max_jobs"-Wert aus config.json in ein
    fuer PrintHistoryStore nutzbares Ergebnis um: None bedeutet "kein
    Limit", eine positive Zahl das tatsaechliche Limit. Siehe
    Kommentarblock oberhalb dieser Funktion fuer die akzeptierten
    Werte."""
    global _history_max_jobs_warned
    if raw_value is None:
        return None
    if isinstance(raw_value, str) and raw_value.strip().lower() == "unendlich":
        return None
    if isinstance(raw_value, bool):
        pass  # bool ist in Python eine int-Unterklasse - bewusst wie unten als ungueltig behandeln
    elif isinstance(raw_value, int):
        if raw_value == 0:
            return None
        if raw_value > 0:
            return raw_value
    if not _history_max_jobs_warned:
        _history_max_jobs_warned = True
        print(f"[MK6] Warnung: 'history_max_jobs' in config.json hat einen "
              f"ungueltigen Wert ({raw_value!r}) - erwartet wird eine "
              f"positive ganze Zahl, 0, null oder der Text 'unendlich'. "
              f"Verwende stattdessen den Standardwert ({PRINT_HISTORY_MAX_JOBS}).")
    return PRINT_HISTORY_MAX_JOBS


def save_config(cfg: dict) -> None:
    with LOCK:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)



# ----------------------------------------------------------------------
# v2.32.0: Speicherort der Druckdateien - Hilfsfunktionen zum Scannen,
# Kopieren, Zusammenfuehren der index.json und Aufraeumen.
# ----------------------------------------------------------------------
def _storage_scan(root: str) -> list:
    """Liste (relativer Pfad, Groesse) aller Dateien in den drei
    Druckdatei-Ordnern unterhalb von root."""
    out = []
    for sub in STORAGE_SUBDIRS:
        base = os.path.join(root, sub)
        for dp, _dn, fn in os.walk(base):
            for f in fn:
                full = os.path.join(dp, f)
                try:
                    out.append((os.path.relpath(full, root), os.path.getsize(full)))
                except OSError:
                    pass
    return out


def _storage_merge_index(src_file: str, dst_file: str) -> None:
    """index.json zusammenfuehren: vorhandene Eintraege des Ziels bleiben,
    fehlende (job_id) aus der Quelle werden angehaengt."""
    def _load(pth):
        try:
            with open(pth, "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, list) else []
        except Exception:
            return []
    src = _load(src_file)
    dst = _load(dst_file) if os.path.exists(dst_file) else []
    seen = {e.get("job_id") for e in dst if isinstance(e, dict)}
    for e in src:
        if isinstance(e, dict) and e.get("job_id") not in seen:
            dst.append(e)
            seen.add(e.get("job_id"))
    os.makedirs(os.path.dirname(dst_file), exist_ok=True)
    tmp = dst_file + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dst, f, indent=2, ensure_ascii=False)
    os.replace(tmp, dst_file)


def _storage_copy_one(src_root: str, dst_root: str, rel: str) -> bool:
    """Kopiert eine Datei (ueber eine .part-Datei, damit nie halbe Dateien
    im Ziel liegen). True, wenn kopiert wurde."""
    srcf = os.path.join(src_root, rel)
    dstf = os.path.join(dst_root, rel)
    if not os.path.exists(srcf):
        return False
    if os.path.exists(dstf) and os.path.getsize(dstf) == os.path.getsize(srcf):
        return False
    os.makedirs(os.path.dirname(dstf), exist_ok=True)
    tmp = dstf + ".part"
    shutil.copyfile(srcf, tmp)
    os.replace(tmp, dstf)
    return True


def _storage_prune_empty(root: str) -> None:
    for sub in STORAGE_SUBDIRS:
        base = os.path.join(root, sub)
        if not os.path.isdir(base):
            continue
        for dp, _dn, _fn in os.walk(base, topdown=False):
            try:
                os.rmdir(dp)  # schlaegt bei nicht leeren Ordnern fehl (gewollt)
            except OSError:
                pass

# ----------------------------------------------------------------------
# MQTT-Client fuer einen einzelnen Bambu Lab Drucker
# ----------------------------------------------------------------------
class PrinterConnection:
    """Haelt die MQTT-Verbindung zu einem Bambu Lab Drucker und den
    zuletzt empfangenen, aufbereiteten Status."""

    PUSHALL_INTERVAL_SEC = 300

    def __init__(self, printer_cfg: dict):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.status = {
            "connected": False,
            "last_update": None,
            "gcode_state": "UNKNOWN",
            "progress": 0,
            "file_name": "-",
            "chamber_temp": None,
            "nozzle_temp": None,
            "bed_temp": None,
            # v2.11.0: Soll-/Zieltemperaturen fuer Duese/Bett, zusaetzlich
            # zu den bereits vorhandenen Ist-Werten - siehe
            # _apply_print_report() fuer die Feldnamen im MQTT-Report.
            "nozzle_target_temp": None,
            "bed_target_temp": None,
            "remaining_min": None,
            "ams": [],
            "ams_units": [],  # v2.2.1: Luftfeuchtigkeit je AMS-Einheit, siehe _apply_print_report()
            # v2.2.22: letzter bekannter Wert von "ipcam.rtsp_url" aus dem
            # MQTT-Report - None, solange noch kein Report mit diesem Feld
            # empfangen wurde; der woertliche String "disable", solange am
            # Drucker die Einstellung "LAN Only Liveview" nicht aktiviert
            # ist; sonst die tatsaechliche RTSPS-Stream-URL. Siehe
            # bambu_rtsp_mjpeg_generator() und /camera/<printer_id>.
            "ipcam_rtsp_url": None,
        }
        self._client = None
        self._stop = False
        self._paused = False
        self._last_pushall = 0.0
        self._connected_at = None  # v2.5.3, siehe _on_connect()/_on_disconnect()

    def start(self):
        self._stop = False
        client_id = f"dashboard-{self.id}-{uuid.uuid4().hex[:6]}"
        self._client = mqtt.Client(client_id=client_id, protocol=mqtt.MQTTv311)
        self._client.username_pw_set("bblp", self.cfg["access_code"])
        self._client.tls_set_context(ssl._create_unverified_context())
        self._client.tls_insecure_set(True)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._client.on_disconnect = self._on_disconnect
        self._client.reconnect_delay_set(min_delay=1, max_delay=15)
        threading.Thread(target=self._connect_loop, daemon=True).start()

    def _connect_loop(self):
        while not self._stop:
            if self._paused:
                # Waehrend eines FTPS-Uploads bewusst pausiert (siehe
                # pause_mqtt()/resume_mqtt()) - kein Reconnect-Versuch,
                # bis explizit fortgesetzt wird.
                time.sleep(0.5)
                continue
            try:
                self._client.connect(self.cfg["ip"], int(self.cfg.get("mqtt_port", 8883)), keepalive=30)
                self._client.loop_forever(retry_first_connection=True)
            except Exception as e:
                # v2.5.2: vorher wurde ein Verbindungsfehler (z. B. falsche
                # IP/Port, Netzwerk nicht erreichbar, TLS-Handshake
                # schlaegt fehl) komplett verschluckt - der Status-Punkt
                # wurde zwar korrekt rot, aber es gab in der Konsole
                # KEINERLEI Hinweis darauf, WARUM die Verbindung nicht
                # zustande kommt (im Unterschied zu einer abgelehnten
                # Anmeldung, die stattdessen ueber _on_connect() mit einem
                # rc != 0 laeuft, siehe dort). Gemeldeter Fall: A1 mini
                # zeigt dauerhaft rot, obwohl die Kamera - die OHNE MQTT
                # und ohne Anmeldedaten auskommt, siehe
                # bambu_rtsp_mjpeg_generator()/Port 6000 - ein bewegtes
                # Bild liefert; das MQTT-Problem war damit von
                # Netzwerkproblemen NICHT zu unterscheiden, ohne diese
                # Ausgabe. Gleiches Praefix-Schema wie bei [MK6-FFMPEG].
                print(f"[MK6-MQTT] ({self.cfg.get('name', '?')} / {self.cfg.get('ip', '?')}): "
                      f"Verbindungsfehler: {e!r}")
                self.status["connected"] = False
                time.sleep(5)
            if self._stop:
                break
            time.sleep(3)

    def stop(self):
        self._stop = True
        try:
            if self._client:
                self._client.disconnect()
        except Exception:
            pass

    def pause_mqtt(self):
        """Trennt die MQTT-Verbindung voruebergehend und unterdrueckt
        automatisches Reconnect, bis resume_mqtt() aufgerufen wird.

        Hintergrund (v1.5.2): Selbst mit vollstaendiger Prozess-Isolation
        des FTPS-Uploads (siehe _run_ftps_upload_worker()) trat der
        Verbindungsabbruch auf der X1-Serie weiterhin identisch auf -
        das schliesst Python-Thread-/GIL-Konkurrenz als Ursache aus.
        Was in beiden Faellen unveraendert blieb: die dauerhaft aktive
        MQTT-Verbindung im Hauptprozess laeuft parallel zur FTPS-
        Datenverbindung weiter. Vermutung: der eingebettete Netzwerk-
        Stack des Druckers kommt mit einer gleichzeitig aktiven MQTT-
        Verbindung UND einer neuen, datenintensiven FTPS-Verbindung
        nicht zuverlaessig zurecht. Deshalb wird die MQTT-Verbindung
        jetzt waehrend des Uploads bewusst kurz getrennt."""
        self._paused = True
        try:
            if self._client:
                self._client.disconnect()
        except Exception:
            pass

    def resume_mqtt(self):
        """Hebt eine mit pause_mqtt() gesetzte Pause wieder auf - der
        Hintergrund-Thread (_connect_loop) verbindet sich danach
        automatisch neu."""
        self._paused = False

    def wait_for_mqtt_reconnect(self, timeout: float = 15.0) -> bool:
        """Wartet bis zu `timeout` Sekunden darauf, dass die MQTT-
        Verbindung nach resume_mqtt() wiederhergestellt ist (fuer
        _request_print(), das eine aktive Verbindung braucht)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.status.get("connected"):
                return True
            time.sleep(0.3)
        return self.status.get("connected", False)

    def _on_connect(self, client, userdata, flags, rc):
        # v2.5.2: Verbindungsergebnis (Erfolg UND Ablehnung) jetzt in der
        # Konsole protokolliert - vorher wurde ein rc != 0 (z. B. falscher
        # Access Code/Seriennummer -> vom Drucker abgelehnte Anmeldung)
        # kommentarlos nur auf "connected": False gesetzt, ohne jeden
        # Hinweis in der Konsole auf den Grund. `mqtt.connack_string(rc)`
        # liefert dafuer die vom MQTT-Protokoll vorgegebene Klartext-
        # Bedeutung (z. B. "Connection Refused: not authorised").
        label = f"{self.cfg.get('name', '?')} / {self.cfg.get('ip', '?')}"
        try:
            reason = mqtt.connack_string(rc)
        except Exception:
            reason = str(rc)
        print(f"[MK6-MQTT] ({label}): Verbindung {'erfolgreich' if rc == 0 else 'ABGELEHNT'} (rc={rc}: {reason})")
        if rc == 0:
            # v2.5.3: Zeitpunkt der erfolgreichen Verbindung merken, um in
            # _on_disconnect() die Standzeit bis zu einem (unerwarteten)
            # Abbruch protokollieren zu koennen - gemeldeter Fall (A1 mini):
            # Verbindung wird angenommen (rc=0), bricht aber kurz danach mit
            # rc=7 (MQTT_ERR_CONN_LOST, Client-Bibliothek - keine vom
            # Drucker gesendete Abmelde-Nachricht, sondern ein unerwartet
            # geschlossener Socket) wieder ab. Ohne Zeitangabe laesst sich
            # nicht unterscheiden, ob das SOFORT nach einer bestimmten
            # Aktion (Subscribe/Publish, s. u.) oder erst nach Ablauf des
            # Keepalive-Intervalls (30s) passiert - beides deutet auf eine
            # andere Ursache hin. Siehe UEBERGABE.md v2.5.3.
            self._connected_at = time.time()
            self.status["connected"] = True
            topic = f"device/{self.cfg['serial']}/report"
            client.subscribe(topic)
            print(f"[MK6-MQTT] ({label}): Topic '{topic}' abonniert.")
            # v2.2.20: zusaetzlich das eigene "request"-Topic abonnieren -
            # NICHT um eigene Befehle zu verarbeiten (siehe _on_message:
            # Nachrichten auf diesem Topic werden dort explizit NICHT an
            # _apply_print_report() weitergereicht), sondern rein zu
            # Diagnosezwecken: der lokale MQTT-Broker eines Bambu-
            # Druckers liefert laut MQTT-Spezifikation JEDEM auf ein
            # Topic abonnierten Client ALLE darauf veroeffentlichten
            # Nachrichten - unabhaengig davon, WER sie gesendet hat. Ist
            # also gleichzeitig Bambu Studio mit demselben Drucker
            # verbunden und sendet von dort aus einen Druck mit
            # project_file, sieht auch dieses Dashboard diesen Befehl
            # mit. Hintergrund: siehe _log_foreign_project_file_command()
            # unten - damit laesst sich das tatsaechliche, nicht
            # dokumentierte "ams_mapping"-Format fuer AMS-HT-Faecher OHNE
            # Wireshark/Mitmproxy erfassen (Nutzer hat keine Moeglichkeit
            # fuer eine solche Analyse, siehe UEBERGABE.md v2.2.20).
            #
            # v2.5.4/v2.5.5: fuer bambu_family=="a1" bewusst ausgesetzt.
            # Beim A1 mini fuehrte dieses Subscribe reproduzierbar (Standzeit
            # 0,0s, siehe v2.5.3) zu einer sofortigen, unerwarteten Trennung
            # (rc=7/CONN_LOST) - X1/H2 sind davon nicht betroffen. Der v2.5.4-
            # Test (dieses eine Subscribe probeweise ausgesetzt, da als
            # einziges der drei Schritte rein diagnostisch und ohne
            # Funktionsverlust entbehrlich) wurde vom Nutzer bestaetigt: mit
            # ausgesetztem Subscribe haelt die Verbindung zum A1 mini seitdem
            # dauerhaft, sowohl im Test als auch im Produktivbetrieb; ein
            # Vergleichstest mit v2.2.19 (vor Einfuehrung dieses Subscribes
            # in v2.2.20) bestaetigte zusaetzlich, dass die Drucker-Firmware
            # selbst in Ordnung ist. Das "report"-Topic-Abo und die
            # "pushall"-Anfrage (fuer den Status) bleiben unveraendert
            # bestehen. Fuer A1-Drucker bleibt dadurch lediglich die
            # Mitprotokollierung fremder project_file-Kommandos (siehe
            # _log_foreign_project_file_command(), nur fuer die AMS-HT-
            # Mapping-Analyse relevant) ungenutzt - alle anderen Funktionen
            # sind unberuehrt. Siehe UEBERGABE.md v2.5.4/v2.5.5.
            if self.cfg.get("bambu_family", "x1") != "a1":
                self._request_topic = f"device/{self.cfg['serial']}/request"
                client.subscribe(self._request_topic)
                print(f"[MK6-MQTT] ({label}): Topic '{self._request_topic}' abonniert.")
            else:
                print(f"[MK6-MQTT] ({label}): Abo des 'request'-Topics uebersprungen "
                      f"(bambu_family=a1, behebt sofortigen Verbindungsabbruch - "
                      f"siehe UEBERGABE.md v2.5.4/v2.5.5).")
            self._request_pushall(client)
            print(f"[MK6-MQTT] ({label}): 'pushall'-Anfrage gesendet.")
        else:
            self.status["connected"] = False

    def _request_pushall(self, client):
        req_topic = f"device/{self.cfg['serial']}/request"
        payload = {"pushing": {"sequence_id": "0", "command": "pushall", "version": 1, "push_target": 1}}
        try:
            client.publish(req_topic, json.dumps(payload))
            self._last_pushall = time.time()
        except Exception:
            pass

    def _on_disconnect(self, client, userdata, rc):
        # v2.5.2: siehe Kommentar in _on_connect() - dieselbe bisher
        # fehlende Konsolen-Ausgabe, hier fuer den Fall einer (zunaechst
        # erfolgreichen) Verbindung, die anschliessend wieder abbricht
        # (rc != 0 = unerwarteter Abbruch, rc == 0 = regulaeres disconnect()).
        if rc != 0:
            # v2.5.3: Standzeit seit erfolgreichem Connect mitloggen (siehe
            # Kommentar in _on_connect()), damit sich ein sofortiger Abbruch
            # (z. B. ausgeloest durch Subscribe/Publish) von einem erst nach
            # Ablauf des Keepalive-Intervalls auftretenden Abbruch
            # unterscheiden laesst.
            connected_at = getattr(self, "_connected_at", None)
            standzeit = f"{time.time() - connected_at:.1f}s" if connected_at else "unbekannt"
            print(f"[MK6-MQTT] ({self.cfg.get('name', '?')} / {self.cfg.get('ip', '?')}): "
                  f"Verbindung unerwartet getrennt (rc={rc}), Standzeit seit Connect: {standzeit}.")
        self.status["connected"] = False

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8", errors="ignore"))
        except Exception:
            return
        # v2.2.20: Nachrichten auf dem (seit v2.2.20 zusaetzlich
        # abonnierten) "request"-Topic sind Befehle (von diesem
        # Dashboard selbst ODER von einem anderen Client wie Bambu
        # Studio), KEINE Status-Reports - duerfen also nicht an
        # _apply_print_report() gehen (andere Feldbedeutungen,
        # wuerde den Status verfaelschen). Stattdessen rein diagnostisch
        # behandelt, siehe _log_foreign_project_file_command().
        if msg.topic == getattr(self, "_request_topic", None):
            self._log_foreign_project_file_command(payload)
            return
        p = payload.get("print")
        if p:
            self._apply_print_report(p)
        if time.time() - self._last_pushall > self.PUSHALL_INTERVAL_SEC:
            self._request_pushall(client)

    def _log_foreign_project_file_command(self, payload: dict):
        """v2.2.20, rein diagnostisch: protokolliert JEDES
        project_file-Druckstart-Kommando, das auf dem lokalen MQTT-
        Broker dieses Druckers beobachtet wird - ob von diesem
        Dashboard selbst (send_print()) oder von einem ANDEREN im
        selben Netz verbundenen Client (z. B. Bambu Studio, Bambu Handy
        App) gesendet. Hintergrund (siehe UEBERGABE.md, v2.2.20):
        unklar ist, welchen "ams_mapping"/"ams_mapping2"-Wert Bambu
        Studio fuer Faecher einer AMS HT verwendet - ohne Wireshark/
        Mitmproxy-Zugriff (beim Nutzer nicht moeglich) ist das Mitlesen
        auf dem lokalen Broker der einzige Weg, echte Beweisdaten statt
        einer Vermutung zu bekommen, da ein MQTT-Broker jedem
        abonnierten Client alle Nachrichten eines Topics zustellt,
        unabhaengig vom urspruenglichen Absender.

        Filtert bewusst auf command=="project_file" (blendet den sehr
        viel haeufigeren "pushall"-Verkehr aus). Das geloggte Kommando
        ENTHAELT KEINE Zugangsdaten (der Access Code wird nur beim TLS-
        Handshake verwendet, taucht in diesem Kommando nicht auf) und
        kann daher gefahrlos aus der Server-Konsole kopiert und geteilt
        werden."""
        p = payload.get("print")
        if not isinstance(p, dict) or p.get("command") != "project_file":
            return
        print(f"[MK6-DIAG] project_file-Kommando auf dem lokalen Broker von "
              f"'{self.cfg.get('name', self.id)}' beobachtet (von diesem "
              f"Dashboard ODER einem anderen Client wie Bambu Studio "
              f"gesendet). Vollstaendiges Kommando (keine Zugangsdaten "
              f"enthalten):\n"
              f"{json.dumps(payload, indent=2, ensure_ascii=False)}")

    def _apply_print_report(self, p: dict):
        s = self.status
        s["connected"] = True
        s["last_update"] = datetime.now().strftime("%H:%M:%S")

        if "gcode_state" in p:
            s["gcode_state"] = p["gcode_state"]
        if "mc_percent" in p:
            s["progress"] = p["mc_percent"]
        if "subtask_name" in p and p["subtask_name"]:
            s["file_name"] = p["subtask_name"]
        elif "gcode_file" in p and p["gcode_file"]:
            s["file_name"] = p["gcode_file"]
        # v2.2.0: Diagnose fuer "Kammertemperatur zeigt immer -degC" bei
        # Druckern, die laut Druckerfamilie eigentlich einen Kammersensor
        # haben (X1-Serie; A1 hat generell keinen, siehe README/Frontend-
        # Ausblendung fuer bambu_family=="a1"). "chamber_temper" ist der
        # bekannte (getippte) Feldname im offiziellen Bambu-MQTT-Protokoll
        # - als defensiver Fallback wird zusaetzlich der (theoretisch
        # denkbare, in manchen Firmware-Staenden kolportierte) Feldname
        # OHNE den Tippfehler akzeptiert, falls "chamber_temper" fehlt.
        # Liefert WEDER das eine NOCH das andere Feld einen Wert, obwohl
        # die konfigurierte Druckerfamilie einen Kammersensor haben sollte,
        # wird das EINMALIG pro Verbindung geloggt (Server-Konsole) - das
        # ist die Grundlage, um mit einer echten Rohnutzlast (kompletter
        # "print"-Report dieses Druckers) den tatsaechlichen Feldnamen zu
        # verifizieren, statt hier ungeprueft weiterzuraten.
        if "chamber_temper" in p:
            s["chamber_temp"] = p["chamber_temper"]
        elif "chamber_temp" in p:
            s["chamber_temp"] = p["chamber_temp"]
        else:
            # v2.2.13: Nutzer-Vorschlag (noch NICHT extern/per Quelle
            # bestaetigt, siehe UEBERGABE.md): fuer X1C und H2S soll die
            # Kammertemperatur unter "device.ctc.info.temp" liegen ("ctc"
            # vermutlich "Chamber Temperature Control"). Struktur von
            # "info" (Objekt oder Liste) ist nicht gesichert bekannt -
            # daher rein defensiv, beide Formen versucht, und bei Erfolg
            # EINMALIG geloggt (nicht stillschweigend uebernommen), damit
            # sich der Wert gegen die tatsaechliche Kammertemperatur am
            # Drucker pruefen laesst, bevor er als endgueltig geloest gilt.
            ctc_temp = None
            try:
                info = p.get("device", {}).get("ctc", {}).get("info")
                if isinstance(info, dict):
                    ctc_temp = info.get("temp")
                elif isinstance(info, list):
                    for entry in info:
                        if isinstance(entry, dict) and entry.get("temp") is not None:
                            ctc_temp = entry.get("temp")
                            break
            except (AttributeError, TypeError):
                ctc_temp = None
            if ctc_temp is not None:
                s["chamber_temp"] = ctc_temp
                if not getattr(self, "_chamber_ctc_logged", False):
                    self._chamber_ctc_logged = True
                    print(f"[MK6] Kammertemperatur ueber 'device.ctc.info.temp' "
                          f"gefunden: Drucker='{self.cfg.get('name', self.id)}' "
                          f"Wert={ctc_temp!r} - bitte pruefen, ob das mit der "
                          f"tatsaechlichen Kammertemperatur am Drucker uebereinstimmt "
                          f"(noch nicht extern bestaetigtes Feld, siehe UEBERGABE.md).")
            elif self.cfg.get("bambu_family", "x1") != "a1" and not getattr(self, "_chamber_missing_logged", False):
                self._chamber_missing_logged = True
                print(f"[MK6] Hinweis: Drucker '{self.cfg.get('name', self.id)}' "
                      f"(Familie: {self.cfg.get('bambu_family', 'x1')}) liefert kein "
                      f"'chamber_temper'/'chamber_temp'/'device.ctc.info.temp'-Feld im "
                      f"MQTT-Report. Rohreport-Schluessel in diesem Update: "
                      f"{sorted(p.keys())}")
        if "nozzle_temper" in p:
            s["nozzle_temp"] = p["nozzle_temper"]
        if "bed_temper" in p:
            s["bed_temp"] = p["bed_temper"]
        # v2.11.0: Soll-/Zieltemperatur fuer Duese/Bett - community-
        # dokumentierte Feldnamen "nozzle_target_temper"/"bed_target_temper"
        # im selben "pushing.pushall"-MQTT-Report wie die bereits
        # verwendeten Ist-Werte (siehe Doridian/OpenBambuAPI, mqtt.md).
        # Defensiv nur bei Vorhandensein uebernommen, analog zu den
        # anderen optionalen Feldern hier.
        if "nozzle_target_temper" in p:
            s["nozzle_target_temp"] = p["nozzle_target_temper"]
        if "bed_target_temper" in p:
            s["bed_target_temp"] = p["bed_target_temper"]
        if "mc_remaining_time" in p:
            s["remaining_min"] = p["mc_remaining_time"]
        # v2.2.22: fuer den RTSPS-Kamera-Stream (siehe
        # bambu_rtsp_mjpeg_generator()) - das "ipcam"-Unterobjekt steckt
        # (wie "ams" auch) nicht in jedem einzelnen MQTT-Update, sondern
        # typischerweise nur in vollen "pushall"-Antworten. Deshalb wie
        # bei den uebrigen optionalen Feldern hier NUR bei Vorhandensein
        # uebernehmen (sonst bliebe der zuletzt bekannte Wert erhalten,
        # statt bei jedem Teil-Update faelschlich auf None zu fallen).
        ipcam = p.get("ipcam")
        if isinstance(ipcam, dict) and "rtsp_url" in ipcam:
            s["ipcam_rtsp_url"] = ipcam["rtsp_url"]

        ams_root = p.get("ams", {}).get("ams")
        if isinstance(ams_root, list):
            slots = []
            units = []
            for unit in ams_root:
                for tray in unit.get("tray", []):
                    slots.append({
                        "slot": f'{unit.get("id", "0")}-{tray.get("id", "0")}',
                        "type": tray.get("tray_type") or "-",
                        # v2.18.0: genaue Sorte (z. B. "PLA Matte"), vom AMS
                        # im Feld "tray_sub_brands" gemeldet (OpenBambuAPI);
                        # fehlt es, bleibt der Wert leer.
                        "sub_brand": (tray.get("tray_sub_brands") or "").strip(),
                        # v2.18.1: leeres Fach - das AMS meldet dann weder
                        # Sorte (tray_type/tray_sub_brands leer) noch eine
                        # echte Farbe (tray_color leer bzw. "00000000").
                        "empty": not ((tray.get("tray_type") or "").strip()
                                      or (tray.get("tray_sub_brands") or "").strip()),
                        "color": _argb_to_css(tray.get("tray_color")),
                        "remain": tray.get("remain", -1)
                    })
                # v2.2.1: Luftfeuchtigkeit je AMS-Einheit (nicht je Fach) -
                # community-dokumentiertes Feld "humidity" im Bambu-MQTT-
                # Protokoll (u. a. genutzt von der Home-Assistant-Bambu-
                # Lab-Integration), eine STUFE von 1 (trocken) bis 5
                # (feucht) - KEIN Prozentwert. Defensiv geparst: fehlt das
                # Feld oder ist es nicht als Zahl auswertbar, wird die
                # Einheit einfach ohne Feuchte-Angabe gefuehrt, statt zu
                # raten.
                humidity = None
                try:
                    if unit.get("humidity") is not None:
                        humidity = int(unit["humidity"])
                except (TypeError, ValueError):
                    humidity = None
                # v2.2.7: Nutzer meldete, dass ein H2S (AMS 2 Pro) die
                # Luftfeuchte tatsaechlich als 44% anzeigt, das Dashboard
                # aber nur "1" zeigte. Recherche (u. a. greghesp/ha-bambulab
                # Issue #1235 und maziggy/bambuddy Issue #3140) ergab: das
                # aeltere AMS (vier Slots) liefert NUR "humidity" (Stufe
                # 1-5). Das neuere AMS 2 Pro liefert ZUSAETZLICH das Feld
                # "humidity_raw" - den tatsaechlichen Prozentwert (0-100).
                # Beide Felder koennen parallel vorhanden sein. Ebenfalls
                # defensiv geparst, keine Annahme ueber Wertebereich.
                humidity_raw = None
                try:
                    if unit.get("humidity_raw") is not None:
                        humidity_raw = int(unit["humidity_raw"])
                except (TypeError, ValueError):
                    humidity_raw = None
                # v2.11.0: Temperatur je AMS-Einheit - community-
                # dokumentiertes Feld "temp" im selben Einheit-Objekt wie
                # "humidity"/"humidity_raw" (Quelle: Doridian/OpenBambuAPI,
                # mqtt.md - Beispielwert "22.7", Grad Celsius als String).
                # Defensiv geparst: fehlt das Feld oder ist es keine Zahl,
                # bleibt die Einheit ohne Temperaturangabe - das Frontend
                # zeigt in diesem Fall KEIN Temperatur-Feld an (kein
                # Platzhalter/Rateanzeige), siehe renderAms().
                temp = None
                try:
                    if unit.get("temp") is not None:
                        temp = float(unit["temp"])
                except (TypeError, ValueError):
                    temp = None
                units.append({
                    "id": unit.get("id", "0"),
                    "humidity": humidity,
                    "humidity_raw": humidity_raw,
                    "temp": temp,
                })
            s["ams"] = slots
            s["ams_units"] = units

            # v2.11.0: markiert, welches AMS-Fach aktuell tatsaechlich in
            # den Druckkopf geladen ist - community-dokumentiertes Feld
            # "ams.tray_now" (Doridian/OpenBambuAPI, mqtt.md): "254"
            # bedeutet externe Spule/vt_tray, sonst der flache Index
            # (ams_id*4+tray_id) des aktiven Fachs fuer reguläre Einheiten
            # - exakt dieselbe, bereits verifizierte Formel wie
            # _slot_to_flat_index() (siehe dort). Fuer AMS-HT-Faecher
            # (Einheit-ID >= 128) ist die genaue Bedeutung von "tray_now"
            # nicht gesondert dokumentiert; der Vergleich nutzt trotzdem
            # dieselbe _slot_to_flat_index()-Formel, OHNE eine zusaetzliche,
            # unbestaetigte Annahme ueber den Wertebereich zu treffen.
            tray_now_raw = p.get("ams", {}).get("tray_now")
            tray_now = None
            try:
                if tray_now_raw is not None:
                    tray_now = int(tray_now_raw)
            except (TypeError, ValueError):
                tray_now = None

            # v2.13.1: Nutzer meldete, dass der Pfeil fuer das "gerade
            # verwendete Material" bei Mehrfach-Duesen-Druckern (H2D/H2D
            # Pro) bei Multi-Material-Drucken teilweise bei EINEM Material
            # haengen bleibt. Vermutete Ursache (RECHERCHIERT, aber NOCH
            # NICHT an echter Hardware bestaetigt - siehe UEBERGABE.md):
            # das oben genutzte globale Feld "ams.tray_now" scheint bei
            # Druckern mit MEHREREN Duesen nicht zuverlaessig abzubilden,
            # welche der beiden Duesen GERADE druckt. Die aktiv gepflegte
            # Referenz-Integration greghesp/ha-bambulab (pybambu/models.py)
            # dokumentiert dafuer PRO-DUESE Felder unter
            # "device.extruder":
            #   - "info": Liste je Duese mit "id" (0/1) und "snow" (unteres
            #     Nibble = Fach-Index INNERHALB der jeweiligen AMS-Einheit,
            #     der Rest = Index der AMS-Einheit selbst - eine ANDERE
            #     Bit-Aufteilung als die *4-Formel von "tray_now"!).
            #   - "state": unteres Nibble = Anzahl Duesen, naechstes Nibble
            #     = Index der GERADE AKTIVEN Duese.
            # Dieselben AMS-Konstanten (4 Faecher/Einheit, HT-Einheiten ab
            # Index 128), die dieses Projekt bereits selbst verifiziert
            # hat, tauchen dort ebenfalls auf - ein Hinweis auf dieselbe,
            # korrekte Quelle, aber KEIN Beweis fuer die "snow"/"state"-
            # Bit-Aufteilung selbst. Wird daher bewusst NUR verwendet, wenn
            # MINDESTENS 2 Duesen-Eintraege mit gueltigem "snow"-Feld
            # vorhanden sind (sonst exakt das bisherige, unveraenderte
            # Verhalten ueber "tray_now" - fuer X1/P1/A1 (eine Duese) also
            # KEINE Verhaltensaenderung). Bei Erfolg wird dies EINMALIG
            # geloggt, damit sich die Markierung gegen die tatsaechliche
            # Anzeige am Drucker-Display pruefen laesst, bevor sie als
            # endgueltig geloest gilt.
            active_flat_index = None
            active_nozzle_id = None
            try:
                extruder = p.get("device", {}).get("extruder")
                if isinstance(extruder, dict):
                    info = extruder.get("info")
                    state = extruder.get("state")
                    # v2.18.0: Anzahl Duesen merken (fuer den Hinweis
                    # "Duesenversatz-Kalibrierung ueberspringen" im
                    # Druckdialog); nur gesetzt, wenn "info" vorhanden ist.
                    if isinstance(info, list) and info:
                        s["nozzle_count"] = len(info)
                    if isinstance(info, list) and len(info) >= 2 and state is not None:
                        state_int = int(state)
                        active_nozzle_id = (state_int >> 4) & 0xF
                        active_entry = next(
                            (e for e in info if isinstance(e, dict) and e.get("id") == active_nozzle_id),
                            None,
                        )
                        if active_entry is not None and active_entry.get("snow") is not None:
                            snow = int(active_entry["snow"])
                            tray_in_unit = snow & 0xF
                            ams_unit_idx = snow >> 4
                            active_flat_index = _slot_to_flat_index(f"{ams_unit_idx}-{tray_in_unit}")
            except (TypeError, ValueError, KeyError):
                active_flat_index = None

            if active_flat_index is not None:
                for slot_entry in slots:
                    slot_entry["active"] = (_slot_to_flat_index(slot_entry["slot"]) == active_flat_index)
                # v2.13.1: im Mehrduesen-Pfad ist kein "externe Spule"-Fall
                # dokumentiert/beobachtet - bewusst unveraendert False,
                # statt eine unbestaetigte Annahme zu treffen.
                s["ams_external_spool_active"] = False
                if not getattr(self, "_extruder_active_tray_logged", False):
                    self._extruder_active_tray_logged = True
                    print(f"[MK6] Mehrduesen-Drucker erkannt: aktives AMS-Fach wird "
                          f"ueber 'device.extruder' (aktive Duese {active_nozzle_id}) "
                          f"bestimmt statt ueber das globale 'ams.tray_now' - bitte "
                          f"pruefen, ob die Markierung mit der tatsaechlichen Anzeige "
                          f"am Drucker-Display uebereinstimmt (noch nicht extern "
                          f"bestaetigtes Feld, siehe UEBERGABE.md). "
                          f"Drucker='{self.cfg.get('name', self.id)}'.")
            else:
                for slot_entry in slots:
                    slot_entry["active"] = (
                        tray_now is not None
                        and tray_now != 254
                        and _slot_to_flat_index(slot_entry["slot"]) == tray_now
                    )
                s["ams_external_spool_active"] = (tray_now == 254)

    # ------------------------------------------------------------------
    # Druckauftrag per Drag & Drop senden
    #
    # Bambu-Drucker haben keine REST-Upload-API. Der Ablauf ist:
    #   1. Datei per FTPS (Port 990, IMPLIZITES TLS - nicht das normale
    #      "AUTH TLS", siehe ImplicitFtpTls unten) auf den Drucker
    #      hochladen. Login: Benutzer "bblp", Passwort = Access Code.
    #   2. Ueber den bereits bestehenden MQTT-Kanal ein "project_file"-
    #      Kommando senden, das auf die hochgeladene Datei zeigt.
    #
    # Quelle/Recherche (siehe UEBERGABE.md Abschnitt 6, Punkt 1 - keine
    # geratenen Endpunkte): community-dokumentiertes MQTT-Kommando
    # "project_file" (Bambu-Forum "MQTT for A1"), FTPS Port 990 mit
    # implizitem TLS (OpenBambuAPI-Projekt, diverse Community-Tools).
    #
    # WICHTIGE EINSCHRAENKUNG: Es werden bewusst nur bereits fertig
    # gesclicte .gcode.3mf-Dateien (Export aus Bambu Studio/OrcaSlicer)
    # unterstuetzt. Rohe .gcode-Dateien lassen sich laut mehreren
    # Community-Quellen nicht zuverlaessig per MQTT starten.
    #
    # WICHTIGE VORAUSSETZUNG: Auf dem Drucker muss "Developer Mode" /
    # LAN-Modus aktiviert sein (v2.2.18-Korrektur: LOKAL am Drucker
    # ueber dessen eigene Einstellungen, NICHT in der Bambu Handy App -
    # im reinen LAN-Modus ist die Verbindung zur App gekappt). Ohne das
    # lehnt neuere Firmware den project_file-Befehl ab. Siehe README,
    # Abschnitt "Bambu Lab: Druckauftrag per Drag & Drop senden".
    #
    # AUTOMATISCHE AMS-ZUORDNUNG (siehe UEBERGABE.md Abschnitt 7 fuer
    # Quellenlage): Die .gcode.3mf-Datei enthaelt in
    # "Metadata/project_settings.config" (JSON) die Arrays
    # "filament_colour" und "filament_type" (0-basiert, ein Eintrag pro
    # im Slicer verwendetem Filament). Diese werden gegen die *aktuell*
    # vom Drucker gemeldeten AMS-Faecher (self.status["ams"], live per
    # MQTT-Report) nach Farbe+Typ gematcht und dem Nutzer als Vorschlag
    # angezeigt (siehe preview_print), BEVOR tatsaechlich gedruckt wird -
    # der Nutzer kann jede Zuordnung im Browser wie in Bambu Studio von
    # Hand korrigieren, bevor send_print() sie final an den Drucker
    # sendet. Es wird also nirgends mehr "blind" gedruckt.
    # ------------------------------------------------------------------
    def preview_print(self, local_path: str):
        """Liest Filament-Infos aus der .gcode.3mf und schlaegt eine
        AMS-Zuordnung anhand der aktuell bekannten AMS-Faecher vor. Wirft
        keine Exception bei nicht auswertbarer Datei - liefert dann leere
        Listen, das Frontend zeigt dann "keine AMS-Zuordnung moeglich".

        WICHTIG (v1.6.2 - Bugfix "Zuordnungstabelle des AMS konnte nicht
        abgerufen werden" bei Mehrfarb-Drucken): Jedes zurueckgegebene
        Filament behaelt sein ORIGINALES 0-basiertes "index"-Feld aus
        der .3mf (siehe _parse_3mf_filaments()), NICHT die Position in
        dieser (ggf. gefilterten) Liste - das Frontend MUSS dieses Feld
        beim Zusammenbauen des finalen "ams_mapping"-Arrays als Position
        verwenden. "total_filaments" wird zusaetzlich zurueckgegeben,
        damit das Frontend ein VOLLSTAENDIG GROSSES Array bauen kann
        (mit -1 an allen nicht benoetigten Positionen) - der Drucker
        erwartet offenbar ein Array, dessen Positionen den originalen
        Projekt-Filament-IDs entsprechen, nicht ein kompaktes Array nur
        der auf dieser Platte benoetigten Filamente. Wurde das kompakte
        Array (Position = Index in der gefilterten Liste) gesendet,
        quittierte der Drucker das bei Mehrfarb-Drucken mit "Failed to
        get AMS mapping table" - siehe UEBERGABE.md fuer Details.

        WICHTIG (v2.2.20: AMS HT zunaechst bewusst ausgeschlossen, v2.2.21:
        Ausschluss wieder aufgehoben): v2.2.20 hatte Faecher einer AMS HT
        hier bewusst von der automatischen Zuordnung ausgenommen, weil
        _slot_to_flat_index() faelschlich einen sinnlosen Wert (128*4=512)
        berechnete. Ein vom Nutzer per Diagnose-Log (siehe
        _log_foreign_project_file_command()) eingefangener ECHTER
        project_file-Befehl von Bambu Studio hat inzwischen den
        tatsaechlich erwarteten Wert bestaetigt (siehe korrigierte
        _slot_to_flat_index() sowie UEBERGABE.md, v2.2.21) - AMS-HT-
        Faecher werden deshalb wieder ganz normal wie jedes andere Fach
        behandelt."""
        filaments, total_filaments = _parse_3mf_filaments(local_path)
        ams_trays_raw = list(self.status.get("ams") or [])
        ams_trays = [{
            "flat_index": _slot_to_flat_index(t.get("slot")),
            "slot": t.get("slot"),
            "type": t.get("type"),
            "sub_brand": t.get("sub_brand") or "",
            "empty": bool(t.get("empty")),
            "color": _normalize_hex(t.get("color")) or "666666",
            "remain": t.get("remain"),
        } for t in ams_trays_raw]

        used_slots = set()
        suggestion = []
        for fil in filaments:
            best = _find_matching_tray(fil, ams_trays_raw, used_slots)
            if best is None:
                suggestion.append(-1)
            else:
                used_slots.add(best["slot"])
                suggestion.append(_slot_to_flat_index(best["slot"]))

        return {
            "filaments": [
                {"index": f["index"], "color": f["color"] or "666666", "type": f["type"],
                 "suggested_tray": suggestion[i]}
                for i, f in enumerate(filaments)
            ],
            "ams_trays": ams_trays,
            "total_filaments": total_filaments,
            # v2.18.0: True, wenn der Drucker (laut device.extruder.info)
            # mehrere Duesen meldet - dann zeigt der Druckdialog die Option
            # "Duesenversatz-Kalibrierung".
            "multi_nozzle": int(self.status.get("nozzle_count") or 1) >= 2,
        }

    def send_print(self, local_path: str, remote_name: str, mapping, on_progress=None, timelapse: bool = False, bed_leveling: bool = True, flow_cali: bool = True, used_indices=None, nozzle_offset_cali: bool = True):
        """Laedt local_path per FTPS auf den Drucker hoch und startet den
        Druck mit der vom Nutzer (im Browser) bestaetigten/korrigierten
        AMS-Zuordnung. mapping ist eine Liste von AMS-Fach-Indizes (-1 =
        kein AMS / externe Spule fuer dieses Filament) oder None/leer,
        wenn ganz ohne AMS gedruckt werden soll. on_progress(sent, total)
        wird waehrend des Uploads wiederholt aufgerufen (fuer die
        Fortschrittsanzeige im Browser). timelapse (seit v2.11.0) steuert
        das gleichnamige Feld im project_file-Befehl (siehe
        _request_print()) - vom Nutzer im AMS-Zuweisungs-Dialog gewaehlt.
        bed_leveling (seit v2.12.0, Standard True) steuert analog dazu
        das Feld "bed_leveling" im project_file-Befehl. flow_cali (seit
        v2.13.0, Standard True) steuert analog dazu das Feld "flow_cali".
        Wirft eine Exception mit Klartext-Fehlermeldung bei Problemen."""
        use_ams = bool(mapping) and any(m is not None and int(m) >= 0 for m in mapping)
        ams_summary = {
            "use_ams": use_ams,
            "mapping": [int(m) for m in mapping] if mapping else None,
            "total": len(mapping) if mapping else 0,
            "matched": sum(1 for m in (mapping or []) if m is not None and int(m) >= 0),
            "timelapse": bool(timelapse),
            "bed_leveling": bool(bed_leveling),
            "flow_cali": bool(flow_cali),
            # v2.18.0: False = Duesenversatz-Kalibrierung (nur Mehr-Duesen-
            # Drucker) ueberspringen, siehe _request_print().
            "nozzle_offset_cali": bool(nozzle_offset_cali),
            # v2.14.0: Positionen (0-basierte Projekt-Filament-IDs), die auf
            # dieser Platte tatsaechlich benutzt werden - siehe
            # _request_print() (ams_mapping2 fuer externe Spule).
            "used": [int(u) for u in used_indices] if used_indices is not None else None,
        }
        # WICHTIG (v1.5.2): MQTT-Verbindung waehrend des Uploads bewusst
        # kurz trennen - siehe ausfuehrliche Begruendung bei
        # pause_mqtt(). Bei einem Fehlschlag wird die Verbindung zwar
        # ebenfalls wieder freigegeben, aber NICHT blockierend auf den
        # Reconnect gewartet (der Fehler soll dem Nutzer sofort
        # angezeigt werden, nicht erst nach bis zu 15s Wartezeit) - das
        # Reconnect passiert dann einfach im Hintergrund. Nur bei Erfolg
        # wird gewartet, weil der nachfolgende MQTT-Druckbefehl
        # (_request_print) eine aktive Verbindung braucht.
        self.pause_mqtt()
        try:
            self._ftps_upload(local_path, remote_name, on_progress=on_progress)
        except Exception:
            self.resume_mqtt()
            raise
        self.resume_mqtt()
        self.wait_for_mqtt_reconnect(timeout=15)
        self._request_print(remote_name, ams_summary)
        return ams_summary

    def _ftps_upload(self, local_path: str, remote_name: str, on_progress=None):
        # Bis zu 3 Versuche mit jeweils komplett neuer Verbindung, statt
        # beim ersten TLS-Ausrutscher aufzugeben - defensive Robustheit
        # (analog zu Punkt 2 in UEBERGABE.md, "defensives Parsen als
        # Fallback"). Alle 3 Versuche werden gesammelt und am Ende
        # gemeinsam gezeigt, nicht nur der letzte - das war entscheidend
        # fuer die Diagnose in v1.4.1-v1.4.3 (siehe UEBERGABE.md,
        # Chronologie) und bleibt aus Diagnosegruenden bestehen.
        #
        # WICHTIG (v1.5.8): Ein isolierter Test von nur `reuse_session`
        # (v1.5.7) hat gezeigt, dass der A1-Mini-Timeout nach 100%
        # uebertragener Bytes UNABHAENGIG davon auftritt (mit UND ohne
        # Sitzungs-Wiederverwendung identisch) - die Ursache lag also
        # nicht (nur) dort. Vergleich mit der zuletzt beim A1 Mini
        # bestaetigt funktionierenden Version (v1.4.5) zeigte: dort war
        # zusaetzlich KEIN TLS-Versions-Deckel aktiv. Deshalb jetzt zwei
        # vollstaendige Profile ("x1"/"a1", siehe FTPS_PROFILES) statt
        # eines einzelnen Schalters - werden zwischen den 3 Versuchen
        # alterniert, damit innerhalb der 3 Versuche garantiert die
        # fuer das jeweilige Druckermodell passende Kombination
        # gefunden wird, unabhaengig davon, welches Modell tatsaechlich
        # am anderen Ende haengt.
        # WICHTIG (v1.6.1): Die Reihenfolge richtet sich jetzt nach der
        # beim Anlegen des Druckers gewaehlten Druckerfamilie
        # (`self.cfg["bambu_family"]`, "x1" oder "a1") - das bekannte
        # Modell wird beim ERSTEN Versuch probiert (kein unnoetiger
        # Fehlversuch mehr, wenn das Modell bereits bekannt ist), das
        # jeweils andere Profil bleibt als automatischer Fallback fuer
        # Versuch 2 erhalten (z. B. falls die Familie falsch gewaehlt
        # wurde oder sich das Druckermodell geaendert hat), Versuch 3
        # wiederholt das urspruenglich bekannte Profil sicherheitshalber.
        # WICHTIG (v1.6.7): "bambu_family" (x1/a1/h2, vom Nutzer beim
        # Anlegen gewaehlt) wird ueber BAMBU_FAMILY_TO_FTPS_PROFILE auf
        # ein TATSAECHLICHES Verbindungsprofil abgebildet - fuer "h2"
        # aktuell identisch zu "x1" (siehe dortiger Kommentar). Die
        # Alternierung selbst bleibt unveraendert: das ermittelte Profil
        # steht an erster UND dritter Stelle, das jeweils andere Profil
        # (meist "a1") bleibt als automatischer Fallback fuer Versuch 2
        # erhalten.
        known_family = self.cfg.get("bambu_family", "x1")
        known_profile = BAMBU_FAMILY_TO_FTPS_PROFILE.get(known_family, "x1")
        other_profile = "a1" if known_profile == "x1" else "x1"
        profile_pattern = [known_profile, other_profile, known_profile]
        attempts = []
        for attempt in range(1, 4):
            profile_name = profile_pattern[attempt - 1]
            label = f"Profil {profile_name}"
            try:
                self._ftps_upload_once(local_path, remote_name, on_progress=on_progress, profile_name=profile_name)
                return
            except (OSError, RuntimeError, subprocess.SubprocessError) as e:
                attempts.append(f"Versuch {attempt} ({label}): {e}")
                # v2.2.6: "553 Could not create file" ist KEIN Verbindungs-/
                # TLS-Problem, sondern eine inhaltliche Ablehnung durch den
                # FTP-Server des Druckers (Anmeldung und TLS haben also
                # funktioniert) - weitere Versuche mit anderem TLS-Profil
                # sind sinnlos. Typische Ursache: am Drucker ist kein
                # beschreibbarer Speicher eingebunden. Bei der H2-Serie
                # (H2D/H2S, ebenso P2S) erreicht FTPS AUSSCHLIESSLICH den
                # USB-Stick, NICHT den internen Speicher (Bambu Studio
                # nutzt fuer den internen Speicher einen eigenen,
                # undokumentierten Weg) - ohne eingesteckten USB-Stick
                # scheitert jeder FTPS-Upload genau so. Quellen:
                # synman/bambu-printer-manager Issue #64 ("FTPS reaches the
                # USB stick and nothing else"), Bambu-Wiki "Failed to send
                # print files" (Speichermedium fehlt/voll/zu langsam).
                if "553" in str(e):
                    raise RuntimeError(
                        f"Der Drucker hat das Anlegen der Datei abgelehnt "
                        f"(FTP 553 \"Could not create file\") - die Verbindung "
                        f"selbst funktioniert, aber am Drucker ist kein "
                        f"beschreibbarer Speicher verfuegbar.\n"
                        f"Bei H2D/H2S (und P2S): Uploads per LAN/FTPS landen "
                        f"AUSSCHLIESSLICH auf einem eingesteckten USB-Stick, "
                        f"nicht im internen Speicher - bitte einen USB-Stick "
                        f"(FAT32 oder exFAT, mind. USB 2.0) einstecken und am "
                        f"Druckerdisplay pruefen, dass er erkannt wird.\n"
                        f"Bei X1/P1/A1: pruefen, ob eine microSD-Karte "
                        f"eingesteckt, erkannt und nicht voll/schreibgeschuetzt "
                        f"ist.\n"
                        f"Details: Versuch {attempt} ({label}): {e}"
                    )
                if attempt < 3:
                    time.sleep(1.5 * attempt)
        attempts_text = "\n".join(attempts)
        raise RuntimeError(
            f"FTPS-Upload nach 3 Versuchen fehlgeschlagen:\n{attempts_text}\n"
            f"Falls das auf eine PASV-Datenverbindung hinweist: bitte pruefen, "
            f"ob Dashboard-Rechner und Drucker im selben Netzwerksegment ohne "
            f"Client-/AP-Isolation und ohne dazwischenliegende Firewall/VPN/"
            f"Docker-NAT sind. Ansonsten: Developer Mode am Drucker pruefen "
            f"und ob am Display selbst ein Fehler angezeigt wird."
        )

    def _ftps_upload_once(self, local_path: str, remote_name: str, on_progress=None, profile_name: str = "x1"):
        # ------------------------------------------------------------
        # WICHTIG (v1.5.3) - Der Upload laeuft ueber eine SEPARATE,
        # eigenstaendig mitgelieferte Helfer-exe (FtpsUploadHelper),
        # NICHT mehr per Selbstaufruf der Haupt-exe mit einem
        # versteckten Sentinel-Flag (wie in v1.5.1/v1.5.2).
        #
        # Vorgeschichte: Trotz Prozess-Isolation (v1.5.1) und MQTT-Pause
        # waehrend des Uploads (v1.5.2) scheiterte der Upload im
        # Dashboard weiterhin reproduzierbar - selbst auf einem
        # komplett isolierten Testnetzwerk mit nur Windows Defender,
        # mit identischer Datei, bei der ein eigenstaendiges Diagnose-
        # Tool (ftps_test_minimal.py, praktisch identische FTPS-Logik)
        # im direkten Vergleich zuverlaessig funktionierte. Der einzige
        # verbleibende strukturelle Unterschied: das Dashboard rief
        # sich SELBST mit einem versteckten Kommandozeilen-Argument neu
        # auf ("--ftps-upload-worker"). Ein Programm, das eine Kopie
        # von sich selbst mit einem versteckten Flag startet, ist ein
        # Verhaltensmuster, das Sicherheitssoftware (u. a. Windows
        # Defender) aehnlich wie manche Schadsoftware-Lademechanismen
        # behandeln kann - mit moeglichen Auswirkungen auf dessen
        # Netzwerkverkehr, auch ohne dass etwas sichtbar blockiert wird.
        #
        # Loesung: eine separate, eindeutig benannte Helfer-exe
        # (FtpsUploadHelper.exe, aus ftps_upload_helper.py gebaut, liegt
        # neben der Haupt-exe) wird stattdessen aufgerufen. "Programm A
        # startet Programm B" ist ein voellig normaler, unauffaelliger
        # Vorgang fuer Sicherheitssoftware. Der Selbstaufruf-Mechanismus
        # (_run_ftps_upload_worker() weiter unten) bleibt als Fallback
        # bestehen, falls die Helfer-exe (noch) nicht gefunden wird
        # (z. B. im Entwicklungsbetrieb ohne vorherigen Build).
        #
        # WICHTIG (v1.5.8): `profile_name` ("x1"/"a1", siehe
        # FTPS_PROFILES) wird als 5. Kommandozeilen-Argument an die
        # Helfer-exe bzw. den Selbstaufruf-Fallback durchgereicht -
        # siehe _ftps_upload() fuer die Begruendung (X1-Serie braucht
        # TLS-1.2-Deckel + Sitzungs-Wiederverwendung, A1 Mini braucht
        # freie TLS-Aushandlung ohne Sitzungs-Wiederverwendung).
        # ------------------------------------------------------------
        helper_path = _find_ftps_upload_helper()
        if helper_path:
            cmd = [helper_path, self.cfg["ip"], self.cfg["access_code"], local_path, remote_name, profile_name]
        else:
            exe = sys.executable
            if getattr(sys, "frozen", False):
                cmd = [exe, "--ftps-upload-worker", self.cfg["ip"], self.cfg["access_code"], local_path, remote_name, profile_name]
            else:
                cmd = [exe, os.path.abspath(__file__), "--ftps-upload-worker",
                       self.cfg["ip"], self.cfg["access_code"], local_path, remote_name, profile_name]

        total_size = os.path.getsize(local_path)
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

        result = None
        try:
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except Exception:
                    continue  # unerwartete Ausgabe ignorieren, kein Grund zum Abbruch
                if msg.get("type") == "progress":
                    if on_progress:
                        try:
                            on_progress(msg.get("sent", 0), msg.get("total", total_size))
                        except Exception:
                            pass
                elif msg.get("type") == "diag":
                    # v2.2.9: FTPS-Verzeichnislisting aus dem Upload-
                    # Subprozess (Helfer-exe oder Selbstaufruf-Fallback,
                    # siehe dortiger Kommentar) - dient ausschliesslich der
                    # Fehlersuche zum offenen H2S-Druckstart-Problem
                    # ("Nicht unterstuetzter Pfad oder Name der
                    # Druckdatei", siehe UEBERGABE.md v2.2.6/v2.2.7) und
                    # aendert am Upload-Ablauf selbst nichts.
                    print(f"[MK6] FTPS-Diagnose (Drucker='{self.cfg.get('name', self.id)}', "
                          f"Profil={profile_name}): {msg.get('message')}")
                elif msg.get("type") in ("done", "error"):
                    result = msg
        finally:
            try:
                proc.wait(timeout=30)
            except Exception:
                proc.kill()
                proc.wait()

        if result is None:
            stderr_text = ""
            try:
                stderr_text = (proc.stderr.read() or "").strip()
            except Exception:
                pass
            raise RuntimeError(
                f"Upload-Prozess wurde beendet, ohne ein Ergebnis zu melden "
                f"(Exit-Code {proc.returncode}).{(' ' + stderr_text) if stderr_text else ''}"
            )

        if result.get("type") == "error":
            sent = result.get("sent", 0)
            total = result.get("total", total_size)
            percent = int(sent * 100 / total) if total else 0
            raise RuntimeError(
                f"Verbindung ist waehrend der Dateiuebertragung abgebrochen "
                f"(bei {sent}/{total} Bytes, {percent}%): {result.get('message')}. "
                f"Die Datei ist damit unvollstaendig auf dem Drucker "
                f"gelandet (falls ueberhaupt)."
            )

        if on_progress:
            on_progress(total_size, total_size)

    def _set_ipcam_timelapse(self, enabled: bool):
        """Schaltet die GERAETESEITIGE (persistente) Zeitraffer-
        Einstellung der Kamera um - zusaetzlich zum (nur job-bezogenen)
        Feld "timelapse" im project_file-Druckstart-Befehl (siehe
        _request_print()).

        Hintergrund (Nutzermeldung v2.13.0): "es wird auch ein
        Zeitraffer-Video aufgenommen, wenn es beim Uebertragen durch das
        Dashboard abgewaehlt war". Recherche in der bereits im Projekt
        als vertrauenswuerdig genutzten Quelle Doridian/OpenBambuAPI
        (GitHub, `mqtt.md`) zeigt: das "timelapse"-Feld im
        project_file-Befehl ist offenbar nur ein Hinweis fuer den
        jeweiligen Druckauftrag, waehrend die TATSAECHLICHE Aufnahme von
        einer DAVON GETRENNTEN, am Geraet persistenten Einstellung
        gesteuert wird (im Status-Report als `ipcam.timelapse`
        sichtbar, "enable"/"disable"; umschaltbar per eigenem
        `camera`/`ipcam_timelapse`-Befehl). Steht diese - z. B. noch von
        Bambu Studio oder der Bambu-Handy-App - auf "enable", nimmt der
        Drucker weiterhin ein Zeitraffer-Video auf, UNABHAENGIG davon,
        was im project_file-Befehl steht. Diese Methode wird deshalb
        zusaetzlich (nicht ersatzweise) unmittelbar VOR dem eigentlichen
        Druckstart-Befehl aufgerufen, damit beide Werte uebereinstimmen.
        Ein Fehlschlag hierbei blockiert den Druckstart selbst NICHT
        (best effort, da unkritisch fuer den Druck an sich) - wird nur
        protokolliert."""
        if not self._client or not self.status.get("connected"):
            return
        payload = {
            "camera": {
                "sequence_id": "0",
                "command": "ipcam_timelapse",
                "control": "enable" if enabled else "disable",
            }
        }
        req_topic = f"device/{self.cfg['serial']}/request"
        try:
            result = self._client.publish(req_topic, json.dumps(payload))
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                print(f"[MK6] Warnung: Zeitraffer-Geraeteeinstellung (ipcam_timelapse) "
                      f"konnte nicht an Drucker='{self.cfg.get('name', self.id)}' gesendet werden.")
        except Exception as e:
            print(f"[MK6] Warnung: Fehler beim Senden der Zeitraffer-Geraeteeinstellung "
                  f"an Drucker='{self.cfg.get('name', self.id)}': {e}")

    def _request_print(self, remote_name: str, ams_summary: dict = None):
        if not self._client or not self.status.get("connected"):
            raise RuntimeError(
                "Keine aktive MQTT-Verbindung zum Drucker - Druckauftrag "
                "kann nicht gestartet werden."
            )
        ams_summary = ams_summary or {}
        # v2.13.0: VOR dem eigentlichen Druckstart-Befehl zusaetzlich die
        # geraeteseitige (persistente) Zeitraffer-Einstellung passend zur
        # Nutzer-Checkbox setzen - siehe _set_ipcam_timelapse() fuer die
        # ausfuehrliche Begruendung (Fehlerbehebung: bisher wurde nur das
        # job-bezogene "timelapse"-Feld im project_file-Befehl gesetzt,
        # was die persistente Geraete-Einstellung nicht beeinflusst hat).
        self._set_ipcam_timelapse(bool(ams_summary.get("timelapse", False)))
        # WICHTIG (v1.5.6): Der Befehl enthielt bisher nur eine Teilmenge
        # der von Bambu Studio selbst gesendeten Felder. Recherche nach
        # einem gemeldeten Problem ("Druck startet, haengt dann aber beim
        # Materialladen - nur bei bestimmten Materialien wie ASA-CF, PLA
        # unbetroffen") ergab per Vergleich mit mehreren unabhaengigen,
        # dokumentierten Referenz-Payloads (Cinder's Blog "Bambu AMS
        # Filament Mapping", als "funktioniert zuverlaessig" bestaetigt;
        # OpenBambuAPI-Projekt, Doridian/OpenBambuAPI auf GitHub): es
        # fehlten mehrere Felder, allen voran `bed_type` - ohne dieses
        # Feld ist unklar, welchen Druckbett-Typ die Firmware annimmt,
        # was insbesondere bei anspruchsvolleren Materialien (hohe
        # Bett-/Duesentemperatur, wie ASA-CF) zu Problemen im weiteren
        # Startablauf fuehren kann. Ergaenzt um den vollstaendigen,
        # dokumentierten Feldsatz - alle zusaetzlichen Felder sind laut
        # beiden Quellen fuer lokale (nicht Cloud-)Drucke unkritisch mit
        # "0" bzw. "auto" zu befuellen.
        job_name = os.path.splitext(os.path.splitext(remote_name)[0])[0] or remote_name
        # v2.2.10: Nutzer lieferte fuer einen H2S mit eingestecktem
        # USB-Stick den vollstaendigen Beweis: das FTPS-Verzeichnislisting
        # (v2.2.9-Diagnose) zeigt die hochgeladene Datei DIREKT im
        # FTP-Wurzelverzeichnis (kein "cache"-Unterordner, widerlegt die
        # in UEBERGABE.md v2.2.9 dokumentierte Cache-Vermutung) - der
        # bisher gesendete Pfad "file:///sdcard/<datei>" zeigt also exakt
        # dorthin, wo die Datei tatsaechlich liegt, und trotzdem lehnt der
        # Drucker ihn mit "Nicht unterstuetzter Pfad oder Name der
        # Druckdatei" ab. Naheliegende Erklaerung: der Alias "sdcard"
        # selbst ist bei der H2-Serie (kein physischer SD-Kartenslot,
        # anders als X1/P1/A1) nicht gueltig. Die aktiv gepflegte
        # Referenzbibliothek bambulabs_api (in diesem Projekt bereits seit
        # v1.5.6 als vertrauenswuerdige Quelle fuer andere project_file-
        # Felder genutzt, OHNE eigene H2/X1-Fallunterscheidung) verwendet
        # fuer ALLE Modelle einheitlich "ftp:///<datei>" statt eines
        # storage-spezifischen Alias - passt exakt zu unserem Datei-Layout
        # (Datei liegt flach im FTP-Wurzelverzeichnis, kein Unterordner).
        # Um das seit MK5 bestaetigt funktionierende Verhalten bei X1/A1/
        # P1/X2 NICHT zu riskieren, wird diese Umstellung bewusst nur fuer
        # die Familien angewendet, bei denen der bisherige Pfad
        # nachweislich scheitert bzw. dieselbe Speicher-Eigenart wie H2
        # hat (P2S laut Bambu selbst technisch mit H2D/H2S verwandt, siehe
        # BAMBU_FAMILY_TO_FTPS_PROFILE oben) - experimentell, bis der
        # Nutzer den tatsaechlichen Druckstart bestaetigt oder verwirft.
        bambu_family = self.cfg.get("bambu_family", "x1")
        if bambu_family in ("h2", "p2"):
            print_url = f"ftp:///{remote_name}"
        else:
            print_url = f"file:///sdcard/{remote_name}"
        payload = {
            "print": {
                "sequence_id": "0",
                "command": "project_file",
                "param": "Metadata/plate_1.gcode",
                "url": print_url,
                "bed_type": "auto",
                "project_id": "0",
                "profile_id": "0",
                "task_id": "0",
                "subtask_id": "0",
                "subtask_name": job_name,
                "use_ams": bool(ams_summary.get("use_ams")),
                # v2.11.0: vorher fest auf False - jetzt vom Nutzer im
                # AMS-Zuweisungs-Dialog beim Druckstart waehlbar (siehe
                # amsModalTimelapse-Checkbox im Frontend sowie
                # send_print()/start_confirm_print_job(), die den Wert bis
                # hierher durchreichen). Fehlt der Wert (z. B. Reprint/
                # FarmBot-Pfad ohne eigene Checkbox), bleibt der bisherige
                # Standard False erhalten - keine Verhaltensaenderung fuer
                # diese Pfade.
                "timelapse": bool(ams_summary.get("timelapse", False)),
                # WICHTIG (v1.6.0): Bisher fest auf False, obwohl die
                # etablierte Referenzbibliothek "bambulabs_api" hierfuer
                # den Standardwert True verwendet
                # (PrinterMQTTClient.start_print_3mf(..., flow_calibration:
                # bool = True), siehe bambutools.github.io/bambulabs_api).
                # Ein gemeldetes Problem ("Mehrfarbdruck bleibt vor dem
                # Aufheizen haengen, Einzelfarb-Drucke funktionieren")
                # passt zu einer fehlenden Fluss-Kalibrierung: Mehrfarb-
                # Drucke brauchen zwingend Spuelvorgaenge beim Farbwechsel,
                # die ohne Kalibrierungsdaten offenbar zu einem Haengen-
                # bleiben schon vor dem eigentlichen Druckstart fuehren
                # koennen. Auf True umgestellt, um dem bestaetigten
                # Referenzverhalten zu entsprechen.
                # v2.13.0: vorher fest auf True - jetzt vom Nutzer im
                # AMS-Zuweisungs-Dialog beim Druckstart abwaehlbar (siehe
                # amsModalFlowCali-Checkbox im Frontend sowie
                # send_print()/start_confirm_print_job(), die den Wert bis
                # hierher durchreichen). Fehlt der Wert (z. B. Reprint/
                # FarmBot-Pfad ohne eigene Checkbox), bleibt der bisherige
                # Standard True erhalten - keine Verhaltensaenderung fuer
                # diese Pfade.
                "flow_cali": bool(ams_summary.get("flow_cali", True)),
                # v2.12.0: vorher fest auf True - jetzt vom Nutzer im
                # AMS-Zuweisungs-Dialog beim Druckstart abwaehlbar (siehe
                # amsModalBedLeveling-Checkbox im Frontend sowie
                # send_print()/start_confirm_print_job(), die den Wert bis
                # hierher durchreichen). Fehlt der Wert (z. B. Reprint/
                # FarmBot-Pfad ohne eigene Checkbox), bleibt der bisherige
                # Standard True erhalten - keine Verhaltensaenderung fuer
                # diese Pfade.
                "bed_leveling": bool(ams_summary.get("bed_leveling", True)),
                "layer_inspect": True,
                "vibration_cali": True,
            }
        }
        # v2.18.0: Duesenversatz-Kalibrierung ueberspringen (Mehr-Duesen-
        # Drucker H2D/H2D Pro/H2C/X2D). Quellen (RECHERCHIERT, nicht an
        # Hardware getestet): Feld "nozzle_offset_cali" im project_file-
        # Befehl, Werte 0 = aus / 1 = an / 2 = automatisch (u. a. Bambuddy
        # start_print, H2C-Messung in eh-homelab/ScadBuddy #8921, X2D-
        # Capture in omars-lab/3d-models #507; Bambu Studio sendet
        # standardmaessig "auto"). Bewusst NUR bei abgewaehlter Option
        # gesendet (0): ohne Haken im Dialog bleibt der Befehl EXAKT wie
        # bisher (Drucker nimmt seinen eigenen Standard) - keine
        # Verhaltensaenderung fuer bestehende Ablaeufe.
        if ams_summary.get("nozzle_offset_cali") is False:
            payload["print"]["nozzle_offset_cali"] = 0
        if ams_summary.get("mapping") is not None:
            payload["print"]["ams_mapping"] = ams_summary["mapping"]
            # v2.2.21: zusaetzliches "ams_mapping2"-Feld, NUR fuer die
            # H2-Serie (H2S/H2D/H2D Pro/H2C). Hintergrund: ein vom Nutzer
            # per Diagnose-Log eingefangener ECHTER project_file-Befehl
            # von Bambu Studio fuer einen H2D Pro (siehe UEBERGABE.md,
            # v2.2.20/v2.2.21) enthielt dieses Feld IMMER zusaetzlich zum
            # klassischen "ams_mapping" - ein paralleles Array mit
            # expliziten {"ams_id", "slot_id"}-Paaren statt eines flachen
            # Index, Platzhalter {"ams_id": 255, "slot_id": 255} fuer
            # nicht benoetigte Positionen. Vermutlich noetig, damit die
            # Firmware bei Druckern mit MEHREREN physischen Duesen (H2D/
            # H2D Pro) weiss, welcher Duese ein Filament zugeordnet ist -
            # ob das Feld bei den (vermutlich einduesigen) H2S/H2C
            # tatsaechlich gebraucht wird, ist nicht verifiziert, wird
            # hier aber aus Konsistenz zum beobachteten Verhalten fuer
            # die GESAMTE "h2"-Familie gesetzt. Bewusst NICHT fuer x1/a1/
            # p1/p2/x2 gesetzt, um das dort seit MK5 bestaetigt
            # funktionierende Verhalten nicht zu riskieren - fuer diese
            # Familien lag ohnehin kein Beweis vor, dass sie dieses Feld
            # ueberhaupt kennen oder brauchen.
            # v2.14.1: Nutzer-Meldung - derselbe Fehler ("AMS-Material-Array
            # konnte nicht abgerufen werden") trat bei einem X1 mit externer
            # Spule auf (PPA-CF). Recherche: der ausfuehrliche Artikel zu
            # synman/bambu-printer-manager (Issue #55, "External Spool
            # Mapping") nennt fuer den Druck von der externen Spule bei ALLEN
            # Modellen use_ams=False + flaches ams_mapping=[-1] (Firmware
            # lehnt rohe 254/255 dort ab) PLUS ams_mapping2 mit
            # {"ams_id":255,"slot_id":0} fuer einduesige Drucker (X1, A1, P1,
            # P2S, H2S); 254 nur bei echten Zweidueser-Modellen. Daher wird
            # ams_mapping2 jetzt auch bei x1/a1/p1/p2/x2 gesendet - aber NUR,
            # wenn ein benutztes Filament extern liegt (reine AMS-Drucke
            # bleiben unveraendert, das seit MK5 funktionierende Verhalten
            # wird nicht angetastet). Nicht an echter Hardware getestet.
            _ml = ams_summary.get("mapping") or []
            _used = ams_summary.get("used")
            _ext_used = any(
                int(m) < 0 and (_used is None or pos in {int(u) for u in _used})
                for pos, m in enumerate(_ml)
            ) and (_used is not None or all(int(x) < 0 for x in _ml))
            if self.cfg.get("bambu_family", "x1") == "h2" or _ext_used:
                # v2.14.0: Bugfix "AMS-Material-Array konnte nicht abgerufen
                # werden" beim Druck mit EXTERNER Spule (nicht ueber das AMS).
                # Recherche (synman/bambu-printer-manager, Issues #55/#62, mit
                # einem echten Bambu-Studio-Mitschnitt): fuer ein BENUTZTES
                # Filament auf der externen Spule erwartet die Firmware in
                # "ams_mapping2" {"ams_id": 255, "slot_id": 0} (einduesig /
                # rechter Halter), waehrend der Platzhalter {255, 255} nur fuer
                # NICHT benoetigte Positionen gilt; das flache "ams_mapping"
                # bleibt -1. Bisher wurde fuer externe Spulen faelschlich auch
                # der Platzhalter {255,255} gesendet. NICHT verifiziert/
                # unterstuetzt: linker externer Halter von Zweidueser-Modellen
                # (dort waere ams_id 254 noetig - die zugehoerige Duese des
                # Filaments wird hier nicht ausgewertet, siehe UEBERGABE.md).
                used = ams_summary.get("used")
                mapping_list = ams_summary["mapping"]
                if used is None:
                    # Unbekannt (z. B. Pfad ohne Angabe): ist KEIN Fach
                    # zugeordnet, gelten alle Positionen als externe Spule.
                    used_set = set(range(len(mapping_list))) if all(int(x) < 0 for x in mapping_list) else set()
                else:
                    used_set = {int(u) for u in used}
                ams_mapping2 = []
                for pos, m in enumerate(mapping_list):
                    pair = _flat_index_to_ams_pair(m)
                    if pair is None:
                        if pos in used_set:
                            ams_mapping2.append({"ams_id": 255, "slot_id": 0})
                        else:
                            ams_mapping2.append({"ams_id": 255, "slot_id": 255})
                    else:
                        ams_mapping2.append({"ams_id": pair[0], "slot_id": pair[1]})
                payload["print"]["ams_mapping2"] = ams_mapping2
        # v2.2.7: Nutzer meldete bei einem H2S (mit frisch eingestecktem
        # USB-Stick) den Druckerfehler "Nicht unterstuetzter Pfad oder
        # Name der Druckdatei" nach einem erfolgreichen FTPS-Upload.
        # Recherche (u. a. bambulab/BambuStudio Issue #8091 "Unable to
        # send file to Local Storage on H2S with properly formatted USB
        # drive", greghesp/ha-bambulab Issues #1512/#1520/#1521, Forum-
        # Thread "Inconsistent MQTT paths compared with FTP access")
        # zeigt: das exakte Pfad-/URL-Format, das die H2-Serie bei einem
        # USB-Stick (statt internem Speicher) fuer den MQTT-Druckstart-
        # Befehl erwartet, ist selbst in den aktivsten Community-Projekten
        # und laut Issue #8091 sogar in Bambu Studio selbst noch ungeklaert
        # (Stand dieser Recherche: offene, ungeloeste Issues ohne
        # bestaetigtes Ergebnis). Ein geratenes Pfad-Format wuerde gegen
        # die Projekt-Konvention verstossen, keine undokumentierten
        # Protokolldetails zu erfinden. Stattdessen: der tatsaechlich
        # gesendete Befehl wird protokolliert, damit bei einem erneuten
        # Fehlschlag echte Beweisdaten (statt Vermutungen) vorliegen.
        print(f"[MK6] Druckstart angefordert: Drucker='{self.cfg.get('name', self.id)}' "
              f"(Familie: {self.cfg.get('bambu_family', 'x1')}) url='{payload['print']['url']}' "
              f"param='{payload['print']['param']}' subtask_name='{job_name}'")
        req_topic = f"device/{self.cfg['serial']}/request"
        result = self._client.publish(req_topic, json.dumps(payload))
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError("MQTT-Befehl zum Druckstart konnte nicht gesendet werden.")

    # v2.9.0: laufenden Druck abbrechen ("print"/"command":"stop") - exakt
    # dieselbe "print"-Befehlsstruktur wie bei _request_print() oben
    # ("command"/"sequence_id"/"param"), hier mit "command": "stop" und
    # leerem "param". Quelle: die bereits an anderer Stelle in diesem
    # Projekt als vertrauenswuerdig zitierte Referenzbibliothek
    # bambulabs_api (PrinterMQTTClient.stop_print()) sendet exakt dieses
    # Payload - keine geratenen/undokumentierten Felder.
    def request_stop_print(self):
        if not self._client or not self.status.get("connected"):
            raise RuntimeError(
                "Keine aktive MQTT-Verbindung zum Drucker - Abbrechen ist "
                "gerade nicht moeglich."
            )
        payload = {
            "print": {
                "sequence_id": "0",
                "command": "stop",
                "param": "",
            }
        }
        req_topic = f"device/{self.cfg['serial']}/request"
        result = self._client.publish(req_topic, json.dumps(payload))
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError("MQTT-Befehl zum Abbrechen konnte nicht gesendet werden.")


def _parse_3mf_filaments(local_path: str):
    """Liest Filamentfarbe/-typ aus einer .gcode.3mf (ZIP-Container) und
    schraenkt sie auf die fuer DIESEN Druck (Plate 1 - das Dashboard
    druckt immer "Metadata/plate_1.gcode", siehe _request_print)
    tatsaechlich benoetigten Filamente ein.

    Quelle/Struktur (siehe UEBERGABE.md fuer Details, keine geratenen
    Felder): "Metadata/project_settings.config" (JSON) enthaelt die
    Arrays "filament_colour"/"filament_type" fuer ALLE im Projekt
    konfigurierten Filamente (0-basiert, parallel) - das koennen mehr
    sein, als auf einer einzelnen Platte tatsaechlich verwendet werden.
    "Metadata/slice_info.config" (XML) enthaelt pro Plate die WIRKLICH
    verbrauchten Filamente als <filament id="1" .../>-Elemente
    (1-basiert!). Nur diese Schnittmenge wird angezeigt/zugeordnet.

    Rein defensiv: Ist project_settings.config nicht auswertbar, wird
    eine leere Liste zurueckgegeben. Ist slice_info.config nicht
    vorhanden/auswertbar oder liefert keine Treffer fuer Plate 1, wird
    NICHT geraten, sondern auf die vollstaendige Filamentliste aus
    project_settings.config zurueckgefallen (sicherer, nur etwas
    weniger praezise als die Plate-gefilterte Liste).

    Gibt ein Tupel (filamente, gesamtanzahl) zurueck. WICHTIG (v1.6.2 -
    Bugfix): jedes Filament behaelt sein ORIGINALES 0-basiertes
    "index"-Feld aus project_settings.config, auch nach dem Filtern -
    dieser Wert MUSS als Position im finalen "ams_mapping"-Array an den
    Drucker verwendet werden (nicht die Position in der gefilterten
    Liste!), siehe ausfuehrliche Begruendung bei
    PrinterConnection.preview_print()."""
    try:
        with zipfile.ZipFile(local_path) as zf:
            with zf.open("Metadata/project_settings.config") as f:
                cfg = json.load(f)
    except Exception:
        return [], 0

    colours = cfg.get("filament_colour")
    types = cfg.get("filament_type")
    if not isinstance(colours, list) or not colours:
        return [], 0
    if not isinstance(types, list):
        types = []

    all_filaments = []
    for i, colour in enumerate(colours):
        ftype = types[i] if i < len(types) else ""
        all_filaments.append({
            "index": i,
            "color": _normalize_hex(colour),
            "type": (ftype or "").strip().upper(),
        })
    total_count = len(all_filaments)

    used_indices = _parse_plate1_used_filament_indices(local_path)
    if used_indices:
        filtered = [f for f in all_filaments if f["index"] in used_indices]
        if filtered:
            return filtered, total_count
    return all_filaments, total_count


def _parse_plate1_used_filament_indices(local_path: str):
    """Liest "Metadata/slice_info.config" (XML) und liefert die Menge
    der auf Plate 1 tatsaechlich verbrauchten Filament-Indizes
    (0-basiert), oder None, wenn die Datei fehlt/nicht auswertbar ist
    bzw. keine Plate mit index=1 gefunden wird - der Aufrufer faellt
    dann bewusst auf die volle Filamentliste zurueck statt zu raten."""
    try:
        with zipfile.ZipFile(local_path) as zf:
            with zf.open("Metadata/slice_info.config") as f:
                root = ET.parse(f).getroot()
    except Exception:
        return None

    for plate in root.findall("plate"):
        index_val = None
        for meta in plate.findall("metadata"):
            if meta.get("key") == "index":
                index_val = meta.get("value")
                break
        if index_val != "1":
            continue
        indices = set()
        for fil in plate.findall("filament"):
            fid = fil.get("id")
            if fid is None:
                continue
            try:
                indices.add(int(fid) - 1)  # 1-basiert (slice_info) -> 0-basiert
            except ValueError:
                continue
        return indices or None

    return None


def _normalize_hex(value):
    if not isinstance(value, str):
        return ""
    v = value.strip().lstrip("#").upper()
    return v[0:6] if len(v) >= 6 else ""


def _slot_to_flat_index(slot: str) -> int:
    """Wandelt den Slot-Bezeichner "<ams_unit>-<tray>" (wie ihn
    _apply_print_report weiter oben erzeugt) in den flachen AMS-Index
    um, den "ams_mapping" erwartet (Community-Konvention: 4 Faecher pro
    AMS-Einheit, siehe UEBERGABE.md Abschnitt 7 - nicht offiziell von
    Bambu dokumentiert).

    WICHTIG (v2.2.21 - jetzt per echtem MQTT-Mitschnitt verifiziert,
    siehe UEBERGABE.md): eine AMS HT (Einheit-ID >= 128, siehe
    _is_ams_ht_slot()) hat nur 1 Fach und wird NICHT nach dem "*4"-Schema
    behandelt - der vom Nutzer per Diagnose-Log (v2.2.20) eingefangene,
    echte project_file-Befehl von Bambu Studio zeigt fuer ein HT-Fach
    (Einheit-ID 128, Fach-ID 0) direkt den Wert 128 im "ams_mapping"-
    Array - OHNE Multiplikation. Fuer reguläre Einheiten (ID < 128)
    bleibt die bisherige, ebenfalls durch denselben Mitschnitt bestaetigte
    Formel (Einheit 0, Fach 1 -> Wert 1) unveraendert."""
    try:
        unit_str, tray_str = slot.split("-", 1)
        unit = int(unit_str)
        tray = int(tray_str)
        if unit >= 128:
            return unit + tray
        return unit * 4 + tray
    except Exception:
        return -1


def _flat_index_to_ams_pair(flat_index):
    """Kehrt _slot_to_flat_index() um: liefert (ams_id, slot_id) fuer
    einen gueltigen flachen Index, oder None fuer "kein Fach" (-1 oder
    nicht auswertbar). Rein mechanische Umkehrung der oben verifizierten
    Formel - KEINE neue Vermutung. Wird fuer das Zusatzfeld
    "ams_mapping2" gebraucht (siehe _request_print(), v2.2.21): der vom
    Nutzer eingefangene echte project_file-Befehl von Bambu Studio fuer
    einen H2D Pro enthielt NEBEN dem flachen "ams_mapping"-Array
    zusaetzlich ein paralleles "ams_mapping2"-Array mit expliziten
    {"ams_id": ..., "slot_id": ...}-Paaren pro Filament (Platzhalter
    {"ams_id": 255, "slot_id": 255} fuer nicht benoetigte Positionen -
    ANDERE Konvention als das "-1" von "ams_mapping"!)."""
    try:
        flat = int(flat_index)
    except (TypeError, ValueError):
        return None
    if flat < 0:
        return None
    if flat >= 128:
        return (flat, 0)
    return (flat // 4, flat % 4)


# v2.2.20: Bestaetigt per Recherche (Bambu-Produktseite fuer die AMS HT
# UND zwei unabhaengige, aktiv gepflegte Community-Projekte, die reale
# MQTT-Rohdaten zeigen - bambulab/BambuStudio Issue #7931 sowie
# TigerTag-Project/TigerSpool-RFID Issue #8): eine AMS HT hat GENAU 1
# Fach (nicht 4 wie AMS/AMS Pro/AMS 2 Pro) und meldet sich im MQTT-
# Status mit der AMS-Einheit-ID 128 (Tray-ID 0), NICHT mit einer
# fortlaufenden kleinen Zahl wie reguläre Einheiten (0, 1, 2, ...).
# Weitere AMS-HT-Einheiten in derselben Kette duerften ab 128 weiter
# hochzaehlen - das ist aber NICHT verifiziert, daher wird hier bewusst
# nur grob "Einheit-ID >= 128" als "ist eine AMS HT" gewertet (jede
# normale AMS-Einheit hat eine kleine ID im niedrigen einstelligen
# Bereich, 128 ist dafuer niemals plausibel).
def _is_ams_ht_slot(slot) -> bool:
    """Prueft anhand des Slot-Bezeichners "<ams_unit>-<tray>", ob das
    Fach zu einer AMS HT gehoert (Einheit-ID >= 128, siehe Kommentar
    oben). Liefert False bei nicht auswertbarem Slot-String (dann wird
    das Fach wie eine normale AMS-Einheit behandelt - kein Falsch-
    Positiv-Risiko, da eine echte AMS HT immer eine gueltige Zahl >= 128
    liefert)."""
    if not slot:
        return False
    try:
        unit_str, _tray_str = str(slot).split("-", 1)
        return int(unit_str) >= 128
    except (ValueError, TypeError):
        return False


def _types_compatible(want_type: str, tray_type: str) -> bool:
    """Prueft, ob zwei Materialtyp-Bezeichnungen (z. B. "PLA", "PLA
    BASIC", "ASA-CF") als kompatibel gelten duerfen fuer die
    automatische AMS-Zuordnung.

    WICHTIG (Bugfix): Ein reiner Teilstring-Vergleich ("want_type in
    tray_type or tray_type in want_type") hat einen gefaehrlichen
    Nebeneffekt: "ASA" ist ein Teilstring von "ASA-CF" - ein Fach mit
    normalem ASA wuerde damit faelschlich als passend fuer ein
    ASA-CF-Filament gelten (und umgekehrt), obwohl das voellig
    unterschiedliche Materialien mit unterschiedlichen Druck-
    eigenschaften sind (das gilt analog fuer alle Verbundwerkstoff-
    Varianten: PLA-CF, PETG-CF, PA-CF, PPS-CF, ABS-GF usw.). Traf das
    zufaellig auf ein farblich uebereinstimmendes Fach mit dem falschen
    Grundmaterial, wurde es automatisch vorgeschlagen und (wenn vom
    Nutzer uebernommen) an den Drucker gesendet - der RFID-Chip im Fach
    meldet dann ein anderes Material als im Slicer hinterlegt, was am
    Drucker typischerweise eine Bestaetigungs-Abfrage auf dem Display
    ausloest, die ohne jemanden vor Ort wie ein "Haengenbleiben beim
    Materialladen" wirkt.

    Deshalb: der Teil nach einem "-" (Verbundwerkstoff-Suffix wie "CF",
    "GF") muss auf beiden Seiten identisch sein - "ASA" (kein Suffix)
    und "ASA-CF" (Suffix "CF") gelten damit NICHT mehr als kompatibel.
    Der Teil vor dem "-" darf weiterhin locker verglichen werden (z. B.
    "PLA" vs. "PLA BASIC", beide ohne Suffix)."""
    if not want_type or not tray_type:
        return True  # nichts zum Vergleichen - nicht blockieren
    if want_type == tray_type:
        return True
    want_base, _, want_suffix = want_type.partition("-")
    tray_base, _, tray_suffix = tray_type.partition("-")
    if want_suffix != tray_suffix:
        return False  # z. B. "ASA" vs. "ASA-CF" - unterschiedliche Materialien
    return want_base in tray_base or tray_base in want_base


def _color_distance(hex_a: str, hex_b: str) -> int:
    """Euklidischer Abstand zweier 6-stelliger Hex-Farbwerte im RGB-Raum
    (0 = identisch, hoeher = unaehnlicher). Liefert eine sehr grosse Zahl
    (kein Match moeglich), wenn einer der beiden Werte nicht als 6-
    stellige Hex-Farbe geparst werden kann."""
    try:
        ar, ag, ab = int(hex_a[0:2], 16), int(hex_a[2:4], 16), int(hex_a[4:6], 16)
        br, bg, bb = int(hex_b[0:2], 16), int(hex_b[2:4], 16), int(hex_b[4:6], 16)
    except (ValueError, IndexError):
        return 10**9
    return int(((ar - br) ** 2 + (ag - bg) ** 2 + (ab - bb) ** 2) ** 0.5)


# WICHTIG (v1.6.6 - Bugfix): Bewusst gewaehlte, KONSERVATIVE Toleranz
# fuer die Farb-Zuordnung (siehe _find_matching_tray() unten). Vorher
# wurde ein EXAKTER Hex-Vergleich verlangt - das fuehrte zu einem
# bestaetigten, reproduzierbaren Fall: Die Slicer-Datei verlangte
# "PLA Blau", das AMS hatte tatsaechlich ein Fach mit blauem PLA
# bestueckt, trotzdem meldete der Dialog "Keine passende Farbe im AMS
# gefunden" - weil der vom Slicer verwendete Blau-Hexwert nicht
# BYTE-GENAU mit dem vom AMS/RFID gemeldeten Blau-Hexwert
# uebereinstimmte (beide von einem Menschen zweifellos als "Blau"
# bezeichnet, aber technisch unterschiedliche Werte, z. B. durch
# unterschiedliche Bambu-Filament-Profile). Der Wert 30 ist bewusst
# ENG gewaehlt (typische kleine Profil-/Rundungsabweichungen werden
# erfasst) - er reicht NICHT aus, um z. B. "Gruen" und "Hellgruen"
# (deutlich groesserer, beabsichtigter Farbunterschied) miteinander zu
# verwechseln, da eine falsche automatische Zuordnung (Druck in der
# physisch falschen Farbe) ein schlechteres Ergebnis waere als der
# sichere Rueckfall auf "Extern/manuell am Display".
COLOR_MATCH_TOLERANCE = 30


def _find_matching_tray(filament: dict, ams_trays: list, used_slots: set):
    """Sucht das AM BESTEN passende, noch nicht verwendete AMS-Fach:
    Farbe muss innerhalb von COLOR_MATCH_TOLERANCE liegen (siehe dort -
    bewusst eng, um keine tatsaechlich unterschiedlichen Farben zu
    verwechseln) und der Typ muss plausibel uebereinstimmen (z. B.
    angefordertes "PLA" passt zu Fach-Typ "PLA Basic", aber "ASA" passt
    NICHT zu "ASA-CF" - siehe _types_compatible()). Bei mehreren
    passenden Faechern gewinnt das mit der GERINGSTEN Farbabweichung
    (bei einem exakten Treffer aendert sich dadurch nichts). Liefert
    None statt zu raten, wenn nichts hinreichend gut passt.

    Seit v2.2.21 OHNE Sonderbehandlung von AMS-HT-Faechern (v2.2.20 hatte
    sie hier noch ausgeschlossen, siehe _slot_to_flat_index() fuer den
    seitdem korrigierten/verifizierten Hintergrund)."""
    want_color = filament.get("color") or ""
    want_type = filament.get("type") or ""
    if not want_color:
        return None
    best = None
    best_distance = None
    for tray in ams_trays:
        slot = tray.get("slot")
        if not slot or slot in used_slots:
            continue
        if tray.get("empty"):
            # v2.18.1: leeres Fach nie vorschlagen (z. B. schwarzes
            # Filament gegen die Platzhalterfarbe 000000 eines leeren Fachs)
            continue
        tray_color = _normalize_hex(tray.get("color"))
        if not tray_color:
            continue
        distance = _color_distance(want_color, tray_color)
        if distance > COLOR_MATCH_TOLERANCE:
            continue
        tray_type = (tray.get("type") or "").strip().upper()
        if not _types_compatible(want_type, tray_type):
            continue
        if best is None or distance < best_distance:
            best = tray
            best_distance = distance
    return best


def _run_ftps_upload_worker(argv):
    """Wird ausgefuehrt, wenn die exe/das Skript mit dem Sentinel-
    Argument "--ftps-upload-worker" gestartet wird (siehe Abzweig ganz
    oben im Programm, VOR jeglicher Flask-/MQTT-/DashboardApp-
    Initialisierung). Fuehrt AUSSCHLIESSLICH den FTPS-Upload durch -
    keine Drucker-Verbindungen, kein Flask, kein MQTT - und meldet
    Fortschritt/Ergebnis als einzelne JSON-Zeilen auf stdout, dann
    beendet sich der Prozess. Aufgerufen von
    PrinterConnection._ftps_upload_once() im Hauptprozess ueber
    subprocess.Popen() - siehe dortiger Kommentar fuer die Begruendung
    (Ressourcen-/Scheduling-Konkurrenz mit dem MQTT-Thread im
    Hauptprozess, wenn der Upload dort als Thread liefe). Nur der
    Fallback-Pfad, falls die separate FtpsUploadHelper-exe nicht
    gefunden wird - siehe _find_ftps_upload_helper()."""
    if len(argv) not in (4, 5):
        print(json.dumps({"type": "error", "message": "Falsche Anzahl Argumente fuer --ftps-upload-worker"}))
        return
    ip, access_code, local_path, remote_name = argv[:4]
    profile_name = argv[4] if len(argv) >= 5 and argv[4] in FTPS_PROFILES else "x1"
    profile = FTPS_PROFILES[profile_name]

    ctx = _build_ftps_context(profile)

    try:
        total_size = os.path.getsize(local_path)
    except OSError as e:
        print(json.dumps({"type": "error", "message": f"Datei nicht lesbar: {e}", "sent": 0, "total": 0}), flush=True)
        return

    sent = 0
    last_pct = -1

    def _progress_cb(block):
        nonlocal sent, last_pct
        sent += len(block)
        pct = int(sent * 100 / total_size) if total_size else 100
        if pct != last_pct:
            last_pct = pct
            print(json.dumps({"type": "progress", "sent": sent, "total": total_size}), flush=True)

    try:
        ftp = ImplicitFtpTls(context=ctx, reuse_session=profile["reuse_session"])
        # WICHTIG (v1.5.9): Timeout erhoeht (25s -> 120s) - siehe
        # ausfuehrliche Begruendung im identischen Kommentar in
        # ftps_upload_helper.py (dort die primaer verwendete
        # Implementierung; dieser Pfad ist nur der Fallback).
        ftp.connect(ip, 990, timeout=120)
        ftp.login("bblp", access_code)
        ftp.prot_p()
        ftp.set_pasv(True)
        # v2.2.9: identische Diagnose wie in ftps_upload_helper.py (dort
        # die primaer verwendete Implementierung) - siehe Kommentar dort
        # fuer die Begruendung. Dieser Pfad ist nur der Selbstaufruf-
        # Fallback, falls die Helfer-exe nicht gefunden wird.
        try:
            listing = ftp.nlst()
            print(json.dumps({
                "type": "diag",
                "message": f"FTPS-Verzeichnis vor Upload (NLST): {listing}",
            }), flush=True)
        except Exception as e:
            print(json.dumps({
                "type": "diag",
                "message": f"FTPS-Verzeichnislisting nicht moeglich: {e}",
            }), flush=True)
        with open(local_path, "rb") as f:
            if profile["skip_unwrap"]:
                _storbinary_no_unwrap(ftp, f"STOR {remote_name}", f, blocksize=8192, callback=_progress_cb)
            else:
                ftp.storbinary(f"STOR {remote_name}", f, blocksize=8192, callback=_progress_cb)
        try:
            ftp.quit()
        except Exception:
            try:
                ftp.close()
            except Exception:
                pass
        print(json.dumps({"type": "done", "sent": sent, "total": total_size}), flush=True)
    except Exception as e:
        print(json.dumps({"type": "error", "message": str(e), "sent": sent, "total": total_size}), flush=True)


class ImplicitFtpTls(ftplib.FTP_TLS):
    """ftplib.FTP_TLS kann von Haus aus nur explizites TLS (AUTH TLS).
    Bambu-Drucker verlangen auf Port 990 IMPLIZITES TLS (die Verbindung
    ist von Anfang an TLS-verschluesselt, kein AUTH-Kommando). Diese
    Subklasse wrappt den Socket direkt beim Verbindungsaufbau - dafuer
    zwingend noetig.

    WICHTIG (v1.5.8 - Profile statt Einzelschalter): Die X1-Serie
    (X1C/X1E, bestaetigt funktionsfaehig) und der A1 Mini (bestaetigt
    NICHT funktionsfaehig mit den bisherigen Einstellungen) brauchen
    unterschiedliche TLS-Konfigurationen. Ein isolierter Test von nur
    `reuse_session` (v1.5.7) hat gezeigt: Der A1-Mini-Timeout nach 100%
    uebertragener Bytes tritt UNABHAENGIG von `reuse_session` auf (mit
    UND ohne identisch) - die eigentliche Ursache lag also woanders.
    Beim Vergleich mit der zuletzt beim Nutzer bestaetigt funktionierenden
    Version (v1.4.5) fiel auf: dort war KEIN TLS-Versions-Deckel aktiv
    (`ctx.maximum_version` wurde erst spaeter, in v1.5.0 fuer die
    X1-Serie, wieder eingefuehrt) - TLS durfte sich frei aushandeln
    (typischerweise TLS 1.3). Deshalb jetzt zwei vollstaendige,
    benannte Profile statt einzelner Schalter (siehe `PROFILES` und
    `_ftps_upload()` fuer die Alternierung ueber die 3 Upload-Versuche):
      - "x1": TLS gedeckelt auf Version 1.2 + Sitzungs-Wiederverwendung
        fuer die Datenverbindung (X1-Serie/vsftpd braucht beides)
      - "a1": KEIN TLS-Versions-Deckel (freie Aushandlung) + KEINE
        Sitzungs-Wiederverwendung (entspricht dem zuletzt beim A1 Mini
        bestaetigt funktionierenden Verhalten aus v1.4.5)"""

    def __init__(self, *args, reuse_session: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        self._sock = None
        self._reuse_session = reuse_session

    @property
    def sock(self):
        return self._sock

    @sock.setter
    def sock(self, value):
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value)
        self._sock = value

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            if self._reuse_session:
                conn = self.context.wrap_socket(
                    conn, server_hostname=self.host, session=self.sock.session
                )
            else:
                conn = self.context.wrap_socket(conn, server_hostname=self.host)
        return conn, size


# Vollstaendige, benannte Verbindungsprofile fuer den FTPS-Upload -
# siehe Klassen-Docstring von ImplicitFtpTls oben fuer die Begruendung.
# Werden sowohl vom Sentinel-Fallback (_run_ftps_upload_worker()) als
# auch als Referenz fuer die an die separate Helfer-exe uebergebenen
# Profilnamen genutzt (siehe _ftps_upload()/_ftps_upload_once()).
# WICHTIG (v1.6.0): "a1" bekommt zusaetzlich "skip_unwrap": True - siehe
# ausfuehrliche Begruendung im identischen Kommentar in
# ftps_upload_helper.py (dort die primaer verwendete Implementierung).
FTPS_PROFILES = {
    "x1": {"cap_tls12": True, "reuse_session": True, "skip_unwrap": False},
    "a1": {"cap_tls12": False, "reuse_session": False, "skip_unwrap": True},
}

# WICHTIG (v1.6.7): Bildet die beim Anlegen eines Druckers gewaehlte
# Druckerfamilie ("x1"/"a1"/"h2"/"p1"/"p2"/"x2", siehe DashboardApp.
# add_printer()) auf ein tatsaechliches FTPS-Verbindungsprofil aus
# FTPS_PROFILES ab. Fuer H2 (H2S/H2D/H2D Pro/H2C, ergaenzt in v1.6.7)
# sowie P1 (P1P/P1S), P2 (P2S) und X2 (X2D, ergaenzt in v1.6.8) liegen
# noch KEINE eigenen Erkenntnisse zum FTPS-Verhalten vor - sie nutzen
# deshalb vorerst mangels anderer Informationen dasselbe Profil wie die
# X1-Serie:
#   - P1-Serie: laut Bambu-eigener Ankündigung technisch direkt vom X1
#     abgeleitet ("retained the core technology" der X1, nur guenstigere
#     Hardware/weniger Sensorik) - von den hier ergaenzten Familien am
#     ehesten tatsaechlich mit dem X1-Profil identisch.
#   - X2-Serie (X2D): offizieller Nachfolger der (im Maerz 2026
#     eingestellten) X1C/X1E-Modelle - ebenfalls vollwertige Linux-
#     Basis zu erwarten.
#   - P2-Serie (P2S): Nachfolger der P1-Serie, "combines the ...
#     P1-Series with next-generation technologies from the H2D/H2S" -
#     technische Abstammung nicht ganz eindeutig, aber ebenfalls eher
#     mit der X1-Serie als mit der leichtgewichtigeren A1-Serie
#     vergleichbar.
# Stellt sich das fuer eine dieser Familien als falsch heraus, genuegt
# es, hier den jeweiligen Eintrag zu aendern (ggf. mit einem eigenen,
# neuen Profil in FTPS_PROFILES, falls weder "x1" noch "a1" passen).
BAMBU_FAMILY_TO_FTPS_PROFILE = {
    "x1": "x1",
    "a1": "a1",
    "h2": "x1",  # vorlaeufig, siehe Kommentar oben
    "p1": "x1",  # vorlaeufig, siehe Kommentar oben
    "p2": "x1",  # vorlaeufig, siehe Kommentar oben
    "x2": "x1",  # vorlaeufig, siehe Kommentar oben
}

# v2.2.22: Welche Bambu-Familien ihren Kamera-Stream ueber RTSPS (Port
# 322, statt des rohen MJPEG-ueber-TLS-Protokolls auf Port 6000) liefern -
# siehe bambu_rtsp_mjpeg_generator() und /camera/<printer_id> unten fuer
# die vollstaendige Quellenlage. NUR "a1" bleibt aussen vor (nutzt
# weiterhin bambu_mjpeg_generator() auf Port 6000, seit MK5 bestaetigt
# funktionierend). Alle anderen bekannten Familien - X1/P1/P2 UND,
# entgegen einer frueheren, ZU KURZ GEGRIFFENEN Einschaetzung in dieser
# Codebasis, auch die H2-Serie (und vermutlich X2D) - verwenden laut
# mehreren unabhaengigen Quellen (Bambu-Forum-Thread "H2C RTSP for
# Camera?": ein Nutzer bestaetigt RTSPS-Verbindung auf einem H2C nach
# Aktivieren der separaten Druckereinstellung "LAN Only Liveview"/"LAN
# Mode Liveview"; ebenso Bambu-Forum "P2S: Lan Only Liveview while in
# Cloud Mode?") DIESELBE RTSPS-Methode wie X1/P1. Die in einer frueheren
# Recherche dieses Projekts vermutete eigene, undokumentierte
# "BRTC"-Kameraprotokoll fuer die H2-Serie beruhte auf einer Verwechslung:
# das beobachtete "brtc://emmc/..." aus dem project_file-Kommando (siehe
# UEBERGABE.md v2.2.20/21) ist ein DATEISPEICHER-Schema fuer den
# Druckstart, hat mit dem Kamera-Stream nichts zu tun - fuer Kamera
# nutzt auch die H2-Serie denselben "ipcam"-Mechanismus.
BAMBU_RTSPS_CAMERA_FAMILIES = {"x1", "p1", "p2", "h2", "x2"}


def _build_ftps_context(profile: dict):
    ctx = ssl._create_unverified_context()
    ctx.options |= getattr(ssl, "OP_IGNORE_UNEXPECTED_EOF", 0)
    if profile["cap_tls12"]:
        try:
            ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        except (AttributeError, ValueError):
            pass
    return ctx


def _storbinary_no_unwrap(ftp, cmd, fp, blocksize=8192, callback=None):
    """Wie ftplib.FTP.storbinary(), aber bewusst OHNE den abschliessenden
    Aufruf von conn.unwrap() bei TLS-Datenverbindungen - siehe
    ausfuehrliche Begruendung beim FTPS_PROFILES-Dict oben."""
    ftp.voidcmd("TYPE I")
    with ftp.transfercmd(cmd) as conn:
        while True:
            buf = fp.read(blocksize)
            if not buf:
                break
            conn.sendall(buf)
            if callback:
                callback(buf)
        # WICHTIG: bewusst KEIN conn.unwrap() hier.
    return ftp.voidresp()


# ----------------------------------------------------------------------
# WICHTIG: Sentinel-Abzweig fuer den isolierten FTPS-Upload-Kindprozess.
# Muss VOR jeglicher Flask-/MQTT-/DashboardApp-Initialisierung geprueft
# werden (siehe unten "dash = DashboardApp()") - sonst wuerde der
# Kindprozess unnoetig auch alle Drucker-Verbindungen aufbauen und
# einen zweiten Flask-Server starten. Wird von
# PrinterConnection._ftps_upload_once() ausgeloest, das die exe/das
# Skript mit "--ftps-upload-worker <ip> <access_code> <datei> <ziel>"
# neu aufruft (siehe dortiger Kommentar fuer die Begruendung).
# ----------------------------------------------------------------------
if len(sys.argv) > 1 and sys.argv[1] == "--ftps-upload-worker":
    _run_ftps_upload_worker(sys.argv[2:])
    sys.exit(0)


def _argb_to_css(hexval):
    if not hexval or len(hexval) < 6:
        return "#666666"
    return "#" + hexval[0:6]


# ----------------------------------------------------------------------
# Kamera-Stream (Bambu Lab lokaler Kamera-Feed, Port 6000)
# ----------------------------------------------------------------------
def bambu_mjpeg_generator(ip: str, access_code: str, port: int = 6000):
    ctx = ssl._create_unverified_context()
    raw_sock = socket.create_connection((ip, port), timeout=5)
    sock = ctx.wrap_socket(raw_sock)

    auth = bytearray()
    auth += struct.pack("<I", 0x40)
    auth += struct.pack("<I", 0x3000)
    auth += struct.pack("<I", 0)
    auth += struct.pack("<I", 0)
    user_bytes = b"bblp".ljust(32, b"\x00")
    code_bytes = access_code.encode("ascii").ljust(32, b"\x00")
    auth += user_bytes
    auth += code_bytes
    sock.write(auth)

    boundary = b"--frame"
    try:
        while True:
            header = _recv_exact(sock, 16)
            if header is None:
                break
            img_len = struct.unpack("<I", header[0:4])[0]
            payload_len = struct.unpack("<I", header[4:8])[0]
            if img_len == 0 or img_len > 5_000_000:
                break
            jpeg = _recv_exact(sock, img_len)
            if jpeg is None:
                break
            if payload_len > img_len:
                _recv_exact(sock, payload_len - img_len)
            yield (boundary + b"\r\n"
                   b"Content-Type: image/jpeg\r\n"
                   b"Content-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" +
                   jpeg + b"\r\n")
    finally:
        try:
            sock.close()
        except Exception:
            pass


def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        try:
            chunk = sock.recv(n - len(buf))
        except Exception:
            return None
        if not chunk:
            return None
        buf += chunk
    return buf


# ----------------------------------------------------------------------
# Kamera-Stream der X1/P1/P2/H2/X2-Serie (RTSPS, Port 322) - v2.2.22
#
# Anders als die A1-Familie (rohes MJPEG-ueber-TLS, Port 6000, siehe
# bambu_mjpeg_generator() oben) liefern alle anderen bekannten Bambu-
# Familien ihren Live-Kamera-Feed stattdessen als RTSPS-Stream (RTSP
# ueber TLS) auf Port 322 - siehe BAMBU_RTSPS_CAMERA_FAMILIES oben fuer
# die Quellenlage. Belege (mehrere unabhaengige Quellen, keine geratenen
# Werte):
#   - URL-Format "rtsps://bblp:<access_code>@<ip>:322/streaming/live/1"
#     (Benutzername "bblp" + Access Code als Passwort, wie beim
#     bestehenden MJPEG-Port-6000-Protokoll und beim FTPS-Upload) -
#     u. a. im Bambu-Forum-Thread "How to access camera on LAN ?
#     (firmware 01.06+)" von einem Nutzer per ffplay bestaetigt, sowie
#     identisch in der Referenzimplementierung "bambustudio_mcp"
#     (camera/stream.py, "rtsps://bblp:{access_code}@{host}:{port}/
#     streaming/live/1", Standardport 322).
#   - Vor dem eigentlichen Stream-Zugriff muss am Drucker ZUSAETZLICH
#     zum "Developer Mode" eine SEPARATE Einstellung aktiviert werden
#     ("LAN Only Liveview" bzw. "LAN Mode Liveview" je nach Firmware-
#     Uebersetzung, am Drucker-Display zu finden, NICHT identisch mit
#     dem vollen LAN-Only-Modus) - ohne diese Einstellung liefert der
#     MQTT-Report das Feld "ipcam.rtsp_url" als woertlichen String
#     "disable" statt einer echten URL. Dieses Verhalten ist in der
#     aktiv gepflegten Home-Assistant-Bambu-Lab-Integration
#     (greghesp/ha-bambulab, pybambu/models.py) exakt so implementiert
#     ("if self.rtsp_url == 'disable': ...") und wird hier genauso
#     ausgewertet (siehe _apply_print_report() und /camera/<printer_id>)
#     statt den rohen Verbindungsfehler von FFmpeg unkommentiert
#     durchzureichen.
#   - KORREKTUR einer frueheren, zu kurz gegriffenen Annahme dieses
#     Projekts: die H2-Serie braucht KEIN eigenes, undokumentiertes
#     Protokoll fuer die Kamera - sie nutzt denselben RTSPS-Mechanismus
#     wie X1/P1/P2 (siehe Kommentar bei BAMBU_RTSPS_CAMERA_FAMILIES).
#
# Technisch wird dafuer (anders als beim handgestrickten Parsing bei
# bambu_mjpeg_generator()) eine separate, extern mitgelieferte FFmpeg-
# Programmdatei als Subprozess gestartet (siehe _find_ffmpeg_binary()):
# FFmpeg uebernimmt Verbindungsaufbau, TLS-Handshake, RTSP-Signalisierung
# und - unabhaengig davon, ob der Drucker intern H.264, H.265 oder
# bereits MJPEG ueber RTSP sendet (nicht oeffentlich dokumentiert und
# fuer diese Implementierung auch nicht relevant, da FFmpeg jeden
# Eingabe-Codec automatisch erkennt/dekodiert) - die Neukodierung nach
# MJPEG fuer die Ausgabe. Ausgabeformat ist FFmpegs eingebauter
# "mpjpeg"-Muxer: er erzeugt direkt einen fertigen
# "multipart/x-mixed-replace"-Bytestrom (fester, im FFmpeg-Quellcode
# hart codierter Boundary-String "ffserver", siehe libavformat/mpjpeg.c)
# - die rohen Ausgabe-Bytes von FFmpeg koennen deshalb 1:1 als Flask-
# Response-Body durchgereicht werden, ganz ohne eigenes Frame-Parsing
# wie bei bambu_mjpeg_generator().
#
# "-rtsp_transport tcp": erzwingt TCP statt des RTSP-Standards UDP fuer
# die eigentliche Mediendaten-Uebertragung - in mehreren der oben
# genannten Quellen (u. a. "H2C RTSP for Camera?"-Thread: "ffplay with
# TCP transport successfully connected") ausdruecklich als notwendig
# fuer eine zuverlaessige Verbindung zu Bambu-Druckern genannt (UDP
# scheitert haeufig an lokalen Firewalls/NAT-internen Eigenheiten).
def _drain_ffmpeg_stderr(proc, log_label: str):
    """Liest die Standardfehlerausgabe des FFmpeg-Subprozesses fortlaufend
    in einem eigenen Thread mit und gibt jede Zeile ueber die Server-
    Konsole aus (Praefix "[MK6-FFMPEG]").

    ZWEI Gruende, warum das noetig ist (v2.2.23, nach einem Nutzerbericht
    "Kamera-Fenster laedt dauerhaft, weder Bild noch Fehlermeldung" fuer
    X1E/H2D Pro trotz aktivierter "LAN Only Liveview"):
      1. Diagnose: FFmpeg schreibt Verbindungs-/Protokollfehler nach
         stderr - ohne das mitzulesen, war bisher nicht erkennbar, WARUM
         FFmpeg haengt oder scheitert (reine Vermutung waere hier gegen
         die Projekt-Konvention).
      2. Ein bekanntes, von der Ursache unabhaengiges Python-
         subprocess-Problem: wird stderr=PIPE gesetzt, aber NIE gelesen
         (wie bisher), kann der interne Betriebssystem-Puffer dieser
         Pipe volllaufen (typischerweise bereits bei wenigen zehn KB) -
         FFmpeg blockiert dann beim naechsten Schreibversuch nach stderr
         UNBEGRENZT, komplett unabhaengig vom eigentlichen RTSPS-Problem.
         Das allein kann bereits ein "haengt fuer immer, ohne Fehler"-
         Bild erzeugen, wie vom Nutzer beschrieben."""
    try:
        for raw_line in iter(proc.stderr.readline, b""):
            line = raw_line.decode("utf-8", errors="ignore").rstrip()
            if line:
                print(f"[MK6-FFMPEG] ({log_label}): {line}")
    except Exception:
        pass


def bambu_rtsp_mjpeg_generator(ip: str, access_code: str, ffmpeg_path: str):
    rtsp_url = f"rtsps://bblp:{access_code}@{ip}:322/streaming/live/1"
    cmd = [
        ffmpeg_path,
        "-loglevel", "error",
        "-rtsp_transport", "tcp",
        # v2.2.23: Socket-I/O-Timeout (Verbindungsaufbau UND Lesen) in
        # Mikrosekunden - OHNE dieses Limit kann FFmpeg bei einer nicht
        # zustande kommenden RTSPS-Verbindung unbegrenzt haengen bleiben
        # (vom Nutzer genau so beobachtet: "Kamera-Fenster laedt
        # dauerhaft, weder Bild noch Fehlermeldung"). Der Optionsname
        # "timeout" ist die seit FFmpeg 4.4 (2021) aktuelle Bezeichnung
        # fuer den RTSP-Demuxer (siehe ffmpeg-protocols(1)); die aeltere
        # Bezeichnung "stimeout" wurde seitdem entfernt, nicht nur
        # umbenannt - ein FFmpeg-Build aus GyanD/codexffmpeg (siehe
        # build-exe.yml) ist aktuell genug, um nur den neuen Namen zu
        # kennen. 15 Sekunden als grosszuegiger, aber endlicher Wert.
        "-timeout", "15000000",
        # v2.2.24: Nutzer lieferte per [MK6-FFMPEG]-Mitschnitt (siehe
        # _drain_ffmpeg_stderr(), v2.2.23) den tatsaechlichen Fehler auf
        # echter X1E- UND H2D-Pro-Hardware: "[tls] Peer certificate
        # failed verification" -> "Error opening input: I/O error". Das
        # ist die eigentliche Ursache des in v2.2.22/23 beobachteten
        # Haengenbleibens, nicht (nur) das in v2.2.23 behobene stderr-
        # Deadlock-Risiko. Root Cause identifiziert (keine Vermutung,
        # klar belegt): FFmpeg 9.0 (das ueber GyanD/codexffmpeg bezogene,
        # zum Implementierungszeitpunkt aktuelle Release, siehe
        # build-exe.yml) hat den Standardwert der TLS-Zertifikatspruefung
        # ("tls_verify") von 0 (nicht pruefen) auf 1 (pruefen) umgestellt
        # - fuer die allermeisten TLS-Verbindungen (echte, von einer
        # oeffentlichen Zertifizierungsstelle signierte Zertifikate) eine
        # sinnvolle Verschaerfung, bricht hier aber die Verbindung zum
        # Drucker, der (wie bei der bestehenden FTPS-Datei-Uebertragung
        # und dem MJPEG-Port-6000-Protokoll auch) ein SELBSTSIGNIERTES
        # Zertifikat verwendet. Die aeltere FFmpeg-Generation, auf die
        # sich mehrere Forum-Berichte zur erfolgreichen RTSPS-Verbindung
        # noch stuetzten (siehe UEBERGABE.md v2.2.22), hatte diesen
        # strengen Standardwert noch nicht - daher dort kein Problem.
        # "-tls_verify 0" deaktiviert die Pruefung wieder explizit, genau
        # wie es das bereits bestehende `ssl._create_unverified_context()`
        # fuer den A1-MJPEG-Port-6000- und den FTPS-Upload-Pfad in diesem
        # Projekt ebenfalls tut (gleiche Begruendung: Drucker im eigenen
        # LAN, kein oeffentliches Zertifikat zu erwarten).
        "-tls_verify", "0",
        "-i", rtsp_url,
        "-an",
        "-c:v", "mjpeg",
        "-q:v", "5",
        "-r", "10",
        # v2.2.26: siehe ausfuehrliche Begruendung weiter unten (direkt vor
        # dem JPEG-Marker-Parsing) - "image2pipe" statt des zuvor
        # verwendeten "mpjpeg"-Muxers, weil Letzterer kein browserkompat-
        # ibles Multipart-Format erzeugt (recherchiert, nicht vermutet:
        # siehe libavformat/mpjpeg.c).
        "-f", "image2pipe",
        "-",
    ]
    # v2.2.25: Nutzer meldete nach v2.2.24 weiterhin keine Anzeige - diesmal
    # aber OHNE JEDE [MK6-FFMPEG]-Zeile in der Konsole (nur die normalen
    # Zugriffsprotokoll-Zeilen von Flask/Werkzeug). Das ist diagnostisch
    # wichtig: entweder haengt bereits der Start des FFmpeg-Subprozesses
    # selbst (Popen() kehrt nie zurueck - denkbar z. B. durch Antivirus-/
    # Windows-Defender-Pruefung einer frisch heruntergeladenen, unsignierten
    # ffmpeg.exe beim allerersten Ausfuehren, siehe dieselbe Problematik
    # bei FtpsUploadHelper.exe weiter oben in dieser Datei), oder FFmpeg
    # laeuft, haengt aber in einer Phase, die weder "-loglevel error"
    # noch die bisherige "-timeout"-Option abdecken. Ohne weitere, hier
    # bewusst NICHT geratene Protokolldetails sind explizite Logzeilen VOR
    # und NACH dem Start der einzige Weg, diese beiden Faelle sauber
    # auseinanderzuhalten - gleichzeitig wird ein evtl. Fehler beim Start
    # selbst (z. B. "nicht ausfuehrbar") jetzt abgefangen und sichtbar
    # gemacht statt (wie zuvor) unbemerkt im Generator unterzugehen: ein
    # Python-Generator fuehrt seinen Code erst bei der ERSTEN Iteration
    # aus, die bei einer Flask-Streaming-Response ERST beim Senden des
    # Response-Bodys erfolgt - zu diesem Zeitpunkt sind Status/Header
    # (200) laengst verschickt, das umgebende try/except in
    # /camera/<printer_id> kann einen hier auftretenden Fehler also gar
    # nicht mehr abfangen (greift nur fuer Fehler VOR dem ersten Yield-
    # Aufruf, siehe bereits bestehende, identische Einschraenkung bei
    # bambu_mjpeg_generator()).
    print(f"[MK6-FFMPEG] (Drucker-IP {ip}): Starte FFmpeg-Prozess fuer RTSPS-Kamera-Stream...")
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception as e:
        print(f"[MK6-FFMPEG] (Drucker-IP {ip}): FEHLER beim Start von FFmpeg: {e!r} "
              f"(Pfad: {ffmpeg_path!r})")
        return
    print(f"[MK6-FFMPEG] (Drucker-IP {ip}): FFmpeg-Prozess gestartet (PID {proc.pid}).")
    stderr_thread = threading.Thread(target=_drain_ffmpeg_stderr, args=(proc, f"Drucker-IP {ip}"), daemon=True)
    stderr_thread.start()
    # v2.2.26: Nutzer berichtete nach v2.2.25 (mit umfangreicher Diagnose-
    # Protokollierung) folgenden, schrittweise eingegrenzten Befund: FFmpeg
    # startet erfolgreich (PID bestaetigt), verbindet sich zum Drucker
    # (TLS/RTSP erfolgreich, keine Fehler), decodiert und re-encodiert den
    # H.264-Stream fehlerfrei zu MJPEG - ALLE folgenden, vom Nutzer auf
    # unsere Bitte hin durchgefuehrten Tests ergaben einwandfreie Bilder:
    #   1. Einzelbild per "-frames:v 1" direkt als JPG gespeichert: gut.
    #   2. Fortlaufende Aufnahme als einzelne JPG-Dateien (kein mpjpeg-
    #      Container): alle 104 Bilder gut.
    #   3. Fortlaufende Aufnahme MIT "-f mpjpeg" in eine Datei geschrieben,
    #      anschliessend mit FFmpeg selbst wieder in Einzelbilder zerlegt:
    #      alle Bilder gut (Dateigroesse ca. 90 MB fuer 10-15s, unauffaellig).
    #   4. Der tatsaechliche HTTP-Response des LAUFENDEN Flask-Servers
    #      wurde per "curl" (am Browser vorbei) 10 Sekunden lang in eine
    #      Datei aufgezeichnet (27,9 MB) und ebenfalls wieder in Einzel-
    #      bilder zerlegt: ebenfalls alle gut.
    #   Nur die Anzeige im Browser selbst (Chrome UND Firefox, sowohl ueber
    #   das Dashboard als auch per direktem URL-Aufruf) blieb durchgehend
    #   schwarz, ohne jede Fehlermeldung.
    # Das grenzt die Ursache zweifelsfrei auf das Byte-Format des von
    # FFmpeg per "-f mpjpeg" erzeugten Multipart-Streams selbst ein - nicht
    # auf Verbindung, Decoding, Flask-Uebertragung oder Pufferung. Recherche
    # im FFmpeg-Quellcode (libavformat/mpjpeg.c) bestaetigt den Grund: Der
    # mpjpeg-Muxer schreibt pro Bild exakt
    #     --ffserver\n Content-type: image/jpeg\n\n <JPEG-Daten> \n--ffserver\n
    # - also OHNE "Content-Length"-Header und nur mit "\n" (LF) statt dem
    # fuer HTTP-/MIME-Multipart (RFC 2046) eigentlich vorgeschriebenen
    # "\r\n" (CRLF) als Zeilenende. FFmpeg selbst kann diese Daten beim
    # erneuten Einlesen trotzdem korrekt interpretieren, weil sein eigener
    # Demuxer die JPEG-Bilder anhand ihrer binaeren Start-/Endmarker (siehe
    # unten) erkennt, unabhaengig von der Boundary-Textformatierung - genau
    # deshalb waren alle vier oben genannten FFmpeg-eigenen Tests
    # erfolgreich. Der strikte "multipart/x-mixed-replace"-Parser der
    # Browser fuer <img>-Tags verlangt dagegen eine korrekt begrenzte
    # Boundary/Header-Struktur und kann die Bildgrenzen in diesem Format
    # offenbar nicht zuverlaessig erkennen, was zu einem dauerhaft leeren/
    # schwarzen Bild ohne jede Fehlermeldung fuehrt - exakt das beobachtete
    # Verhalten.
    #
    # Die bereits bestehende, nachweislich funktionierende A1-Kamera
    # (bambu_mjpeg_generator() weiter oben) umgeht dieses Problem, indem
    # sie das Multipart-Format selbst erzeugt: boundary "--frame", CRLF-
    # Zeilenenden und ein expliziter "Content-Length"-Header pro Bild.
    # Fuer den RTSPS-Pfad bauen wir jetzt denselben, bereits bewaehrten
    # Mechanismus nach: FFmpeg liefert ueber den Standard-Muxer
    # "image2pipe" (siehe Kommandozeile oben) nur noch die rohen JPEG-
    # Bilddaten hintereinander, ohne jegliches Text-Wrapping. Wir trennen
    # diese Bilder anhand der im JPEG-Format fest definierten (nicht
    # geratenen) binaeren Marker auf: jedes JPEG beginnt mit dem SOI-Marker
    # 0xFFD8 ("Start of Image") und endet mit dem EOI-Marker 0xFFD9 ("End
    # of Image"). Mit diesen eindeutigen Grenzen verpacken wir jedes Bild
    # exakt wie bei der A1-Kamera erneut in ein korrektes Multipart-Format.
    SOI_MARKER = b"\xff\xd8"
    EOI_MARKER = b"\xff\xd9"
    MAX_FRAME_BUFFER_BYTES = 10_000_000  # Sicherheitsgrenze gegen unbegrenztes Wachstum bei kaputten/fehlenden Endmarkern
    buf = bytearray()
    try:
        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                exit_code = proc.poll()
                print(f"[MK6-FFMPEG] (Drucker-IP {ip}): Stream beendet "
                      f"(FFmpeg-Exitcode: {exit_code!r}).")
                break
            buf += chunk
            while True:
                start = buf.find(SOI_MARKER)
                if start == -1:
                    # Kein Bildanfang im Puffer - bis auf das letzte Byte
                    # verwerfen (falls der Marker genau an der Grenze
                    # zweier FFmpeg-Lesevorgaenge zerschnitten wurde).
                    if len(buf) > 1:
                        del buf[:-1]
                    break
                if start > 0:
                    del buf[:start]
                end = buf.find(EOI_MARKER, 2)
                if end == -1:
                    if len(buf) > MAX_FRAME_BUFFER_BYTES:
                        print(f"[MK6-FFMPEG] (Drucker-IP {ip}): Puffer ohne "
                              f"JPEG-Endmarker ueber {MAX_FRAME_BUFFER_BYTES} "
                              f"Bytes gewachsen - verwerfe Puffer.")
                        del buf[:]
                    break
                frame = bytes(buf[:end + 2])
                del buf[:end + 2]
                yield (b"--frame\r\n"
                       b"Content-Type: image/jpeg\r\n"
                       b"Content-Length: " + str(len(frame)).encode() + b"\r\n\r\n" +
                       frame + b"\r\n")
    except Exception as e:
        print(f"[MK6-FFMPEG] (Drucker-IP {ip}): FEHLER waehrend des Streamens: {e!r}")
    finally:
        # Verhindert, dass bei einem Browser-Tab-Wechsel/Schliessen des
        # Kamera-Fensters der FFmpeg-Subprozess (und damit die
        # RTSPS-Verbindung zum Drucker) unbemerkt weiterlaeuft - Flask
        # ruft den finally-Block eines Response-Generators zuverlaessig
        # auf, sobald die Verbindung zum Browser endet (auch bei
        # abgebrochener Uebertragung).
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.stdout.close()
        except Exception:
            pass
        try:
            proc.stderr.close()
        except Exception:
            pass


# v2.4.0: baut Benutzername/Passwort (getrennt in config.json gespeichert,
# siehe DashboardApp.add_rtsp_camera()) in die vom Nutzer hinterlegte
# RTSP(S)-URL ein, statt den Nutzer zu zwingen, sie selbst als
# "rtsp://user:pass@host:port/pfad" von Hand zusammenzusetzen - das
# scheitert bei Sonderzeichen im Passwort (z. B. "@", ":" oder "/"), die
# in dieser Position per RFC 3986 prozentkodiert werden muessten.
# urllib.parse.quote() uebernimmt genau das. Ist weder Benutzername noch
# Passwort gesetzt, bleibt die URL unveraendert (deckt weiterhin den
# Fall ab, dass der Nutzer die Zugangsdaten - wie vor v2.4.0 einzig
# moeglich - bereits selbst in die URL eingebaut hat). Sind sie gesetzt,
# ersetzen sie etwaige bereits in der URL enthaltene Zugangsdaten
# vollstaendig (eindeutiger Vorrang, keine Vermischung zweier Quellen).
def build_rtsp_url_with_auth(url: str, username: str, password: str) -> str:
    if not username and not password:
        return url
    parsed = urllib.parse.urlsplit(url)
    user_enc = urllib.parse.quote(username or "", safe="")
    pass_enc = urllib.parse.quote(password or "", safe="")
    credentials = user_enc + (":" + pass_enc if pass_enc else "")
    host = parsed.hostname or ""
    # v2.4.0: IPv6-Hosts muessen in der Netloc wieder in eckige Klammern
    # gefasst werden (urlsplit().hostname liefert sie OHNE Klammern
    # zurueck) - siehe RFC 3986 Abschnitt 3.2.2. Bambu/IP-Kameras im LAN
    # nutzen praktisch immer IPv4, das wird hier defensiv trotzdem korrekt
    # behandelt statt nur fuer IPv4 anzunehmen.
    if host and ":" in host:
        host = f"[{host}]"
    netloc = host + (f":{parsed.port}" if parsed.port else "")
    new_netloc = f"{credentials}@{netloc}" if credentials else netloc
    return urllib.parse.urlunsplit((parsed.scheme, new_netloc, parsed.path, parsed.query, parsed.fragment))


# v2.3.0: frei konfigurierbare, vom Drucker UNABHAENGIGE RTSP(S)-Kamera
# (z. B. eine Raumuebersichtskamera, siehe DashboardApp.add_rtsp_camera()).
# Bewusst eine EIGENSTAENDIGE Funktion statt einer Umbau/Parametrisierung
# von bambu_rtsp_mjpeg_generator() oben: Letztere ist auf echter X1E-/H2D-
# Pro-Hardware ausfuehrlich diagnostiziert und bestaetigt funktionsfaehig
# (siehe deren Kommentarblock) - additiv bleiben heisst hier, den bereits
# bewiesenen Pfad nicht anzufassen, auch wenn das etwas Code verdoppelt.
# Die FFmpeg-Kommandozeile und das JPEG-Marker-basierte Neuverpacken ins
# bewaehrte "--frame"-Multipart-Format (siehe ausfuehrliche Begruendung
# oben bei bambu_rtsp_mjpeg_generator()) sind identisch; einziger
# fachlicher Unterschied: die URL kommt hier bereits vollstaendig vom
# Nutzer (kein fest zusammengebautes "rtsps://bblp:<code>@<ip>:322/...")
# und "-tls_verify 0" wird nur bei "rtsps://"-URLs gesetzt (die Option
# existiert fuer reines "rtsp://" nicht/ist dort bedeutungslos, siehe
# ffmpeg-protocols(1): "tls_verify" gehoert zum TLS-Transport).
def generic_rtsp_mjpeg_generator(rtsp_url: str, ffmpeg_path: str, label: str):
    cmd = [
        ffmpeg_path,
        "-loglevel", "error",
        "-rtsp_transport", "tcp",
        "-timeout", "15000000",
    ]
    if rtsp_url.strip().lower().startswith("rtsps://"):
        cmd += ["-tls_verify", "0"]
    cmd += [
        "-i", rtsp_url,
        "-an",
        "-c:v", "mjpeg",
        "-q:v", "5",
        "-r", "10",
        "-f", "image2pipe",
        "-",
    ]
    print(f"[MK6-FFMPEG] (Kamera '{label}'): Starte FFmpeg-Prozess fuer RTSP-Kamera-Stream...")
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception as e:
        print(f"[MK6-FFMPEG] (Kamera '{label}'): FEHLER beim Start von FFmpeg: {e!r} "
              f"(Pfad: {ffmpeg_path!r})")
        return
    print(f"[MK6-FFMPEG] (Kamera '{label}'): FFmpeg-Prozess gestartet (PID {proc.pid}).")
    stderr_thread = threading.Thread(target=_drain_ffmpeg_stderr, args=(proc, f"Kamera '{label}'"), daemon=True)
    stderr_thread.start()
    SOI_MARKER = b"\xff\xd8"
    EOI_MARKER = b"\xff\xd9"
    MAX_FRAME_BUFFER_BYTES = 10_000_000
    buf = bytearray()
    try:
        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                exit_code = proc.poll()
                print(f"[MK6-FFMPEG] (Kamera '{label}'): Stream beendet "
                      f"(FFmpeg-Exitcode: {exit_code!r}).")
                break
            buf += chunk
            while True:
                start = buf.find(SOI_MARKER)
                if start == -1:
                    if len(buf) > 1:
                        del buf[:-1]
                    break
                if start > 0:
                    del buf[:start]
                end = buf.find(EOI_MARKER, 2)
                if end == -1:
                    if len(buf) > MAX_FRAME_BUFFER_BYTES:
                        print(f"[MK6-FFMPEG] (Kamera '{label}'): Puffer ohne "
                              f"JPEG-Endmarker ueber {MAX_FRAME_BUFFER_BYTES} "
                              f"Bytes gewachsen - verwerfe Puffer.")
                        del buf[:]
                    break
                frame = bytes(buf[:end + 2])
                del buf[:end + 2]
                yield (b"--frame\r\n"
                       b"Content-Type: image/jpeg\r\n"
                       b"Content-Length: " + str(len(frame)).encode() + b"\r\n\r\n" +
                       frame + b"\r\n")
    except Exception as e:
        print(f"[MK6-FFMPEG] (Kamera '{label}'): FEHLER waehrend des Streamens: {e!r}")
    finally:
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.stdout.close()
        except Exception:
            pass
        try:
            proc.stderr.close()
        except Exception:
            pass


# ----------------------------------------------------------------------
# Formlabs (Drucker, Wash L, Cure L) ueber die offizielle Local API
# ----------------------------------------------------------------------
def _walk_json(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, v
            yield from _walk_json(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk_json(item)


def _find_first(obj, candidate_keys):
    lowered = {c.lower() for c in candidate_keys}
    for k, v in _walk_json(obj):
        if isinstance(k, str) and k.lower() in lowered and v not in (None, ""):
            return v
    return None


FL_PROGRESS_KEYS = ["progress_percentage", "percent_complete", "progress",
                     "print_progress", "completion_percentage", "percentage"]
FL_FILE_KEYS = ["job_name", "print_file_name", "current_job_name",
                "file_name", "job", "print_name", "current_job"]
FL_MATERIAL_KEYS = ["material_name", "material", "cartridge_material",
                     "resin_type", "material_code", "tank_material"]
FL_STATE_KEYS = ["status", "state", "print_status", "device_status", "machine_state"]


class FormlabsLocalApiConnection:
    """Fragt den Status eines Formlabs-Geraets (Drucker, Form Wash L oder
    Form Cure L) ueber die offizielle "Formlabs Local API" ab.

    WICHTIG - Voraussetzung: Formlabs bietet KEINE direkt auf dem Geraet
    unter seiner eigenen IP erreichbare Status-API an. Die einzige von
    Formlabs offiziell dokumentierte Moeglichkeit, lokal per IP an
    Geraetestatus zu kommen, ist die "Formlabs Local API": dafuer muss
    zusaetzlich auf einem PC im selben Netzwerk (typischerweise dem PC,
    auf dem auch dieses Dashboard laeuft) das kostenlose Programm
    "PreFormServer" (Teil der normalen PreForm-Installation) im
    Hintergrund laufen, z. B. gestartet mit:

        PreFormServer.exe --port 44388

    Dieses Dashboard verbindet sich dann zu http://localhost:44388
    (konfigurierbar ueber "preform_server" in config.json) und fragt dort
    den Status des Geraets mit der hinterlegten IP-Adresse ab. Laeuft kein
    PreFormServer, bleibt die Karte zwangslaeufig ohne Daten - das ist eine
    Einschraenkung von Formlabs selbst, nicht dieses Programms.

    Die Original-Geraete "Form Wash" und "Form Cure" (ohne "L") haben laut
    Formlabs KEINE Netzwerkfunktion und koennen technisch nicht
    eingebunden werden - nur die "L"-Varianten (Form Wash L / Form Cure L).

    Das genaue JSON-Format der Geraeteantwort kann sich je nach
    Geraetetyp/Firmware unterscheiden. Diese Klasse durchsucht die Antwort
    daher defensiv nach den wichtigsten Feldern (siehe FL_*_KEYS oben),
    statt starre Schluessel vorauszusetzen.
    """

    POLL_INTERVAL_SEC = 5

    def __init__(self, printer_cfg: dict, preform_server_url: str):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.preform_url = (preform_server_url or DEFAULT_CONFIG["preform_server"]).rstrip("/")
        self.status = {
            "connected": False,
            "last_update": None,
            "progress": 0,
            "file_name": "-",
            "material": "-",
            "device_status": "UNKNOWN",
            "error": None
        }
        self._stop = False
        self._device_id = None

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _poll_loop(self):
        self._discover()
        while not self._stop:
            try:
                self._refresh()
            except urllib.error.URLError:
                self.status["connected"] = False
                self.status["error"] = (
                    f"PreFormServer unter {self.preform_url} nicht erreichbar. "
                    f"Laeuft PreFormServer.exe im Hintergrund?"
                )
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _http_json(self, method, path, payload=None):
        url = f"{self.preform_url}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method,
                                      headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8", errors="ignore")) if raw else {}

    def _discover(self):
        try:
            self._http_json("POST", "/discover-devices/",
                             {"ip_address": self.cfg["ip"], "timeout_seconds": 8})
        except Exception:
            pass

    def _refresh(self):
        data = self._http_json("GET", "/devices/")
        devices = data.get("devices", [])
        match = next((d for d in devices if d.get("ip_address") == self.cfg["ip"]), None)

        if not match:
            self.status["connected"] = False
            self.status["error"] = (
                "Geraet mit dieser IP wurde vom PreFormServer (noch) nicht gefunden. "
                "Pruefen: PreFormServer laeuft, Geraet ist eingeschaltet und im "
                "gleichen Netzwerk erreichbar."
            )
            return

        self.status["error"] = None
        self._device_id = match.get("id")
        detail = match
        if self._device_id:
            try:
                detail = self._http_json("GET", f"/devices/{self._device_id}/")
            except Exception:
                pass

        self.status["connected"] = bool(match.get("is_connected", True))

        state = _find_first(detail, FL_STATE_KEYS)
        if state:
            self.status["device_status"] = str(state).upper()

        progress_raw = _find_first(detail, FL_PROGRESS_KEYS)
        if progress_raw is not None:
            try:
                pct = float(progress_raw)
                if pct <= 1:
                    pct *= 100
                self.status["progress"] = round(pct, 1)
            except (TypeError, ValueError):
                pass

        file_name = _find_first(detail, FL_FILE_KEYS)
        if file_name:
            self.status["file_name"] = str(file_name)

        if self.cfg.get("type") == "formlabs":
            material = _find_first(detail, FL_MATERIAL_KEYS)
            if material:
                self.status["material"] = str(material)

        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")


# ----------------------------------------------------------------------
# OctoPrint (offiziell dokumentierte REST-API, https://docs.octoprint.org)
# ----------------------------------------------------------------------
class OctoPrintConnection:
    """Bindet einen 3D-Drucker mit angeschlossenem OctoPrint (z. B. an
    einem Raspberry Pi) genauso ein wie einen Bambu Lab Drucker: gleiche
    Kartenansicht mit Fortschritt, Dateiname, Temperaturen und Kamera.

    Benoetigt einen OctoPrint API-Key (OctoPrint -> Einstellungen ->
    API -> "API Key").

    Hinweis: OctoPrint liefert i. d. R. keine Kammertemperatur (nur
    Duesen- und Betttemperatur) und kein AMS-Aequivalent - diese Felder
    bleiben daher bei OctoPrint-Druckern leer, das ist kein Fehler.
    """

    POLL_INTERVAL_SEC = 3

    def __init__(self, printer_cfg: dict):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.status = {
            "connected": False,
            "last_update": None,
            "gcode_state": "UNKNOWN",
            "progress": 0,
            "file_name": "-",
            "chamber_temp": None,
            "nozzle_temp": None,
            "bed_temp": None,
            "nozzle_target_temp": None,
            "bed_target_temp": None,
            "remaining_min": None,
            "ams": [],
            "error": None
        }
        self._stop = False

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _poll_loop(self):
        while not self._stop:
            try:
                self._refresh()
            except urllib.error.URLError:
                self.status["connected"] = False
                self.status["error"] = "OctoPrint nicht erreichbar (IP/Port pruefen)."
            except urllib.error.HTTPError as e:
                self.status["connected"] = False
                if e.code == 403:
                    self.status["error"] = "OctoPrint hat den API-Key abgelehnt (403)."
                else:
                    self.status["error"] = f"OctoPrint HTTP-Fehler {e.code}."
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _base_url(self):
        scheme = "https" if self.cfg.get("https") else "http"
        port = int(self.cfg.get("port", 80))
        return f"{scheme}://{self.cfg['ip']}:{port}"

    def _get(self, path):
        url = self._base_url() + path
        req = urllib.request.Request(url, headers={"X-Api-Key": self.cfg.get("api_key", "")})
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8", errors="ignore")) if raw else {}

    # v2.9.0: laufenden Druck abbrechen - POST /api/job mit
    # {"command": "cancel"}, offiziell dokumentierter OctoPrint-Endpunkt
    # ("Issue a job command", docs.octoprint.org/en/master/api/job.html).
    def cancel_print(self):
        url = self._base_url() + "/api/job"
        body = json.dumps({"command": "cancel"}).encode()
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"X-Api-Key": self.cfg.get("api_key", ""), "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 409:
                raise RuntimeError(
                    "OctoPrint meldet: aktuell kein Druckauftrag aktiv, der "
                    "abgebrochen werden koennte (HTTP 409)."
                ) from e
            if e.code == 403:
                raise RuntimeError("OctoPrint hat den API-Key abgelehnt (403).") from e
            raise RuntimeError(f"OctoPrint lehnte den Abbruch-Befehl ab (HTTP {e.code}).") from e

    def _refresh(self):
        printer = self._get("/api/printer")
        job = self._get("/api/job")

        self.status["connected"] = True
        self.status["error"] = None

        state_text = (printer.get("state") or {}).get("text", "UNKNOWN")
        self.status["gcode_state"] = str(state_text).upper()

        temps = printer.get("temperature") or {}
        tool0 = temps.get("tool0") or {}
        bed = temps.get("bed") or {}
        if tool0.get("actual") is not None:
            self.status["nozzle_temp"] = tool0["actual"]
        if bed.get("actual") is not None:
            self.status["bed_temp"] = bed["actual"]
        # v2.11.0: Soll-/Zieltemperatur - offiziell dokumentiertes Feld
        # "target" im selben Temperatur-Objekt wie "actual"
        # (docs.octoprint.org, "PrinterState"-Schema).
        if tool0.get("target") is not None:
            self.status["nozzle_target_temp"] = tool0["target"]
        if bed.get("target") is not None:
            self.status["bed_target_temp"] = bed["target"]

        job_info = job.get("job") or {}
        file_info = job_info.get("file") or {}
        if file_info.get("name"):
            self.status["file_name"] = file_info["name"]

        progress = job.get("progress") or {}
        completion = progress.get("completion")
        if completion is not None:
            self.status["progress"] = round(completion, 1)

        remaining = progress.get("printTimeLeft")
        if remaining is not None:
            self.status["remaining_min"] = round(remaining / 60)

        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")


# ----------------------------------------------------------------------
# Creality (Klipper-basierte Modelle: K1 / K1C / K1 Max / K1 SE sowie
# jeder andere Klipper-faehige Creality-Drucker), ueber die offizielle
# Moonraker-API (https://moonraker.readthedocs.io)
# ----------------------------------------------------------------------
class CrealityConnection:
    """Bindet einen Creality-Drucker mit Klipper-Firmware ueber die
    offizielle Moonraker-API ein (das Backend hinter Fluidd/Mainsail).

    Die Moonraker-API selbst ist bei allen Klipper-faehigen Creality-
    Druckern identisch (K1, K1C, K1 Max, K1 SE, oder ein Ender/CR-Drucker
    mit Klipper-Umbau z. B. per Sonic Pad) - das in config.json hinterlegte
    "type"-Feld (creality_k1 / creality_k1c / creality_k1max /
    creality_k1se / creality_other) dient daher NUR der Beschriftung auf
    der Karte, nicht einer unterschiedlichen technischen Anbindung.

    WICHTIGE Voraussetzung: Auf den werkseitigen K1/K1C/K1 Max/K1 SE ist
    Moonraker NICHT vorinstalliert. Der Drucker muss zuerst per SSH
    "gerootet" und Moonraker manuell nachinstalliert werden (z. B. ueber
    das verbreitete Creality-Helper-Script) - siehe README fuer Details.
    Ist Moonraker nicht erreichbar, bleibt die Karte ohne Daten und zeigt
    einen entsprechenden Hinweis an.

    Neuere Modelle mit reinem "Creality OS" ohne Klipper (z. B. Ender-3 V3
    SE) werden bewusst NICHT unterstuetzt, da es dafuer keine offiziell
    dokumentierte lokale Status-API gibt - eine Anbindung waere reines
    Rätselraten wie zuvor beim ersten (fehlgeschlagenen) Formlabs-Versuch.
    """

    POLL_INTERVAL_SEC = 3

    def __init__(self, printer_cfg: dict):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.status = {
            "connected": False,
            "last_update": None,
            "gcode_state": "UNKNOWN",
            "progress": 0,
            "file_name": "-",
            "chamber_temp": None,
            "nozzle_temp": None,
            "bed_temp": None,
            "nozzle_target_temp": None,
            "bed_target_temp": None,
            "remaining_min": None,
            "ams": [],
            "error": None
        }
        self._stop = False
        self._chamber_object_name = None   # per Discovery ermittelt, falls vorhanden

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _poll_loop(self):
        self._discover_objects()
        while not self._stop:
            try:
                self._refresh()
            except urllib.error.URLError:
                self.status["connected"] = False
                self.status["error"] = "Moonraker nicht erreichbar (IP/Port pruefen, laeuft Moonraker auf dem Drucker?)."
            except urllib.error.HTTPError as e:
                self.status["connected"] = False
                self.status["error"] = f"Moonraker HTTP-Fehler {e.code}."
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _base_url(self):
        return f"http://{self.cfg['ip']}:{int(self.cfg.get('port', 7125))}"

    def _get(self, path):
        url = self._base_url() + path
        headers = {}
        if self.cfg.get("api_key"):
            headers["X-Api-Key"] = self.cfg["api_key"]
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8", errors="ignore")) if raw else {}

    # v2.9.0: laufenden Druck abbrechen - POST /printer/print/cancel,
    # offiziell dokumentierter Moonraker-Endpunkt (moonraker.readthedocs.io,
    # Abschnitt "Printer Administration").
    def cancel_print(self):
        url = self._base_url() + "/printer/print/cancel"
        headers = {}
        if self.cfg.get("api_key"):
            headers["X-Api-Key"] = self.cfg["api_key"]
        req = urllib.request.Request(url, data=b"", method="POST", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Moonraker lehnte den Abbruch-Befehl ab (HTTP {e.code}).") from e

    def _discover_objects(self):
        """Fragt einmalig ab, welche Klipper-Objekte auf diesem Drucker
        ueberhaupt existieren, um z. B. einen optionalen Kammer-
        Temperatursensor (falls per Klipper-Config vorhanden, z. B. beim
        K1 Max) nur dann mit abzufragen, wenn er wirklich da ist - fehlt
        er und wird trotzdem abgefragt, lehnt Moonraker die ganze Anfrage ab."""
        try:
            data = self._get("/printer/objects/list")
            objects = data.get("result", {}).get("objects", [])
            chamber = next(
                (o for o in objects if o.lower().startswith("temperature_sensor") and "chamber" in o.lower()),
                None
            )
            self._chamber_object_name = chamber
        except Exception:
            self._chamber_object_name = None

    def _refresh(self):
        objs = ["print_stats", "display_status", "extruder", "heater_bed"]
        if self._chamber_object_name:
            objs.append(self._chamber_object_name)
        query = "&".join(urllib.parse.quote(o) for o in objs)

        data = self._get(f"/printer/objects/query?{query}")
        status = (data.get("result") or {}).get("status", {})

        self.status["connected"] = True
        self.status["error"] = None

        ps = status.get("print_stats") or {}
        if ps.get("state"):
            self.status["gcode_state"] = str(ps["state"]).upper()
        if ps.get("filename"):
            self.status["file_name"] = ps["filename"]

        ds = status.get("display_status") or {}
        progress = ds.get("progress")
        if progress is not None:
            self.status["progress"] = round(float(progress) * 100, 1)

        extruder = status.get("extruder") or {}
        if extruder.get("temperature") is not None:
            self.status["nozzle_temp"] = round(extruder["temperature"], 1)
        # v2.11.0: Soll-/Zieltemperatur - offiziell dokumentiertes Feld
        # "target" im selben Objekt wie "temperature"
        # (moonraker.readthedocs.io, "Printer Objects" - extruder/
        # heater_bed), wird bereits mitgeliefert, da das ganze Objekt
        # ohne Feldauswahl abgefragt wird (siehe _refresh() oben).
        if extruder.get("target") is not None:
            self.status["nozzle_target_temp"] = round(extruder["target"], 1)

        bed = status.get("heater_bed") or {}
        if bed.get("temperature") is not None:
            self.status["bed_temp"] = round(bed["temperature"], 1)
        if bed.get("target") is not None:
            self.status["bed_target_temp"] = round(bed["target"], 1)

        if self._chamber_object_name and self._chamber_object_name in status:
            chamber_obj = status[self._chamber_object_name] or {}
            if chamber_obj.get("temperature") is not None:
                self.status["chamber_temp"] = round(chamber_obj["temperature"], 1)

        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")


# ----------------------------------------------------------------------
# Ultimaker (S-Serie, UM3) ueber die offizielle lokale Drucker-API
# ----------------------------------------------------------------------

def _parse_digest_challenge(header_value: str) -> dict:
    """Parst einen "WWW-Authenticate: Digest ..."-Header (RFC 2617) in
    ein Dict aus Schluessel/Wert-Paaren (u. a. realm, nonce, qop,
    opaque, algorithm). Keine externe Bibliothek noetig - reines
    Parsen einer kommagetrennten "schluessel=wert"-Liste, bei der Werte
    optional in Anfuehrungszeichen stehen."""
    parts = {}
    body = header_value.split(" ", 1)[1] if " " in header_value else header_value
    for match in re.finditer(r'(\w+)=("(?:[^"\\]|\\.)*"|[^,]*)', body):
        key, val = match.group(1), match.group(2)
        parts[key] = val.strip('"')
    return parts


def _build_digest_authorization(challenge: dict, username: str, password: str,
                                 method: str, uri: str) -> str:
    """Baut den Wert des Authorization-Headers (RFC 2617, MD5, optional
    qop=auth) fuer eine Digest-authentifizierte Anfrage - anhand einer
    zuvor per _parse_digest_challenge() erhaltenen Challenge. Reine
    Python-Standardbibliothek (hashlib/secrets), keine externe
    Digest-Auth-Bibliothek noetig."""
    realm = challenge.get("realm", "")
    nonce = challenge.get("nonce", "")
    qop = challenge.get("qop", "")
    opaque = challenge.get("opaque")
    algorithm = challenge.get("algorithm") or "MD5"

    ha1 = hashlib.md5(f"{username}:{realm}:{password}".encode()).hexdigest()
    ha2 = hashlib.md5(f"{method}:{uri}".encode()).hexdigest()
    nc = "00000001"
    cnonce = secrets.token_hex(8)

    if qop:
        # RFC 2617 qop=auth: response haengt zusaetzlich von nc/cnonce ab,
        # um Replay-Angriffe zu erschweren.
        response = hashlib.md5(
            f"{ha1}:{nonce}:{nc}:{cnonce}:{qop}:{ha2}".encode()
        ).hexdigest()
    else:
        response = hashlib.md5(f"{ha1}:{nonce}:{ha2}".encode()).hexdigest()

    fields = [
        f'username="{username}"', f'realm="{realm}"', f'nonce="{nonce}"',
        f'uri="{uri}"', f'response="{response}"',
    ]
    if qop:
        fields += [f'qop={qop}', f'nc={nc}', f'cnonce="{cnonce}"']
    if opaque:
        fields.append(f'opaque="{opaque}"')
    if algorithm:
        fields.append(f'algorithm={algorithm}')
    return "Digest " + ", ".join(fields)


def _build_multipart_body(boundary: str, fields: list, files: list) -> bytes:
    """Baut den Rohkoerper einer multipart/form-data-Anfrage (RFC 7578)
    von Hand zusammen - urllib (im Gegensatz zu z. B. der externen
    requests-Bibliothek) hat dafuer keine eingebaute Unterstuetzung, und
    fuer dieses eine Formular (ein Textfeld + eine Datei) lohnt sich
    keine zusaetzliche Abhaengigkeit.
    fields: Liste von (name, wert)-Tupeln (einfache Textfelder).
    files: Liste von (name, dateiname, inhalt_bytes)-Tupeln."""
    parts = []
    for name, value in fields:
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        )
    for name, filename, content in files:
        parts.append(
            (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; '
             f'filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()
        )
        parts.append(content)
        parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts)


class UltimakerConnection:
    """Bindet einen netzwerkfaehigen Ultimaker-Drucker (UM3, S3, S5, S7,
    Factor 4, ...) ueber dessen offizielle, direkt auf dem Drucker
    laufende lokale REST-API ein: http://<Drucker-IP>/api/v1/ (Swagger-
    Dokumentation dazu ist direkt am Drucker unter
    http://<Drucker-IP>/docs/api/ abrufbar).

    Diese API ist fuer reine Status-Abfragen OHNE Authentifizierung
    nutzbar - ein Login/API-Key wird laut Ultimaker-Dokumentation nur
    fuer schreibende Aktionen (z. B. Druckauftrag starten) benoetigt.
    Dieses Dashboard fragt ausschliesslich lesend ab, es ist daher kein
    API-Key noetig.

    Verwendete Endpunkte:
      GET /api/v1/printer/status                                -> Status-Text (z. B. "printing", "idle")
      GET /api/v1/print_job                                     -> aktueller Druckauftrag (404 wenn keiner laeuft)
      GET /api/v1/printer/bed/temperature                       -> {"current":.., "target":..}
      GET /api/v1/printer/heads/0/extruders/0/hotend/temperature -> {"current":.., "target":..}

    Hinweis: Ultimaker-Desktopdrucker (UM3/S-Serie) haben keinen
    Kammertemperatursensor - dieses Feld bleibt daher immer leer, das
    ist normal und kein Fehler.
    """

    POLL_INTERVAL_SEC = 3

    def __init__(self, printer_cfg: dict):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.status = {
            "connected": False,
            "last_update": None,
            "gcode_state": "UNKNOWN",
            "progress": 0,
            "file_name": "-",
            "chamber_temp": None,
            "nozzle_temp": None,
            "bed_temp": None,
            "nozzle_target_temp": None,
            "bed_target_temp": None,
            "remaining_min": None,
            "error": None
        }
        self._stop = False

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _poll_loop(self):
        while not self._stop:
            try:
                self._refresh()
            except urllib.error.URLError:
                self.status["connected"] = False
                self.status["error"] = "Drucker nicht erreichbar (IP/Port pruefen)."
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _base_url(self):
        return f"http://{self.cfg['ip']}:{int(self.cfg.get('port', 80))}"

    def _get(self, path):
        url = self._base_url() + path
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8", errors="ignore")) if raw else None

    def _refresh(self):
        state = self._get("/api/v1/printer/status")
        self.status["connected"] = True
        self.status["error"] = None
        if isinstance(state, str) and state:
            self.status["gcode_state"] = state.upper()

        # Kein aktiver Druckauftrag -> Ultimaker antwortet hier mit 404,
        # das ist der Normalfall im Leerlauf, keine Fehlermeldung wert.
        try:
            job = self._get("/api/v1/print_job")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                job = None
            else:
                raise

        if job:
            if job.get("name"):
                self.status["file_name"] = job["name"]
            progress = job.get("progress")
            if progress is not None:
                self.status["progress"] = round(float(progress) * 100, 1)
            elapsed = job.get("time_elapsed")
            total = job.get("time_total")
            if elapsed is not None and total is not None and total > elapsed:
                self.status["remaining_min"] = round((total - elapsed) / 60)
        else:
            self.status["file_name"] = "-"
            self.status["progress"] = 0
            self.status["remaining_min"] = None

        try:
            bed = self._get("/api/v1/printer/bed/temperature")
            if bed and bed.get("current") is not None:
                self.status["bed_temp"] = round(bed["current"], 1)
            # v2.11.0: Soll-/Zieltemperatur - offiziell dokumentiertes
            # Feld "target" in derselben Antwort wie "current" (am
            # Drucker selbst abrufbare Swagger-Doku, "/docs/api/").
            if bed and bed.get("target") is not None:
                self.status["bed_target_temp"] = round(bed["target"], 1)
        except Exception:
            pass

        try:
            hotend = self._get("/api/v1/printer/heads/0/extruders/0/hotend/temperature")
            if hotend and hotend.get("current") is not None:
                self.status["nozzle_temp"] = round(hotend["current"], 1)
            if hotend and hotend.get("target") is not None:
                self.status["nozzle_target_temp"] = round(hotend["target"], 1)
        except Exception:
            pass

        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")

    # ------------------------------------------------------------------
    # Druckauftrag per Drag & Drop (seit v1.6.3)
    #
    # Anders als die reinen Status-Abfragen oben verlangt die Ultimaker-
    # API fuer schreibende Aktionen (Datei hochladen + Druck starten)
    # eine Authentifizierung per HTTP Digest Auth mit einem id/key-Paar,
    # das der Drucker erst nach BESTAETIGUNG AM EIGENEN DISPLAY ausgibt
    # ("Kopplung", vergleichbar mit Bluetooth-Pairing) - siehe
    # start_pairing()/check_pairing(). Quelle: offizielle Ultimaker-
    # Swagger-Dokumentation (direkt am Drucker unter /docs/api/
    # abrufbar) sowie mehrere unabhaengige Community-Threads im
    # UltiMaker-Forum, die den Ablauf uebereinstimmend beschreiben -
    # keine geratenen Endpunkte.
    # ------------------------------------------------------------------
    def start_pairing(self):
        """Schritt 1 von 2 der Kopplung: fragt beim Drucker eine neue
        id/key-Kombination an. Der Drucker zeigt danach am eigenen
        Display eine Bestaetigungs-Abfrage - die Kombination ist erst
        gueltig, nachdem der Nutzer dort zugestimmt hat (siehe
        check_pairing()). "application"/"user" sind Pflichtfelder laut
        Ultimaker-API (ohne sie: Fehler "application or user not
        supplied") und werden nur am Drucker-Display angezeigt, damit
        erkennbar ist, welche Anwendung um Zugriff bittet."""
        body = urllib.parse.urlencode({
            "application": "DruckerDashboard",
            "user": "dashboard",
        }).encode()
        req = urllib.request.Request(
            self._base_url() + "/api/v1/auth/request",
            data=body, method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded",
                     "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["id"], data["key"]

    def check_pairing(self, auth_id: str) -> str:
        """Schritt 2: fragt ab, ob der Nutzer die Kopplungsanfrage am
        Drucker-Display bereits bestaetigt (oder abgelehnt) hat. Liefert
        den vom Drucker gemeldeten Status als String, typischerweise
        "authorized", "unauthorized" oder ein Zwischenzustand, waehrend
        noch niemand am Display reagiert hat."""
        req = urllib.request.Request(
            self._base_url() + f"/api/v1/auth/check/{auth_id}",
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data.get("message", "unknown")

    def _digest_challenge_or_none(self, timeout: float = 5.0):
        """Versucht, ueber eine leere Anfrage (POST OHNE Datei) an das
        eigentliche Ziel-Endpunkt (/api/v1/print_job) eine 401-Antwort
        mit "WWW-Authenticate: Digest ..." zu erhalten. Liefert die
        geparste Challenge (dict), oder **None**, falls der Drucker gar
        keine Digest-Authentifizierung fuer Druckauftraege verlangt -
        in dem Fall sendet send_print() den Upload ganz ohne
        Authorization-Header.

        Dadurch muss der eigentliche Datei-Upload nur EINMAL gesendet
        werden (kein zweimaliges Senden wie bei generischen Digest-
        Auth-Bibliotheken ueblich), UND die Implementierung funktioniert
        sowohl mit echter Ultimaker-Hardware (verlangt zwingend Digest-
        Auth) als auch mit vereinfachten Nachbauten der Ultimaker-API
        (z. B. eigenen Heimprojekten), die den Druckstart bewusst OHNE
        Authentifizierung implementieren - siehe UEBERGABE.md fuer den
        konkreten Fall, der zu dieser Anpassung gefuehrt hat: dort
        prueft der `/print_job`-Endpunkt lediglich, ob ein Datei-Feld
        mitgeschickt wurde, aber keinerlei Anmeldedaten.

        WICHTIG (v1.6.5 - Korrektur): Vorherige Versionen warfen bei
        JEDER Antwort ausser 401 eine Exception, in der Annahme, jeder
        Ultimaker-kompatible Drucker wuerde zwingend Digest-Auth
        verlangen. Das war zu strikt - eine 400-Antwort (wie beim oben
        beschriebenen Nachbau, dessen /print_job-Handler die leere
        Probe-Anfrage schlicht als "keine Datei mitgeschickt" ablehnt,
        OHNE ueberhaupt eine Authentifizierungspruefung zu erreichen)
        bedeutet nicht zwangslaeufig einen Fehler - es kann schlicht
        heissen, dass keine Authentifizierung noetig ist."""
        req = urllib.request.Request(
            self._base_url() + "/api/v1/print_job",
            data=b"", method="POST",
            headers={"Accept": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=timeout)
            # Akzeptierte sogar die leere Anfrage klaglos -> definitiv
            # keine Authentifizierung noetig.
            return None
        except urllib.error.HTTPError as e:
            if e.code == 401:
                www_auth = e.headers.get("WWW-Authenticate", "")
                if www_auth.lower().startswith("digest"):
                    return _parse_digest_challenge(www_auth)
                raise RuntimeError(f"Unerwartetes Authentifizierungsschema vom Drucker: {www_auth!r}") from e
            # Jede andere Fehlerantwort (z. B. 400 "kein Datei-Feld
            # gefunden") deutet darauf hin, dass der Endpunkt ueberhaupt
            # keine Authentifizierung prueft - der Fehler kommt allein
            # daher, dass die Probe-Anfrage absichtlich keine Datei
            # mitschickt. In dem Fall wird ohne Anmeldedaten gesendet;
            # sollte das tatsaechlich falsch sein, meldet der spaetere
            # echte Upload-Versuch das ueber einen klaren 401-Fehler
            # (siehe send_print()).
            return None

    def send_print(self, local_path: str, job_name: str, on_progress=None):
        """Laedt local_path (eine fertig gesclicte .gcode-Datei, z. B.
        aus Cura exportiert) per POST an /api/v1/print_job hoch und
        startet den Druck - mit Digest-Authentifizierung, falls der
        Drucker das verlangt (siehe _digest_challenge_or_none()), sonst
        ohne. Setzt eine vorherige erfolgreiche Kopplung voraus
        (self.cfg["ultimaker_auth_id"]/["ultimaker_auth_key"], siehe
        start_pairing()/check_pairing()) - die Zugangsdaten werden nur
        dann tatsaechlich mitgesendet, wenn der Drucker ueberhaupt
        Digest-Auth verlangt. on_progress(sent, total) wird nur einmal
        am Ende aufgerufen (kein granulares Fortschritts-Feedback
        waehrend des Uploads - die Ultimaker-API bietet dafuer keinen
        Hook, und gcode-Dateien sind i. d. R. deutlich kleiner als
        Bambu-3mf-Pakete, sodass der Upload meist ohnehin schnell
        abgeschlossen ist)."""
        auth_id = self.cfg.get("ultimaker_auth_id")
        auth_key = self.cfg.get("ultimaker_auth_key")
        if not auth_id or not auth_key:
            raise RuntimeError(
                "Dieser Ultimaker ist noch nicht mit dem Dashboard gekoppelt - "
                "bitte zuerst ueber den Button \"Jetzt koppeln\" koppeln und "
                "die Anfrage am Drucker-Display bestaetigen."
            )

        total_size = os.path.getsize(local_path)
        challenge = self._digest_challenge_or_none()
        uri = "/api/v1/print_job"

        boundary = uuid.uuid4().hex
        with open(local_path, "rb") as f:
            file_bytes = f.read()
        body = _build_multipart_body(
            boundary,
            fields=[("jobname", job_name)],
            files=[("file", os.path.basename(local_path), file_bytes)],
        )

        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        }
        if challenge is not None:
            headers["Authorization"] = _build_digest_authorization(challenge, auth_id, auth_key, "POST", uri)

        req = urllib.request.Request(
            self._base_url() + uri, data=body, method="POST", headers=headers,
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            if e.code == 401:
                raise RuntimeError(
                    "Der Drucker hat die gespeicherten Zugangsdaten abgelehnt "
                    "(HTTP 401) - die Kopplung wurde vermutlich am Drucker "
                    "zurueckgesetzt. Bitte erneut koppeln."
                ) from e
            raise RuntimeError(
                f"Drucker lehnte den Druckauftrag ab (HTTP {e.code})"
                f"{': ' + detail if detail else ''}."
            ) from e

        if on_progress:
            on_progress(total_size, total_size)

    # v2.9.0: laufenden Druck abbrechen - PUT /api/v1/print_job/state mit
    # {"target": "abort"}, offiziell dokumentierter Endpunkt laut
    # Ultimaker-Swagger-Doku (siehe Klassendoku oben, /docs/api/ direkt
    # am Drucker). Verlangt dieselbe Digest-Authentifizierung wie
    # send_print() - die Challenge wird bewusst ueber die bereits
    # bestehende Probe gegen /api/v1/print_job geholt (_digest_challenge_
    # or_none()) statt eine zweite, identische Probe gegen /print_job/
    # state zu bauen: laut RFC 2617 gilt eine Digest-Challenge fuer den
    # gesamten "Protection Space" (hier: alle schreibenden Endpunkte
    # desselben Druckers), nicht nur fuer den einen Pfad, ueber den sie
    # angefragt wurde.
    def abort_print(self):
        auth_id = self.cfg.get("ultimaker_auth_id")
        auth_key = self.cfg.get("ultimaker_auth_key")
        if not auth_id or not auth_key:
            raise RuntimeError(
                "Dieser Ultimaker ist noch nicht mit dem Dashboard gekoppelt - "
                "Abbrechen ueber das Dashboard ist daher nicht moeglich."
            )
        uri = "/api/v1/print_job/state"
        challenge = self._digest_challenge_or_none()
        body = json.dumps({"target": "abort"}).encode()
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if challenge is not None:
            headers["Authorization"] = _build_digest_authorization(challenge, auth_id, auth_key, "PUT", uri)
        req = urllib.request.Request(self._base_url() + uri, data=body, method="PUT", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            if e.code == 401:
                raise RuntimeError(
                    "Der Drucker hat die gespeicherten Zugangsdaten abgelehnt "
                    "(HTTP 401) - die Kopplung wurde vermutlich am Drucker "
                    "zurueckgesetzt. Bitte erneut koppeln."
                ) from e
            raise RuntimeError(
                f"Drucker lehnte den Abbruch-Befehl ab (HTTP {e.code})"
                f"{': ' + detail if detail else ''}."
            ) from e


# ----------------------------------------------------------------------
# Zweiter, unabhaengiger MQTT-Broker fuer frei definierbare Sensoren
# und Schaltflaechen, die einer Drucker-Karte angehaengt werden
# ----------------------------------------------------------------------
class ExtrasMqttManager:
    """Verbindet sich (falls in config.json unter "extras_mqtt" aktiviert)
    zu einem ZWEITEN, von den Druckern unabhaengigen MQTT-Broker (z. B.
    einem Heimautomatisierungs-Broker wie Mosquitto/Home Assistant) und
    haelt die zuletzt empfangenen Werte aller relevanten Topics vor.

    Sensoren: ein an einem Drucker hinterlegter "extras"-Eintrag mit
    kind="sensor" abonniert "topic" und zeigt den zuletzt empfangenen
    Rohwert (als Text) auf der Drucker-Karte an.

    Schalter: ein Eintrag mit kind="switch" zeigt zwei Buttons ("Ein"/
    "Aus") auf der Karte. Ein Klick veroeffentlicht den konfigurierten
    payload_on/payload_off auf "command_topic" - es wird kein Zustand
    vom Broker zurueckgelesen (einfache "Fire-and-forget"-Schaltflaeche,
    wie angefragt).
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg.get("extras_mqtt") or {}
        self.values = {}
        self._client = None
        self._stop = False

    def start(self):
        if not self.cfg.get("enabled") or not self.cfg.get("host"):
            return
        self._stop = False
        threading.Thread(target=self._connect_loop, daemon=True).start()

    def stop(self):
        self._stop = True
        try:
            if self._client:
                self._client.disconnect()
        except Exception:
            pass

    def _connect_loop(self):
        client_id = f"dashboard-extras-{uuid.uuid4().hex[:6]}"
        self._client = mqtt.Client(client_id=client_id, protocol=mqtt.MQTTv311)
        if self.cfg.get("username"):
            self._client.username_pw_set(self.cfg.get("username"), self.cfg.get("password", ""))
        if self.cfg.get("tls"):
            self._client.tls_set_context(ssl._create_unverified_context())
            self._client.tls_insecure_set(True)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._client.reconnect_delay_set(min_delay=1, max_delay=15)

        while not self._stop:
            try:
                self._client.connect(self.cfg["host"], int(self.cfg.get("port", 1883)), keepalive=30)
                self._client.loop_forever(retry_first_connection=True)
            except Exception:
                time.sleep(5)
            if self._stop:
                break
            time.sleep(3)

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            client.subscribe("#")

    def _on_message(self, client, userdata, msg):
        try:
            self.values[msg.topic] = msg.payload.decode("utf-8", errors="ignore")
        except Exception:
            pass

    def get_value(self, topic):
        if not topic:
            return None
        return self.values.get(topic)

    def list_topics(self, limit=300):
        """v2.2.15: liefert die zuletzt empfangenen Topic/Wert-Paare (durch
        das breite "#"-Abo in _on_connect() bereits ALLE Topics dieses
        Brokers, nicht nur konfigurierte Sensoren) - dient dem
        "MQTT-Sensoren"-Dialog im Frontend als Hilfe beim Einrichten: der
        Nutzer sieht die tatsaechlich ankommenden Topics/Werte, statt das
        Topic blind abtippen zu muessen (haeufigste Fehlerquelle bei der
        bisherigen reinen config.json-Konfiguration, siehe UEBERGABE.md).
        Alphabetisch sortiert, auf `limit` Eintraege begrenzt (rein zum
        Schutz vor einer sehr "geschwaetzigen" Broker-Installation mit
        tausenden Topics - eine Momentaufnahme, kein Anspruch auf
        Vollstaendigkeit)."""
        items = sorted(self.values.items())[:limit]
        return [{"topic": t, "value": v} for t, v in items]

    def publish(self, topic, payload):
        if not self._client:
            return False
        try:
            self._client.publish(topic, payload)
            return True
        except Exception:
            return False


# ----------------------------------------------------------------------
# Zentrale Verwaltung aller Drucker-Verbindungen
# ----------------------------------------------------------------------
class DashboardApp:
    PRINT_JOB_MAX_AGE_SEC = 20 * 60  # Aufraeumen liegen gebliebener Temp-Dateien

    def __init__(self):
        self.cfg = load_config()
        set_storage_dir(self.cfg.get("storage_dir"))  # v2.32.0
        self._storage_lock = threading.Lock()
        self._storage_move = {"state": "idle"}
        self.connections = {}
        # v2.2.21: Limit aus config.json ("history_max_jobs") statt der
        # bisher fest codierten Konstante - siehe _resolve_history_max_jobs().
        self.history = PrintHistoryStore(_resolve_history_max_jobs(self.cfg.get("history_max_jobs")))
        self.queue = PrintQueueStore()  # MK6 v1.2.0: siehe PrintQueueStore-Kommentar
        self.extras = ExtrasMqttManager(self.cfg)
        self.extras.start()
        for p in self.cfg["printers"]:
            self._start_printer(p)
        self._print_jobs = {}          # job_id -> {local_path, remote_name, printer_id, created,
                                        #            history_ref, queue_ref} (letzte zwei: MK6 v1.2.0)
        self._print_jobs_lock = threading.Lock()
        self._print_progress = {}      # job_id -> {phase, sent, total, percent, error, ams}
        self._print_progress_lock = threading.Lock()
        # printer_id -> (auth_id, auth_key, gestartet_um) - siehe
        # start_ultimaker_pairing()/check_ultimaker_pairing(). Nur
        # WAEHREND einer laufenden Kopplung befuellt, danach entfernt
        # (erfolgreich: id/key wandern dauerhaft in config.json).
        self._ultimaker_pending_auth = {}
        # ------------------------------------------------------------------
        # v2.6.0: FarmBot - siehe Klassenkommentar beim Abschnitt "FarmBot"
        # weiter unten (nahe pick_farmbot_job()) fuer die vollstaendige
        # Beschreibung. Eigene PrintQueueStore-Instanz (siehe dortiger
        # Kommentar: gleiche Ablage-/Dauer-Schaetzungs-Logik, eigener
        # Ordner "farmbot_queue/<farmbot_id>/", damit FarmBot-Warteschlangen
        # niemals mit den Warteschlangen einzelner Drucker (self.queue)
        # verwechselt/vermischt werden koennen - siehe UEBERGABE.md v2.6.0,
        # Abschnitt "Unabhaengigkeit von der druckereigenen Warteschlange").
        self.farmbot_queue = PrintQueueStore(root="farmbot_queue")
        for fb in self.cfg.get("farmbots", []):
            self.farmbot_queue.ensure_dir(fb["id"])
        # printer_id -> bool: letzter bekannter Beschaeftigt-Zustand, siehe
        # _update_bed_confirm_flags().
        self._printer_was_busy = {}
        # printer_id -> True, solange FarmBot vor dem naechsten Druck auf
        # DIESEM Drucker eine Bestaetigung "Druckraum frei" braucht (siehe
        # _update_bed_confirm_flags()/pick_farmbot_job()/assign_farmbot_job()).
        self._farmbot_bed_confirm_pending = {}
        # printer_id -> Anzahl bisher ueber FarmBot auf diesem Drucker
        # gestarteter Druckauftraege - rein in-memory (setzt sich nach
        # einem Neustart des Dashboards zurueck), nur fuer die
        # Lastverteilung zwischen mehreren Druckern derselben Familie
        # gedacht, siehe pick_farmbot_job().
        self._farmbot_print_counts = {}

    def _start_printer(self, printer_cfg: dict):
        # MK6: Verlaufsordner fuer JEDEN Drucker anlegen, unabhaengig vom
        # Typ und noch bevor je ein Druckauftrag gesendet wurde (siehe
        # PrintHistoryStore-Kommentar) - deckt sowohl beim Programmstart
        # aus config.json geladene als auch ueber add_printer() neu
        # angelegte Drucker ab, da beide Wege ueber diese Methode laufen.
        self.history.ensure_dir(printer_cfg["id"])
        self.queue.ensure_dir(printer_cfg["id"])  # MK6 v1.2.0: siehe PrintQueueStore-Kommentar
        ptype = printer_cfg.get("type", "bambu")
        if ptype in FORMLABS_TYPES:
            conn = FormlabsLocalApiConnection(printer_cfg, self.cfg.get("preform_server"))
        elif ptype == "octoprint":
            conn = OctoPrintConnection(printer_cfg)
        elif ptype in CREALITY_TYPES:
            conn = CrealityConnection(printer_cfg)
        elif ptype == "ultimaker":
            conn = UltimakerConnection(printer_cfg)
        else:
            conn = PrinterConnection(printer_cfg)
        self.connections[printer_cfg["id"]] = conn
        conn.start()

    def add_printer(self, name, ip, ptype="bambu", access_code=None, serial=None,
                     camera_port=6000, mqtt_port=8883,
                     api_key=None, port=None, https=False, webcam_url=None,
                     bambu_family="x1"):
        new_printer = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "type": ptype,
            "ip": ip,
            "extras": [],
            # v2.3.0: neue Drucker gehoeren zunaechst keinem Raum an und
            # werden ans Ende der Anzeigereihenfolge gehaengt (siehe
            # reorder_printers()/all_status() fuer die Verwendung).
            "group_id": None,
            "order": len(self.cfg["printers"]),
        }
        if ptype in FORMLABS_TYPES:
            pass
        elif ptype == "octoprint":
            new_printer.update({
                "api_key": api_key or "",
                "port": port or 80,
                "https": https,
                "webcam_url": webcam_url or ""
            })
        elif ptype in CREALITY_TYPES:
            new_printer.update({
                "api_key": api_key or "",
                "port": port or 7125,     # Moonraker-Standardport
                "webcam_url": webcam_url or ""
            })
        elif ptype == "ultimaker":
            new_printer.update({
                "port": port or 80,
                "webcam_url": webcam_url or ""
            })
        else:
            new_printer.update({
                "access_code": access_code,
                "serial": serial,
                "mqtt_port": mqtt_port,
                "camera_port": camera_port,
                # "x1" (X1C/X1E), "a1" (A1/A1 Mini), "h2" (H2S/H2D/H2D
                # Pro/H2C), "p1" (P1P/P1S), "p2" (P2S) oder "x2" (X2D) -
                # steuert, welches FTPS-Verbindungsprofil beim ersten
                # Upload-Versuch genutzt wird (siehe FTPS_PROFILES/
                # BAMBU_FAMILY_TO_FTPS_PROFILE/_ftps_upload()).
                "bambu_family": bambu_family if bambu_family in BAMBU_FAMILY_TO_FTPS_PROFILE else "x1",
            })

        self.cfg["printers"].append(new_printer)
        save_config(self.cfg)
        self._start_printer(new_printer)
        self._reconcile_global_queue()  # v2.16.0: neuer Drucker anderer Familie schaltet ab
        return new_printer

    # ------------------------------------------------------------------
    # v2.16.0: Globale Warteschlange. Ist sie aktiv (config "global_queue"
    # UND die Voraussetzungen erfuellt), teilen sich ALLE Drucker EINE
    # Warteschlange (Schluessel GLOBAL_QUEUE_KEY im selben PrintQueueStore);
    # sonst bleibt alles wie bisher pro Drucker. Voraussetzung (Nutzerwunsch:
    # "wenn nicht alle Drucker der selben Familie angehoeren, ausgegraut"):
    # mindestens 2 Drucker, alle vom SELBEN Typ (bambu oder ultimaker) und
    # bei Bambu Lab alle derselben bambu_family - dieselbe Regel wie
    # _validate_assign_target() (ein auf Familie A gesliceter Auftrag ist
    # auf Familie B nicht ohne Weiteres gueltig). Wird die Voraussetzung
    # spaeter verletzt (Drucker hinzugefuegt/geaendert/entfernt), schaltet
    # _reconcile_global_queue() die globale Warteschlange automatisch ab und
    # verschiebt deren Eintraege in die Warteschlange des ersten Druckers.
    # ------------------------------------------------------------------
    def global_queue_eligibility(self):
        """(eligible, reason) - reason ist ein kurzer Code fuer die UI:
        None / "too_few" / "mixed_type" / "unsupported_type" / "mixed_family"."""
        printers = self.cfg.get("printers", [])
        if len(printers) < 2:
            return False, "too_few"
        types = {p.get("type", "bambu") for p in printers}
        if len(types) != 1:
            return False, "mixed_type"
        ptype = next(iter(types))
        if ptype not in ("bambu", "ultimaker"):
            return False, "unsupported_type"
        if ptype == "bambu" and len({p.get("bambu_family", "x1") for p in printers}) != 1:
            return False, "mixed_family"
        return True, None

    def global_queue_active(self):
        return bool(self.cfg.get("global_queue")) and self.global_queue_eligibility()[0]

    def _qk(self, printer_id):
        """Schluessel der Warteschlange, die fuer diesen Drucker gilt."""
        return GLOBAL_QUEUE_KEY if self.global_queue_active() else printer_id

    def _migrate_queues(self, src_keys, dst_key):
        """Verschiebt alle Eintraege der Warteschlangen src_keys nach dst_key
        (nach added_at sortiert, history_ref bleibt erhalten)."""
        items = []
        for k in src_keys:
            for e in self.queue.list_entries(k):
                items.append((e.get("added_at") or "", k, e))
        items.sort(key=lambda x: x[0])
        moved = 0
        for _, k, e in items:
            path, fname = self.queue.get_job_file_path(k, e["job_id"])
            if not path:
                self.queue.delete_entry(k, e["job_id"])
                continue
            new = self.queue.add_entry(dst_key, path, fname, history_ref=e.get("history_ref"))
            if new:
                self.queue.delete_entry(k, e["job_id"])
                moved += 1
        return moved

    def set_global_queue(self, enabled):
        """Schaltet die globale Warteschlange ein/aus. Gibt (ok, fehler) zurueck."""
        enabled = bool(enabled)
        ids = [p["id"] for p in sorted(self.cfg.get("printers", []), key=lambda x: x.get("order", 0))]
        if enabled:
            ok, reason = self.global_queue_eligibility()
            if not ok:
                return False, "Die globale Warteschlange ist nur moeglich, wenn mindestens 2 Drucker vorhanden und alle derselben Familie angehoeren."
            if not self.cfg.get("global_queue"):
                self._migrate_queues(ids, GLOBAL_QUEUE_KEY)
        else:
            if self.cfg.get("global_queue") and ids:
                self._migrate_queues([GLOBAL_QUEUE_KEY], ids[0])
        self.cfg["global_queue"] = enabled
        save_config(self.cfg)
        return True, None

    def _reconcile_global_queue(self):
        """Nach Aenderungen am Druckerbestand: faellt die Voraussetzung
        weg, wird die globale Warteschlange abgeschaltet (Eintraege gehen in
        die Warteschlange des ersten Druckers, nichts geht verloren)."""
        if self.cfg.get("global_queue") and not self.global_queue_eligibility()[0]:
            self.set_global_queue(False)

    def update_printer(self, printer_id, data):
        """v2.16.0: bestehenden Drucker bearbeiten (Name, IP und die
        typabhaengigen Felder; der TYP selbst bleibt unveraenderlich).
        Leere Geheimnisse (Access Code / API-Key) = unveraendert lassen.
        Gibt (ok, fehler, cfg) zurueck; die Verbindung wird neu aufgebaut."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        name = (data.get("name") if data.get("name") is not None else p.get("name", "")).strip()
        ip = (data.get("ip") if data.get("ip") is not None else p.get("ip", "")).strip()
        if not name or not ip:
            return False, "Name und IP sind Pflichtfelder.", None
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            return False, "Ungueltige IP-Adresse.", None
        ptype = p.get("type", "bambu")
        upd = {"name": name, "ip": ip}

        def _port(key, default):
            raw = data.get(key)
            if raw in (None, ""):
                return p.get(key, default) or default
            port = int(raw)
            if not (1 <= port <= 65535):
                raise ValueError
            return port
        try:
            if ptype in FORMLABS_TYPES:
                pass
            elif ptype == "octoprint":
                upd["port"] = _port("port", 80)
                upd["https"] = bool(data.get("https", p.get("https", False)))
                if data.get("webcam_url") is not None:
                    upd["webcam_url"] = str(data.get("webcam_url")).strip()
                if (data.get("api_key") or "").strip():
                    upd["api_key"] = data["api_key"].strip()
            elif ptype in CREALITY_TYPES:
                upd["port"] = _port("port", 7125)
                if data.get("webcam_url") is not None:
                    upd["webcam_url"] = str(data.get("webcam_url")).strip()
                if (data.get("api_key") or "").strip():
                    upd["api_key"] = data["api_key"].strip()
            elif ptype == "ultimaker":
                upd["port"] = _port("port", 80)
                if data.get("webcam_url") is not None:
                    upd["webcam_url"] = str(data.get("webcam_url")).strip()
            else:
                if (data.get("access_code") or "").strip():
                    upd["access_code"] = data["access_code"].strip()
                if data.get("serial") is not None:
                    serial = str(data.get("serial")).strip()
                    if not serial:
                        return False, "Seriennummer darf nicht leer sein.", None
                    upd["serial"] = serial
                fam = (data.get("bambu_family") or p.get("bambu_family", "x1")).strip().lower()
                upd["bambu_family"] = fam if fam in BAMBU_FAMILY_TO_FTPS_PROFILE else "x1"
        except (ValueError, TypeError):
            return False, "Ungueltiger Port.", None

        p.update(upd)
        save_config(self.cfg)
        old = self.connections.pop(printer_id, None)
        if old:
            try:
                old.stop()
            except Exception as e:
                print(f"[MK6] Alte Verbindung konnte nicht sauber beendet werden: {e}")
        self._start_printer(p)
        self._reconcile_global_queue()
        return True, None, p

    def get_printer_edit_fields(self, printer_id):
        """Felder fuer das Bearbeiten-Formular. Geheimnisse (Access Code,
        API-Key) werden NICHT zurueckgegeben, nur ob sie gesetzt sind."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return None
        out = {k: p.get(k) for k in ("id", "name", "type", "ip", "port", "https",
                                     "webcam_url", "serial", "bambu_family")}
        out["has_access_code"] = bool(p.get("access_code"))
        out["has_api_key"] = bool(p.get("api_key"))
        return out

    def remove_printer(self, printer_id):
        self.cfg["printers"] = [p for p in self.cfg["printers"] if p["id"] != printer_id]
        save_config(self.cfg)
        conn = self.connections.pop(printer_id, None)
        if conn:
            conn.stop()
        self._reconcile_global_queue()  # v2.16.0

    def get_printer_cfg(self, printer_id):
        for p in self.cfg["printers"]:
            if p["id"] == printer_id:
                return p
        return None

    # ------------------------------------------------------------------
    # v2.3.0: Raeume/Gruppen - rein organisatorisch (Anzeige gruppiert
    # nach Raum im Bedien-Modus), ohne jede technische Wirkung auf die
    # Drucker-Verbindungen selbst. Die Zuordnung eines Druckers zu einer
    # Gruppe steht beim Drucker ("group_id", siehe assign_printer_group()),
    # das Loeschen einer Gruppe setzt diese Zuordnung defensiv auf None
    # zurueck statt die betroffenen Drucker versehentlich mitzuloeschen.
    # ------------------------------------------------------------------
    def get_groups(self):
        return sorted(self.cfg.get("groups", []), key=lambda g: g.get("order", 0))

    def add_group(self, name):
        new_group = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "order": len(self.cfg.get("groups", [])),
        }
        self.cfg.setdefault("groups", []).append(new_group)
        save_config(self.cfg)
        return new_group

    def rename_group(self, group_id, name):
        for g in self.cfg.get("groups", []):
            if g["id"] == group_id:
                g["name"] = name
                save_config(self.cfg)
                return True
        return False

    def remove_group(self, group_id):
        groups = self.cfg.get("groups", [])
        if not any(g["id"] == group_id for g in groups):
            return False
        self.cfg["groups"] = [g for g in groups if g["id"] != group_id]
        # Drucker UND externe Kameras (seit v2.4.0 ebenfalls raum-
        # zuweisbar) dieser Gruppe werden NICHT geloescht, nur die
        # Zuordnung entfernt (erscheinen danach im Bedien-Modus unter
        # "Ohne Raum").
        for p in self.cfg["printers"]:
            if p.get("group_id") == group_id:
                p["group_id"] = None
        for c in self.cfg.get("rtsp_cameras", []):
            if c.get("group_id") == group_id:
                c["group_id"] = None
        # v2.5.0: eigenstaendige (nicht an einen Drucker gebundene) MQTT-
        # Sensoren/Schalter sind seitdem ebenfalls raum-zuweisbar (siehe
        # add_standalone_extra()) - analog zu Druckern/Kameras oben wird
        # beim Loeschen der Gruppe nur die Zuordnung entfernt.
        for e in self.cfg.get("standalone_extras", []):
            if e.get("group_id") == group_id:
                e["group_id"] = None
        save_config(self.cfg)
        return True

    def reorder_groups(self, ordered_ids):
        groups = self.cfg.get("groups", [])
        if sorted(ordered_ids) != sorted(g["id"] for g in groups):
            return False
        order_map = {gid: idx for idx, gid in enumerate(ordered_ids)}
        for g in groups:
            g["order"] = order_map[g["id"]]
        save_config(self.cfg)
        return True

    def assign_printer_group(self, printer_id, group_id):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False
        if group_id is not None and not any(g["id"] == group_id for g in self.cfg.get("groups", [])):
            return False
        p["group_id"] = group_id
        save_config(self.cfg)
        return True

    def reorder_printers(self, ordered_ids):
        printers = self.cfg["printers"]
        if sorted(ordered_ids) != sorted(p["id"] for p in printers):
            return False
        order_map = {pid: idx for idx, pid in enumerate(ordered_ids)}
        for p in printers:
            p["order"] = order_map[p["id"]]
        save_config(self.cfg)
        return True

    # ------------------------------------------------------------------
    # v2.3.0: frei konfigurierbare, vom Drucker unabhaengige RTSP(S)-
    # Kameras (z. B. eine Raumuebersichtskamera) - Streaming laeuft ueber
    # denselben FFmpeg-basierten Mechanismus wie die RTSPS-Kamera der
    # X1/P1/P2/H2/X2-Serie (siehe generic_rtsp_mjpeg_generator()), hier
    # nur die Verwaltung der Eintraege in config.json.
    # ------------------------------------------------------------------
    def get_rtsp_cameras(self):
        return sorted(self.cfg.get("rtsp_cameras", []), key=lambda c: c.get("order", 0))

    def get_rtsp_camera(self, camera_id):
        for c in self.cfg.get("rtsp_cameras", []):
            if c["id"] == camera_id:
                return c
        return None

    def add_rtsp_camera(self, name, url, username="", password="", group_id=None):
        new_cam = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "url": url,
            # v2.4.0: Anmeldedaten bewusst GETRENNT von der URL gespeichert
            # (nicht vom Nutzer selbst als "user:pass@" in die URL
            # eingebaut) - siehe build_rtsp_url_with_auth() fuer den Grund
            # (Sonderzeichen in Passwoertern wuerden eine manuell
            # eingebaute URL sonst unbrauchbar machen) sowie group_id fuer
            # die Raum-Zuordnung, analog zu Druckern.
            "username": username or "",
            "password": password or "",
            "group_id": group_id,
            "order": len(self.cfg.get("rtsp_cameras", [])),
        }
        self.cfg.setdefault("rtsp_cameras", []).append(new_cam)
        save_config(self.cfg)
        return new_cam

    def update_rtsp_camera(self, camera_id, name, url, username="", password=""):
        cam = self.get_rtsp_camera(camera_id)
        if not cam:
            return False
        cam["name"] = name
        cam["url"] = url
        cam["username"] = username or ""
        cam["password"] = password or ""
        save_config(self.cfg)
        return True

    def remove_rtsp_camera(self, camera_id):
        cams = self.cfg.get("rtsp_cameras", [])
        if not any(c["id"] == camera_id for c in cams):
            return False
        self.cfg["rtsp_cameras"] = [c for c in cams if c["id"] != camera_id]
        save_config(self.cfg)
        return True

    def assign_rtsp_camera_group(self, camera_id, group_id):
        cam = self.get_rtsp_camera(camera_id)
        if not cam:
            return False
        if group_id is not None and not any(g["id"] == group_id for g in self.cfg.get("groups", [])):
            return False
        cam["group_id"] = group_id
        save_config(self.cfg)
        return True

    # ------------------------------------------------------------------
    # v2.3.0: Einstellungen-Modus - bislang nur per Hand in config.json
    # aenderbarer "history_max_jobs" (siehe _resolve_history_max_jobs())
    # jetzt zusaetzlich ueber die Web-Oberflaeche aenderbar. Analog zu
    # update_extras_mqtt_settings() wird der Effekt (Limit des bereits
    # laufenden PrintHistoryStore) SOFORT uebernommen, kein Neustart noetig.
    # ------------------------------------------------------------------
    def get_settings(self):
        return {
            "history_max_jobs": self.cfg.get("history_max_jobs"),
            # v2.8.0: siehe SUPPORTED_LANGUAGES/CONFIG_WAS_FRESH/update_language().
            "language": self.cfg.get("language", "de"),
            "first_run": CONFIG_WAS_FRESH,
            "storage_dir": self.cfg.get("storage_dir", "") or "",
        }

    def update_history_max_jobs(self, raw_value):
        self.cfg["history_max_jobs"] = raw_value
        save_config(self.cfg)
        self.history.max_jobs_per_printer = _resolve_history_max_jobs(raw_value)
        return True

    # ------------------------------------------------------------------
    # v2.32.0: Speicherort der Druckdateien (Einstellungen)
    # ------------------------------------------------------------------
    def storage_info(self):
        files = _storage_scan(files_root())
        cur = self.cfg.get("storage_dir", "") or ""
        root = files_root()
        return {
            "configured": cur,
            "effective": root,
            "default": base_dir(),
            "is_default": os.path.realpath(root) == os.path.realpath(base_dir()),
            "files": len(files),
            "bytes": sum(sz for _r, sz in files),
            "status": self._storage_move,
        }

    @staticmethod
    def storage_browse(path):
        path = (path or "").strip() or files_root()
        path = os.path.abspath(os.path.expanduser(path))
        while not os.path.isdir(path):
            parent = os.path.dirname(path)
            if parent == path:
                break
            path = parent
        dirs = []
        try:
            with os.scandir(path) as it:
                for e in it:
                    try:
                        if e.name.startswith((".", "$")):
                            continue
                        if e.is_dir(follow_symlinks=True):
                            dirs.append(e.name)
                    except OSError:
                        pass
        except OSError as ex:
            return None, f"Ordner nicht lesbar: {ex}"
        dirs.sort(key=str.lower)
        parent = os.path.dirname(path)
        roots = []
        if os.name == "nt":
            for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                d = letter + ":\\"
                if os.path.isdir(d):
                    roots.append(d)
        else:
            roots.append("/")
        home = os.path.expanduser("~")
        if os.path.isdir(home) and home not in roots:
            roots.append(home)
        return {
            "path": path,
            "parent": None if parent == path else parent,
            "dirs": dirs,
            "roots": roots,
            "writable": os.access(path, os.W_OK),
            "sep": os.sep,
        }, None

    @staticmethod
    def storage_mkdir(parent, name):
        name = (name or "").strip()
        if not name or name in (".", "..") or any(c in name for c in '/\\:*?"<>|'):
            return None, "Ungültiger Ordnername."
        base = os.path.abspath(os.path.expanduser((parent or "").strip()))
        if not os.path.isdir(base):
            return None, "Übergeordneter Ordner existiert nicht."
        full = os.path.join(base, name)
        try:
            os.makedirs(full, exist_ok=True)
        except OSError as ex:
            return None, f"Ordner konnte nicht angelegt werden: {ex}"
        return full, None

    def storage_apply(self, new_path, move):
        """Setzt den Speicherort (leer = Standard neben dem Programm) und
        verschiebt auf Wunsch die vorhandenen Druckdateien dorthin."""
        if self._storage_move.get("state") == "running":
            return False, "Es läuft bereits ein Verschieben."
        new_path = (new_path or "").strip()
        target = os.path.abspath(os.path.expanduser(new_path)) if new_path else base_dir()
        old_root = files_root()
        real_t, real_o = os.path.realpath(target), os.path.realpath(old_root)
        if real_t == real_o:
            return False, "Das ist bereits der aktuelle Speicherort."
        for sub in STORAGE_SUBDIRS:
            for a, b in ((real_t, os.path.join(real_o, sub)), (real_o, os.path.join(real_t, sub))):
                if a == os.path.realpath(b) or a.startswith(os.path.realpath(b) + os.sep):
                    return False, "Der Zielordner darf nicht in den Datenordnern des alten Speicherorts liegen (und umgekehrt)."
        try:
            os.makedirs(target, exist_ok=True)
            probe = os.path.join(target, f".mk6_write_test_{uuid.uuid4().hex[:8]}")
            with open(probe, "w") as f:
                f.write("ok")
            os.remove(probe)
        except Exception as ex:
            return False, f"Zielordner ist nicht beschreibbar: {ex}"
        stored = "" if (not new_path or os.path.realpath(target) == os.path.realpath(base_dir())) else target
        if not move:
            self._storage_switch(stored)
            self._storage_move = {"state": "done", "moved": False, "message": "", "errors": []}
            return True, None
        files = _storage_scan(old_root)
        free = shutil.disk_usage(target).free
        need = sum(sz for _r, sz in files)
        if need > free:
            return False, "Zu wenig freier Speicherplatz am Ziel."
        self._storage_move = {"state": "running", "total_files": len(files), "total_bytes": need,
                              "done_files": 0, "done_bytes": 0, "errors": [], "phase": "copy"}
        threading.Thread(target=self._storage_move_worker, args=(old_root, target, stored, files), daemon=True).start()
        return True, None

    def _storage_switch(self, stored):
        self.cfg["storage_dir"] = stored
        save_config(self.cfg)
        set_storage_dir(stored)
        for fb in self.cfg.get("farmbots", []):
            try:
                self.farmbot_queue.ensure_dir(fb["id"])
            except Exception:
                pass

    def _storage_move_worker(self, old_root, target, stored, files):
        st = self._storage_move
        try:
            # Phase 1: kopieren, waehrend das Dashboard normal weiterlaeuft
            for rel, sz in files:
                if os.path.basename(rel) == "index.json":
                    st["done_files"] += 1
                    continue
                try:
                    _storage_copy_one(old_root, target, rel)
                except Exception as ex:
                    st["errors"].append(f"{rel}: {ex}")
                st["done_files"] += 1
                st["done_bytes"] += sz
            if st["errors"]:
                st["state"] = "error"
                st["message"] = "Kopieren fehlgeschlagen - nichts wurde verändert."
                return
            # Phase 2: kurz sperren, Nachzügler kopieren, index.json zusammenführen, umschalten
            st["phase"] = "finish"
            locks = [self.history._lock, self.queue._lock, self.farmbot_queue._lock]
            for lk in locks:
                lk.acquire()
            try:
                final = _storage_scan(old_root)
                for rel, _sz in final:
                    if os.path.basename(rel) == "index.json":
                        _storage_merge_index(os.path.join(old_root, rel), os.path.join(target, rel))
                    else:
                        _storage_copy_one(old_root, target, rel)
                bad = []
                for rel, _sz in final:
                    a, b = os.path.join(old_root, rel), os.path.join(target, rel)
                    if not os.path.exists(b) or (os.path.basename(rel) != "index.json"
                                                 and os.path.getsize(a) != os.path.getsize(b)):
                        bad.append(rel)
                if bad:
                    st["errors"].extend(f"{r}: Prüfung fehlgeschlagen" for r in bad)
                    st["state"] = "error"
                    st["message"] = "Prüfung fehlgeschlagen - nichts wurde verändert."
                    return
                self._storage_switch(stored)
                for rel, _sz in final:
                    try:
                        os.remove(os.path.join(old_root, rel))
                    except OSError as ex:
                        st["errors"].append(f"{rel}: alte Datei nicht gelöscht ({ex})")
                _storage_prune_empty(old_root)
            finally:
                for lk in locks:
                    lk.release()
            st["state"] = "done"
            st["moved"] = True
            st["message"] = ""
        except Exception as ex:
            st["state"] = "error"
            st["message"] = f"Verschieben fehlgeschlagen: {ex}"
            st["errors"].append(str(ex))

    def update_language(self, lang):
        """v2.8.0: auf ausdruecklichen Nutzerwunsch - Oberflaechensprache,
        umschaltbar im Einstellungen-Modus UND (beim allerersten Start
        ohne vorhandene config.json) ueber den Sprachauswahl-Dialog, der
        dann als Erstes beim Oeffnen der Seite erscheint (siehe
        CONFIG_WAS_FRESH/get_settings()). Setzt CONFIG_WAS_FRESH IMMER mit
        zurueck, auch wenn der Nutzer zufaellig die bereits aktive Sprache
        erneut waehlt - der Dialog darf in diesem Prozess danach in jedem
        Fall nicht mehr erscheinen."""
        global CONFIG_WAS_FRESH
        if lang not in SUPPORTED_LANGUAGES:
            return False, "Unbekannter Sprachcode."
        self.cfg["language"] = lang
        save_config(self.cfg)
        CONFIG_WAS_FRESH = False
        return True, None

    def _resolve_extras(self, printer_cfg):
        out = []
        for ex in printer_cfg.get("extras", []):
            item = dict(ex)
            if ex.get("kind") == "sensor":
                item["value"] = self.extras.get_value(ex.get("topic"))
            out.append(item)
        return out

    # ------------------------------------------------------------------
    # v2.2.15: Verwaltung des zweiten MQTT-Brokers ("extras_mqtt") und der
    # daran haengenden Sensoren/Schalter je Drucker ueber die Web-
    # Oberflaeche - vorher nur per manueller config.json-Bearbeitung
    # moeglich (siehe README Abschnitt 2 vor v2.2.15). Ergaenzt bewusst
    # nur die Verwaltung, das Laufzeitverhalten von ExtrasMqttManager
    # (Sensor-Anzeige, Schalter-Befehle) bleibt unveraendert.
    # ------------------------------------------------------------------
    def get_extras_mqtt_settings(self):
        return dict(self.cfg.get("extras_mqtt") or {})

    def update_extras_mqtt_settings(self, data):
        """Speichert die Broker-Einstellungen und baut die Verbindung
        SOFORT mit den neuen Werten neu auf (alte ExtrasMqttManager-
        Instanz wird gestoppt, eine neue erstellt/gestartet) - vorher war
        dafuer ein kompletter Neustart des Dashboards/der exe noetig, was
        vermutlich mit ein Grund war, warum eine Aenderung an config.json
        von Hand "nicht funktioniert hat" (siehe Chat-Verlauf): ohne
        Neustart blieben alte, ggf. falsche Einstellungen bis zum
        naechsten Programmstart aktiv."""
        enabled = bool(data.get("enabled"))
        host = (data.get("host") or "").strip()
        try:
            port = int(data.get("port") or 1883)
        except (TypeError, ValueError):
            return False, "Ungueltiger Port.", None
        if enabled and not host:
            return False, "Broker-Adresse ist bei aktiviertem Broker ein Pflichtfeld.", None
        username = (data.get("username") or "").strip()
        # Passwort bleibt unveraendert, wenn das Feld im Formular leer
        # gelassen wurde (z. B. weil der Nutzer nur den Host aendern
        # wollte) - ein "password": "" im Request loescht es dagegen
        # bewusst (leerer String ist ein gueltiger, expliziter Wert).
        if "password" in data and data.get("password") is not None:
            password = data.get("password")
        else:
            password = (self.cfg.get("extras_mqtt") or {}).get("password", "")
        tls = bool(data.get("tls"))

        self.cfg["extras_mqtt"] = {
            "enabled": enabled, "host": host, "port": port,
            "username": username, "password": password, "tls": tls,
        }
        save_config(self.cfg)

        old_extras = self.extras
        self.extras = ExtrasMqttManager(self.cfg)
        self.extras.start()
        try:
            old_extras.stop()
        except Exception:
            pass
        return True, None, self.get_extras_mqtt_settings()

    def get_discovered_mqtt_topics(self):
        return self.extras.list_topics()

    def _get_extras_list(self, printer_id):
        """Liefert (printer_cfg, extras_liste) oder (None, None), wenn der
        Drucker nicht existiert. Die Liste ist eine Referenz auf
        printer_cfg["extras"] - Aenderungen daran wirken sich direkt auf
        self.cfg aus, muessen aber trotzdem explizit mit save_config()
        persistiert werden (wie ueberall sonst in dieser Klasse)."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return None, None
        return p, p.setdefault("extras", [])

    @staticmethod
    def _validate_extra_fields(data, existing_kind=None):
        """Prueft/normalisiert die Felder eines Sensor-/Schalter-Eintrags.
        `existing_kind` wird beim Bearbeiten uebergeben - die Art
        (Sensor/Schalter) laesst sich nachtraeglich bewusst NICHT mehr
        aendern (ein Schalter hat strukturell andere Pflichtfelder als
        ein Sensor), nur ihre Werte. Gibt (None, error) oder
        (entry_dict_ohne_id, None) zurueck."""
        kind = existing_kind or (data.get("kind") or "").strip().lower()
        if kind not in ("sensor", "switch"):
            return None, "'kind' muss 'sensor' oder 'switch' sein."
        label = (data.get("label") or "").strip()
        if not label:
            return None, "Bezeichnung ist ein Pflichtfeld."
        entry = {"label": label, "kind": kind}
        if kind == "sensor":
            topic = (data.get("topic") or "").strip()
            if not topic:
                return None, "MQTT-Topic ist bei einem Sensor ein Pflichtfeld."
            entry["topic"] = topic
            unit = (data.get("unit") or "").strip()
            if unit:
                entry["unit"] = unit
            # v2.2.16: legt fest, WO der Sensor auf der Drucker-Karte
            # erscheint - "generic" (Standard) im bisherigen "Sensoren &
            # Schalter"-Bereich unten, "temperature"/"humidity" dagegen
            # direkt in der Temperaturen-Zeile, GENAUSO wie die vom
            # Drucker selbst gelieferten Werte (Duese/Bett/Kammer bzw.
            # AMS-Feuchte) - inklusive derselben Sparkline-Infrastruktur
            # (siehe extraChip() im Frontend). Ein unbekannter/leerer Wert
            # faellt defensiv auf "generic" zurueck statt einen Fehler zu
            # werfen - so bleiben auch vor v2.2.16 angelegte Eintraege
            # (ohne dieses Feld) unveraendert im gewohnten Bereich.
            display = (data.get("display") or "generic").strip().lower()
            if display not in ("generic", "temperature", "humidity"):
                display = "generic"
            entry["display"] = display
        else:
            command_topic = (data.get("command_topic") or "").strip()
            payload_on = data.get("payload_on")
            payload_off = data.get("payload_off")
            if not command_topic:
                return None, "Befehls-Topic ist bei einem Schalter ein Pflichtfeld."
            if payload_on is None or payload_on == "" or payload_off is None or payload_off == "":
                return None, "Payload fuer 'Ein' und 'Aus' sind bei einem Schalter Pflichtfelder."
            entry["command_topic"] = command_topic
            entry["payload_on"] = payload_on
            entry["payload_off"] = payload_off
        return entry, None

    def add_extra(self, printer_id, data):
        p, extras = self._get_extras_list(printer_id)
        if p is None:
            return False, "Drucker nicht gefunden.", None
        entry, err = self._validate_extra_fields(data)
        if err:
            return False, err, None
        entry["id"] = uuid.uuid4().hex[:10]
        extras.append(entry)
        save_config(self.cfg)
        return True, None, entry

    def update_extra(self, printer_id, extra_id, data):
        p, extras = self._get_extras_list(printer_id)
        if p is None:
            return False, "Drucker nicht gefunden.", None
        existing = next((e for e in extras if e.get("id") == extra_id), None)
        if not existing:
            return False, "Eintrag nicht gefunden.", None
        entry, err = self._validate_extra_fields(data, existing_kind=existing.get("kind"))
        if err:
            return False, err, None
        entry["id"] = extra_id
        extras[extras.index(existing)] = entry
        save_config(self.cfg)
        return True, None, entry

    def delete_extra(self, printer_id, extra_id):
        p, extras = self._get_extras_list(printer_id)
        if p is None:
            return False
        before = len(extras)
        p["extras"] = [e for e in extras if e.get("id") != extra_id]
        save_config(self.cfg)
        return len(p["extras"]) != before

    # ------------------------------------------------------------------
    # v2.5.0: eigenstaendige (vom Drucker UNABHAENGIGE) MQTT-Sensoren und
    # -Schalter - z. B. ein Raumthermometer, das an keinem bestimmten
    # Drucker haengt. Vorher musste JEDER Sensor/Schalter zwingend einem
    # bestehenden Drucker zugeordnet werden (siehe _get_extras_list()
    # oben), wodurch sich ohne mindestens einen angelegten Drucker gar
    # keine Sensoren/Schalter anlegen liessen - das Hinzufuegen-Formular
    # im Frontend brach in diesem Fall wortlos ab (siehe submitMqttExtra()
    # im <script>-Block). Diese Liste ist bewusst parallel zu, NICHT
    # innerhalb von, "extras" je Drucker aufgebaut, um die bestehende
    # Druckerzuordnung unveraendert zu lassen (additiv). Validierung
    # (Pflichtfelder je nach "kind") nutzt dieselbe _validate_extra_fields()
    # wie die druckergebundenen Extras. Analog zu Druckern/Kameras seit
    # v2.3.0/v2.4.0 koennen auch eigenstaendige Sensoren/Schalter einem
    # Raum zugewiesen werden (siehe assign_standalone_extra_group()),
    # damit sie sich im Bedien-Modus sinnvoll einsortieren lassen.
    # ------------------------------------------------------------------
    def get_standalone_extras(self):
        out = []
        for ex in sorted(self.cfg.get("standalone_extras", []), key=lambda e: e.get("order", 0)):
            item = dict(ex)
            if ex.get("kind") == "sensor":
                item["value"] = self.extras.get_value(ex.get("topic"))
            out.append(item)
        return out

    def add_standalone_extra(self, data):
        entry, err = self._validate_extra_fields(data)
        if err:
            return False, err, None
        entry["id"] = uuid.uuid4().hex[:10]
        entry["group_id"] = None
        entry["order"] = len(self.cfg.get("standalone_extras", []))
        self.cfg.setdefault("standalone_extras", []).append(entry)
        save_config(self.cfg)
        return True, None, entry

    def update_standalone_extra(self, extra_id, data):
        extras = self.cfg.get("standalone_extras", [])
        existing = next((e for e in extras if e.get("id") == extra_id), None)
        if not existing:
            return False, "Eintrag nicht gefunden.", None
        entry, err = self._validate_extra_fields(data, existing_kind=existing.get("kind"))
        if err:
            return False, err, None
        entry["id"] = extra_id
        entry["group_id"] = existing.get("group_id")
        entry["order"] = existing.get("order", 0)
        extras[extras.index(existing)] = entry
        save_config(self.cfg)
        return True, None, entry

    def delete_standalone_extra(self, extra_id):
        extras = self.cfg.get("standalone_extras", [])
        before = len(extras)
        self.cfg["standalone_extras"] = [e for e in extras if e.get("id") != extra_id]
        save_config(self.cfg)
        return len(self.cfg["standalone_extras"]) != before

    def assign_standalone_extra_group(self, extra_id, group_id):
        extra = next((e for e in self.cfg.get("standalone_extras", []) if e.get("id") == extra_id), None)
        if not extra:
            return False
        if group_id is not None and not any(g["id"] == group_id for g in self.cfg.get("groups", [])):
            return False
        extra["group_id"] = group_id
        save_config(self.cfg)
        return True

    def send_standalone_extra_command(self, extra_id, action):
        extra = next((e for e in self.cfg.get("standalone_extras", []) if e.get("id") == extra_id), None)
        if not extra or extra.get("kind") != "switch":
            return False, "Schalter nicht gefunden."
        topic = extra.get("command_topic")
        payload = extra.get("payload_on") if action == "on" else extra.get("payload_off")
        if not topic or payload is None:
            return False, "Schalter ist in config.json nicht vollstaendig konfiguriert."
        ok = self.extras.publish(topic, payload)
        return ok, (None if ok else "MQTT-Verbindung fuer Sensoren/Schalter nicht verfuegbar.")

    # ------------------------------------------------------------------
    # v2.6.0: FarmBot - eigenstaendige, vom Drucker UNABHAENGIGE Warte-
    # schlange je FarmBot-Instanz, die automatisch einem freien Drucker
    # einer gewaehlten Hersteller-/Familien-Kombination zugewiesen wird.
    # Auf ausdruecklichen Nutzerwunsch, siehe UEBERGABE.md v2.6.0 fuer die
    # vollstaendige Beschreibung (Entstehung, Entscheidungen, bewusste
    # Vereinfachungen). Kurzueberblick:
    #   - Mehrere unabhaengige FarmBot-Instanzen moeglich (eigener Name-
    #     Zusatz, eigene Warteschlange, eigene Einstellungen) - siehe
    #     add_farmbot()/update_farmbot()/delete_farmbot().
    #   - Dateien werden per Drag&Drop in die FarmBot-eigene Warteschlange
    #     gelegt (self.farmbot_queue, siehe add_farmbot_job()); die
    #     Reihenfolge wird danach IMMER automatisch neu berechnet, siehe
    #     _reorder_farmbot_queue().
    #   - "Naechsten Druck starten" laeuft zweistufig: pick_farmbot_job()
    #     ermittelt (OHNE Seiteneffekt) den naechsten Auftrag + einen
    #     freien Zieldrucker (inkl. Lastverteilung) und meldet, ob eine
    #     Kamera-Bestaetigung ("Druckraum frei"/"anderer Drucker") noetig
    #     ist; erst assign_farmbot_job() verschiebt die Datei tatsaechlich
    #     und startet den Druck (AMS-Dialog bei Bambu, sofortiger Start
    #     bei Ultimaker - identischer Ablauf wie ein manueller Drag&Drop-
    #     Upload auf die Drucker-Kachel selbst).
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_farmbot_work_window(work_start: str, work_end: str):
        try:
            sh, sm = map(int, work_start.split(":"))
            eh, em = map(int, work_end.split(":"))
            if not (0 <= sh <= 23 and 0 <= sm <= 59 and 0 <= eh <= 23 and 0 <= em <= 59):
                raise ValueError
        except Exception:
            return False, "Arbeitstag-Fenster muss im Format HH:MM angegeben werden."
        if (eh, em) <= (sh, sm):
            return False, ("Arbeitstag-Ende muss nach dem Arbeitstag-Beginn liegen (ueber Mitternacht "
                            "hinausgehende Arbeitstage werden aktuell nicht unterstuetzt).")
        return True, None

    def get_farmbots(self):
        return sorted(self.cfg.get("farmbots", []), key=lambda f: f.get("order", 0))

    def get_farmbot_cfg(self, farmbot_id):
        return next((f for f in self.cfg.get("farmbots", []) if f.get("id") == farmbot_id), None)

    def _apply_farmbot_fields(self, entry: dict, data: dict):
        """Gemeinsame Validierung/Uebernahme fuer add_farmbot()/
        update_farmbot() - mutiert `entry` nur, wenn ALLE Felder gueltig
        sind, und gibt sonst (False, Fehlermeldung) zurueck, OHNE `entry`
        schon teilweise zu veraendern."""
        manufacturer = (data.get("manufacturer") or "bambu").strip().lower()
        if manufacturer not in FARMBOT_MANUFACTURERS:
            return False, "Hersteller muss 'Bambu Lab' oder 'Ultimaker' sein."
        work_start = (data.get("work_start") or "08:00").strip()
        work_end = (data.get("work_end") or "18:00").strip()
        ok, err = self._validate_farmbot_work_window(work_start, work_end)
        if not ok:
            return False, err
        try:
            max_days = int(data.get("max_queue_days", 3))
            if max_days < 1:
                raise ValueError
        except Exception:
            return False, "Maximale Wartezeit in der Warteschlange muss eine positive ganze Zahl (Tage) sein."
        bambu_family = None
        if manufacturer == "bambu":
            bambu_family = (data.get("bambu_family") or "x1").strip().lower()
            if bambu_family not in BAMBU_FAMILY_TO_FTPS_PROFILE:
                bambu_family = "x1"

        entry["name_suffix"] = (data.get("name_suffix") or "").strip()
        entry["enabled"] = bool(data.get("enabled", True))
        entry["manufacturer"] = manufacturer
        entry["work_start"] = work_start
        entry["work_end"] = work_end
        entry["max_queue_days"] = max_days
        if manufacturer == "bambu":
            entry["bambu_family"] = bambu_family
        else:
            entry.pop("bambu_family", None)
        return True, None

    def add_farmbot(self, data: dict):
        entry = {"id": uuid.uuid4().hex[:10], "order": len(self.cfg.get("farmbots", []))}
        ok, err = self._apply_farmbot_fields(entry, data)
        if not ok:
            return False, err, None
        self.cfg.setdefault("farmbots", []).append(entry)
        save_config(self.cfg)
        self.farmbot_queue.ensure_dir(entry["id"])
        return True, None, entry

    def update_farmbot(self, farmbot_id, data: dict):
        entry = self.get_farmbot_cfg(farmbot_id)
        if not entry:
            return False, "FarmBot nicht gefunden.", None
        candidate = dict(entry)
        ok, err = self._apply_farmbot_fields(candidate, data)
        if not ok:
            return False, err, None
        entry.clear()
        entry.update(candidate)
        save_config(self.cfg)
        return True, None, entry

    def delete_farmbot(self, farmbot_id):
        before = len(self.cfg.get("farmbots", []))
        self.cfg["farmbots"] = [f for f in self.cfg.get("farmbots", []) if f.get("id") != farmbot_id]
        changed = len(self.cfg["farmbots"]) != before
        if changed:
            save_config(self.cfg)
            # Warteschlangen-Dateien dieses FarmBot bewusst NICHT geloescht
            # (analog zu Druckern: auch deren print_queue/print_history-
            # Ordner bleiben beim Entfernen unangetastet) - vermeidet
            # versehentlichen Datenverlust bei einem Tippfehler/Testlauf.
            self._farmbot_bed_confirm_pending = {
                pid: v for pid, v in self._farmbot_bed_confirm_pending.items()
            }
        return changed

    @staticmethod
    def _farmbot_display_name(fb: dict) -> str:
        suffix = (fb.get("name_suffix") or "").strip()
        return f"FarmBot {suffix}" if suffix else "FarmBot"

    def _work_window_budget_minutes(self, fb: dict) -> int:
        """Minuten bis zum Ende des Arbeitstag-Fensters - AUSSERHALB des
        Fensters (vor Beginn oder nach Ende) wird vereinfachend die volle
        Fensterlaenge angenommen (siehe UEBERGABE.md v2.6.0: kein echter
        Mehrtage-Terminplaner, nur eine Orientierungsgroesse fuer die
        Anzeige "passt heute noch X mal" und fuer die Sortierung - die
        Sortierung selbst (kuerzeste Druckzeit zuerst) ist unabhaengig
        von der konkreten Budget-Zahl immer optimal fuer "moeglichst viele
        Auftraege heute noch STARTEN", siehe _reorder_farmbot_queue()/
        _farmbot_status_extra() - v2.6.1: der Arbeitstag begrenzt nur das
        Starten neuer Auftraege, nicht deren Fertigstellung; ein bereits
        gestarteter Druck darf unbeaufsichtigt ueber das Fensterende hinaus
        weiterlaufen)."""
        try:
            sh, sm = map(int, fb["work_start"].split(":"))
            eh, em = map(int, fb["work_end"].split(":"))
        except Exception:
            return 0
        now = datetime.now()
        start_dt = now.replace(hour=sh, minute=sm, second=0, microsecond=0)
        end_dt = now.replace(hour=eh, minute=em, second=0, microsecond=0)
        if end_dt <= start_dt:
            return 0
        if start_dt <= now <= end_dt:
            return max(0, int((end_dt - now).total_seconds() // 60))
        return int((end_dt - start_dt).total_seconds() // 60)

    def _farmbot_status_extra(self, fb: dict) -> dict:
        """v2.6.1 - BUGFIX/Klarstellung auf ausdruecklichen Nutzerwunsch:
        "Der Arbeitstag soll auch nur für den Start des letzten Druckes
        relevant sein, da der Drucker auch außerhalb des Arbeitstages ohne
        menschlichen Bediener weiterarbeiten kann aber halt keine neuen
        Drucke starten kann." Der Arbeitstag begrenzt also NUR, wie viele
        Auftraege heute noch GESTARTET werden koennen - nicht, wie viele
        davon noch VOR Feierabend FERTIG werden. Ein Auftrag zaehlt daher
        schon als "passt noch rein", wenn vor seinem Start noch Restzeit
        im Fenster uebrig ist (`remaining > 0`); seine eigene Druckdauer
        darf diese Restzeit ueberschreiten (der Drucker laeuft dann
        unbeaufsichtigt ueber Feierabend hinaus weiter) - danach ist die
        Restzeit fuer den naechsten Auftrag dann aber verbraucht, da der
        Drucker erst nach Feierabend wieder frei wird. Vorherige Version
        brach bereits ab, wenn die Druckdauer DIESES Auftrags allein schon
        die Restzeit ueberschritt - das zaehlte faelschlich auch den
        letzten, gerade noch rechtzeitig gestarteten Auftrag nicht mit."""
        entries = self.farmbot_queue.list_entries(fb["id"])
        remaining = self._work_window_budget_minutes(fb) * 60
        fits = 0
        for e in entries:
            if remaining <= 0:
                break
            dur = e.get("duration_sec")
            if dur is None:
                break  # ab hier unbekannte Dauer - Abschaetzung endet hier bewusst (siehe Kommentar unten)
            fits += 1
            remaining -= dur
        return {
            "display_name": self._farmbot_display_name(fb),
            "queue_count": len(entries),
            "fits_in_workday": fits,
        }

    def get_farmbots_status(self):
        return [dict(fb, **self._farmbot_status_extra(fb)) for fb in self.get_farmbots()]

    def get_farmbot_jobs(self, farmbot_id):
        return self.farmbot_queue.list_entries(farmbot_id)

    def get_farmbot_job_thumbnail_path(self, farmbot_id, job_id):
        return self.farmbot_queue.get_thumbnail_path(farmbot_id, job_id)

    def _reorder_farmbot_queue(self, farmbot_id):
        """Wird nach JEDEM Hinzufuegen eines neuen Auftrags automatisch
        aufgerufen (siehe add_farmbot_job(), auf ausdruecklichen
        Nutzerwunsch). Zwei Kriterien, in dieser Prioritaet:
          1. Auftraege, die die eingestellte maximale Wartezeit
             ("max_queue_days") bereits erreicht/ueberschritten haben,
             werden ganz nach vorne gestellt (laengste Wartezeit zuerst) -
             sie muessen unabhaengig von ihrer Druckdauer vorrangig
             abgearbeitet werden.
          2. Alle uebrigen Auftraege: aufsteigend nach geschaetzter
             Druckdauer ("duration_sec") sortiert - das ist die klassische
             "Shortest Job First"-Heuristik, die (unabhaengig vom exakten
             Restzeit-Budget) nachweislich die ANZAHL der innerhalb eines
             Zeitbudgets noch STARTBAREN Auftraege maximiert (v2.6.1: der
             Arbeitstag begrenzt nur das Starten, nicht die Fertigstellung
             - ein gestarteter Druck darf unbeaufsichtigt ueber Feierabend
             hinaus weiterlaufen, siehe _farmbot_status_extra()).
             Auftraege OHNE bekannte Dauer (Datei ohne auslesbare
             Zeitschaetzung, siehe _extract_print_duration_seconds())
             werden bewusst ans Ende gestellt, statt eine Dauer zu raten -
             auf ausdruecklichen Nutzerwunsch ("nur automatisch, kein
             Eingriff")."""
        fb = self.get_farmbot_cfg(farmbot_id)
        if not fb:
            return
        entries = self.farmbot_queue.list_entries(farmbot_id)
        if len(entries) < 2:
            return
        max_days = fb.get("max_queue_days") or 3
        now = datetime.now()

        def age_days(e):
            try:
                added = datetime.strptime(e["added_at"], "%Y-%m-%d %H:%M:%S")
            except Exception:
                return 0.0
            return (now - added).total_seconds() / 86400.0

        urgent = sorted((e for e in entries if age_days(e) >= max_days), key=age_days, reverse=True)
        rest = sorted((e for e in entries if age_days(e) < max_days),
                       key=lambda e: (e.get("duration_sec") is None, e.get("duration_sec") or 0))
        self.farmbot_queue.reorder(farmbot_id, [e["job_id"] for e in urgent + rest])

    def add_farmbot_job(self, farmbot_id, local_path, filename):
        fb = self.get_farmbot_cfg(farmbot_id)
        if not fb:
            return False, "FarmBot nicht gefunden.", None
        entry = self.farmbot_queue.add_entry(farmbot_id, local_path, filename)
        self._cleanup_job_file({"local_path": local_path})
        if not entry:
            return False, "Datei konnte nicht zur Warteschlange hinzugefuegt werden.", None
        self._reorder_farmbot_queue(farmbot_id)
        return True, None, entry

    def delete_farmbot_job(self, farmbot_id, job_id):
        return self.farmbot_queue.delete_entry(farmbot_id, job_id)

    def reorder_farmbot_queue(self, farmbot_id, ordered_job_ids):
        """v2.7.0 - auf ausdruecklichen Nutzerwunsch: die automatisch
        berechnete Reihenfolge (siehe _reorder_farmbot_queue()) soll sich
        haendisch uebersteuern lassen, genau wie bei der Warteschlange
        eines einzelnen Druckers (siehe reorder_print_queue()). Diese
        manuelle Reihenfolge bleibt bestehen, bis der naechste Auftrag
        hinzugefuegt wird - add_farmbot_job() ruft danach weiterhin
        IMMER automatisch _reorder_farmbot_queue() auf, das uebersteuert
        eine manuelle Umsortierung also bewusst wieder (identisches
        Verhalten zu vorher, nur dass es jetzt explizit eine manuelle
        Zwischenstufe gibt)."""
        return self.farmbot_queue.reorder(farmbot_id, ordered_job_ids)

    def _update_bed_confirm_flags(self):
        """Erkennt je Drucker den Uebergang "beschaeftigt" -> "nicht mehr
        beschaeftigt" (unabhaengig vom genauen Status-Wert, siehe
        PRINTER_BUSY_STATES - funktioniert damit druckertyp-uebergreifend
        fuer Bambu UND Ultimaker, ohne druckerspezifische Status-Werte zu
        erraten) und merkt sich das als "Druckraum vermutlich noch belegt
        von einem vorherigen Druck", bis entweder FarmBot per Kamera-
        Bestaetigung ("Druckraum frei") fortfaehrt oder irgendein neuer
        Druck auf diesem Drucker erfolgreich gestartet wurde (dann ist die
        Frage ohnehin hinfaellig). Guenstig genug, um bei jedem
        /api/status-Abruf mitzulaufen - kein eigener Hintergrund-Thread
        noetig, siehe all_status()."""
        for pid, conn in self.connections.items():
            state = str(conn.status.get("gcode_state") or "").upper()
            busy = state in PRINTER_BUSY_STATES
            was_busy = self._printer_was_busy.get(pid, False)
            if was_busy and not busy:
                self._farmbot_bed_confirm_pending[pid] = True
            self._printer_was_busy[pid] = busy

    def _farmbot_matching_printers(self, fb: dict):
        """Alle Drucker im Dashboard, die zur Hersteller-/Familienauswahl
        dieses FarmBot passen UND fuer einen automatisierten Druckstart
        grundsaetzlich nutzbar sind (bei Ultimaker: bereits gekoppelt,
        siehe start_ultimaker_pairing())."""
        out = []
        for p in self.cfg.get("printers", []):
            if p.get("type", "bambu") != fb["manufacturer"]:
                continue
            if fb["manufacturer"] == "bambu" and p.get("bambu_family", "x1") != fb.get("bambu_family", "x1"):
                continue
            if fb["manufacturer"] == "ultimaker" and not (p.get("ultimaker_auth_id") and p.get("ultimaker_auth_key")):
                continue
            out.append(p)
        return out

    def pick_farmbot_job(self, farmbot_id, exclude_printer_ids=None):
        """Ermittelt OHNE Seiteneffekt (keine Datei wird verschoben, kein
        Druck gestartet) den naechsten Auftrag dieses FarmBot sowie einen
        passenden, gerade freien Zieldrucker - fuer den "Naechsten Druck
        starten"-Knopf, VOR der eigentlichen Kamera-Bestaetigung/Zuweisung
        (siehe assign_farmbot_job()). `exclude_printer_ids` wird genutzt,
        wenn der Nutzer im Kamera-Dialog "anderer Drucker" waehlt - dann
        wird derselbe Auftrag erneut, aber ohne die bereits abgelehnten
        Drucker, zugeordnet.

        Lastverteilung: unter den aktuell freien, passenden Druckern wird
        der mit den WENIGSTEN bisher ueber FarmBot gestarteten Auftraegen
        gewaehlt (self._farmbot_print_counts, rein in-memory seit dem
        letzten Programmstart) - bei Gleichstand entscheidet die Anzeige-
        Reihenfolge/ID (deterministisch, kein Zufall)."""
        fb = self.get_farmbot_cfg(farmbot_id)
        if not fb:
            return False, "FarmBot nicht gefunden.", None
        if not fb.get("enabled", True):
            return False, "Dieser FarmBot ist deaktiviert.", None
        entries = self.farmbot_queue.list_entries(farmbot_id)
        if not entries:
            return False, "Die Warteschlange ist leer.", None
        next_job = entries[0]

        exclude = set(exclude_printer_ids or [])
        candidates = [p for p in self._farmbot_matching_printers(fb)
                      if p["id"] not in exclude and self.is_ready_for_next_print(p["id"])]
        if not candidates:
            return False, ("Kein freier Drucker der gewaehlten Hersteller-/Familienauswahl "
                            "verfuegbar."), None
        candidates.sort(key=lambda p: (self._farmbot_print_counts.get(p["id"], 0), p.get("order", 0), p["id"]))
        target = candidates[0]
        needs_confirm = bool(self._farmbot_bed_confirm_pending.get(target["id"], False))
        return True, None, {
            "job_id": next_job["job_id"],
            "filename": next_job["filename"],
            "printer_id": target["id"],
            "printer_name": target["name"],
            "needs_bed_confirm": needs_confirm,
        }

    def assign_farmbot_job(self, farmbot_id, job_id, printer_id):
        """Fuehrt das Ergebnis von pick_farmbot_job() tatsaechlich aus -
        erst HIER wird die Datei in einen temporaeren Job-Ordner kopiert
        und der eigentliche Druckvorgang angestossen (fruehestens, nachdem
        der Nutzer eine ggf. noetige Kamera-Bestaetigung gegeben hat,
        siehe pick_farmbot_job()).

        WICHTIG (Unabhaengigkeit von der druckereigenen Warteschlange,
        auf ausdruecklichen Nutzerwunsch): dies laeuft NICHT ueber
        enqueue_upload()/self.queue/start_next_queued_print() (das koennte
        mit dort bereits manuell liegenden Auftraegen desselben Druckers
        kollidieren bzw. deren Reihenfolge durcheinanderbringen), sondern
        direkt wie ein frischer manueller Drag&Drop-Upload auf die
        Drucker-Kachel selbst, ueber dieselben Basisfunktionen
        (prepare_print_job() fuer Bambu, send_ultimaker_print_now() fuer
        Ultimaker) - der Drucker merkt also keinen Unterschied, ob der
        Auftrag manuell oder ueber FarmBot kam, und eine bereits laufende
        eigene Warteschlange dieses Druckers bleibt unberuehrt.

        Bei Bambu ist dies bewusst NUR der erste (Vorschau-)Schritt, genau
        wie bei einem manuellen Upload: der Rueckgabewert enthaelt die
        AMS-Zuordnungsvorschau; das Frontend oeffnet darauf denselben
        bestehenden AMS-Dialog und bestaetigt ueber den bestehenden
        Endpunkt /api/printers/<id>/print/confirm (start_confirm_print_job())
        - dort erfolgt dann auch die vom Nutzer gewuenschte AMS-Zuordnung
        "direkt beim Start, nach Auswahl des Druckers und Bestaetigung der
        Verfuegbarkeit". Sowohl der Bambu- als auch der Ultimaker-Pfad
        laufen anschliessend asynchron in einem Hintergrund-Thread (Upload
        kann dauern) - der eigentliche Erfolg (und damit das Entfernen aus
        der FarmBot-Warteschlange, die Lastverteilungs-Zaehlung und das
        Zuruecksetzen des "Druckraum frei"-Flags) wird deshalb NICHT hier,
        sondern zentral in _record_history_after_send() behandelt, siehe
        dort ("farmbot_ref") - identisch zum bestehenden Muster fuer
        history_ref/queue_ref."""
        fb = self.get_farmbot_cfg(farmbot_id)
        if not fb:
            return False, "FarmBot nicht gefunden.", None
        target_cfg = self.get_printer_cfg(printer_id)
        if not target_cfg:
            return False, "Ziel-Drucker nicht gefunden.", None
        if target_cfg.get("type", "bambu") != fb["manufacturer"] or (
            fb["manufacturer"] == "bambu"
            and target_cfg.get("bambu_family", "x1") != fb.get("bambu_family", "x1")
        ):
            return False, "Ziel-Drucker passt nicht zur Hersteller-/Familienauswahl dieses FarmBot.", None
        if not self.is_ready_for_next_print(printer_id):
            return False, "Ziel-Drucker ist inzwischen nicht mehr frei - bitte erneut versuchen.", None

        stored_path, filename = self.farmbot_queue.get_job_file_path(farmbot_id, job_id)
        if not stored_path:
            return False, "Dieser Auftrag ist nicht mehr vorhanden.", None
        try:
            tmp_path = self._copy_to_temp_job_dir(stored_path, filename)
        except Exception as e:
            return False, f"Datei konnte nicht kopiert werden: {e}", None

        farmbot_ref = {"farmbot_id": farmbot_id, "job_id": job_id}
        if target_cfg.get("type") == "ultimaker":
            ok, err, new_job_id = self.send_ultimaker_print_now(printer_id, tmp_path, filename, farmbot_ref=farmbot_ref)
            if not ok:
                self._cleanup_job_file({"local_path": tmp_path})
                return False, err, None
            result = {"mode": "ultimaker", "job_id": new_job_id}
        else:
            ok, err, new_job_id, preview = self.prepare_print_job(printer_id, tmp_path, filename, farmbot_ref=farmbot_ref)
            if not ok:
                self._cleanup_job_file({"local_path": tmp_path})
                return False, err, None
            result = {
                "mode": "bambu",
                "job_id": new_job_id,
                "filename": filename,
                "filaments": preview["filaments"],
                "ams_trays": preview["ams_trays"],
                "multi_nozzle": bool(preview.get("multi_nozzle", False)),
                "total_filaments": preview.get("total_filaments", len(preview["filaments"])),
            }

        return True, None, result

    def all_status(self):
        # v2.6.0: bei jedem Status-Abruf mitlaufen lassen (siehe
        # _update_bed_confirm_flags()) - guenstig genug, kein eigener
        # Hintergrund-Thread noetig, und so garantiert immer aktuell, wenn
        # das FarmBot-Feld im Dashboard als naechstes "Druckraum frei?"
        # abfragen muesste.
        self._update_bed_confirm_flags()
        out = []
        for p in self.cfg["printers"]:
            conn = self.connections.get(p["id"])
            item = {
                "id": p["id"],
                "name": p["name"],
                "ip": p["ip"],
                "type": p.get("type", "bambu"),
                # v2.3.0: Raum-Zuordnung und Anzeige-Reihenfolge - siehe
                # assign_printer_group()/reorder_printers() sowie die
                # gruppierte Darstellung in refresh() im <script>-Block.
                "group_id": p.get("group_id"),
                "order": p.get("order", 0),
            }
            item.update(conn.status if conn else {})
            item["extras"] = self._resolve_extras(p)
            if p.get("type") == "ultimaker":
                item["ultimaker_paired"] = bool(p.get("ultimaker_auth_id") and p.get("ultimaker_auth_key"))
            # MK6 v2.1.0: Druckerfamilie (x1/a1/h2/...) fuer Bambu-Lab-Drucker
            # mitliefern, damit das Frontend beim Zuweisen (openAssignModal)
            # nur Drucker derselben Familie als Ziel anbietet.
            if p.get("type", "bambu") == "bambu":
                item["bambu_family"] = p.get("bambu_family", "x1")
            # MK6 v1.2.0: Anzahl wartender Auftraege, fuer das Badge am
            # Warteschlangen-Symbol der Kachel - wird ueber denselben
            # 2,5-Sekunden-Status-Poll mitgeliefert, kein eigener Endpunkt
            # noetig. Guenstig genug (kleine JSON-Datei einlesen), um bei
            # jedem Status-Abruf frisch berechnet zu werden.
            item["queue_count"] = len(self.queue.list_entries(self._qk(p["id"])))
            # MK6 v2.2.0: Vorschaubild des aktuellen/zuletzt gestarteten
            # Druckauftrags fuer die Anzeige neben dem Fortschrittsbalken.
            # Quelle: der NEUESTE Verlaufseintrag dieses Druckers (Verlauf
            # wird bereits bei jedem erfolgreich ueber das Dashboard
            # gesendeten Auftrag befuellt, siehe PrintHistoryStore/
            # _record_history_after_send() - kein neuer Speicherort noetig,
            # kein zusaetzlicher Aufruf an den Drucker selbst). Ist bewusst
            # NICHT auf "druckt gerade" beschraenkt - bei OctoPrint/
            # Creality/Formlabs (kein Versand ueber das Dashboard moeglich)
            # bleibt der Verlauf ohnehin leer, das Bild erscheint dort also
            # gar nicht erst.
            latest_history = self.history.list_entries(p["id"])
            if latest_history:
                item["current_thumb_job_id"] = latest_history[0]["job_id"]
                item["current_thumb_has_image"] = bool(latest_history[0].get("has_image"))
            else:
                item["current_thumb_job_id"] = None
                item["current_thumb_has_image"] = False
            out.append(item)
        return out

    def send_extra_command(self, printer_id, extra_id, action):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden."
        extra = next((e for e in p.get("extras", []) if e.get("id") == extra_id), None)
        if not extra or extra.get("kind") != "switch":
            return False, "Schalter nicht gefunden."
        topic = extra.get("command_topic")
        payload = extra.get("payload_on") if action == "on" else extra.get("payload_off")
        if not topic or payload is None:
            return False, "Schalter ist in config.json nicht vollstaendig konfiguriert."
        ok = self.extras.publish(topic, payload)
        return ok, (None if ok else "MQTT-Verbindung fuer Sensoren/Schalter nicht verfuegbar.")

    def send_print_job(self, printer_id, local_path, remote_name):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        if p.get("type", "bambu") != "bambu":
            return False, "Druckauftrag per Drag & Drop wird aktuell nur fuer Bambu Lab Drucker unterstuetzt.", None
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine Verbindung zu diesem Drucker.", None
        try:
            ams_summary = conn.send_print(local_path, remote_name, None)
            return True, None, ams_summary
        except Exception as e:
            return False, str(e), None

    # ------------------------------------------------------------------
    # Zweistufiger Ablauf fuer die AMS-Zuordnungspruefung im Browser
    # (wie in Bambu Studio): erst "prepare" (Datei parsen, Vorschlag
    # anzeigen), dann "confirm" (mit ggf. vom Nutzer korrigierter
    # Zuordnung tatsaechlich hochladen + drucken), oder "cancel".
    # ------------------------------------------------------------------
    def _purge_stale_print_jobs(self):
        cutoff = time.time() - self.PRINT_JOB_MAX_AGE_SEC
        stale = [jid for jid, j in self._print_jobs.items() if j["created"] < cutoff]
        for jid in stale:
            job = self._print_jobs.pop(jid, None)
            if job:
                self._cleanup_job_file(job)
            with self._print_progress_lock:
                self._print_progress.pop(jid, None)

    def prepare_print_job(self, printer_id, local_path, remote_name, history_ref=None, queue_ref=None, farmbot_ref=None):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None, None
        if p.get("type", "bambu") != "bambu":
            return False, "Druckauftrag per Drag & Drop wird aktuell nur fuer Bambu Lab Drucker unterstuetzt.", None, None
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine Verbindung zu diesem Drucker.", None, None

        preview = conn.preview_print(local_path)

        with self._print_jobs_lock:
            self._purge_stale_print_jobs()
            job_id = uuid.uuid4().hex
            self._print_jobs[job_id] = {
                "local_path": local_path,
                "remote_name": remote_name,
                "printer_id": printer_id,
                "created": time.time(),
                # MK6 v1.2.0: siehe _record_history_after_send() - history_ref
                # verhindert einen doppelten Verlaufseintrag bei Reprint/
                # Warteschlange, queue_ref entfernt den urspruenglichen
                # Warteschlangen-Eintrag erst NACH bestaetigtem Erfolg.
                "history_ref": history_ref,
                "queue_ref": queue_ref,
                # v2.6.0: siehe _record_history_after_send() - raeumt den
                # FarmBot-Warteschlangen-Eintrag ebenfalls erst NACH
                # bestaetigtem Erfolg auf (AMS-Zuordnung erfolgt bei Bambu
                # erst NACH diesem Aufruf, ueber den normalen Bestaetigungs-
                # Dialog/-Endpunkt - siehe assign_farmbot_job()).
                "farmbot_ref": farmbot_ref,
            }
        return True, None, job_id, preview

    def _set_progress(self, job_id, **kwargs):
        with self._print_progress_lock:
            p = self._print_progress.setdefault(job_id, {
                "phase": "idle", "sent": 0, "total": 0, "percent": 0,
                "error": None, "ams": None,
            })
            p.update(kwargs)

    def get_print_progress(self, job_id):
        with self._print_progress_lock:
            p = self._print_progress.get(job_id)
            return dict(p) if p else None

    def start_confirm_print_job(self, job_id, mapping, timelapse=False, bed_leveling=True, flow_cali=True, used_indices=None, nozzle_offset_cali=True):
        """Startet FTPS-Upload + Druckstart in einem Hintergrund-Thread
        und kehrt SOFORT zurueck - der Fortschritt wird ueber
        get_print_progress(job_id) abgefragt (Polling vom Browser).
        Bei einem Fehler bleiben Job und Temp-Datei bewusst erhalten
        (kein Cleanup), damit der Nutzer erneut "Drucken starten"
        klicken kann, ohne die Datei nochmal hochladen und die
        AMS-Zuordnung neu waehlen zu muessen. Nur bei Erfolg oder durch
        cancel_print_job()/die 20-Minuten-Aufraeumroutine wird die
        Temp-Datei geloescht. timelapse (seit v2.11.0): vom Nutzer im
        Browser gewaehlter Wert fuer die Zeitraffer-Aufnahme dieses
        Drucks, wird unveraendert an conn.send_print() durchgereicht.
        bed_leveling (seit v2.12.0, Standard True): analog dazu fuer die
        automatische Bettnivelierung dieses Drucks. flow_cali (seit
        v2.13.0, Standard True): analog dazu fuer die Fluss-
        Kalibrierung dieses Drucks."""
        with self._print_jobs_lock:
            job = self._print_jobs.get(job_id)
        if not job:
            return False, "Druckauftrag nicht gefunden oder abgelaufen - bitte Datei erneut hochladen."
        conn = self.connections.get(job["printer_id"])
        if not conn:
            return False, "Keine Verbindung mehr zu diesem Drucker."

        try:
            total_size = os.path.getsize(job["local_path"])
        except OSError:
            with self._print_jobs_lock:
                self._print_jobs.pop(job_id, None)
            return False, "Zwischengespeicherte Datei nicht mehr vorhanden - bitte erneut hochladen."

        self._set_progress(job_id, phase="uploading", sent=0, total=total_size, percent=0, error=None, ams=None)

        def worker():
            def on_progress(sent, total):
                percent = int(sent * 100 / total) if total else 0
                self._set_progress(job_id, phase="uploading", sent=sent, total=total, percent=percent)
            try:
                ams_summary = conn.send_print(job["local_path"], job["remote_name"], mapping, on_progress=on_progress, timelapse=timelapse, bed_leveling=bed_leveling, flow_cali=flow_cali, used_indices=used_indices, nozzle_offset_cali=nozzle_offset_cali)
                self._set_progress(job_id, phase="done", sent=total_size, total=total_size, percent=100, ams=ams_summary)
                # MK6: erfolgreich gesendeten Auftrag in den Verlauf des
                # Druckers uebernehmen (bzw. bei Reprint/Warteschlange nur
                # den bestehenden Eintrag aktualisieren - siehe
                # _record_history_after_send()), BEVOR die temporaere Datei
                # unten per _cleanup_job_file() geloescht wird.
                self._record_history_after_send(job)
                with self._print_jobs_lock:
                    self._print_jobs.pop(job_id, None)
                self._cleanup_job_file(job)
            except Exception as e:
                self._set_progress(job_id, phase="error", error=str(e))

        threading.Thread(target=worker, daemon=True).start()
        return True, None

    def cancel_print_job(self, job_id):
        with self._print_jobs_lock:
            job = self._print_jobs.pop(job_id, None)
        if job:
            self._cleanup_job_file(job)
        with self._print_progress_lock:
            self._print_progress.pop(job_id, None)
        return True

    @staticmethod
    def _cleanup_job_file(job):
        try:
            os.remove(job["local_path"])
            os.rmdir(os.path.dirname(job["local_path"]))
        except Exception:
            pass

    def _record_history_after_send(self, job):
        """MK6 v1.2.0: gemeinsame Verlaufs-/Warteschlangen-Buchfuehrung
        NACH erfolgreichem Senden, verwendet von start_confirm_print_job()
        (Bambu) und send_ultimaker_print_now() (Ultimaker).

        - Traegt den Auftrag normalerweise als NEUEN Eintrag in den
          Verlauf des Zieldruckers ein (history.add_entry()).
        - AUSSER `job["history_ref"]` verweist auf einen Verlaufseintrag
          DESSELBEN Druckers (job["history_ref"]["printer_id"] ==
          job["printer_id"]) - dann wird stattdessen NUR dieser bestehende
          Eintrag aktualisiert (history.touch_entry()), damit ein erneut
          gedruckter Verlaufseintrag nicht ein zweites Mal in der Liste
          auftaucht. Wurde der Auftrag hingegen einem ANDEREN Drucker
          zugewiesen, ist ein neuer Eintrag in DESSEN Verlauf korrekt (er
          wurde dort schliesslich tatsaechlich gedruckt).
        - War der Auftrag Teil einer Warteschlange (`job["queue_ref"]`
          gesetzt), wird der Warteschlangen-Eintrag jetzt entfernt - ERST
          NACH bestaetigtem Erfolg, damit ein fehlgeschlagener/
          abgebrochener Versuch ihn nicht verliert (siehe start_
          next_queued_print()-Kommentar: "Druckraum leer" kann dann
          einfach erneut geklickt werden)."""
        printer_id = job["printer_id"]
        history_ref = job.get("history_ref")
        if history_ref and history_ref.get("printer_id") == printer_id:
            self.history.touch_entry(history_ref["printer_id"], history_ref["job_id"])
        else:
            self.history.add_entry(printer_id, job["local_path"], job["remote_name"])
        queue_ref = job.get("queue_ref")
        if queue_ref:
            self.queue.delete_entry(queue_ref["printer_id"], queue_ref["job_id"])
        # v2.6.0: analoges Aufraeumen fuer einen FarmBot-Auftrag - siehe
        # assign_farmbot_job()/prepare_print_job()/send_ultimaker_print_now().
        # Erst HIER (nach bestaetigtem Senden) wird der Warteschlangen-
        # Eintrag entfernt und die Lastverteilungs-Zaehlung sowie ein noch
        # offenes "Druckraum frei"-Flag fuer den Zieldrucker aktualisiert -
        # ein fehlgeschlagener Versuch darf den Auftrag nicht aus der
        # FarmBot-Warteschlange verlieren.
        farmbot_ref = job.get("farmbot_ref")
        if farmbot_ref:
            self.farmbot_queue.delete_entry(farmbot_ref["farmbot_id"], farmbot_ref["job_id"])
            self._farmbot_print_counts[printer_id] = self._farmbot_print_counts.get(printer_id, 0) + 1
            self._farmbot_bed_confirm_pending.pop(printer_id, None)

    def is_printer_busy(self, printer_id) -> bool:
        """MK6 v1.2.0: True, wenn der Druckraum dieses Druckers gerade
        belegt ist (siehe PRINTER_BUSY_STATES) - entscheidet, ob ein neu
        hochgeladener/erneut gestarteter Druckauftrag sofort gesendet
        oder stattdessen in die Warteschlange gelegt wird. Unbekannte/
        nicht verbundene Drucker gelten bewusst als NICHT beschaeftigt
        (liefert sonst widerspruechlich immer "beschaeftigt", solange der
        Status noch nicht einmal einmal empfangen wurde) - ein
        tatsaechliches Verbindungsproblem wird ohnehin an anderer Stelle
        (send_print()) gemeldet."""
        conn = self.connections.get(printer_id)
        if not conn:
            return False
        state = str(conn.status.get("gcode_state") or "").upper()
        return state in PRINTER_BUSY_STATES

    def is_printer_offline(self, printer_id) -> bool:
        """v2.14.0: True, wenn der Drucker aktuell NICHT verbunden ist
        (status["connected"] ist False, z. B. ausgeschaltet/nicht im
        Netz). Ein per Drag & Drop zugewiesener Druck wird dann - wie bei
        einem beschaeftigten Drucker - automatisch in dessen Warteschlange
        gelegt, statt mit einer Fehlermeldung abzubrechen (siehe
        queue_reason()). Unbekannte Drucker (keine Verbindung registriert)
        gelten NICHT als offline - dort greift weiterhin die bisherige
        Fehlermeldung."""
        conn = self.connections.get(printer_id)
        if not conn:
            return False
        return not bool(conn.status.get("connected"))

    def queue_reason(self, printer_id):
        """v2.14.0: Grund, warum ein neuer Druckauftrag statt sofort zu
        senden in die Warteschlange gelegt wird: "busy" (Druckraum belegt,
        siehe is_printer_busy()), "offline" (Drucker nicht erreichbar, siehe
        is_printer_offline()) oder None (sofort senden)."""
        if self.is_printer_busy(printer_id):
            return "busy"
        if self.is_printer_offline(printer_id):
            return "offline"
        return None

    def is_ready_for_next_print(self, printer_id) -> bool:
        """v2.0.1: Gibt an, ob die Warteschlange dieses Druckers jetzt
        fortgesetzt werden darf ("Druckraum leer"-Knopf). Bei Bambu Lab
        strenger als is_printer_busy(): reicht "nicht beschaeftigt" allein
        NICHT - verlangt EXPLIZIT einen der BAMBU_READY_FOR_NEXT_STATES
        ("FINISH", "IDLE" oder seit v2.1.1 auch "FAILED"), siehe Kommentar
        dort. Uebergangszustaende wie "PREPARE"/"SLICING" gelten damit
        bewusst NICHT als bereit, obwohl sie nicht in PRINTER_BUSY_STATES
        stehen. Fuer alle anderen
        Druckertypen (aktuell nur Ultimaker relevant, da nur diese Typen
        eine Warteschlange haben) bleibt es bei der bisherigen, einfachen
        Regel "nicht beschaeftigt" - dafuer wurde keine Verschaerfung
        angefragt."""
        p = self.get_printer_cfg(printer_id)
        ptype = p.get("type", "bambu") if p else "bambu"
        if ptype == "bambu":
            conn = self.connections.get(printer_id)
            if not conn:
                return False
            state = str(conn.status.get("gcode_state") or "").upper()
            return state in BAMBU_READY_FOR_NEXT_STATES
        return not self.is_printer_busy(printer_id)

    # v2.9.0: laufenden Druck abbrechen - auf ausdruecklichen Nutzerwunsch
    # ("Passe das Dashboard so an das ein laufender Druck abgebrochen
    # werden kann"). Reiner Dispatch nach Druckertyp auf die jeweils neu
    # ergaenzte Abbrechen-Methode der Connection-Klasse (siehe
    # PrinterConnection.request_stop_print()/OctoPrintConnection.
    # cancel_print()/CrealityConnection.cancel_print()/
    # UltimakerConnection.abort_print()) - jede davon nutzt ausschliesslich
    # offiziell dokumentierte Endpunkte/Befehle (siehe jeweilige
    # Methodendoku), keine geratenen Protokolldetails.
    #
    # Formlabs (Drucker/Wash/Cure) bleibt bewusst aussen vor: Druckauftraege
    # werden bei diesem Typ nicht ueber das Dashboard gestartet (siehe
    # README-Tabelle, Spalte "Druck per Drag & Drop" - "-"), sondern lokal
    # per PreForm - es gibt dafuer keinen vom Formlabs Local API offiziell
    # dokumentierten Fernabbruch-Endpunkt, ein geratener Endpunkt waere ein
    # Verstoss gegen die Projekt-Konvention "keine undokumentierten
    # Protokolldetails erfinden".
    def abort_print(self, printer_id):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Unbekannter Drucker."
        ptype = p.get("type", "bambu")
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine aktive Verbindung zu diesem Drucker."
        try:
            if ptype == "bambu":
                conn.request_stop_print()
            elif ptype == "octoprint":
                conn.cancel_print()
            elif ptype in CREALITY_TYPES:
                conn.cancel_print()
            elif ptype == "ultimaker":
                conn.abort_print()
            else:
                return False, (
                    "Fuer diesen Druckertyp ist das Abbrechen eines laufenden "
                    "Drucks ueber das Dashboard nicht unterstuetzt."
                )
        except Exception as e:
            return False, str(e)
        return True, None

    @staticmethod
    def _copy_to_temp_job_dir(stored_path, filename):
        """Kopiert eine dauerhaft gespeicherte Datei (Verlauf oder
        Warteschlange) in einen frischen temporaeren Job-Ordner, wie ihn
        prepare_print_job()/send_ultimaker_print_now() fuer jeden Upload
        erwarten. Wirft bei einem Fehler weiter (Aufrufer entscheidet
        ueber die Fehlermeldung) - raeumt den halb angelegten Ordner dabei
        aber auf."""
        tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
        tmp_path = os.path.join(tmp_dir, filename)
        try:
            shutil.copyfile(stored_path, tmp_path)
        except Exception:
            try:
                os.rmdir(tmp_dir)
            except Exception:
                pass
            raise
        return tmp_path

    # ------------------------------------------------------------------
    # Ultimaker: Kopplung ("Pairing") und Druckauftrag per Drag & Drop
    # (seit v1.6.3) - siehe UltimakerConnection.start_pairing()/
    # check_pairing()/send_print() fuer den technischen Hintergrund.
    # ------------------------------------------------------------------
    def start_ultimaker_pairing(self, printer_id):
        p = self.get_printer_cfg(printer_id)
        if not p or p.get("type") != "ultimaker":
            return False, "Kein Ultimaker-Drucker mit dieser ID gefunden."
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine Verbindung zu diesem Drucker."
        try:
            auth_id, auth_key = conn.start_pairing()
        except Exception as e:
            return False, f"Kopplungsanfrage fehlgeschlagen: {e}"
        self._ultimaker_pending_auth[printer_id] = (auth_id, auth_key, time.time())
        return True, None

    def check_ultimaker_pairing(self, printer_id):
        """Wird vom Frontend wiederholt abgefragt (Polling), waehrend
        auf die Bestaetigung am Drucker-Display gewartet wird. Liefert
        "pending" (weiter warten), "authorized" (Kopplung erfolgreich -
        id/key wurden bereits dauerhaft in config.json gespeichert) oder
        "unauthorized" (am Display abgelehnt)."""
        pending = self._ultimaker_pending_auth.get(printer_id)
        if not pending:
            return False, "Keine laufende Kopplungsanfrage fuer diesen Drucker.", None
        auth_id, auth_key, started_at = pending
        if time.time() - started_at > 120:
            self._ultimaker_pending_auth.pop(printer_id, None)
            return False, ("Kopplungsanfrage abgelaufen (keine Bestaetigung am Display "
                            "innerhalb von 2 Minuten) - bitte erneut versuchen."), None
        conn = self.connections.get(printer_id)
        if not conn:
            self._ultimaker_pending_auth.pop(printer_id, None)
            return False, "Keine Verbindung mehr zu diesem Drucker.", None
        try:
            status = conn.check_pairing(auth_id)
        except Exception as e:
            return False, f"Fehler beim Pruefen der Kopplung: {e}", None

        if status == "authorized":
            self._ultimaker_pending_auth.pop(printer_id, None)
            p = self.get_printer_cfg(printer_id)
            if p is not None:
                p["ultimaker_auth_id"] = auth_id
                p["ultimaker_auth_key"] = auth_key
                save_config(self.cfg)
            return True, None, "authorized"
        if status == "unauthorized":
            self._ultimaker_pending_auth.pop(printer_id, None)
            return True, None, "unauthorized"
        return True, None, "pending"

    def send_ultimaker_print_now(self, printer_id, local_path, filename, history_ref=None, queue_ref=None, farmbot_ref=None):
        """Anders als bei Bambu (siehe prepare_print_job()/
        start_confirm_print_job()) gibt es bei Ultimaker keine AMS-
        Zuordnung zu bestaetigen - der Druck wird deshalb SOFORT nach
        dem Hochladen der Datei ins Dashboard gestartet, ohne
        Zwischenschritt. Nutzt dieselben _print_jobs/_print_progress-
        Strukturen wie Bambu weiter, damit das Frontend denselben
        generischen Polling-Endpunkt (/print/progress/<job_id>)
        verwenden kann."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        if p.get("type") != "ultimaker":
            return False, "Diese Funktion ist nur fuer Ultimaker-Drucker verfuegbar.", None
        if not (p.get("ultimaker_auth_id") and p.get("ultimaker_auth_key")):
            return False, ("Dieser Ultimaker ist noch nicht mit dem Dashboard gekoppelt - "
                            "bitte zuerst koppeln."), None
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine Verbindung zu diesem Drucker.", None

        try:
            total_size = os.path.getsize(local_path)
        except OSError:
            return False, "Hochgeladene Datei nicht gefunden.", None

        with self._print_jobs_lock:
            self._purge_stale_print_jobs()
            job_id = uuid.uuid4().hex
            self._print_jobs[job_id] = {
                "local_path": local_path,
                "remote_name": filename,
                "printer_id": printer_id,
                "created": time.time(),
                "history_ref": history_ref,   # MK6 v1.2.0: siehe _record_history_after_send()
                "queue_ref": queue_ref,
                "farmbot_ref": farmbot_ref,   # v2.6.0: siehe _record_history_after_send()
            }

        self._set_progress(job_id, phase="uploading", sent=0, total=total_size, percent=0, error=None)

        def worker():
            def on_progress(sent, total):
                percent = int(sent * 100 / total) if total else 0
                self._set_progress(job_id, phase="uploading", sent=sent, total=total, percent=percent)
            try:
                conn.send_print(local_path, filename, on_progress=on_progress)
                self._set_progress(job_id, phase="done", sent=total_size, total=total_size, percent=100)
                # MK6: siehe identischer Kommentar in start_confirm_print_job() oben.
                self._record_history_after_send({
                    "printer_id": printer_id, "local_path": local_path,
                    "remote_name": filename, "history_ref": history_ref, "queue_ref": queue_ref,
                    "farmbot_ref": farmbot_ref,
                })
                with self._print_jobs_lock:
                    job = self._print_jobs.pop(job_id, None)
                if job:
                    self._cleanup_job_file(job)
            except Exception as e:
                self._set_progress(job_id, phase="error", error=str(e))

        threading.Thread(target=worker, daemon=True).start()
        return True, None, job_id

    # ------------------------------------------------------------------
    # MK6: Druckauftrags-Verlauf - Abfragen, Loeschen, Erneut drucken
    # (siehe PrintHistoryStore-Kommentar fuer die Ablage). Diese drei
    # Methoden sind duenne Wrapper um PrintHistoryStore, mit Ausnahme
    # von reprint_from_history(), das den bestehenden Sende-Ablauf
    # (prepare_print_job()/send_ultimaker_print_now()) wiederverwendet,
    # statt eine eigene, parallele Druckstart-Logik einzufuehren.
    # ------------------------------------------------------------------
    def get_print_history(self, printer_id):
        return self.history.list_entries(printer_id)

    def delete_print_history_entry(self, printer_id, job_id):
        return self.history.delete_entry(printer_id, job_id)

    def get_print_history_thumbnail_path(self, printer_id, job_id):
        return self.history.get_thumbnail_path(printer_id, job_id)

    def reprint_from_history(self, printer_id, job_id):
        """Startet einen im Verlauf gespeicherten Druckauftrag erneut -
        ueber genau denselben Ablauf wie ein frischer Drag&Drop-Upload,
        mit der gespeicherten Datei als Quelle. Die Verlaufsdatei selbst
        bleibt dabei unangetastet (es wird zuerst eine Kopie in einem
        neuen temporaeren Job-Ordner angelegt, wie es prepare_print_job()/
        send_ultimaker_print_now() ohnehin fuer jeden Upload erwarten -
        deren Cleanup-Pfade loeschen also nur die Kopie, nie das
        Original im Verlauf).

        Fuer Bambu-Drucker durchlaeuft das erneut den AMS-Zuordnungs-
        dialog (preview_print()) statt die frueher gesendete Zuordnung
        blind zu wiederholen - die AMS-Bestueckung kann sich seit dem
        letzten Druck geaendert haben. Fuer Ultimaker (keine AMS-
        Zuordnung noetig) wird der Druck dagegen sofort gestartet,
        identisch zu send_ultimaker_print_now().

        MK6 v1.2.0: Ist der Drucker gerade beschaeftigt (is_printer_busy()),
        wird NICHT sofort erneut gedruckt, sondern der Auftrag landet in
        dessen Warteschlange (mode "queued") - mit history_ref auf den
        urspruenglichen Verlaufseintrag, damit ein spaeteres tatsaechliches
        Senden ueber die Warteschlange KEINEN zweiten Verlaufseintrag
        erzeugt (siehe _record_history_after_send()). Auch im NICHT
        beschaeftigten Fall wird history_ref mitgegeben, aus demselben
        Grund - ein direktes "Erneut drucken" soll den Verlaufseintrag nur
        aktualisieren, nicht verdoppeln."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        stored_path, filename = self.history.get_job_file_path(printer_id, job_id)
        if not stored_path:
            return False, "Dieser Verlaufseintrag ist nicht mehr vorhanden.", None

        history_ref = {"printer_id": printer_id, "job_id": job_id}

        reason = self.queue_reason(printer_id)  # v2.14.0: busy ODER offline
        if reason:
            entry = self.queue.add_entry(self._qk(printer_id), stored_path, filename, history_ref=history_ref)
            if not entry:
                return False, "Auftrag konnte nicht in die Warteschlange gelegt werden.", None
            return True, None, {"mode": "queued", "queue_entry": entry, "reason": reason}

        try:
            tmp_path = self._copy_to_temp_job_dir(stored_path, filename)
        except Exception as e:
            return False, f"Datei konnte nicht aus dem Verlauf kopiert werden: {e}", None

        if p.get("type") == "ultimaker":
            ok, err, new_job_id = self.send_ultimaker_print_now(printer_id, tmp_path, filename, history_ref=history_ref)
            if not ok:
                self._cleanup_job_file({"local_path": tmp_path})
                return False, err, None
            return True, None, {"mode": "ultimaker", "job_id": new_job_id}

        ok, err, new_job_id, preview = self.prepare_print_job(printer_id, tmp_path, filename, history_ref=history_ref)
        if not ok:
            self._cleanup_job_file({"local_path": tmp_path})
            return False, err, None
        return True, None, {
            "mode": "bambu",
            "job_id": new_job_id,
            "filename": filename,
            "filaments": preview["filaments"],
            "ams_trays": preview["ams_trays"],
            "multi_nozzle": bool(preview.get("multi_nozzle", False)),
            "total_filaments": preview.get("total_filaments", len(preview["filaments"])),
        }

    # ------------------------------------------------------------------
    # MK6 v1.2.0 NEUES FEATURE: Warteschlange je Drucker (siehe
    # PrintQueueStore-Kommentar). Analog zu reprint_from_history() oben
    # nutzt start_next_queued_print() denselben Sende-Ablauf wieder
    # (prepare_print_job()/send_ultimaker_print_now()), statt eine eigene
    # parallele Druckstart-Logik einzufuehren.
    # ------------------------------------------------------------------
    def get_print_queue(self, printer_id):
        return self.queue.list_entries(self._qk(printer_id))

    def delete_print_queue_entry(self, printer_id, job_id):
        return self.queue.delete_entry(self._qk(printer_id), job_id)

    def get_print_queue_thumbnail_path(self, printer_id, job_id):
        return self.queue.get_thumbnail_path(self._qk(printer_id), job_id)

    def reorder_print_queue(self, printer_id, ordered_job_ids):
        return self.queue.reorder(self._qk(printer_id), ordered_job_ids)

    def enqueue_upload(self, printer_id, local_path, filename):
        """Legt eine frisch hochgeladene Datei in die Warteschlange - sei
        es automatisch, weil der Drucker beim Hochladen beschaeftigt war
        (api_print_prepare()/api_ultimaker_print()), oder weil der Nutzer
        bewusst manuell vorab einreiht (api_print_queue_add()). `local_path`
        ist eine EINMALIGE Temp-Datei dieses Uploads (wie sonst auch beim
        direkten Druckstart) - queue.add_entry() kopiert sie in den
        Warteschlangen-Ordner, das Original wird danach hier geloescht
        (identisch zum Muster von _cleanup_job_file())."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        entry = self.queue.add_entry(self._qk(printer_id), local_path, filename)
        self._cleanup_job_file({"local_path": local_path})
        if not entry:
            return False, "Datei konnte nicht in die Warteschlange gelegt werden.", None
        return True, None, entry

    def _validate_assign_target(self, source_cfg, target_cfg):
        """MK6 v2.1.0: prueft, ob ein Druckauftrag von source_cfg auf
        target_cfg zugewiesen werden darf. Beide Drucker muessen vom
        selben Typ sein; bei Bambu Lab zusaetzlich derselben Druckerfamilie
        angehoeren (z.B. nur A1 untereinander, nur X1 untereinander) - ein
        auf A1 vorbereiteter Druckauftrag (Slicing/AMS-Zuordnung) ist auf
        einem X1 nicht ohne Weiteres gueltig. Gibt (True, None) oder
        (False, Fehlermeldung) zurueck."""
        source_type = source_cfg.get("type", "bambu")
        target_type = target_cfg.get("type", "bambu")
        if source_type != target_type:
            return False, "Ein Druckauftrag kann nur einem Drucker desselben Typs zugewiesen werden."
        if source_type == "bambu":
            source_family = source_cfg.get("bambu_family", "x1")
            target_family = target_cfg.get("bambu_family", "x1")
            if source_family != target_family:
                return False, ("Ein Druckauftrag kann bei Bambu Lab nur einem Drucker derselben "
                               "Druckerfamilie zugewiesen werden (z.B. nur A1 untereinander, "
                               "nur X1 untereinander).")
        return True, None

    def add_history_entry_to_queue(self, printer_id, job_id, target_printer_id=None):
        """Legt einen VORHANDENEN Verlaufseintrag in eine Warteschlange -
        standardmaessig die EIGENE des Druckers ("In Warteschlange legen"),
        oder per target_printer_id die eines ANDEREN Druckers im Dashboard
        ("Zuweisen"). Der Verlaufseintrag selbst bleibt in jedem Fall
        unangetastet bestehen (stored_path wird nur KOPIERT)."""
        target_printer_id = target_printer_id or printer_id
        target_cfg = self.get_printer_cfg(target_printer_id)
        if not target_cfg:
            return False, "Ziel-Drucker nicht gefunden.", None
        if target_printer_id != printer_id:
            source_cfg = self.get_printer_cfg(printer_id)
            if not source_cfg:
                return False, "Quell-Drucker nicht gefunden.", None
            ok, err = self._validate_assign_target(source_cfg, target_cfg)
            if not ok:
                return False, err, None
        stored_path, filename = self.history.get_job_file_path(printer_id, job_id)
        if not stored_path:
            return False, "Dieser Verlaufseintrag ist nicht mehr vorhanden.", None
        entry = self.queue.add_entry(self._qk(target_printer_id), stored_path, filename,
                                      history_ref={"printer_id": printer_id, "job_id": job_id})
        if not entry:
            return False, "Auftrag konnte nicht in die Warteschlange gelegt werden.", None
        return True, None, entry

    def move_queue_entry(self, printer_id, job_id, target_printer_id):
        """Weist einen Warteschlangen-Eintrag einem ANDEREN Drucker im
        Dashboard zu: kopiert ihn (samt ggf. vorhandenem history_ref) in
        dessen Warteschlange und entfernt ihn danach aus der urspruenglichen
        - er wird also VERSCHOBEN, nicht dupliziert."""
        if self.global_queue_active():
            return False, "Bei aktiver globaler Warteschlange ist kein Verschieben zwischen Druckern noetig - jeder freie Drucker nimmt den naechsten Auftrag.", None
        if not target_printer_id or target_printer_id == printer_id:
            return False, "Ziel-Drucker muss sich vom aktuellen Drucker unterscheiden.", None
        target_cfg = self.get_printer_cfg(target_printer_id)
        if not target_cfg:
            return False, "Ziel-Drucker nicht gefunden.", None
        source_cfg = self.get_printer_cfg(printer_id)
        if not source_cfg:
            return False, "Quell-Drucker nicht gefunden.", None
        ok, err = self._validate_assign_target(source_cfg, target_cfg)
        if not ok:
            return False, err, None
        src_entry = self.queue.get_entry(printer_id, job_id)
        stored_path, filename = self.queue.get_job_file_path(printer_id, job_id)
        if not stored_path:
            return False, "Dieser Warteschlangen-Eintrag ist nicht mehr vorhanden.", None
        history_ref = (src_entry or {}).get("history_ref")
        new_entry = self.queue.add_entry(target_printer_id, stored_path, filename, history_ref=history_ref)
        if not new_entry:
            return False, "Auftrag konnte nicht dem Ziel-Drucker zugewiesen werden.", None
        self.queue.delete_entry(printer_id, job_id)
        return True, None, new_entry

    def start_next_queued_print(self, printer_id):
        """'Druckraum leer' - startet den AELTESTEN (=naechsten) Auftrag
        der Warteschlange dieses Druckers, ueber denselben Ablauf wie
        reprint_from_history() (AMS-Dialog bei Bambu, sofortiger Druck bei
        Ultimaker). Der Warteschlangen-Eintrag wird erst NACH bestaetigtem
        Erfolg entfernt (siehe _record_history_after_send()), nicht schon
        hier - ein Abbruch im AMS-Dialog oder ein Sendefehler verliert den
        Auftrag also nicht aus der Warteschlange.

        Prueft sicherheitshalber ERNEUT is_ready_for_next_print() -
        verhindert, dass ein versehentlicher zweiter Klick waehrend eines
        noch laufenden Drucks (oder, bei Bambu, waehrend eines
        Uebergangszustands wie "PREPARE"/"SLICING") einen weiteren
        Auftrag ueber dieselbe Verbindung lostreten will (v2.0.1: bei
        Bambu Lab strenger als reines "nicht beschaeftigt" - siehe
        is_ready_for_next_print())."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        if not self.is_ready_for_next_print(printer_id):
            if p.get("type", "bambu") == "bambu":
                return False, ("Dieser Bambu-Lab-Drucker ist noch nicht fertig (Status muss FINISH, "
                                "IDLE oder FAILED sein) - die Warteschlange kann erst fortgesetzt "
                                "werden, wenn der aktuelle Druck abgeschlossen oder abgebrochen "
                                "ist."), None
            return False, ("Dieser Drucker druckt (oder pausiert) noch - die Warteschlange kann "
                            "erst fortgesetzt werden, wenn der aktuelle Druck abgeschlossen ist."), None
        qk = self._qk(printer_id)  # v2.16.0: eigene oder globale Warteschlange
        entries = self.queue.list_entries(qk)
        if not entries:
            return False, "Die Warteschlange dieses Druckers ist leer.", None
        next_entry = entries[0]
        job_id = next_entry["job_id"]
        stored_path, filename = self.queue.get_job_file_path(qk, job_id)
        if not stored_path:
            self.queue.delete_entry(qk, job_id)
            return False, "Datei zu diesem Warteschlangen-Eintrag fehlt - Eintrag wurde entfernt.", None

        try:
            tmp_path = self._copy_to_temp_job_dir(stored_path, filename)
        except Exception as e:
            return False, f"Datei konnte nicht aus der Warteschlange kopiert werden: {e}", None

        queue_ref = {"printer_id": qk, "job_id": job_id}  # qk: Warteschluessel (Drucker-ID oder global)
        history_ref = next_entry.get("history_ref")

        if p.get("type") == "ultimaker":
            ok, err, new_job_id = self.send_ultimaker_print_now(printer_id, tmp_path, filename,
                                                                  history_ref=history_ref, queue_ref=queue_ref)
            if not ok:
                self._cleanup_job_file({"local_path": tmp_path})
                return False, err, None
            return True, None, {"mode": "ultimaker", "job_id": new_job_id}

        ok, err, new_job_id, preview = self.prepare_print_job(printer_id, tmp_path, filename,
                                                                history_ref=history_ref, queue_ref=queue_ref)
        if not ok:
            self._cleanup_job_file({"local_path": tmp_path})
            return False, err, None
        return True, None, {
            "mode": "bambu",
            "job_id": new_job_id,
            "filename": filename,
            "filaments": preview["filaments"],
            "ams_trays": preview["ams_trays"],
            "multi_nozzle": bool(preview.get("multi_nozzle", False)),
            "total_filaments": preview.get("total_filaments", len(preview["filaments"])),
        }


# ----------------------------------------------------------------------
# v2.15.0: Log-Ringpuffer fuer die Anzeige unten in den Einstellungen
# ----------------------------------------------------------------------
# Alle print()-Ausgaben und stderr (inkl. Flask/werkzeug-Zugriffslog und
# Tracebacks) werden zusaetzlich (nicht stattdessen) in einem Ringpuffer
# mitgeschnitten; die Konsolenausgabe bleibt unveraendert. Muss VOR dem
# Anlegen von DashboardApp() installiert werden, damit Startmeldungen
# erscheinen. Der Puffer lebt nur im Speicher (kein Log-File).
import collections


_ACCESS_LOG_RE = re.compile(r'"(?:GET|POST|PUT|DELETE|HEAD|OPTIONS|PATCH) \S+ HTTP/[\d.]+" \d{3}')


class _LogBuffer:
    def __init__(self, maxlen=2000):
        self._lines = collections.deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._seq = 0

    def add(self, text):
        ts = datetime.now().strftime("%H:%M:%S")
        with self._lock:
            for ln in str(text).splitlines():
                if ln.strip() == "":
                    continue
                # werkzeug-Zugriffszeilen ("... "GET /api/... HTTP/1.1" 200 -")
                # kommen alle paar Sekunden vom Status-Poll und wuerden die
                # wichtigen Zeilen binnen Minuten aus dem Puffer druecken.
                if _ACCESS_LOG_RE.search(ln):
                    continue
                self._seq += 1
                self._lines.append((self._seq, ts, ln))

    def since(self, seq):
        with self._lock:
            return [{"n": n, "t": t, "text": x} for (n, t, x) in self._lines if n > seq], self._seq

    def clear(self):
        with self._lock:
            self._lines.clear()


LOG_BUFFER = _LogBuffer()


class _TeeStream:
    """Schreibt weiter in den Original-Stream (kann bei Fenster-EXE None
    sein) und zusaetzlich zeilenweise in LOG_BUFFER."""
    def __init__(self, orig):
        self._orig = orig
        self._part = ""

    def write(self, data):
        try:
            if self._orig is not None:
                self._orig.write(data)
        except Exception:
            pass
        try:
            self._part += data if isinstance(data, str) else data.decode("utf-8", "replace")
            if "\n" in self._part:
                done, self._part = self._part.rsplit("\n", 1)
                LOG_BUFFER.add(done)
        except Exception:
            pass
        return len(data)

    def flush(self):
        try:
            if self._orig is not None:
                self._orig.flush()
        except Exception:
            pass

    def __getattr__(self, name):
        return getattr(self._orig, name)


if not isinstance(sys.stdout, _TeeStream):
    sys.stdout = _TeeStream(sys.stdout)
    sys.stderr = _TeeStream(sys.stderr)


dash = DashboardApp()
app = Flask(__name__)


# ----------------------------------------------------------------------
# REST-API
# ----------------------------------------------------------------------
@app.route("/api/printers", methods=["GET"])
def api_list_printers():
    return jsonify(dash.all_status())


@app.route("/api/printers", methods=["POST"])
def api_add_printer():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    ip = (data.get("ip") or "").strip()
    ptype = (data.get("type") or "bambu").strip().lower()

    if ptype not in KNOWN_TYPES:
        return jsonify({"error": "Unbekannter Druckertyp."}), 400
    if not name or not ip:
        return jsonify({"error": "Name und IP sind Pflichtfelder."}), 400
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        return jsonify({"error": "Ungueltige IP-Adresse."}), 400

    if ptype in FORMLABS_TYPES:
        printer = dash.add_printer(name, ip, ptype=ptype)

    elif ptype == "octoprint":
        api_key = (data.get("api_key") or "").strip()
        if not api_key:
            return jsonify({"error": "Fuer OctoPrint ist der API-Key ein Pflichtfeld."}), 400
        try:
            port = int(data.get("port") or 80)
        except ValueError:
            return jsonify({"error": "Ungueltiger Port."}), 400
        https = bool(data.get("https"))
        webcam_url = (data.get("webcam_url") or "").strip()
        printer = dash.add_printer(name, ip, ptype="octoprint", api_key=api_key,
                                    port=port, https=https, webcam_url=webcam_url)

    elif ptype in CREALITY_TYPES:
        # Moonraker erlaubt vertrauenswuerdige LAN-IPs standardmaessig ohne
        # API-Key (siehe [authorization] trusted_clients in moonraker.conf)
        # - der Key ist hier deshalb optional, anders als bei OctoPrint.
        api_key = (data.get("api_key") or "").strip()
        try:
            port = int(data.get("port") or 7125)
        except ValueError:
            return jsonify({"error": "Ungueltiger Port."}), 400
        webcam_url = (data.get("webcam_url") or "").strip()
        printer = dash.add_printer(name, ip, ptype=ptype, api_key=api_key,
                                    port=port, webcam_url=webcam_url)

    elif ptype == "ultimaker":
        # Die Ultimaker-API benoetigt fuer reine Status-Abfragen (die
        # dieses Dashboard ausschliesslich macht) keinerlei Login/Key.
        try:
            port = int(data.get("port") or 80)
        except ValueError:
            return jsonify({"error": "Ungueltiger Port."}), 400
        webcam_url = (data.get("webcam_url") or "").strip()
        printer = dash.add_printer(name, ip, ptype="ultimaker", port=port, webcam_url=webcam_url)

    else:
        access_code = (data.get("access_code") or "").strip()
        serial = (data.get("serial") or "").strip()
        if not access_code or not serial:
            return jsonify({"error": "Fuer Bambu Lab Drucker sind Access Code und Seriennummer Pflichtfelder."}), 400
        # WICHTIG (v1.6.1): Druckerfamilie bestimmt, welches FTPS-
        # Verbindungsprofil beim allerersten Upload-Versuch benutzt
        # wird (siehe PrinterConnection._ftps_upload() und
        # FTPS_PROFILES) - vermeidet unnoetige Fehlversuche, wenn das
        # Druckermodell bereits bekannt ist. "x1" bleibt der Standard
        # (Ruestet auch bestehende Konfigurationen ohne dieses Feld ab -
        # siehe load_config()), da die X1-Serie zuerst zuverlaessig
        # geloest wurde und mehr Nutzer betreffen duerfte.
        # WICHTIG (v1.6.7/v1.6.8): "h2" (H2S/H2D/H2D Pro/H2C), "p1"
        # (P1P/P1S), "p2" (P2S) und "x2" (X2D) als weitere Familien
        # ergaenzt - gueltige Werte ergeben sich direkt aus
        # BAMBU_FAMILY_TO_FTPS_PROFILE (siehe dortiger Kommentar fuer
        # die Begruendung, warum sie vorerst alle das X1-Profil nutzen -
        # das ist jeweils eine begruendete, aber unbestaetigte Annahme).
        # Sollte sich das fuer eine Familie als falsch herausstellen,
        # ist die einzige noetige Aenderung ein neuer Eintrag in
        # BAMBU_FAMILY_TO_FTPS_PROFILE (und ggf. ein eigenes Profil in
        # FTPS_PROFILES, falls X1 nicht passt).
        bambu_family = (data.get("bambu_family") or "x1").strip().lower()
        if bambu_family not in BAMBU_FAMILY_TO_FTPS_PROFILE:
            bambu_family = "x1"
        printer = dash.add_printer(name, ip, ptype="bambu", access_code=access_code,
                                    serial=serial, bambu_family=bambu_family)

    return jsonify(printer), 201


@app.route("/api/printers/<printer_id>", methods=["PUT"])
def api_update_printer(printer_id):
    """v2.16.0: bestehenden Drucker bearbeiten (Einstellungen)."""
    data = request.get_json(force=True) or {}
    ok, err, cfg = dash.update_printer(printer_id, data)
    if not ok:
        return jsonify({"error": err}), (404 if err == "Drucker nicht gefunden." else 400)
    return jsonify({"ok": True})


@app.route("/api/printers/<printer_id>/config", methods=["GET"])
def api_printer_config(printer_id):
    """v2.16.0: Felder fuers Bearbeiten-Formular (ohne Geheimnisse)."""
    d = dash.get_printer_edit_fields(printer_id)
    if d is None:
        return jsonify({"error": "Drucker nicht gefunden."}), 404
    return jsonify(d)


@app.route("/api/global_queue", methods=["GET"])
def api_global_queue_get():
    ok, reason = dash.global_queue_eligibility()
    return jsonify({"enabled": dash.global_queue_active(), "eligible": ok, "reason": reason})


@app.route("/api/global_queue", methods=["POST"])
def api_global_queue_set():
    data = request.get_json(force=True) or {}
    ok, err = dash.set_global_queue(bool(data.get("enabled")))
    if not ok:
        return jsonify({"error": err}), 400
    el, reason = dash.global_queue_eligibility()
    return jsonify({"ok": True, "enabled": dash.global_queue_active(), "eligible": el, "reason": reason})


@app.route("/api/printers/<printer_id>", methods=["DELETE"])
def api_delete_printer(printer_id):
    dash.remove_printer(printer_id)
    return jsonify({"ok": True})


@app.route("/api/printers/reorder", methods=["POST"])
def api_reorder_printers():
    """Setzt eine vollstaendig neue Anzeige-Reihenfolge ueber ALLE Drucker
    (unabhaengig von deren Raum-Zuordnung), Body {"order": [printer_id, ...]}
    - siehe DashboardApp.reorder_printers() fuer die Validierung."""
    data = request.get_json(force=True) or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "order (Liste von Drucker-IDs) fehlt."}), 400
    if not dash.reorder_printers(order):
        return jsonify({"error": "Reihenfolge passt nicht zu den aktuell angelegten Druckern."}), 409
    return jsonify({"ok": True})


@app.route("/api/printers/<printer_id>/group", methods=["POST"])
def api_assign_printer_group(printer_id):
    """Weist einen Drucker einem Raum/einer Gruppe zu (oder entfernt die
    Zuordnung), Body {"group_id": "<id>"} bzw. {"group_id": null}."""
    data = request.get_json(force=True) or {}
    group_id = data.get("group_id")
    if group_id is not None and not isinstance(group_id, str):
        return jsonify({"error": "group_id muss eine Zeichenkette oder null sein."}), 400
    if not dash.assign_printer_group(printer_id, group_id):
        return jsonify({"error": "Drucker oder Raum nicht gefunden."}), 404
    return jsonify({"ok": True})


# ----------------------------------------------------------------------
# v2.3.0: Raeume/Gruppen - siehe DashboardApp-Methoden fuer Details.
# ----------------------------------------------------------------------
@app.route("/api/groups", methods=["GET"])
def api_list_groups():
    return jsonify(dash.get_groups())


@app.route("/api/groups", methods=["POST"])
def api_add_group():
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name ist ein Pflichtfeld."}), 400
    return jsonify(dash.add_group(name)), 201


@app.route("/api/groups/<group_id>", methods=["PUT"])
def api_rename_group(group_id):
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name ist ein Pflichtfeld."}), 400
    if not dash.rename_group(group_id, name):
        return jsonify({"error": "Raum nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/groups/<group_id>", methods=["DELETE"])
def api_delete_group(group_id):
    if not dash.remove_group(group_id):
        return jsonify({"error": "Raum nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/groups/reorder", methods=["POST"])
def api_reorder_groups():
    data = request.get_json(force=True) or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "order (Liste von Raum-IDs) fehlt."}), 400
    if not dash.reorder_groups(order):
        return jsonify({"error": "Reihenfolge passt nicht zu den aktuell angelegten Raeumen."}), 409
    return jsonify({"ok": True})


# ----------------------------------------------------------------------
# v2.3.0: frei konfigurierbare, vom Drucker unabhaengige RTSP(S)-Kameras -
# siehe DashboardApp-Methoden sowie generic_rtsp_mjpeg_generator().
# ----------------------------------------------------------------------
@app.route("/api/rtsp-cameras", methods=["GET"])
def api_list_rtsp_cameras():
    return jsonify(dash.get_rtsp_cameras())


@app.route("/api/rtsp-cameras", methods=["POST"])
def api_add_rtsp_camera():
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    url = (data.get("url") or "").strip()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    group_id = data.get("group_id")
    if not name or not url:
        return jsonify({"error": "Name und RTSP(S)-URL sind Pflichtfelder."}), 400
    if not (url.lower().startswith("rtsp://") or url.lower().startswith("rtsps://")):
        return jsonify({"error": "Die URL muss mit rtsp:// oder rtsps:// beginnen."}), 400
    if group_id is not None and not isinstance(group_id, str):
        return jsonify({"error": "group_id muss eine Zeichenkette oder null sein."}), 400
    if group_id is not None and not any(g["id"] == group_id for g in dash.cfg.get("groups", [])):
        return jsonify({"error": "Raum nicht gefunden."}), 404
    cam = dash.add_rtsp_camera(name, url, username=username, password=password, group_id=group_id)
    return jsonify(cam), 201


@app.route("/api/rtsp-cameras/<camera_id>", methods=["PUT"])
def api_update_rtsp_camera(camera_id):
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    url = (data.get("url") or "").strip()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not name or not url:
        return jsonify({"error": "Name und RTSP(S)-URL sind Pflichtfelder."}), 400
    if not (url.lower().startswith("rtsp://") or url.lower().startswith("rtsps://")):
        return jsonify({"error": "Die URL muss mit rtsp:// oder rtsps:// beginnen."}), 400
    if not dash.update_rtsp_camera(camera_id, name, url, username=username, password=password):
        return jsonify({"error": "Kamera nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/rtsp-cameras/<camera_id>", methods=["DELETE"])
def api_delete_rtsp_camera(camera_id):
    if not dash.remove_rtsp_camera(camera_id):
        return jsonify({"error": "Kamera nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/rtsp-cameras/<camera_id>/group", methods=["POST"])
def api_assign_rtsp_camera_group(camera_id):
    """Weist eine externe RTSP-Kamera einem Raum zu (oder entfernt die
    Zuordnung), Body {"group_id": "<id>"} bzw. {"group_id": null} - siehe
    api_assign_printer_group() fuer dasselbe Muster bei Druckern."""
    data = request.get_json(force=True) or {}
    group_id = data.get("group_id")
    if group_id is not None and not isinstance(group_id, str):
        return jsonify({"error": "group_id muss eine Zeichenkette oder null sein."}), 400
    if not dash.assign_rtsp_camera_group(camera_id, group_id):
        return jsonify({"error": "Kamera oder Raum nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/camera/rtsp/<camera_id>")
def rtsp_camera_stream(camera_id):
    cam = dash.get_rtsp_camera(camera_id)
    if not cam:
        return "Kamera nicht gefunden", 404
    ffmpeg_path = _find_ffmpeg_binary()
    if not ffmpeg_path:
        return ("FFmpeg wurde nicht gefunden (weder neben dem Programm noch "
                "ueber PATH). Externe RTSP-Kameras brauchen FFmpeg - siehe README."), 500
    try:
        # v2.4.0: Benutzername/Passwort (getrennt gespeichert, siehe
        # add_rtsp_camera()) erst hier, unmittelbar vor dem FFmpeg-Aufruf,
        # in die URL eingebaut - build_rtsp_url_with_auth() dort fuer die
        # Begruendung (Sonderzeichen im Passwort).
        url = build_rtsp_url_with_auth(cam["url"], cam.get("username", ""), cam.get("password", ""))
        gen = generic_rtsp_mjpeg_generator(url, ffmpeg_path, cam["name"])
        return Response(gen, mimetype="multipart/x-mixed-replace; boundary=frame")
    except Exception as e:
        return f"Kamera nicht erreichbar: {e}", 502


# ----------------------------------------------------------------------
# v2.19.0: Material-Reiter - Offline-Materialdatenbank (Bambu Lab) und
# eigener Materialbestand.
# Quellen/Lizenzen: Eigenschaften = Bambu Lab Technical Data Sheets bzw.
# Filament Guide (Typwerte an Probekoerpern, keine Garantie; None = nicht
# verifiziert); Farbwerte (hex) = SpoolmanDB (MIT); Filament-/Varianten-
# codes = queengooborg/Bambu-Lab-RFID-Library (GPL-3.0, nur Fakten wie
# Namen/Nummern uebernommen). Die Vorschaubilder sind generierte
# Spulen-Illustrationen (keine Produktfotos), siehe matSpoolSvg().
# ----------------------------------------------------------------------
MATERIAL_DB = json.loads('''{"lines":[{"id":"PLA Basic","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"tm":160,"tg":60,"dens":1.24,"ts":39,"el":12.2,"hdt":57,"fs":76,"em":2750,"imp":26.6},"tags":[],"colors":[{"name":"Orange","code":"10300","variant":"A00-A0/A00-A00/A00-A1","hex":["FF6A13"],"dir":null},{"name":"Pumpkin Orange","code":"10301","variant":"A00-A1","hex":["FF9016"],"dir":null},{"name":"Blue Gray","code":"10602","variant":"A00-B01/A00-B1","hex":["5B6579"],"dir":null},{"name":"Cobalt Blue","code":"10604","variant":"A00-B3","hex":["0056B8"],"dir":null},{"name":"Turquoise","code":"10605","variant":"A00-B5","hex":["00B1B7"],"dir":null},{"name":"Cyan","code":"10603","variant":"A00-B08/A00-B8","hex":["0086D6"],"dir":null},{"name":"Blue","code":"10601","variant":"A00-B09/A00-B9","hex":["0A2989"],"dir":null},{"name":"Gray","code":"10103","variant":"A00-D0/A00-D00","hex":["8E9089"],"dir":null},{"name":"Silver","code":"10102","variant":"A00-D01/A00-D1","hex":["A6A9AA"],"dir":null},{"name":"Light Gray","code":"10104","variant":"A00-D02/A00-D2","hex":["D1D3D5"],"dir":null},{"name":"Dark Gray","code":"10105","variant":"A00-D03/A00-D3","hex":["545454"],"dir":null},{"name":"Mistletoe Green","code":"10502","variant":"A00-G02/A00-G2","hex":["3F8E43"],"dir":null},{"name":"Bright Green","code":"10503","variant":"A00-G3","hex":["BECF00"],"dir":null},{"name":"Bambu Green","code":"10501","variant":"A00-G06/A00-G1/A00-G6","hex":["00AE42"],"dir":null},{"name":"Black","code":"10101","variant":"A00-K0/A00-K00","hex":["000000"],"dir":null},{"name":"Brown","code":"10800","variant":"A00-N0","hex":["9D432C"],"dir":null},{"name":"Cocoa Brown","code":"10802","variant":"A00-N1","hex":["6F5034"],"dir":null},{"name":"Beige","code":"10201","variant":"A00-P0/A00-P00","hex":["F7E6DE"],"dir":null},{"name":"Pink","code":"10203","variant":"A00-A0/A00-P01/A00-P1","hex":["F55A74"],"dir":null},{"name":"Indigo Purple","code":"10701","variant":"A00-P2","hex":["482960"],"dir":null},{"name":"Purple","code":"10700","variant":"A00-P05/A00-P5","hex":["5E43B7"],"dir":null},{"name":"Magenta","code":"10202","variant":"A00-P06/A00-P6","hex":["EC008C"],"dir":null},{"name":"Red","code":"10200","variant":"A00-R0/A00-R00","hex":["C12E1F"],"dir":null},{"name":"Maroon Red","code":"10205","variant":"A00-R2","hex":["9D2235"],"dir":null},{"name":"Hot Pink","code":"10204","variant":"A00-R3","hex":["F5547C"],"dir":null},{"name":"Jade White","code":"10100","variant":"A00-W01/A00-W1","hex":["FFFFFF"],"dir":null},{"name":"Yellow","code":"10400","variant":"A00-Y0/A00-Y00","hex":["F4EE2A"],"dir":null},{"name":"Sunflower Yellow","code":"10402","variant":"A00-Y2","hex":["FEC600"],"dir":null},{"name":"Bronze","code":"10801","variant":"A00-Y03/A00-Y3","hex":["847D48"],"dir":null},{"name":"Gold","code":"10401","variant":"A00-Y04/A00-Y4","hex":["E4BD68"],"dir":null},{"name":"Green","code":"10500","variant":"A00-G0","hex":["BECF00"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Lite","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1},"tags":[],"colors":[{"name":"Black","code":"16100","variant":"A18-K0","hex":["000000"],"dir":null},{"name":"Yellow","code":"16400","variant":"A18-Y0","hex":["EFE255"],"dir":null},{"name":"White","code":"16103","variant":"A18-W0","hex":["FFFFFF"],"dir":null},{"name":"Cyan","code":"16600","variant":"A18-B0","hex":["4DAFDA"],"dir":null},{"name":"Red","code":"16200","variant":"A18-R0","hex":["C6001A"],"dir":null},{"name":"Gray","code":"16101","variant":"A18-D0","hex":["999D9D"],"dir":null},{"name":"Blue","code":"16601","variant":"A18-B1","hex":["004EA8"],"dir":null},{"name":"Sunflower Yellow","code":"16401","variant":"A18-Y1","hex":["EFE255"],"dir":null},{"name":"Green","code":"16501","variant":"A18-G1","hex":[],"dir":null},{"name":"Orange","code":"16301","variant":"A18-A1","hex":[],"dir":null},{"name":"Matte Beige","code":"16700","variant":"A18-P0","hex":[],"dir":null},{"name":"Cocoa Brown","code":"16800","variant":"?","hex":[],"dir":null},{"name":"Dark Gray","code":"16102","variant":"?","hex":["999D9D"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Matte","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"ts":32,"el":32.8,"em":2360,"fs":53},"tags":["matte"],"colors":[{"name":"Mandarin Orange","code":"11300","variant":"A01-A2","hex":["F99963"],"dir":null},{"name":"Sky Blue","code":"11603","variant":"A01-B0","hex":["56B7E6"],"dir":null},{"name":"Marine Blue","code":"11600","variant":"A01-B3","hex":["0078BF"],"dir":null},{"name":"Ice Blue","code":"11601","variant":"A01-B4","hex":["A3D8E1"],"dir":null},{"name":"Dark Blue","code":"11602","variant":"A01-B6","hex":["042F56"],"dir":null},{"name":"Nardo Gray","code":"11104","variant":"A01-D0","hex":["757575"],"dir":null},{"name":"Ash Gray","code":"11102","variant":"A01-D03/A01-D3","hex":["9B9EA0"],"dir":null},{"name":"Apple Green","code":"11502","variant":"A01-G0","hex":["C2E189"],"dir":null},{"name":"Grass Green","code":"11500","variant":"A01-G1","hex":["61C680"],"dir":null},{"name":"Dark Green","code":"11501","variant":"A01-G7","hex":["68724D"],"dir":null},{"name":"Charcoal","code":"11101","variant":"A01-K01/A01-K1","hex":["000000"],"dir":null},{"name":"Dark Chocolate","code":"11802","variant":"A01-N0","hex":["4D3324"],"dir":null},{"name":"Latte Brown","code":"11800","variant":"A01-N1","hex":["D3B7A7"],"dir":null},{"name":"Dark Brown","code":"11801","variant":"A01-N2","hex":["7D6556"],"dir":null},{"name":"Caramel","code":"11803","variant":"A01-N3","hex":["AE835B"],"dir":null},{"name":"Sakura Pink","code":"11201","variant":"A01-P03/A01-P3","hex":["E8AFCF"],"dir":null},{"name":"Lilac Purple","code":"11700","variant":"A01-P4","hex":["AE96D4"],"dir":null},{"name":"Scarlet Red","code":"11200","variant":"A01-R1","hex":["DE4343"],"dir":null},{"name":"Terracotta","code":"11203","variant":"A01-R2","hex":["B15533"],"dir":null},{"name":"Plum","code":"11204","variant":"A01-R3","hex":["950051"],"dir":null},{"name":"Dark Red","code":"11202","variant":"A01-R4","hex":["BB3D43"],"dir":null},{"name":"Ivory White","code":"11100","variant":"A01-W02/A01-W2","hex":["FFFFFF"],"dir":null},{"name":"Bone White","code":"11103","variant":"A01-W3","hex":["CBC6B8"],"dir":null},{"name":"Lemon Yellow","code":"11400","variant":"A01-A2/A01-Y2","hex":["F7D959"],"dir":null},{"name":"Desert Tan","code":"11401","variant":"A01-Y3","hex":["E8DBB7"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Basic Gradient","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"tm":160,"tg":60,"dens":1.24},"tags":["multicolor"],"colors":[{"name":"Arctic Whisper","code":"10900","variant":"A00-M0","hex":["9CDBD9","FFFFFF"],"dir":"longitudinal"},{"name":"Solar Breeze","code":"10901","variant":"A00-M1","hex":["E94B3C","FFFFFF"],"dir":"longitudinal"},{"name":"Ocean to Meadow","code":"10902","variant":"A00-M2","hex":["307FE2","54FF9B"],"dir":"longitudinal"},{"name":"Pink Citrus","code":"10903","variant":"A00-M3","hex":["F78F77","E4505A"],"dir":"longitudinal"},{"name":"Mint Lime","code":"10904","variant":"A00-M4","hex":["B6FF43","4EC939"],"dir":"longitudinal"},{"name":"Blueberry Bubblegum","code":"10905","variant":"A00-M5","hex":["6FCAEF","8573DD"],"dir":"longitudinal"},{"name":"Dusk Glare","code":"10906","variant":"A00-M6","hex":["ED9558","CE4406"],"dir":"longitudinal"},{"name":"Cotton Candy Cloud","code":"10907","variant":"A00-M7","hex":["E7C1D5","8EC9E9"],"dir":"longitudinal"}],"brand":"bambu","diam":1.75},{"id":"PLA Glow","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"ts":32,"el":8.6},"tags":["glow","abrasive"],"colors":[{"name":"Glow Orange","code":"15300","variant":"A12-A0","hex":["FF9D5B"],"dir":null},{"name":"Glow Blue","code":"15600","variant":"A12-B0","hex":["7AC0E9"],"dir":null},{"name":"Glow Green","code":"15500","variant":"A12-G0","hex":["A1FFAC"],"dir":null},{"name":"Glow Pink","code":"15200","variant":"A12-R0","hex":["F17B8F"],"dir":null},{"name":"Glow Yellow","code":"15400","variant":"A12-Y0","hex":["F8FF80"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Marble","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"dens":1.22,"vicat":57,"hdt":56,"ts":42,"el":6.7,"em":2920},"tags":["marble"],"colors":[{"name":"White Marble","code":"13103","variant":"A07-D4","hex":["F7F3F0"],"dir":null},{"name":"Red Granite","code":"13201","variant":"A07-R5","hex":["AD4E38"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Aero","family":"PLA","props":{"noz":[220,260],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"dens":1.21,"tm":153,"tg":55,"el":2.6,"em":1690,"ts":24},"tags":["foaming"],"colors":[{"name":"Gray","code":"14104","variant":"?","hex":[],"dir":null},{"name":"Black","code":"14103","variant":"A11-K0","hex":["000000"],"dir":null},{"name":"White","code":"14102","variant":"A11-W0","hex":["FFFFFF"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Sparkle","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"tm":156,"tg":56,"vicat":57,"ts":33,"el":11.7,"em":2310},"tags":["sparkle"],"colors":[{"name":"Royal Purple Sparkle","code":"13700","variant":"A08-B7","hex":["483D8B"],"dir":null},{"name":"Slate Gray Sparkle","code":"13102","variant":"A08-D5","hex":["8E9089"],"dir":null},{"name":"Alpine Green Sparkle","code":"13501","variant":"A08-G3","hex":["3F5443"],"dir":null},{"name":"Onyx Black Sparkle","code":"13101","variant":"A08-K02/A08-K2","hex":["2D2B28"],"dir":null},{"name":"Crimson Red Sparkle","code":"13200","variant":"A08-R2","hex":["792B36"],"dir":null},{"name":"Classic Gold Sparkle","code":"13402","variant":"A08-Y1","hex":["CEA629"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Metal","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"ts":34,"el":14.7},"tags":["metal"],"colors":[{"name":"Iron Gray Metallic","code":"13100","variant":"A02-D2","hex":["43403D"],"dir":null},{"name":"Iridium Gold Metallic","code":"13400","variant":"A02-Y1","hex":["B39B84"],"dir":null},{"name":"Oxide Green Metallic","code":"13500","variant":"A02-G2","hex":["1D7C6A"],"dir":null},{"name":"Cobalt Blue Metallic","code":"13600","variant":"A02-B2","hex":["39699E"],"dir":null},{"name":"Copper Brown Metallic","code":"13800","variant":"A02-N3","hex":["AA6443"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Translucent","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1},"tags":["translucent"],"colors":[{"name":"Red","code":"13210","variant":"A17-R0","hex":["B50011"],"dir":null},{"name":"Cherry Pink","code":"13211","variant":"A17-R1","hex":["F5B6CD"],"dir":null},{"name":"Orange","code":"13301","variant":"A17-A0","hex":["F74E02"],"dir":null},{"name":"Mellow Yellow","code":"13410","variant":"A17-Y0","hex":["F5DBAB"],"dir":null},{"name":"Light Jade","code":"13510","variant":"A17-G0","hex":["96D8AF"],"dir":null},{"name":"Ice Blue","code":"13610","variant":"A17-B0","hex":["B8CDE9"],"dir":null},{"name":"Blue","code":"13611","variant":"A17-B1","hex":["0047BB"],"dir":null},{"name":"Teal","code":"13612","variant":"A17-B2","hex":["009FA1"],"dir":null},{"name":"Purple","code":"13710","variant":"A17-P0","hex":["8344B0"],"dir":null},{"name":"Lavender","code":"13711","variant":"A17-P1","hex":["B8ACD6"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Silk+","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"ts":27,"el":3.5,"em":2370,"fs":66},"tags":["silk"],"colors":[{"name":"Baby Blue","code":"13603","variant":"A06-B0/A06-B00","hex":["A8C6EE"],"dir":null},{"name":"Blue","code":"13604","variant":"A06-B01/A06-B1","hex":["008BDA"],"dir":null},{"name":"Titan Gray","code":"13108","variant":"A06-D0/A06-D00","hex":["5F6367"],"dir":null},{"name":"Silver","code":"13109","variant":"A06-D00/A06-D01/A06-D1","hex":["C8C8C8"],"dir":null},{"name":"Candy Green","code":"13506","variant":"A06-G0/A06-G00","hex":["018814"],"dir":null},{"name":"Mint","code":"13507","variant":"A06-G01/A06-G1","hex":["96DCB9"],"dir":null},{"name":"Purple","code":"13702","variant":"A06-P0/A06-P00","hex":["8671CB"],"dir":null},{"name":"Candy Red","code":"13205","variant":"A06-R0","hex":["D02727"],"dir":null},{"name":"Rose Gold","code":"13206","variant":"A06-R01/A06-R1","hex":["BA9594"],"dir":null},{"name":"Pink","code":"13207","variant":"A06-R2","hex":["F7ADA6"],"dir":null},{"name":"White","code":"13110","variant":"A06-W0/A06-W00","hex":["FFFFFF"],"dir":null},{"name":"Champagne","code":"13404","variant":"A06-Y0","hex":["F3CFB2"],"dir":null},{"name":"Gold","code":"13405","variant":"A06-Y1","hex":["F4A925"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Silk Multi-Color","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"ts":27,"el":3.5,"em":2370,"fs":66},"tags":["silk","multicolor"],"colors":[{"name":"Gilded Rose","code":"13901","variant":"A00-M1/A05-T1","hex":["FF9425","FCA2BF"],"dir":"coaxial"},{"name":"Midnight Blaze","code":"13902","variant":"A05-T2/A05-T3","hex":["0047BB","7D1B49"],"dir":"coaxial"},{"name":"Neon City","code":"13903","variant":"A05-M4/A05-T3","hex":["0047BB","BB22A3"],"dir":"coaxial"},{"name":"Blue Hawaii","code":"13904","variant":"A05-T4","hex":["60A4E8","4CE4A0"],"dir":"coaxial"},{"name":"Velvet Eclipse (Black-Red)","code":"13905","variant":"A05-T5","hex":["000000","A34342"],"dir":"coaxial"},{"name":"South Beach","code":"13906","variant":"A05-M1","hex":["F772A4","00918B"],"dir":"longitudinal"},{"name":"Aurora Purple","code":"13909","variant":"A05-M4","hex":["7F3696","006EC9"],"dir":"longitudinal"},{"name":"Dawn Radiance","code":"13912","variant":"A05-M8","hex":["EC984C","6CD4BC","A66EB9","D87694"],"dir":"longitudinal"},{"name":"Mystic Magenta","code":"13913","variant":"A05-T7","hex":["720062","3A913F"],"dir":"coaxial"},{"name":"Phantom Blue","code":"13916","variant":"A05-T9","hex":["00629B","000000"],"dir":"coaxial"}],"brand":"bambu","diam":1.75},{"id":"PLA Galaxy","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"ts":26,"el":9.3,"em":2200},"tags":["sparkle"],"colors":[{"name":"Purple","code":"13602","variant":"A15-B0","hex":["594177"],"dir":null},{"name":"Green","code":"13503","variant":"A15-G0","hex":["3B665E"],"dir":null},{"name":"Nebulae","code":"13504","variant":"A15-G01/A15-G1","hex":["424379"],"dir":null},{"name":"Brown","code":"13203","variant":"A15-R0","hex":["684A43"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Wood","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"ts":26,"el":15.3},"tags":["wood"],"colors":[{"name":"Classic Birch","code":"13505","variant":"A16-G0","hex":["918669"],"dir":null},{"name":"Black Walnut","code":"13107","variant":"A16-K0/A16-R0","hex":["4F3F24"],"dir":null},{"name":"Clay Brown","code":"13801","variant":"A16-N0","hex":["995F11"],"dir":null},{"name":"Rosewood","code":"13204","variant":"A16-R0","hex":["4C241C"],"dir":null},{"name":"White Oak","code":"13106","variant":"A16-W0","hex":["D6CCA3"],"dir":null},{"name":"Ochre Yellow","code":"13403","variant":"A16-Y0","hex":["C98935"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA-CF","family":"PLA","props":{"noz":[210,240],"bed":[45,65],"dry":[55,8],"hard":1,"enc":1,"ts":38,"el":8.4,"hdt":55,"fs":89,"em":3950,"imp":23.2,"vicat":69,"dens":1.22,"tm":165,"tg":63},"tags":["cf","abrasive"],"colors":[{"name":"Royal Blue","code":"14601","variant":"A50-B6","hex":["2842AD"],"dir":null},{"name":"Jeans Blue","code":"14600","variant":"A50-B9","hex":["6E88BC"],"dir":null},{"name":"Lava Gray","code":"14101","variant":"A50-D6","hex":["4D5054"],"dir":null},{"name":"Matcha Green","code":"14500","variant":"A50-G7","hex":["5C9748"],"dir":null},{"name":"Black","code":"14100","variant":"A50-K0","hex":["000000"],"dir":null},{"name":"Iris Purple","code":"14700","variant":"A50-P7","hex":["69398E"],"dir":null},{"name":"Burgundy Red","code":"14200","variant":"A50-R4","hex":["951E23"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Tough+","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1,"tm":158,"tg":57,"vicat":58,"hdt":53,"dens":1.26,"el":8.2,"em":2730,"fs":92},"tags":["tough"],"colors":[{"name":"Black","code":"12104","variant":"A10-K0","hex":["000000"],"dir":null},{"name":"Gray","code":"12105","variant":"A10-D0","hex":["AFB1AE"],"dir":null},{"name":"Silver","code":"12106","variant":"A10-D1","hex":["959698"],"dir":null},{"name":"White","code":"12107","variant":"A10-W0","hex":["FFFFFF"],"dir":null},{"name":"Orange","code":"12301","variant":"A10-A0","hex":["DC3A27"],"dir":null},{"name":"Yellow","code":"12401","variant":"A10-Y0","hex":["F4D53F"],"dir":null},{"name":"Cyan","code":"12601","variant":"A10-B0","hex":["009BD8"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Pure","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1},"tags":[],"colors":[{"name":"Pure White","code":"17100","variant":"A19-W00","hex":["FFFFFF"],"dir":null},{"name":"Absolute Black","code":"17101","variant":"A19-K00","hex":["000000"],"dir":null},{"name":"Milky Pink","code":"17200","variant":"A19-P00","hex":["F7CED7"],"dir":null},{"name":"Baby Blue","code":"17600","variant":"A19-B00","hex":["A4DBE8"],"dir":null},{"name":"Apricot","code":"17300","variant":"A19-A00","hex":["FFB673"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PLA Palette","family":"PLA","props":{"noz":[190,230],"bed":[35,65],"dry":[55,8],"hard":0,"enc":1},"tags":[],"colors":[{"name":"Cyan","code":"18600","variant":"A20-B00","hex":["0090DA"],"dir":null},{"name":"Magenta","code":"18200","variant":"A20-R00","hex":["E24585"],"dir":null},{"name":"Yellow","code":"18400","variant":"A20-Y00","hex":["FCE300"],"dir":null},{"name":"Key","code":"18101","variant":"?","hex":["000000"],"dir":null},{"name":"White","code":"18100","variant":"A20-W00","hex":["FFFFFF"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PETG Basic","family":"PETG","props":{"noz":[240,270],"bed":[60,80],"dry":[65,8],"hard":0,"enc":1,"tm":225,"tg":68,"vicat":78,"hdt":69,"ts":48,"em":1670,"fs":65,"imp":52.7},"tags":[],"colors":[{"name":"Black","code":"30105","variant":"G00-K0/G00-K00/G02-K0","hex":["000000"],"dir":null},{"name":"White","code":"30106","variant":"G00-W0/G00-W00","hex":["FFFFFF"],"dir":null},{"name":"Gray","code":"30107","variant":"G00-D0/G00-D00","hex":["7F7E83"],"dir":null},{"name":"Yellow","code":"30402","variant":"G00-Y0","hex":["FCE300"],"dir":null},{"name":"Red","code":"30201","variant":"G00-R0","hex":["D6001C"],"dir":null},{"name":"Reflex Blue","code":"30603","variant":"G00-B00","hex":["001489"],"dir":null},{"name":"Dark Brown","code":"30800","variant":"G00-N00","hex":["4F2C1D"],"dir":null},{"name":"Green","code":"30502","variant":"G00-G00","hex":["009639"],"dir":null},{"name":"Orange","code":"30301","variant":"G00-A00","hex":["FF671F"],"dir":null},{"name":"Pine Green","code":"30503","variant":"G00-G01","hex":["009639"],"dir":null},{"name":"Navy Blue","code":"30604","variant":"G00-B01","hex":["001489"],"dir":null},{"name":"Misty Blue","code":"30108","variant":"G00-D01","hex":["001489"],"dir":null},{"name":"Dark Beige","code":"30403","variant":"G00-Y01","hex":[],"dir":null},{"name":"Lime Green","code":"30404","variant":"G00-G8","hex":["7CD82B"],"dir":null},{"name":"Clear","code":"30103","variant":"G00-C1","hex":[],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PETG HF","family":"PETG","props":{"noz":[240,270],"bed":[60,80],"dry":[65,8],"hard":0,"enc":1,"tm":214,"tg":66,"vicat":70,"dens":1.28,"em":2050,"fs":64,"imp":31.5,"el":8.6},"tags":[],"colors":[{"name":"Orange","code":"33300","variant":"G02-A0","hex":["F75403"],"dir":null},{"name":"Blue","code":"33600","variant":"G02-B0","hex":["002E96"],"dir":null},{"name":"Lake Blue","code":"33601","variant":"G02-B1","hex":["1F79E5"],"dir":null},{"name":"Gray","code":"33101","variant":"G02-D0","hex":["ADB1B2"],"dir":null},{"name":"Dark Gray","code":"33103","variant":"G02-D1","hex":["515151"],"dir":null},{"name":"Green","code":"33500","variant":"G02-G0","hex":["00AE42"],"dir":null},{"name":"Lime Green","code":"33501","variant":"G02-G1","hex":["6EE53C"],"dir":null},{"name":"Forest Green","code":"33502","variant":"G02-G2","hex":["39541A"],"dir":null},{"name":"Black","code":"33102","variant":"G02-K0","hex":["000000"],"dir":null},{"name":"Peanut Brown","code":"33801","variant":"G02-N1","hex":["875718"],"dir":null},{"name":"Red","code":"33200","variant":"G02-R0","hex":["EB3A3A"],"dir":null},{"name":"White","code":"33100","variant":"G02-W0","hex":["FFFFFF"],"dir":null},{"name":"Yellow","code":"33400","variant":"G02-Y0","hex":["FFD00B"],"dir":null},{"name":"Cream","code":"33401","variant":"G02-Y1","hex":["F9DFB9"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PETG Matte","family":"PETG","props":{"noz":[240,270],"bed":[60,80],"dry":[65,8],"hard":0,"enc":1},"tags":["matte"],"colors":[{"name":"Black","code":"35101","variant":"G03-K00","hex":["000000"],"dir":null},{"name":"White","code":"35100","variant":"G03-W00","hex":["FFFFFF"],"dir":null},{"name":"Pink","code":"35700","variant":"G03-P00","hex":["FABBCB"],"dir":null},{"name":"Violet","code":"35702","variant":"G03-P02","hex":["A7A4E0"],"dir":null},{"name":"Baby Blue","code":"35600","variant":"G03-B00","hex":["B9D9EB"],"dir":null},{"name":"Avocado Green","code":"35501","variant":"G03-G01","hex":["BCE194"],"dir":null},{"name":"Lime","code":"35500","variant":"?","hex":["C0DF16"],"dir":null},{"name":"Gray","code":"35102","variant":"G03-D00","hex":["7F7E83"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PETG Translucent","family":"PETG","props":{"noz":[240,270],"bed":[60,80],"dry":[65,8],"hard":0,"enc":1,"ts":33,"el":8.2},"tags":["translucent"],"colors":[{"name":"Translucent Orange","code":"32300","variant":"G01-A0/G02-A0","hex":["FF911A"],"dir":null},{"name":"Translucent Light Blue","code":"32600","variant":"G01-B0","hex":["61B0FF"],"dir":null},{"name":"Clear","code":"32101","variant":"G01-C0","hex":["FFFFFF"],"dir":null},{"name":"Translucent Gray","code":"32100","variant":"G01-D0","hex":["8E8E8E"],"dir":null},{"name":"Translucent Olive","code":"32500","variant":"G01-G0","hex":["748C45"],"dir":null},{"name":"Translucent Teal","code":"32501","variant":"G01-G1","hex":["77EDD7"],"dir":null},{"name":"Translucent Brown","code":"32800","variant":"G01-N0","hex":["C9A381"],"dir":null},{"name":"Translucent Purple","code":"32700","variant":"G01-P0","hex":["D6ABFF"],"dir":null},{"name":"Translucent Pink","code":"32200","variant":"G01-P1","hex":["F9C1BD"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PETG-CF","family":"PETG","props":{"noz":[240,270],"bed":[60,80],"dry":[65,8],"hard":1,"enc":1,"dens":1.25,"tm":225,"tg":68,"ts":59,"el":10.4,"hdt":74,"fs":70,"em":2910,"imp":41.2},"tags":["cf","abrasive"],"colors":[{"name":"Indigo Blue","code":"31600","variant":"G50-B6","hex":["324585"],"dir":null},{"name":"Titan Gray","code":"31101","variant":"G50-D6","hex":["565656"],"dir":null},{"name":"Malachite Green","code":"31500","variant":"G50-G7","hex":["16B08E"],"dir":null},{"name":"Black","code":"31100","variant":"G50-K0","hex":["000000"],"dir":null},{"name":"Violet Purple","code":"31700","variant":"G50-P7","hex":["583061"],"dir":null},{"name":"Brick Red","code":"31200","variant":"G50-R4","hex":["9F332A"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"ABS","family":"ABS","props":{"noz":[240,280],"bed":[90,100],"dry":[80,8],"hard":0,"enc":2,"hdt":87,"fs":62,"em":1880,"imp":39.3,"ts":41,"el":10.5},"tags":["solvent"],"colors":[{"name":"Orange","code":"40300","variant":"B00-A0","hex":["FF6A13"],"dir":null},{"name":"Blue","code":"40600","variant":"B00-B0","hex":["0A2CA5"],"dir":null},{"name":"Azure","code":"40601","variant":"B00-B4","hex":["489FDF"],"dir":null},{"name":"Navy Blue","code":"40602","variant":"B00-B6","hex":["0C2340"],"dir":null},{"name":"Mint","code":"40501","variant":"?","hex":["7AE1BF"],"dir":null},{"name":"Silver","code":"40102","variant":"B00-D1","hex":["87909A"],"dir":null},{"name":"Bambu Green","code":"40500","variant":"B00-G6","hex":["00AE42"],"dir":null},{"name":"Olive","code":"40502","variant":"B00-G7","hex":["789D4A"],"dir":null},{"name":"Black","code":"40101","variant":"B00-K0","hex":["000000"],"dir":null},{"name":"Lavender","code":"40701","variant":"B00-P4","hex":["7248BD"],"dir":null},{"name":"Purple","code":"40700","variant":"?","hex":["AF1685"],"dir":null},{"name":"Red","code":"40200","variant":"B00-R0","hex":["D32941"],"dir":null},{"name":"White","code":"40100","variant":"B00-W0/B00-W00","hex":["FFFFFF"],"dir":null},{"name":"Yellow","code":"40400","variant":"B00-Y0","hex":["FCE900"],"dir":null},{"name":"Tangerine Yellow","code":"40402","variant":"B00-Y1","hex":["FFC72C"],"dir":null},{"name":"Beige","code":"40401","variant":"?","hex":["DFD1A7"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"ABS-GF","family":"ABS","props":{"noz":[240,280],"bed":[90,100],"dry":[80,8],"hard":1,"enc":2,"ts":36,"el":6.3,"em":2860,"fs":68,"imp":14.5,"hdt":99},"tags":["gf","abrasive"],"colors":[{"name":"Orange","code":"41300","variant":"B50-A0","hex":["F48438"],"dir":null},{"name":"Blue","code":"41600","variant":"?","hex":["0C3B95"],"dir":null},{"name":"Gray","code":"41102","variant":"?","hex":["C6C6C6"],"dir":null},{"name":"Green","code":"41500","variant":"?","hex":["61BF36"],"dir":null},{"name":"Black","code":"41101","variant":"B50-K0","hex":["000000"],"dir":null},{"name":"Red","code":"41200","variant":"B50-R0","hex":["E83100"],"dir":null},{"name":"White","code":"41100","variant":"B50-W0","hex":["FFFFFF"],"dir":null},{"name":"Yellow","code":"41400","variant":"?","hex":["FFE133"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"ASA","family":"ASA","props":{"noz":[240,280],"bed":[90,100],"dry":[80,8],"hard":0,"enc":2,"hdt":100,"ts":52,"fs":65,"em":1920,"imp":41.0},"tags":["uv"],"colors":[{"name":"Blue","code":"45600","variant":"B01-B0","hex":["2140B4"],"dir":null},{"name":"Gray","code":"45102","variant":"B01-D0","hex":["8A949E"],"dir":null},{"name":"Green","code":"45500","variant":"B01-G0","hex":["00A6A0"],"dir":null},{"name":"Black","code":"45101","variant":"B01-K0","hex":["000000"],"dir":null},{"name":"Red","code":"45200","variant":"B01-R0","hex":["E02928"],"dir":null},{"name":"White","code":"45100","variant":"B01-W0","hex":["FFFAF2"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"ASA Aero","family":"ASA","props":{"noz":[240,280],"bed":[90,100],"dry":[80,8],"hard":0,"enc":2},"tags":["foaming","uv"],"colors":[{"name":"White","code":"46100","variant":"B02-W0","hex":["F5F1DD"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"ASA-CF","family":"ASA","props":{"noz":[240,280],"bed":[90,100],"dry":[80,8],"hard":1,"enc":2,"el":9.6,"em":3740},"tags":["cf","abrasive","uv"],"colors":[{"name":"Black","code":"46101","variant":"B51-K0","hex":["000000"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PC","family":"PC","props":{"noz":[260,290],"bed":[100,120],"dry":[80,8],"hard":0,"enc":2,"hdt":117,"fs":108,"em":2310,"imp":34.8},"tags":["hightemp"],"colors":[{"name":"Clear Black","code":"60102","variant":"C00-C0/C00-C1","hex":["000000"],"dir":null},{"name":"Transparent","code":"60103","variant":"C00-C1","hex":["FFFFFF"],"dir":null},{"name":"Black","code":"60101","variant":"C00-K0","hex":["000000"],"dir":null},{"name":"White","code":"60100","variant":"C00-W0","hex":["FFFFFF"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PC FR","family":"PC","props":{"noz":[260,290],"bed":[100,120],"dry":[80,8],"hard":0,"enc":2,"vicat":114,"dens":1.18},"tags":["flame","hightemp"],"colors":[{"name":"Gray","code":"63102","variant":"C01-D0","hex":["A8A8AA"],"dir":null},{"name":"Black","code":"63100","variant":"C01-K0","hex":["000000"],"dir":null},{"name":"White","code":"63101","variant":"C01-W0","hex":["FFFFFF"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"TPU for AMS","family":"TPU","props":{"noz":[220,240],"bed":[30,45],"dry":[70,8],"hard":0,"enc":2,"shore":"68D","ts":22.4,"el":">650"},"tags":["flex"],"colors":[{"name":"Blue","code":"53600","variant":"U02-B0","hex":["5898DD"],"dir":null},{"name":"Gray","code":"53102","variant":"U02-D0","hex":["939393"],"dir":null},{"name":"Neon Green","code":"53500","variant":"U02-G0","hex":["90FF1A"],"dir":null},{"name":"Black","code":"53101","variant":"U02-K0","hex":["000000"],"dir":null},{"name":"Red","code":"53200","variant":"U02-R0","hex":["ED0000"],"dir":null},{"name":"White","code":"53100","variant":"U02-W0","hex":["FFFFFF"],"dir":null},{"name":"Yellow","code":"53400","variant":"U02-Y0","hex":["F9EF41"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"TPU 75A","family":"TPU","props":{"noz":[220,240],"bed":[30,45],"dry":[70,8],"hard":0,"enc":2,"shore":"75A"},"tags":["flex"],"colors":[{"name":"Black","code":"56100","variant":"U06-K00","hex":["000000"],"dir":null},{"name":"Grass Green","code":"56501","variant":"?","hex":["7CCC6C"],"dir":null},{"name":"Dark Green","code":"56500","variant":"?","hex":["617354"],"dir":null},{"name":"Red","code":"56200","variant":"?","hex":["E4002B"],"dir":null},{"name":"Pink","code":"56701","variant":"?","hex":["FABBCB"],"dir":null},{"name":"Purple","code":"56700","variant":"?","hex":["AD96DC"],"dir":null},{"name":"Dark Ivory","code":"56401","variant":"?","hex":["F1E6B2"],"dir":null},{"name":"Lemon Yellow","code":"56400","variant":"?","hex":["FBDB65"],"dir":null},{"name":"Cyan","code":"56600","variant":"?","hex":["00A3E1"],"dir":null},{"name":"Mandarin Orange","code":"56300","variant":"?","hex":["FFA06A"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PAHT-CF","family":"PA","props":{"noz":[260,300],"bed":[100,120],"dry":[80,10],"hard":1,"enc":2,"dens":1.06,"tm":225,"tg":70,"ts":92,"el":8.4,"hdt":194,"fs":125,"em":4230,"imp":57.5,"vicat":220},"tags":["cf","abrasive","hygro","hightemp"],"colors":[{"name":"Black","code":"70100","variant":"N04-K0/N03-K0","hex":["000000"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PA6-GF","family":"PA","props":{"noz":[260,300],"bed":[100,120],"dry":[80,10],"hard":1,"enc":2,"dens":1.14,"vicat":210,"hdt":182,"tm":219,"tg":67},"tags":["gf","abrasive","hygro"],"colors":[{"name":"Blue","code":"72600","variant":"N08-B0","hex":["75AED8"],"dir":null},{"name":"White","code":"72102","variant":"N08-D0","hex":["EAEAE4"],"dir":null},{"name":"Gray","code":"72103","variant":"N08-D1","hex":["353533"],"dir":null},{"name":"Lime","code":"72500","variant":"N08-G0","hex":["C5ED48"],"dir":null},{"name":"Black","code":"72104","variant":"N08-K0","hex":["000000"],"dir":null},{"name":"Brown","code":"72800","variant":"N08-N0","hex":["5B492F"],"dir":null},{"name":"Orange","code":"72200","variant":"N08-R0","hex":["FF4800"],"dir":null},{"name":"Yellow","code":"72400","variant":"N08-Y0","hex":["FFCE00"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"Support for PLA/PETG","family":"SUP","props":{"noz":[220,250],"bed":[35,70],"dry":[55,8],"hard":0,"enc":1},"tags":["support"],"colors":[{"name":"Nature","code":"65102","variant":"S05-C0","hex":["FFFFFF"],"dir":null},{"name":"Black","code":"65103","variant":"S05-C0/S05-K0","hex":["000000"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"Support for PLA","family":"SUP","props":{"noz":[190,230],"bed":[35,60],"dry":[55,8],"hard":0,"enc":1},"tags":["support"],"colors":[{"name":"White","code":"65104","variant":"S02-W1","hex":["FFFFFF"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"Support for ABS","family":"SUP","props":{"noz":[240,280],"bed":[90,100],"dry":[80,8],"hard":0,"enc":2},"tags":["support"],"colors":[{"name":"White","code":"66100","variant":"S06-W0","hex":["FFFFFF"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"Support for PA/PET","family":"SUP","props":{"noz":[260,300],"bed":[70,100],"dry":[80,8],"hard":0,"enc":2,"dens":1.17,"tm":255},"tags":["support"],"colors":[{"name":"Green","code":"65500","variant":"S01-G1/S03-G1","hex":["BECF00"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PVA","family":"PVA","props":{"noz":[190,230],"bed":[35,60],"dry":[55,8],"hard":0,"enc":1,"dens":1.27,"tm":202},"tags":["soluble","hygro"],"colors":[{"name":"Clear","code":"66400","variant":"S04-Y0","hex":["F0F1A8"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"TPU 95A HF","family":"TPU","props":{"noz":[220,240],"bed":[30,45],"dry":[70,8],"hard":0,"enc":2,"imp":125.2,"dens":1.22,"tm":183,"ts":27.3,"el":">650","shore":"95A"},"tags":["flex"],"colors":[{"name":"White","code":null,"variant":null,"hex":["FFFFFF"],"dir":null},{"name":"Yellow","code":null,"variant":null,"hex":["F3E600"],"dir":null},{"name":"Blue","code":null,"variant":null,"hex":["0072CE"],"dir":null},{"name":"Red","code":null,"variant":null,"hex":["C8102E"],"dir":null},{"name":"Gray","code":null,"variant":null,"hex":["898D8D"],"dir":null},{"name":"Black","code":null,"variant":null,"hex":["101820"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"TPU 90A","family":"TPU","props":{"noz":[220,240],"bed":[30,45],"dry":[70,8],"hard":0,"enc":2,"shore":"90A"},"tags":["flex"],"colors":[{"name":"Frozen","code":null,"variant":null,"hex":["FFFFFF","40B6E4"],"dir":"longitudinal"},{"name":"Blaze","code":null,"variant":null,"hex":["F1AAA8","D21B3C"],"dir":"longitudinal"},{"name":"White","code":null,"variant":null,"hex":["FFFFFF"],"dir":null},{"name":"Black","code":null,"variant":null,"hex":["000000"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"TPU 85A","family":"TPU","props":{"noz":[220,240],"bed":[30,45],"dry":[70,8],"hard":0,"enc":2,"shore":"85A"},"tags":["flex"],"colors":[{"name":"Neon Orange","code":null,"variant":null,"hex":["F68B1B"],"dir":null},{"name":"Light Cyan","code":null,"variant":null,"hex":["C3E2D6"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PA6-CF","family":"PA","props":{"noz":[260,300],"bed":[100,120],"dry":[80,10],"hard":1,"enc":2,"hdt":186,"fs":151,"em":5460,"imp":40.3,"dens":1.09,"vicat":212,"tm":223,"ts":102,"el":5.8},"tags":["cf","abrasive","hygro"],"colors":[{"name":"Black","code":null,"variant":null,"hex":["000000"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PET-CF","family":"PET","props":{"noz":[260,300],"bed":[70,100],"dry":[80,10],"hard":1,"enc":2,"hdt":205,"fs":131,"em":5320,"imp":36.0},"tags":["cf","abrasive","hightemp"],"colors":[{"name":"Black","code":null,"variant":null,"hex":["000000"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PPS-CF","family":"PPS","props":{"noz":[310,350],"bed":[100,120],"dry":[100,10],"hard":1,"enc":2,"hdt":264},"tags":["cf","abrasive","hightemp"],"colors":[{"name":"Black","code":null,"variant":null,"hex":["000000"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"PPA-CF","family":"PPA","props":{"noz":[280,320],"bed":[100,120],"dry":[100,10],"hard":1,"enc":2},"tags":["cf","abrasive","hightemp"],"colors":[{"name":"Black","code":null,"variant":null,"hex":["000000"],"dir":null}],"brand":"bambu","diam":1.75},{"id":"UM PLA","family":"PLA","props":{"dens":1.24,"tg":60,"tm":155,"ts":45.6,"fs":103},"tags":[],"colors":[{"name":"Green","code":"RAL 6018","variant":null,"hex":["57A639"],"dir":null},{"name":"Black","code":"RAL 9005","variant":null,"hex":["0E0E10"],"dir":null},{"name":"Silver Metallic","code":"RAL 9006","variant":null,"hex":["A5A8A6"],"dir":null},{"name":"White","code":"RAL 9010","variant":null,"hex":["F4F4F4"],"dir":null},{"name":"Transparent","code":null,"variant":null,"hex":["DCE9EE"],"dir":null},{"name":"Orange","code":"RAL 2008","variant":null,"hex":["F75E25"],"dir":null},{"name":"Blue","code":"RAL 5002","variant":null,"hex":["00387B"],"dir":null},{"name":"Magenta","code":"RAL 4010","variant":null,"hex":["CF3476"],"dir":null},{"name":"Red","code":"RAL 3020","variant":null,"hex":["CC0605"],"dir":null},{"name":"Yellow","code":"RAL 1003","variant":null,"hex":["F9A800"],"dir":null},{"name":"Pearl White","code":"RAL 1013","variant":null,"hex":["EAE6CA"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM Tough PLA","family":"PLA","props":{"dens":1.22,"vicat":63,"tg":62,"tm":151,"ts":37},"tags":["tough"],"colors":[{"name":"Black","code":"RAL 9017","variant":null,"hex":["29292A"],"dir":null},{"name":"White","code":"RAL 9003","variant":null,"hex":["F4F4F4"],"dir":null},{"name":"Green","code":"RAL 6038","variant":null,"hex":["3DDC4A"],"dir":null},{"name":"Red","code":"RAL 3018","variant":null,"hex":["D53032"],"dir":null},{"name":"Gray","code":"RAL 7000","variant":null,"hex":["78858B"],"dir":null},{"name":"Yellow","code":"RAL 1018","variant":null,"hex":["FAD201"],"dir":null},{"name":"Blue","code":"RAL 5019","variant":null,"hex":["1B5583"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM ABS","family":"ABS","props":{"dens":1.1,"vicat":97,"ts":38.1},"tags":["solvent"],"colors":[{"name":"Black","code":"RAL 9017","variant":null,"hex":["29292A"],"dir":null},{"name":"Blue","code":"RAL 5002","variant":null,"hex":["00387B"],"dir":null},{"name":"Gray","code":"RAL 7011","variant":null,"hex":["4E5356"],"dir":null},{"name":"Green","code":"RAL 6018","variant":null,"hex":["57A639"],"dir":null},{"name":"Orange","code":"RAL 2008","variant":null,"hex":["F75E25"],"dir":null},{"name":"Pearl Gold","code":"RAL 1036","variant":null,"hex":["705335"],"dir":null},{"name":"Red","code":"RAL 3020","variant":null,"hex":["CC0605"],"dir":null},{"name":"Silver","code":"RAL 9006","variant":null,"hex":["A5A8A6"],"dir":null},{"name":"White","code":"RAL 9003","variant":null,"hex":["F4F4F4"],"dir":null},{"name":"Yellow","code":"RAL 1023","variant":null,"hex":["F9D100"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM CPE","family":"CPE","props":{"dens":1.27,"hdt":77.2,"vicat":83.4,"ts":45.3},"tags":[],"colors":[{"name":"Black","code":null,"variant":null,"hex":["1A1A1C"],"dir":null},{"name":"Dark Gray","code":"RAL 7043","variant":null,"hex":["4E5754"],"dir":null},{"name":"Light Gray","code":null,"variant":null,"hex":["B3B7B8"],"dir":null},{"name":"Red","code":"RAL 3028","variant":null,"hex":["CB3234"],"dir":null},{"name":"Blue","code":"RAL 5012","variant":null,"hex":["3B83BD"],"dir":null},{"name":"Yellow","code":"RAL 1021","variant":null,"hex":["F3DA0B"],"dir":null},{"name":"Green","code":"Pantone 368C","variant":null,"hex":["78BE20"],"dir":null},{"name":"Transparent","code":null,"variant":null,"hex":["DCE9EE"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM CPE+","family":"CPE","props":{"ts":43.8},"tags":["hightemp"],"colors":[{"name":"Black","code":"RAL 9005","variant":null,"hex":["1A1A1C"],"dir":null},{"name":"White","code":"RAL 9010","variant":null,"hex":["F4F4F4"],"dir":null},{"name":"Transparent","code":null,"variant":null,"hex":["DCE9EE"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM PC","family":"PC","props":{"ts":53.3},"tags":["hightemp"],"colors":[{"name":"Black","code":null,"variant":null,"hex":["1A1A1C"],"dir":null},{"name":"Transparent","code":null,"variant":null,"hex":["DCE9EE"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM Nylon","family":"PA","props":{"dens":1.14,"tg":55.1,"tm":188.4,"vicat":169.6,"ts":63.1},"tags":["hygro"],"colors":[{"name":"Black","code":null,"variant":null,"hex":["1A1A1C"],"dir":null},{"name":"Natural","code":null,"variant":null,"hex":["E8E4D0"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM PP","family":"PP","props":{"ts":8.7},"tags":[],"colors":[{"name":"Natural","code":null,"variant":null,"hex":["E6E2D3"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM TPU 95A","family":"TPU","props":{"dens":1.22,"shore":"95A","ts":39,"el":580},"tags":["flex"],"colors":[{"name":"White","code":"RAL 9010","variant":null,"hex":["F4F4F4"],"dir":null},{"name":"Black","code":"RAL 9005","variant":null,"hex":["0E0E10"],"dir":null},{"name":"Red","code":"RAL 3031","variant":null,"hex":["B24C43"],"dir":null},{"name":"Blue","code":"RAL 5002","variant":null,"hex":["00387B"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM PVA","family":"PVA","props":{},"tags":["soluble","support"],"colors":[{"name":"Natural","code":null,"variant":null,"hex":["E6E2D3"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM Breakaway","family":"SUP","props":{},"tags":["support"],"colors":[{"name":"White","code":null,"variant":null,"hex":["F4F4F4"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM PETG","family":"PETG","props":{"tg":77.4},"tags":[],"colors":[{"name":"Black","code":null,"variant":null,"hex":["1A1A1C"],"dir":null},{"name":"Silver","code":null,"variant":null,"hex":["A5A8A6"],"dir":null},{"name":"Red Translucent","code":null,"variant":null,"hex":["D32F2F"],"dir":null},{"name":"Green","code":"RAL 6024","variant":null,"hex":["308446"],"dir":null},{"name":"Green Translucent","code":null,"variant":null,"hex":["4CAF50"],"dir":null},{"name":"Yellow","code":"RAL 1016","variant":null,"hex":["F3E03B"],"dir":null},{"name":"Yellow Fluorescent","code":"Pantone 3570C","variant":null,"hex":["E6FF00"],"dir":null},{"name":"Orange","code":"Pantone 1655C","variant":null,"hex":["FC4C02"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM PET CF","family":"PET","props":{},"tags":["cf","abrasive"],"colors":[{"name":"Black","code":null,"variant":null,"hex":["1A1A1C"],"dir":null},{"name":"Blue","code":null,"variant":null,"hex":["1F4E9A"],"dir":null},{"name":"Gray","code":null,"variant":null,"hex":["6B7075"],"dir":null}],"brand":"ultimaker","diam":2.85},{"id":"UM PPS CF","family":"PPS","props":{},"tags":["cf","abrasive","hightemp"],"colors":[{"name":"Black","code":null,"variant":null,"hex":["1A1A1C"],"dir":null}],"brand":"ultimaker","diam":2.85}],"meta":{"sources":["Bambu Lab Technical Data Sheets / Filament Guide (Typwerte)","SpoolmanDB (MIT) - Farbwerte","queengooborg/Bambu-Lab-RFID-Library (GPL-3.0) - Filament-/Variantencodes (nur Fakten)"]}}''')
MATERIAL_STOCK_PATH = os.path.join(base_dir(), "material_stock.json")
_material_lock = threading.Lock()


def _load_material_stock() -> dict:
    try:
        with open(MATERIAL_STOCK_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {"items": [], "fav_lines": [], "custom_lines": [], "line_order": []}


@app.route("/api/materials/db", methods=["GET"])
def api_materials_db():
    return jsonify(MATERIAL_DB)


@app.route("/api/materials/stock", methods=["GET"])
def api_materials_stock():
    with _material_lock:
        return jsonify(_load_material_stock())


MATERIAL_TAGS = {"matte", "silk", "multicolor", "tough", "metal", "sparkle", "marble",
                 "foaming", "wood", "glow", "translucent", "cf", "gf", "abrasive",
                 "solvent", "uv", "hightemp", "flame", "flex", "hygro", "soluble", "support"}
MATERIAL_NUM_KEYS = ("tm", "tg", "vicat", "hdt", "dens", "ts", "el", "em", "fs", "imp")
_HEX6 = re.compile(r"^[0-9A-Fa-f]{6}$")


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return v if -1000 <= v <= 100000 else None


def _pair(v):
    if (isinstance(v, list) and len(v) == 2 and _num(v[0]) is not None
            and _num(v[1]) is not None):
        return [v[0], v[1]]
    return None


def _clean_custom_line(c):
    """v2.20.0: eigenes Material validieren/normalisieren (None = verwerfen)."""
    if not isinstance(c, dict):
        return None
    cid = str(c.get("id", "")).strip()[:60]
    if not cid:
        return None
    props_in = c.get("props") if isinstance(c.get("props"), dict) else {}
    props = {}
    for k in MATERIAL_NUM_KEYS:
        n = _num(props_in.get(k))
        if n is not None:
            props[k] = n
    for k in ("noz", "bed", "dry"):
        pr = _pair(props_in.get(k))
        if pr:
            props[k] = pr
    if props_in.get("hard") in (0, 1):
        props["hard"] = props_in["hard"]
    if props_in.get("enc") in (0, 1, 2):
        props["enc"] = props_in["enc"]
    if isinstance(props_in.get("shore"), str) and props_in["shore"].strip():
        props["shore"] = props_in["shore"].strip()[:10]
    tags = [x for x in (c.get("tags") or []) if x in MATERIAL_TAGS]
    colors = []
    for col in (c.get("colors") or [])[:200]:
        if not isinstance(col, dict) or not str(col.get("name", "")).strip():
            continue
        hexes = [h.lstrip("#").upper() for h in (col.get("hex") or [])[:4]
                 if isinstance(h, str) and _HEX6.match(h.lstrip("#"))]
        code = col.get("code")
        colors.append({"name": str(col["name"]).strip()[:60], "code": (str(code)[:20] if code else None),
                       "variant": None, "hex": hexes, "dir": None})
    diam = 2.85 if c.get("diam") in (2.85, "2.85") else 1.75
    return {"id": cid, "family": (str(c.get("family", "")).strip()[:20] or "Eigene"),
            "props": props, "tags": tags, "colors": colors, "custom": True,
            "diam": diam, "brand": "custom"}


@app.route("/api/materials/stock", methods=["PUT"])
def api_materials_stock_put():
    data = request.get_json(force=True, silent=True) or {}
    items_in = data.get("items", [])
    favs_in = data.get("fav_lines", [])
    custom_in = data.get("custom_lines", [])
    if (not isinstance(items_in, list) or not isinstance(favs_in, list)
            or not isinstance(custom_in, list)):
        return jsonify({"error": "items, fav_lines und custom_lines muessen Listen sein."}), 400
    if len(items_in) > 2000 or len(favs_in) > 200 or len(custom_in) > 200:
        return jsonify({"error": "Zu viele Eintraege."}), 400
    items = []
    seen = set()
    for it in items_in:
        if not isinstance(it, dict):
            continue
        line = str(it.get("line", ""))[:80]
        color = str(it.get("color", ""))[:120]
        if not line or (line, color) in seen:
            continue
        seen.add((line, color))
        photo = it.get("photo")
        if not (isinstance(photo, str) and photo.startswith("data:image/")
                and len(photo) <= 300_000):
            photo = None
        qty = it.get("qty", 1)
        qty = qty if (isinstance(qty, int) and not isinstance(qty, bool) and 0 <= qty <= 9999) else 1
        items.append({"line": line, "color": color, "fav": bool(it.get("fav")),
                      "photo": photo, "qty": qty, "reorder": bool(it.get("reorder"))})
    favs = [str(x)[:80] for x in favs_in if isinstance(x, str)][:200]
    order_in = data.get("line_order", [])
    order = ([str(x)[:80] for x in order_in if isinstance(x, str)][:400]
             if isinstance(order_in, list) else [])
    customs = []
    cseen = set(l["id"] for l in MATERIAL_DB["lines"])
    for c in custom_in:
        cl = _clean_custom_line(c)
        if cl and cl["id"] not in cseen:
            cseen.add(cl["id"])
            customs.append(cl)
    out = {"items": items, "fav_lines": favs, "custom_lines": customs, "line_order": order}
    with _material_lock:
        tmp = MATERIAL_STOCK_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        os.replace(tmp, MATERIAL_STOCK_PATH)
    return jsonify(out)


# ----------------------------------------------------------------------
# v2.22.0: DruckerFarm - virtuelle Werkstatt (Regale, Arbeitsplatten,
# Drucker, AMS). Das Layout liegt in farm_layout.json neben der config.json;
# die Darstellung (isometrisches SVG) entsteht komplett im Browser.
# ----------------------------------------------------------------------
FARM_LAYOUT_PATH = os.path.join(base_dir(), "farm_layout.json")
FARM_TYPES = {"shelf", "bench", "printer", "ams", "room"}
FARM_ROOM_KINDS = {"fan", "sensor", "camera", "lamp"}
FARM_SENSOR_KINDS = {"temp", "hum", "other"}
_farm_lock = threading.Lock()


def _farm_int(v, lo, hi, default):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return default
    return max(lo, min(hi, int(round(v))))


def _clean_farm_object(o):
    if not isinstance(o, dict) or o.get("type") not in FARM_TYPES:
        return None
    t = o["type"]
    out = {
        "id": str(o.get("id", ""))[:40] or uuid.uuid4().hex[:10],
        "type": t,
        "x": _farm_int(o.get("x"), 0, 60, 0),
        "y": _farm_int(o.get("y"), 0, 60, 0),
        "level": _farm_int(o.get("level"), 0, 5, 0),
    }
    if t == "room":
        # v2.29.0: Raum-Objekte (Abluft, Sensor-Anzeige, Kamera, Leuchte) haengen an der Rueckwand (x in halben Zellen, z in cm)
        kind = o.get("kind") if o.get("kind") in FARM_ROOM_KINDS else "fan"
        xv = o.get("x")
        out["kind"] = kind
        out["x"] = max(0.0, min(60.0, round(float(xv) * 2) / 2)) if isinstance(xv, (int, float)) and not isinstance(xv, bool) else 0.0
        out["y"] = 0
        out["level"] = 0
        out["z"] = _farm_int(o.get("z"), 0, 290, 150)
        def _s(key, n):
            v = o.get(key)
            return str(v).strip()[:n] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""
        out["label"] = _s("label", 40)
        if kind in ("fan", "lamp"):
            out["ref"] = _s("ref", 120)
            out["topic"] = _s("topic", 200)
            out["on_vals"] = _s("on_vals", 80)
        elif kind == "sensor":
            out["w"] = _farm_int(o.get("w"), 2, 6, 4)
            for suf in ("", "2"):
                out["topic" + suf] = _s("topic" + suf, 200)
                out["unit" + suf] = _s("unit" + suf, 12)
            out["name1"] = _s("name1", 30)
            out["name2"] = _s("name2", 30)
            out["k1"] = o.get("k1") if o.get("k1") in FARM_SENSOR_KINDS else "other"
            out["k2"] = o.get("k2") if o.get("k2") in FARM_SENSOR_KINDS else "other"
        else:
            out["cam"] = _s("cam", 80)
        return out
    if t in ("shelf", "bench"):
        out["w"] = _farm_int(o.get("w"), 1, 20, 6)
        out["d"] = _farm_int(o.get("d"), 1, 12, 3)
        if t == "shelf":
            out["levels"] = _farm_int(o.get("levels"), 1, 5, 3)
            # v2.27.0: frei platzierbare Regalboeden - Hoehe (cm ueber dem Boden) je Boden
            bz = o.get("bz")
            if isinstance(bz, list):
                out["bz"] = [_farm_int(v, 0, 270, 10 + 85 * i) for i, v in enumerate(bz[:5])]
    else:
        out["model"] = str(o.get("model", ""))[:30]
        out["printer_id"] = str(o.get("printer_id") or "")[:60]
        if t == "ams":
            out["ams_unit"] = _farm_int(o.get("ams_unit"), 0, 7, 0)
            # v2.28.0: Regalboden wurde bewusst gewaehlt (z. B. direkt ueber dem Drucker) -> nicht auf den Drucker springen
            out["manual_level"] = bool(o.get("manual_level"))
    return out


# v2.29.0: Signale fuer die Raum-Objekte der DruckerFarm (Sensoren/Schalter des zweiten MQTT-Brokers + Kameras)
@app.route("/api/farm/signals", methods=["GET"])
def api_farm_signals():
    extras = []
    for pc in dash.cfg.get("printers", []):
        for ex in pc.get("extras", []):
            if ex.get("kind") not in ("sensor", "switch"):
                continue
            item = {"ref": "p:%s:%s" % (pc.get("id"), ex.get("id")), "kind": ex.get("kind"), "name": ex.get("label") or "",
                    "owner": pc.get("name") or "", "topic": ex.get("topic") or "", "unit": ex.get("unit") or "",
                    "display": ex.get("display") or "generic"}
            extras.append(item)
    for ex in dash.cfg.get("standalone_extras", []):
        if ex.get("kind") not in ("sensor", "switch"):
            continue
        extras.append({"ref": "s:%s" % ex.get("id"), "kind": ex.get("kind"), "name": ex.get("label") or "", "owner": "",
                       "topic": ex.get("topic") or "", "unit": ex.get("unit") or "", "display": ex.get("display") or "generic"})
    values = {}
    for tp in request.args.getlist("t")[:60]:
        v = dash.extras.get_value(tp)
        if v is not None:
            values[tp] = v
    cams = [{"ref": "c:%s" % c.get("id"), "name": c.get("name") or ""} for c in dash.get_rtsp_cameras()]
    out = {"extras": extras, "values": values, "cameras": cams}
    if request.args.get("disc"):
        out["topics"] = [x["topic"] for x in dash.extras.list_topics(300)]
    return jsonify(out)


@app.route("/api/farm/switch", methods=["POST"])
def api_farm_switch():
    data = request.get_json(force=True, silent=True) or {}
    ref = str(data.get("ref") or "")
    action = str(data.get("action") or "").strip().lower()
    if action not in ("on", "off"):
        return jsonify({"error": "action muss 'on' oder 'off' sein."}), 400
    parts = ref.split(":")
    if len(parts) == 3 and parts[0] == "p":
        ok, err = dash.send_extra_command(parts[1], parts[2], action)
    elif len(parts) == 2 and parts[0] == "s":
        ok, err = dash.send_standalone_extra_command(parts[1], action)
    else:
        return jsonify({"error": "Ungueltiger Schalter."}), 400
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


@app.route("/api/farm/layout", methods=["GET"])
def api_farm_layout_get():
    with _farm_lock:
        try:
            with open(FARM_LAYOUT_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("objects"), list):
                return jsonify(data)
        except (OSError, ValueError):
            pass
    return jsonify({"objects": []})


@app.route("/api/farm/layout", methods=["PUT"])
def api_farm_layout_put():
    data = request.get_json(force=True, silent=True) or {}
    objs_in = data.get("objects", [])
    if not isinstance(objs_in, list) or len(objs_in) > 400:
        return jsonify({"error": "objects muss eine Liste (max. 400) sein."}), 400
    objs, seen = [], set()
    for o in objs_in:
        c = _clean_farm_object(o)
        if c and c["id"] not in seen:
            seen.add(c["id"])
            objs.append(c)
    out = {"objects": objs}
    with _farm_lock:
        tmp = FARM_LAYOUT_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        os.replace(tmp, FARM_LAYOUT_PATH)
    return jsonify(out)


# ----------------------------------------------------------------------
# v2.3.0: Einstellungen (aktuell: maximale Anzahl Verlaufseintraege) -
# siehe DashboardApp.get_settings()/update_history_max_jobs().
# ----------------------------------------------------------------------
@app.route("/api/settings", methods=["GET"])
def api_get_settings():
    return jsonify(dash.get_settings())


@app.route("/api/settings", methods=["PUT"])
def api_update_settings():
    data = request.get_json(force=True) or {}
    if "history_max_jobs" in data:
        raw_value = data["history_max_jobs"]
        # Das Frontend sendet entweder eine ganze Zahl oder null
        # ("unbegrenzt") - siehe saveHistorySettings() im <script>-Block.
        # Strings (z. B. "unendlich") bleiben fuer die manuelle
        # config.json-Bearbeitung weiterhin gueltig (siehe
        # _resolve_history_max_jobs()).
        if raw_value is not None and not isinstance(raw_value, (int, str)):
            return jsonify({"error": "history_max_jobs muss eine Zahl, null oder 'unendlich' sein."}), 400
        if isinstance(raw_value, bool):
            return jsonify({"error": "history_max_jobs muss eine Zahl, null oder 'unendlich' sein."}), 400
        dash.update_history_max_jobs(raw_value)
    if "language" in data:
        ok, err = dash.update_language(data["language"])
        if not ok:
            return jsonify({"error": err}), 400
    return jsonify(dash.get_settings())


# v2.32.0: Speicherort der Druckdateien (Einstellungen)
@app.route("/api/storage", methods=["GET"])
def api_storage():
    return jsonify(dash.storage_info())


@app.route("/api/storage/browse", methods=["GET"])
def api_storage_browse():
    res, err = dash.storage_browse(request.args.get("path", ""))
    if err:
        return jsonify({"error": err}), 400
    return jsonify(res)


@app.route("/api/storage/mkdir", methods=["POST"])
def api_storage_mkdir():
    data = request.get_json(force=True) or {}
    full, err = dash.storage_mkdir(data.get("parent", ""), data.get("name", ""))
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"path": full})


@app.route("/api/storage/apply", methods=["POST"])
def api_storage_apply():
    data = request.get_json(force=True) or {}
    ok, err = dash.storage_apply(data.get("path", ""), bool(data.get("move")))
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(dash.storage_info())


@app.route("/api/status", methods=["GET"])
def api_status():
    return jsonify(dash.all_status())


@app.route("/api/printers/<printer_id>/extras/<extra_id>/command", methods=["POST"])
def api_extra_command(printer_id, extra_id):
    data = request.get_json(force=True) or {}
    action = (data.get("action") or "").strip().lower()
    if action not in ("on", "off"):
        return jsonify({"error": "action muss 'on' oder 'off' sein."}), 400
    ok, err = dash.send_extra_command(printer_id, extra_id, action)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


# v2.2.15: Verwaltung des zweiten MQTT-Brokers und der Sensoren/Schalter
# je Drucker ueber die Web-Oberflaeche (siehe DashboardApp-Methoden
# oben) - vorher nur per manueller config.json-Bearbeitung moeglich.
@app.route("/api/extras_mqtt", methods=["GET"])
def api_get_extras_mqtt():
    return jsonify(dash.get_extras_mqtt_settings())


@app.route("/api/extras_mqtt", methods=["POST"])
def api_update_extras_mqtt():
    data = request.get_json(force=True) or {}
    ok, err, settings = dash.update_extras_mqtt_settings(data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(settings)


@app.route("/api/extras_mqtt/discovered", methods=["GET"])
def api_extras_mqtt_discovered():
    return jsonify(dash.get_discovered_mqtt_topics())


@app.route("/api/printers/<printer_id>/extras", methods=["POST"])
def api_add_extra(printer_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.add_extra(printer_id, data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(entry), 201


@app.route("/api/printers/<printer_id>/extras/<extra_id>", methods=["PUT"])
def api_update_extra(printer_id, extra_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.update_extra(printer_id, extra_id, data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(entry)


@app.route("/api/printers/<printer_id>/extras/<extra_id>", methods=["DELETE"])
def api_delete_extra(printer_id, extra_id):
    ok = dash.delete_extra(printer_id, extra_id)
    if not ok:
        return jsonify({"error": "Eintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


# v2.5.0: eigenstaendige (vom Drucker unabhaengige) MQTT-Sensoren/Schalter -
# siehe DashboardApp.add_standalone_extra() fuer den Hintergrund.
@app.route("/api/standalone_extras", methods=["GET"])
def api_get_standalone_extras():
    return jsonify(dash.get_standalone_extras())


@app.route("/api/standalone_extras", methods=["POST"])
def api_add_standalone_extra():
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.add_standalone_extra(data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(entry), 201


@app.route("/api/standalone_extras/<extra_id>", methods=["PUT"])
def api_update_standalone_extra(extra_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.update_standalone_extra(extra_id, data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(entry)


@app.route("/api/standalone_extras/<extra_id>", methods=["DELETE"])
def api_delete_standalone_extra(extra_id):
    ok = dash.delete_standalone_extra(extra_id)
    if not ok:
        return jsonify({"error": "Eintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/standalone_extras/<extra_id>/group", methods=["POST"])
def api_assign_standalone_extra_group(extra_id):
    data = request.get_json(force=True) or {}
    group_id = data.get("group_id") or None
    if not dash.assign_standalone_extra_group(extra_id, group_id):
        return jsonify({"error": "Eintrag oder Raum nicht gefunden."}), 400
    return jsonify({"ok": True})


@app.route("/api/standalone_extras/<extra_id>/command", methods=["POST"])
def api_standalone_extra_command(extra_id):
    data = request.get_json(force=True) or {}
    action = (data.get("action") or "").strip().lower()
    if action not in ("on", "off"):
        return jsonify({"error": "action muss 'on' oder 'off' sein."}), 400
    ok, err = dash.send_standalone_extra_command(extra_id, action)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


@app.route("/api/printers/<printer_id>/print/prepare", methods=["POST"])
def api_print_prepare(printer_id):
    """Schritt 1: Nimmt eine per Drag & Drop hochgeladene, bereits
    gesclicte .gcode.3mf-Datei entgegen, liest die Filament-Infos aus
    und schlaegt eine AMS-Zuordnung vor - laedt aber noch NICHTS auf den
    Drucker hoch und startet noch keinen Druck. Der Nutzer bestaetigt
    oder korrigiert die Zuordnung im Browser, danach folgt /print/confirm."""
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Keine Datei erhalten."}), 400

    filename = secure_filename(f.filename)
    if not filename.lower().endswith(".gcode.3mf"):
        return jsonify({
            "error": "Nur fertig gesclicte .gcode.3mf-Dateien werden unterstuetzt "
                     "(Export aus Bambu Studio/OrcaSlicer)."
        }), 400

    tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
    tmp_path = os.path.join(tmp_dir, filename)
    f.save(tmp_path)

    # MK6 v1.2.0: Ist der Drucker gerade beschaeftigt, wird NICHT der
    # AMS-Zuordnungsdialog geoeffnet, sondern die Datei landet in dessen
    # Warteschlange (siehe PrintQueueStore-Kommentar) - der Nutzer sendet
    # sie spaeter ueber "Druckraum leer" (POST .../queue/next).
    # v2.14.0: zusaetzlich auch bei OFFLINE-Drucker (reason "offline").
    reason = dash.queue_reason(printer_id)
    if reason:
        ok, err, entry = dash.enqueue_upload(printer_id, tmp_path, filename)
        if not ok:
            return jsonify({"error": err}), 400
        return jsonify({"ok": True, "mode": "queued", "queue_entry": entry, "reason": reason})

    ok, err, job_id, preview = dash.prepare_print_job(printer_id, tmp_path, filename)
    if not ok:
        try:
            os.remove(tmp_path)
            os.rmdir(tmp_dir)
        except Exception:
            pass
        return jsonify({"error": err}), 400

    return jsonify({
        "ok": True,
        "job_id": job_id,
        "filename": filename,
        "filaments": preview["filaments"],
        "ams_trays": preview["ams_trays"],
        "multi_nozzle": bool(preview.get("multi_nozzle", False)),
        "total_filaments": preview.get("total_filaments", len(preview["filaments"])),
    })


@app.route("/api/printers/<printer_id>/print/confirm", methods=["POST"])
def api_print_confirm(printer_id):
    """Schritt 2: Startet FTPS-Upload + Druckstart der in /print/prepare
    zwischengespeicherten Datei mit der vom Nutzer bestaetigten bzw. im
    Browser korrigierten AMS-Zuordnung IM HINTERGRUND und antwortet
    sofort. Fortschritt wird ueber GET .../print/progress/<job_id>
    abgefragt (Polling)."""
    data = request.get_json(force=True) or {}
    job_id = data.get("job_id")
    mapping = data.get("mapping")
    # v2.11.0: optionales Feld "timelapse" (true/false) - vom Nutzer im
    # AMS-Zuweisungs-Dialog gewaehlt, steuert das gleichnamige Feld im
    # project_file-Befehl (siehe _request_print()). Fehlt es (aeltere
    # Frontend-Version im Browser-Cache, Reprint/FarmBot-Pfad ohne eigene
    # Checkbox), bleibt der bisherige Standard False erhalten.
    timelapse = bool(data.get("timelapse", False))
    # v2.12.0: optionales Feld "bed_leveling" (true/false) - vom Nutzer im
    # AMS-Zuweisungs-Dialog gewaehlt, steuert das gleichnamige Feld im
    # project_file-Befehl (siehe _request_print()). Fehlt es (aeltere
    # Frontend-Version im Browser-Cache, Reprint/FarmBot-Pfad ohne eigene
    # Checkbox), bleibt der bisherige Standard True erhalten.
    bed_leveling = bool(data.get("bed_leveling", True))
    # v2.13.0: optionales Feld "flow_cali" (true/false) - vom Nutzer im
    # AMS-Zuweisungs-Dialog gewaehlt, steuert das gleichnamige Feld im
    # project_file-Befehl (siehe _request_print()). Fehlt es (aeltere
    # Frontend-Version im Browser-Cache, Reprint/FarmBot-Pfad ohne eigene
    # Checkbox), bleibt der bisherige Standard True erhalten.
    flow_cali = bool(data.get("flow_cali", True))
    # v2.14.0: optionale Liste "used" der benutzten Filament-Positionen
    # (siehe send_print()/_request_print()); fehlt sie -> None.
    # v2.18.0: optionales Feld "nozzle_offset_cali" (true/false) - nur
    # relevant fuer Mehr-Duesen-Drucker; fehlt es, bleibt Standard True
    # (= Befehl unveraendert, siehe _request_print()).
    nozzle_offset_cali = bool(data.get("nozzle_offset_cali", True))
    used = data.get("used")
    if used is not None and not (isinstance(used, list) and all(isinstance(u, int) for u in used)):
        return jsonify({"error": "used muss eine Liste ganzer Zahlen sein."}), 400
    if not job_id:
        return jsonify({"error": "job_id fehlt."}), 400
    if mapping is not None and not isinstance(mapping, list):
        return jsonify({"error": "mapping muss eine Liste sein."}), 400

    ok, err = dash.start_confirm_print_job(job_id, mapping, timelapse, bed_leveling, flow_cali, used, nozzle_offset_cali)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "job_id": job_id})


@app.route("/api/printers/<printer_id>/print/progress/<job_id>", methods=["GET"])
def api_print_progress(printer_id, job_id):
    """Fortschritt eines per /print/confirm gestarteten Uploads.
    phase: "uploading" | "done" | "error". Wird vom Browser alle paar
    hundert Millisekunden abgefragt, um Prozent-Anzeige + Fortschritts-
    balken zu aktualisieren."""
    progress = dash.get_print_progress(job_id)
    if not progress:
        return jsonify({"error": "Kein laufender Vorgang mit dieser job_id gefunden."}), 404
    return jsonify(progress)


@app.route("/api/printers/<printer_id>/print/cancel", methods=["POST"])
def api_print_cancel(printer_id):
    """Bricht einen vorbereiteten (aber noch nicht bestaetigten)
    Druckauftrag ab und raeumt die zwischengespeicherte Datei auf."""
    data = request.get_json(force=True) or {}
    job_id = data.get("job_id")
    if not job_id:
        return jsonify({"error": "job_id fehlt."}), 400
    dash.cancel_print_job(job_id)
    return jsonify({"ok": True})


# v2.9.0: bricht einen auf dem Drucker BEREITS LAUFENDEN Druck ab - zu
# unterscheiden von /print/cancel oben (das verwirft nur einen noch nicht
# bestaetigten, vorbereiteten Auftrag vor dem eigentlichen Senden). Siehe
# DashboardApp.abort_print() fuer den Dispatch nach Druckertyp.
@app.route("/api/printers/<printer_id>/print/abort", methods=["POST"])
def api_print_abort(printer_id):
    ok, err = dash.abort_print(printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


@app.route("/api/printers/<printer_id>/ultimaker/pair/start", methods=["POST"])
def api_ultimaker_pair_start(printer_id):
    """Schritt 1 der Ultimaker-Kopplung: fordert beim Drucker eine neue
    id/key-Kombination an. Der Drucker zeigt danach am eigenen Display
    eine Bestaetigungs-Abfrage - das Frontend muss danach wiederholt
    /ultimaker/pair/status abfragen, bis der Nutzer dort reagiert hat."""
    ok, err = dash.start_ultimaker_pairing(printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


@app.route("/api/printers/<printer_id>/ultimaker/pair/status", methods=["GET"])
def api_ultimaker_pair_status(printer_id):
    """Wird vom Frontend gepollt, waehrend auf die Bestaetigung am
    Drucker-Display gewartet wird. status: "pending" | "authorized" |
    "unauthorized"."""
    ok, err, status = dash.check_ultimaker_pairing(printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"status": status})


@app.route("/api/printers/<printer_id>/ultimaker/print", methods=["POST"])
def api_ultimaker_print(printer_id):
    """Nimmt eine fertig gesclicte .gcode-Datei entgegen (z. B. Export
    aus Cura) und startet den Druck SOFORT (keine Zuordnung wie bei
    Bambus AMS-Dialog noetig). Der Fortschritt wird ueber denselben
    generischen Endpunkt wie bei Bambu abgefragt: GET
    /api/printers/<id>/print/progress/<job_id>."""
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Keine Datei erhalten."}), 400

    filename = secure_filename(f.filename)
    if not filename.lower().endswith(".gcode"):
        return jsonify({
            "error": "Nur fertig gesclicte .gcode-Dateien werden unterstuetzt (Export aus Cura)."
        }), 400

    tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
    tmp_path = os.path.join(tmp_dir, filename)
    f.save(tmp_path)

    # MK6 v1.2.0: siehe identischer Kommentar in api_print_prepare() oben.
    reason = dash.queue_reason(printer_id)  # v2.14.0: busy ODER offline
    if reason:
        ok, err, entry = dash.enqueue_upload(printer_id, tmp_path, filename)
        if not ok:
            return jsonify({"error": err}), 400
        return jsonify({"ok": True, "mode": "queued", "queue_entry": entry, "reason": reason})

    ok, err, job_id = dash.send_ultimaker_print_now(printer_id, tmp_path, filename)
    if not ok:
        try:
            os.remove(tmp_path)
            os.rmdir(tmp_dir)
        except Exception:
            pass
        return jsonify({"error": err}), 400

    return jsonify({"ok": True, "job_id": job_id})


# ----------------------------------------------------------------------
# MK6 NEUES FEATURE: Druckauftrags-Verlauf pro Drucker (siehe
# PrintHistoryStore/DashboardApp.reprint_from_history() weiter oben)
# ----------------------------------------------------------------------
@app.route("/api/printers/<printer_id>/history", methods=["GET"])
def api_print_history(printer_id):
    """Liste der zuletzt ueber das Dashboard an diesen Drucker
    gesendeten Druckauftraege (neueste zuerst), fuer das Untermenue der
    Drucker-Kachel."""
    return jsonify(dash.get_print_history(printer_id))


@app.route("/api/printers/<printer_id>/history/<job_id>/thumbnail", methods=["GET"])
def api_print_history_thumbnail(printer_id, job_id):
    path = dash.get_print_history_thumbnail_path(printer_id, job_id)
    if not path:
        return "Kein Vorschaubild vorhanden.", 404
    return send_file(path, mimetype="image/png")


@app.route("/api/printers/<printer_id>/history/<job_id>", methods=["DELETE"])
def api_print_history_delete(printer_id, job_id):
    """Entfernt einen einzelnen Verlaufseintrag (Datei + ggf.
    Vorschaubild + Index-Eintrag) dauerhaft aus dem Zwischenspeicher."""
    ok = dash.delete_print_history_entry(printer_id, job_id)
    if not ok:
        return jsonify({"error": "Verlaufseintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/printers/<printer_id>/history/<job_id>/reprint", methods=["POST"])
def api_print_history_reprint(printer_id, job_id):
    """Startet einen gespeicherten Druckauftrag erneut - siehe
    DashboardApp.reprint_from_history() fuer den Ablauf. Bei Bambu-
    Druckern liefert die Antwort dieselben Felder wie /print/prepare
    (job_id, filename, filaments, ams_trays, total_filaments), damit das
    Frontend denselben AMS-Zuordnungsdialog (openAmsModal()) weiter-
    verwenden kann; bei Ultimaker nur job_id (Fortschritt ueber den
    bestehenden generischen /print/progress/<job_id>-Endpunkt). MK6
    v1.2.0: ist der Drucker gerade beschaeftigt, liefert die Antwort
    stattdessen mode "queued" + queue_entry (Auftrag wurde in die
    Warteschlange gelegt, siehe DashboardApp.reprint_from_history())."""
    ok, err, result = dash.reprint_from_history(printer_id, job_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, **result})


@app.route("/api/printers/<printer_id>/history/<job_id>/queue", methods=["POST"])
def api_print_history_to_queue(printer_id, job_id):
    """MK6 v1.2.0: Legt einen Verlaufseintrag in eine Warteschlange -
    standardmaessig die EIGENE des Druckers ("In Warteschlange legen"),
    optional per Body {"target_printer_id": "..."} die eines ANDEREN
    Druckers im Dashboard ("Zuweisen"). Der Verlaufseintrag selbst bleibt
    unangetastet erhalten (siehe DashboardApp.add_history_entry_to_queue())."""
    data = request.get_json(force=True) or {}
    target_printer_id = data.get("target_printer_id") or printer_id
    ok, err, entry = dash.add_history_entry_to_queue(printer_id, job_id, target_printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})


# ----------------------------------------------------------------------
# MK6 v1.2.0 NEUES FEATURE: Warteschlange pro Drucker (siehe
# PrintQueueStore/DashboardApp.start_next_queued_print() weiter oben)
# ----------------------------------------------------------------------
@app.route("/api/printers/<printer_id>/queue", methods=["GET"])
def api_print_queue(printer_id):
    """Liste der wartenden Druckauftraege dieses Druckers, AELTESTER
    (=naechster) zuerst, fuer das Warteschlangen-Untermenue der Kachel."""
    return jsonify(dash.get_print_queue(printer_id))


@app.route("/api/printers/<printer_id>/queue", methods=["POST"])
def api_print_queue_add(printer_id):
    """Legt eine Datei manuell in die Warteschlange - UNABHAENGIG vom
    Beschaeftigt-Status des Druckers (fuer vorausschauendes Einreihen
    mehrerer Auftraege, auch waehrend der Drucker gerade idle ist)."""
    p = dash.get_printer_cfg(printer_id)
    if not p:
        return jsonify({"error": "Drucker nicht gefunden."}), 404
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Keine Datei erhalten."}), 400

    filename = secure_filename(f.filename)
    ptype = p.get("type", "bambu")
    if ptype == "ultimaker":
        if not filename.lower().endswith(".gcode"):
            return jsonify({"error": "Nur fertig gesclicte .gcode-Dateien werden unterstuetzt (Export aus Cura)."}), 400
    elif ptype == "bambu":
        if not filename.lower().endswith(".gcode.3mf"):
            return jsonify({
                "error": "Nur fertig gesclicte .gcode.3mf-Dateien werden unterstuetzt "
                         "(Export aus Bambu Studio/OrcaSlicer)."
            }), 400
    else:
        return jsonify({"error": "Eine Warteschlange wird fuer diesen Druckertyp aktuell nicht unterstuetzt."}), 400

    tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
    tmp_path = os.path.join(tmp_dir, filename)
    f.save(tmp_path)

    ok, err, entry = dash.enqueue_upload(printer_id, tmp_path, filename)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})


@app.route("/api/printers/<printer_id>/queue/<job_id>/thumbnail", methods=["GET"])
def api_print_queue_thumbnail(printer_id, job_id):
    path = dash.get_print_queue_thumbnail_path(printer_id, job_id)
    if not path:
        return "Kein Vorschaubild vorhanden.", 404
    return send_file(path, mimetype="image/png")


@app.route("/api/printers/<printer_id>/queue/<job_id>", methods=["DELETE"])
def api_print_queue_delete(printer_id, job_id):
    """Entfernt einen einzelnen Warteschlangen-Eintrag (Datei + ggf.
    Vorschaubild + Index-Eintrag) dauerhaft."""
    ok = dash.delete_print_queue_entry(printer_id, job_id)
    if not ok:
        return jsonify({"error": "Warteschlangen-Eintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/printers/<printer_id>/queue/reorder", methods=["POST"])
def api_print_queue_reorder(printer_id):
    """Setzt eine vollstaendig neue Reihenfolge, Body {"order": [job_id, ...]}
    - siehe PrintQueueStore.reorder() fuer die Validierung."""
    data = request.get_json(force=True) or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "order (Liste von job_ids) fehlt."}), 400
    ok = dash.reorder_print_queue(printer_id, order)
    if not ok:
        return jsonify({
            "error": "Reihenfolge passt nicht zur aktuellen Warteschlange (evtl. zwischenzeitlich "
                     "geaendert) - bitte Ansicht neu laden."
        }), 409
    return jsonify({"ok": True})


@app.route("/api/printers/<printer_id>/queue/next", methods=["POST"])
def api_print_queue_next(printer_id):
    """'Druckraum leer' - startet den aeltesten Auftrag der Warteschlange,
    siehe DashboardApp.start_next_queued_print(). Antwortformat identisch
    zu /history/<job_id>/reprint (mode "bambu"/"ultimaker")."""
    ok, err, result = dash.start_next_queued_print(printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, **result})


@app.route("/api/printers/<printer_id>/queue/<job_id>/assign", methods=["POST"])
def api_print_queue_assign(printer_id, job_id):
    """Weist einen Warteschlangen-Eintrag einem ANDEREN Drucker im
    Dashboard zu (verschiebt ihn in dessen Warteschlange), Body
    {"target_printer_id": "..."}."""
    data = request.get_json(force=True) or {}
    target_printer_id = data.get("target_printer_id")
    if not target_printer_id:
        return jsonify({"error": "target_printer_id fehlt."}), 400
    ok, err, entry = dash.move_queue_entry(printer_id, job_id, target_printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})


# ----------------------------------------------------------------------
# v2.6.0 NEUES FEATURE: FarmBot - eigenstaendige, drucker-unabhaengige
# Warteschlange mit automatischer Terminierung und Zuweisung an einen
# freien Drucker der gewaehlten Hersteller-/Familienauswahl. Siehe
# DashboardApp-Abschnitt "FarmBot" (nahe pick_farmbot_job()) fuer die
# vollstaendige Beschreibung des Ablaufs.
# ----------------------------------------------------------------------
@app.route("/api/farmbots", methods=["GET"])
def api_list_farmbots():
    return jsonify(dash.get_farmbots_status())


@app.route("/api/farmbots", methods=["POST"])
def api_add_farmbot():
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.add_farmbot(data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "farmbot": entry})


@app.route("/api/farmbots/<farmbot_id>", methods=["PUT"])
def api_update_farmbot(farmbot_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.update_farmbot(farmbot_id, data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "farmbot": entry})


@app.route("/api/farmbots/<farmbot_id>", methods=["DELETE"])
def api_delete_farmbot(farmbot_id):
    ok = dash.delete_farmbot(farmbot_id)
    if not ok:
        return jsonify({"error": "FarmBot nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/farmbots/<farmbot_id>/jobs", methods=["GET"])
def api_farmbot_jobs(farmbot_id):
    """Liste der wartenden Druckauftraege dieses FarmBot, AELTESTER
    (=naechster) zuerst - fuer die Warteschlangen-Ansicht im FarmBot-
    Feld des Dashboards."""
    return jsonify(dash.get_farmbot_jobs(farmbot_id))


@app.route("/api/farmbots/<farmbot_id>/jobs", methods=["POST"])
def api_farmbot_jobs_add(farmbot_id):
    """Nimmt eine per Drag & Drop in das FarmBot-Feld gelegte Datei
    entgegen - welche Dateiendung erlaubt ist, richtet sich nach der
    Hersteller-Auswahl dieses FarmBot (Bambu: .gcode.3mf, Ultimaker:
    .gcode), genau wie bei der Warteschlange eines einzelnen Druckers
    (siehe api_print_queue_add()). Die Reihenfolge wird danach
    automatisch neu berechnet (siehe DashboardApp._reorder_farmbot_queue())."""
    fb = dash.get_farmbot_cfg(farmbot_id)
    if not fb:
        return jsonify({"error": "FarmBot nicht gefunden."}), 404
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Keine Datei erhalten."}), 400

    filename = secure_filename(f.filename)
    if fb["manufacturer"] == "ultimaker":
        if not filename.lower().endswith(".gcode"):
            return jsonify({"error": "Nur fertig gesclicte .gcode-Dateien werden unterstuetzt (Export aus Cura)."}), 400
    else:
        if not filename.lower().endswith(".gcode.3mf"):
            return jsonify({
                "error": "Nur fertig gesclicte .gcode.3mf-Dateien werden unterstuetzt "
                         "(Export aus Bambu Studio/OrcaSlicer)."
            }), 400

    tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
    tmp_path = os.path.join(tmp_dir, filename)
    f.save(tmp_path)

    ok, err, entry = dash.add_farmbot_job(farmbot_id, tmp_path, filename)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})


@app.route("/api/farmbots/<farmbot_id>/jobs/<job_id>/thumbnail", methods=["GET"])
def api_farmbot_job_thumbnail(farmbot_id, job_id):
    path = dash.get_farmbot_job_thumbnail_path(farmbot_id, job_id)
    if not path:
        return "Kein Vorschaubild vorhanden.", 404
    return send_file(path, mimetype="image/png")


@app.route("/api/farmbots/<farmbot_id>/jobs/<job_id>", methods=["DELETE"])
def api_farmbot_job_delete(farmbot_id, job_id):
    ok = dash.delete_farmbot_job(farmbot_id, job_id)
    if not ok:
        return jsonify({"error": "Warteschlangen-Eintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


@app.route("/api/farmbots/<farmbot_id>/jobs/reorder", methods=["POST"])
def api_farmbot_jobs_reorder(farmbot_id):
    """v2.7.0: setzt eine vollstaendig neue, haendisch vom Nutzer
    gewaehlte Reihenfolge, Body {"order": [job_id, ...]} - siehe
    PrintQueueStore.reorder() fuer die Validierung. Diese manuelle
    Reihenfolge bleibt bestehen, bis der naechste Auftrag hinzugefuegt
    wird - DANACH wird automatisch wieder neu sortiert (siehe
    DashboardApp.add_farmbot_job()/_reorder_farmbot_queue())."""
    data = request.get_json(force=True) or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "order (Liste von job_ids) fehlt."}), 400
    ok = dash.reorder_farmbot_queue(farmbot_id, order)
    if not ok:
        return jsonify({
            "error": "Reihenfolge passt nicht zur aktuellen Warteschlange (evtl. zwischenzeitlich "
                     "geaendert) - bitte Ansicht neu laden."
        }), 409
    return jsonify({"ok": True})


@app.route("/api/farmbots/<farmbot_id>/pick", methods=["POST"])
def api_farmbot_pick(farmbot_id):
    """Ermittelt OHNE Seiteneffekt den naechsten Auftrag + einen dazu
    passenden, gerade freien Zieldrucker (siehe DashboardApp.
    pick_farmbot_job()) - fuer den 'Naechsten Druck starten'-Knopf.
    Body optional {"exclude_printer_ids": [...]}, genutzt, wenn der
    Nutzer im Kamera-Dialog 'anderer Drucker' waehlt."""
    data = request.get_json(force=True) or {}
    exclude = data.get("exclude_printer_ids") or []
    ok, err, result = dash.pick_farmbot_job(farmbot_id, exclude_printer_ids=exclude)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, **result})


@app.route("/api/farmbots/<farmbot_id>/assign", methods=["POST"])
def api_farmbot_assign(farmbot_id):
    """Fuehrt das Ergebnis von /pick tatsaechlich aus (siehe DashboardApp.
    assign_farmbot_job()), Body {"job_id": "...", "printer_id": "..."}.
    Bei Bambu-Druckern liefert die Antwort dieselben Felder wie
    /print/prepare (job_id, filename, filaments, ams_trays,
    total_filaments) - das Frontend oeffnet darauf denselben bestehenden
    AMS-Zuordnungsdialog und bestaetigt ueber den bestehenden Endpunkt
    POST /api/printers/<printer_id>/print/confirm; bei Ultimaker wurde der
    Druck bereits gestartet, Fortschritt ueber den bestehenden Endpunkt
    GET /api/printers/<printer_id>/print/progress/<job_id>."""
    data = request.get_json(force=True) or {}
    job_id = data.get("job_id")
    printer_id = data.get("printer_id")
    if not job_id or not printer_id:
        return jsonify({"error": "job_id und printer_id sind Pflichtfelder."}), 400
    ok, err, result = dash.assign_farmbot_job(farmbot_id, job_id, printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "printer_id": printer_id, **result})


# ----------------------------------------------------------------------
# v2.14.0/v2.14.1: Selbst-Update aus dem GitHub-Repo (Update-Button in den
# Einstellungen)
# ----------------------------------------------------------------------
# Quelle: oeffentliches Repo, Standard-Branch "main".
#  - Quellcode-Betrieb: app.py (Pflicht) + ftps_upload_helper.py (optional)
#    von raw.githubusercontent.com, compile()-Pruefung, .bak, os.replace.
#  - EXE-/Binary-Betrieb (v2.14.1, PyInstaller): das Release-Asset
#    "DruckerDashboard-v<ver>-windows.zip" bzw. "-macos-arm64.zip" (Namen
#    laut .github/workflows/build-exe.yml, Tag "v<ver>") wird geladen;
#    laufende EXE wird umbenannt (<name>.old - unter Windows ist Umbenennen
#    einer laufenden EXE erlaubt, Ueberschreiben nicht), die neue EXE an
#    ihre Stelle geschrieben, FtpsUploadHelper ebenso, ffmpeg bleibt
#    unberuehrt. Danach Neustart; <name>.old wird beim naechsten Start
#    entfernt. Existiert das Release-Asset noch nicht (GitHub Actions baut
#    noch), meldet der Button "Release noch nicht verfuegbar".
# Es wird ausschliesslich von diesem einen Repo geladen. Nicht an echter
# Hardware/echtem Release getestet.
UPDATE_REPO = "Scorch1262/BambuLab-MQTT-Dashboard-MK6"
UPDATE_BRANCH = "main"
UPDATE_RAW_BASE = f"https://raw.githubusercontent.com/{UPDATE_REPO}/{UPDATE_BRANCH}/"
UPDATE_FILES = (("app.py", True), ("ftps_upload_helper.py", False))  # (Name, Pflicht)
_update_lock = threading.Lock()
_update_state = {"state": "idle", "message": "", "version": None}


def _parse_semver(v):
    try:
        return tuple(int(x) for x in str(v).strip().lstrip("vV").split(".")[:3])
    except Exception:
        return None


def _update_fetch(name, timeout=30):
    req = urllib.request.Request(UPDATE_RAW_BASE + name,
                                 headers={"User-Agent": "mk6-dashboard-updater", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _update_remote_version(app_src: bytes):
    m = re.search(rb'^APP_VERSION\s*=\s*"([0-9]+\.[0-9]+\.[0-9]+)"', app_src, re.M)
    return m.group(1).decode() if m else None


def _release_asset_suffix():
    """Release-Asset-Suffix der laufenden Plattform (siehe build-exe.yml)
    oder None, wenn es fuer diese Plattform kein Asset gibt."""
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos-arm64"
    return None


def _release_asset_url(version):
    suf = _release_asset_suffix()
    if not suf:
        return None
    return (f"https://github.com/{UPDATE_REPO}/releases/download/v{version}/"
            f"DruckerDashboard-v{version}-{suf}.zip")


def _release_asset_exists(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "mk6-dashboard-updater"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return 200 <= r.status < 300
    except Exception:
        return False


def update_check():
    """Liefert dict(current, latest, available, can_update, frozen, reason)."""
    frozen = bool(getattr(sys, "frozen", False))
    info = {"current": APP_VERSION, "latest": None, "available": False,
            "can_update": True, "frozen": frozen, "reason": None}
    src = _update_fetch("app.py")
    latest = _update_remote_version(src)
    info["latest"] = latest
    a, b = _parse_semver(latest), _parse_semver(APP_VERSION)
    info["available"] = bool(a and b and a > b)
    if frozen and info["available"]:
        url = _release_asset_url(latest)
        if not url:
            info["can_update"] = False
            info["reason"] = "platform"
        elif not _release_asset_exists(url):
            info["can_update"] = False
            info["reason"] = "release_pending"
    return info


def _update_apply_source(new_ver, downloaded):
    base = base_dir()
    for name, data in downloaded.items():
        path = os.path.join(base, name)
        if os.path.exists(path):
            shutil.copy2(path, path + ".bak")
        tmp = path + ".new"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)


def _update_apply_frozen(new_ver):
    """Laedt das Release-Zip und tauscht die laufende EXE/Binary aus."""
    url = _release_asset_url(new_ver)
    if not url:
        raise RuntimeError("Fuer diese Plattform gibt es kein Release-Paket.")
    if not _release_asset_exists(url):
        raise RuntimeError("Das Release fuer diese Version ist noch nicht verfuegbar (GitHub Actions baut noch) - bitte spaeter erneut versuchen.")
    exe_path = os.path.abspath(sys.executable)
    base = os.path.dirname(exe_path)
    is_win = sys.platform.startswith("win")
    main_name = "DruckerDashboard.exe" if is_win else "DruckerDashboard"
    helper_name = "FtpsUploadHelper.exe" if is_win else "FtpsUploadHelper"
    tmpdir = tempfile.mkdtemp(prefix="mk6_update_")
    try:
        zpath = os.path.join(tmpdir, "pkg.zip")
        req = urllib.request.Request(url, headers={"User-Agent": "mk6-dashboard-updater"})
        with urllib.request.urlopen(req, timeout=60) as r, open(zpath, "wb") as f:
            shutil.copyfileobj(r, f, 1024 * 256)
        with zipfile.ZipFile(zpath) as z:
            if z.testzip() is not None:
                raise RuntimeError("Heruntergeladenes Paket ist beschaedigt.")
            names = {os.path.basename(n): n for n in z.namelist()}
            if main_name not in names:
                raise RuntimeError(f"{main_name} fehlt im Release-Paket.")
            staged = {}
            for nm in (main_name, helper_name):
                if nm in names:
                    out = os.path.join(tmpdir, "new_" + nm)
                    with z.open(names[nm]) as src, open(out, "wb") as dst:
                        shutil.copyfileobj(src, dst, 1024 * 256)
                    staged[nm] = out
        if is_win:
            with open(staged[main_name], "rb") as f:
                if f.read(2) != b"MZ":
                    raise RuntimeError("Heruntergeladene EXE ist ungueltig.")
        for nm, src_path in staged.items():
            target = exe_path if nm == main_name else os.path.join(base, nm)
            old = target + ".old"
            if os.path.exists(old):
                try:
                    os.remove(old)
                except OSError:
                    pass
            if os.path.exists(target):
                os.replace(target, old)          # Umbenennen geht auch bei laufender EXE
            try:
                shutil.copy2(src_path, target)
                if not is_win:
                    os.chmod(target, 0o755)
            except Exception:
                if os.path.exists(old) and not os.path.exists(target):
                    os.replace(old, target)      # Rollback
                raise
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def update_apply():
    """Laedt, validiert und ersetzt die Dateien. Gibt (ok, meldung, neue_version)."""
    frozen = bool(getattr(sys, "frozen", False))
    with _update_lock:
        try:
            src = _update_fetch("app.py")
        except Exception as e:
            return False, f"download: {e}", None
        new_ver = _update_remote_version(src)
        a, b = _parse_semver(new_ver), _parse_semver(APP_VERSION)
        if not a:
            return False, "no_version", None
        if not (a > b):
            return False, "up_to_date", new_ver
        if frozen:
            try:
                _update_apply_frozen(new_ver)
            except Exception as e:
                return False, str(e), None
            return True, "ok", new_ver
        downloaded = {}
        for name, required in UPDATE_FILES:
            try:
                data = src if name == "app.py" else _update_fetch(name)
            except Exception as e:
                if required:
                    return False, f"download: {e}", None
                continue
            try:
                compile(data, name, "exec")
            except SyntaxError as e:
                return False, f"syntax {name}: {e}", None
            downloaded[name] = data
        try:
            _update_apply_source(new_ver, downloaded)
        except Exception as e:
            return False, f"write: {e}", None
        return True, "ok", new_ver


def _cleanup_old_binaries():
    """Entfernt nach einem EXE-Update uebrig gebliebene <name>.old-Dateien."""
    if not getattr(sys, "frozen", False):
        return
    try:
        base = os.path.dirname(os.path.abspath(sys.executable))
        for fn in os.listdir(base):
            if fn.endswith(".old") and fn.startswith(("DruckerDashboard", "FtpsUploadHelper")):
                try:
                    os.remove(os.path.join(base, fn))
                except OSError:
                    pass
    except Exception:
        pass


def _restart_process():
    """Startet den Prozess neu (nach kurzer Pause, damit die HTTP-Antwort
    noch rausgeht). Quellcode: os.execv. EXE: PyInstaller-onefile-Programme
    muessen mit PYINSTALLER_RESET_ENVIRONMENT=1 gestartet werden, sonst
    nutzt der Kindprozess das temporaere Entpackverzeichnis des
    beendeten Elternprozesses."""
    time.sleep(1.5)
    try:
        if getattr(sys, "frozen", False):
            env = dict(os.environ)
            env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
            exe = os.path.abspath(sys.executable)
            if sys.platform.startswith("win"):
                # Neuer Prozess startet nach 3 s (Elternprozess ist dann
                # beendet und hat seinen Port freigegeben).
                subprocess.Popen(
                    ["cmd", "/c", "timeout /t 3 /nobreak >nul & start \"\" \"" + exe + "\""],
                    env=env, cwd=os.path.dirname(exe),
                    creationflags=0x00000008 | 0x00000200, close_fds=True)  # DETACHED|NEW_GROUP
                os._exit(0)
            os.execve(exe, [exe] + sys.argv[1:], env)
        else:
            if not sys.platform.startswith("win"):
                # v2.31.0: Werkzeug legt den Listen-Socket vererbbar an - nach execv blieb er offen und blockierte den Port
                # ("Address already in use"). Alle Dateideskriptoren ab 3 vor dem Neustart schliessen.
                try:
                    sys.stdout.flush(); sys.stderr.flush()
                except Exception:
                    pass
                os.closerange(3, 65536)
            os.execv(sys.executable, [sys.executable] + sys.argv)
    except Exception as e:
        print(f"Neustart nach Update fehlgeschlagen: {e} - bitte Dashboard manuell neu starten.")


def _update_worker():
    ok, msg, ver = update_apply()
    if ok:
        _update_state.update({"state": "restarting", "message": "", "version": ver})
        _restart_process()
    else:
        _update_state.update({"state": "error", "message": msg, "version": ver})


@app.route("/api/update/check", methods=["GET"])
def api_update_check():
    try:
        return jsonify(update_check())
    except Exception as e:
        return jsonify({"error": f"GitHub nicht erreichbar: {e}"}), 502


@app.route("/api/update/apply", methods=["POST"])
def api_update_apply():
    """Startet das Update im Hintergrund (EXE-Download kann dauern);
    Fortschritt/Ergebnis per GET /api/update/status."""
    if _update_state["state"] in ("running", "restarting"):
        return jsonify({"ok": True, "state": _update_state["state"]})
    _update_state.update({"state": "running", "message": "", "version": None})
    threading.Thread(target=_update_worker, daemon=True).start()
    return jsonify({"ok": True, "state": "running"})


@app.route("/api/update/status", methods=["GET"])
def api_update_status():
    return jsonify(dict(_update_state))


@app.route("/api/log", methods=["GET"])
def api_log():
    """v2.15.0: Log-Zeilen seit Laufnummer ?since=<n> (Standard 0)."""
    try:
        since = int(request.args.get("since", "0"))
    except ValueError:
        since = 0
    lines, last = LOG_BUFFER.since(since)
    return jsonify({"lines": lines, "last": last})


@app.route("/api/log/clear", methods=["POST"])
def api_log_clear():
    LOG_BUFFER.clear()
    return jsonify({"ok": True})


BOOT_ID = uuid.uuid4().hex[:12]  # v2.31.0: aendert sich bei jedem Prozessstart (Erkennung eines Neustarts im Browser)


@app.route("/api/version", methods=["GET"])
def api_version():
    return jsonify({"version": APP_VERSION, "boot": BOOT_ID})


@app.route("/api/restart", methods=["POST"])
def api_restart():
    """v2.31.0: Dienst neu starten (Button in den Einstellungen) - gleicher Mechanismus wie nach einem Update."""
    print("Neustart ueber die Einstellungen angefordert.")
    threading.Thread(target=_restart_process, daemon=True).start()
    return jsonify({"ok": True})


@app.route("/camera/<printer_id>")
def camera_stream(printer_id):
    pcfg = dash.get_printer_cfg(printer_id)
    if not pcfg:
        return "Drucker nicht gefunden", 404
    ptype = pcfg.get("type", "bambu")

    if ptype == "bambu":
        bambu_family = pcfg.get("bambu_family", "x1")
        if bambu_family in BAMBU_RTSPS_CAMERA_FAMILIES:
            # v2.2.22: X1/P1/P2/H2/X2 - RTSPS ueber FFmpeg, siehe
            # bambu_rtsp_mjpeg_generator() fuer die vollstaendige
            # Quellenlage/Begruendung der einzelnen Schritte unten.
            conn = dash.connections.get(printer_id)
            rtsp_status = conn.status.get("ipcam_rtsp_url") if conn else None
            if rtsp_status == "disable":
                return ("Kamera-Livestream ist am Drucker nicht aktiviert. Bitte "
                        "zusaetzlich zum Developer Mode am Drucker-Display die "
                        "separate Einstellung \"LAN Only Liveview\" (teils auch "
                        "\"LAN Mode Liveview\" genannt) aktivieren - siehe README."), 409
            if rtsp_status is None:
                return ("Kamera-Status noch nicht bekannt (noch kein vollstaendiger "
                        "MQTT-Report vom Drucker empfangen). Bitte kurz warten und "
                        "erneut versuchen."), 503
            ffmpeg_path = _find_ffmpeg_binary()
            if not ffmpeg_path:
                return ("FFmpeg wurde nicht gefunden (weder neben dem Programm noch "
                        "ueber PATH). Der Kamera-Stream dieser Druckerfamilie "
                        "braucht FFmpeg - siehe README."), 500
            try:
                gen = bambu_rtsp_mjpeg_generator(pcfg["ip"], pcfg["access_code"], ffmpeg_path)
                # v2.2.26: boundary jetzt "frame" statt "ffserver" - der
                # Generator verpackt die Bilder seit v2.2.26 selbst im
                # selben Format wie bambu_mjpeg_generator() (A1-Kamera),
                # nicht mehr im (browserinkompatiblen) Rohformat von
                # FFmpegs "-f mpjpeg"-Muxer. Siehe ausfuehrliche Begruendung
                # in bambu_rtsp_mjpeg_generator().
                return Response(gen, mimetype="multipart/x-mixed-replace; boundary=frame")
            except Exception as e:
                return f"Kamera nicht erreichbar: {e}", 502
        try:
            gen = bambu_mjpeg_generator(pcfg["ip"], pcfg["access_code"], int(pcfg.get("camera_port", 6000)))
            return Response(gen, mimetype="multipart/x-mixed-replace; boundary=frame")
        except Exception as e:
            return f"Kamera nicht erreichbar: {e}", 502

    elif ptype == "octoprint":
        webcam_url = pcfg.get("webcam_url") or f"http://{pcfg['ip']}:8080/webcam/?action=stream"
        return redirect(webcam_url)

    elif ptype in CREALITY_TYPES:
        # Crowsnest (der bei Klipper/Moonraker-Setups uebliche Webcam-Dienst)
        # stellt seinen MJPEG-Stream typischerweise unter diesem Pfad bereit.
        webcam_url = pcfg.get("webcam_url") or f"http://{pcfg['ip']}/webcam/?action=stream"
        return redirect(webcam_url)

    elif ptype == "ultimaker":
        # Bei allen netzwerkfaehigen Ultimaker-Modellen mit eingebauter
        # Kamera (UM3, S-Serie) liefert der integrierte mjpg-streamer den
        # Stream ueblicherweise unter diesem Pfad.
        webcam_url = pcfg.get("webcam_url") or f"http://{pcfg['ip']}:8080/?action=stream"
        return redirect(webcam_url)

    else:
        return "Kamera-Funktion ist fuer diesen Druckertyp nicht verfuegbar.", 400


# ----------------------------------------------------------------------
# v2.17.0: App-Symbol fuer "Zum Home-Bildschirm" (iPad/iPhone/Android) und
# Browser-Tab. Eigene Grafik (3D-Drucker-Symbol in den Dashboard-Farben,
# 1024px-Vorlage auf 180/192/512/32 px verkleinert) als Base64 eingebettet,
# damit das Dashboard eine einzelne Datei bleibt. Ohne Transparenz, weil iOS
# transparente Flaechen schwarz fuellt und die Rundung selbst anwendet.
# ----------------------------------------------------------------------
import base64 as _b64
_APP_ICONS = {
    180: _b64.b64decode("iVBORw0KGgoAAAANSUhEUgAAALQAAAC0CAIAAACyr5FlAAAPTUlEQVR42u2da5BUx3XHz+nu+5g7r91ZBhYBWvGQsGSV5ZKjoCjGZRvKSVlUPqTilIVfshV9cRJJSaUsh6pEiStKUqnIrooUu8qWhZUgK6pA6UUMxA6CBCVGgAggyYsUsUIrWO2b2Z3nvd198mEQBnZ5DzO7c8+/9tPW7sydnl+fc/r0Od04f+FiYLGmk+AhYDEcLIaDxXCwGA4Ww8FiOFgMB4vhYDEcLIaDxWI4WAwHi+FgMRwshoPFcLAYDhbDwWI4WAwHi8VwsC4oRUQ8Ciy2HCyGg8VwsBgOFsPBYjhYDAerHaRmyHMggBCAgDH/PgjIEsyQ3FPr4RAIiBhqW66RsRBzPARCQqGvEAAMxRgOBBACizUbGrswq1Yt82/Ku4s7HACKn8EAQByY1L3D4d5j1b6xCBCynrDQSiuiWjhFLMFY2axY6N/7q9nVS4O5WYdDICCYKOpdR6uP7z3x72+VEw56Co1t0eztXnBd899VIlQ1CcR1n8z94R2d0kUIyRqysd/oQUApAVwBFp45MLFu6/BIxWY8jGwL/G0L4JAI5Yi6AvnPn+u+fVmSKsZaEoiIwKq7GGsBEUQg+gbDLz0zcGCw1uFLbanNl7ICITSQ9sSzX7jm9qVBVNQIIAWTcUYoJgUIhKhoFs9xnv3yghvzbrFmJcYgz1HW9rE78zf3JKKScSRDcU45EnXF5jNq/W93ew5qarZnkalMR/PeTMB4xX7lo5k/XtWlmYyLmbsCdUjdedcjePFwKeViM31LU2MOIlASXv69RdfOcSkigdP/DcXVm0zrWwmAEEJNH/9Bf9945ClsWtSummg2cLxiPvfhVM88z1SMnA4NY0kqgSKmgaiJSIppoDGG/JT8nQ+nHto+FjhCN4uOpuY5iOCzN6QIp7cNBCAT8kRBj5aNFBCfVS0iGAspV8zrciC0U0cHEcnQbyxL/v2ucdNEv6KaZjONpYwvbr3GQ0NiigG1BMLB7+4a/87L48XQSoyXcyEAR+AXb8n8xeou9cGInbHDoOnGvLMgo45Nak82KfJQTZscoaEFaTU/LcHQWWwYAumJnW+W/ujfhjO+UAI0xS7gCA399Y7R6zrUvb/eqStGneZ2EYAseJ7s6XD6xiO/WYF8k6rPqe44FfhqGptARCDgxd6iEJRQEBqK4TJGCkj74sXDxXtv75hqWYlASAwcMJaImtQy0NSY4/yb0QKBCOoGM4YLFiKwROc3Ck3OkfJO18zbnuVKMBZwmSCL4WAxHCyGg8ViOFgMBwtmc98KfLBnfa6d68a9CczMTATiyY/PcEwjQxAZiixdlWJJFACIVl/ht0tCAQBQ4+vBLUJkaEZtKs0gOJIOdgUyl7gKlbQo0NTQhCaVA3EFH5msrIwRClKJhvMhEZTEjCcYjjMfQiDU7IOf6Lr/jk6BSI3dsRACo4rOLJq4ZW2Yv4mkc5mlIghA5I71pV97xh08SE4KyDTQBSIAESmJoKevkYux5SAIXAw81XhvEpVp/k0jq/8qCOakovIVPqWdt4BuWJH6z79RfS+Bm74K/oXAsuWYbpI3eNsRAUiT8IZXPBA6WVEcNeKKP29YIOkP3Xbf3KE3ZWkYLtsOnaerid3K9AsJbLjZKIWLfk3nlsqoCNJpxGsqNFUb5Ko9H08dehqUB2A4zwGzssCKjE53k5ANXnSCNen5nOdoailD4wucCMhejZmNZI2l+kM3o0Eh9m5FIIqGjjUiWHSkuEorLOEgKIQG1jRivaCSGI6zx2W8pCdDKxo4cdDaSijLpuErQ4FQqNmxkVAkIiDTwDLKhMJ8UjIcv5S2pAL5d9uGH3ulMCdoWBJMSjk2Nva1r409/Fk5VgbZoDE3FnK+XP+L4rpH38nlcsaYRiXBCjW7akmw8YsLbDQjUh0zyK1ogpq2NY0Ng4Owpu1VSkgbW39aaxp0tIpEqGkbGordwfgEcKGKekQAASQat4Kqv9TVa4+qvz41+GnPt54nOjmMbdiacFEMNW64G72SmN1Py3kOFsPBYjhYDAeL4WAxHCyGg8VwsBgOaOcTtxp//B4RxeFYXdHWx6GQ4zi9vb1RFDbwZa21Qog33ni97floZzistclkcs+evTt37szn82EY2jN1wS0KIjrrX8Iw7Ozs7O3t3bJlazKZtNYCV4LNaj344Dc7OztXrFhRrVZPdze1WjWK9LkMABFJKX3fP/03vu/39fXdf/8DY2NjqVSK4ZjdnsX3/aGhobVrv7B27V0rV670fd9ai4ha68WLF8+ZMyeKIpzmgDaSUpbL5Vdf3S+lIAJEMMbu27dvw4YNx48fT6fTjarkYDha6Vx834+i6NFHH/v+938ghAAAIcTExMSaNWueeOKHYRhOhcNam81mH3nkkW9/+zudnZ11DoioWq0mk8l0OtX2ZMTFrdRDyFwud3opRD4/56WXXtq7d99tt/1KsVisQ3PKbHie19/fv3Hjxlwup5RS6uRABUFgbcMKfDggnSn+xRhTD0I/QATDMHz66aellGdFpvVI9tlnn3v//UHHcU7/L2MMxebg7fgmwYwx6XR68+bNhw4dOn3dUV8ADw4ObtiwIZFItHfIyXDAeSqQJyYmNm3a5HneKXtgrU2lUtu2bevr6/N9n2J87Vys4bDWptPpjRs3nc6BlLJYLD755D+5rkvxvpAw1nCc8iDPP//CB5GmSaVSO3fufO211+q/ifP4NLn6HM7X1kp0KvJrpvFIJBJPPfXjtWvvSiQSURRprZ94Yn39GZr5JBdRoA+nas+b81xx35WtZ0GOHHl769ZtQRAEQWLPnj2vvPJKKhWLTAbDcWE+XNddv359oVBwHPfxx39YrVZPT3swHLGOPJLJ5MGDB/ft29ff3799+/Y4pMY5Q3oJfAghfvSjJ7u7u0ul0ql8OcPBOpnb2LVrFwBkMhkmg+GAqTmxJq9QGI7Z5Fx4EDggZTEcLIaDxXCwGA4Ww8FiOFjAeY5ZNB3w8jrV6NRd6gwHtGnjLFUjU4ku+QR+AnSVCFyIU6JMxcpmUCXyl3cnVyyhyFwCHxbQlZVfDJT39KHvxIcPFSObERrVne353pfdni6KLuWSJSIQaCtR31ceL+8/KgI3Jv4lPnAAhZF7bZfKp6Nj43CJp+WTNs68bOJD3aXdb2PSI2A42ooNkI7Sw5MUamd+B116yxoqGR47IR2JAMRupZ3IMIYqKLwjQ+9+41/Tn77R1jSKi7/YDYSnygf6J15+K3QcFRlXYhwCj1jAQQAC4R/vnHv7kpQuTGLv/wBe8vynBMo/WNo3WrvvxcHxilECiVsTmlZ3T1en8F4KPFE1v/Wh9N0ru6BmYZ53mTfJEYC2N14X7H638vCOkXxSNfb+20sYIojlwfhXj82sLwDAhCTF5ZcAakMqQZ0JGYPzwOICByHClsPFg0fKN8z1wogu76slAEAYGKz++EAhJplS1e55LyjW7Ee7/e6seuy/x5bmXbKX71VQwEBBX5N1sr78eX8l4bR5WKram4xSRLctTGz+ak8yEKAJNF3R1bVUv3IegeCef3nvqQMTHb407QuIaO8ttkpoV/YEQVKWJ7UOrSEw5gp+CHRky0VtBH7m+mRkqb2DjzZ3K1LAcNmgI4JANurCVmUJfDFcMsgxBzT3tGHEhp39agiyvnrujclbt4/cfI1ndQOuXLQEKHFgQj/68/GMLy1Box4XEWbaqbdqBnEhhDHGGDQNXQxUDH39+WNKNPhqSF+hK/GSNncvmMc1xiIKQAFgGI5fXkYNOgzLk56fSCbdqKFn9SFCB2L9hLjGrY3RNvqQDIkQShtWSxCVARMAluEAQKGisu5Y8vlv3Le2e3nSlTaujWeGoDBwtDrygn/8VXCTQDbecKAAXY26lo2s/tvrs3MwqtgYtyQi0LU9PaO1O7p2fMs/uqvlfMwAy0F24ta7TZCzhVGSCiHWomoV3WThY/d4A/uRTONc4ayDAxFMZJNzw64bRFQGpRBizgagVKCrOjU/yi11Bw+BE7TQeIjWt7YLBcgdElOmjXBaXlQkZswl5awpZc3A6XNE7q2a1sHEHg5E1DU0IcNwxqiQwajccm+rWhtvgHBEcdgb2F9cvgaLQ4QKYxySEgBaA0GHN/S6M/oWSD/eS1kiUF52//qoc7Gz8GZpa9YCxhIQAhBAJN3y6EDH7seALCC2toFKtX5MpIOl0fz2P30OPhnOuznjO7rdt8LPVSIfEUy+9+ZduENNHm/tInYGJcGM9BTWel/43rotY/mcF5k4Ll4cgcMT0dpbgi/dc72WCUU2LtXnlkAJGCnp0ZKZ1+GQPsM2SCAK8eufXvJ8n9jdX3bi0RUypbMGFs3zH1qzmMgRZ+7K1lsrbGiPFSKFcBF3ns4qy0EASsBoWb89Hs7rcik6o1wPEchQ1sNtX120fu+J/kLkCIzRwY+IxlLWF3d/rHNRTlFozqo7IQJUOHgiercQNbOfSjWzaK+q6af/V7pjeZrg7A10RCBNWV8+sCof3+VKaGm64nhLhI7cdbQ8VNS5QJlmbU6qJu5HU8IRm3uL6z5lpMCp5RV1+2FKOrZsCMRpa9UQAIk2vT5x5ZVsMxQOIki64n8HqpsOFT6/IqeLWkmcmiyNdaJj+qozkr7c31f6yeFixpemiTUNTc3BWaLAwT//2fDoeChdYXlH5SJmFAg0hv5k65A21ORda9Hkj5pw8J0T0e8/N4AKCYH5OP9waSKZVN/aNrTjSCnjS9vcIF0GyUxzjQckXbHveGWkoO/8SAYBtCFE9iXTeBMhUKbUP/x0+KH/GO5MyOZnf5oNxyk+/uud8uvHq59YmsxkHNSkLVG9sSTOmBAQgCFCQBHISkTffOH9h3eMZLzW7MBh19wFLXljJXCsbK7rdP5sVf53P5L1AgmGwFCsPY1AkAgSIbRbDhf/8mdDe96rdAWSWnTMVMvgqPNR0bYc2lvm+7+5PL16WfL6nJsPJMS1vHi8Yt85Ee7sK/+kd3J3f0UgpD2pWzdbWgnHyXI4xHJoy5H1FOYSsitQMfUoiIWqGS2Z+lCkXFF3wa38dloLxylrKhAtkbYQxdatECgBSqJEtEQzYRhmxDS1BPVFmkRQMW5OIDq5fAXulT3HuVi8jOXzOVgMB4vhYDEcLIaDxWI4WAwHi+FgwWxsTWCx5WAxHCyGg8VwsFgMB4vhYDEcLIaDxXCwGA4Ww8FiOFgMB4vhYLEYDhbDwWI4WAwHi+FgMRwshoM1q/X/sYuWcr0R+TsAAAAASUVORK5CYII="),
    192: _b64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAIAAADdvvtQAAAQAklEQVR42u2da5BVVXaA11p7n3Puuff2vf2yaRBh8DEjkzGKI5NA6cTJjMZHKlHz1DHzw0olmRpN6ZRF/qQoUxMrlXmkKpXKw4gZlSkVBketKdRoooZJBYSeQRRHYFRAGnsa6L63L30f57H3yo9GQGgamr6375GzvuKnnLoevrP22mvvtTfOnb8IBOFsIXkFgggkiECCCCSIQIIgAgkikCACCSKQIIhAgggkiECCCCQIIpAgAgkikCACCYIIJIhAgggkiECCCCQIIpAw22hmlrcgSAQSRCBBBBJEIEEQgQQRSBCBBBFIEKZEJ/A3IQICICLKv89HMLMFSGDRN0ECIQARAENgOIg5tiA18qM4BI7CjEZCNDZBIiVFIEUQWyjXrCKYX9SLupyLuhxFyAwpj0MMAAh7y9GeUrSnHAeR6fCUpzG2LAIdCzzlui149LUrC7+7OP9r8zPdWQUa0+7O8cRcbditQ8H6neNPbx8frMRdPgFA2y3C/vM/1c4cHsEyjDXsLYvzK7/Sc+lcDxggYjZs+cjnJwAAISIBOAQKh0bD724ordpSdjV6Cg2nVSBCiCxYyw9e1/vny7vAsgktABJJ6Jl8LLMMzKwdApeef+vwPT8+UKqbrIvGpk8gBGCA2PJjv9d/0xUFc9ggAok4ZzQjA8Osc/rtffVbf/DhaN14Gts1llEbw89YYP/p5r6briiElViR2DONMocmjMbjX5mfefKP5iKibd9UQ+ULnW1I3QlH6/auKwsrruuNqsZV4s5ZzFsxCuz8fq8D4bkd1bxLbQlCbRAIEUID/Xn1xB/OzRASg1QMz9ohE/HSBf6G3fX3S5GnkdMwjVcIpcCsuKarq8uJq7E+xdDFDFYcOVrpONU3ZgE9vG955x88NdSWskcbBIotdPrqtsV5jiydIvhYC+Sg0igTeUAAwzZkmixfJQIO7bWLspf0uB+MRZ7GWa5S69nPncdDu3yBf2GvAxFP+mFZBvJpeCTacSjUqV/tjS3ML+iL5noQ2MntMuzn1bWL/Ie2hFmH4tk1aPYFwiCGy/s99CiuGn1SBLIM5OGqTeVvvTJSqhtC5NQvo/oO/dnS4t9c14uGcdK1DoAr53mW4dzPgRgAET7T6076/2oZyMG39jXuf/6gJihkSJqOENAyPPjayJJ+77YlBVO3ik78JsHCJd2u76Cd9ZnYrPeFMTBz3jlF6sNMjnrxF9VGZPryOjSSAQEAaAVZB597Z/y2JYVTvdWciwTMs77loz0pxtRi4Edle+HYhJRPU2hty/jVNoGk7gOypVUQRCBBBBJEIEEEEkQgQRCBBBFIAOlMhZlvf5n40/qFJmxCnbjFReCJV5HMbXdJFCiy3Ai55nIre+eQEdGEyGZmhXFmINDuRyZBi7ouqxEHMYtAZ7DEwdCX05+b63X7qlUCIaGJ0ARxvt96BWA7k0dRXNeV/YzEOjOjR00pUKXBCzodkN74027yhYa56/PFuz5fbJmkBHHD5M4bu/KuoP9ydnIAdgZBCNEEzsgvilsfdQ7tACfXIoeOEJ64l0OS6FkOcQRxYDrmHbrhe7WLr2c3P7FDaUZDmPaC+UsP3vC9cN5VEFUBSWZhcC5v7wMo/fpfRh3zqD4K1jTlmdioMOnRZfdZvxtMlKrdBpSy8FOP+xYH/ZdRUAFymjaxIY1xLS7Ma1ywDOJ6qoIQpWt3qI2j4gJWbgsm3ggAUeenQAqJ5/ooZj+pDwepA01nB+eRna3N/Vhsa3fKMoOxExtym38SRTIPn9AJPMUENSqNLcmBkLIOllpmj6dR+QQetaSoaBkiFoFgys32rDz13LbKD7ZVihllmhouSKnxSvnqm8t3XkPVRpO/ZsvQ4dH6neM/fGwwX6xaY5r5ywnGQ756gX/PNV025ETFIZ20wQs0bh8O1r1R6cjr5lailVLjoxXnVxt3KRzn5v9yV+OukXDtG5V8jzZNFUgRjNcsMNzzG92csFMjZ7svjHmiFsNTDGEZB32fOjPUbIEIfMq5rWp1nRjCcj51Zsg0taNN0ZHOr9MWuZjhHO+NP8PhILZsLDd3CAPk2HJLj8jlFv1ygFb/cpnGCyKQIAIJIpAgiECCCCSIQIIIJAgiEJy4J/ET+XARKBForT+hDxeB2h97lFL7938YRVGLYs/g4GDaLupMkUDW2mw2u2XLlp07d+Xz+TiOm/VkY4zruiMjoy+//F+ZTMZaKwKdmyilarXaypUroyguFArWWvNxTpvEMMMJf8Vam8lkCoXCgw8++N577/m+n6pMKF1jtrU2n89v3Ljxjjtuf+CBBy699FLP847+eyNirVaL43iKYYgIOzo+1vQYx/Hg4OB3vvPdZ599tlAoNHcnkAiUOIwx+Xx+8+Ytt9xy65IlS/r6+oyJjzRVs12xYsXChQuDIDjZoYkUqtForFy5slwe01ozWyJ1+PDhrVu3lsvljo6OVA1eKRVoIg7lcjlr7aZNm44GDKXU+Fipp6f329/++3q9rpQ6+W8Vi8W1a9eueujhfPFYpCEi3/dTGHvSK9CEDQCQz+ePjzTZbPb555+/++5v9Pb2RlF0QhAiolqttmbN2s6e7gn/jtsHyOm0J+2V6BOSaKXU8PDwU0+tyWazJwxGxpiOjo6XXnp527Ztvu9HUXR8Es0pvtFDljJOnOevWbNmeHjYcRz42BkcGMfxY489inK7ogg0RTHQ87wPPti3fv36fD5/dFSamLtt2rRpYOCnuVwutaOVCHSGDrmPP766UqkcXZdgZqXo0UcfC4KASN6YCDTlKOb7/o4dO1555dWJYDMxrr355vYNGzZ0dHRI+ElEXxhPfWUPH6Ndy/Xf//5/3HjjDURkjMlkMqtXP14qlbq7u9siEDMyn+Y6p6MvLBX3hSW/Wj0w8NPXX389l8u5rrt79+4XX/xPCT8iEJzxuYcYRdGqVaviOM5ms6tXrx4aGnJdV96MCARnvtzx2mv/s2vXrmq1+swzz8jkSyrRMN11+3K5vG7d0xdffNGePXt7enpEIBFoekGoUCisW7fOcZx0rpKKQDM/lYfq9XqtVtNas1w/LgKdnUPp3CovAoF0WcgsTBCBBBFIEEQgQQQSRCBBBBIEkDrQSXfawgyOJBaBUg2CrQZgeXp3u0z8x4jku0CtvrRZBIIEV5pjzl21iHyHpxtLEMFybdsHHBnUlFqH0isQEplqY8691/fd/WXbiBBxGndQMDAz+e7Yj9/Yt2KtDGGpjD7Wku8WvvJZWwttLcTpXofMEDei/NWXOHM7o/0ldDWkcuEsxREIgZgVgM5ojg1MVyDL4BCERrE1iCwRKG32xIyV0YZ56Cdz7r+BjUXAaV2jxJYp44w+uWn43ZFsh+en8LbL1ApECPWI5xXUH1/eB3vfdf/2ccw4056QI4DhYKisvnjeln2N7cONnEspnNS3pS/MnqbF6bjOsBZM2yFmyHv4ozvOX7woB4YhMmebviC4BUColKMvrdr77kiY0dgKh5iBLZ/B6WlyX9isDF6NkBef5y2ek4nGIkAAwLO/QD6KjYFCQV85N/PWUOA7lLZUOo1DmKMwNAwEjq9mXr9xGMChesyOQsmBUkFoePPe6l+tH75zaSdEM7rDlhnQwQ3vVte8OYaENn1JkE5b+lwN7U2fzi9dmK3WzSs7xpty3E+pbr71W3P2jgRPvFlxUxaHdKrsGQ/tNQuzP/zaAtAICGChOetYhGAZNDl68KHNpS5fm9SEolQJhEHMl/V7hrAxFjU3ZYksu3l91bzMP1tAiUDnJAygCA5UjXIwl1XQ1MPqXMuQUQeqBiUHOlcxlgueWr9z/F//++CyC3Mc2WYpxACo8P2R8F9eLxUyZOSk+nb3gypFRESt2CRhGe5/8aCrDzX9yZFhT6OrFENzoxsQIRGTUpC84VEnbn8XQH28HB4+XAM3ak0qqhGad9HKxzLpMIKgBT9YETaqcXXMAs8BpInkXwSapEhMHEFES2/66iN3LukrZmNjW2pqC7KslqAIDzcMDG23+L9kSuAkaOlWJ2lvqUHXP/TFv75q0XIPQzlQ5YTwFtONB395a88rK3XlQ9BeQhzSydkgCOH42Bf+or5gOY0N10EhIjPIud7HSt4cQ9fC8rJ7e19akZwVN52U8GNCm5/TuGC5apSBHCXiTFYrgEYl6Pts1LvYOfA2OJkkaERJSZ3Z2EyndXIgYWfqUESOyfYCm4TMyChRu5RT3SAzjRdlpDNVkNbmVuTRIIPXmbwoJQKdVEAhRfVRCg8DEsjBclPIY0JVHQZSCRnudVIWOsml6kF/z4bK5V+l8QNWxtaT1WEDuV5/30bn0E5QmYR8ZjpBGbSTLbzxeJzvh0//ZoaMsSy3ux1XpecYdLjv7c6N/whIspQxaRAiNlHPxr97+uUXBjuXzOls6VLGJwlFON4w/OFbf9o5gPUaOJ4sZUxebbWgyFG1bS/c+8TDxaITW5a0GpgdTeVy+M1re+j2i2Pl6iT1MLahL8xafr8UTiqGIuC6uX3ZBU/u4hd2HvYdsqlPqBGxHtvFFxVX3LiIIzh5i4tlJsIPylE9sr5W8ey+MT37B6oQ4jsHApgsxUEAZtBg194x7983jQ4M1l2FaR7GECAyvKjbvXt5z5w88ql6SAh+fjBoy0bs2RbIAuRcfH1ffWwsLmaJT9pBjAhgOK/xm1/uk/n8sZcSWY540kmFQuTQvvp+1VU4+wF79iMQeBp3l6Kf7KnefEXR1ow6+ZtCYAu2FksCdPQ0IoWTT0ktAzr43i+DLYPtac5vRxLNqAj+bXPpty8rnkoRRJAF+TPZ/mYta1c9NFCqBLY3q+JZN6gNFQXDXPTUS+9Wf7S1rHIqNjJOnX2bgPbV9t21RwZKnRlqSw7UnpKUBc46eN8Lw/sPBjqjjBWHzqY7ABWGkf36c0ONmBW2Z2mD2rW/ztM0PB7/yZrB8cAqlyQOTTf2EAE5dM8zH27cVyt4ql3vT2VzhXZ9QDmHdhwMN++tXf+ZfKHgmNACyOrF6d+bYdYZFVj+xtP7Hx4on5fTcftCOPb0nd/G16EJyw2zsOj8w+/03/y5IliG0E6MaKLSiYdHAShEdBBc+tnu2r3PDf3fvlpvtp32tF+giYWeemRjw79/WeHry7q/MN9XGQUMYBlkJeNYVzYAIoT258PBIwOlRwfK9dgWPBW3O31sv0BH7xooN6yn8LK53pcuzF3en7moy1Wyp+Mjf/aUo3cOBK/urv5ssDEWmGJGaYQk5I2JEOhoKLLMtZCD2CKi70jwOUYjZmPZVZhzSROaxKwR6kTNLAAg52KHpxnAsgxhx0KQ7yACWmbLECep6qETOMv42Ncls/sjX1dC34VkGYIIJIhAgggkiECCIAIJIpAgAgkikCBA0vrCBIlAgiACCSKQIAIJIpAgAgmCCCSIQIIIJIhAgiACCSKQIAIJIpAgiECCCCSIQIIIJAgikCACCSKQIAIJgggkzIz/Bx/trJiWjOdPAAAAAElFTkSuQmCC"),
    512: _b64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAgAAAAIACAIAAAB7GkOtAAAmPklEQVR42u3de7ReZX3g8d/z7L3f++XkwsmFBIiJKKiA4KUEkEtASl3aCh0voO3U1natGQeto62rY1vtrGVntDKrrlVJE7WzLCczktRijVIJBHMCiUQC0QJhjSAJh4SccHLu573t/Ty/+eMkVEEgJO85Oe+7v5/lWv3DyuLs993Pdz/P3vt5zZJlKwQAkD6WQwAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAtFuoqhwFAGAGAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAAAQAAEAAAAAEAABAAAAA3STkEMxNhkOALqIcAgKAVxjxjQTm6MjfTFRFDWcOOv6LbVQ0tCYKjKqoqle+1QQAxwRGjDFNp+r1SNOpijWyrBoZhn9Il6w0j9X8c1NJYCQbmnxkrZHImsQrX3ACkOpxv+V0suXjRJdWw3wYfHJ1OQxMJjAfPr+cCa2qshaEjuZVbGQf3F/v318rFcJd+2r3DzRaiR6cSOblbWRNSAlO4fxs8elncRRme+i3oirjTe+czC/YS87MX/Kawo3nlvKRLVZCmb7wb3oR5V4AuoGqRFZCI0ak5sYSffiZxtYna/+8d+rZ8Xis4eflg2xonCodIAApGPob3ohc9/riJSsKHzin2FuJJGel7kU1cXpsfmAY/NFN8wBVFZUwMGJEIiuBTNX8rv31H/68tunRySeGW5WszYXWMRsgAF0pE5jhurMiV60qfmx1z5qVBYmsNLx4TbwG1vDwD1LyRNB0D8LATM8MRkbirz849rUHx54aiecXgulFIQ4UAegSoTVO9dCEe/frizdfNn/NyoIY0YZ3qoE1DPpIewlCK1k7Ohp/bffYl7ePjDX9acWg5WjAzK9JlCo9HIWZHv2P1FwuNJ+9csFX3tW7clHWN7zGaq1Yw+iPVD/6bI1YY9SLa/lCxq4+p/S203OHxpMHDzTLGWsNz8ERgM79fhsJjDlSc9esyt/ynkU3vr1Hm+pjHzDwA798plhjVCSp+9csyn7g3FIhYx94plGLNRta7gkQgM5jjXgvE03/W28obbzp9LMWZOJJF1rDkg/wUhOCwBrX8iLm0jeWL5gf/eBntfGmz4WGBHAPoMOe8W858aq3vW/Jr59b8k2vx27zAnhFidcwa8cb/j99e/D2RycWl8KY28LMADpo9Hdeb//g0ne+sezqLhBjGf2BVzGBNi7RfMb+1pvKjw82dx1oVLMBCSAAHbDyEztNvGy6cemaN5SSySS0PNEPnEgDvBdjzPXnlR8/RAMIgHTAIqZXSVQ2fXDpVc+P/gBO9OawejFGrj+v8vih5u5nm6WMpQH8HsDcvfyfbPlvvW/JVW8oxYz+QDvOKXUiTm+7aenVrymM1B2nFQGQufm8/1DN/fa5pavPLSVTLuJrCrStAWqt+fOr5keBiT07JBIAmWub/JgjNXfNyuLX3r8kafqAbyjQ1vPL1d3bVhY3vn/JZNNzQAiAzK2lf6+VnP3zK+eHgTFcoQAz0ICk5q4+t/TbbyhPxT7gfRoCMEeEgXl2MvmTS+a97XWlpOZ43h+YoQesfay3/mZvTy5oOM9pRgDmwpfSjNTdu19f+qNL5iWTScDqDzBjU211PpcL1v9mb+KEOQABkDmwo6EakT+7bF4xF7D4A8z09Za2/DvfWF6zsjDWYCGIAJzqr+NYw1+zqvhrK4uuzuIPMBuXXOrlU6t7rBF+Xp4AnOLvooh8anWPGuEX3IFZmgQ0/cWritesKo42HJMAAnAqL//f8/rSxSsLymwUmM1JgMinL5mXC61jt2gCIKfoPXXn9YoVeY0sv2MKzOY2QSbWi07PLqtEvBdGAE7NAwkt5xcUwuvPKZqGZ/UfmM2zL3HeFsP3nFMcq3P2CZvBnYL1n8mWX7OycNNbesSrnbEfTQU6fbCeoVMjsCbw8p3HJ1l8PWEhh+CE139aia55TSHM2WQiaft2/6riVMPQCHtJQzr3V9+NevVeAtv+VSCJ9dIzc0vK4bMTSSbgV8MIwCxe1DQTf3oluv7ckrR7BqoizmsY2jBrp8ad954LHHQo56VaCIKs0YZXFWvbvApkCsH731T+q3uPLCqFCftEE4BZ40XykSlk2n/hb6yEpXB0JP7a9rGv7x6LnU7/XjYgnbaLZyPRC5dkP3bpvDWrikbUtftuWWBNNcfPbPObwLO+8/PhqeRzVy74zLWnuam27fuvKiY0zumX7xv5xu6xp0bjStYaMbztgs59XKcWeyty5crCJ98x/x0rC77u2jVgq4ixZngqedvagbGmiyzXScwAZm0GoBIFpo2XHiqiVupOP7rp0IY9473lsLcYOp0e/LnCgXToTYBqzorKlidq/U/Vb//gkqvPLvmWb+M0IBtydhAAOQUbE0Zt3ffNeQ1L4VfvGtqwZ/ys+Zlm4lnThHTFbQARWZAPpmL/B98e/Ml/yVVygbbv4X0VyYRGmxxp3gOQWboD3Ej86ZXow+eXpU1rmioShnZsJF6/e+y0ctBk7Ed3ib0WIzs4maz/8ZjJWdeOL7gRSRJfrEQfOr88wbs4BGCWZwC59s09nVfN2vUPju0bjbOBZfRH90m8lrJ2/YNjI8NxGLbtS26M5EJW/09QqOxhICd2D0DbdZU+ffk/NR5/bfdYOWPc9LYSfC7osl/NE8kG5qmR+JsPj318zUI32banJ7yfPmOU0Yx7ALNhJr5nqhInOkP/cOCU3w1+/txpJtoRp6SwBIRZfrsYSMP7ASAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAHAiQg7B3GGO/QcvPC4delRU+fRe/A0HAcCvkHiNvYoIw8bR4cKImECcMxp34tChQUbUH8sAn6qISOzVcyQIAF58cVTNBSISWsMJItaKqvGJbY36bMln54n6jhv/w8nDGkQa5tQGop4EhNY0neZCw6EgAPiFFQ6vhYy976PLlTmyiJrAtibVhq7YW1t+cWvphc3eN5ikKcZ00qfqWoX927PPPpwZfCRsTfiooCYw4tP+4apkQyMNF1q+6QQAv5CBUi5I+eAgYsRYaY65sy6aOP+m1oLXmlxP1ic51xTJddzf4xd/yDXf26wPh0/eXXr0W5K0JMyJurRXXpUZAAHAi86LNC+Oqogxot4kU/UzLz9y+WfFRiapmdqomk69d2jiI4kJJNtTv/CjxeqKefd/ybZqGubE+zQngCt/AgBOjBf88UbEi/gjV36+ceZlNqlJ0hAbiA06+LCY0IiIumhqsLH81wZv+Ob87V/MPn2f5KriHV94CO8BAEcDkDSGL/uz+so1Jp4QUbFdsyBm1IYmqfkwN3TV51pLLpTmRBf9dSAAwEl9DQNpjjXPuLR21qW2NizGduF0yAQmaYgNxy/4HbGR+IS1EBAAcO1vpTnRWvqWocs/a+OG2O59W8iGpjnRWHrh8BWflaTJ+A8CAHgJovHzbpQgBdfFNrCN8dqZlzWX/ZrENTGcgCAASPOdb5/4Ym9rwdkmrou1qXjgyQaNxeeLdx31ZgMIAND2N36bU/XlF/tcNS3L4tbaVr1+xiWSrYiPuRMAAoC0UqfZUmPJhSZFl8NGfOKKC5uL3iQd9nozCADQzqHQSbbSgTs9nHT2MqVm7xvFtQgACABS/QK0SeGF8PRfzfoPCAB4C4y/GiAAAAACAAAgAAAAAgAAIAAAAAIAABB+EKZzJSn8RTDV1P4OmleJvRqvkqYjoCKBMfweMAHAiz6MYpiyF4OMqEgUGkndb8R6lWLGhOVQcqF4k67fvWt5aSnvwBEA/Puv4bYSXbt1qJFoii6OjPEuyRYav3WlZox4n5ZXo7xqMWPuebK2a/PhYtV5l6TkA7fGTLb81SsLq1cWfMtbXoUjAJgeCpvOf+7eIyN1F1mjafmjTZIk1WrrOqc5Iz5Nl/+ljL3n57Uv3Xk4t1CTJC0BCK1pTCTmXb2rzyn5pmchiADg32fGvcUwE5iUBUAqxdCk8gZAMWOKxXBhKUzN+C+hNYdFihkjyhlPACAvvAmceE3PgrgxR/9kSfFN4LQdgdin9q6/8BgoAGDOzABUybGcwLOLM3Hc9KgUzY9n6Eh2yN/+/Ceu6fqTZ+AxirQdSWYAAAACAAAgAAAAAgAAIAAAAAIAACAAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAp54xhr8aIABIHVVtNBppG/qdc61WiwaAACC9Q382mz1w4MD3v39ntVp1zqXkrw7DcHR09I477iiVSin5q0EAgF8xGmYymfvvv398fDwIgjT8yd77fD7/wAO7BgcHoyhSVb4GIABII+99oVDYtWvXc889F4ZhGkZD7/108yYmJlLSPBAA4OXWQzZt+qfTFvYkSdL1o3+pVBocHNy8eXN6Vr1AAICXHBPL5fKtt9666Z++Uy6Xu3hMVFVjTL1e/9SnPn3o0CHWf0AAwCRAgyBoNpuf/OR/nZiYyOVycZx05Z/ZbDaXLF64bt36b2/aVKlUvPd8+iAAYBLg8/n85OTkJz7xx9banp5ql60FTY/1Z515+qZ/+pd169YtWrKk6xe7QACA4+WcKxQK//qv//qBD3xwx46dCxYscM4lSdLpiyTe+ziO8/m8qn7+r75w880fn378n8UfzAUhhwBzpwHz58/fuXPnjTfeeOutX73uuuuiKJqcnIzj+PhvDARBMKNvV3nvj3PpxhgTRWGhUMpkMoODg5/61Ke/vWnToiVLMpkMiz8gAMALJUlSrVbjOP7oR//w6quvXr169bXXvnPx4sULFy50zh3HyK5jY+PH9/8pJ7aOXyqVcrnc8Vy/O+dGR0fvuWfrjh33f/e7mw8dOnT68uVdMKcBAQBmsAHW2lKptGXLljvvvPOWW255+9vf/ra3vbVerxtjX/pyW7zXKIpuuunGYrE4Ew2YfmVh69atDzzwQD5fePmreGtNs9m64447Dh8+PD4+Xq1Wi8ViHMd8viAAwCtcaKtquVw2xsRxfM8993zve997xQE9CILG1GiSJJ/5zJ8ODQ2FYdjef6UoioaGhj7+8U8888wzmUxW1b/iElCpVIqiqLe31znHsg8IAPDqnpyZng1UKhU5jjX3uFLZsGHDTTfd2NPTkyRJGycBzrl58+b93d99dWho6IwzzjjOZ3icc6rKAz8QngICTrgEyXGI4zgMw4GBgb6+De19oUxVc7ncwMDAhg0bisVis9lMjg/L/SAAgMzac0SlUmnDhg379u3LZrPtGn+nX1O47ba+gYGBNv5jAQIASHsv1ffv37958+ZKpdKWScCx3YpGNm7cyO7NIADAXP+NgZ07f9RoNKy17Xr4Z8+enx4+fJjde0AAAJnLq0DlcnnLli39/dvbcidg+q3dtWvXtqsoAAEAZEZ/a3fduvXTu2+efE62bdvW39/P7s0gAEBnTAL6+7dt27btJCcB05f/69Z97eRbAhAAYJYmAaq6bt365ycEJxaSarW6bVt/f/+27v6hAhAAoNsmAdu3b7/rri0nPHZbaxuNxtq1a7n8BwEAOuqbbW2j0di580cn9uT+9N4Phw8f/ulPf1ooFNjIAQQA6KRJQKVS+d73Nu/fv/849+988Ttlt9++cWRkJCW/Vg8CAEg3vRCwb9++vr4Nr/YFrun/7cDAQF9fXz6f5/IfBADoyDsBGzZsGBgYeFWTgOn/YV/fq/4fAgQAmEOTgIGBgdtuexUX8s9PHTZs2MDeDyAAQGdvD7dx48bR0eNdyp++ebB58wnePAAIADBXJgHTD/Ps2XO8D/Oc5ONDAAEA5tbzoMf5OP+xt4i3b9myhZe/QAAA6fRVoGq12t/fv21b/yuO6dOvEK9ff1KvEAOdggecT3BhQdp94PT5H8NV4SORGfhZsXXr1l1xxeUvM6w753p6erZu3fqLmwhxgrT1xDl67szIr0hPnzxgBgD8qoWd/rvuuutlJgHPLxZN3ypgQAEBALppZ4idL3Vr9wRuFwMEAOiYnSE2b/7eSz3ceWzvh9uP/4FRgAAA0lE7Q/S9+PWuE3tlDCAAQCfdCZje4OEFC0HH/qs+9n4AAQC6eWeIvr6+X7wVrKq5XG5gYKCvbwPP/oMAAN28M0Rf34Z9+/Y9Pwnw3ufz+dtuu+3FMwOAAADdMwnI5XL79+/fvHlzpVJxzqlqGIajo6O3376Rrd9AAIDuXwjauXNno9Gw1nrvC4XCnj17Dh8+HEURl/8gAIB0963gu+7a0t/fXy6Xvfequnbt2ukecHxAAIBuNr0bxLp165IkqVTK27Zt27atv1qtsv4DAgCkYhKwbVt/f//2SqV4663HtVEo0H1CDgHSOQlIkmTDhg3ZbGb79u08/QkCAKTredBdu3YdPHggDDkLICwBAenaHq5Wqz322F72fgABANLYgGw2y+gPYQkIkPS9E8CD/2AGAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAAASAQwAABAAAQAAAAAQAAEAAAAAEAADQ4UIOATqMmcP/bsrHAwIAzMzQb6z1rWTOjv4mssZadZ7PCgQAaOPob8T7ZGwqWlQVa0Tn2FRA1QQ2Gan5ZjOo5GkACADQJtZoMzGZcNEnr5333otMFIjOrdUWVbHZsL734HNfvXdy5xNhT14d60EgAMDJL/o7bzLh8i+9r+c9b46HJs2cvA2gXksXryq+ZcXTN/dN3LvXFrPiaQAIAHAy439gk7GpRZ+8tvqeNzcHhm0m1LkaKjdWt/lo2Rdu+NlvfsWN1kxouS0MHgMFTnxU9c0kWlSd996L3NCEzYRiZI7+R8SE1tficGF53nsv8pMNE3B+gQAAJ30PwESBGCMdsWA1/W/LtT8IACDtus3Kvy1AAJC+0V866YZqZ/3bggAAc3o8DazJhh0zqhox+YhJAAgA0IbXa93IVGPvs6aQmesvWKmIEY2T2p6nTTZSGgDhMVDgZK6nrfHN+PDae8966wqbj3w9nsvX/tFp5dF/2TOxda8tZoV3wUAAgJPa+c1pWM1P7Xhi4Oa+ZV+4IVpYFjs3HwcyGidj393zzKe/FeSi6Z3hKAAIAHAiQ39gTTNRFZWWM5X88D17J979t9NbQcy51RUvNh/VHt4/sXWvyWeMMeJURUJrAmsc94RBAAA53uf+xXkZnkqWVaOjO7+pyIK8NprN9VuP7gQ3pwZVI+I1yEbzFxZEZbpPxsrolJto+nn5IKEBIADA8Yz+jURzgfnCtb0fubCaCcwvPl8jgZnLj//rsYFeVSQ0Dx1sfPneoR88WVuQDxz3hDHXAsCDCid2mqtom69AdfrCcfofLSne9dkkXrOB+cf3Lb3mzVWZTOb8r8C89K/VqF6xqnj5isIH+5757uOT5Yz16T7fdPorPgPPXukxjE7MANDZl//DNfc/ru295s3V5nArE9qO/qktV3dhZP/hhqVv+sqTR2ousoaPGLwHAPzq6+dm4pdVo49c1OMnXCa0c3bnt+P8T2hNEvtcOfy9i3rGGz4gACAAwMsIjGQC001DpTGSCQzLEyAAgBzHki572QEEAOz81hV4ChQEAHjl0T+0kg9NN10yq0ghMkwCQACAlxsoI2uGptxDzzZMphteoFUREWMS3fl0PRcZnlOE8BgoIC95B9hMxP6v7h367opCGNk49qbDn2sKy9Fde8a+s3einLXsDgcCALzMfgo6Px/c/cTkh/ueufW3l1ZLodiOfQ3AiCR6556xm24/UMhYIyKGu8EgAMCv3vrNq0jstZINNj028aP/9eTvXtiTCY2qmg6862si++DTtc17JwuRMda0vArbw4EAAPKyW7+JSk/etpzecv8R1c7ZCeKXk6YqudAsr4bPPwVkrBmtJeNNP5/t4UAAgOmt37Kh+etrez9yUU8mMM8v+BgjYYe/D+ZVvR5d9lERfX57uCem2B4OBACS8pUf5yUbmr73nX5s6zfT3duhXbmqeMWKwgf7nvmXvRPlrGUaAAKAtF7+WzM8lfzPX9r6rctHxBdvD0cCwHsASO/Wb7/XLVu/sT0cCAAgad76je3hQAAASe3Wb2wPBwIApHTrN2F7OBAAIIVbv7E9HAgAkLqt39geDsJjoICkcus3YXs4EADgODnVeflgyxOTH+p75tYblvaUQzHd/zd/f8/oTd86kI+sMPqDACDNEq8L8sF3Hp/Y/ZUnf/fCnig03TosqoqJzINP1zfvnShENrDcBwYBAPMAlXLGPldzf3H3c9rtdwBykSllrfAUEAgAIMeeiYwC01sKU/D4v7LuDwIAvHCFJOGRGIAApJkxbA4DgABI2rbGtGFokrjFZTC6cu0ryERhGAqXOAQAL7rs18mJiaGx+pnLlxlreT8IXSYIgomx0XhkyCeVo/vhgQAw9ouIuGbdBVeuufq8t1z8nnf/Rjab896zFoSu4b3P5/N7Htq9+Qf3VpoPiXPGxRJlRT0HhwCkdvC3ot7EtcaKy5tv+c9/+wflak91dGyM94Mg3bgEdPmVV6255p1HhkeHBx/quf8WiSclLIg6Dg4BSOXo7xNRf+SqzzfOuNT6OE7iwcHDQRBwbNCVy5zjExOiPooy9eWrmzecP/++L2b39Ut+vviE40MAUrbyo07UH7niL+tnvcM2RkSMMSYM+UTQtQJrRax6b7Tmw9zQFX+58N7PZQd2SLYinnmAsBtomlb+4/rw5f+tftY7bP2IGMs9MaTp+x8Y1zLqhq76fGvxm6U5LoaJLwFIz+JP0mycdXntjEttfUQsV/1I5VngYrHh+Pkf1kxZhBkAAUjL4k8iYXbk7R+zPuYTQIqHn8A0xutnXFw7+11SHxXLJIAApOHnwJNmc9GbNFMUF/MRIO1vP7ZqjcXnSabE40AEIB0BcHFj8Zt9tsxD0OB0MK7VXPQmX1ggLhHhThgB6O71H9fSYm/9zMtsc1Isxx+pPyN84rPl2oorJa5zRhCAVFz1aJjhMAAiIqJiAg0ywguQBCBFex8D4IwgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAiA89QxwRoAAyJzdCFfDLN944JfOCN4EJgDd/9a7DaQ5nj38KA0Ajv44TGsye/gRCTKcEQQgBV/35mTu2YfUBnzdwSWR2CCYGsoO/ptwSUQAup/3ki3mB3bY5oTYiGkv0n06OJ8t5wd2SHOc04EApGTvw9DWjuSefUiDiJ8EQMr3AbX1kdzB3cKEmACk6LCrn7fjFtOakiBHA5BSLnHFheVHN2X3/VAy/D4SAUjNvFeCrGlNzr//iyoiNhTPj+EhXYyLfWFB4cl7So9tksIC8QnHhACkZ+7rJczn9vUvvPdzakPNlsXF3nsmwej2x/1VXSKiSXlxfl//gh9+3vhElF+CPDVCDsGpbEB+XnZgx8If/MnE+R9unrm6qLVmsxnHsdIBdKMgCLKZSHLzW2PDPT9eW350k4gVy50wAiApfQRCspXsoYezo08cWHbddvO6C97y1vnz5oVhQALQZdc71gaT4+NPDRwc23v7pdFj2Z/dK8WFEoSM/gQg1Q3QTMWIL//kH29edzgoLXzfDe/NZDPeUwB008qPz+fzD+9+8Pv33PcXl2TXvOv0uNAbKbe+CADUiVopLEjkyPBzg3/zN19WnoZGN67+lwr5ehLGmV6JCqbREsvSPwHo1AeYpY3X6N77bM5cuDR/95N+Ue9Cx/iPLo2AayaXLMtI7Ixp2+jPbJkAzPboHxopZkxbrtSNiFfNZoLPXDb/7icnkyQhAOg+gTFjTXfta0tXnVv2DR+0a/w3UswY7pmdYAB44OREjpqRoZrrf6p21Tll3/TBSV/LBMa4ulv92tI7Vxa///8mFxSC2B19Mo6PBx3NGKMqxqiIOK+fvnS+iqioyMmeNSpirWnWXP9TtVwo3iujmfAewCxc/kfWjNbctqemJGzjpYeqyJ9evjAbmKmWj6wRw+iPblj6D6xaYwYn4ve/sXLJqpI22nDNdHT8sqZec9v3TeUiw0s0LAHNXgPESG8xFNPOCbJvuItfW7rjQ8t/Z9OBQxNJOWtzoTVMAtDBl//ivI7VvYp84IKeb3xgmUt8O2/9qpSyQSUbDE4lwh1lAjA7vGouND/cN/X7U/Mz1rRhNnvscsbX3Zpzyo99YtXaB4bX/Xjk58MxRxsdfa2Uz5hrzi59/LIFV68qaqLipV13f1XFZMy2n00+V3ORNVwnEYDZ+/W6XGh2PF23idqM1fY9hWCN+Kav5oM//fVFf/TWef/w0GjTKet06ETWmFrsV59RuPoNZRHRhjcibbxOd6o2Y3cfrI9OJYsrUczDQARg1gTWNGLdMVC74nXtuQ/8iw1Qp24y6SmGf3xNL4caHcyIxKoNryrWtv8cjGvuoYONXMY6bgAQgFl9DNSawYlky8+mLju3oirtXX80RkJjpjPA0UZHnynWmMCIMTPwT7ZmaDy+96mpfMRjoARgdjmvlby9Y+/E56/uDQOr2v79DKczwKEGfuUJGBaDb/9ofGjKnVYME9Z/eAx09h8GfWY8vm/flPAIGjDLI5c1cd3f/cRUFHD5TwBOyezJmvG6v/vJ9r4NAOA41n8CMzGRbN9fK3D5RQBO1SS0mrcbHxkfHY7D0PIdBGbt1JOM/fpDI8M1HwWceicuKBQrHIUTlgnswGg8L28veV3ZtbxlyR6Y+cv/ILCjE8kf3nEw9jwkzQzg1N4Kztm///HIyEjLciUCzMpJp1m7ftfwUyNxnpk3M4BTPgk4MJacVgguObfi6s6yxTkwk5f/JrCNmvvIPx/0yu4PzADmwPXIvELw1/1HfrR3IiwGjsfRgBm9/RuaP7rj4MHxJBOw/QMBmBsvhY01/H/f+txUw6vhSwnMzMWWqonsDx4Zv/2R8XLGcq0lLAHNka2BKln78IF6T8Zedl7V1R13g4G2n2U2ChoNt+Yb+1Ul5EqLAMgc2h9UChm7Y6B+/vxo1eK8dzwRBLRznu2M1J3+/qYDP3m2UYgCz0ERloDm1L0pI7XY/96mg82GC0Lmp0DbxE7DSvjV7UP/96GxSjZg6zcCMBcnAcUoGG36/7jxgBMxgaEBwMlLvGbK4d0Pj33xviMLK2z7IywBzd15QC6wu56pP36oecP5VWOMemEpCDiZ0T8shXc/Mn5934D3EvLkDwGY4w2oZoMHjjVARJxX7gcAJ3AqxU6jcnj3I+PX3zYQGJMNmVUTAOmAtaDpBuw91PgPF/QEGeti7gkDr+6ZHzUS9mS2/GTshr6BwJhMII7RnwB0UAN2H2w+sK+2fF60YnHOx17EUAFAjuPlSpuxzskX73nu098/5LxkQ8PoTwA6rAGljH30uebte8Yu6M2evSRvRJxjOQh4uQt/MWIzwVjT//7GA3+7baiQDUKepyAAnfpcUMaKyDcfHts72FxzdqmQC9SpV2HHIOAFQ79TDSJrMvbOR8av+8b+Pc82FpQir8LgP3PMgt7TOQoze4iNiMhUyy/IB3//3qW/cV5FVKZ/JttYdrMCQ7841TC0krUjE8nH/vngpn8bz0cmG1p21iIA3TLVsqaR+MTJVauKN1+64JqzS2JEWj5xaoyxhhIgfeO+1yAwJjCSsSMj8fofj/z9A8MHJ5JS1hoRBn8C0G1TASMy3vDWyJrXlv74HQveuixfLobiVGKfOBWRwBxNAT1AV67vexXvNQqMWCN5Kw3/3ETyv3ePrt01/NRwXMnZbMD9XgLQzVMBUZXRus9HZmk1uv7c8pqVxbevKBbzgViRxtE9TpKEzU7QPY/0h9MjvqpEVjJWam5wPP4/j03c98Tk9n214bovZEw+tE6VXR4IQCpWhLxq7HSs7is5u7gS3nRetZIPPnx+NRMaK1KsRswC0D2T33oyMuWirH3gqdp9B+qPHWz88Oe1I7UkDEwhspnAMPQTgDSeF6E1idPY6VjTGyPLq5GIZEPzOxf0ZEIjnBPocF7ERvbH+2rb99UKWTsylYzWXC5j85HNBEZVec6HAFACCYwRkWbip1+CH29wDwzSNUtAucjkI+tVQ2uiwHjPuD8nhByCOXJ/LFEVkdAevQXcW+KjQTd9w9WrBNaoSsxNXgKAl9oAa/r/JCz+oGu/3xB+DwAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAADaJ1RVjgIAMAMAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAHDy/j87eybg6rr+egAAAABJRU5ErkJggg=="),
    32: _b64.b64decode("iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAADtElEQVR42uVWTWhcVRT+zrl33nvzXt781dSfJKIppRZxISoo+BtQEJXgygouXLpSuxBc+EM3LroURLsRQRGkFYqlNSQpqAREaqnZKMQqdpFFUpMmmUwy782757iYTJqfmc6E0pVnd3+/e+455/sO3Tl4L26lMW6x3XIA22mBaG8XqXYA0F0rBBAhybTTmTavAXxLqtCuHhDgFPWGDhSs5Y2ZGz0cAOAEsyuZb8nQTgzb9sAnL/S/+lDR9PxLojj528rb31/t4oFhXFuXIw/Erz1ZufDH6p8LDd+QdEuSxOlwJffK4+Uf/1n/4tJKJWQnnWKglDkZiI0oPjj/79hMLQ5au4lALf8JUECl+aZqXUYOROOH+wYLxolAeeudbbIoUzDgVK8HgMi4hDVrTaiQdcaHanPsVA2QaW9pygRkevy5/uWnxDIpmLL15f4HFw6+xJICEPYrf50tzf2qNk+QTDT2GU6ZegMgANCcocCyIYC5kab3PzZy2zOjrrYGwITh4lQ6e+pnm4sgapk8pk75ti0GqlBVEUWO3zo3f36mFgUMNrWFxWN3zb35yNrS0jKAoujXF+fe/fRKVF6BuFpdnhgOfzo6LAJtWfdKjj2O81zwmdhIQOU4KsVhtboKoFyIyoUo9KkcGBU1hNjnPXORKJxCFJmI9fyJyckz58ZFRFXPjk2OjY2bnJeJbG7bMxddRxIJw3BqaurM6dPfnDrpef7Lo6OlSiUMQxHpWoxtYqCtweZ/qmoQBHGp9NmJE8aYuFjM5/NZljUrf/PTdeuZ3j3YKI4sC4Ng+uIlQMMgaN5+U3S92+psuC8HoO7Ec+7m9YCYmZmbJCype/idp4ODtwNI/r46fXyCLBPABGZQZ/VoE4OmdiRJvbZayzmjQDWRFw/1fc6XMXNZAbJ4427z7e/Vos8AVusuqTers/c6EBkYHDpEruCRAmsNuedA9N1s3qUCwHg8NBwcdqthjgmopjpwB3eStF0AxOxSREMffflx3tvwjwm1VJNMNoRU9XlLxzxu3knAeqaYOEruCoi7AKiqsUay2vQvU/OJzbWol4m2cpkopEm3hIbQPl+ebVSNaSPA26ZEYUlnFoWThcEf3kuXnGfoxspMhNTpYNGY+0oz18SQyvYY0L79AzuoNHX64cj+1x+tRAzS7qKshDXBVxcW35+ct7soeydAszhrqZTzxnKvouxEF9ddlOPd6dpeD4o+J5nWVXptW4iKPjvtrS/aVM09tH2qmeyxknWzh/m/N7//AZRI/v24r9hIAAAAAElFTkSuQmCC"),
}


def _icon_response(size):
    resp = Response(_APP_ICONS[size], mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.route("/apple-touch-icon.png")
@app.route("/apple-touch-icon-precomposed.png")
def app_icon_apple():
    return _icon_response(180)


@app.route("/icon-192.png")
def app_icon_192():
    return _icon_response(192)


@app.route("/icon-512.png")
def app_icon_512():
    return _icon_response(512)


@app.route("/favicon.ico")
@app.route("/favicon.png")
def app_icon_favicon():
    return _icon_response(32)


@app.route("/manifest.webmanifest")
def app_manifest():
    """Web-App-Manifest (Android/Chrome-Installation; iOS nutzt zusaetzlich
    die apple-*-Meta-Tags im <head>)."""
    data = {
        "name": "Drucker Dashboard",
        "short_name": "Drucker",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#0a0c0f",
        "theme_color": "#0a0c0f",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    return Response(json.dumps(data), mimetype="application/manifest+json")


@app.route("/")
def index():
    return render_template_string(INDEX_HTML)


# ----------------------------------------------------------------------
# Frontend (dunkles, technisches Dashboard-Design)
# ----------------------------------------------------------------------
INDEX_HTML = r"""
<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Drucker Dashboard</title>
<!-- v2.17.0: Symbol/Web-App-Angaben fuer "Zum Home-Bildschirm" (iPad) -->
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="icon" type="image/png" sizes="32x32" href="/favicon.png">
<link rel="manifest" href="/manifest.webmanifest">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Drucker">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<meta name="theme-color" content="#0a0c0f">
<style>
  :root{
    --bg:#0a0c0f;
    --panel:#12151a;
    --panel-2:#171b21;
    --border:#242a33;
    --text:#e5e8ec;
    --text-dim:#8891a0;
    --accent:#ff9142;
    --accent-2:#3ddc97;
    --danger:#ff5d5d;
    --info:#4aa3ff; /* v2.2.2: AMS-Luftfeuchtigkeit (Sparkline + Massstab) */
    --mono: 'JetBrains Mono', 'Consolas', 'SFMono-Regular', monospace;
    --sans: 'Inter', 'Segoe UI', system-ui, sans-serif;
  }
  *{box-sizing:border-box;}
  body{
    margin:0; background:var(--bg); color:var(--text);
    font-family:var(--sans); letter-spacing:0.1px;
  }
  header{
    display:grid; grid-template-columns:1fr auto 1fr; align-items:center;
    padding:22px 32px; border-bottom:1px solid var(--border);
    background:linear-gradient(180deg,#0d1014,#0a0c0f);
  }
  header h1{
    font-size:18px; font-weight:600; margin:0; letter-spacing:0.5px;
    text-transform:uppercase; color:var(--text);
  }
  header h1 span{ color:var(--accent); }
  .btn{
    background:var(--accent); color:#12100c; border:none; border-radius:6px;
    padding:10px 18px; font-weight:600; font-size:13px; cursor:pointer;
    letter-spacing:0.3px; transition:filter .15s ease;
  }
  .btn:hover{ filter:brightness(1.1); }
  .btn-ghost{
    background:transparent; color:var(--text-dim); border:1px solid var(--border);
  }
  .btn-ghost:hover{ color:var(--text); border-color:#3a4250; }
  .btn-mini{
    background:#1b2027; color:var(--text); border:1px solid var(--border);
    border-radius:5px; padding:5px 10px; font-size:11px; cursor:pointer;
    font-family:var(--mono);
  }
  .btn-mini:hover{ border-color:var(--accent-2); }
  .btn-mini.off:hover{ border-color:var(--danger); }
  /* v2.1.0: alle echten "Loeschen"-Schaltflaechen (Verlauf/Warteschlange)
     durchgehend rot, nicht erst bei Hover - analog zu .del-icon. Bewusst
     eine EIGENE Klasse statt .btn-mini.off: .off wird bereits fuer den
     "Aus"-Knopf eines Sensoren/Schalter-Eintrags verwendet (siehe
     renderExtras()) - der soll NICHT rot werden, das waere fachlich
     falsch (Ausschalten ist keine destruktive Loesch-Aktion). */
  .btn-mini.btn-delete{ color:var(--danger); border-color:#c0392b66; }
  .btn-mini.btn-delete:hover{ border-color:var(--danger); filter:brightness(1.15); }
  /* MK6: main = #printerList - Karten-Layout wahlweise 1/2/3/4-spaltig
     (4 seit v2.4.0), siehe .cols-2/.cols-3/.cols-4 (per JS umgeschaltet,
     Wahl lokal gespeichert). */
  main{
    padding:28px 32px; max-width:1100px; margin:0 auto;
    display:grid; grid-template-columns:1fr; gap:22px; align-items:start;
  }
  main.cols-2{ max-width:1600px; grid-template-columns:repeat(2, 1fr); }
  main.cols-3{ max-width:2000px; grid-template-columns:repeat(3, 1fr); }
  main.cols-4{ max-width:2400px; grid-template-columns:repeat(4, 1fr); }
  @media(max-width:1500px){
    main.cols-4{ grid-template-columns:repeat(3, 1fr); max-width:2000px; }
  }
  @media(max-width:1150px){
    main.cols-3, main.cols-4{ grid-template-columns:repeat(2, 1fr); max-width:1600px; }
  }
  @media(max-width:760px){
    main.cols-2, main.cols-3, main.cols-4{ grid-template-columns:1fr; max-width:1100px; }
  }
  .layout-switch{
    display:flex; border:1px solid var(--border); border-radius:6px; overflow:hidden;
  }
  .layout-btn{
    background:#1b2027; color:var(--text-dim); border:none; border-right:1px solid var(--border);
    padding:9px 13px; font-size:12px; font-family:var(--mono); cursor:pointer;
  }
  .layout-btn:last-child{ border-right:none; }
  .layout-btn:hover{ color:var(--text); }
  .layout-btn.active{ background:var(--accent); color:#12100c; font-weight:600; }
  .printer-card{
    background:var(--panel); border:1px solid var(--border); border-radius:10px;
    overflow:hidden; container-type:inline-size;
  }
  .card-head{
    display:flex; align-items:center; justify-content:space-between;
    padding:16px 20px; border-bottom:1px solid var(--border);
    background:var(--panel-2);
  }
  .card-head .name{ font-size:15px; font-weight:600; }
  .card-head .ip{ font-family:var(--mono); font-size:12px; color:var(--text-dim); margin-left:10px;}
  .type-badge{
    font-family:var(--mono); font-size:10px; padding:2px 8px; border-radius:20px;
    border:1px solid var(--border); color:var(--text-dim); text-transform:uppercase; margin-left:10px;
  }
  .status-dot{
    width:9px; height:9px; border-radius:50%; display:inline-block; margin-right:8px;
    background:var(--danger);
  }
  .status-dot.online{ background:var(--accent-2); box-shadow:0 0 6px var(--accent-2); }
  .head-right{ display:flex; align-items:center; gap:14px; }
  .cam-icon{
    cursor:pointer; width:30px; height:30px; border-radius:6px;
    display:flex; align-items:center; justify-content:center;
    border:1px solid var(--border); background:#1b2027;
  }
  .cam-icon:hover{ border-color:var(--accent); }
  .cam-icon svg{ width:16px; height:16px; fill:var(--text-dim); }
  .cam-icon:hover svg{ fill:var(--accent); }
  .hist-icon{
    cursor:pointer; width:30px; height:30px; border-radius:6px;
    display:flex; align-items:center; justify-content:center;
    border:1px solid var(--border); background:#1b2027;
  }
  .hist-icon:hover{ border-color:var(--accent-2); }
  .hist-icon svg{ width:16px; height:16px; fill:var(--text-dim); }
  .hist-icon:hover svg{ fill:var(--accent-2); }
  /* v2.1.0: Loesch-Icon/-Buttons durchgehend rot hinterlegt (nicht erst
     bei Hover), damit eine destruktive Aktion sofort erkennbar ist. */
  .del-icon{ cursor:pointer; color:var(--danger); font-size:18px; padding:0 4px;}
  .del-icon:hover{ filter:brightness(1.25); }

  .card-body{ padding:20px; display:grid; grid-template-columns:1.3fr 1fr; gap:24px; }
  .card-body.single-col{ grid-template-columns:1fr; }
  @media(max-width:760px){ .card-body{ grid-template-columns:1fr; } }
  /* Faellt zusaetzlich auf einspaltig zurueck, wenn die KARTE SELBST schmal
     ist (z. B. im 3-Spalten-Layout auf einem normal breiten Monitor) - nicht
     nur wenn das ganze Browserfenster schmal ist. Browser ohne Container-
     Query-Unterstuetzung ignorieren das einfach und nutzen weiterhin nur die
     media-query-Regel oben (rein additiv, kein Fallback-Risiko). */
  @container (max-width:560px){ .card-body{ grid-template-columns:1fr; } }

  .field-label{ font-size:11px; text-transform:uppercase; letter-spacing:0.6px; color:var(--text-dim); margin-bottom:6px; }
  .file-name{ font-family:var(--mono); font-size:13px; margin-bottom:14px; word-break:break-all; }
  .error-hint{
    font-family:var(--mono); font-size:11.5px; color:var(--danger);
    background:#2a1414; border:1px solid #4a1f1f; border-radius:6px;
    padding:8px 10px; margin-top:4px;
  }

  .progress-row{ display:flex; align-items:center; gap:12px; margin-bottom:16px; }
  /* v2.2.0: Vorschaubild des aktuellen/zuletzt gestarteten Druckauftrags
     neben dem Fortschrittsbalken (siehe progressThumb()) - dieselbe
     Bildquelle wie im Verlaufs-Fenster, daher dieselbe Bildproportion
     (object-fit:cover, quadratisch zugeschnitten). */
  .progress-thumb{
    width:40px; height:40px; border-radius:6px; object-fit:cover;
    border:1px solid var(--border); flex-shrink:0; background:#1b2027;
  }
  .progress-track{
    flex:1; height:10px; border-radius:5px; background:#20252c; overflow:hidden;
    border:1px solid var(--border);
  }
  .progress-fill{
    height:100%; background:linear-gradient(90deg,var(--accent-2),#2bb987);
    width:0%; transition:width .4s ease;
  }
  .progress-pct{ font-family:var(--mono); font-size:14px; min-width:46px; text-align:right;}

  .temps{ display:flex; gap:18px; margin-top:6px; flex-wrap:wrap; }
  .temp-chip{
    background:#1b2027; border:1px solid var(--border); border-radius:6px;
    padding:8px 12px; font-family:var(--mono); font-size:12.5px; color:var(--text-dim);
    display:flex; align-items:center; gap:8px;
  }
  .temp-chip b{ color:var(--text); font-size:13px; }
  /* v2.2.0: kleines Verlaufsdiagramm (Sparkline) je Temperaturanzeige -
     rein client-seitig aus den letzten Status-Umfragen aufgebaut (siehe
     tempHistory/sparklineSvg() im Skript), kein Backend-Speicher noetig.
     "currentColor" (siehe SVG-<polyline> in sparklineSvg()) uebernimmt
     diese Farbe. v2.2.1: auf ausdruecklichen Wunsch des Nutzers als rote
     Linie dargestellt (vorher gedimmte Chip-Textfarbe). v2.2.2: die AMS-
     Luftfeuchtigkeit (humidityChip()) nutzt jetzt eine EIGENE Klasse
     (.humidity-spark, blau) statt .temp-spark, um sie optisch von den
     Temperatur-Sparklines zu unterscheiden - siehe dort. */
  .temp-spark{ color:var(--danger); flex-shrink:0; opacity:0.9; }
  .humidity-spark{ color:var(--info); flex-shrink:0; opacity:0.9; }

  /* v2.2.2: kleiner 1-5-Massstab neben dem Feuchte-Rohwert (siehe
     humidityScale()) - gefuellte Punkte bis einschliesslich der
     aktuellen Stufe, damit die Zahl ohne Nachschlagen eingeordnet werden
     kann. v2.2.3 - NUTZER-FEEDBACK: einheitliches Blau liess nicht
     erkennen, ob ein Wert gut oder schlecht ist - die Punkte werden
     jetzt zusaetzlich in Ampelfarbe eingefaerbt (gruen/gelb/rot je nach
     Stufe, siehe HUMIDITY_LEVELS im Skript), die Sparkline-Linie selbst
     bleibt bewusst blau (siehe .humidity-spark oben). */
  .humidity-scale{ display:inline-flex; align-items:center; gap:2px; flex-shrink:0; }
  .humidity-dot{
    width:6px; height:6px; border-radius:50%; background:#232a33;
    border:1px solid var(--border); display:inline-block;
  }
  .humidity-dot.filled.good{ background:var(--accent-2); border-color:var(--accent-2); }
  .humidity-dot.filled.mid{ background:#e8b23d; border-color:#e8b23d; }
  .humidity-dot.filled.bad{ background:var(--danger); border-color:var(--danger); }
  /* v2.2.3: Wort-Label ("trocken"/"feucht"/...) neben dem Zahlenwert,
     siehe humidityLabel() - dieselbe Ampelfarbe wie der Massstab. */
  .humidity-label{ font-family:var(--sans); font-size:11px; font-weight:600; }
  .humidity-label.good{ color:var(--accent-2); }
  .humidity-label.mid{ color:#e8b23d; }
  .humidity-label.bad{ color:var(--danger); }

  .ams-title{ font-size:11px; text-transform:uppercase; letter-spacing:0.6px; color:var(--text-dim); margin-bottom:10px;}
  .ams-slot{ display:flex; align-items:center; gap:10px; margin-bottom:9px; }
  /* v2.10.0: Faecher gruppiert nach physischer AMS-Einheit (siehe
     renderAms()/groupAmsBySlotUnit()) - bei nur einer Einheit (der
     haeufigste Fall) bleibt die Optik unveraendert (kein Rahmen/Label,
     nur minimaler Abstand); erst ab der zweiten Einheit erscheinen
     Trennlinie und Beschriftung, damit erkennbar bleibt, welche
     Materialrollen zusammen in derselben Einheit stecken. */
  .ams-unit-group{ margin-bottom:4px; }
  .ams-unit-group + .ams-unit-group{ margin-top:10px; padding-top:10px; border-top:1px dashed var(--border); }
  .ams-unit-label{ font-family:var(--mono); font-size:10.5px; font-weight:600; text-transform:uppercase; letter-spacing:0.4px; color:var(--text-dim); margin-bottom:6px; }
  /* v2.2.1: Luftfeuchtigkeit je AMS-Einheit, unterhalb der Fach-Liste */
  .ams-humidity-row{ margin-top:4px; }
  .ams-swatch{ width:14px; height:14px; border-radius:3px; border:1px solid #000a; flex-shrink:0;}
  .ams-meta{ font-family:var(--mono); font-size:11.5px; color:var(--text-dim); width:110px; flex-shrink:0;}
  .ams-track{ flex:1; height:8px; border-radius:4px; background:#20252c; overflow:hidden; border:1px solid var(--border);}
  .ams-fill{ height:100%; }
  .ams-remain{ font-family:var(--mono); font-size:11.5px; width:36px; text-align:right; color:var(--text-dim);}
  .empty-ams{ font-size:12px; color:var(--text-dim); font-style:italic; }
  /* v2.11.0: Fach, dessen Material laut Drucker gerade tatsaechlich in
     den Druckkopf geladen ist (siehe renderAms()) - dezent hervorgehoben
     statt eines auffaelligen Rahmens, damit es sich bei einem einzigen
     AMS (haeufigster Fall, meist nur ein Fach aktiv) nicht wie ein
     Fehler/eine Warnung anfuehlt. */
  .ams-slot-active{ background:rgba(74,158,255,0.08); border-radius:5px; margin-left:-4px; padding-left:4px; }
  .ams-active-badge{ font-family:var(--mono); font-size:10px; font-weight:600; color:var(--accent); white-space:nowrap; flex-shrink:0; width:8px; overflow:visible; }
  /* v2.33.1: das Marker-Symbol der aktiven Zeile nimmt seinen Platz (8px + 10px Abstand)
     aus der Namensspalte, damit alle Balken gleich lang bleiben und gleich enden. */
  .ams-meta{ overflow:hidden; text-overflow:ellipsis; white-space:nowrap; box-sizing:border-box; }
  .ams-slot-active .ams-meta{ width:92px; }
  /* v2.13.1: Nutzer meldete, dass Temperatur- und Feuchte-Chip trotz
     gemeinsamen Flex-Containers (siehe .temps oben) meistens doch
     untereinander statt nebeneinander erscheinen - Ursache: .temps
     erlaubt per "flex-wrap:wrap" einen Zeilenumbruch, und die AMS-
     Spalte im Karten-Layout (.card-body, 1.3fr/1fr-Grid) ist oft zu
     schmal fuer zwei Chips samt Sparkline nebeneinander, wodurch der
     Umbruch in der Praxis fast immer greift. Hier gezielt (nur fuer
     diese eine Zeile, NICHT global fuer .temps, das an anderer Stelle
     z. B. fuer Sensor-Chips bewusst umbrechen soll) auf "nowrap"
     umgestellt.
     v2.13.2 (Nutzer-Feedback: "die Lösung mit den Scrollbalken gefällt
     mir nicht, stauche lieber das Diagramm und kürze den Text wenn der
     Platz eng wird"): der anfaengliche "overflow-x:auto"-Fallback
     (horizontales Scrollen bei zu wenig Platz) wurde WIEDER ENTFERNT.
     Stattdessen duerfen beide Chips jetzt aktiv schrumpfen
     (flex:1 1 0 statt flex-shrink:0, min-width:0) - wird es eng, kuerzt
     das Label per Ellipsis (".chip-label", siehe tempChip()/
     humidityChip()) und die Sparkline wird per CSS kleiner gerendert
     (SVG-viewBox skaliert automatisch mit), WAEHREND der eigentliche
     Messwert (<b>) immer vollstaendig lesbar bleibt - kein Umbruch,
     kein Scrollbalken, keine abgeschnittene Zahl. */
  .ams-temp-row{ margin-top:4px; flex-wrap:nowrap; gap:8px; }
  .ams-temp-row .temp-chip{
    flex:1 1 0; min-width:0; overflow:hidden; padding:7px 9px; gap:6px;
  }
  .ams-temp-row .temp-chip .chip-label{
    overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0;
  }
  .ams-temp-row .temp-chip b{ flex-shrink:0; white-space:nowrap; }
  .ams-temp-row .temp-chip svg{ flex-shrink:0; width:30px; height:13px; }
  .ams-external-spool-hint{ font-family:var(--mono); font-size:10.5px; color:var(--accent); margin-top:8px; }

  .drop-zone{
    margin-top:16px; border:1px dashed var(--border); border-radius:8px;
    padding:14px; text-align:center; font-size:12px; color:var(--text-dim);
    transition:border-color .15s ease, background .15s ease;
  }
  .drop-zone.dragover{ border-color:var(--accent-2); background:#132018; color:var(--text); }
  .drop-zone.uploading{ border-color:var(--accent); color:var(--text); }
  .drop-zone.dz-disabled{
    cursor:default; border-style:solid; background:#1b2027;
  }
  .drop-zone.dz-disabled .btn-mini{ margin-top:6px; }
  .drop-zone .dz-hint{ font-size:10.5px; margin-top:4px; color:var(--text-dim); }
  .drop-zone .dz-status{
    font-family:var(--mono); font-size:11.5px; margin-top:8px;
  }
  .drop-zone .dz-status.err{ color:var(--danger); }
  .drop-zone .dz-status.ok{ color:var(--accent-2); }

  .ver-badge{
    font-family:var(--mono); font-size:11px; color:var(--text-dim);
    font-weight:400; vertical-align:middle; margin-left:4px;
  }

  .upd-btn.has-update{ border-color:var(--accent-2); color:var(--accent-2); font-weight:600; }
  .upd-btn:disabled{ opacity:.6; cursor:wait; }

  .log-box{ background:var(--bg,#0d1117); border:1px solid var(--border); border-radius:6px; padding:10px; max-height:320px; overflow:auto; font-family:var(--mono); font-size:11.5px; line-height:1.45; white-space:pre-wrap; word-break:break-all; margin:0; }

  .ams-modal{ width:480px; }

  /* v2.18.0: neuer Druck-/Material-Dialog (siehe amsModal im HTML) */
  .modal.ams2{ width:min(760px, 94vw); max-height:92vh; padding:0; display:flex; flex-direction:column; overflow:hidden; }
  .ams2-head{ padding:20px 24px 14px; border-bottom:1px solid var(--border); }
  .ams2-head h2{ margin:0 0 6px 0; }
  .ams2-head .file-name{ margin:0; color:var(--text-dim); font-size:12px; }
  .ams2-body{ padding:6px 24px 8px; overflow-y:auto; flex:1; min-height:0; }
  .ams2-foot{ display:flex; justify-content:flex-end; gap:10px; padding:14px 24px; border-top:1px solid var(--border); background:var(--panel-2); }
  .ams2-section{ font-size:11px; text-transform:uppercase; letter-spacing:.8px; color:var(--text-dim); margin:18px 0 10px; }
  .ams-row.ams2-card{ background:var(--panel-2); border:1px solid var(--border); border-radius:10px; padding:14px; margin-bottom:12px; display:block; }
  .ams-row.ams2-card:last-child{ border-bottom:1px solid var(--border); }
  .ams2-card-head{ display:flex; align-items:center; gap:12px; flex-wrap:wrap; margin-bottom:12px; }
  .ams2-want{ display:flex; align-items:center; gap:10px; min-width:0; }
  .ams2-dot{ width:26px; height:26px; border-radius:50%; border:2px solid #fff3; flex-shrink:0; box-shadow:0 0 0 1px #000a; }
  .ams2-want-name{ font-size:14px; font-weight:600; }
  .ams2-want-sub{ font-size:12px; color:var(--text-dim); }
  .ams2-arrow{ color:var(--text-dim); font-size:18px; }
  .ams2-chosen{ margin-left:auto; text-align:right; font-size:12px; color:var(--accent-2); font-weight:600; }
  .ams2-note{ font-size:12px; color:var(--accent); margin:-4px 0 10px; }
  .ams2-chips{ display:grid; grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); gap:8px; }
  .ams2-unit{ grid-column:1/-1; font-size:11px; letter-spacing:.6px; text-transform:uppercase; color:var(--text-dim); margin-top:4px; }
  .ams2-chip{
    position:relative; display:flex; align-items:center; gap:10px; text-align:left;
    background:#0d1014; border:2px solid var(--border); border-radius:9px; padding:9px 10px;
    color:var(--text); font-family:var(--sans); cursor:pointer; min-height:52px;
  }
  .ams2-chip:hover{ border-color:#3a4350; }
  .ams2-chip.selected{ border-color:var(--accent-2); background:#0f1a15; }
  .ams2-chip.empty{ opacity:.55; cursor:not-allowed; }
  .ams2-chip.empty:hover{ border-color:var(--border); }
  .ams2-chip .ams2-dot{ width:22px; height:22px; }
  .ams2-chip-main{ min-width:0; }
  .ams2-chip-title{ font-size:12.5px; font-weight:600; }
  .ams2-chip-sub{ font-size:11px; color:var(--text-dim); line-height:1.25; }
  .ams2-chip-bar{ height:3px; background:#1d232b; border-radius:2px; margin-top:5px; overflow:hidden; }
  .ams2-chip-bar > i{ display:block; height:100%; background:var(--text-dim); }
  .ams2-badge{ position:absolute; top:-8px; right:8px; background:var(--accent-2); color:#04130c; font-size:9.5px; font-weight:700; letter-spacing:.4px; text-transform:uppercase; padding:1px 7px; border-radius:8px; }
  .ams2-options{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:8px; }
  .ams2-opt{ display:flex !important; align-items:center; gap:10px; background:var(--panel-2); border:1px solid var(--border); border-radius:9px; padding:10px 12px; cursor:pointer; text-transform:none !important; letter-spacing:0 !important; }
  .ams2-opt input[type="checkbox"]{ width:18px !important; height:18px; margin:0 !important; padding:0; flex-shrink:0; accent-color:var(--accent-2); }
  .ams2-opt[hidden]{ display:none !important; }
  .ams2-opt-text{ display:flex; flex-direction:column; gap:1px; }
  .ams2-opt-text b{ font-size:13px; color:var(--text); font-weight:600; }
  .ams2-opt-text small{ font-size:11px; color:var(--text-dim); }
  .ams2 .ams-progress-wrap{ margin:16px 0 8px; }
  @media (max-width:520px){ .ams2-chosen{ margin-left:0; text-align:left; width:100%; } .ams2-head, .ams2-body, .ams2-foot{ padding-left:16px; padding-right:16px; } }

  .mqtt-modal{ width:560px; }
  .mqtt-extra-row{
    display:flex; align-items:center; justify-content:space-between; gap:10px;
    padding:8px 0; border-bottom:1px solid var(--border);
  }
  .mqtt-extra-row:last-child{ border-bottom:none; }
  .mqtt-extra-row .mqtt-extra-info{ font-size:12px; }
  .mqtt-extra-row .mqtt-extra-info .mqtt-extra-sub{ color:var(--text-dim); font-size:11px; margin-top:2px; }
  .mqtt-discovered-row{
    display:flex; justify-content:space-between; gap:10px; padding:4px 0;
    cursor:pointer; font-family:var(--mono); font-size:11px;
  }
  .mqtt-discovered-row:hover{ color:var(--accent); }
  .mqtt-discovered-list{ max-height:160px; overflow-y:auto; }
  .ams-row{
    display:flex; align-items:flex-start; gap:12px; padding:12px 0;
    border-bottom:1px solid var(--border);
  }
  .ams-row:last-child{ border-bottom:none; }
  .ams-row-body{ flex:1; min-width:0; }
  .ams-row-label{ font-size:13px; font-weight:600; margin-bottom:8px; }
  .ams-row-type{ font-family:var(--mono); font-size:11px; font-weight:400; color:var(--text-dim); }
  .ams-swatch{ margin-top:3px; }
  .ams-radio{
    display:flex; align-items:center; gap:8px; font-size:12.5px; color:var(--text-dim);
    padding:5px 0; cursor:pointer;
  }
  .ams-radio input[type="radio"]{ width:auto; margin:0; flex-shrink:0; accent-color:var(--accent-2); }
  .ams-radio b{ color:var(--text); font-weight:600; }
  .ams-row-select{
    background:#0d1014; border:1px solid var(--border); color:var(--text);
    padding:5px 7px; border-radius:6px; font-family:var(--mono); font-size:11.5px;
    margin-left:4px;
  }
  .ams-row-select:disabled{ opacity:0.4; cursor:not-allowed; }

  /* v2.11.0: Zeitraffer-Checkbox im AMS-Zuweisungs-Dialog, siehe
     amsModal im HTML sowie confirmAmsModal(). Seit v2.12.0 teilt sich
     auch die Bettnivelierungs-Checkbox dieselbe (rein generische)
     Toggle-Optik. */
  .ams-timelapse-toggle{
    display:flex; align-items:center; gap:8px; font-size:12.5px; color:var(--text-dim);
    padding:10px 0 2px; cursor:pointer;
  }
  .ams-timelapse-toggle input[type="checkbox"]{ width:auto; margin:0; flex-shrink:0; accent-color:var(--accent-2); }

  .ams-progress-wrap{ margin-top:16px; }
  .ams-progress-track{
    height:8px; background:#0d1014; border:1px solid var(--border);
    border-radius:5px; overflow:hidden;
  }
  .ams-progress-bar{
    height:100%; background:var(--accent-2); width:0%;
    transition:width .25s ease;
  }
  .ams-progress-label{
    font-family:var(--mono); font-size:11.5px; color:var(--text-dim);
    margin-top:6px;
  }

  .toast-container{
    position:fixed; top:18px; right:18px; z-index:80;
    display:flex; flex-direction:column; gap:10px; max-width:340px;
  }
  .toast{
    background:var(--panel); border:1px solid var(--border); border-radius:8px;
    padding:12px 14px; font-size:13px; box-shadow:0 6px 18px rgba(0,0,0,.45);
  }
  .toast.ok{ border-color:#2bb98755; color:var(--accent-2); }
  .toast.err{ border-color:#c0392b55; color:var(--danger); }

  .state-badge{
    font-family:var(--mono); font-size:11px; padding:3px 9px; border-radius:20px;
    border:1px solid var(--border); color:var(--text-dim); text-transform:uppercase;
  }
  .state-badge.running{ color:var(--accent-2); border-color:#2bb98755; }
  .state-badge.paused{ color:var(--accent); border-color:#ff914255; }

  .empty-state{
    text-align:center; padding:70px 20px; color:var(--text-dim);
  }
  .empty-state .btn{ margin-top:16px; }

  .extras-section{ margin-top:18px; padding-top:14px; border-top:1px solid var(--border); }
  .extras-row{ display:flex; flex-wrap:wrap; gap:10px; }
  .extra-sensor{
    background:#1b2027; border:1px solid var(--border); border-radius:6px;
    padding:7px 11px; font-family:var(--mono); font-size:12px; color:var(--text-dim);
    display:flex; gap:8px; align-items:center;
  }
  .extra-sensor b{ color:var(--text); }
  .extra-switch{
    background:#1b2027; border:1px solid var(--border); border-radius:6px;
    padding:6px 10px; display:flex; gap:8px; align-items:center; font-size:12px;
  }

  /* Modal */
  .modal-backdrop{
    display:none; position:fixed; inset:0; background:rgba(0,0,0,.6);
    align-items:center; justify-content:center; z-index:50;
  }
  .modal-backdrop.show{ display:flex; }
  .modal{
    background:var(--panel); border:1px solid var(--border); border-radius:10px;
    width:400px; padding:24px; max-height:85vh; overflow-y:auto;
  }
  .modal h2{ font-size:15px; margin:0 0 18px 0; text-transform:uppercase; letter-spacing:0.5px;}
  .modal label{ font-size:11px; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.5px;}
  .modal input, .modal select{
    width:100%; background:#0d1014; border:1px solid var(--border); color:var(--text);
    padding:9px 10px; border-radius:6px; margin:6px 0 14px 0; font-family:var(--mono); font-size:13px;
  }
  .modal input:focus, .modal select:focus{ outline:none; border-color:var(--accent); }
  /* v2.32.0: Ordner-Auswahl */
  .stor-list{ margin-top:10px; border:1px solid var(--border); border-radius:6px; background:#0d1014; max-height:320px; min-height:120px; overflow-y:auto; }
  .stor-item{ padding:7px 12px; cursor:pointer; font-family:var(--mono); font-size:13px; border-bottom:1px solid #161b21; }
  .stor-item:hover{ background:#1b2027; color:var(--accent); }
  .stor-empty{ padding:14px; color:var(--text-dim); font-size:12px; }
  .checkbox-row{ display:flex; align-items:center; gap:8px; margin:6px 0 14px 0; }
  .checkbox-row input{ width:auto; margin:0; }
  .modal-actions{ display:flex; justify-content:flex-end; gap:10px; margin-top:6px;}
  .error-msg{ color:var(--danger); font-size:12px; margin-bottom:10px; display:none;}
  .hint-text{ font-size:11px; color:var(--text-dim); margin:-8px 0 14px 0; line-height:1.4;}

  /* v2.3.0: Einstellungen-Modus - eigener Bereich statt main-Grid, siehe
     enterSettingsMode()/exitSettingsMode() sowie Markup direkt nach
     <main id="printerList">. */
  #settingsPanel{ padding:28px 32px; max-width:900px; margin:0 auto; }

  /* v2.19.0: Material-Reiter */
  header h1{ grid-column:1; }
  .main-tabs{ display:flex; gap:6px; grid-column:2; justify-self:center; }
  #operatorControls,#settingsModeControls{ grid-column:3; justify-self:end; }
  .main-tab{ background:transparent; color:var(--text-dim); border:1px solid var(--border); border-radius:6px; padding:9px 20px; font-weight:600; font-size:13px; cursor:pointer; }
  .main-tab.on{ background:var(--accent); color:#12100c; border-color:var(--accent); }
  /* v2.22.0: DruckerFarm */
  .farm-panel{ max-width:none; }
  .farm-layout{ display:flex; gap:14px; align-items:flex-start; }
  .farm-wrap{ position:relative; flex:1; min-width:0; background:radial-gradient(ellipse at 50% 30%, #1b222c, #0c1015); border:1px solid var(--border); border-radius:10px; overflow:hidden; user-select:none; touch-action:none; }
  .farm-side{ width:270px; flex:none; background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:12px; display:none; max-height:78vh; overflow:auto; }
  .farm-side h3{ margin:12px 0 6px; font-size:13px; letter-spacing:.4px; }
  .farm-side h3:first-child{ margin-top:0; }
  .farm-pal{ margin-bottom:8px; font-size:12px; line-height:2; }
  .farm-props label{ display:block; margin:8px 0 3px; font-size:12px; opacity:.8; }
  .farm-props input, .farm-props select{ width:100%; }
  .btn-mini{ background:var(--border); color:var(--text); border:1px solid var(--border); border-radius:6px; padding:2px 8px; font-size:12px; cursor:pointer; }
  .btn-mini:hover{ border-color:var(--accent); }
  .btn-mini.danger{ color:#ff7b7b; }
  .farm-scroll{ overflow:auto; max-height:var(--farmH, 80vh); }
  #farmSvg{ height:auto; display:block; }
  .farm-zoom{ font-size:12px; margin-right:8px; }
  #farmSvg.edit .pf-hit{ cursor:grab; }
  #farmSvg.m-build .pf-g{ opacity:.5; } #farmSvg.m-build .pf-g, #farmSvg.m-build .pf-g *{ pointer-events:none; }
  #farmSvg.m-dev .pf-furn > :not(.pf-g){ pointer-events:none; } #farmSvg.m-dev .pf-furn > :not(.pf-g) *{ pointer-events:none; }
  #farmSvg.m-build .pf-board{ cursor:ns-resize; }
  .farm-modes{ display:flex; gap:6px; flex-wrap:wrap; }
  .pf-g:hover .pf-label, #farmSvg.edit .pf-label{ opacity:1; }
  .pf-hit{ fill:transparent; pointer-events:all; }
  .pf-grid line{ stroke:#242c36; stroke-width:.6; }
  .pf-sel{ fill:rgba(88,166,255,.22); stroke:#58a6ff; stroke-width:1.6; pointer-events:none; }
  .pf-txt{ pointer-events:none; font-family:var(--sans); }
  .pf-label{ opacity:0; transition:opacity .15s; font-size:7px; fill:#c9d1d9; pointer-events:none; paint-order:stroke; stroke:#0c1015; stroke-width:2px; }
  .pf-lamp,.pf-warn,.pf-light{ display:none; }
  .pf-spin{ animation:pfSpin .5s linear infinite; animation-play-state:paused; transform-origin:0 0; }
  .pf-spin.on{ animation-play-state:running; }
  @keyframes pfSpin{ to{ transform:rotate(360deg); } }
  .pf-air{ animation:pfAir 1.7s linear infinite; opacity:0; }
  @keyframes pfAir{ 0%{ transform:translateY(0); opacity:0; } 15%{ opacity:.9; } 100%{ transform:translateY(calc(-1 * var(--air))); opacity:0; } }
  .pf-rec{ animation:pfBlink 1.6s infinite; }
  .pf-g.pf-dropover{ filter:drop-shadow(0 0 6px #3fb950) drop-shadow(0 0 2px #3fb950); }
  #farmSvg:not(.edit) .pf-furn > .pf-hit{ pointer-events:none; }
  #farmSvg:not(.edit) .pf-room .pf-hit{ cursor:pointer; }
  .pf-g .pf-bedy,.pf-g .pf-headx,.pf-g .pf-heady{ animation-play-state:paused; }
  @keyframes pfMove{ from{ transform:translate(0,0); } to{ transform:translate(var(--tx),var(--ty)); } }
  @keyframes pfBlink{ 0%,100%{ opacity:1; } 50%{ opacity:.15; } }
  @keyframes pfBreath{ 0%,100%{ opacity:.35; } 50%{ opacity:1; } }
  .pf-bedy,.pf-headx,.pf-heady{ animation-name:pfMove; animation-iteration-count:infinite; animation-direction:alternate; animation-timing-function:ease-in-out; }
  .pf-g[data-state="printing"] .pf-bedy,.pf-g[data-state="printing"] .pf-headx,.pf-g[data-state="printing"] .pf-heady{ animation-play-state:running; }
  .pf-g[data-state="printing"] .pf-lamp{ display:block; fill:#3fb950; animation:pfBlink 1.4s infinite; }
  .pf-g[data-state="printing"] .pf-light,.pf-g[data-state="idle"] .pf-light,.pf-g[data-state="paused"] .pf-light{ display:block; }
  .pf-g[data-state="idle"] .pf-lamp{ display:block; fill:#58a6ff; animation:pfBreath 3.2s infinite; }
  .pf-g[data-state="paused"] .pf-lamp{ display:block; fill:#e3b341; animation:pfBlink 2.4s infinite; }
  .pf-g[data-state="error"] .pf-lamp{ display:block; fill:#ff5d5d; animation:pfBlink .6s infinite; }
  .pf-g[data-state="error"] .pf-warn{ display:block; animation:pfBlink .9s infinite; }
  .pf-g[data-state="error"]{ filter:drop-shadow(0 0 5px rgba(255,80,80,.7)); }
  .pf-g[data-state="offline"]{ opacity:.55; filter:grayscale(.7); }
  .farm-tip{ position:absolute; display:none; pointer-events:none; background:rgba(13,17,23,.96); border:1px solid var(--border); border-radius:8px; padding:8px 10px; font-size:12px; line-height:1.55; max-width:300px; z-index:5; box-shadow:0 4px 14px rgba(0,0,0,.5); }
  .farm-tip .dim,.farm-side .dim{ opacity:.65; }
  .pf-st{ font-weight:700; } .pf-st-printing{ color:#3fb950; } .pf-st-idle{ color:#58a6ff; } .pf-st-paused{ color:#e3b341; } .pf-st-error{ color:#ff5d5d; } .pf-st-offline{ color:#8b949e; }
  .pf-dot{ display:inline-block; width:10px; height:10px; border-radius:50%; border:1px solid #8b949e; vertical-align:-1px; }
  @media (max-width:900px){ .farm-layout{ flex-direction:column; } .farm-side{ width:auto; max-height:none; } }
  .mt-col .mt-inprn{ position:absolute; top:6px; left:6px; display:inline-flex; align-items:center; gap:3px; min-width:20px; height:20px; padding:0 6px; border-radius:10px; background:var(--accent); color:#14110d; font-size:11px; font-weight:700; cursor:help; box-shadow:0 0 0 2px var(--panel-2); }
  .mt-col .mt-inprn svg{ width:11px; height:11px; margin:0; border-radius:0; display:inline-block; }
  .mt-col.loaded{ border-color:rgba(255,145,66,.55); }
  .mt-extra{ color:var(--accent); }
  .mt-diam{ margin:22px 0 10px; font-size:15px; letter-spacing:.4px; border-bottom:1px solid var(--border); padding-bottom:6px; }
  .mt-par > summary{ cursor:pointer; color:var(--text-dim); font-size:12px; margin:10px 0 4px; }
  .mt-col.zero{ opacity:.6; } .mt-col .zl{ color:var(--text-dim); font-size:10px; }
  .qty input{ width:46px; text-align:center; background:#0d1014; border:1px solid var(--border); color:var(--text); border-radius:5px; padding:3px; font-size:12px; }
  .mt-wrap{ padding:24px 32px 60px; }
  .mt-tabs{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:18px; align-items:center; }
  .mt-tab{ background:var(--panel); color:var(--text-dim); border:1px solid var(--border); border-radius:6px; padding:8px 16px; cursor:pointer; font-weight:600; font-size:13px; }
  .mt-tab.on{ color:#12100c; background:var(--accent); border-color:var(--accent); }
  .mt-bar{ display:flex; gap:10px; flex-wrap:wrap; margin-bottom:16px; }
  .mt-bar input,.mt-bar select,.mt-cmpsel select{ background:#0d1014; border:1px solid var(--border); color:var(--text); padding:9px 10px; border-radius:6px; font-size:13px; }
  .mt-bar input{ min-width:260px; }
  .mt-note{ color:var(--text-dim); font-size:12px; margin:14px 0; line-height:1.5; }
  .mt-cards{ display:flex; flex-wrap:wrap; gap:14px; align-items:stretch; margin-bottom:14px; }
  .mt-cards > .mt-card{ display:flex; flex-direction:column; }
  .mt-cards > .mt-card > .mt-body{ flex:1; display:flex; flex-direction:column; }
  .mt-cards > .mt-card .mt-par{ margin-top:auto; }
  .mt-cards > .mt-card > .mt-head{ align-content:flex-start; }
  .mt-cards > .mt-card{ margin-bottom:0; flex:1 1 100%; min-width:0; }
  .mt-cards > .mt-card.sm{ flex:1 1 calc(var(--n, 3) * 142px + 44px); max-width:100%; min-width:300px; }
  .mt-cards > .mt-card.sm:has(details[open]){ flex-basis:100%; }
  .mt-card{ background:var(--panel); border:1px solid var(--border); border-radius:10px; margin-bottom:14px; }
  .mt-card > summary,.mt-card > .mt-head{ list-style:none; cursor:pointer; padding:14px 18px; display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
  .mt-card > summary::-webkit-details-marker{ display:none; }
  .mt-name{ font-weight:700; font-size:15px; }
  .mt-fam{ font-family:var(--mono); font-size:11px; color:var(--text-dim); border:1px solid var(--border); border-radius:4px; padding:2px 6px; }
  .mt-star{ background:none; border:none; cursor:pointer; font-size:18px; color:var(--text-dim); padding:0 4px; }
  .mt-star.on{ color:var(--accent); }
  .mt-body{ padding:0 18px 18px; }
  .mt-props{ width:100%; border-collapse:collapse; font-size:12px; margin:6px 0 14px; }
  .mt-props td,.mt-props th{ padding:6px 8px; border-bottom:1px solid var(--border); text-align:left; vertical-align:top; }
  .mt-props th{ color:var(--text-dim); font-weight:500; width:34%; }
  .mt-props td.best{ color:var(--accent-2); font-weight:700; }
  .mt-tag{ display:inline-block; font-size:11px; border:1px solid var(--border); border-radius:10px; padding:2px 8px; margin:2px 4px 2px 0; color:var(--text-dim); }
  .mt-grid{ display:grid; grid-template-columns:repeat(auto-fill,minmax(132px,1fr)); gap:10px; }
  .mt-col{ background:var(--panel-2); border:1px solid var(--border); border-radius:8px; padding:8px; text-align:center; font-size:11px; position:relative; }
  .mt-col.own{ border-color:var(--accent-2); }
  .mt-col svg,.mt-col img.mt-photo{ width:64px; height:64px; display:block; margin:0 auto 4px; border-radius:50%; object-fit:cover; }
  .mt-col .nm{ font-weight:600; line-height:1.25; min-height:28px; }
  .mt-col .cd{ font-family:var(--mono); color:var(--text-dim); font-size:10px; margin:2px 0 6px; }
  .mt-col .btn-mini{ margin:2px 1px; }
  .mt-col .fv{ position:absolute; top:2px; right:2px; }
  .mt-cmpsel{ display:flex; gap:12px; flex-wrap:wrap; margin-bottom:14px; align-items:center; }
  .mt-col.reord{ border-color:var(--accent); }
  .btn-mini.on{ background:var(--accent); color:#12100c; border-color:var(--accent); }
  .mt-col .qty{ margin:4px 0; white-space:nowrap; }
  .mt-form{ display:grid; grid-template-columns:minmax(180px,260px) 1fr; gap:8px 14px; align-items:center; font-size:12px; }
  .mt-form label{ margin:0; color:var(--text-dim); } .mt-form input,.mt-form select,.mf-col input{ background:#0d1014; border:1px solid var(--border); color:var(--text); padding:7px 8px; border-radius:6px; font-size:13px; }
  .mt-chk{ display:inline-block; margin:3px 12px 3px 0; font-size:12px; color:var(--text); }
  .mf-col{ margin:6px 0; } .mf-col .mfc-h{ padding:0; width:40px; height:32px; }
  .mt-empty{ color:var(--text-dim); padding:30px 0; }
  .mt-props svg{ width:56px; height:56px; display:block; }
  .mt-props.cmp th{ width:28%; } .mt-props.cmp td{ width:36%; }
  .settings-section{
    background:var(--panel); border:1px solid var(--border); border-radius:10px;
    padding:20px 24px; margin-bottom:22px;
  }
  .settings-section h2{
    font-size:14px; margin:0 0 10px 0; text-transform:uppercase; letter-spacing:0.5px;
  }
  .settings-section label{
    font-size:11px; color:var(--text-dim); text-transform:uppercase; letter-spacing:0.5px;
    display:block; margin-bottom:6px;
  }
  .settings-section input, .settings-section select{
    background:#0d1014; border:1px solid var(--border); color:var(--text);
    padding:9px 10px; border-radius:6px; font-family:var(--mono); font-size:13px;
  }
  .settings-section input:focus, .settings-section select:focus{ outline:none; border-color:var(--accent); }
  .settings-inline-form{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
  .settings-inline-form input{ flex:1; min-width:180px; }
  .manage-row{
    display:flex; align-items:center; justify-content:space-between; gap:10px;
    padding:10px 0; border-bottom:1px solid var(--border);
  }
  .manage-row:last-child{ border-bottom:none; }
  .manage-row .manage-info{ font-size:13px; flex:1; min-width:0; }
  .manage-row .manage-info .manage-sub{
    color:var(--text-dim); font-size:11px; font-family:var(--mono); margin-top:2px;
    word-break:break-all;
  }
  .manage-row .manage-actions{ display:flex; align-items:center; gap:6px; flex-shrink:0; }
  .manage-row select{ max-width:160px; }
  /* v2.3.0: Raum-Ueberschrift innerhalb des #printerList-Grids - main ist
     selbst ein CSS-Grid (siehe main{display:grid;...} oben), daher
     "grid-column:1/-1" fuer die volle Breite UND "display:contents" auf
     dem Wrapper der zugehoerigen Druckerkarten (.room-group), damit diese
     Karten weiterhin direkt als Grid-Elemente von main behandelt werden
     (nicht als ein einzelnes grosses Element). */
  .room-header{
    grid-column:1/-1; font-family:var(--mono); font-size:12px; letter-spacing:1px;
    text-transform:uppercase; color:var(--text-dim); padding-bottom:8px;
    border-bottom:1px solid var(--border); margin-top:6px;
  }
  main .room-header:first-child{ margin-top:0; }
  .room-group{ display:contents; }
  /* v2.4.0: Kachel fuer eine externe RTSP-Kamera - bewusst schlanker als
     .printer-card (keine Druckfunktionen), reiht sich aber als normales
     Grid-Element genauso in main/.room-group ein. */
  .camera-card{
    background:var(--panel); border:1px solid var(--border); border-radius:10px;
    padding:16px 20px; display:flex; align-items:center; justify-content:space-between; gap:14px;
  }
  .camera-card .name{ font-size:15px; font-weight:600; }

  /* v2.6.0: FarmBot-Feld(er) - sitzt bewusst AUSSERHALB von #printerList
     (eigenes display:grid), da FarmBot keine group_id/Raum-Zuordnung hat
     und immer oberhalb der Drucker erscheinen soll, siehe
     renderFarmbotPanel(). Jede Karte in eigenem, schmaleren Grid (mehrere
     FarmBots nebeneinander), damit sie sich optisch klar von den
     Drucker-Kacheln darunter abhebt. */
  #farmbotPanel{
    display:grid; grid-template-columns:repeat(auto-fit, minmax(320px, 1fr));
    gap:14px; margin-bottom:18px;
  }
  .farmbot-card{
    background:var(--panel); border:1px solid #6b5b2a; border-radius:10px;
    padding:16px 20px;
  }
  .farmbot-card .card-head{
    display:flex; align-items:center; justify-content:space-between; gap:10px; margin-bottom:10px;
  }
  .farmbot-card .name{ font-size:15px; font-weight:600; }
  .farmbot-card .farmbot-sub{ color:var(--text-dim); font-size:12px; margin-top:2px; }
  .farmbot-card .farmbot-actions{ display:flex; align-items:center; gap:8px; }
  .farmbot-card.disabled{ opacity:0.55; }

  .cam-modal .modal{ width:auto; padding:0; overflow:hidden; }
  .cam-modal img{ display:block; max-width:90vw; max-height:80vh; background:#000; }
  .cam-modal .cam-close{
    position:absolute; top:14px; right:20px; color:#fff; font-size:26px; cursor:pointer; z-index:60;
  }

  /* MK6: Druckauftrags-Verlauf */
  /* v2.2.4: eigenes Scroll-Verhalten fuer Verlaufs-/Warteschlangen-Modal -
     Kopfbereich (Ueberschrift, Aktions-Knoepfe, Werkzeuge/Drop-Zone)
     bleibt fest sichtbar, NUR die Liste selbst (.history-modal-scroll)
     scrollt bei vielen Eintraegen. Vorher scrollte das gesamte .modal
     als ein Block (siehe .modal{overflow-y:auto}), wodurch "Schliessen"/
     "Druckraum leer" am Fuss einer langen Liste nur nach vollstaendigem
     Durchscrollen erreichbar war. */
  .history-modal{
    width:460px; display:flex; flex-direction:column; overflow:hidden;
  }
  .history-modal .modal-actions-top{ flex-shrink:0; margin-top:0; margin-bottom:14px; }
  .history-modal .history-modal-tools{ flex-shrink:0; }
  .history-modal .hint-text{ flex-shrink:0; margin:0 0 10px 0; }
  .history-modal .queue-drop-zone{ flex-shrink:0; }
  .history-modal-scroll{ overflow-y:auto; min-height:0; }
  .history-empty{ font-size:12px; color:var(--text-dim); font-style:italic; padding:10px 0; }
  .history-item{
    display:flex; gap:12px; align-items:center; padding:12px 0;
    border-bottom:1px solid var(--border);
  }
  .history-item:last-child{ border-bottom:none; }
  .history-thumb{
    width:56px; height:56px; border-radius:6px; object-fit:cover; flex-shrink:0;
    background:#0d1014; border:1px solid var(--border);
  }
  .history-thumb-placeholder{
    width:56px; height:56px; border-radius:6px; flex-shrink:0;
    background:#0d1014; border:1px solid var(--border);
    display:flex; align-items:center; justify-content:center;
  }
  .history-thumb-placeholder svg{ width:22px; height:22px; fill:var(--text-dim); }
  .history-body{ flex:1; min-width:0; }
  .history-filename{
    font-family:var(--mono); font-size:12.5px; word-break:break-all; margin-bottom:3px;
  }
  .history-date{ font-family:var(--mono); font-size:11px; color:var(--text-dim); }
  .history-actions{ display:flex; flex-direction:column; gap:6px; flex-shrink:0; }

  /* MK6 v1.2.0: Warteschlange je Drucker */
  .queue-icon{
    position:relative; cursor:pointer; width:30px; height:30px; border-radius:6px;
    display:flex; align-items:center; justify-content:center;
    border:1px solid var(--border); background:#1b2027;
  }
  .queue-icon:hover{ border-color:var(--accent); }
  .queue-icon svg{ width:16px; height:16px; fill:var(--text-dim); }
  .queue-icon:hover svg{ fill:var(--accent); }
  .queue-badge{
    position:absolute; top:-6px; right:-6px; min-width:16px; height:16px; padding:0 4px;
    border-radius:8px; background:var(--accent); color:#12100c; font-size:10px;
    font-weight:700; font-family:var(--mono); display:flex; align-items:center; justify-content:center;
  }
  .history-modal-tools{
    display:flex; justify-content:flex-end; margin:0 0 10px 0; gap:8px;
  }
  .queue-item{ align-items:center; }
  .queue-order-btns{ display:flex; flex-direction:column; gap:2px; flex-shrink:0; }
  .queue-order-btns .btn-mini{ padding:2px 7px; line-height:1; }
  .file-btn{ display:inline-block; }
  /* v2.1.0: Drop-Zone oben im Warteschlangen-Modal (Drag & Drop-Upload,
     analog zur Drop-Zone auf der Drucker-Kachel selbst) */
  .queue-drop-zone{ margin-top:0; margin-bottom:14px; }
  .queue-drop-zone .file-btn{ margin-top:4px; }

  /* v2.33.0: Kleinbildschirm-Ansicht (z. B. 5"-Display hochkant, ca. 360-480 px
     Breite): kompakte zweizeilige Kopfzeile, Reiter ueber die volle Breite,
     weniger Randabstand, Dialoge passen sich der Bildschirmbreite an. Nur
     Darstellung, keine Funktion geaendert. */
  @media (max-width:760px){
    header{ display:flex; flex-wrap:wrap; align-items:center; gap:10px 8px; padding:10px 12px; }
    header h1{ font-size:15px; flex:1 1 auto; white-space:nowrap; }
    .main-tabs{ order:3; flex:1 1 100%; justify-self:stretch; gap:4px; }
    .main-tab{ flex:1 1 0; min-width:0; padding:10px 4px; font-size:12.5px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    #operatorControls,#settingsModeControls{ gap:6px !important; flex-wrap:wrap; justify-content:flex-end; margin-left:auto; }
    .layout-switch{ display:none; }
    header .btn{ padding:9px 10px; font-size:12px; }
    main{ padding:12px; gap:14px; }
    .mt-wrap{ padding:12px 10px 40px; }
    #settingsPanel{ padding:12px; }
    .settings-section{ padding:14px; margin-bottom:14px; }
    .card-head{ padding:12px 14px; flex-wrap:wrap; gap:8px; }
    .card-head .ip{ margin-left:6px; }
    .card-body{ padding:14px; gap:16px; }
    .temps{ gap:8px; }
    .temp-chip{ padding:7px 9px; }
    .btn{ min-height:38px; }
    .mt-bar input{ min-width:0; flex:1 1 100%; }
    .manage-row{ flex-wrap:wrap; }
    .manage-row .manage-info{ flex:1 1 calc(100% - 70px); min-width:140px; }
    .manage-row .manage-info .manage-sub{ word-break:normal; overflow-wrap:anywhere; }
    .manage-row .manage-actions{ flex:1 1 100%; flex-wrap:wrap; }
    .manage-row select{ max-width:100%; flex:1 1 120px; min-width:0; }
    .settings-inline-form input{ min-width:0; }
    .modal-backdrop{ padding:8px; }
    .modal-backdrop:not(.cam-modal) .modal{ width:100% !important; max-width:none; padding:16px; max-height:calc(100vh - 16px); max-height:calc(100dvh - 16px); }
    .modal-backdrop:not(.cam-modal) .modal.ams2{ padding:0; }
    .modal h2{ font-size:14px; margin-bottom:12px; }
    .modal-actions{ flex-wrap:wrap; }
    .modal-actions .btn{ flex:1 1 auto; }
    .ams2-foot .btn{ flex:1 1 0; }
    .cam-modal .modal{ max-width:100%; }
    .cam-modal .modal img, .cam-modal .modal video{ max-width:100%; height:auto; }
  }
  @media (max-width:400px){
    header h1{ font-size:13.5px; letter-spacing:.2px; }
    .main-tab{ font-size:11.5px; }
    .ams2-head, .ams2-body, .ams2-foot{ padding-left:12px; padding-right:12px; }
  }
</style>
</head>
<body>

<header>
  <h1>Drucker<span>Dashboard</span> <span class="ver-badge" id="verBadge"></span></h1>
  <!-- v2.21.0: dauerhafte Haupt-Reiter Drucker / Materiallager -->
  <nav class="main-tabs">
    <button type="button" class="main-tab on" id="tabPrinters" onclick="showMainTab('printers')" data-i18n="tab_printers">Drucker</button>
    <button type="button" class="main-tab" id="tabMaterial" onclick="showMainTab('material')" data-i18n="tab_material">Materiallager</button>
    <button type="button" class="main-tab" id="tabFarm" onclick="showMainTab('farm')" data-i18n="tab_farm">DruckerFarm</button>
  </nav>
  <!-- v2.3.0: Bedien-Modus (Standard) - Drucker-/Raum-Verwaltung, MQTT-
       Geraete-Verwaltung und Kamera-Verwaltung sind nur noch im
       Einstellungen-Modus erreichbar (siehe enterSettingsMode()/
       exitSettingsMode()); Layoutwahl und alle bisherigen Bedien-
       funktionen auf den Kacheln selbst bleiben hier. v2.4.0: KEIN
       gemeinsamer "Kameras"-Knopf mehr - externe RTSP-Kameras erscheinen
       stattdessen als eigene Kachel direkt in der (Raum-)Ansicht, siehe
       cardForCamera()/refresh(). -->
  <div style="display:flex; align-items:center; gap:14px;" id="operatorControls">
    <!-- MK6: Layout-Umschalter 1/2/3/4-spaltig, siehe setLayoutCols()/getLayoutCols() -->
    <div class="layout-switch" title="Kartenlayout" data-i18n-title="layout_switch_title">
      <button type="button" class="layout-btn" data-cols="1" onclick="setLayoutCols(1)">1</button>
      <button type="button" class="layout-btn" data-cols="2" onclick="setLayoutCols(2)">2</button>
      <button type="button" class="layout-btn" data-cols="3" onclick="setLayoutCols(3)">3</button>
      <button type="button" class="layout-btn" data-cols="4" onclick="setLayoutCols(4)">4</button>
    </div>
    <button class="btn" onclick="enterSettingsMode()">&#9881; <span data-i18n="btn_settings">Einstellungen</span></button>
  </div>

  <div style="display:none; align-items:center; gap:14px;" id="settingsModeControls">
    <button class="btn" onclick="exitSettingsMode()">&larr; <span data-i18n="btn_back_to_operation">Zur Bedienung</span></button>
    <!-- v2.5.0: hierher verschoben (vorher im "Druckverlauf"-Abschnitt
         weiter unten) - dort sah es so aus, als gehoere "Speichern" zum
         Druckverlauf, dabei speichert es dort ausschliesslich das Feld
         "Maximal gespeicherte Druckauftraege je Drucker" (siehe
         saveHistorySettings()). Funktional unveraendert. -->
    <button class="btn" onclick="saveHistorySettings()" data-i18n="btn_save">Speichern</button>
  </div>
</header>

<!-- v2.6.0: FarmBot-Feld(er) - ausserhalb der Raum-Gruppierung, da FarmBot
     keine group_id hat (siehe DashboardApp "FarmBot"-Abschnitt). Nur
     sichtbar, wenn mindestens ein FarmBot angelegt wurde, siehe
     renderFarmbotPanel(). -->
<div id="farmbotPanel"></div>

<main id="printerList"></main>

<div id="materialPanel" class="mt-wrap" style="display:none;"></div>
<div id="farmPanel" class="mt-wrap farm-panel" style="display:none;"></div>

<!-- v2.3.0: Einstellungen-Modus - Drucker-/Raum-/Kamera-Verwaltung sowie
     Verlaufs-Einstellung, siehe enterSettingsMode()/refreshSettingsPanel().
     Bewusst EIGENER Bereich statt eines weiteren Modals: mehrere
     unabhaengige Listen (Drucker, Raeume, Kameras) gleichzeitig sichtbar
     zu haben erleichtert das Zuweisen von Druckern zu Raeumen. -->
<div id="settingsPanel" style="display:none;">

  <!-- v2.8.0: Sprache - siehe SUPPORTED_LANGUAGES/I18N weiter unten im
       <script>-Block. Bewusst als ERSTER Abschnitt, gut sichtbar. -->
  <div class="settings-section">
    <h2 data-i18n="settings_language_title">Sprache</h2>
    <div class="hint-text" data-i18n="settings_language_hint">
      Oberflaechensprache des Dashboards - wirkt sich sofort auf alle
      Labels, Schaltflaechen und Hinweistexte aus. Fehlermeldungen vom
      Server bleiben unabhaengig von dieser Einstellung auf Deutsch.
    </div>
    <select id="languageSelect" onchange="changeLanguage(this.value)"></select>
  </div>

  <!-- v2.14.1: Update (vorher Kopfzeile) - in den Einstellungen, auch fuer die EXE-Version -->
  <div class="settings-section">
    <h2 data-i18n="upd_section_title">Programm-Update</h2>
    <div class="hint-text" data-i18n="upd_section_hint">
      Prueft das GitHub-Repo auf eine neuere Version und installiert sie.
      Das Dashboard startet dabei kurz neu (Quellcode- und EXE-Betrieb).
    </div>
    <button class="btn upd-btn" id="updateBtn" onclick="updateClick()" title="Update" data-i18n-title="upd_title">&#8635; <span data-i18n="upd_btn">Update</span></button>
    <span class="hint-text" id="updateStatusText" style="margin-left:10px;"></span>
  </div>

  <div class="settings-section">
    <h2 data-i18n="settings_printers_title">Drucker verwalten</h2>
    <div class="hint-text" data-i18n="settings_printers_hint">
      Hinzufuegen, entfernen, einem Raum zuweisen und die Anzeige-
      Reihenfolge aendern. Die Kamera-Anzeige und alle Druckfunktionen
      bleiben im Bedien-Modus.
    </div>
    <button class="btn" onclick="openAddModal()" data-i18n="btn_add_printer">+ Drucker hinzufuegen</button>
    <div id="printerManageList" style="margin-top:14px;"></div>
  </div>

  <!-- v2.16.0: globale Warteschlange (nur wenn alle Drucker derselben Familie angehoeren) -->
  <div class="settings-section">
    <h2 data-i18n="gq_title">Globale Warteschlange</h2>
    <div class="hint-text" data-i18n="gq_hint">
      Alle Drucker teilen sich EINE Warteschlange: jeder Auftrag landet
      dort, und der naechste freie Drucker kann ihn per "Druckraum leer"
      uebernehmen. Nur moeglich, wenn alle Drucker derselben Familie
      angehoeren (gleicher Typ, bei Bambu Lab dieselbe Druckerfamilie).
    </div>
    <label style="display:flex; gap:8px; align-items:center; margin-top:8px;">
      <input type="checkbox" id="globalQueueToggle" style="width:auto;" onchange="toggleGlobalQueue(this)">
      <span data-i18n="gq_label">Globale Warteschlange aktivieren</span>
    </label>
    <div class="hint-text" id="globalQueueReason" style="margin-top:6px;"></div>
  </div>


  <!-- v2.6.0: FarmBot - siehe DashboardApp-Abschnitt "FarmBot". Mehrere
       unabhaengige FarmBots moeglich, jeweils mit eigenem Namenszusatz,
       eigener Hersteller-/Familienauswahl, eigenem Arbeitstag-Fenster und
       eigener maximaler Wartezeit. -->
  <div class="settings-section">
    <h2>FarmBot</h2>
    <div class="hint-text" data-i18n="settings_farmbot_hint">
      Eigenstaendige Druckauftrags-Warteschlange(n), die automatisch einem
      gerade freien Drucker der gewaehlten Hersteller-/Familienauswahl
      zugewiesen werden - unabhaengig von der Warteschlange einzelner
      Drucker. Aktiviert erscheint je FarmBot ein eigenes Feld oberhalb
      der Drucker im Bedien-Modus.
    </div>
    <button class="btn" onclick="openAddFarmbotModal()" data-i18n="btn_add_farmbot">+ FarmBot hinzufuegen</button>
    <div id="farmbotManageList" style="margin-top:14px;"></div>
  </div>

  <div class="settings-section">
    <h2 data-i18n="settings_groups_title">Raeume / Gruppen</h2>
    <div class="hint-text" data-i18n="settings_groups_hint">
      Drucker koennen im Bedien-Modus nach Raum gruppiert angezeigt
      werden. Ein geloeschter Raum loescht KEINE Drucker - sie erscheinen
      danach unter "Ohne Raum".
    </div>
    <div class="settings-inline-form">
      <input id="newGroupName" placeholder="Name des neuen Raums (z. B. Werkstatt)" data-i18n-placeholder="placeholder_new_group_name">
      <button class="btn" onclick="createGroup()" data-i18n="btn_add_group">+ Raum anlegen</button>
    </div>
    <div id="groupsManageList" style="margin-top:10px;"></div>
  </div>

  <div class="settings-section">
    <h2 data-i18n="settings_cameras_title">Externe RTSP-Kameras</h2>
    <div class="hint-text" data-i18n="settings_cameras_hint">
      Zusaetzlich zu den Drucker-eigenen Kameras koennen beliebige weitere
      RTSP(S)-Kameras hinterlegt werden (z. B. eine Raumuebersicht) - sie
      erscheinen danach als eigene Kachel im Bedien-Modus, im zugewiesenen
      Raum (oder unter "Ohne Raum"). Bei Bedarf mit eigener Anmeldung
      (Benutzername/Passwort). Benoetigt FFmpeg (siehe README/
      LINUX-INSTALL.md), genau wie die RTSPS-Kamera der X1/P1/P2/H2/X2-Serie.
    </div>
    <button class="btn" onclick="openCameraModal()" data-i18n="btn_add_camera">+ Kamera hinzufuegen</button>
    <div id="camerasManageList" style="margin-top:14px;"></div>
  </div>

  <div class="settings-section">
    <h2 data-i18n="settings_mqtt_title">MQTT-Geraete (Sensoren/Schalter)</h2>
    <div class="hint-text" data-i18n="settings_mqtt_hint">
      Zweiter, von den Druckern unabhaengiger MQTT-Broker fuer frei
      definierte Sensoren (Anzeige eines Werts, mit Verlaufsdiagramm) und
      Schaltflaechen (senden fester An-/Aus-Nachrichten) - wahlweise je
      Drucker oder eigenstaendig (siehe "Kein Drucker" beim Anlegen).
    </div>

    <div class="field-label" style="margin-top:10px;" data-i18n="field_broker_settings">Broker-Einstellungen</div>
    <div class="checkbox-row">
      <input type="checkbox" id="mq_enabled">
      <label style="margin:0;" data-i18n="label_enabled">Aktiviert</label>
    </div>
    <label data-i18n="label_broker_address">Broker-Adresse</label>
    <input id="mq_host" placeholder="192.168.1.5">
    <label data-i18n="label_port">Port</label>
    <input id="mq_port" placeholder="1883">
    <label data-i18n="label_username_optional">Benutzername (optional)</label>
    <input id="mq_user" placeholder="">
    <label data-i18n="label_password_optional_unchanged">Passwort (optional, leer lassen = unveraendert)</label>
    <input id="mq_pass" type="password" placeholder="">
    <div class="checkbox-row">
      <input type="checkbox" id="mq_tls">
      <label style="margin:0;" data-i18n="label_use_tls">TLS verwenden</label>
    </div>
    <div class="settings-inline-form" style="margin-top:4px;">
      <button class="btn" onclick="saveExtrasMqttSettings()" data-i18n="btn_save_broker_settings">Broker-Einstellungen speichern</button>
    </div>
    <div class="hint-text" id="mqttStatusHint" style="margin-top:4px;"></div>

    <div class="field-label" style="margin-top:14px;" data-i18n="field_sensors_switches">Sensoren &amp; Schalter</div>
    <button class="btn" onclick="openAddMqttExtraModal()">+ Sensor/Schalter hinzufuegen</button>
    <div id="mqttExtrasList" style="margin-top:14px;" class="hint-text">Noch keine Sensoren/Schalter angelegt.</div>
  </div>

  <div class="settings-section">
    <h2 data-i18n="settings_history_title">Druckverlauf</h2>
    <label data-i18n="label_history_max_jobs">Maximal gespeicherte Druckauftraege je Drucker (leer lassen = unbegrenzt)</label>
    <input id="historyMaxJobsInput" style="max-width:160px;" placeholder="z. B. 30">
    <div class="hint-text" data-i18n="hint_history_save">
      Wird ueber den "Speichern"-Knopf oben neben "&larr; Zur Bedienung"
      gesichert (siehe dort) - gilt nur fuer dieses Feld.
    </div>
  </div>

  <!-- v2.32.0: Speicherort der Druckdateien -->
  <div class="settings-section">
    <h2 data-i18n="stor_title">Speicherort der Druckdateien</h2>
    <div class="hint-text" data-i18n="stor_hint">
      Ordner fuer Druckverlauf, Warteschlangen und FarmBot-Warteschlange (die gesendeten .gcode.3mf-/.gcode-Dateien).
      Die Einstellungen (config.json), das Materiallager und die DruckerFarm bleiben im Programmordner.
      Der Ordner liegt auf dem Rechner, auf dem das Dashboard laeuft.
    </div>
    <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
      <input id="storDirInput" style="flex:1; min-width:260px; max-width:560px;" placeholder="">
      <button class="btn" onclick="storageBrowseOpen()">&#128193; <span data-i18n="stor_browse">Durchsuchen...</span></button>
      <button class="btn btn-ghost" onclick="storageReset()" data-i18n="stor_reset">Standard</button>
    </div>
    <div class="checkbox-row" style="margin-top:10px;">
      <input type="checkbox" id="storMove" checked>
      <label style="margin:0;" data-i18n="stor_move">Vorhandene Dateien an den neuen Ort verschieben</label>
    </div>
    <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap;">
      <button class="btn" id="storApplyBtn" onclick="storageApply()" data-i18n="stor_apply">Speicherort uebernehmen</button>
      <span class="hint-text" id="storStatus" style="margin:0;"></span>
    </div>
    <div class="progress-track" id="storBar" style="display:none; margin-top:10px; max-width:560px;"><div class="progress-fill" id="storBarFill"></div></div>
    <div class="hint-text" id="storInfo" style="margin:10px 0 0 0;"></div>
  </div>

  <!-- v2.15.0: Log unten in den Einstellungen (Ringpuffer, siehe LOG_BUFFER) -->
  <div class="settings-section">
    <h2 data-i18n="log_title">Log</h2>
    <div class="hint-text" data-i18n="log_hint">
      Konsolenausgabe des Dashboards (letzte Zeilen, aktualisiert sich
      automatisch). Hilfreich zur Fehlersuche, z. B. beim Druckstart.
    </div>
    <div style="margin:8px 0; display:flex; gap:10px; align-items:center; flex-wrap:wrap;">
      <button class="btn" onclick="copyLog()" data-i18n="log_copy">Kopieren</button>
      <button class="btn btn-ghost" onclick="clearLog()" data-i18n="log_clear">Leeren</button>
      <label style="display:flex; gap:6px; align-items:center; margin:0;"><input type="checkbox" id="logAutoScroll" checked style="width:auto;"> <span data-i18n="log_autoscroll">Automatisch scrollen</span></label>
    </div>
    <pre id="logBox" class="log-box"></pre>
  </div>

  <!-- v2.31.0: Dienst neu starten (v2.32.0: ganz unten in den Einstellungen) -->
  <div class="settings-section">
    <h2 data-i18n="restart_title">Dienst neu starten</h2>
    <div class="hint-text" data-i18n="restart_hint">
      Startet das Dashboard neu (z. B. nach Aenderungen an der config.json oder wenn eine Verbindung haengt).
      Die Seite laedt danach automatisch neu.
    </div>
    <button class="btn" id="restartBtn" onclick="restartClick()">&#8635; <span data-i18n="restart_btn">Dienst neu starten</span></button>
    <span class="hint-text" id="restartStatusText" style="margin-left:10px;"></span>
  </div>

</div>

<!-- v2.32.0: Ordner-Auswahl fuer den Speicherort -->
<div class="modal-backdrop" id="storModal">
  <div class="modal" style="width:560px;">
    <h2 data-i18n="stor_modal_title">Ordner auswaehlen</h2>
    <div class="error-msg" id="storModalError"></div>
    <div id="storRoots" style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:10px;"></div>
    <div style="display:flex; gap:8px; align-items:center;">
      <button class="btn btn-ghost" id="storUpBtn" onclick="storageBrowseUp()" title="..">&uarr;</button>
      <input id="storPathInput" style="margin:0; flex:1;" onkeydown="if(event.key==='Enter')storageBrowse(this.value)">
      <button class="btn btn-ghost" onclick="storageBrowse(document.getElementById('storPathInput').value)">&#8629;</button>
    </div>
    <div id="storDirList" class="stor-list"></div>
    <div class="hint-text" id="storWritable" style="margin:8px 0 0 0;"></div>
    <div class="modal-actions" style="margin-top:14px;">
      <button class="btn btn-ghost" onclick="storageMkdir()" style="margin-right:auto;" data-i18n="stor_newfolder">+ Neuer Ordner</button>
      <button class="btn btn-ghost" onclick="document.getElementById('storModal').classList.remove('show')" data-i18n="btn_cancel">Abbrechen</button>
      <button class="btn" onclick="storagePick()" data-i18n="stor_choose">Diesen Ordner waehlen</button>
    </div>
  </div>
</div>

<!-- Modal: externe RTSP-Kamera anlegen/bearbeiten (Einstellungen-Modus) -->
<div class="modal-backdrop" id="cameraModal">
  <div class="modal">
    <h2 id="cameraModalTitle" data-i18n="modal_camera_add_title">Kamera hinzufuegen</h2>
    <div class="error-msg" id="cameraModalError"></div>

    <label data-i18n="label_name">Name</label>
    <input id="cam_name" placeholder="z. B. Werkstatt-Uebersicht">
    <label data-i18n="label_rtsp_url">RTSP(S)-URL</label>
    <input id="cam_url" placeholder="rtsp(s)://IP:Port/Pfad">
    <div class="hint-text" data-i18n="hint_camera_credentials">
      Ohne Zugangsdaten in der URL selbst - die beiden Felder unten
      werden automatisch (inkl. Sonderzeichen) eingebaut.
    </div>
    <label data-i18n="label_username_optional">Benutzername (optional)</label>
    <input id="cam_username" placeholder="nur falls die Kamera eine Anmeldung verlangt">
    <label data-i18n="label_password_optional">Passwort (optional)</label>
    <input id="cam_password" type="password" placeholder="nur falls die Kamera eine Anmeldung verlangt">
    <label data-i18n="label_room_optional">Raum (optional)</label>
    <select id="cam_group"><option value="" data-i18n="option_no_room">Kein Raum</option></select>

    <div class="modal-actions">
      <button class="btn btn-ghost" onclick="closeCameraModal()" data-i18n="btn_cancel">Abbrechen</button>
      <button class="btn" onclick="submitCameraModal()" data-i18n="btn_save">Speichern</button>
    </div>
  </div>
</div>

<!-- Modal: Drucker hinzufuegen -->
<div class="modal-backdrop" id="addModal">
  <div class="modal">
    <h2 id="addModalTitle" data-i18n="modal_add_printer_title">Neuen Drucker hinzufuegen</h2>
    <div class="error-msg" id="addError"></div>

    <label data-i18n="label_printer_type">Druckertyp</label>
    <select id="f_type" onchange="toggleTypeFields()">
      <option value="bambu">Bambu Lab</option>
      <option value="formlabs" data-i18n="type_formlabs">Formlabs (Drucker)</option>
      <option value="formlabs_wash">Formlabs Wash L</option>
      <option value="formlabs_cure">Formlabs Cure L</option>
      <option value="octoprint">OctoPrint</option>
      <option value="creality_k1">Creality K1</option>
      <option value="creality_k1c">Creality K1C</option>
      <option value="creality_k1max">Creality K1 Max</option>
      <option value="creality_k1se">Creality K1 SE</option>
      <option value="creality_other" data-i18n="type_creality_other">Creality (sonstiger Klipper-Drucker)</option>
      <option value="ultimaker">Ultimaker</option>
    </select>

    <label data-i18n="label_name">Name</label>
    <input id="f_name" placeholder="z. B. X1C Werkstatt">
    <label data-i18n="label_device_ip">IP-Adresse des Geraets</label>
    <input id="f_ip" placeholder="192.168.1.50">

    <div id="bambuFields">
      <label data-i18n="label_access_code">Access Code (LAN-Modus, Drucker-Display &rarr; Einstellungen)</label>
      <input id="f_code" placeholder="8-stelliger Code">
      <label data-i18n="label_serial">Seriennummer</label>
      <input id="f_serial" placeholder="z. B. 01P00A123456789">
      <label data-i18n="label_printer_family">Druckerfamilie</label>
      <select id="f_bambu_family">
        <option value="x1">X1-Serie (X1C, X1E)</option>
        <option value="a1">A1-Serie (A1, A1 Mini)</option>
        <option value="h2">H2-Serie (H2S, H2D, H2D Pro, H2C)</option>
        <option value="p1">P1-Serie (P1P, P1S)</option>
        <option value="p2">P2-Serie (P2S)</option>
        <option value="x2">X2-Serie (X2D)</option>
      </select>
      <div class="hint-text" data-i18n="hint_bambu_family">
        Bestimmt, welche Verbindungseinstellung fuer den Datei-Upload
        beim ersten Versuch benutzt wird (X1- und A1-Serie brauchen
        unterschiedliche, teils gegensaetzliche Einstellungen). Bei
        falscher Wahl wird automatisch die jeweils andere Einstellung
        im zweiten Versuch ausprobiert - der Druck funktioniert also so
        oder so, eine korrekte Auswahl spart nur einen Fehlversuch.
        Fuer die H2-, P1-, P2- und X2-Serie liegen noch keine eigenen
        Erkenntnisse vor - sie nutzen vorerst dieselbe Einstellung wie
        die X1-Serie.
      </div>
    </div>

    <div id="formlabsHint" class="hint-text" data-i18n="hint_formlabs">
      Benoetigt den lokal laufenden "PreFormServer" (Formlabs Local API,
      Teil der PreForm-Installation) - siehe README.
    </div>

    <div id="octoprintFields">
      <label data-i18n="label_api_key">API-Key</label>
      <input id="f_apikey" placeholder="OctoPrint-Einstellungen &rarr; API">
      <label data-i18n="label_port">Port</label>
      <input id="f_port" placeholder="80">
      <div class="checkbox-row">
        <input type="checkbox" id="f_https">
        <label style="margin:0;" data-i18n="label_use_https">HTTPS verwenden</label>
      </div>
      <label data-i18n="label_webcam_url_optional">Webcam-URL (optional)</label>
      <input id="f_webcam" placeholder="http://IP:8080/webcam/?action=stream">
    </div>

    <div id="crealityFields">
      <div class="hint-text" data-i18n="hint_creality_moonraker">
        Benoetigt Moonraker auf dem Drucker (bei werkseitigen K1/K1C/K1 Max/
        K1 SE muss dafuer erst per SSH "gerootet" werden) - siehe README.
      </div>
      <label data-i18n="label_api_key_optional_see_readme">API-Key (meist nicht noetig, siehe README)</label>
      <input id="f_creality_apikey" placeholder="optional">
      <label data-i18n="label_moonraker_port">Moonraker-Port</label>
      <input id="f_creality_port" placeholder="7125">
      <label data-i18n="label_webcam_url_optional">Webcam-URL (optional)</label>
      <input id="f_creality_webcam" placeholder="http://IP/webcam/?action=stream">
    </div>

    <div id="ultimakerFields">
      <div class="hint-text" data-i18n="hint_ultimaker_api">
        Nutzt die offizielle, unauthentifizierte lokale Ultimaker-API -
        kein Login/API-Key noetig, siehe README.
      </div>
      <label data-i18n="label_port_optional">Port (optional)</label>
      <input id="f_ultimaker_port" placeholder="80">
      <label data-i18n="label_webcam_url_optional">Webcam-URL (optional)</label>
      <input id="f_ultimaker_webcam" placeholder="http://IP:8080/?action=stream">
    </div>

    <div class="modal-actions">
      <button class="btn btn-ghost" onclick="closeAddModal()" data-i18n="btn_cancel">Abbrechen</button>
      <button class="btn" id="addSubmitBtn" onclick="submitAdd()" data-i18n="btn_add">Hinzufuegen</button>
    </div>
  </div>
</div>

<!-- Modal: MQTT-Sensor/Schalter anlegen/bearbeiten (Einstellungen-Modus).
     v2.5.1: NUR noch dieses eine Formular ist ein Modal - die Broker-
     Einstellungen und die Liste vorhandener Eintraege sitzen seitdem
     inline im "MQTT-Geraete"-Abschnitt des Einstellungen-Modus, genau wie
     bei "Drucker verwalten"/"Raeume"/"Externe RTSP-Kameras" (vorher
     steckte der GESAMTE MQTT-Bereich - Broker-Einstellungen, Formular UND
     Liste - hinter einem einzelnen "MQTT-Geraete verwalten"-Knopf in
     einem grossen Modal, als einziger Abschnitt mit diesem abweichenden
     Bedienkonzept). Entspricht strukturell #cameraModal. -->
<div class="modal-backdrop" id="mqttExtraModal">
  <div class="modal mqtt-modal">
    <h2 id="mqttExtraModalTitle">Sensor/Schalter hinzufuegen</h2>
    <div class="error-msg" id="mqttError"></div>

    <label>Drucker</label>
    <select id="mq_printer"></select>
    <div class="hint-text" style="margin-top:-4px;">
      "Kein Drucker (eigenstaendig)" legt einen Sensor/Schalter an, der zu
      keinem Drucker gehoert - er erscheint danach als eigene Kachel im
      Bedien-Modus.
    </div>
    <label>Art</label>
    <select id="mq_kind" onchange="toggleMqttKindFields()">
      <option value="sensor">Sensor (Anzeige)</option>
      <option value="switch">Schalter (Ein/Aus)</option>
    </select>
    <label>Bezeichnung</label>
    <input id="mq_label" placeholder="z. B. Temperatur Werkstatt">

    <div id="mqttSensorFields">
      <label>MQTT-Topic</label>
      <input id="mq_topic" placeholder="home/werkstatt/temperature">
      <label>Einheit (optional)</label>
      <input id="mq_unit" placeholder="&deg;C">
      <label>Anzeigebereich</label>
      <select id="mq_display">
        <option value="generic">Generisch (eigener Bereich "Sensoren &amp; Schalter")</option>
        <option value="temperature">Bei Temperaturen anzeigen (wie Duese/Bett/Kammer)</option>
        <option value="humidity">Bei Luftfeuchtigkeit anzeigen (wie AMS-Feuchte)</option>
      </select>
      <div class="hint-text" style="margin-top:-4px;">
        Zeigt seit v2.5.1 IMMER ein Verlaufsdiagramm - diese Auswahl
        entscheidet nur noch, WO der Sensor angezeigt wird.
      </div>
    </div>
    <div id="mqttSwitchFields" style="display:none;">
      <label>Befehls-Topic</label>
      <input id="mq_cmd_topic" placeholder="home/werkstatt/licht/set">
      <label>Payload "Ein"</label>
      <input id="mq_payload_on" placeholder="ON">
      <label>Payload "Aus"</label>
      <input id="mq_payload_off" placeholder="OFF">
    </div>

    <div class="field-label" style="margin-top:14px;">
      Zuletzt vom Broker empfangene Topics (anklicken, um das Topic-Feld zu uebernehmen)
    </div>
    <div id="mqttDiscoveredList" class="mqtt-discovered-list hint-text">
      Noch keine Nachrichten vom Broker empfangen.
    </div>

    <div class="modal-actions">
      <button class="btn btn-ghost" onclick="closeMqttExtraModal()">Abbrechen</button>
      <button class="btn" id="mqttSubmitBtn" onclick="submitMqttExtra()">Hinzufuegen</button>
    </div>
  </div>
</div>

<!-- Modal: Kamera -->
<div class="modal-backdrop cam-modal" id="camModal">
  <span class="cam-close" onclick="closeCam()">&times;</span>
  <div class="modal">
    <img id="camImg" src="">
    <div id="camError" class="hint-text" style="display:none; padding:16px; max-width:480px;"></div>
  </div>
</div>

<!-- Modal: AMS-Zuordnung pruefen/korrigieren vor dem Drucken -->
<div class="modal-backdrop" id="amsModal">
  <!-- v2.18.0: Dialog komplett neu gestaltet (Funktionen unveraendert):
       fester Kopf (Titel + Dateiname), scrollbarer Mittelteil (je Filament
       eine Karte mit antippbaren Fach-Kacheln statt Radio+Dropdown, darunter
       die Druckoptionen als Kacheln), fester Fuss mit den Knoepfen. IDs der
       Checkboxen/Knoepfe sind unveraendert, damit confirmAmsModal() und
       resetAmsProgress() weiter funktionieren. -->
  <div class="modal ams-modal ams2">
    <div class="ams2-head">
      <h2 data-i18n="modal_ams_title">AMS-Zuordnung pruefen</h2>
      <div class="file-name" id="amsModalFilename"></div>
    </div>
    <div class="ams2-body">
      <div class="ams2-section" data-i18n="ams2_section_material">Material</div>
      <div id="amsModalRows"></div>

      <div class="ams2-section" data-i18n="ams2_section_options">Optionen fuer diesen Druck</div>
      <div class="ams2-options">
        <!-- v2.11.0 Zeitraffer (Standard aus) -->
        <label class="ams2-opt">
          <input type="checkbox" id="amsModalTimelapse">
          <span class="ams2-opt-text"><b data-i18n="ams2_opt_timelapse">Zeitraffer</b><small data-i18n="ams2_opt_timelapse_hint">Video des Drucks aufzeichnen</small></span>
        </label>
        <!-- v2.12.0 Bettnivelierung (Standard an) -->
        <label class="ams2-opt">
          <input type="checkbox" id="amsModalBedLeveling" checked>
          <span class="ams2-opt-text"><b data-i18n="ams2_opt_bed">Bettnivelierung</b><small data-i18n="ams2_opt_bed_hint">Automatisch vor dem Druck</small></span>
        </label>
        <!-- v2.13.0 Fluss-Kalibrierung (Standard an) -->
        <label class="ams2-opt">
          <input type="checkbox" id="amsModalFlowCali" checked>
          <span class="ams2-opt-text"><b data-i18n="ams2_opt_flow">Fluss-Kalibrierung</b><small data-i18n="ams2_opt_flow_hint">Vor dem Druck kalibrieren</small></span>
        </label>
        <!-- v2.18.0 Duesenversatz-Kalibrierung (Standard an) - nur bei
             Mehr-Duesen-Druckern sichtbar (Feld multi_nozzle der Vorschau) -->
        <label class="ams2-opt" id="amsOptNozzle" hidden>
          <input type="checkbox" id="amsModalNozzleOffset" checked>
          <span class="ams2-opt-text"><b data-i18n="ams2_opt_nozzle">Duesenversatz-Kalibrierung</b><small data-i18n="ams2_opt_nozzle_hint">Abwaehlen, um sie zu ueberspringen</small></span>
        </label>
      </div>

      <div class="ams-progress-wrap" id="amsProgressWrap" style="display:none;">
        <div class="ams-progress-track"><div class="ams-progress-bar" id="amsProgressBar" style="width:0%"></div></div>
        <div class="ams-progress-label" id="amsProgressLabel"></div>
      </div>
    </div>
    <div class="ams2-foot">
      <button class="btn btn-ghost" id="amsModalCancelBtn" onclick="cancelAmsModal()" data-i18n="btn_cancel">Abbrechen</button>
      <button class="btn" id="amsModalConfirmBtn" onclick="confirmAmsModal()" data-i18n="btn_start_print">Drucken starten</button>
    </div>
  </div>
</div>

<!-- Modal: Druckauftrags-Verlauf (MK6) -->
<div class="modal-backdrop" id="historyModal">
  <div class="modal history-modal">
    <h2 data-i18n="modal_history_title">Druckauftrags-Verlauf</h2>
    <!-- v2.2.4: Schliessen-Schaltflaeche jetzt OBEN statt unten - bei
         langen Verlaufslisten war der Knopf am Ende der (langen) Liste
         nur nach vollstaendigem Durchscrollen erreichbar. Siehe auch
         .history-modal{display:flex...}/.history-modal-scroll weiter
         unten im CSS: nur die Liste selbst scrollt jetzt, Kopf- und
         Aktionsbereich bleiben stets sichtbar. -->
    <div class="modal-actions modal-actions-top">
      <button class="btn btn-ghost" onclick="closeHistoryModal()" data-i18n="btn_close">Schliessen</button>
    </div>
    <div class="history-modal-tools">
      <button class="btn-mini" id="historySortBtn" onclick="toggleHistorySort()" data-i18n="sort_newest_first">Sortierung: Neueste zuerst</button>
    </div>
    <div id="historyModalBody" class="history-modal-scroll"></div>
  </div>
</div>

<!-- Modal: Warteschlange (MK6 v1.2.0) -->
<div class="modal-backdrop" id="queueModal">
  <div class="modal history-modal">
    <h2 data-i18n="modal_queue_title">Warteschlange</h2>
    <!-- v2.2.4: siehe Kommentar bei historyModal oben - Schliessen UND
         "Druckraum leer" sind jetzt OBEN, bleiben also bei langen
         Warteschlangen ohne Scrollen erreichbar. -->
    <div class="modal-actions modal-actions-top">
      <button class="btn btn-ghost" onclick="closeQueueModal()" data-i18n="btn_close">Schliessen</button>
      <button class="btn" id="queueSendNextBtn" onclick="sendNextQueued(queueModalPrinterId)" data-i18n="btn_bed_empty_send_next">Druckraum leer - naechsten senden</button>
    </div>
    <!-- v2.0.1: Hinweistext + Deaktivierung siehe updateQueueSendButtonState() -->
    <div class="hint-text" id="queueSendHint"></div>
    <!-- v2.1.0: Datei kann per Drag & Drop hierher gezogen werden -
         genau wie auf die Drucker-Kachel selbst (dzDrop()/dzDropUltimaker()) -
         oder ueber den Datei-Auswahl-Button darin. -->
    <div class="drop-zone queue-drop-zone" id="queueDropZone"
         ondragover="dzDragOver(event)"
         ondragleave="dzDragLeave(event)"
         ondrop="dzDropQueue(event)">
      <span data-i18n="dz_drop_to_queue">Datei hier ablegen, um sie in die Warteschlange zu legen</span>
      <div class="dz-hint">
        <span data-i18n="dz_or">oder</span>
        <label class="btn-mini file-btn">
          <span data-i18n="dz_choose_file">Datei auswaehlen</span>
          <input type="file" style="display:none" onchange="addFileToQueue(queueModalPrinterId, this)">
        </label>
      </div>
    </div>
    <div id="queueModalBody" class="history-modal-scroll"></div>
  </div>
</div>

<!-- Modal: Auftrag einem anderen Drucker zuweisen (MK6 v1.2.0) -->
<div class="modal-backdrop" id="assignModal">
  <div class="modal">
    <h2 data-i18n="modal_assign_title">Auftrag zuweisen</h2>
    <label data-i18n="label_target_printer">Ziel-Drucker</label>
    <select id="assignTargetSelect"></select>
    <div class="modal-actions">
      <button class="btn btn-ghost" onclick="closeAssignModal()" data-i18n="btn_cancel">Abbrechen</button>
      <button class="btn" onclick="confirmAssign()" data-i18n="btn_assign">Zuweisen</button>
    </div>
  </div>
</div>

<!-- v2.6.0: Modal: FarmBot-Warteschlange (Liste der Auftraege, die auf
     Zuweisung an einen freien Drucker warten) - Aufbau bewusst identisch
     zum Warteschlangen-Modal eines einzelnen Druckers (queueModal), ABER
     ohne manuelle Umsortier-Pfeile, da die Reihenfolge hier IMMER
     automatisch berechnet wird (siehe DashboardApp._reorder_farmbot_queue()). -->
<div class="modal-backdrop" id="farmbotQueueModal">
  <div class="modal history-modal">
    <h2 id="farmbotQueueModalTitle">FarmBot-Warteschlange</h2>
    <div class="modal-actions modal-actions-top">
      <button class="btn btn-ghost" onclick="closeFarmbotQueueModal()" data-i18n="btn_close">Schliessen</button>
      <button class="btn" id="farmbotQueueNextBtn" onclick="farmbotStartNext(farmbotQueueModalId)" data-i18n="btn_start_next_print">Naechsten Druck starten</button>
    </div>
    <div class="hint-text" id="farmbotQueueHint"></div>
    <!-- v2.7.0: haendische Umsortierung per ▲/▼ moeglich (siehe
         moveFarmbotQueueEntry()) - wird beim naechsten Datei-Upload
         automatisch wieder ueberschrieben. -->
    <div class="hint-text" data-i18n="hint_farmbot_manual_reorder">
      Reihenfolge laesst sich per ▲/▼ haendisch aendern - bei der
      naechsten hochgeladenen Datei wird automatisch wieder umsortiert.
    </div>
    <div class="drop-zone queue-drop-zone" id="farmbotQueueDropZone"
         ondragover="dzDragOver(event)"
         ondragleave="dzDragLeave(event)"
         ondrop="farmbotDzDropIntoModal(event)">
      <span data-i18n="dz_drop_to_farmbot_queue">Datei hier ablegen, um sie dieser FarmBot-Warteschlange hinzuzufuegen</span>
      <div class="dz-hint">
        <span data-i18n="dz_or">oder</span>
        <label class="btn-mini file-btn">
          <span data-i18n="dz_choose_file">Datei auswaehlen</span>
          <input type="file" style="display:none" onchange="addFileToFarmbotQueue(farmbotQueueModalId, this)">
        </label>
      </div>
    </div>
    <div id="farmbotQueueModalBody" class="history-modal-scroll"></div>
  </div>
</div>

<!-- v2.6.0: Modal: Kamera-Bestaetigung "Druckraum frei", bevor FarmBot
     einen Auftrag auf einem Drucker startet, der zuvor bereits etwas
     fertig gedruckt hat (siehe DashboardApp._update_bed_confirm_flags()/
     pick_farmbot_job() - auf ausdruecklichen Nutzerwunsch: "Nur wenn der
     Drucker zuvor etwas fertig gedruckt hat"). -->
<div class="modal-backdrop" id="farmbotBedModal">
  <div class="modal">
    <h2 data-i18n="modal_farmbot_bed_title">Druckraum freigeben</h2>
    <div class="hint-text" id="farmbotBedModalHint"></div>
    <img id="farmbotBedCamImg" src="" style="width:100%; border-radius:8px; background:#000; margin:10px 0;">
    <div class="modal-actions">
      <button class="btn btn-ghost" onclick="farmbotBedOtherPrinter()" data-i18n="btn_other_printer">Anderer Drucker</button>
      <button class="btn" onclick="farmbotBedConfirmFree()" data-i18n="btn_bed_free">Druckraum frei</button>
    </div>
  </div>
</div>

<!-- v2.6.0: Modal: FarmBot anlegen/bearbeiten (Einstellungen-Modus) -
     Aufbau bewusst angelehnt an addModal (Hersteller-/Familienauswahl
     identisch zum Anlegen eines Druckers), siehe FARMBOT_MANUFACTURERS. -->
<div class="modal-backdrop" id="farmbotModal">
  <div class="modal">
    <h2 id="farmbotModalTitle">FarmBot hinzufuegen</h2>
    <div class="error-msg" id="farmbotModalError"></div>

    <label data-i18n="label_name_suffix_optional">Namenszusatz (optional)</label>
    <input id="fb_name_suffix" placeholder="z. B. Werkstatt">
    <div class="checkbox-row">
      <input type="checkbox" id="fb_enabled" checked>
      <label style="margin:0;" data-i18n="label_enabled">Aktiviert</label>
    </div>

    <label data-i18n="label_manufacturer">Hersteller</label>
    <select id="fb_manufacturer" onchange="toggleFarmbotManufacturerFields()">
      <option value="bambu">Bambu Lab</option>
      <option value="ultimaker">Ultimaker</option>
    </select>

    <div id="farmbotBambuFields">
      <label data-i18n="label_printer_family">Druckerfamilie</label>
      <select id="fb_bambu_family">
        <option value="x1">X1-Serie (X1C, X1E)</option>
        <option value="a1">A1-Serie (A1, A1 Mini)</option>
        <option value="h2">H2-Serie (H2S, H2D, H2D Pro, H2C)</option>
        <option value="p1">P1-Serie (P1P, P1S)</option>
        <option value="p2">P2-Serie (P2S)</option>
        <option value="x2">X2-Serie (X2D)</option>
      </select>
    </div>
    <div class="hint-text" id="farmbotUltimakerHint" style="display:none;" data-i18n="hint_farmbot_ultimaker">
      Es werden nur bereits mit dem Dashboard gekoppelte Ultimaker-Drucker
      beruecksichtigt (siehe "Drucker verwalten").
    </div>

    <label data-i18n="label_workday_from">Arbeitstag von</label>
    <input id="fb_work_start" placeholder="08:00">
    <label data-i18n="label_workday_to">Arbeitstag bis</label>
    <input id="fb_work_end" placeholder="18:00">
    <label data-i18n="label_max_queue_days">Maximale Wartezeit in der Warteschlange (Tage)</label>
    <input id="fb_max_queue_days" placeholder="3">
    <div class="hint-text" data-i18n="hint_max_queue_days">
      Auftraege, die diese Wartezeit erreichen, werden bei der naechsten
      automatischen Neuberechnung der Reihenfolge unabhaengig von ihrer
      Druckdauer vorrangig abgearbeitet.
    </div>

    <div class="modal-actions">
      <button class="btn btn-ghost" onclick="closeFarmbotModal()" data-i18n="btn_cancel">Abbrechen</button>
      <button class="btn" onclick="submitFarmbotModal()" data-i18n="btn_save">Speichern</button>
    </div>
  </div>
</div>

<!-- Toasts (unabhaengig vom Drucker-Grid, ueberleben refresh()) -->
<div class="toast-container" id="toastContainer"></div>

<script>
// v2.8.0: Mehrsprachige Oberflaeche (de/en/fr/es/zh/ja/tr) - siehe
// SUPPORTED_LANGUAGES im Python-Teil. Es wird NUR die Oberflaeche
// (Labels, Schaltflaechen, Hinweistexte) uebersetzt; Fehlermeldungen vom
// Server (jsonify({"error": ...})) bleiben unabhaengig von dieser
// Einstellung auf Deutsch (siehe README, Abschnitt "Mehrsprachigkeit").
// t(key, vars) liefert den uebersetzten Text fuer die aktuell aktive
// Sprache (currentLang, siehe changeLanguage()); vars erlaubt einfache
// {platzhalter}-Ersetzung fuer Texte mit eingebetteten Werten (siehe
// z. B. farmbot_sub_bambu). Fehlt ein Key in der Zielsprache, wird auf
// Deutsch zurueckgefallen (und, falls auch das fehlt, der Key selbst
// angezeigt) - so bleibt die Oberflaeche auch bei einer unvollstaendigen
// Uebersetzung benutzbar.
let currentLang = 'de';

const I18N = {
de: {
  layout_switch_title: "Kartenlayout",
  btn_settings: "Einstellungen",
  upd_btn: "Update",
  stor_title: "Speicherort der Druckdateien",
  stor_hint: "Ordner für Druckverlauf, Warteschlangen und FarmBot-Warteschlange (die gesendeten .gcode.3mf-/.gcode-Dateien). Die Einstellungen (config.json), das Materiallager und die DruckerFarm bleiben im Programmordner. Der Ordner liegt auf dem Rechner, auf dem das Dashboard läuft.",
  stor_browse: "Durchsuchen...",
  stor_reset: "Standard",
  stor_move: "Vorhandene Dateien an den neuen Ort verschieben",
  stor_apply: "Speicherort übernehmen",
  stor_current: "Aktuell:",
  stor_default_tag: "Standard",
  stor_size: "{n} Dateien, {s}",
  stor_modal_title: "Ordner auswählen",
  stor_newfolder: "+ Neuer Ordner",
  stor_newfolder_prompt: "Name des neuen Ordners:",
  stor_choose: "Diesen Ordner wählen",
  stor_empty: "Keine Unterordner",
  stor_not_writable: "Achtung: In diesem Ordner darf nicht geschrieben werden.",
  stor_moving: "Verschiebe... {a}/{b} Dateien ({s} von {p})",
  stor_finishing: "Schließe ab...",
  stor_done: "Speicherort geändert.",
  stor_failed: "Vorgang fehlgeschlagen.",
  stor_same: "Das ist bereits der aktuelle Speicherort.",
  stor_need_path: "Bitte einen Ordner angeben.",
  stor_confirm_move: "Druckdateien nach {p} verschieben? Die alten Dateien werden danach gelöscht.",
  stor_confirm_switch: "Speicherort auf {p} ändern? Vorhandene Dateien bleiben am alten Ort und sind danach nicht mehr sichtbar.",
  stor_switched: "Speicherort geändert.",
  restart_title: "Dienst neu starten",
  restart_hint: "Startet das Dashboard neu (z. B. nach Änderungen an der config.json oder wenn eine Verbindung hängt). Die Seite lädt danach automatisch neu.",
  restart_btn: "Dienst neu starten",
  restart_confirm: "Dashboard jetzt neu starten? Laufende Uploads und Kamerastreams werden kurz unterbrochen.",
  restart_running: "Dashboard startet neu ...",
  restart_failed: "Der Neustart konnte nicht ausgelöst werden.",
  farm_tip_ams_temp: "Temperatur",
  farm_tip_ams_hum: "Feuchte",
  farm_tip_level: "Stufe {n}",
  farm_drop_none: "Bitte die Datei auf einen Drucker ziehen.",
  farm_drop_unassigned: "Diesem Drucker ist noch kein echter Drucker zugewiesen.",
  farm_drop_unsupported: "Dieser Druckertyp unterstützt keinen Druck per Drag & Drop.",
  farm_tip_drop: "G-Code-Datei hierher ziehen zum Drucken",
  farm_room: "Raum & Technik",
  farm_fan: "Abluft",
  farm_sensor: "Sensor-Anzeige",
  farm_camera: "Kamera",
  farm_lamp: "Leuchte",
  farm_label: "Beschriftung",
  farm_xpos: "Position an der Wand (Zellen)",
  farm_height: "Höhe (cm)",
  farm_switch_src: "Schalter (MQTT)",
  farm_state_src: "Statusquelle (optional)",
  farm_topic: "MQTT-Topic",
  farm_on_vals: "Werte für „Ein“ (Komma-getrennt)",
  farm_channel: "Anzeige {n}",
  farm_unit: "Einheit",
  farm_kind: "Art",
  farm_k_temp: "Temperatur",
  farm_k_hum: "Luftfeuchte",
  farm_k_other: "Sonstiges",
  farm_width: "Breite (Zellen)",
  farm_pick: "– wählen –",
  farm_pick_sensor: "Sensor übernehmen",
  farm_cam_src: "Kamera-Quelle",
  farm_tip_on: "Ein",
  farm_tip_off: "Aus",
  farm_tip_unknown: "Zustand unbekannt",
  farm_tip_click_toggle: "Klicken zum Schalten",
  farm_tip_click_cam: "Klicken für Live-Bild",
  farm_hist_hint: "Der Verlauf (Graph) entsteht im Browser und geht beim Neuladen verloren.",
  farm_room_hint: "Hängt an der Rückwand: ziehen oder Pfeiltasten (←/→ seitlich, ↑/↓ Höhe). Schalter und Sensoren kommen aus „MQTT-Geräte“ in den Einstellungen.",
  farm_export: "Export",
  farm_ams_hint: "Gleicher Regalboden wie der Drucker darunter = AMS steht auf dem Drucker. Anderen Boden wählen (z. B. direkt darüber) = AMS steht auf diesem Regalboden.",
  mat_loaded_extra: "Eingelegt, aber nicht im Bestand: {list}",
  farm_board_h: "Boden {n}: Höhe (cm)",
  farm_board_hint: "Regalböden frei platzieren: Boden mit der Maus nach oben/unten ziehen oder Höhe eintragen. Pfosten oder freie Fläche ziehen verschiebt das ganze Regal.",
  farm_mode_build: "Werkstatt bauen",
  farm_mode_dev: "Geräte platzieren",
  farm_build_hint: "Zuerst Regale und Arbeitsplatten frei platzieren: per Maus ziehen oder mit den Pfeiltasten verschieben, Größe und Böden einstellen. Drucker sind gesperrt, bis Schritt 2.",
  farm_dev_hint: "Regale und Platten sind gesperrt. Drucker und AMS hinzufügen und auf Regalböden oder Platten ziehen.",
  farm_dev_nofurn: "Es gibt noch keine Regale oder Platten - zuerst Schritt 1.",
  farm_dup: "Duplizieren",
  farm_bar_idle: "Bereit",
  farm_bar_offline: "Offline",
  farm_bar_error: "Fehler",
  mat_loaded_h: "In Druckern eingelegt",
  mat_loaded_sum: "{n} Rollen in {p} Druckern",
  mat_loaded_none: "Aktuell wird keine Rolle in einem verbundenen Drucker erkannt.",
  mat_loaded_unk: "nicht im Katalog",
  mat_in_prn: "{n}× in Druckern",
  mat_slot_ams: "AMS {u} · Fach {t}",
  mat_slot_ht: "AMS HT",
  farm_zoom: "Zoom",
  tab_farm: "DruckerFarm",
  mat_diam_h: "{d} mm Material ({n} Rollen)",
  mat_brand_all: "Alle Hersteller",
  mat_f_diam: "Filamentdurchmesser",
  farm_state_offline: "Offline (ausgeschaltet)",
  farm_state_idle: "Leerlauf",
  farm_state_printing: "Druckt",
  farm_state_paused: "Pausiert",
  farm_state_error: "Fehler",
  farm_shelf: "Regal",
  farm_bench: "Arbeitsplatte",
  farm_tip_unassigned: "Keinem realen Drucker zugewiesen",
  farm_tip_file: "Datei",
  farm_tip_progress: "Fortschritt",
  farm_tip_nozzle: "Düse",
  farm_tip_bed: "Bett",
  farm_tip_chamber: "Kammer",
  farm_empty_slot: "leer",
  farm_clear_confirm: "Die gesamte virtuelle Werkstatt wirklich leeren?",
  farm_add: "Hinzufügen",
  farm_furniture: "Möbel",
  farm_sel: "Auswahl",
  farm_none_sel: "Nichts ausgewählt. Objekt anklicken.",
  farm_w: "Breite (Felder)",
  farm_d: "Tiefe (Felder)",
  farm_levels: "Regalböden",
  farm_model: "Modell",
  farm_real: "Realer Drucker",
  farm_unassigned: "– nicht zugewiesen –",
  farm_ams_printer: "Gehört zu Drucker",
  farm_ams_unit: "AMS-Nummer",
  farm_level: "Regalboden",
  farm_delete: "Löschen",
  farm_workshop: "Werkstatt",
  farm_grid: "Raster anzeigen",
  farm_clear: "Werkstatt leeren",
  farm_help: "Objekte per Maus ziehen oder mit den Pfeiltasten verschieben; Entf löscht. Drucker und AMS werden auf Regalböden oder Arbeitsplatten gestellt, wenn sie darüber liegen.",
  farm_settings: "Einstellungen",
  mat_move_up: "Nach oben",
  mat_move_down: "Nach unten",
  mat_move_left: "Nach links",
  mat_move_right: "Nach rechts",
  tab_printers: "Drucker",
  tab_material: "Materiallager",
  mat_edit_stock: "Bestand bearbeiten",
  mat_done: "Fertig",
  mat_export_json: "Export (JSON, komplett)",
  mat_export_csv: "Export (CSV)",
  mat_param: "Parameter",
  mat_zero: "aufgebraucht (0 Rollen)",
  mat_tab_order: "Nachbestellung",
  mat_new: "Eigenes Material anlegen",
  mat_custom: "Eigenes",
  mat_edit: "Bearbeiten",
  mat_delete: "Löschen",
  mat_save: "Speichern",
  mat_cancel: "Abbrechen",
  mat_f_name: "Name des Materials",
  mat_f_family: "Typ (z. B. PLA)",
  mat_f_colors: "Farben",
  mat_f_colname: "Farbname",
  mat_f_code: "Nummer (optional)",
  mat_f_addcolor: "Farbe hinzufügen",
  mat_f_err_name: "Name fehlt oder ist bereits vergeben.",
  mat_del_confirm: "Eigenes Material „{name}“ samt Bestand löschen?",
  mat_p_shore: "Shore-Härte",
  mat_qty: "Rollen",
  mat_total_rolls: "Rollen insgesamt: {n}",
  mat_reorder: "Zur Nachbestellung markieren",
  mat_order_empty: "Nichts zur Nachbestellung markiert (Warenkorb-Symbol an einer Farbe).",
  mat_order_copy: "Liste kopieren",
  mat_order_copied: "Liste in die Zwischenablage kopiert.",
  mat_order_n: "{n} Position(en)",
  mat_order_unmark: "Markierung entfernen",
  mat_btn: "Material",
  mat_title: "Material",
  mat_tab_stock: "Mein Bestand",
  mat_tab_db: "Datenbank",
  mat_tab_cmp: "Vergleich",
  mat_search: "Suchen (Material oder Farbe)",
  mat_all: "Alle Typen",
  mat_colors_n: "{n} Farben",
  mat_add: "In Bestand",
  mat_in_stock: "Im Bestand",
  mat_remove: "Entfernen",
  mat_fav: "Bevorzugt",
  mat_photo: "Eigenes Foto",
  mat_photo_rm: "Foto entfernen",
  mat_empty_stock: "Noch kein Bestand. Wechsle zur Datenbank und füge Farben mit „In Bestand“ hinzu.",
  mat_cmp_pick: "Wähle zwei Materialien zum Vergleich.",
  mat_cmp_a: "Material A",
  mat_cmp_b: "Material B",
  mat_cmp_set_a: "Als A",
  mat_cmp_set_b: "Als B",
  mat_code: "Bambu-Nr.",
  mat_best_note: "Grün = besserer Wert (höher bei Festigkeit/Steifigkeit/Hitzebeständigkeit/Zähigkeit). Leer = im Datenblatt nicht verifiziert.",
  mat_src_note: "Offline-Datenbank: Eigenschaften aus Bambu-Lab-Datenblättern (Typwerte, keine Garantie), Farbwerte SpoolmanDB (MIT), Nummern Bambu-Lab-RFID-Library. Vorschau = generierte Illustration, kein Produktfoto.",
  mat_p_colors: "Farben",
  mat_p_tm: "Schmelztemperatur (DSC)",
  mat_p_tg: "Glasübergang (Tg)",
  mat_p_vicat: "Erweichungstemp. (Vicat)",
  mat_p_hdt: "Wärmeformbeständigkeit (HDT)",
  mat_p_dens: "Dichte",
  mat_p_ts: "Zugfestigkeit (XY)",
  mat_p_el: "Bruchdehnung (XY)",
  mat_p_em: "Biege-E-Modul (XY)",
  mat_p_fs: "Biegefestigkeit (XY)",
  mat_p_imp: "Schlagzähigkeit (XY)",
  mat_p_noz: "Düsentemperatur",
  mat_p_bed: "Betttemperatur",
  mat_p_dry: "Trocknen",
  mat_p_hard: "Gehärtete Düse",
  mat_p_enc: "Gehäuse",
  mat_p_tags: "Besonderheiten",
  mat_hard_0: "nicht nötig",
  mat_hard_1: "erforderlich",
  mat_enc_0: "nein",
  mat_enc_1: "optional",
  mat_enc_2: "erforderlich",
  mat_tag_matte: "matte Oberfläche",
  mat_tag_silk: "seidenglänzend",
  mat_tag_multicolor: "mehrfarbig / Verlauf",
  mat_tag_tough: "schlagzäh",
  mat_tag_metal: "Metallic-Partikel",
  mat_tag_sparkle: "Glitzer-/Glaspartikel",
  mat_tag_marble: "Marmoroptik (Steinpulver)",
  mat_tag_foaming: "schäumt beim Druck (leicht)",
  mat_tag_wood: "Holzpartikel",
  mat_tag_glow: "nachleuchtend",
  mat_tag_translucent: "transluzent",
  mat_tag_cf: "Carbonfaser (CF)",
  mat_tag_gf: "Glasfaser (GF)",
  mat_tag_abrasive: "abrasiv (Düsenverschleiß)",
  mat_tag_solvent: "Acetonglättung möglich",
  mat_tag_uv: "UV-/wetterbeständig",
  mat_tag_hightemp: "hitzebeständig",
  mat_tag_flame: "flammhemmend (UL94 V-0)",
  mat_tag_flex: "flexibel (TPU)",
  mat_tag_hygro: "stark hygroskopisch",
  mat_tag_soluble: "wasserlöslich",
  mat_tag_support: "Stützmaterial",
  ams2_empty: "Leer",
  ams2_section_material: "Material",
  ams2_section_options: "Optionen fuer diesen Druck",
  ams2_opt_timelapse: "Zeitraffer",
  ams2_opt_timelapse_hint: "Video des Drucks aufzeichnen",
  ams2_opt_bed: "Bettnivelierung",
  ams2_opt_bed_hint: "Automatisch vor dem Druck",
  ams2_opt_flow: "Fluss-Kalibrierung",
  ams2_opt_flow_hint: "Vor dem Druck kalibrieren",
  ams2_opt_nozzle: "Duesenversatz-Kalibrierung",
  ams2_opt_nozzle_hint: "Abwaehlen, um sie zu ueberspringen",
  ams2_suggestion: "Vorschlag",
  ams2_external: "Extern",
  ams2_external_sub: "Spule ausserhalb des AMS",
  ams2_no_match: "Keine passende Farbe im AMS gefunden - bitte ein Fach waehlen oder Extern lassen.",
  ams2_no_filaments: "Konnte keine Filament-Infos aus der Datei lesen - der Druck kann ohne AMS-Zuordnung (externe Spule) gestartet werden.",
  ams2_no_trays: "Keine aktuellen AMS-Fach-Daten vom Drucker verfuegbar - der Druck kann ohne automatische Zuordnung gestartet werden.",
  modal_edit_printer_title: "Drucker bearbeiten",
  hint_keep_secret: "Leer lassen = unveraendert",
  printer_saved: "Drucker gespeichert.",
  gq_title: "Globale Warteschlange",
  gq_hint: "Alle Drucker teilen sich EINE Warteschlange: jeder Auftrag landet dort, und der naechste freie Drucker kann ihn per \"Druckraum leer\" uebernehmen. Nur moeglich, wenn alle Drucker derselben Familie angehoeren (gleicher Typ, bei Bambu Lab dieselbe Druckerfamilie).",
  gq_label: "Globale Warteschlange aktivieren",
  gq_reason_too_few: "Nicht moeglich: es werden mindestens 2 Drucker benoetigt.",
  gq_reason_mixed_type: "Nicht moeglich: die Drucker haben verschiedene Typen.",
  gq_reason_unsupported_type: "Nicht moeglich: Drucker dieses Typs unterstuetzen keine Warteschlange.",
  gq_reason_mixed_family: "Nicht moeglich: die Drucker gehoeren nicht alle derselben Familie an.",
  gq_enabled_toast: "Globale Warteschlange aktiviert - bestehende Auftraege wurden zusammengefuehrt.",
  gq_disabled_toast: "Globale Warteschlange deaktiviert - Auftraege liegen jetzt in der Warteschlange des ersten Druckers.",
  log_title: "Log",
  log_hint: "Konsolenausgabe des Dashboards (letzte Zeilen, aktualisiert sich automatisch). Hilfreich zur Fehlersuche, z. B. beim Druckstart.",
  log_copy: "Kopieren",
  log_clear: "Leeren",
  log_autoscroll: "Automatisch scrollen",
  log_copied: "Log kopiert.",
  log_copy_select: "Log markiert - bitte mit Strg+C kopieren.",
  upd_section_title: "Programm-Update",
  upd_section_hint: "Prueft das GitHub-Repo auf eine neuere Version und installiert sie. Das Dashboard startet dabei kurz neu (Quellcode- und EXE-Betrieb).",
  upd_available: "Neue Version {latest} verfuegbar (installiert: {cur}).",
  upd_release_pending: "Version {v} ist verfuegbar, aber das EXE-Release ist noch nicht fertig gebaut (GitHub Actions) - bitte spaeter erneut versuchen.",
  upd_platform: "Version {v} ist verfuegbar, fuer diese Plattform gibt es aber kein Release-Paket.",
  upd_title: "Auf neue Version pruefen und aus GitHub installieren",
  upd_check_failed: "Update-Pruefung fehlgeschlagen:",
  upd_up_to_date: "Bereits aktuell (v{v}).",
  upd_confirm: "Neue Version {latest} verfuegbar (installiert: {cur}). Jetzt aus GitHub installieren? Das Dashboard startet dabei kurz neu.",
  upd_installing: "Update wird installiert ...",
  upd_failed: "Update fehlgeschlagen:",
  upd_restarting: "Update auf v{v} installiert - Dashboard startet neu ...",
  upd_manual_restart: "Dashboard antwortet nicht - bitte manuell neu starten und Seite neu laden.",
  btn_back_to_operation: "Zur Bedienung",
  btn_save: "Speichern",
  settings_language_title: "Sprache",
  settings_language_hint: "Oberflaechensprache des Dashboards - wirkt sich sofort auf alle Labels, Schaltflaechen und Hinweistexte aus. Fehlermeldungen vom Server bleiben unabhaengig von dieser Einstellung auf Deutsch.",
  settings_printers_title: "Drucker verwalten",
  settings_printers_hint: "Hinzufuegen, entfernen, einem Raum zuweisen und die Anzeige-Reihenfolge aendern. Die Kamera-Anzeige und alle Druckfunktionen bleiben im Bedien-Modus.",
  btn_add_printer: "+ Drucker hinzufuegen",
  settings_farmbot_hint: "Eigenstaendige Druckauftrags-Warteschlange(n), die automatisch einem gerade freien Drucker der gewaehlten Hersteller-/Familienauswahl zugewiesen werden - unabhaengig von der Warteschlange einzelner Drucker. Aktiviert erscheint je FarmBot ein eigenes Feld oberhalb der Drucker im Bedien-Modus.",
  btn_add_farmbot: "+ FarmBot hinzufuegen",
  settings_groups_title: "Raeume / Gruppen",
  settings_groups_hint: "Drucker koennen im Bedien-Modus nach Raum gruppiert angezeigt werden. Ein geloeschter Raum loescht KEINE Drucker - sie erscheinen danach unter \"Ohne Raum\".",
  placeholder_new_group_name: "Name des neuen Raums (z. B. Werkstatt)",
  btn_add_group: "+ Raum anlegen",
  settings_cameras_title: "Externe RTSP-Kameras",
  settings_cameras_hint: "Zusaetzlich zu den Drucker-eigenen Kameras koennen beliebige weitere RTSP(S)-Kameras hinterlegt werden (z. B. eine Raumuebersicht) - sie erscheinen danach als eigene Kachel im Bedien-Modus, im zugewiesenen Raum (oder unter \"Ohne Raum\"). Bei Bedarf mit eigener Anmeldung (Benutzername/Passwort). Benoetigt FFmpeg (siehe README/LINUX-INSTALL.md), genau wie die RTSPS-Kamera der X1/P1/P2/H2/X2-Serie.",
  btn_add_camera: "+ Kamera hinzufuegen",
  settings_mqtt_title: "MQTT-Geraete (Sensoren/Schalter)",
  settings_mqtt_hint: "Zweiter, von den Druckern unabhaengiger MQTT-Broker fuer frei definierte Sensoren (Anzeige eines Werts, mit Verlaufsdiagramm) und Schaltflaechen (senden fester An-/Aus-Nachrichten) - wahlweise je Drucker oder eigenstaendig (siehe \"Kein Drucker\" beim Anlegen).",
  field_broker_settings: "Broker-Einstellungen",
  label_enabled: "Aktiviert",
  label_broker_address: "Broker-Adresse",
  label_port: "Port",
  label_username_optional: "Benutzername (optional)",
  label_password_optional_unchanged: "Passwort (optional, leer lassen = unveraendert)",
  label_use_tls: "TLS verwenden",
  btn_save_broker_settings: "Broker-Einstellungen speichern",
  field_sensors_switches: "Sensoren & Schalter",
  settings_history_title: "Druckverlauf",
  label_history_max_jobs: "Maximal gespeicherte Druckauftraege je Drucker (leer lassen = unbegrenzt)",
  hint_history_save: "Wird ueber den \"Speichern\"-Knopf oben neben \"← Zur Bedienung\" gesichert (siehe dort) - gilt nur fuer dieses Feld.",
  modal_camera_add_title: "Kamera hinzufuegen",
  label_name: "Name",
  label_rtsp_url: "RTSP(S)-URL",
  hint_camera_credentials: "Ohne Zugangsdaten in der URL selbst - die beiden Felder unten werden automatisch (inkl. Sonderzeichen) eingebaut.",
  label_password_optional: "Passwort (optional)",
  label_room_optional: "Raum (optional)",
  option_no_room: "Kein Raum",
  btn_cancel: "Abbrechen",
  modal_add_printer_title: "Neuen Drucker hinzufuegen",
  label_printer_type: "Druckertyp",
  type_formlabs: "Formlabs (Drucker)",
  type_creality_other: "Creality (sonstiger Klipper-Drucker)",
  label_device_ip: "IP-Adresse des Geraets",
  label_access_code: "Access Code (LAN-Modus, Drucker-Display → Einstellungen)",
  label_serial: "Seriennummer",
  label_printer_family: "Druckerfamilie",
  hint_bambu_family: "Bestimmt, welche Verbindungseinstellung fuer den Datei-Upload beim ersten Versuch benutzt wird (X1- und A1-Serie brauchen unterschiedliche, teils gegensaetzliche Einstellungen). Bei falscher Wahl wird automatisch die jeweils andere Einstellung im zweiten Versuch ausprobiert - der Druck funktioniert also so oder so, eine korrekte Auswahl spart nur einen Fehlversuch. Fuer die H2-, P1-, P2- und X2-Serie liegen noch keine eigenen Erkenntnisse vor - sie nutzen vorerst dieselbe Einstellung wie die X1-Serie.",
  hint_formlabs: "Benoetigt den lokal laufenden \"PreFormServer\" (Formlabs Local API, Teil der PreForm-Installation) - siehe README.",
  label_api_key: "API-Key",
  label_use_https: "HTTPS verwenden",
  label_webcam_url_optional: "Webcam-URL (optional)",
  hint_creality_moonraker: "Benoetigt Moonraker auf dem Drucker (bei werkseitigen K1/K1C/K1 Max/K1 SE muss dafuer erst per SSH \"gerootet\" werden) - siehe README.",
  label_api_key_optional_see_readme: "API-Key (meist nicht noetig, siehe README)",
  label_moonraker_port: "Moonraker-Port",
  hint_ultimaker_api: "Nutzt die offizielle, unauthentifizierte lokale Ultimaker-API - kein Login/API-Key noetig, siehe README.",
  label_port_optional: "Port (optional)",
  btn_add: "Hinzufuegen",
  modal_ams_title: "AMS-Zuordnung pruefen",
  label_timelapse: "Zeitraffer-Aufnahme fuer diesen Druck aufzeichnen",
  label_bed_leveling: "Automatische Bettnivelierung fuer diesen Druck",
  label_flow_cali: "Fluss-Kalibrierung fuer diesen Druck",
  btn_start_print: "Drucken starten",
  modal_history_title: "Druckauftrags-Verlauf",
  btn_close: "Schliessen",
  sort_newest_first: "Sortierung: Neueste zuerst",
  modal_queue_title: "Warteschlange",
  btn_bed_empty_send_next: "Druckraum leer - naechsten senden",
  dz_drop_to_queue: "Datei hier ablegen, um sie in die Warteschlange zu legen",
  dz_or: "oder",
  dz_choose_file: "Datei auswaehlen",
  modal_assign_title: "Auftrag zuweisen",
  label_target_printer: "Ziel-Drucker",
  btn_assign: "Zuweisen",
  btn_start_next_print: "Naechsten Druck starten",
  hint_farmbot_manual_reorder: "Reihenfolge laesst sich per ▲/▼ haendisch aendern - bei der naechsten hochgeladenen Datei wird automatisch wieder umsortiert.",
  dz_drop_to_farmbot_queue: "Datei hier ablegen, um sie dieser FarmBot-Warteschlange hinzuzufuegen",
  modal_farmbot_bed_title: "Druckraum freigeben",
  btn_other_printer: "Anderer Drucker",
  btn_bed_free: "Druckraum frei",
  label_name_suffix_optional: "Namenszusatz (optional)",
  label_manufacturer: "Hersteller",
  hint_farmbot_ultimaker: "Es werden nur bereits mit dem Dashboard gekoppelte Ultimaker-Drucker beruecksichtigt (siehe \"Drucker verwalten\").",
  label_workday_from: "Arbeitstag von",
  label_workday_to: "Arbeitstag bis",
  label_max_queue_days: "Maximale Wartezeit in der Warteschlange (Tage)",
  hint_max_queue_days: "Auftraege, die diese Wartezeit erreichen, werden bei der naechsten automatischen Neuberechnung der Reihenfolge unabhaengig von ihrer Druckdauer vorrangig abgearbeitet.",
  temp_nozzle: "Duese",
  temp_bed: "Bett",
  temp_chamber: "Kammer",
  tooltip_show_camera: "Kamera anzeigen",
  tooltip_history: "Druckauftrags-Verlauf",
  ams_filament_title: "AMS / Filament",
  empty_no_printers: "Noch keine Drucker hinterlegt.",
  btn_add_printer_empty: "+ Drucker hinzufuegen",
  dz_hint_developer_mode: "Erfordert Developer Mode / LAN-Modus am Drucker",
  dz_hint_cura_export: "Export aus Cura, z. B. ueber \"Datei speichern\"",
  camera_type_badge: "Kamera",
  switch_type_badge: "Schalter",
  sensor_type_badge: "Sensor",
  btn_on: "Ein",
  btn_off: "Aus",
  hint_octoprint_no_chamber: "OctoPrint liefert keine Kammertemperatur / kein AMS-Aequivalent.",
  hint_creality_chamber: "Ueber Moonraker angebunden. Kammertemperatur nur sichtbar, falls im Klipper-Setup ein entsprechender Sensor konfiguriert ist.",
  hint_ultimaker_no_chamber: "Ultimaker-Desktopdrucker haben keinen Kammertemperatursensor.",
  title_progress_thumb: "Vorschau des aktuellen/letzten Druckauftrags",
  farmbot_sub_ultimaker: "Ultimaker",
  farmbot_sub_bambu: "Bambu Lab &middot; {family}",
  farmbot_sub_suffix: " &middot; Arbeitstag {start}&ndash;{end} Uhr &middot; max. {days} Tage Wartezeit",
  farmbot_fits_text: "{fits} von {total} Auftraegen koennen rechnerisch heute noch gestartet werden (der jeweils letzte darf dabei unbeaufsichtigt ueber den Feierabend hinaus weiterdrucken).",
  farmbot_queue_empty: "Warteschlange ist leer.",
  farmbot_queue_waiting_badge: "{count} wartend",
  btn_farmbot_queue: "Warteschlange",
  farmbot_dz_gcode: "Fertig gesclicte .gcode-Datei hier ablegen",
  farmbot_dz_gcode3mf: "Fertig gesclicte .gcode.3mf-Datei hier ablegen",
  btn_farmbot_start_next: "Naechsten Druck starten",
  btn_edit: "Bearbeiten",
  btn_delete: "Loeschen",
  btn_show: "Anzeigen",
  btn_remove: "Entfernen",
  btn_enable: "Aktivieren",
  btn_disable: "Deaktivieren",
  empty_no_farmbots: "Noch kein FarmBot angelegt.",
  farmbot_disabled_hint: "(deaktiviert)",
  farmbot_manage_sub_suffix: " &middot; Arbeitstag {start}&ndash;{end} Uhr &middot; max. {days} Tage",
  sort_alpha: "Sortierung: A-Z",
  history_empty: "Noch keine Druckauftraege ueber das Dashboard gesendet.",
  farmbot_queue_modal_title_suffix: " - Warteschlange",
  farmbot_default_name: "FarmBot",
  loading_generic: "Wird geladen ...",
  field_current_file: "Aktuelle Datei",
  btn_abort_print: "Abbrechen",
  confirm_abort_print: "Laufenden Druck wirklich abbrechen? Dies kann nicht rueckgaengig gemacht werden.",
  toast_abort_sent: "Abbrechen angefordert.",
  toast_abort_failed: "Abbrechen fehlgeschlagen.",
  toast_abort_network_error: "Netzwerkfehler beim Abbrechen."
},
en: {
  layout_switch_title: "Card layout",
  btn_settings: "Settings",
  upd_btn: "Update",
  stor_title: "Print file location",
  stor_hint: "Folder for print history, queues and the FarmBot queue (the sent .gcode.3mf/.gcode files). Settings (config.json), the material stock and the PrinterFarm stay in the program folder. The folder is on the computer running the dashboard.",
  stor_browse: "Browse...",
  stor_reset: "Default",
  stor_move: "Move existing files to the new location",
  stor_apply: "Apply location",
  stor_current: "Current:",
  stor_default_tag: "default",
  stor_size: "{n} files, {s}",
  stor_modal_title: "Choose folder",
  stor_newfolder: "+ New folder",
  stor_newfolder_prompt: "Name of the new folder:",
  stor_choose: "Choose this folder",
  stor_empty: "No subfolders",
  stor_not_writable: "Warning: this folder is not writable.",
  stor_moving: "Moving... {a}/{b} files ({s} of {p})",
  stor_finishing: "Finishing...",
  stor_done: "Location changed.",
  stor_failed: "Operation failed.",
  stor_same: "This is already the current location.",
  stor_need_path: "Please enter a folder.",
  stor_confirm_move: "Move print files to {p}? The old files will be deleted afterwards.",
  stor_confirm_switch: "Change location to {p}? Existing files stay at the old location and will no longer be visible.",
  stor_switched: "Location changed.",
  restart_title: "Restart service",
  restart_hint: "Restarts the dashboard (e.g. after editing config.json or when a connection hangs). The page reloads automatically afterwards.",
  restart_btn: "Restart service",
  restart_confirm: "Restart the dashboard now? Running uploads and camera streams will be interrupted briefly.",
  restart_running: "Dashboard is restarting ...",
  restart_failed: "The restart could not be triggered.",
  farm_tip_ams_temp: "Temperature",
  farm_tip_ams_hum: "Humidity",
  farm_tip_level: "Level {n}",
  farm_drop_none: "Please drop the file onto a printer.",
  farm_drop_unassigned: "No real printer is assigned to this printer yet.",
  farm_drop_unsupported: "This printer type does not support printing by drag & drop.",
  farm_tip_drop: "Drop a G-code file here to print",
  farm_room: "Room & equipment",
  farm_fan: "Exhaust fan",
  farm_sensor: "Sensor display",
  farm_camera: "Camera",
  farm_lamp: "Light",
  farm_label: "Label",
  farm_xpos: "Position on wall (cells)",
  farm_height: "Height (cm)",
  farm_switch_src: "Switch (MQTT)",
  farm_state_src: "State source (optional)",
  farm_topic: "MQTT topic",
  farm_on_vals: "Values meaning \"on\" (comma separated)",
  farm_channel: "Reading {n}",
  farm_unit: "Unit",
  farm_kind: "Type",
  farm_k_temp: "Temperature",
  farm_k_hum: "Humidity",
  farm_k_other: "Other",
  farm_width: "Width (cells)",
  farm_pick: "- choose -",
  farm_pick_sensor: "Take over sensor",
  farm_cam_src: "Camera source",
  farm_tip_on: "On",
  farm_tip_off: "Off",
  farm_tip_unknown: "state unknown",
  farm_tip_click_toggle: "Click to switch",
  farm_tip_click_cam: "Click for live image",
  farm_hist_hint: "The graph history is kept in the browser and is lost on reload.",
  farm_room_hint: "Hangs on the back wall: drag or use arrow keys (left/right sideways, up/down height). Switches and sensors come from \"MQTT devices\" in the settings.",
  farm_export: "Export",
  farm_ams_hint: "Same shelf board as the printer below = AMS sits on the printer. Pick another board (e.g. directly above) = AMS sits on that board.",
  mat_loaded_extra: "Loaded but not in stock: {list}",
  farm_board_h: "Board {n}: height (cm)",
  farm_board_hint: "Place shelf boards freely: drag a board up/down with the mouse or enter its height. Dragging a post or empty area moves the whole shelf.",
  farm_mode_build: "Build workshop",
  farm_mode_dev: "Place devices",
  farm_build_hint: "First place shelves and workbenches freely: drag with the mouse or move with the arrow keys, set size and boards. Printers are locked until step 2.",
  farm_dev_hint: "Shelves and benches are locked. Add printers and AMS units and drag them onto shelf boards or benches.",
  farm_dev_nofurn: "There are no shelves or benches yet - do step 1 first.",
  farm_dup: "Duplicate",
  farm_bar_idle: "Ready",
  farm_bar_offline: "Offline",
  farm_bar_error: "Error",
  mat_loaded_h: "Loaded in printers",
  mat_loaded_sum: "{n} spools in {p} printers",
  mat_loaded_none: "No spool is currently detected in a connected printer.",
  mat_loaded_unk: "not in catalog",
  mat_in_prn: "{n}× in printers",
  mat_slot_ams: "AMS {u} · slot {t}",
  mat_slot_ht: "AMS HT",
  farm_zoom: "Zoom",
  tab_farm: "Printer farm",
  mat_diam_h: "{d} mm material ({n} spools)",
  mat_brand_all: "All brands",
  mat_f_diam: "Filament diameter",
  farm_state_offline: "Offline (powered off)",
  farm_state_idle: "Idle",
  farm_state_printing: "Printing",
  farm_state_paused: "Paused",
  farm_state_error: "Error",
  farm_shelf: "Shelf",
  farm_bench: "Workbench",
  farm_tip_unassigned: "Not assigned to a real printer",
  farm_tip_file: "File",
  farm_tip_progress: "Progress",
  farm_tip_nozzle: "Nozzle",
  farm_tip_bed: "Bed",
  farm_tip_chamber: "Chamber",
  farm_empty_slot: "empty",
  farm_clear_confirm: "Really clear the whole virtual workshop?",
  farm_add: "Add",
  farm_furniture: "Furniture",
  farm_sel: "Selection",
  farm_none_sel: "Nothing selected. Click an object.",
  farm_w: "Width (cells)",
  farm_d: "Depth (cells)",
  farm_levels: "Shelf boards",
  farm_model: "Model",
  farm_real: "Real printer",
  farm_unassigned: "– unassigned –",
  farm_ams_printer: "Belongs to printer",
  farm_ams_unit: "AMS number",
  farm_level: "Shelf board",
  farm_delete: "Delete",
  farm_workshop: "Workshop",
  farm_grid: "Show grid",
  farm_clear: "Clear workshop",
  farm_help: "Drag objects with the mouse or move them with the arrow keys; Del removes. Printers and AMS units sit on shelf boards or workbenches when placed over them.",
  farm_settings: "Settings",
  mat_move_up: "Move up",
  mat_move_down: "Move down",
  mat_move_left: "Move left",
  mat_move_right: "Move right",
  tab_printers: "Printers",
  tab_material: "Material stock",
  mat_edit_stock: "Edit stock",
  mat_done: "Done",
  mat_export_json: "Export (JSON, complete)",
  mat_export_csv: "Export (CSV)",
  mat_param: "Parameters",
  mat_zero: "used up (0 spools)",
  mat_tab_order: "Reorder list",
  mat_new: "Add own material",
  mat_custom: "Custom",
  mat_edit: "Edit",
  mat_delete: "Delete",
  mat_save: "Save",
  mat_cancel: "Cancel",
  mat_f_name: "Material name",
  mat_f_family: "Type (e.g. PLA)",
  mat_f_colors: "Colors",
  mat_f_colname: "Color name",
  mat_f_code: "Number (optional)",
  mat_f_addcolor: "Add color",
  mat_f_err_name: "Name missing or already used.",
  mat_del_confirm: "Delete custom material \"{name}\" including its stock?",
  mat_p_shore: "Shore hardness",
  mat_qty: "Spools",
  mat_total_rolls: "Total spools: {n}",
  mat_reorder: "Mark for reorder",
  mat_order_empty: "Nothing marked for reorder (cart icon on a color).",
  mat_order_copy: "Copy list",
  mat_order_copied: "List copied to clipboard.",
  mat_order_n: "{n} item(s)",
  mat_order_unmark: "Unmark",
  mat_btn: "Material",
  mat_title: "Materials",
  mat_tab_stock: "My stock",
  mat_tab_db: "Database",
  mat_tab_cmp: "Compare",
  mat_search: "Search (material or color)",
  mat_all: "All types",
  mat_colors_n: "{n} colors",
  mat_add: "Add to stock",
  mat_in_stock: "In stock",
  mat_remove: "Remove",
  mat_fav: "Favorite",
  mat_photo: "Own photo",
  mat_photo_rm: "Remove photo",
  mat_empty_stock: "No stock yet. Open the database and add colors with “Add to stock”.",
  mat_cmp_pick: "Pick two materials to compare.",
  mat_cmp_a: "Material A",
  mat_cmp_b: "Material B",
  mat_cmp_set_a: "As A",
  mat_cmp_set_b: "As B",
  mat_code: "Bambu no.",
  mat_best_note: "Green = better value (higher strength/stiffness/heat resistance/toughness). Empty = not verified in datasheet.",
  mat_src_note: "Offline database: properties from Bambu Lab datasheets (typical values, no guarantee), colors from SpoolmanDB (MIT), codes from Bambu-Lab-RFID-Library. Preview = generated illustration, not a product photo.",
  mat_p_colors: "Colors",
  mat_p_tm: "Melting temp. (DSC)",
  mat_p_tg: "Glass transition (Tg)",
  mat_p_vicat: "Softening temp. (Vicat)",
  mat_p_hdt: "Heat deflection (HDT)",
  mat_p_dens: "Density",
  mat_p_ts: "Tensile strength (XY)",
  mat_p_el: "Elongation at break (XY)",
  mat_p_em: "Flexural modulus (XY)",
  mat_p_fs: "Flexural strength (XY)",
  mat_p_imp: "Impact strength (XY)",
  mat_p_noz: "Nozzle temp.",
  mat_p_bed: "Bed temp.",
  mat_p_dry: "Drying",
  mat_p_hard: "Hardened nozzle",
  mat_p_enc: "Enclosure",
  mat_p_tags: "Features",
  mat_hard_0: "not required",
  mat_hard_1: "required",
  mat_enc_0: "no",
  mat_enc_1: "optional",
  mat_enc_2: "required",
  mat_tag_matte: "matte finish",
  mat_tag_silk: "silky gloss",
  mat_tag_multicolor: "multi-color / gradient",
  mat_tag_tough: "impact-tough",
  mat_tag_metal: "metallic particles",
  mat_tag_sparkle: "sparkle / glass particles",
  mat_tag_marble: "marble look (stone powder)",
  mat_tag_foaming: "foams when printing (lightweight)",
  mat_tag_wood: "wood particles",
  mat_tag_glow: "glow in the dark",
  mat_tag_translucent: "translucent",
  mat_tag_cf: "carbon fiber (CF)",
  mat_tag_gf: "glass fiber (GF)",
  mat_tag_abrasive: "abrasive (nozzle wear)",
  mat_tag_solvent: "acetone smoothing possible",
  mat_tag_uv: "UV / weather resistant",
  mat_tag_hightemp: "heat resistant",
  mat_tag_flame: "flame retardant (UL94 V-0)",
  mat_tag_flex: "flexible (TPU)",
  mat_tag_hygro: "highly hygroscopic",
  mat_tag_soluble: "water soluble",
  mat_tag_support: "support material",
  ams2_empty: "Empty",
  ams2_section_material: "Material",
  ams2_section_options: "Options for this print",
  ams2_opt_timelapse: "Timelapse",
  ams2_opt_timelapse_hint: "Record a video of the print",
  ams2_opt_bed: "Bed leveling",
  ams2_opt_bed_hint: "Automatically before printing",
  ams2_opt_flow: "Flow calibration",
  ams2_opt_flow_hint: "Calibrate before printing",
  ams2_opt_nozzle: "Nozzle offset calibration",
  ams2_opt_nozzle_hint: "Untick to skip it",
  ams2_suggestion: "Suggested",
  ams2_external: "External",
  ams2_external_sub: "Spool outside the AMS",
  ams2_no_match: "No matching colour found in the AMS - pick a slot or keep External.",
  ams2_no_filaments: "Could not read filament info from the file - the print can be started without an AMS assignment (external spool).",
  ams2_no_trays: "No current AMS slot data from the printer - the print can be started without automatic assignment.",
  modal_edit_printer_title: "Edit printer",
  hint_keep_secret: "Leave empty = unchanged",
  printer_saved: "Printer saved.",
  gq_title: "Global queue",
  gq_hint: "All printers share ONE queue: every job goes there and the next free printer can take it via \"Bed clear\". Only possible if all printers belong to the same family (same type, for Bambu Lab the same printer family).",
  gq_label: "Enable global queue",
  gq_reason_too_few: "Not possible: at least 2 printers are required.",
  gq_reason_mixed_type: "Not possible: the printers have different types.",
  gq_reason_unsupported_type: "Not possible: printers of this type do not support a queue.",
  gq_reason_mixed_family: "Not possible: the printers do not all belong to the same family.",
  gq_enabled_toast: "Global queue enabled - existing jobs were merged.",
  gq_disabled_toast: "Global queue disabled - jobs now sit in the queue of the first printer.",
  log_title: "Log",
  log_hint: "Dashboard console output (latest lines, refreshes automatically). Useful for troubleshooting, e.g. when starting a print.",
  log_copy: "Copy",
  log_clear: "Clear",
  log_autoscroll: "Auto-scroll",
  log_copied: "Log copied.",
  log_copy_select: "Log selected - please copy with Ctrl+C.",
  upd_section_title: "Program update",
  upd_section_hint: "Checks the GitHub repo for a newer version and installs it. The dashboard restarts briefly (source and EXE builds).",
  upd_available: "New version {latest} available (installed: {cur}).",
  upd_release_pending: "Version {v} is available, but its EXE release is not built yet (GitHub Actions) - please try again later.",
  upd_platform: "Version {v} is available, but there is no release package for this platform.",
  upd_title: "Check for a new version and install it from GitHub",
  upd_check_failed: "Update check failed:",
  upd_up_to_date: "Already up to date (v{v}).",
  upd_confirm: "New version {latest} available (installed: {cur}). Install it from GitHub now? The dashboard will restart briefly.",
  upd_installing: "Installing update ...",
  upd_failed: "Update failed:",
  upd_restarting: "Updated to v{v} - dashboard is restarting ...",
  upd_manual_restart: "Dashboard is not responding - please restart it manually and reload the page.",
  btn_back_to_operation: "Back to operation",
  btn_save: "Save",
  settings_language_title: "Language",
  settings_language_hint: "Interface language of the dashboard - takes effect immediately on all labels, buttons and hint texts. Error messages from the server stay in German regardless of this setting.",
  settings_printers_title: "Manage printers",
  settings_printers_hint: "Add, remove, assign to a room and change the display order. The camera view and all print functions remain in operation mode.",
  btn_add_printer: "+ Add printer",
  settings_farmbot_hint: "Standalone print-job queue(s) that are automatically assigned to a currently free printer matching the selected manufacturer/family - independent of any individual printer's own queue. When enabled, each FarmBot shows its own tile above the printers in operation mode.",
  btn_add_farmbot: "+ Add FarmBot",
  settings_groups_title: "Rooms / groups",
  settings_groups_hint: "Printers can be shown grouped by room in operation mode. Deleting a room does NOT delete any printers - they then appear under \"No room\".",
  placeholder_new_group_name: "Name of the new room (e.g. workshop)",
  btn_add_group: "+ Create room",
  settings_cameras_title: "External RTSP cameras",
  settings_cameras_hint: "In addition to the printers' built-in cameras, any number of other RTSP(S) cameras can be added (e.g. a room overview) - they then appear as their own tile in operation mode, in the assigned room (or under \"No room\"). Optionally with its own login (username/password). Requires FFmpeg (see README/LINUX-INSTALL.md), just like the RTSPS camera of the X1/P1/P2/H2/X2 series.",
  btn_add_camera: "+ Add camera",
  settings_mqtt_title: "MQTT devices (sensors/switches)",
  settings_mqtt_hint: "A second MQTT broker, independent of the printers, for freely defined sensors (display of a value, with a history chart) and switches (sending fixed on/off messages) - either per printer or standalone (see \"No printer\" when creating one).",
  field_broker_settings: "Broker settings",
  label_enabled: "Enabled",
  label_broker_address: "Broker address",
  label_port: "Port",
  label_username_optional: "Username (optional)",
  label_password_optional_unchanged: "Password (optional, leave blank = unchanged)",
  label_use_tls: "Use TLS",
  btn_save_broker_settings: "Save broker settings",
  field_sensors_switches: "Sensors & switches",
  settings_history_title: "Print history",
  label_history_max_jobs: "Maximum stored print jobs per printer (leave blank = unlimited)",
  hint_history_save: "Saved via the \"Save\" button above next to \"← Back to operation\" (see there) - applies only to this field.",
  modal_camera_add_title: "Add camera",
  label_name: "Name",
  label_rtsp_url: "RTSP(S) URL",
  hint_camera_credentials: "Without credentials in the URL itself - the two fields below are inserted automatically (including special characters).",
  label_password_optional: "Password (optional)",
  label_room_optional: "Room (optional)",
  option_no_room: "No room",
  btn_cancel: "Cancel",
  modal_add_printer_title: "Add new printer",
  label_printer_type: "Printer type",
  type_formlabs: "Formlabs (printer)",
  type_creality_other: "Creality (other Klipper printer)",
  label_device_ip: "IP address of the device",
  label_access_code: "Access code (LAN mode, printer display → settings)",
  label_serial: "Serial number",
  label_printer_family: "Printer family",
  hint_bambu_family: "Determines which connection setting is used for the first file-upload attempt (the X1 and A1 series need different, partly opposite settings). If the wrong one is chosen, the other setting is automatically tried on the second attempt - printing works either way, a correct choice only saves one failed attempt. There is no dedicated data yet for the H2, P1, P2 and X2 series - they currently use the same setting as the X1 series.",
  hint_formlabs: "Requires the locally running \"PreFormServer\" (Formlabs Local API, part of the PreForm installation) - see README.",
  label_api_key: "API key",
  label_use_https: "Use HTTPS",
  label_webcam_url_optional: "Webcam URL (optional)",
  hint_creality_moonraker: "Requires Moonraker on the printer (factory K1/K1C/K1 Max/K1 SE units must first be \"rooted\" via SSH) - see README.",
  label_api_key_optional_see_readme: "API key (usually not needed, see README)",
  label_moonraker_port: "Moonraker port",
  hint_ultimaker_api: "Uses the official, unauthenticated local Ultimaker API - no login/API key needed, see README.",
  label_port_optional: "Port (optional)",
  btn_add: "Add",
  modal_ams_title: "Check AMS assignment",
  label_timelapse: "Record a timelapse for this print",
  label_bed_leveling: "Automatic bed leveling for this print",
  label_flow_cali: "Flow calibration for this print",
  btn_start_print: "Start print",
  modal_history_title: "Print history",
  btn_close: "Close",
  sort_newest_first: "Sort: newest first",
  modal_queue_title: "Queue",
  btn_bed_empty_send_next: "Bed empty - send next",
  dz_drop_to_queue: "Drop a file here to add it to the queue",
  dz_or: "or",
  dz_choose_file: "Choose file",
  modal_assign_title: "Assign job",
  label_target_printer: "Target printer",
  btn_assign: "Assign",
  btn_start_next_print: "Start next print",
  hint_farmbot_manual_reorder: "The order can be changed manually with ▲/▼ - it will be re-sorted automatically again the next time a file is uploaded.",
  dz_drop_to_farmbot_queue: "Drop a file here to add it to this FarmBot's queue",
  modal_farmbot_bed_title: "Free up print bed",
  btn_other_printer: "Other printer",
  btn_bed_free: "Bed free",
  label_name_suffix_optional: "Name suffix (optional)",
  label_manufacturer: "Manufacturer",
  hint_farmbot_ultimaker: "Only Ultimaker printers already paired with the dashboard are considered (see \"Manage printers\").",
  label_workday_from: "Workday from",
  label_workday_to: "Workday to",
  label_max_queue_days: "Maximum wait time in the queue (days)",
  hint_max_queue_days: "Jobs that reach this wait time are processed with priority, regardless of print duration, the next time the order is recalculated automatically.",
  temp_nozzle: "Nozzle",
  temp_bed: "Bed",
  temp_chamber: "Chamber",
  tooltip_show_camera: "Show camera",
  tooltip_history: "Print history",
  ams_filament_title: "AMS / filament",
  empty_no_printers: "No printers added yet.",
  btn_add_printer_empty: "+ Add printer",
  dz_hint_developer_mode: "Requires Developer Mode / LAN mode on the printer",
  dz_hint_cura_export: "Exported from Cura, e.g. via \"Save to file\"",
  camera_type_badge: "Camera",
  switch_type_badge: "Switch",
  sensor_type_badge: "Sensor",
  btn_on: "On",
  btn_off: "Off",
  hint_octoprint_no_chamber: "OctoPrint does not provide a chamber temperature / no AMS equivalent.",
  hint_creality_chamber: "Connected via Moonraker. Chamber temperature only visible if a corresponding sensor is configured in the Klipper setup.",
  hint_ultimaker_no_chamber: "Ultimaker desktop printers have no chamber temperature sensor.",
  title_progress_thumb: "Preview of the current/last print job",
  farmbot_sub_ultimaker: "Ultimaker",
  farmbot_sub_bambu: "Bambu Lab &middot; {family}",
  farmbot_sub_suffix: " &middot; Workday {start}&ndash;{end} &middot; max. {days} days wait time",
  farmbot_fits_text: "{fits} of {total} jobs can theoretically still be started today (the last one may keep printing unattended beyond closing time).",
  farmbot_queue_empty: "Queue is empty.",
  farmbot_queue_waiting_badge: "{count} waiting",
  btn_farmbot_queue: "Queue",
  farmbot_dz_gcode: "Drop a sliced .gcode file here",
  farmbot_dz_gcode3mf: "Drop a sliced .gcode.3mf file here",
  btn_farmbot_start_next: "Start next print",
  btn_edit: "Edit",
  btn_delete: "Delete",
  btn_show: "Show",
  btn_remove: "Remove",
  btn_enable: "Enable",
  btn_disable: "Disable",
  empty_no_farmbots: "No FarmBot set up yet.",
  farmbot_disabled_hint: "(disabled)",
  farmbot_manage_sub_suffix: " &middot; Workday {start}&ndash;{end} &middot; max. {days} days",
  sort_alpha: "Sort: A-Z",
  history_empty: "No print jobs sent via the dashboard yet.",
  farmbot_queue_modal_title_suffix: " - Queue",
  farmbot_default_name: "FarmBot",
  loading_generic: "Loading ...",
  field_current_file: "Current file",
  btn_abort_print: "Abort",
  confirm_abort_print: "Really abort the running print? This cannot be undone.",
  toast_abort_sent: "Abort requested.",
  toast_abort_failed: "Failed to abort.",
  toast_abort_network_error: "Network error while aborting."
},
fr: {
  layout_switch_title: "Disposition des cartes",
  btn_settings: "Parametres",
  upd_btn: "Mise a jour",
  stor_title: "Emplacement des fichiers d'impression",
  stor_hint: "Dossier pour l'historique, les files d'attente et la file FarmBot (fichiers .gcode.3mf/.gcode envoyés). Les réglages (config.json), le stock de matériaux et la ferme restent dans le dossier du programme. Le dossier se trouve sur l'ordinateur qui exécute le tableau de bord.",
  stor_browse: "Parcourir...",
  stor_reset: "Par défaut",
  stor_move: "Déplacer les fichiers existants vers le nouvel emplacement",
  stor_apply: "Appliquer l'emplacement",
  stor_current: "Actuel :",
  stor_default_tag: "par défaut",
  stor_size: "{n} fichiers, {s}",
  stor_modal_title: "Choisir un dossier",
  stor_newfolder: "+ Nouveau dossier",
  stor_newfolder_prompt: "Nom du nouveau dossier :",
  stor_choose: "Choisir ce dossier",
  stor_empty: "Aucun sous-dossier",
  stor_not_writable: "Attention : ce dossier n'est pas accessible en écriture.",
  stor_moving: "Déplacement... {a}/{b} fichiers ({s} sur {p})",
  stor_finishing: "Finalisation...",
  stor_done: "Emplacement modifié.",
  stor_failed: "Échec de l'opération.",
  stor_same: "C'est déjà l'emplacement actuel.",
  stor_need_path: "Veuillez indiquer un dossier.",
  stor_confirm_move: "Déplacer les fichiers vers {p} ? Les anciens fichiers seront supprimés ensuite.",
  stor_confirm_switch: "Changer l'emplacement pour {p} ? Les fichiers existants restent à l'ancien emplacement et ne seront plus visibles.",
  stor_switched: "Emplacement modifié.",
  restart_title: "Redemarrer le service",
  restart_hint: "Redemarre le tableau de bord (p. ex. apres modification de config.json ou si une connexion est bloquee). La page se recharge ensuite automatiquement.",
  restart_btn: "Redemarrer le service",
  restart_confirm: "Redemarrer le tableau de bord maintenant ? Les envois et flux camera en cours seront brievement interrompus.",
  restart_running: "Redemarrage en cours ...",
  restart_failed: "Le redemarrage n'a pas pu etre lance.",
  farm_tip_ams_temp: "Temperature",
  farm_tip_ams_hum: "Humidite",
  farm_tip_level: "Niveau {n}",
  farm_drop_none: "Deposez le fichier sur une imprimante.",
  farm_drop_unassigned: "Aucune imprimante reelle n'est encore assignee.",
  farm_drop_unsupported: "Ce type d'imprimante ne prend pas en charge l'impression par glisser-deposer.",
  farm_tip_drop: "Deposez un fichier G-code ici pour imprimer",
  farm_room: "Piece et equipement",
  farm_fan: "Extraction d'air",
  farm_sensor: "Affichage capteur",
  farm_camera: "Camera",
  farm_lamp: "Lampe",
  farm_label: "Libelle",
  farm_xpos: "Position sur le mur (cellules)",
  farm_height: "Hauteur (cm)",
  farm_switch_src: "Interrupteur (MQTT)",
  farm_state_src: "Source d'etat (optionnel)",
  farm_topic: "Topic MQTT",
  farm_on_vals: "Valeurs pour « marche » (separees par des virgules)",
  farm_channel: "Valeur {n}",
  farm_unit: "Unite",
  farm_kind: "Type",
  farm_k_temp: "Temperature",
  farm_k_hum: "Humidite",
  farm_k_other: "Autre",
  farm_width: "Largeur (cellules)",
  farm_pick: "- choisir -",
  farm_pick_sensor: "Reprendre un capteur",
  farm_cam_src: "Source camera",
  farm_tip_on: "Marche",
  farm_tip_off: "Arret",
  farm_tip_unknown: "etat inconnu",
  farm_tip_click_toggle: "Cliquer pour commuter",
  farm_tip_click_cam: "Cliquer pour l'image en direct",
  farm_hist_hint: "Le graphique est conserve dans le navigateur et perdu au rechargement.",
  farm_room_hint: "Fixe au mur du fond : glisser ou fleches (gauche/droite lateral, haut/bas hauteur). Interrupteurs et capteurs viennent des « appareils MQTT » dans les reglages.",
  farm_export: "Exporter",
  farm_ams_hint: "Meme etagere que l'imprimante dessous = AMS pose sur l'imprimante. Autre etagere (p. ex. juste au-dessus) = AMS pose sur cette etagere.",
  mat_loaded_extra: "Charge mais pas en stock : {list}",
  farm_board_h: "Etagere {n} : hauteur (cm)",
  farm_board_hint: "Placez les etageres librement : glissez une etagere vers le haut/bas ou saisissez la hauteur. Glisser un montant ou une zone libre deplace tout le rayonnage.",
  farm_mode_build: "Construire l'atelier",
  farm_mode_dev: "Placer les appareils",
  farm_build_hint: "Placez d'abord librement etageres et etablis : glisser a la souris ou fleches, reglez taille et niveaux. Les imprimantes sont verrouillees jusqu'a l'etape 2.",
  farm_dev_hint: "Etageres et etablis sont verrouilles. Ajoutez imprimantes et AMS et glissez-les sur une etagere ou un etabli.",
  farm_dev_nofurn: "Pas encore d'etageres ni d'etablis - faites d abord l etape 1.",
  farm_dup: "Dupliquer",
  farm_bar_idle: "Pret",
  farm_bar_offline: "Hors ligne",
  farm_bar_error: "Erreur",
  mat_loaded_h: "Chargees dans les imprimantes",
  mat_loaded_sum: "{n} bobines dans {p} imprimantes",
  mat_loaded_none: "Aucune bobine detectee actuellement dans une imprimante connectee.",
  mat_loaded_unk: "hors catalogue",
  mat_in_prn: "{n}× dans les imprimantes",
  mat_slot_ams: "AMS {u} · empl. {t}",
  mat_slot_ht: "AMS HT",
  farm_zoom: "Zoom",
  tab_farm: "Ferme d'imprimantes",
  mat_diam_h: "Matériau {d} mm ({n} bobines)",
  mat_brand_all: "Tous les fabricants",
  mat_f_diam: "Diamètre du filament",
  farm_state_offline: "Hors ligne (éteinte)",
  farm_state_idle: "Inactive",
  farm_state_printing: "Impression",
  farm_state_paused: "En pause",
  farm_state_error: "Erreur",
  farm_shelf: "Étagère",
  farm_bench: "Plan de travail",
  farm_tip_unassigned: "Non assignée à une imprimante réelle",
  farm_tip_file: "Fichier",
  farm_tip_progress: "Progression",
  farm_tip_nozzle: "Buse",
  farm_tip_bed: "Plateau",
  farm_tip_chamber: "Enceinte",
  farm_empty_slot: "vide",
  farm_clear_confirm: "Vider tout l'atelier virtuel ?",
  farm_add: "Ajouter",
  farm_furniture: "Meubles",
  farm_sel: "Sélection",
  farm_none_sel: "Rien de sélectionné. Cliquez sur un objet.",
  farm_w: "Largeur (cases)",
  farm_d: "Profondeur (cases)",
  farm_levels: "Étagères",
  farm_model: "Modèle",
  farm_real: "Imprimante réelle",
  farm_unassigned: "– non assignée –",
  farm_ams_printer: "Appartient à l'imprimante",
  farm_ams_unit: "Numéro AMS",
  farm_level: "Niveau",
  farm_delete: "Supprimer",
  farm_workshop: "Atelier",
  farm_grid: "Afficher la grille",
  farm_clear: "Vider l'atelier",
  farm_help: "Faites glisser les objets ou utilisez les flèches ; Suppr. efface. Imprimantes et AMS se posent sur les étagères ou plans de travail.",
  farm_settings: "Réglages",
  mat_move_up: "Monter",
  mat_move_down: "Descendre",
  mat_move_left: "Vers la gauche",
  mat_move_right: "Vers la droite",
  tab_printers: "Imprimantes",
  tab_material: "Stock matériaux",
  mat_edit_stock: "Modifier le stock",
  mat_done: "Terminé",
  mat_export_json: "Export (JSON, complet)",
  mat_export_csv: "Export (CSV)",
  mat_param: "Paramètres",
  mat_zero: "épuisé (0 bobine)",
  mat_tab_order: "À recommander",
  mat_new: "Ajouter un matériau",
  mat_custom: "Perso",
  mat_edit: "Modifier",
  mat_delete: "Supprimer",
  mat_save: "Enregistrer",
  mat_cancel: "Annuler",
  mat_f_name: "Nom du matériau",
  mat_f_family: "Type (ex. PLA)",
  mat_f_colors: "Couleurs",
  mat_f_colname: "Nom de couleur",
  mat_f_code: "Numéro (facultatif)",
  mat_f_addcolor: "Ajouter une couleur",
  mat_f_err_name: "Nom manquant ou déjà utilisé.",
  mat_del_confirm: "Supprimer « {name} » et son stock ?",
  mat_p_shore: "Dureté Shore",
  mat_qty: "Bobines",
  mat_total_rolls: "Total de bobines : {n}",
  mat_reorder: "Marquer à recommander",
  mat_order_empty: "Rien à recommander (icône panier sur une couleur).",
  mat_order_copy: "Copier la liste",
  mat_order_copied: "Liste copiée.",
  mat_order_n: "{n} article(s)",
  mat_order_unmark: "Retirer",
  mat_btn: "Matériau",
  mat_title: "Matériaux",
  mat_tab_stock: "Mon stock",
  mat_tab_db: "Base de données",
  mat_tab_cmp: "Comparer",
  mat_search: "Rechercher (matériau ou couleur)",
  mat_all: "Tous types",
  mat_colors_n: "{n} couleurs",
  mat_add: "Ajouter au stock",
  mat_in_stock: "En stock",
  mat_remove: "Retirer",
  mat_fav: "Favori",
  mat_photo: "Photo perso",
  mat_photo_rm: "Retirer la photo",
  mat_empty_stock: "Pas encore de stock. Ouvrez la base de données et ajoutez des couleurs.",
  mat_cmp_pick: "Choisissez deux matériaux à comparer.",
  mat_cmp_a: "Matériau A",
  mat_cmp_b: "Matériau B",
  mat_cmp_set_a: "Comme A",
  mat_cmp_set_b: "Comme B",
  mat_code: "N° Bambu",
  mat_best_note: "Vert = meilleure valeur. Vide = non vérifié dans la fiche technique.",
  mat_src_note: "Base hors ligne : propriétés des fiches Bambu Lab (valeurs typiques), couleurs SpoolmanDB (MIT), codes Bambu-Lab-RFID-Library. Aperçu = illustration générée.",
  mat_p_colors: "Couleurs",
  mat_p_tm: "Temp. de fusion (DSC)",
  mat_p_tg: "Transition vitreuse (Tg)",
  mat_p_vicat: "Ramollissement (Vicat)",
  mat_p_hdt: "Déflexion thermique (HDT)",
  mat_p_dens: "Densité",
  mat_p_ts: "Résistance à la traction (XY)",
  mat_p_el: "Allongement à la rupture (XY)",
  mat_p_em: "Module de flexion (XY)",
  mat_p_fs: "Résistance à la flexion (XY)",
  mat_p_imp: "Résilience (XY)",
  mat_p_noz: "Temp. buse",
  mat_p_bed: "Temp. plateau",
  mat_p_dry: "Séchage",
  mat_p_hard: "Buse durcie",
  mat_p_enc: "Caisson",
  mat_p_tags: "Particularités",
  mat_hard_0: "non requise",
  mat_hard_1: "requise",
  mat_enc_0: "non",
  mat_enc_1: "optionnel",
  mat_enc_2: "requis",
  mat_tag_matte: "finition mate",
  mat_tag_silk: "aspect soie",
  mat_tag_multicolor: "multicolore / dégradé",
  mat_tag_tough: "résistant aux chocs",
  mat_tag_metal: "particules métalliques",
  mat_tag_sparkle: "paillettes / particules de verre",
  mat_tag_marble: "effet marbre (poudre de pierre)",
  mat_tag_foaming: "mousse à l impression (léger)",
  mat_tag_wood: "particules de bois",
  mat_tag_glow: "phosphorescent",
  mat_tag_translucent: "translucide",
  mat_tag_cf: "fibre de carbone (CF)",
  mat_tag_gf: "fibre de verre (GF)",
  mat_tag_abrasive: "abrasif (usure de buse)",
  mat_tag_solvent: "lissage à l acétone possible",
  mat_tag_uv: "résistant UV / intempéries",
  mat_tag_hightemp: "résistant à la chaleur",
  mat_tag_flame: "ignifuge (UL94 V-0)",
  mat_tag_flex: "flexible (TPU)",
  mat_tag_hygro: "très hygroscopique",
  mat_tag_soluble: "soluble dans l eau",
  mat_tag_support: "matériau de support",
  ams2_empty: "Vide",
  ams2_section_material: "Materiau",
  ams2_section_options: "Options pour cette impression",
  ams2_opt_timelapse: "Timelapse",
  ams2_opt_timelapse_hint: "Enregistrer une video de l'impression",
  ams2_opt_bed: "Nivellement du plateau",
  ams2_opt_bed_hint: "Automatique avant l'impression",
  ams2_opt_flow: "Calibration du flux",
  ams2_opt_flow_hint: "Calibrer avant l'impression",
  ams2_opt_nozzle: "Calibration du decalage des buses",
  ams2_opt_nozzle_hint: "Decochez pour l'ignorer",
  ams2_suggestion: "Suggere",
  ams2_external: "Externe",
  ams2_external_sub: "Bobine hors AMS",
  ams2_no_match: "Aucune couleur correspondante dans l'AMS - choisissez un emplacement ou laissez Externe.",
  ams2_no_filaments: "Impossible de lire les infos filament du fichier - l'impression peut demarrer sans affectation AMS (bobine externe).",
  ams2_no_trays: "Pas de donnees d'emplacements AMS actuelles - l'impression peut demarrer sans affectation automatique.",
  modal_edit_printer_title: "Modifier l'imprimante",
  hint_keep_secret: "Laisser vide = inchange",
  printer_saved: "Imprimante enregistree.",
  gq_title: "File d'attente globale",
  gq_hint: "Toutes les imprimantes partagent UNE file d'attente : chaque travail y arrive et la prochaine imprimante libre peut le prendre. Possible uniquement si toutes les imprimantes sont de la meme famille (meme type, pour Bambu Lab la meme famille).",
  gq_label: "Activer la file d'attente globale",
  gq_reason_too_few: "Impossible : au moins 2 imprimantes necessaires.",
  gq_reason_mixed_type: "Impossible : les imprimantes sont de types differents.",
  gq_reason_unsupported_type: "Impossible : ce type d'imprimante ne gere pas de file d'attente.",
  gq_reason_mixed_family: "Impossible : les imprimantes n'appartiennent pas toutes a la meme famille.",
  gq_enabled_toast: "File d'attente globale activee - les travaux existants ont ete fusionnes.",
  gq_disabled_toast: "File d'attente globale desactivee - les travaux sont dans la file de la premiere imprimante.",
  log_title: "Journal",
  log_hint: "Sortie console du tableau de bord (dernieres lignes, actualisation automatique). Utile pour le depannage, p. ex. au demarrage d'une impression.",
  log_copy: "Copier",
  log_clear: "Effacer",
  log_autoscroll: "Defilement auto",
  log_copied: "Journal copie.",
  log_copy_select: "Journal selectionne - copiez avec Ctrl+C.",
  upd_section_title: "Mise a jour du programme",
  upd_section_hint: "Verifie sur GitHub une version plus recente et l'installe. Le tableau de bord redemarre brievement (code source et EXE).",
  upd_available: "Nouvelle version {latest} disponible (installee: {cur}).",
  upd_release_pending: "La version {v} existe, mais sa release EXE n'est pas encore construite (GitHub Actions) - reessayez plus tard.",
  upd_platform: "La version {v} existe, mais aucun paquet n'est disponible pour cette plateforme.",
  upd_title: "Verifier une nouvelle version et l'installer depuis GitHub",
  upd_check_failed: "Echec de la verification:",
  upd_up_to_date: "Deja a jour (v{v}).",
  upd_confirm: "Nouvelle version {latest} disponible (installee: {cur}). L'installer depuis GitHub ? Le tableau de bord redemarrera brievement.",
  upd_installing: "Installation de la mise a jour ...",
  upd_failed: "Echec de la mise a jour:",
  upd_restarting: "Mise a jour vers v{v} installee - redemarrage ...",
  upd_manual_restart: "Pas de reponse - redemarrez manuellement et rechargez la page.",
  btn_back_to_operation: "Retour a l'exploitation",
  btn_save: "Enregistrer",
  settings_language_title: "Langue",
  settings_language_hint: "Langue de l'interface du tableau de bord - s'applique immediatement a tous les libelles, boutons et textes d'aide. Les messages d'erreur du serveur restent en allemand independamment de ce reglage.",
  settings_printers_title: "Gerer les imprimantes",
  settings_printers_hint: "Ajouter, supprimer, assigner a une piece et modifier l'ordre d'affichage. L'affichage camera et toutes les fonctions d'impression restent en mode exploitation.",
  btn_add_printer: "+ Ajouter une imprimante",
  settings_farmbot_hint: "File(s) d'attente de travaux d'impression autonome(s), assignee(s) automatiquement a une imprimante actuellement libre du fabricant/de la famille choisie - independamment de la file d'attente de chaque imprimante. Une fois active, chaque FarmBot affiche sa propre carte au-dessus des imprimantes en mode exploitation.",
  btn_add_farmbot: "+ Ajouter un FarmBot",
  settings_groups_title: "Pieces / groupes",
  settings_groups_hint: "Les imprimantes peuvent etre affichees groupees par piece en mode exploitation. Supprimer une piece ne supprime AUCUNE imprimante - elles apparaissent alors sous \"Sans piece\".",
  placeholder_new_group_name: "Nom de la nouvelle piece (p. ex. atelier)",
  btn_add_group: "+ Creer une piece",
  settings_cameras_title: "Cameras RTSP externes",
  settings_cameras_hint: "En plus des cameras integrees aux imprimantes, n'importe quelle autre camera RTSP(S) peut etre ajoutee (p. ex. une vue d'ensemble de la piece) - elle apparait alors comme sa propre carte en mode exploitation, dans la piece assignee (ou sous \"Sans piece\"). Avec identifiants propres si besoin (nom d'utilisateur/mot de passe). Necessite FFmpeg (voir README/LINUX-INSTALL.md), tout comme la camera RTSPS des series X1/P1/P2/H2/X2.",
  btn_add_camera: "+ Ajouter une camera",
  settings_mqtt_title: "Appareils MQTT (capteurs/interrupteurs)",
  settings_mqtt_hint: "Second courtier MQTT, independant des imprimantes, pour des capteurs librement definis (affichage d'une valeur, avec graphique d'historique) et des interrupteurs (envoi de messages marche/arret fixes) - soit par imprimante, soit autonome (voir \"Aucune imprimante\" lors de la creation).",
  field_broker_settings: "Parametres du courtier",
  label_enabled: "Active",
  label_broker_address: "Adresse du courtier",
  label_port: "Port",
  label_username_optional: "Nom d'utilisateur (optionnel)",
  label_password_optional_unchanged: "Mot de passe (optionnel, laisser vide = inchange)",
  label_use_tls: "Utiliser TLS",
  btn_save_broker_settings: "Enregistrer les parametres du courtier",
  field_sensors_switches: "Capteurs & interrupteurs",
  settings_history_title: "Historique d'impression",
  label_history_max_jobs: "Nombre maximal de travaux d'impression conserves par imprimante (vide = illimite)",
  hint_history_save: "Enregistre via le bouton \"Enregistrer\" en haut, pres de \"← Retour a l'exploitation\" (voir ci-dessus) - s'applique uniquement a ce champ.",
  modal_camera_add_title: "Ajouter une camera",
  label_name: "Nom",
  label_rtsp_url: "URL RTSP(S)",
  hint_camera_credentials: "Sans identifiants dans l'URL elle-meme - les deux champs ci-dessous sont inseres automatiquement (caracteres speciaux inclus).",
  label_password_optional: "Mot de passe (optionnel)",
  label_room_optional: "Piece (optionnel)",
  option_no_room: "Aucune piece",
  btn_cancel: "Annuler",
  modal_add_printer_title: "Ajouter une nouvelle imprimante",
  label_printer_type: "Type d'imprimante",
  type_formlabs: "Formlabs (imprimante)",
  type_creality_other: "Creality (autre imprimante Klipper)",
  label_device_ip: "Adresse IP de l'appareil",
  label_access_code: "Code d'acces (mode LAN, ecran de l'imprimante → parametres)",
  label_serial: "Numero de serie",
  label_printer_family: "Famille d'imprimante",
  hint_bambu_family: "Determine quel parametre de connexion est utilise lors de la premiere tentative de transfert de fichier (les series X1 et A1 necessitent des parametres differents, parfois opposes). En cas de mauvais choix, l'autre parametre est automatiquement essaye lors de la deuxieme tentative - l'impression fonctionne donc de toute facon, un bon choix ne fait qu'eviter un echec. Aucune donnee propre n'existe encore pour les series H2, P1, P2 et X2 - elles utilisent pour l'instant le meme parametre que la serie X1.",
  hint_formlabs: "Necessite le \"PreFormServer\" local (Formlabs Local API, inclus dans l'installation de PreForm) - voir README.",
  label_api_key: "Cle API",
  label_use_https: "Utiliser HTTPS",
  label_webcam_url_optional: "URL de la webcam (optionnel)",
  hint_creality_moonraker: "Necessite Moonraker sur l'imprimante (les K1/K1C/K1 Max/K1 SE de serie doivent d'abord etre \"rootes\" via SSH) - voir README.",
  label_api_key_optional_see_readme: "Cle API (generalement pas necessaire, voir README)",
  label_moonraker_port: "Port Moonraker",
  hint_ultimaker_api: "Utilise l'API locale officielle et non authentifiee d'Ultimaker - aucune connexion/cle API necessaire, voir README.",
  label_port_optional: "Port (optionnel)",
  btn_add: "Ajouter",
  modal_ams_title: "Verifier l'assignation AMS",
  label_timelapse: "Enregistrer un timelapse pour cette impression",
  label_bed_leveling: "Nivellement automatique du plateau pour cette impression",
  label_flow_cali: "Calibration du flux pour cette impression",
  btn_start_print: "Lancer l'impression",
  modal_history_title: "Historique d'impression",
  btn_close: "Fermer",
  sort_newest_first: "Tri : plus recent d'abord",
  modal_queue_title: "File d'attente",
  btn_bed_empty_send_next: "Plateau vide - envoyer le suivant",
  dz_drop_to_queue: "Deposer un fichier ici pour l'ajouter a la file d'attente",
  dz_or: "ou",
  dz_choose_file: "Choisir un fichier",
  modal_assign_title: "Assigner le travail",
  label_target_printer: "Imprimante cible",
  btn_assign: "Assigner",
  btn_start_next_print: "Lancer l'impression suivante",
  hint_farmbot_manual_reorder: "L'ordre peut etre modifie manuellement avec ▲/▼ - il sera automatiquement retrie lors du prochain fichier televerse.",
  dz_drop_to_farmbot_queue: "Deposer un fichier ici pour l'ajouter a la file d'attente de ce FarmBot",
  modal_farmbot_bed_title: "Liberer le plateau d'impression",
  btn_other_printer: "Autre imprimante",
  btn_bed_free: "Plateau libre",
  label_name_suffix_optional: "Complement de nom (optionnel)",
  label_manufacturer: "Fabricant",
  hint_farmbot_ultimaker: "Seules les imprimantes Ultimaker deja couplees au tableau de bord sont prises en compte (voir \"Gerer les imprimantes\").",
  label_workday_from: "Journee de travail de",
  label_workday_to: "Journee de travail a",
  label_max_queue_days: "Temps d'attente maximal dans la file (jours)",
  hint_max_queue_days: "Les travaux atteignant ce temps d'attente sont traites en priorite, independamment de leur duree d'impression, lors du prochain recalcul automatique de l'ordre.",
  temp_nozzle: "Buse",
  temp_bed: "Plateau",
  temp_chamber: "Chambre",
  tooltip_show_camera: "Afficher la camera",
  tooltip_history: "Historique d'impression",
  ams_filament_title: "AMS / filament",
  empty_no_printers: "Aucune imprimante ajoutee pour l'instant.",
  btn_add_printer_empty: "+ Ajouter une imprimante",
  dz_hint_developer_mode: "Necessite le mode developpeur / mode LAN sur l'imprimante",
  dz_hint_cura_export: "Exporte depuis Cura, p. ex. via \"Enregistrer dans un fichier\"",
  camera_type_badge: "Camera",
  switch_type_badge: "Interrupteur",
  sensor_type_badge: "Capteur",
  btn_on: "Marche",
  btn_off: "Arret",
  hint_octoprint_no_chamber: "OctoPrint ne fournit pas de temperature de chambre / pas d'equivalent AMS.",
  hint_creality_chamber: "Connecte via Moonraker. Temperature de chambre visible uniquement si un capteur correspondant est configure dans Klipper.",
  hint_ultimaker_no_chamber: "Les imprimantes de bureau Ultimaker n'ont pas de capteur de temperature de chambre.",
  title_progress_thumb: "Apercu du travail d'impression actuel/dernier",
  farmbot_sub_ultimaker: "Ultimaker",
  farmbot_sub_bambu: "Bambu Lab &middot; {family}",
  farmbot_sub_suffix: " &middot; Journee {start}&ndash;{end} &middot; max. {days} jours d'attente",
  farmbot_fits_text: "{fits} travaux sur {total} peuvent theoriquement encore etre lances aujourd'hui (le dernier peut continuer d'imprimer sans surveillance apres la fin de journee).",
  farmbot_queue_empty: "La file d'attente est vide.",
  farmbot_queue_waiting_badge: "{count} en attente",
  btn_farmbot_queue: "File d'attente",
  farmbot_dz_gcode: "Deposer ici un fichier .gcode decoupe",
  farmbot_dz_gcode3mf: "Deposer ici un fichier .gcode.3mf decoupe",
  btn_farmbot_start_next: "Lancer l'impression suivante",
  btn_edit: "Modifier",
  btn_delete: "Supprimer",
  btn_show: "Afficher",
  btn_remove: "Retirer",
  btn_enable: "Activer",
  btn_disable: "Desactiver",
  empty_no_farmbots: "Aucun FarmBot cree pour l'instant.",
  farmbot_disabled_hint: "(desactive)",
  farmbot_manage_sub_suffix: " &middot; Journee {start}&ndash;{end} &middot; max. {days} jours",
  sort_alpha: "Tri : A-Z",
  history_empty: "Aucun travail d'impression envoye via le tableau de bord pour l'instant.",
  farmbot_queue_modal_title_suffix: " - File d'attente",
  farmbot_default_name: "FarmBot",
  loading_generic: "Chargement ...",
  field_current_file: "Fichier actuel",
  btn_abort_print: "Annuler",
  confirm_abort_print: "Vraiment annuler l'impression en cours ? Cette action est irreversible.",
  toast_abort_sent: "Annulation demandee.",
  toast_abort_failed: "Echec de l'annulation.",
  toast_abort_network_error: "Erreur reseau lors de l'annulation."
},
es: {
  layout_switch_title: "Disposicion de tarjetas",
  btn_settings: "Ajustes",
  upd_btn: "Actualizar",
  stor_title: "Ubicación de los archivos de impresión",
  stor_hint: "Carpeta para el historial, las colas y la cola FarmBot (archivos .gcode.3mf/.gcode enviados). Los ajustes (config.json), el almacén de material y la granja permanecen en la carpeta del programa. La carpeta está en el equipo donde se ejecuta el panel.",
  stor_browse: "Examinar...",
  stor_reset: "Predeterminado",
  stor_move: "Mover los archivos existentes a la nueva ubicación",
  stor_apply: "Aplicar ubicación",
  stor_current: "Actual:",
  stor_default_tag: "predeterminado",
  stor_size: "{n} archivos, {s}",
  stor_modal_title: "Elegir carpeta",
  stor_newfolder: "+ Nueva carpeta",
  stor_newfolder_prompt: "Nombre de la nueva carpeta:",
  stor_choose: "Elegir esta carpeta",
  stor_empty: "Sin subcarpetas",
  stor_not_writable: "Atención: no se puede escribir en esta carpeta.",
  stor_moving: "Moviendo... {a}/{b} archivos ({s} de {p})",
  stor_finishing: "Finalizando...",
  stor_done: "Ubicación cambiada.",
  stor_failed: "La operación falló.",
  stor_same: "Esta ya es la ubicación actual.",
  stor_need_path: "Indique una carpeta.",
  stor_confirm_move: "¿Mover los archivos a {p}? Los archivos antiguos se eliminarán después.",
  stor_confirm_switch: "¿Cambiar la ubicación a {p}? Los archivos existentes permanecen en la ubicación anterior y dejarán de verse.",
  stor_switched: "Ubicación cambiada.",
  restart_title: "Reiniciar el servicio",
  restart_hint: "Reinicia el panel (p. ej. tras editar config.json o si una conexion se cuelga). La pagina se recarga despues automaticamente.",
  restart_btn: "Reiniciar el servicio",
  restart_confirm: "¿Reiniciar el panel ahora? Las subidas y transmisiones de camara en curso se interrumpiran brevemente.",
  restart_running: "Reiniciando el panel ...",
  restart_failed: "No se pudo iniciar el reinicio.",
  farm_tip_ams_temp: "Temperatura",
  farm_tip_ams_hum: "Humedad",
  farm_tip_level: "Nivel {n}",
  farm_drop_none: "Suelte el archivo sobre una impresora.",
  farm_drop_unassigned: "Aun no hay una impresora real asignada.",
  farm_drop_unsupported: "Este tipo de impresora no admite imprimir arrastrando y soltando.",
  farm_tip_drop: "Suelte aqui un archivo G-code para imprimir",
  farm_room: "Sala y equipos",
  farm_fan: "Extractor",
  farm_sensor: "Pantalla de sensor",
  farm_camera: "Camara",
  farm_lamp: "Luz",
  farm_label: "Etiqueta",
  farm_xpos: "Posicion en la pared (celdas)",
  farm_height: "Altura (cm)",
  farm_switch_src: "Interruptor (MQTT)",
  farm_state_src: "Fuente de estado (opcional)",
  farm_topic: "Topic MQTT",
  farm_on_vals: "Valores para \"encendido\" (separados por comas)",
  farm_channel: "Lectura {n}",
  farm_unit: "Unidad",
  farm_kind: "Tipo",
  farm_k_temp: "Temperatura",
  farm_k_hum: "Humedad",
  farm_k_other: "Otro",
  farm_width: "Ancho (celdas)",
  farm_pick: "- elegir -",
  farm_pick_sensor: "Tomar sensor",
  farm_cam_src: "Fuente de camara",
  farm_tip_on: "Encendido",
  farm_tip_off: "Apagado",
  farm_tip_unknown: "estado desconocido",
  farm_tip_click_toggle: "Clic para conmutar",
  farm_tip_click_cam: "Clic para imagen en vivo",
  farm_hist_hint: "El grafico se guarda en el navegador y se pierde al recargar.",
  farm_room_hint: "Va en la pared del fondo: arrastrar o flechas (izq./der. lateral, arriba/abajo altura). Interruptores y sensores vienen de \"dispositivos MQTT\" en los ajustes.",
  farm_export: "Exportar",
  farm_ams_hint: "Misma balda que la impresora de abajo = AMS sobre la impresora. Otra balda (p. ej. justo encima) = AMS sobre esa balda.",
  mat_loaded_extra: "Cargado pero sin stock: {list}",
  farm_board_h: "Balda {n}: altura (cm)",
  farm_board_hint: "Coloque las baldas libremente: arrastre una balda arriba/abajo o escriba la altura. Arrastrar un poste o zona libre mueve toda la estanteria.",
  farm_mode_build: "Construir taller",
  farm_mode_dev: "Colocar equipos",
  farm_build_hint: "Primero coloque libremente estanterias y mesas: arrastre con el raton o use las flechas, ajuste tamano y baldas. Las impresoras estan bloqueadas hasta el paso 2.",
  farm_dev_hint: "Estanterias y mesas bloqueadas. Anada impresoras y AMS y arrastrelas a una balda o mesa.",
  farm_dev_nofurn: "Aun no hay estanterias ni mesas - haga primero el paso 1.",
  farm_dup: "Duplicar",
  farm_bar_idle: "Listo",
  farm_bar_offline: "Sin conexion",
  farm_bar_error: "Error",
  mat_loaded_h: "Cargadas en impresoras",
  mat_loaded_sum: "{n} bobinas en {p} impresoras",
  mat_loaded_none: "Ahora mismo no se detecta ninguna bobina en una impresora conectada.",
  mat_loaded_unk: "fuera del catalogo",
  mat_in_prn: "{n}× en impresoras",
  mat_slot_ams: "AMS {u} · ranura {t}",
  mat_slot_ht: "AMS HT",
  farm_zoom: "Zoom",
  tab_farm: "Granja de impresoras",
  mat_diam_h: "Material de {d} mm ({n} bobinas)",
  mat_brand_all: "Todos los fabricantes",
  mat_f_diam: "Diámetro del filamento",
  farm_state_offline: "Sin conexión (apagada)",
  farm_state_idle: "Inactiva",
  farm_state_printing: "Imprimiendo",
  farm_state_paused: "En pausa",
  farm_state_error: "Error",
  farm_shelf: "Estante",
  farm_bench: "Encimera",
  farm_tip_unassigned: "Sin asignar a una impresora real",
  farm_tip_file: "Archivo",
  farm_tip_progress: "Progreso",
  farm_tip_nozzle: "Boquilla",
  farm_tip_bed: "Cama",
  farm_tip_chamber: "Cámara",
  farm_empty_slot: "vacío",
  farm_clear_confirm: "¿Vaciar todo el taller virtual?",
  farm_add: "Añadir",
  farm_furniture: "Muebles",
  farm_sel: "Selección",
  farm_none_sel: "Nada seleccionado. Haga clic en un objeto.",
  farm_w: "Ancho (celdas)",
  farm_d: "Fondo (celdas)",
  farm_levels: "Baldas",
  farm_model: "Modelo",
  farm_real: "Impresora real",
  farm_unassigned: "– sin asignar –",
  farm_ams_printer: "Pertenece a la impresora",
  farm_ams_unit: "Número de AMS",
  farm_level: "Balda",
  farm_delete: "Eliminar",
  farm_workshop: "Taller",
  farm_grid: "Mostrar cuadrícula",
  farm_clear: "Vaciar taller",
  farm_help: "Arrastre los objetos o use las flechas; Supr elimina. Impresoras y AMS se colocan sobre baldas o encimeras.",
  farm_settings: "Ajustes",
  mat_move_up: "Subir",
  mat_move_down: "Bajar",
  mat_move_left: "A la izquierda",
  mat_move_right: "A la derecha",
  tab_printers: "Impresoras",
  tab_material: "Almacén de material",
  mat_edit_stock: "Editar stock",
  mat_done: "Listo",
  mat_export_json: "Exportar (JSON, completo)",
  mat_export_csv: "Exportar (CSV)",
  mat_param: "Parámetros",
  mat_zero: "agotado (0 bobinas)",
  mat_tab_order: "Reposición",
  mat_new: "Añadir material propio",
  mat_custom: "Propio",
  mat_edit: "Editar",
  mat_delete: "Eliminar",
  mat_save: "Guardar",
  mat_cancel: "Cancelar",
  mat_f_name: "Nombre del material",
  mat_f_family: "Tipo (p. ej. PLA)",
  mat_f_colors: "Colores",
  mat_f_colname: "Nombre del color",
  mat_f_code: "Número (opcional)",
  mat_f_addcolor: "Añadir color",
  mat_f_err_name: "Falta el nombre o ya existe.",
  mat_del_confirm: "¿Eliminar «{name}» y su stock?",
  mat_p_shore: "Dureza Shore",
  mat_qty: "Bobinas",
  mat_total_rolls: "Total de bobinas: {n}",
  mat_reorder: "Marcar para reponer",
  mat_order_empty: "Nada marcado para reposición (icono de carrito en un color).",
  mat_order_copy: "Copiar lista",
  mat_order_copied: "Lista copiada.",
  mat_order_n: "{n} artículo(s)",
  mat_order_unmark: "Quitar marca",
  mat_btn: "Material",
  mat_title: "Materiales",
  mat_tab_stock: "Mi stock",
  mat_tab_db: "Base de datos",
  mat_tab_cmp: "Comparar",
  mat_search: "Buscar (material o color)",
  mat_all: "Todos los tipos",
  mat_colors_n: "{n} colores",
  mat_add: "Añadir al stock",
  mat_in_stock: "En stock",
  mat_remove: "Quitar",
  mat_fav: "Favorito",
  mat_photo: "Foto propia",
  mat_photo_rm: "Quitar foto",
  mat_empty_stock: "Aún no hay stock. Abre la base de datos y añade colores.",
  mat_cmp_pick: "Elige dos materiales para comparar.",
  mat_cmp_a: "Material A",
  mat_cmp_b: "Material B",
  mat_cmp_set_a: "Como A",
  mat_cmp_set_b: "Como B",
  mat_code: "N.º Bambu",
  mat_best_note: "Verde = mejor valor. Vacío = no verificado en la ficha técnica.",
  mat_src_note: "Base offline: propiedades de fichas Bambu Lab (valores típicos), colores SpoolmanDB (MIT), códigos Bambu-Lab-RFID-Library. Vista previa = ilustración generada.",
  mat_p_colors: "Colores",
  mat_p_tm: "Temp. de fusión (DSC)",
  mat_p_tg: "Transición vítrea (Tg)",
  mat_p_vicat: "Reblandecimiento (Vicat)",
  mat_p_hdt: "Deflexión térmica (HDT)",
  mat_p_dens: "Densidad",
  mat_p_ts: "Resistencia a tracción (XY)",
  mat_p_el: "Alargamiento a rotura (XY)",
  mat_p_em: "Módulo de flexión (XY)",
  mat_p_fs: "Resistencia a flexión (XY)",
  mat_p_imp: "Resistencia al impacto (XY)",
  mat_p_noz: "Temp. boquilla",
  mat_p_bed: "Temp. cama",
  mat_p_dry: "Secado",
  mat_p_hard: "Boquilla endurecida",
  mat_p_enc: "Cámara cerrada",
  mat_p_tags: "Particularidades",
  mat_hard_0: "no necesaria",
  mat_hard_1: "necesaria",
  mat_enc_0: "no",
  mat_enc_1: "opcional",
  mat_enc_2: "necesaria",
  mat_tag_matte: "acabado mate",
  mat_tag_silk: "brillo sedoso",
  mat_tag_multicolor: "multicolor / degradado",
  mat_tag_tough: "tenaz",
  mat_tag_metal: "partículas metálicas",
  mat_tag_sparkle: "brillantina / partículas de vidrio",
  mat_tag_marble: "efecto mármol (polvo de piedra)",
  mat_tag_foaming: "espuma al imprimir (ligero)",
  mat_tag_wood: "partículas de madera",
  mat_tag_glow: "fosforescente",
  mat_tag_translucent: "translúcido",
  mat_tag_cf: "fibra de carbono (CF)",
  mat_tag_gf: "fibra de vidrio (GF)",
  mat_tag_abrasive: "abrasivo (desgaste de boquilla)",
  mat_tag_solvent: "alisado con acetona posible",
  mat_tag_uv: "resistente a UV / clima",
  mat_tag_hightemp: "resistente al calor",
  mat_tag_flame: "retardante de llama (UL94 V-0)",
  mat_tag_flex: "flexible (TPU)",
  mat_tag_hygro: "muy higroscópico",
  mat_tag_soluble: "soluble en agua",
  mat_tag_support: "material de soporte",
  ams2_empty: "Vacio",
  ams2_section_material: "Material",
  ams2_section_options: "Opciones de esta impresion",
  ams2_opt_timelapse: "Timelapse",
  ams2_opt_timelapse_hint: "Grabar un video de la impresion",
  ams2_opt_bed: "Nivelacion de cama",
  ams2_opt_bed_hint: "Automatica antes de imprimir",
  ams2_opt_flow: "Calibracion de flujo",
  ams2_opt_flow_hint: "Calibrar antes de imprimir",
  ams2_opt_nozzle: "Calibracion de desfase de boquillas",
  ams2_opt_nozzle_hint: "Desmarcar para omitirla",
  ams2_suggestion: "Sugerido",
  ams2_external: "Externo",
  ams2_external_sub: "Bobina fuera del AMS",
  ams2_no_match: "No se encontro un color coincidente en el AMS - elija una ranura o deje Externo.",
  ams2_no_filaments: "No se pudo leer la informacion de filamento del archivo - la impresion puede iniciarse sin asignacion AMS (bobina externa).",
  ams2_no_trays: "Sin datos actuales de ranuras AMS - la impresion puede iniciarse sin asignacion automatica.",
  modal_edit_printer_title: "Editar impresora",
  hint_keep_secret: "Vacio = sin cambios",
  printer_saved: "Impresora guardada.",
  gq_title: "Cola global",
  gq_hint: "Todas las impresoras comparten UNA cola: cada trabajo va alli y la siguiente impresora libre puede tomarlo. Solo es posible si todas las impresoras son de la misma familia (mismo tipo, en Bambu Lab la misma familia).",
  gq_label: "Activar cola global",
  gq_reason_too_few: "No es posible: se necesitan al menos 2 impresoras.",
  gq_reason_mixed_type: "No es posible: las impresoras son de tipos distintos.",
  gq_reason_unsupported_type: "No es posible: este tipo de impresora no admite cola.",
  gq_reason_mixed_family: "No es posible: las impresoras no son todas de la misma familia.",
  gq_enabled_toast: "Cola global activada - los trabajos existentes se fusionaron.",
  gq_disabled_toast: "Cola global desactivada - los trabajos estan en la cola de la primera impresora.",
  log_title: "Registro",
  log_hint: "Salida de consola del panel (ultimas lineas, se actualiza automaticamente). Util para diagnosticar, p. ej. al iniciar una impresion.",
  log_copy: "Copiar",
  log_clear: "Borrar",
  log_autoscroll: "Desplazamiento automatico",
  log_copied: "Registro copiado.",
  log_copy_select: "Registro seleccionado - copie con Ctrl+C.",
  upd_section_title: "Actualizacion del programa",
  upd_section_hint: "Busca en GitHub una version mas reciente y la instala. El panel se reinicia brevemente (codigo fuente y EXE).",
  upd_available: "Nueva version {latest} disponible (instalada: {cur}).",
  upd_release_pending: "La version {v} esta disponible, pero su release EXE aun no esta compilada (GitHub Actions) - intentelo mas tarde.",
  upd_platform: "La version {v} esta disponible, pero no hay paquete para esta plataforma.",
  upd_title: "Buscar nueva version e instalarla desde GitHub",
  upd_check_failed: "Fallo la comprobacion:",
  upd_up_to_date: "Ya esta actualizado (v{v}).",
  upd_confirm: "Nueva version {latest} disponible (instalada: {cur}). ¿Instalarla desde GitHub? El panel se reiniciara brevemente.",
  upd_installing: "Instalando actualizacion ...",
  upd_failed: "Fallo la actualizacion:",
  upd_restarting: "Actualizado a v{v} - reiniciando ...",
  upd_manual_restart: "Sin respuesta - reinicie manualmente y recargue la pagina.",
  btn_back_to_operation: "Volver a la operacion",
  btn_save: "Guardar",
  settings_language_title: "Idioma",
  settings_language_hint: "Idioma de la interfaz del panel - se aplica de inmediato a todas las etiquetas, botones y textos de ayuda. Los mensajes de error del servidor permanecen en aleman independientemente de este ajuste.",
  settings_printers_title: "Gestionar impresoras",
  settings_printers_hint: "Anadir, eliminar, asignar a una sala y cambiar el orden de visualizacion. La vista de camara y todas las funciones de impresion permanecen en el modo de operacion.",
  btn_add_printer: "+ Anadir impresora",
  settings_farmbot_hint: "Cola(s) de trabajos de impresion independiente(s), asignada(s) automaticamente a una impresora actualmente libre del fabricante/familia seleccionados - independiente de la cola de cada impresora individual. Al activarse, cada FarmBot muestra su propia tarjeta encima de las impresoras en el modo de operacion.",
  btn_add_farmbot: "+ Anadir FarmBot",
  settings_groups_title: "Salas / grupos",
  settings_groups_hint: "Las impresoras pueden mostrarse agrupadas por sala en el modo de operacion. Eliminar una sala NO elimina ninguna impresora - estas aparecen entonces bajo \"Sin sala\".",
  placeholder_new_group_name: "Nombre de la nueva sala (p. ej. taller)",
  btn_add_group: "+ Crear sala",
  settings_cameras_title: "Camaras RTSP externas",
  settings_cameras_hint: "Ademas de las camaras integradas de las impresoras, se puede anadir cualquier otra camara RTSP(S) (p. ej. una vista general de la sala) - aparecera entonces como su propia tarjeta en el modo de operacion, en la sala asignada (o bajo \"Sin sala\"). Opcionalmente con su propio inicio de sesion (usuario/contrasena). Requiere FFmpeg (ver README/LINUX-INSTALL.md), igual que la camara RTSPS de la serie X1/P1/P2/H2/X2.",
  btn_add_camera: "+ Anadir camara",
  settings_mqtt_title: "Dispositivos MQTT (sensores/interruptores)",
  settings_mqtt_hint: "Un segundo broker MQTT, independiente de las impresoras, para sensores definidos libremente (muestra un valor, con grafico de historial) e interruptores (envian mensajes fijos de encendido/apagado) - ya sea por impresora o independiente (ver \"Sin impresora\" al crearlo).",
  field_broker_settings: "Ajustes del broker",
  label_enabled: "Activado",
  label_broker_address: "Direccion del broker",
  label_port: "Puerto",
  label_username_optional: "Nombre de usuario (opcional)",
  label_password_optional_unchanged: "Contrasena (opcional, dejar en blanco = sin cambios)",
  label_use_tls: "Usar TLS",
  btn_save_broker_settings: "Guardar ajustes del broker",
  field_sensors_switches: "Sensores e interruptores",
  settings_history_title: "Historial de impresion",
  label_history_max_jobs: "Numero maximo de trabajos de impresion guardados por impresora (en blanco = ilimitado)",
  hint_history_save: "Se guarda mediante el boton \"Guardar\" de arriba, junto a \"← Volver a la operacion\" (ver alli) - solo se aplica a este campo.",
  modal_camera_add_title: "Anadir camara",
  label_name: "Nombre",
  label_rtsp_url: "URL RTSP(S)",
  hint_camera_credentials: "Sin credenciales en la propia URL - los dos campos de abajo se insertan automaticamente (incluyendo caracteres especiales).",
  label_password_optional: "Contrasena (opcional)",
  label_room_optional: "Sala (opcional)",
  option_no_room: "Sin sala",
  btn_cancel: "Cancelar",
  modal_add_printer_title: "Anadir nueva impresora",
  label_printer_type: "Tipo de impresora",
  type_formlabs: "Formlabs (impresora)",
  type_creality_other: "Creality (otra impresora Klipper)",
  label_device_ip: "Direccion IP del dispositivo",
  label_access_code: "Codigo de acceso (modo LAN, pantalla de la impresora → ajustes)",
  label_serial: "Numero de serie",
  label_printer_family: "Familia de impresora",
  hint_bambu_family: "Determina que ajuste de conexion se usa en el primer intento de subida de archivo (las series X1 y A1 necesitan ajustes distintos, en parte opuestos). Si se elige el equivocado, se prueba automaticamente el otro ajuste en el segundo intento - la impresion funciona de todos modos, una eleccion correcta solo evita un intento fallido. Todavia no hay datos propios para las series H2, P1, P2 y X2 - por ahora usan el mismo ajuste que la serie X1.",
  hint_formlabs: "Requiere el \"PreFormServer\" local (Formlabs Local API, parte de la instalacion de PreForm) - ver README.",
  label_api_key: "Clave API",
  label_use_https: "Usar HTTPS",
  label_webcam_url_optional: "URL de la webcam (opcional)",
  hint_creality_moonraker: "Requiere Moonraker en la impresora (las unidades de fabrica K1/K1C/K1 Max/K1 SE deben \"rootearse\" primero via SSH) - ver README.",
  label_api_key_optional_see_readme: "Clave API (normalmente no necesaria, ver README)",
  label_moonraker_port: "Puerto de Moonraker",
  hint_ultimaker_api: "Usa la API local oficial y no autenticada de Ultimaker - no se necesita inicio de sesion/clave API, ver README.",
  label_port_optional: "Puerto (opcional)",
  btn_add: "Anadir",
  modal_ams_title: "Comprobar asignacion de AMS",
  label_timelapse: "Grabar un timelapse de esta impresion",
  label_bed_leveling: "Nivelacion automatica de la cama para esta impresion",
  label_flow_cali: "Calibracion de flujo para esta impresion",
  btn_start_print: "Iniciar impresion",
  modal_history_title: "Historial de impresion",
  btn_close: "Cerrar",
  sort_newest_first: "Orden: mas reciente primero",
  modal_queue_title: "Cola",
  btn_bed_empty_send_next: "Cama vacia - enviar siguiente",
  dz_drop_to_queue: "Suelta un archivo aqui para anadirlo a la cola",
  dz_or: "o",
  dz_choose_file: "Elegir archivo",
  modal_assign_title: "Asignar trabajo",
  label_target_printer: "Impresora de destino",
  btn_assign: "Asignar",
  btn_start_next_print: "Iniciar siguiente impresion",
  hint_farmbot_manual_reorder: "El orden se puede cambiar manualmente con ▲/▼ - se reordenara automaticamente de nuevo con el siguiente archivo subido.",
  dz_drop_to_farmbot_queue: "Suelta un archivo aqui para anadirlo a la cola de este FarmBot",
  modal_farmbot_bed_title: "Liberar cama de impresion",
  btn_other_printer: "Otra impresora",
  btn_bed_free: "Cama libre",
  label_name_suffix_optional: "Sufijo de nombre (opcional)",
  label_manufacturer: "Fabricante",
  hint_farmbot_ultimaker: "Solo se consideran las impresoras Ultimaker ya emparejadas con el panel (ver \"Gestionar impresoras\").",
  label_workday_from: "Jornada laboral desde",
  label_workday_to: "Jornada laboral hasta",
  label_max_queue_days: "Tiempo maximo de espera en la cola (dias)",
  hint_max_queue_days: "Los trabajos que alcancen este tiempo de espera se procesan con prioridad, independientemente de su duracion de impresion, en el siguiente recalculo automatico del orden.",
  temp_nozzle: "Boquilla",
  temp_bed: "Cama",
  temp_chamber: "Camara",
  tooltip_show_camera: "Mostrar camara",
  tooltip_history: "Historial de impresion",
  ams_filament_title: "AMS / filamento",
  empty_no_printers: "Todavia no hay impresoras anadidas.",
  btn_add_printer_empty: "+ Anadir impresora",
  dz_hint_developer_mode: "Requiere el modo de desarrollador / modo LAN en la impresora",
  dz_hint_cura_export: "Exportado desde Cura, p. ej. mediante \"Guardar en archivo\"",
  camera_type_badge: "Camara",
  switch_type_badge: "Interruptor",
  sensor_type_badge: "Sensor",
  btn_on: "Encendido",
  btn_off: "Apagado",
  hint_octoprint_no_chamber: "OctoPrint no proporciona temperatura de camara / no hay equivalente a AMS.",
  hint_creality_chamber: "Conectado via Moonraker. La temperatura de camara solo es visible si hay un sensor correspondiente configurado en Klipper.",
  hint_ultimaker_no_chamber: "Las impresoras de escritorio Ultimaker no tienen sensor de temperatura de camara.",
  title_progress_thumb: "Vista previa del trabajo de impresion actual/ultimo",
  farmbot_sub_ultimaker: "Ultimaker",
  farmbot_sub_bambu: "Bambu Lab &middot; {family}",
  farmbot_sub_suffix: " &middot; Jornada {start}&ndash;{end} &middot; max. {days} dias de espera",
  farmbot_fits_text: "{fits} de {total} trabajos pueden iniciarse hoy en teoria (el ultimo puede seguir imprimiendo sin supervision mas alla del cierre).",
  farmbot_queue_empty: "La cola esta vacia.",
  farmbot_queue_waiting_badge: "{count} en espera",
  btn_farmbot_queue: "Cola",
  farmbot_dz_gcode: "Suelta aqui un archivo .gcode laminado",
  farmbot_dz_gcode3mf: "Suelta aqui un archivo .gcode.3mf laminado",
  btn_farmbot_start_next: "Iniciar siguiente impresion",
  btn_edit: "Editar",
  btn_delete: "Eliminar",
  btn_show: "Mostrar",
  btn_remove: "Quitar",
  btn_enable: "Activar",
  btn_disable: "Desactivar",
  empty_no_farmbots: "Todavia no se ha creado ningun FarmBot.",
  farmbot_disabled_hint: "(desactivado)",
  farmbot_manage_sub_suffix: " &middot; Jornada {start}&ndash;{end} &middot; max. {days} dias",
  sort_alpha: "Orden: A-Z",
  history_empty: "Todavia no se ha enviado ningun trabajo de impresion a traves del panel.",
  farmbot_queue_modal_title_suffix: " - Cola",
  farmbot_default_name: "FarmBot",
  loading_generic: "Cargando ...",
  field_current_file: "Archivo actual",
  btn_abort_print: "Cancelar",
  confirm_abort_print: "¿Cancelar realmente la impresion en curso? Esta accion no se puede deshacer.",
  toast_abort_sent: "Cancelacion solicitada.",
  toast_abort_failed: "Error al cancelar.",
  toast_abort_network_error: "Error de red al cancelar."
},
zh: {
  layout_switch_title: "卡片布局",
  btn_settings: "设置",
  upd_btn: "更新",
  stor_title: "打印文件存放位置",
  stor_hint: "用于打印历史、队列和 FarmBot 队列（已发送的 .gcode.3mf/.gcode 文件）的文件夹。设置 (config.json)、材料库存和打印农场仍保存在程序文件夹中。该文件夹位于运行仪表板的计算机上。",
  stor_browse: "浏览...",
  stor_reset: "默认",
  stor_move: "将现有文件移动到新位置",
  stor_apply: "应用位置",
  stor_current: "当前：",
  stor_default_tag: "默认",
  stor_size: "{n} 个文件，{s}",
  stor_modal_title: "选择文件夹",
  stor_newfolder: "+ 新建文件夹",
  stor_newfolder_prompt: "新文件夹名称：",
  stor_choose: "选择此文件夹",
  stor_empty: "没有子文件夹",
  stor_not_writable: "注意：此文件夹不可写。",
  stor_moving: "正在移动... {a}/{b} 个文件（{s} / {p}）",
  stor_finishing: "正在完成...",
  stor_done: "位置已更改。",
  stor_failed: "操作失败。",
  stor_same: "这已经是当前位置。",
  stor_need_path: "请输入文件夹。",
  stor_confirm_move: "将打印文件移动到 {p}？之后将删除旧文件。",
  stor_confirm_switch: "将位置更改为 {p}？现有文件保留在旧位置，之后将不再显示。",
  stor_switched: "位置已更改。",
  restart_title: "重启服务",
  restart_hint: "重启仪表盘(例如修改 config.json 后或连接卡住时)。之后页面会自动刷新。",
  restart_btn: "重启服务",
  restart_confirm: "现在重启仪表盘吗?正在进行的上传和摄像头流会短暂中断。",
  restart_running: "仪表盘正在重启 ...",
  restart_failed: "无法触发重启。",
  farm_tip_ams_temp: "温度",
  farm_tip_ams_hum: "湿度",
  farm_tip_level: "等级 {n}",
  farm_drop_none: "请将文件拖到打印机上。",
  farm_drop_unassigned: "尚未分配实际打印机。",
  farm_drop_unsupported: "此打印机类型不支持拖放打印。",
  farm_tip_drop: "将 G-code 文件拖到此处打印",
  farm_room: "房间与设备",
  farm_fan: "排风扇",
  farm_sensor: "传感器显示",
  farm_camera: "摄像头",
  farm_lamp: "灯",
  farm_label: "标签",
  farm_xpos: "墙上位置(格)",
  farm_height: "高度(厘米)",
  farm_switch_src: "开关(MQTT)",
  farm_state_src: "状态来源(可选)",
  farm_topic: "MQTT 主题",
  farm_on_vals: "表示“开”的值(逗号分隔)",
  farm_channel: "读数 {n}",
  farm_unit: "单位",
  farm_kind: "类型",
  farm_k_temp: "温度",
  farm_k_hum: "湿度",
  farm_k_other: "其他",
  farm_width: "宽度(格)",
  farm_pick: "- 选择 -",
  farm_pick_sensor: "选用传感器",
  farm_cam_src: "摄像头来源",
  farm_tip_on: "开",
  farm_tip_off: "关",
  farm_tip_unknown: "状态未知",
  farm_tip_click_toggle: "点击切换",
  farm_tip_click_cam: "点击查看实时画面",
  farm_hist_hint: "曲线历史保存在浏览器中,刷新后丢失。",
  farm_room_hint: "挂在后墙上:拖动或用方向键(左右移动,上下调高度)。开关和传感器来自设置中的“MQTT 设备”。",
  farm_export: "导出",
  farm_ams_hint: "与下方打印机同一层板 = AMS 放在打印机上。选择其他层板(如正上方)= AMS 放在该层板上。",
  mat_loaded_extra: "已装载但不在库存中:{list}",
  farm_board_h: "层板 {n}:高度(厘米)",
  farm_board_hint: "层板可自由摆放:用鼠标上下拖动层板或输入高度。拖动立柱或空白处可移动整个货架。",
  farm_mode_build: "搭建工作间",
  farm_mode_dev: "放置设备",
  farm_build_hint: "先自由摆放货架和工作台:鼠标拖动或用方向键移动,可调整尺寸和层数。第 2 步之前打印机被锁定。",
  farm_dev_hint: "货架和工作台已锁定。添加打印机和 AMS,并拖到货架层板或工作台上。",
  farm_dev_nofurn: "还没有货架或工作台 - 请先完成第 1 步。",
  farm_dup: "复制",
  farm_bar_idle: "就绪",
  farm_bar_offline: "离线",
  farm_bar_error: "错误",
  mat_loaded_h: "打印机中已装载",
  mat_loaded_sum: "{p} 台打印机中共 {n} 卷",
  mat_loaded_none: "当前未在已连接的打印机中检测到耗材卷。",
  mat_loaded_unk: "不在目录中",
  mat_in_prn: "打印机中 {n}×",
  mat_slot_ams: "AMS {u} · 槽位 {t}",
  mat_slot_ht: "AMS HT",
  farm_zoom: "缩放",
  tab_farm: "打印农场",
  mat_diam_h: "{d} mm 耗材（{n} 卷）",
  mat_brand_all: "所有品牌",
  mat_f_diam: "耗材直径",
  farm_state_offline: "离线（已关机）",
  farm_state_idle: "空闲",
  farm_state_printing: "打印中",
  farm_state_paused: "已暂停",
  farm_state_error: "错误",
  farm_shelf: "货架",
  farm_bench: "工作台",
  farm_tip_unassigned: "未分配真实打印机",
  farm_tip_file: "文件",
  farm_tip_progress: "进度",
  farm_tip_nozzle: "喷嘴",
  farm_tip_bed: "热床",
  farm_tip_chamber: "仓温",
  farm_empty_slot: "空",
  farm_clear_confirm: "确定清空整个虚拟车间吗？",
  farm_add: "添加",
  farm_furniture: "家具",
  farm_sel: "选中项",
  farm_none_sel: "未选择。请点击一个对象。",
  farm_w: "宽度（格）",
  farm_d: "深度（格）",
  farm_levels: "层数",
  farm_model: "型号",
  farm_real: "真实打印机",
  farm_unassigned: "– 未分配 –",
  farm_ams_printer: "所属打印机",
  farm_ams_unit: "AMS 编号",
  farm_level: "层",
  farm_delete: "删除",
  farm_workshop: "车间",
  farm_grid: "显示网格",
  farm_clear: "清空车间",
  farm_help: "用鼠标拖动对象或用方向键移动；Del 删除。打印机和 AMS 放在货架层板或工作台上方时会自动放置。",
  farm_settings: "设置",
  mat_move_up: "上移",
  mat_move_down: "下移",
  mat_move_left: "左移",
  mat_move_right: "右移",
  tab_printers: "打印机",
  tab_material: "材料库",
  mat_edit_stock: "编辑库存",
  mat_done: "完成",
  mat_export_json: "导出(JSON,完整)",
  mat_export_csv: "导出(CSV)",
  mat_param: "参数",
  mat_zero: "已用完(0 卷)",
  mat_tab_order: "待补货",
  mat_new: "添加自定义材料",
  mat_custom: "自定义",
  mat_edit: "编辑",
  mat_delete: "删除",
  mat_save: "保存",
  mat_cancel: "取消",
  mat_f_name: "材料名称",
  mat_f_family: "类型(如 PLA)",
  mat_f_colors: "颜色",
  mat_f_colname: "颜色名称",
  mat_f_code: "编号(可选)",
  mat_f_addcolor: "添加颜色",
  mat_f_err_name: "名称为空或已存在。",
  mat_del_confirm: "删除自定义材料“{name}”及其库存?",
  mat_p_shore: "邵氏硬度",
  mat_qty: "卷数",
  mat_total_rolls: "总卷数:{n}",
  mat_reorder: "标记待补货",
  mat_order_empty: "没有待补货项目(点击颜色上的购物车图标)。",
  mat_order_copy: "复制列表",
  mat_order_copied: "列表已复制。",
  mat_order_n: "{n} 项",
  mat_order_unmark: "取消标记",
  mat_btn: "材料",
  mat_title: "材料",
  mat_tab_stock: "我的库存",
  mat_tab_db: "数据库",
  mat_tab_cmp: "对比",
  mat_search: "搜索(材料或颜色)",
  mat_all: "所有类型",
  mat_colors_n: "{n} 种颜色",
  mat_add: "加入库存",
  mat_in_stock: "已在库存",
  mat_remove: "移除",
  mat_fav: "偏好",
  mat_photo: "自拍照片",
  mat_photo_rm: "移除照片",
  mat_empty_stock: "暂无库存。请到数据库中添加颜色。",
  mat_cmp_pick: "请选择两种材料进行对比。",
  mat_cmp_a: "材料 A",
  mat_cmp_b: "材料 B",
  mat_cmp_set_a: "设为 A",
  mat_cmp_set_b: "设为 B",
  mat_code: "Bambu 编号",
  mat_best_note: "绿色 = 更优值。空白 = 技术数据表中未核实。",
  mat_src_note: "离线数据库:性能来自 Bambu Lab 数据表(典型值),颜色来自 SpoolmanDB (MIT),编号来自 Bambu-Lab-RFID-Library。预览为生成的插图。",
  mat_p_colors: "颜色",
  mat_p_tm: "熔点 (DSC)",
  mat_p_tg: "玻璃化转变 (Tg)",
  mat_p_vicat: "维卡软化点",
  mat_p_hdt: "热变形温度 (HDT)",
  mat_p_dens: "密度",
  mat_p_ts: "拉伸强度 (XY)",
  mat_p_el: "断裂伸长率 (XY)",
  mat_p_em: "弯曲模量 (XY)",
  mat_p_fs: "弯曲强度 (XY)",
  mat_p_imp: "冲击强度 (XY)",
  mat_p_noz: "喷嘴温度",
  mat_p_bed: "热床温度",
  mat_p_dry: "干燥",
  mat_p_hard: "硬化喷嘴",
  mat_p_enc: "封闭腔体",
  mat_p_tags: "特性",
  mat_hard_0: "不需要",
  mat_hard_1: "需要",
  mat_enc_0: "否",
  mat_enc_1: "可选",
  mat_enc_2: "必需",
  mat_tag_matte: "哑光表面",
  mat_tag_silk: "丝绸光泽",
  mat_tag_multicolor: "多色/渐变",
  mat_tag_tough: "高韧性",
  mat_tag_metal: "金属微粒",
  mat_tag_sparkle: "闪粉/玻璃微珠",
  mat_tag_marble: "大理石效果(石粉)",
  mat_tag_foaming: "打印时发泡(轻量)",
  mat_tag_wood: "木粉",
  mat_tag_glow: "夜光",
  mat_tag_translucent: "半透明",
  mat_tag_cf: "碳纤维 (CF)",
  mat_tag_gf: "玻璃纤维 (GF)",
  mat_tag_abrasive: "磨损性(喷嘴磨损)",
  mat_tag_solvent: "可用丙酮抛光",
  mat_tag_uv: "耐紫外线/耐候",
  mat_tag_hightemp: "耐高温",
  mat_tag_flame: "阻燃 (UL94 V-0)",
  mat_tag_flex: "柔性 (TPU)",
  mat_tag_hygro: "强吸湿",
  mat_tag_soluble: "水溶性",
  mat_tag_support: "支撑材料",
  ams2_empty: "空",
  ams2_section_material: "材料",
  ams2_section_options: "本次打印选项",
  ams2_opt_timelapse: "延时摄影",
  ams2_opt_timelapse_hint: "录制打印视频",
  ams2_opt_bed: "热床调平",
  ams2_opt_bed_hint: "打印前自动进行",
  ams2_opt_flow: "流量校准",
  ams2_opt_flow_hint: "打印前校准",
  ams2_opt_nozzle: "喷嘴偏移校准",
  ams2_opt_nozzle_hint: "取消勾选即可跳过",
  ams2_suggestion: "推荐",
  ams2_external: "外挂",
  ams2_external_sub: "AMS 之外的料盘",
  ams2_no_match: "在 AMS 中未找到匹配的颜色,请选择料槽或保持外挂。",
  ams2_no_filaments: "无法从文件读取耗材信息,可在无 AMS 分配(外挂料盘)的情况下开始打印。",
  ams2_no_trays: "打印机暂无 AMS 料槽数据,可在无自动分配的情况下开始打印。",
  modal_edit_printer_title: "编辑打印机",
  hint_keep_secret: "留空 = 不更改",
  printer_saved: "打印机已保存。",
  gq_title: "全局队列",
  gq_hint: "所有打印机共用一个队列:每个任务都进入该队列,下一台空闲的打印机可以接手。仅当所有打印机属于同一系列时可用(类型相同,Bambu Lab 需为同一打印机系列)。",
  gq_label: "启用全局队列",
  gq_reason_too_few: "不可用:至少需要 2 台打印机。",
  gq_reason_mixed_type: "不可用:打印机类型不同。",
  gq_reason_unsupported_type: "不可用:此类型的打印机不支持队列。",
  gq_reason_mixed_family: "不可用:打印机并非全部属于同一系列。",
  gq_enabled_toast: "全局队列已启用,现有任务已合并。",
  gq_disabled_toast: "全局队列已停用,任务现位于第一台打印机的队列中。",
  log_title: "日志",
  log_hint: "仪表盘的控制台输出(最新行,自动刷新)。便于排查问题,例如开始打印时。",
  log_copy: "复制",
  log_clear: "清除",
  log_autoscroll: "自动滚动",
  log_copied: "日志已复制。",
  log_copy_select: "日志已选中,请按 Ctrl+C 复制。",
  upd_section_title: "程序更新",
  upd_section_hint: "检查 GitHub 仓库中的新版本并安装。仪表盘将短暂重启(源码和 EXE 版本均适用)。",
  upd_available: "有新版本 {latest}(当前:{cur})。",
  upd_release_pending: "版本 {v} 已发布,但其 EXE 尚未构建完成(GitHub Actions),请稍后再试。",
  upd_platform: "版本 {v} 已发布,但没有适用于此平台的发布包。",
  upd_title: "检查新版本并从 GitHub 安装",
  upd_check_failed: "检查更新失败:",
  upd_up_to_date: "已是最新版本 (v{v})。",
  upd_confirm: "发现新版本 {latest}(当前:{cur})。现在从 GitHub 安装吗?仪表盘将短暂重启。",
  upd_installing: "正在安装更新 ...",
  upd_failed: "更新失败:",
  upd_restarting: "已更新到 v{v},仪表盘正在重启 ...",
  upd_manual_restart: "仪表盘无响应,请手动重启并刷新页面。",
  btn_back_to_operation: "返回操作",
  btn_save: "保存",
  settings_language_title: "语言",
  settings_language_hint: "仪表盘的界面语言 - 立即应用于所有标签、按钮和提示文本。服务器的错误消息始终为德语，不受此设置影响。",
  settings_printers_title: "管理打印机",
  settings_printers_hint: "添加、删除、分配到房间以及更改显示顺序。摄像头显示和所有打印功能保留在操作模式中。",
  btn_add_printer: "+ 添加打印机",
  settings_farmbot_hint: "独立的打印任务队列，会自动分配给当前空闲且符合所选制造商/系列的打印机 - 与各打印机自身的队列无关。启用后，每个 FarmBot 会在操作模式下的打印机上方显示自己的卡片。",
  btn_add_farmbot: "+ 添加 FarmBot",
  settings_groups_title: "房间 / 分组",
  settings_groups_hint: "在操作模式下，打印机可以按房间分组显示。删除房间不会删除任何打印机 - 它们会显示在\"无房间\"下。",
  placeholder_new_group_name: "新房间名称（例如：车间）",
  btn_add_group: "+ 创建房间",
  settings_cameras_title: "外部 RTSP 摄像头",
  settings_cameras_hint: "除了打印机自带的摄像头外，还可以添加任意数量的其他 RTSP(S) 摄像头（例如房间全景）- 之后会在操作模式下作为独立卡片显示在所分配的房间（或\"无房间\"）中。如有需要可配置独立登录信息（用户名/密码）。需要 FFmpeg（参见 README/LINUX-INSTALL.md），与 X1/P1/P2/H2/X2 系列的 RTSPS 摄像头相同。",
  btn_add_camera: "+ 添加摄像头",
  settings_mqtt_title: "MQTT 设备（传感器/开关）",
  settings_mqtt_hint: "一个独立于打印机的第二个 MQTT 代理，用于自由定义的传感器（显示数值及历史图表）和开关（发送固定的开/关消息）- 可按打印机绑定，也可独立使用（创建时参见\"无打印机\"）。",
  field_broker_settings: "代理设置",
  label_enabled: "已启用",
  label_broker_address: "代理地址",
  label_port: "端口",
  label_username_optional: "用户名（可选）",
  label_password_optional_unchanged: "密码（可选，留空表示不更改）",
  label_use_tls: "使用 TLS",
  btn_save_broker_settings: "保存代理设置",
  field_sensors_switches: "传感器和开关",
  settings_history_title: "打印历史",
  label_history_max_jobs: "每台打印机保存的最大打印任务数（留空表示不限）",
  hint_history_save: "通过上方\"← 返回操作\"旁的\"保存\"按钮保存（参见那里）- 仅适用于此字段。",
  modal_camera_add_title: "添加摄像头",
  label_name: "名称",
  label_rtsp_url: "RTSP(S) 地址",
  hint_camera_credentials: "URL 本身不含凭据 - 下面两个字段会自动插入（含特殊字符）。",
  label_password_optional: "密码（可选）",
  label_room_optional: "房间（可选）",
  option_no_room: "无房间",
  btn_cancel: "取消",
  modal_add_printer_title: "添加新打印机",
  label_printer_type: "打印机类型",
  type_formlabs: "Formlabs（打印机）",
  type_creality_other: "Creality（其他 Klipper 打印机）",
  label_device_ip: "设备 IP 地址",
  label_access_code: "访问代码（LAN 模式，打印机显示屏 → 设置）",
  label_serial: "序列号",
  label_printer_family: "打印机系列",
  hint_bambu_family: "决定首次文件上传尝试时使用哪种连接设置（X1 和 A1 系列需要不同、部分相反的设置）。若选择错误，第二次尝试会自动使用另一种设置 - 因此打印总能成功，正确选择只是省去一次失败尝试。H2、P1、P2 和 X2 系列目前尚无专门数据 - 暂时使用与 X1 系列相同的设置。",
  hint_formlabs: "需要本地运行的\"PreFormServer\"（Formlabs Local API，PreForm 安装的一部分）- 参见 README。",
  label_api_key: "API 密钥",
  label_use_https: "使用 HTTPS",
  label_webcam_url_optional: "网络摄像头地址（可选）",
  hint_creality_moonraker: "需要在打印机上运行 Moonraker（原厂 K1/K1C/K1 Max/K1 SE 需先通过 SSH \"root\"）- 参见 README。",
  label_api_key_optional_see_readme: "API 密钥（通常不需要，参见 README）",
  label_moonraker_port: "Moonraker 端口",
  hint_ultimaker_api: "使用官方的、无需认证的本地 Ultimaker API - 不需要登录/API 密钥，参见 README。",
  label_port_optional: "端口（可选）",
  btn_add: "添加",
  modal_ams_title: "检查 AMS 分配",
  label_timelapse: "为本次打印录制延时摄影",
  label_bed_leveling: "为本次打印开启自动调平",
  label_flow_cali: "为本次打印进行流量校准",
  btn_start_print: "开始打印",
  modal_history_title: "打印历史",
  btn_close: "关闭",
  sort_newest_first: "排序：最新在前",
  modal_queue_title: "队列",
  btn_bed_empty_send_next: "打印舱已空 - 发送下一个",
  dz_drop_to_queue: "将文件拖放到此处以加入队列",
  dz_or: "或",
  dz_choose_file: "选择文件",
  modal_assign_title: "分配任务",
  label_target_printer: "目标打印机",
  btn_assign: "分配",
  btn_start_next_print: "开始下一个打印",
  hint_farmbot_manual_reorder: "可以用 ▲/▼ 手动调整顺序 - 下次上传文件时会自动重新排序。",
  dz_drop_to_farmbot_queue: "将文件拖放到此处以加入此 FarmBot 的队列",
  modal_farmbot_bed_title: "释放打印舱",
  btn_other_printer: "其他打印机",
  btn_bed_free: "打印舱空闲",
  label_name_suffix_optional: "名称后缀（可选）",
  label_manufacturer: "制造商",
  hint_farmbot_ultimaker: "仅考虑已与仪表盘配对的 Ultimaker 打印机（参见\"管理打印机\"）。",
  label_workday_from: "工作时间从",
  label_workday_to: "工作时间到",
  label_max_queue_days: "队列中的最长等待时间（天）",
  hint_max_queue_days: "达到此等待时间的任务，将在下次自动重新计算顺序时优先处理，不论其打印时长。",
  temp_nozzle: "喷嘴",
  temp_bed: "热床",
  temp_chamber: "机箱",
  tooltip_show_camera: "显示摄像头",
  tooltip_history: "打印历史",
  ams_filament_title: "AMS / 耗材",
  empty_no_printers: "尚未添加任何打印机。",
  btn_add_printer_empty: "+ 添加打印机",
  dz_hint_developer_mode: "需要在打印机上启用开发者模式 / LAN 模式",
  dz_hint_cura_export: "从 Cura 导出，例如通过\"保存到文件\"",
  camera_type_badge: "摄像头",
  switch_type_badge: "开关",
  sensor_type_badge: "传感器",
  btn_on: "开",
  btn_off: "关",
  hint_octoprint_no_chamber: "OctoPrint 不提供机箱温度 / 没有 AMS 对应功能。",
  hint_creality_chamber: "通过 Moonraker 连接。只有在 Klipper 配置中设置了相应传感器时，才会显示机箱温度。",
  hint_ultimaker_no_chamber: "Ultimaker 桌面打印机没有机箱温度传感器。",
  title_progress_thumb: "当前/最后一个打印任务的预览图",
  farmbot_sub_ultimaker: "Ultimaker",
  farmbot_sub_bambu: "Bambu Lab &middot; {family}",
  farmbot_sub_suffix: " &middot; 工作时间 {start}&ndash;{end} &middot; 最长等待 {days} 天",
  farmbot_fits_text: "理论上今天还能开始 {total} 个任务中的 {fits} 个（其中最后一个可以在下班后无人值守继续打印）。",
  farmbot_queue_empty: "队列为空。",
  farmbot_queue_waiting_badge: "{count} 个等待中",
  btn_farmbot_queue: "队列",
  farmbot_dz_gcode: "将已切片的 .gcode 文件拖放到此处",
  farmbot_dz_gcode3mf: "将已切片的 .gcode.3mf 文件拖放到此处",
  btn_farmbot_start_next: "开始下一个打印",
  btn_edit: "编辑",
  btn_delete: "删除",
  btn_show: "显示",
  btn_remove: "移除",
  btn_enable: "启用",
  btn_disable: "停用",
  empty_no_farmbots: "尚未创建任何 FarmBot。",
  farmbot_disabled_hint: "（已停用）",
  farmbot_manage_sub_suffix: " &middot; 工作时间 {start}&ndash;{end} &middot; 最长 {days} 天",
  sort_alpha: "排序：A-Z",
  history_empty: "尚未通过仪表盘发送任何打印任务。",
  farmbot_queue_modal_title_suffix: " - 队列",
  farmbot_default_name: "FarmBot",
  loading_generic: "正在加载...",
  field_current_file: "当前文件",
  btn_abort_print: "中止",
  confirm_abort_print: "确定要中止当前的打印任务吗？此操作无法撤销。",
  toast_abort_sent: "已发送中止请求。",
  toast_abort_failed: "中止失败。",
  toast_abort_network_error: "中止时发生网络错误。"
},
ja: {
  layout_switch_title: "カードレイアウト",
  btn_settings: "設定",
  upd_btn: "更新",
  stor_title: "印刷ファイルの保存場所",
  stor_hint: "印刷履歴、キュー、FarmBot キュー（送信済みの .gcode.3mf/.gcode ファイル）用のフォルダです。設定 (config.json)、材料在庫、プリンターファームはプログラムフォルダに残ります。このフォルダはダッシュボードを実行しているコンピューター上にあります。",
  stor_browse: "参照...",
  stor_reset: "標準",
  stor_move: "既存のファイルを新しい場所へ移動する",
  stor_apply: "保存場所を適用",
  stor_current: "現在：",
  stor_default_tag: "標準",
  stor_size: "{n} ファイル、{s}",
  stor_modal_title: "フォルダを選択",
  stor_newfolder: "+ 新しいフォルダ",
  stor_newfolder_prompt: "新しいフォルダの名前：",
  stor_choose: "このフォルダを選択",
  stor_empty: "サブフォルダなし",
  stor_not_writable: "注意：このフォルダには書き込めません。",
  stor_moving: "移動中... {a}/{b} ファイル（{s} / {p}）",
  stor_finishing: "完了処理中...",
  stor_done: "保存場所を変更しました。",
  stor_failed: "処理に失敗しました。",
  stor_same: "すでに現在の保存場所です。",
  stor_need_path: "フォルダを指定してください。",
  stor_confirm_move: "印刷ファイルを {p} へ移動しますか？古いファイルは後で削除されます。",
  stor_confirm_switch: "保存場所を {p} に変更しますか？既存のファイルは元の場所に残り、表示されなくなります。",
  stor_switched: "保存場所を変更しました。",
  restart_title: "サービスを再起動",
  restart_hint: "ダッシュボードを再起動します(config.json の編集後や接続が止まったときなど)。その後ページは自動的に再読み込みされます。",
  restart_btn: "サービスを再起動",
  restart_confirm: "今すぐダッシュボードを再起動しますか?実行中のアップロードやカメラ配信は一時的に中断されます。",
  restart_running: "ダッシュボードを再起動しています ...",
  restart_failed: "再起動を開始できませんでした。",
  farm_tip_ams_temp: "温度",
  farm_tip_ams_hum: "湿度",
  farm_tip_level: "レベル {n}",
  farm_drop_none: "ファイルをプリンターにドロップしてください。",
  farm_drop_unassigned: "実際のプリンターがまだ割り当てられていません。",
  farm_drop_unsupported: "このプリンター種別はドラッグ&ドロップ印刷に対応していません。",
  farm_tip_drop: "G-code ファイルをここにドロップして印刷",
  farm_room: "部屋と設備",
  farm_fan: "換気扇",
  farm_sensor: "センサー表示",
  farm_camera: "カメラ",
  farm_lamp: "照明",
  farm_label: "ラベル",
  farm_xpos: "壁での位置(マス)",
  farm_height: "高さ(cm)",
  farm_switch_src: "スイッチ(MQTT)",
  farm_state_src: "状態の取得元(任意)",
  farm_topic: "MQTT トピック",
  farm_on_vals: "「オン」を表す値(カンマ区切り)",
  farm_channel: "表示 {n}",
  farm_unit: "単位",
  farm_kind: "種類",
  farm_k_temp: "温度",
  farm_k_hum: "湿度",
  farm_k_other: "その他",
  farm_width: "幅(マス)",
  farm_pick: "- 選択 -",
  farm_pick_sensor: "センサーを引き継ぐ",
  farm_cam_src: "カメラの取得元",
  farm_tip_on: "オン",
  farm_tip_off: "オフ",
  farm_tip_unknown: "状態不明",
  farm_tip_click_toggle: "クリックで切替",
  farm_tip_click_cam: "クリックでライブ映像",
  farm_hist_hint: "グラフの履歴はブラウザ内に保持され、再読み込みで消えます。",
  farm_room_hint: "奥の壁に取り付け:ドラッグまたは矢印キー(左右=横、上下=高さ)。スイッチとセンサーは設定の「MQTT デバイス」から。",
  farm_export: "エクスポート",
  farm_ams_hint: "下のプリンターと同じ棚板=AMSはプリンターの上。別の棚板(真上など)を選ぶ=その棚板の上に置かれます。",
  mat_loaded_extra: "セット中だが在庫なし:{list}",
  farm_board_h: "棚板 {n}:高さ(cm)",
  farm_board_hint: "棚板を自由に配置:マウスで上下にドラッグするか高さを入力。支柱や空きをドラッグすると棚全体が動きます。",
  farm_mode_build: "作業場を作る",
  farm_mode_dev: "機器を配置",
  farm_build_hint: "まず棚と作業台を自由に配置します。ドラッグまたは矢印キーで移動、サイズと段数を設定。ステップ2までプリンターはロックされます。",
  farm_dev_hint: "棚と作業台はロック中です。プリンターとAMSを追加し、棚板や作業台へドラッグします。",
  farm_dev_nofurn: "棚や作業台がまだありません - 先にステップ1を行ってください。",
  farm_dup: "複製",
  farm_bar_idle: "待機",
  farm_bar_offline: "オフライン",
  farm_bar_error: "エラー",
  mat_loaded_h: "プリンターにセット中",
  mat_loaded_sum: "{p} 台に {n} 巻",
  mat_loaded_none: "接続中のプリンターにセットされた巻は検出されていません。",
  mat_loaded_unk: "カタログ外",
  mat_in_prn: "プリンター内 {n}×",
  mat_slot_ams: "AMS {u} · スロット {t}",
  mat_slot_ht: "AMS HT",
  farm_zoom: "ズーム",
  tab_farm: "プリンターファーム",
  mat_diam_h: "{d} mm 材料（{n} 巻）",
  mat_brand_all: "すべてのメーカー",
  mat_f_diam: "フィラメント径",
  farm_state_offline: "オフライン（電源オフ）",
  farm_state_idle: "待機中",
  farm_state_printing: "印刷中",
  farm_state_paused: "一時停止",
  farm_state_error: "エラー",
  farm_shelf: "棚",
  farm_bench: "作業台",
  farm_tip_unassigned: "実機プリンターに未割り当て",
  farm_tip_file: "ファイル",
  farm_tip_progress: "進捗",
  farm_tip_nozzle: "ノズル",
  farm_tip_bed: "ベッド",
  farm_tip_chamber: "チャンバー",
  farm_empty_slot: "空",
  farm_clear_confirm: "仮想ワークショップをすべて消去しますか？",
  farm_add: "追加",
  farm_furniture: "家具",
  farm_sel: "選択中",
  farm_none_sel: "未選択です。オブジェクトをクリックしてください。",
  farm_w: "幅（マス）",
  farm_d: "奥行（マス）",
  farm_levels: "棚板",
  farm_model: "モデル",
  farm_real: "実機プリンター",
  farm_unassigned: "– 未割り当て –",
  farm_ams_printer: "所属プリンター",
  farm_ams_unit: "AMS 番号",
  farm_level: "棚板",
  farm_delete: "削除",
  farm_workshop: "ワークショップ",
  farm_grid: "グリッド表示",
  farm_clear: "ワークショップを消去",
  farm_help: "マウスでドラッグ、または矢印キーで移動。Del で削除。プリンターと AMS は棚板や作業台の上に置くと載ります。",
  farm_settings: "設定",
  mat_move_up: "上へ",
  mat_move_down: "下へ",
  mat_move_left: "左へ",
  mat_move_right: "右へ",
  tab_printers: "プリンター",
  tab_material: "材料在庫",
  mat_edit_stock: "在庫を編集",
  mat_done: "完了",
  mat_export_json: "エクスポート(JSON・完全)",
  mat_export_csv: "エクスポート(CSV)",
  mat_param: "パラメータ",
  mat_zero: "使い切り(0巻)",
  mat_tab_order: "再注文",
  mat_new: "独自の材料を追加",
  mat_custom: "独自",
  mat_edit: "編集",
  mat_delete: "削除",
  mat_save: "保存",
  mat_cancel: "キャンセル",
  mat_f_name: "材料名",
  mat_f_family: "タイプ(例 PLA)",
  mat_f_colors: "色",
  mat_f_colname: "色名",
  mat_f_code: "番号(任意)",
  mat_f_addcolor: "色を追加",
  mat_f_err_name: "名前が未入力または重複しています。",
  mat_del_confirm: "「{name}」と在庫を削除しますか?",
  mat_p_shore: "ショア硬度",
  mat_qty: "巻数",
  mat_total_rolls: "合計巻数:{n}",
  mat_reorder: "再注文にマーク",
  mat_order_empty: "再注文にマークされた項目はありません(色のカートアイコン)。",
  mat_order_copy: "リストをコピー",
  mat_order_copied: "リストをコピーしました。",
  mat_order_n: "{n} 件",
  mat_order_unmark: "マーク解除",
  mat_btn: "材料",
  mat_title: "材料",
  mat_tab_stock: "在庫",
  mat_tab_db: "データベース",
  mat_tab_cmp: "比較",
  mat_search: "検索(材料または色)",
  mat_all: "すべてのタイプ",
  mat_colors_n: "{n} 色",
  mat_add: "在庫に追加",
  mat_in_stock: "在庫あり",
  mat_remove: "削除",
  mat_fav: "お気に入り",
  mat_photo: "自分の写真",
  mat_photo_rm: "写真を削除",
  mat_empty_stock: "在庫がありません。データベースから色を追加してください。",
  mat_cmp_pick: "比較する材料を2つ選んでください。",
  mat_cmp_a: "材料 A",
  mat_cmp_b: "材料 B",
  mat_cmp_set_a: "Aに設定",
  mat_cmp_set_b: "Bに設定",
  mat_code: "Bambu番号",
  mat_best_note: "緑 = 優れた値。空欄 = データシートで未確認。",
  mat_src_note: "オフラインDB:特性はBambu Labデータシート(代表値)、色はSpoolmanDB (MIT)、番号はBambu-Lab-RFID-Library。プレビューは生成イラストです。",
  mat_p_colors: "色",
  mat_p_tm: "融点 (DSC)",
  mat_p_tg: "ガラス転移 (Tg)",
  mat_p_vicat: "ビカット軟化点",
  mat_p_hdt: "熱変形温度 (HDT)",
  mat_p_dens: "密度",
  mat_p_ts: "引張強度 (XY)",
  mat_p_el: "破断伸び (XY)",
  mat_p_em: "曲げ弾性率 (XY)",
  mat_p_fs: "曲げ強度 (XY)",
  mat_p_imp: "衝撃強度 (XY)",
  mat_p_noz: "ノズル温度",
  mat_p_bed: "ベッド温度",
  mat_p_dry: "乾燥",
  mat_p_hard: "硬化ノズル",
  mat_p_enc: "エンクロージャ",
  mat_p_tags: "特徴",
  mat_hard_0: "不要",
  mat_hard_1: "必要",
  mat_enc_0: "不要",
  mat_enc_1: "任意",
  mat_enc_2: "必須",
  mat_tag_matte: "マット仕上げ",
  mat_tag_silk: "シルク光沢",
  mat_tag_multicolor: "マルチカラー/グラデ",
  mat_tag_tough: "高靭性",
  mat_tag_metal: "メタリック粒子",
  mat_tag_sparkle: "ラメ/ガラス粒子",
  mat_tag_marble: "大理石調(石粉)",
  mat_tag_foaming: "印刷時に発泡(軽量)",
  mat_tag_wood: "木粉",
  mat_tag_glow: "蓄光",
  mat_tag_translucent: "半透明",
  mat_tag_cf: "カーボンファイバー (CF)",
  mat_tag_gf: "ガラス繊維 (GF)",
  mat_tag_abrasive: "研磨性(ノズル摩耗)",
  mat_tag_solvent: "アセトン平滑化可",
  mat_tag_uv: "耐UV・耐候性",
  mat_tag_hightemp: "耐熱",
  mat_tag_flame: "難燃 (UL94 V-0)",
  mat_tag_flex: "柔軟 (TPU)",
  mat_tag_hygro: "高吸湿性",
  mat_tag_soluble: "水溶性",
  mat_tag_support: "サポート材",
  ams2_empty: "空",
  ams2_section_material: "材料",
  ams2_section_options: "この印刷のオプション",
  ams2_opt_timelapse: "タイムラプス",
  ams2_opt_timelapse_hint: "印刷の動画を録画",
  ams2_opt_bed: "ベッドレベリング",
  ams2_opt_bed_hint: "印刷前に自動実行",
  ams2_opt_flow: "フロー校正",
  ams2_opt_flow_hint: "印刷前に校正",
  ams2_opt_nozzle: "ノズルオフセット校正",
  ams2_opt_nozzle_hint: "チェックを外すとスキップ",
  ams2_suggestion: "推奨",
  ams2_external: "外部",
  ams2_external_sub: "AMS 外のスプール",
  ams2_no_match: "AMS に一致する色がありません。スロットを選ぶか外部のままにしてください。",
  ams2_no_filaments: "ファイルからフィラメント情報を読み取れませんでした。AMS 割り当てなし(外部スプール)で開始できます。",
  ams2_no_trays: "プリンターから現在の AMS スロット情報がありません。自動割り当てなしで開始できます。",
  modal_edit_printer_title: "プリンターを編集",
  hint_keep_secret: "空欄 = 変更なし",
  printer_saved: "プリンターを保存しました。",
  gq_title: "グローバルキュー",
  gq_hint: "すべてのプリンターが1つのキューを共有します。次に空いたプリンターがジョブを引き継げます。すべてのプリンターが同じファミリーの場合のみ利用できます(同じ種類、Bambu Lab は同じシリーズ)。",
  gq_label: "グローバルキューを有効にする",
  gq_reason_too_few: "利用不可: プリンターが2台以上必要です。",
  gq_reason_mixed_type: "利用不可: プリンターの種類が異なります。",
  gq_reason_unsupported_type: "利用不可: この種類のプリンターはキューに対応していません。",
  gq_reason_mixed_family: "利用不可: すべてが同じファミリーではありません。",
  gq_enabled_toast: "グローバルキューを有効にしました。既存のジョブを統合しました。",
  gq_disabled_toast: "グローバルキューを無効にしました。ジョブは最初のプリンターのキューにあります。",
  log_title: "ログ",
  log_hint: "ダッシュボードのコンソール出力(最新の行、自動更新)。印刷開始時などのトラブルシューティングに役立ちます。",
  log_copy: "コピー",
  log_clear: "クリア",
  log_autoscroll: "自動スクロール",
  log_copied: "ログをコピーしました。",
  log_copy_select: "ログを選択しました。Ctrl+C でコピーしてください。",
  upd_section_title: "プログラムの更新",
  upd_section_hint: "GitHub リポジトリの新バージョンを確認してインストールします。ダッシュボードは短時間再起動します(ソース版・EXE 版とも)。",
  upd_available: "新バージョン {latest} があります(現在: {cur})。",
  upd_release_pending: "バージョン {v} がありますが、EXE リリースはまだビルド中です(GitHub Actions)。後でもう一度お試しください。",
  upd_platform: "バージョン {v} がありますが、このプラットフォーム用のパッケージはありません。",
  upd_title: "新バージョンを確認し GitHub からインストール",
  upd_check_failed: "更新の確認に失敗:",
  upd_up_to_date: "最新です (v{v})。",
  upd_confirm: "新バージョン {latest} があります(現在: {cur})。GitHub からインストールしますか?ダッシュボードは短時間再起動します。",
  upd_installing: "更新をインストール中 ...",
  upd_failed: "更新に失敗:",
  upd_restarting: "v{v} に更新しました。再起動中 ...",
  upd_manual_restart: "応答がありません。手動で再起動してページを再読み込みしてください。",
  btn_back_to_operation: "操作画面に戻る",
  btn_save: "保存",
  settings_language_title: "言語",
  settings_language_hint: "ダッシュボードの表示言語です - すべてのラベル、ボタン、ヒントテキストに即時反映されます。サーバーからのエラーメッセージはこの設定に関わらずドイツ語のままです。",
  settings_printers_title: "プリンターの管理",
  settings_printers_hint: "追加、削除、部屋への割り当て、表示順の変更ができます。カメラ表示とすべての印刷機能は操作モードのままです。",
  btn_add_printer: "+ プリンターを追加",
  settings_farmbot_hint: "選択したメーカー/ファミリーに合う、現在空いているプリンターに自動的に割り当てられる独立した印刷ジョブの待機列です - 各プリンター自身の待機列とは独立しています。有効にすると、操作モードでプリンターの上に各 FarmBot 専用のカードが表示されます。",
  btn_add_farmbot: "+ FarmBot を追加",
  settings_groups_title: "部屋 / グループ",
  settings_groups_hint: "操作モードではプリンターを部屋ごとにグループ化して表示できます。部屋を削除してもプリンターは削除されません - その後は「部屋なし」に表示されます。",
  placeholder_new_group_name: "新しい部屋の名前（例：工房）",
  btn_add_group: "+ 部屋を作成",
  settings_cameras_title: "外部 RTSP カメラ",
  settings_cameras_hint: "プリンター内蔵カメラに加えて、任意の RTSP(S) カメラを追加できます（例：部屋全体の様子）- 操作モードでは割り当てられた部屋（または「部屋なし」）に専用カードとして表示されます。必要に応じて専用のログイン情報（ユーザー名/パスワード）を設定できます。X1/P1/P2/H2/X2 シリーズの RTSPS カメラと同様に FFmpeg が必要です（README/LINUX-INSTALL.md 参照）。",
  btn_add_camera: "+ カメラを追加",
  settings_mqtt_title: "MQTT デバイス（センサー/スイッチ）",
  settings_mqtt_hint: "プリンターとは独立した、自由に定義できるセンサー（値の表示、履歴グラフ付き）とスイッチ（固定のオン/オフメッセージ送信）用の第二の MQTT ブローカーです - プリンターごと、または独立（作成時に「プリンターなし」を参照）のいずれかで使用できます。",
  field_broker_settings: "ブローカー設定",
  label_enabled: "有効",
  label_broker_address: "ブローカーアドレス",
  label_port: "ポート",
  label_username_optional: "ユーザー名（任意）",
  label_password_optional_unchanged: "パスワード（任意、空欄のままなら変更なし）",
  label_use_tls: "TLS を使用",
  btn_save_broker_settings: "ブローカー設定を保存",
  field_sensors_switches: "センサー＆スイッチ",
  settings_history_title: "印刷履歴",
  label_history_max_jobs: "プリンターごとに保存する印刷ジョブの最大数（空欄なら無制限）",
  hint_history_save: "上部の「← 操作画面に戻る」の横にある「保存」ボタンで保存されます（そちら参照）- この項目にのみ適用されます。",
  modal_camera_add_title: "カメラを追加",
  label_name: "名前",
  label_rtsp_url: "RTSP(S) URL",
  hint_camera_credentials: "URL 自体には認証情報を含めません - 下の2つの項目が自動的に（特殊文字含めて）組み込まれます。",
  label_password_optional: "パスワード（任意）",
  label_room_optional: "部屋（任意）",
  option_no_room: "部屋なし",
  btn_cancel: "キャンセル",
  modal_add_printer_title: "新しいプリンターを追加",
  label_printer_type: "プリンターの種類",
  type_formlabs: "Formlabs（プリンター）",
  type_creality_other: "Creality（その他の Klipper プリンター）",
  label_device_ip: "デバイスの IP アドレス",
  label_access_code: "アクセスコード（LAN モード、プリンターのディスプレイ → 設定）",
  label_serial: "シリアル番号",
  label_printer_family: "プリンターファミリー",
  hint_bambu_family: "最初のファイルアップロード時にどの接続設定を使うかを決めます（X1 シリーズと A1 シリーズでは異なる、場合によっては正反対の設定が必要です）。選択を誤った場合は2回目の試行で自動的に別の設定が試されます - いずれにしても印刷は実行されますが、正しく選べば失敗を1回減らせます。H2、P1、P2、X2 シリーズについては独自のデータがまだなく、現時点では X1 シリーズと同じ設定を使用します。",
  hint_formlabs: "ローカルで動作する「PreFormServer」（Formlabs Local API、PreForm インストールの一部）が必要です - README を参照してください。",
  label_api_key: "API キー",
  label_use_https: "HTTPS を使用",
  label_webcam_url_optional: "ウェブカメラ URL（任意）",
  hint_creality_moonraker: "プリンター上で Moonraker が必要です（出荷時の K1/K1C/K1 Max/K1 SE はまず SSH で「root 化」が必要）- README を参照してください。",
  label_api_key_optional_see_readme: "API キー（通常は不要、README を参照）",
  label_moonraker_port: "Moonraker のポート",
  hint_ultimaker_api: "公式の認証不要なローカル Ultimaker API を使用します - ログインや API キーは不要です、README を参照してください。",
  label_port_optional: "ポート（任意）",
  btn_add: "追加",
  modal_ams_title: "AMS の割り当てを確認",
  label_timelapse: "この印刷のタイムラプスを記録する",
  label_bed_leveling: "この印刷で自動ベッドレベリングを行う",
  label_flow_cali: "この印刷でフローキャリブレーションを行う",
  btn_start_print: "印刷を開始",
  modal_history_title: "印刷履歴",
  btn_close: "閉じる",
  sort_newest_first: "並び順：新しい順",
  modal_queue_title: "待機列",
  btn_bed_empty_send_next: "プレート空 - 次を送信",
  dz_drop_to_queue: "ここにファイルをドロップして待機列に追加",
  dz_or: "または",
  dz_choose_file: "ファイルを選択",
  modal_assign_title: "ジョブを割り当て",
  label_target_printer: "対象プリンター",
  btn_assign: "割り当て",
  btn_start_next_print: "次の印刷を開始",
  hint_farmbot_manual_reorder: "▲/▼ で順序を手動変更できます - 次にファイルがアップロードされると自動的に再ソートされます。",
  dz_drop_to_farmbot_queue: "ここにファイルをドロップしてこの FarmBot の待機列に追加",
  modal_farmbot_bed_title: "印刷プレートを解放",
  btn_other_printer: "別のプリンター",
  btn_bed_free: "プレート空き",
  label_name_suffix_optional: "名前の補足（任意）",
  label_manufacturer: "メーカー",
  hint_farmbot_ultimaker: "ダッシュボードに既に接続済みの Ultimaker プリンターのみが対象です（「プリンターの管理」参照）。",
  label_workday_from: "稼働時間（開始）",
  label_workday_to: "稼働時間（終了）",
  label_max_queue_days: "待機列での最大待機時間（日数）",
  hint_max_queue_days: "この待機時間に達したジョブは、次回の順序の自動再計算時に印刷時間に関わらず優先的に処理されます。",
  temp_nozzle: "ノズル",
  temp_bed: "ベッド",
  temp_chamber: "チャンバー",
  tooltip_show_camera: "カメラを表示",
  tooltip_history: "印刷履歴",
  ams_filament_title: "AMS / フィラメント",
  empty_no_printers: "まだプリンターが登録されていません。",
  btn_add_printer_empty: "+ プリンターを追加",
  dz_hint_developer_mode: "プリンターのデベロッパーモード / LAN モードが必要です",
  dz_hint_cura_export: "Cura からのエクスポート、例：「ファイルに保存」経由",
  camera_type_badge: "カメラ",
  switch_type_badge: "スイッチ",
  sensor_type_badge: "センサー",
  btn_on: "オン",
  btn_off: "オフ",
  hint_octoprint_no_chamber: "OctoPrint はチャンバー温度を提供しません / AMS に相当する機能はありません。",
  hint_creality_chamber: "Moonraker 経由で接続されています。チャンバー温度は Klipper の設定で対応するセンサーが設定されている場合のみ表示されます。",
  hint_ultimaker_no_chamber: "Ultimaker のデスクトッププリンターにはチャンバー温度センサーがありません。",
  title_progress_thumb: "現在/直前の印刷ジョブのプレビュー",
  farmbot_sub_ultimaker: "Ultimaker",
  farmbot_sub_bambu: "Bambu Lab &middot; {family}",
  farmbot_sub_suffix: " &middot; 稼働時間 {start}&ndash;{end} &middot; 最大待機 {days} 日",
  farmbot_fits_text: "理論上、本日中に {total} 件中 {fits} 件のジョブを開始できます（最後の1件は終業後も無人のまま印刷を継続できます）。",
  farmbot_queue_empty: "待機列は空です。",
  farmbot_queue_waiting_badge: "{count} 件待機中",
  btn_farmbot_queue: "待機列",
  farmbot_dz_gcode: "スライス済みの .gcode ファイルをここにドロップ",
  farmbot_dz_gcode3mf: "スライス済みの .gcode.3mf ファイルをここにドロップ",
  btn_farmbot_start_next: "次の印刷を開始",
  btn_edit: "編集",
  btn_delete: "削除",
  btn_show: "表示",
  btn_remove: "削除（登録解除）",
  btn_enable: "有効化",
  btn_disable: "無効化",
  empty_no_farmbots: "まだ FarmBot が作成されていません。",
  farmbot_disabled_hint: "（無効）",
  farmbot_manage_sub_suffix: " &middot; 稼働時間 {start}&ndash;{end} &middot; 最大 {days} 日",
  sort_alpha: "並び順：A-Z",
  history_empty: "まだダッシュボード経由で送信された印刷ジョブはありません。",
  farmbot_queue_modal_title_suffix: " - 待機列",
  farmbot_default_name: "FarmBot",
  loading_generic: "読み込み中...",
  field_current_file: "現在のファイル",
  btn_abort_print: "中止",
  confirm_abort_print: "実行中の印刷を本当に中止しますか？この操作は元に戻せません。",
  toast_abort_sent: "中止をリクエストしました。",
  toast_abort_failed: "中止に失敗しました。",
  toast_abort_network_error: "中止時にネットワークエラーが発生しました。"
},
tr: {
  layout_switch_title: "Kart duzeni",
  btn_settings: "Ayarlar",
  upd_btn: "Guncelle",
  stor_title: "Baski dosyalarinin konumu",
  stor_hint: "Baski gecmisi, kuyruklar ve FarmBot kuyrugu (gonderilen .gcode.3mf/.gcode dosyalari) icin klasor. Ayarlar (config.json), malzeme deposu ve yazici ciftligi program klasorunde kalir. Klasor, panelin calistigi bilgisayardadir.",
  stor_browse: "Gozat...",
  stor_reset: "Varsayilan",
  stor_move: "Mevcut dosyalari yeni konuma tasi",
  stor_apply: "Konumu uygula",
  stor_current: "Gecerli:",
  stor_default_tag: "varsayilan",
  stor_size: "{n} dosya, {s}",
  stor_modal_title: "Klasor sec",
  stor_newfolder: "+ Yeni klasor",
  stor_newfolder_prompt: "Yeni klasorun adi:",
  stor_choose: "Bu klasoru sec",
  stor_empty: "Alt klasor yok",
  stor_not_writable: "Dikkat: Bu klasore yazilamiyor.",
  stor_moving: "Tasiniyor... {a}/{b} dosya ({s} / {p})",
  stor_finishing: "Tamamlaniyor...",
  stor_done: "Konum degistirildi.",
  stor_failed: "Islem basarisiz.",
  stor_same: "Bu zaten gecerli konum.",
  stor_need_path: "Lutfen bir klasor girin.",
  stor_confirm_move: "Baski dosyalari {p} konumuna tasinsin mi? Eski dosyalar sonra silinir.",
  stor_confirm_switch: "Konum {p} olarak degistirilsin mi? Mevcut dosyalar eski konumda kalir ve artik gorunmez.",
  stor_switched: "Konum degistirildi.",
  restart_title: "Hizmeti yeniden baslat",
  restart_hint: "Panoyu yeniden baslatir (ornegin config.json duzenlendikten sonra veya bir baglanti takildiginda). Sayfa sonra otomatik yenilenir.",
  restart_btn: "Hizmeti yeniden baslat",
  restart_confirm: "Pano simdi yeniden baslatilsin mi? Devam eden yuklemeler ve kamera akislari kisa sure kesilir.",
  restart_running: "Pano yeniden baslatiliyor ...",
  restart_failed: "Yeniden baslatma tetiklenemedi.",
  farm_tip_ams_temp: "Sicaklik",
  farm_tip_ams_hum: "Nem",
  farm_tip_level: "Seviye {n}",
  farm_drop_none: "Dosyayi bir yaziciya birakin.",
  farm_drop_unassigned: "Bu yaziciya henuz gercek bir yazici atanmadi.",
  farm_drop_unsupported: "Bu yazici turu surukle-birak ile yazdirmayi desteklemiyor.",
  farm_tip_drop: "Yazdirmak icin G-code dosyasini buraya birakin",
  farm_room: "Oda ve ekipman",
  farm_fan: "Egzoz fani",
  farm_sensor: "Sensor ekrani",
  farm_camera: "Kamera",
  farm_lamp: "Lamba",
  farm_label: "Etiket",
  farm_xpos: "Duvardaki konum (hucre)",
  farm_height: "Yukseklik (cm)",
  farm_switch_src: "Anahtar (MQTT)",
  farm_state_src: "Durum kaynagi (istege bagli)",
  farm_topic: "MQTT topic",
  farm_on_vals: "\"Acik\" anlamina gelen degerler (virgulle)",
  farm_channel: "Deger {n}",
  farm_unit: "Birim",
  farm_kind: "Tur",
  farm_k_temp: "Sicaklik",
  farm_k_hum: "Nem",
  farm_k_other: "Diger",
  farm_width: "Genislik (hucre)",
  farm_pick: "- sec -",
  farm_pick_sensor: "Sensoru al",
  farm_cam_src: "Kamera kaynagi",
  farm_tip_on: "Acik",
  farm_tip_off: "Kapali",
  farm_tip_unknown: "durum bilinmiyor",
  farm_tip_click_toggle: "Degistirmek icin tikla",
  farm_tip_click_cam: "Canli goruntu icin tikla",
  farm_hist_hint: "Grafik gecmisi tarayicida tutulur, yenilemede kaybolur.",
  farm_room_hint: "Arka duvara asilir: surukle veya ok tuslari (sag/sol yan, yukari/asagi yukseklik). Anahtar ve sensorler ayarlardaki \"MQTT cihazlari\"ndan gelir.",
  farm_export: "Disa aktar",
  farm_ams_hint: "Alttaki yaziciyla ayni raf = AMS yazicinin ustunde durur. Baska raf (or. hemen ustu) = AMS o rafta durur.",
  mat_loaded_extra: "Takili ama stokta yok: {list}",
  farm_board_h: "Raf {n}: yukseklik (cm)",
  farm_board_hint: "Raflari serbestce yerlestirin: fareyle yukari/asagi surukleyin veya yuksekligi girin. Direk veya bos alani surukleme tum rafi tasir.",
  farm_mode_build: "Atolyeyi kur",
  farm_mode_dev: "Cihazlari yerlestir",
  farm_build_hint: "Once raflari ve tezgahlari serbestce yerlestirin: fareyle surukleyin veya ok tuslariyla tasiyin, boyut ve raf sayisini ayarlayin. Yazicilar 2. adima kadar kilitlidir.",
  farm_dev_hint: "Raflar ve tezgahlar kilitli. Yazici ve AMS ekleyip raf veya tezgaha surukleyin.",
  farm_dev_nofurn: "Henuz raf veya tezgah yok - once 1. adimi yapin.",
  farm_dup: "Cogalt",
  farm_bar_idle: "Hazir",
  farm_bar_offline: "Cevrimdisi",
  farm_bar_error: "Hata",
  mat_loaded_h: "Yazicilara takili",
  mat_loaded_sum: "{p} yazicida {n} makara",
  mat_loaded_none: "Bagli yazicilarda su an makara algilanmiyor.",
  mat_loaded_unk: "katalogda yok",
  mat_in_prn: "Yazicilarda {n}×",
  mat_slot_ams: "AMS {u} · yuva {t}",
  mat_slot_ht: "AMS HT",
  farm_zoom: "Yakınlaştırma",
  tab_farm: "Yazıcı çiftliği",
  mat_diam_h: "{d} mm malzeme ({n} makara)",
  mat_brand_all: "Tüm üreticiler",
  mat_f_diam: "Filament çapı",
  farm_state_offline: "Çevrimdışı (kapalı)",
  farm_state_idle: "Boşta",
  farm_state_printing: "Yazdırıyor",
  farm_state_paused: "Duraklatıldı",
  farm_state_error: "Hata",
  farm_shelf: "Raf",
  farm_bench: "Tezgah",
  farm_tip_unassigned: "Gerçek yazıcıya atanmadı",
  farm_tip_file: "Dosya",
  farm_tip_progress: "İlerleme",
  farm_tip_nozzle: "Nozul",
  farm_tip_bed: "Tabla",
  farm_tip_chamber: "Hazne",
  farm_empty_slot: "boş",
  farm_clear_confirm: "Tüm sanal atölye temizlensin mi?",
  farm_add: "Ekle",
  farm_furniture: "Mobilya",
  farm_sel: "Seçim",
  farm_none_sel: "Seçili öğe yok. Bir nesneye tıklayın.",
  farm_w: "Genişlik (hücre)",
  farm_d: "Derinlik (hücre)",
  farm_levels: "Raf katları",
  farm_model: "Model",
  farm_real: "Gerçek yazıcı",
  farm_unassigned: "– atanmadı –",
  farm_ams_printer: "Ait olduğu yazıcı",
  farm_ams_unit: "AMS numarası",
  farm_level: "Raf katı",
  farm_delete: "Sil",
  farm_workshop: "Atölye",
  farm_grid: "Izgarayı göster",
  farm_clear: "Atölyeyi temizle",
  farm_help: "Nesneleri fareyle sürükleyin veya ok tuşlarıyla taşıyın; Del siler. Yazıcılar ve AMS, raf katı veya tezgah üzerine konulunca oraya oturur.",
  farm_settings: "Ayarlar",
  mat_move_up: "Yukarı",
  mat_move_down: "Aşağı",
  mat_move_left: "Sola",
  mat_move_right: "Sağa",
  tab_printers: "Yazıcılar",
  tab_material: "Malzeme deposu",
  mat_edit_stock: "Stoğu düzenle",
  mat_done: "Bitti",
  mat_export_json: "Dışa aktar (JSON, tam)",
  mat_export_csv: "Dışa aktar (CSV)",
  mat_param: "Parametreler",
  mat_zero: "bitti (0 makara)",
  mat_tab_order: "Yeniden sipariş",
  mat_new: "Kendi malzemeni ekle",
  mat_custom: "Özel",
  mat_edit: "Düzenle",
  mat_delete: "Sil",
  mat_save: "Kaydet",
  mat_cancel: "İptal",
  mat_f_name: "Malzeme adı",
  mat_f_family: "Tür (ör. PLA)",
  mat_f_colors: "Renkler",
  mat_f_colname: "Renk adı",
  mat_f_code: "Numara (isteğe bağlı)",
  mat_f_addcolor: "Renk ekle",
  mat_f_err_name: "Ad eksik veya zaten kullanılıyor.",
  mat_del_confirm: "\"{name}\" ve stoğu silinsin mi?",
  mat_p_shore: "Shore sertliği",
  mat_qty: "Makara",
  mat_total_rolls: "Toplam makara: {n}",
  mat_reorder: "Yeniden sipariş için işaretle",
  mat_order_empty: "Sipariş için işaretli yok (renkteki sepet simgesi).",
  mat_order_copy: "Listeyi kopyala",
  mat_order_copied: "Liste kopyalandı.",
  mat_order_n: "{n} kalem",
  mat_order_unmark: "İşareti kaldır",
  mat_btn: "Malzeme",
  mat_title: "Malzemeler",
  mat_tab_stock: "Stokum",
  mat_tab_db: "Veritabanı",
  mat_tab_cmp: "Karşılaştır",
  mat_search: "Ara (malzeme veya renk)",
  mat_all: "Tüm türler",
  mat_colors_n: "{n} renk",
  mat_add: "Stoğa ekle",
  mat_in_stock: "Stokta",
  mat_remove: "Kaldır",
  mat_fav: "Favori",
  mat_photo: "Kendi fotoğrafım",
  mat_photo_rm: "Fotoğrafı kaldır",
  mat_empty_stock: "Henüz stok yok. Veritabanından renk ekleyin.",
  mat_cmp_pick: "Karşılaştırmak için iki malzeme seçin.",
  mat_cmp_a: "Malzeme A",
  mat_cmp_b: "Malzeme B",
  mat_cmp_set_a: "A olarak",
  mat_cmp_set_b: "B olarak",
  mat_code: "Bambu no.",
  mat_best_note: "Yeşil = daha iyi değer. Boş = veri sayfasında doğrulanmadı.",
  mat_src_note: "Çevrimdışı veritabanı: özellikler Bambu Lab veri sayfaları (tipik değerler), renkler SpoolmanDB (MIT), kodlar Bambu-Lab-RFID-Library. Önizleme üretilmiş çizimdir.",
  mat_p_colors: "Renkler",
  mat_p_tm: "Erime sıc. (DSC)",
  mat_p_tg: "Camsı geçiş (Tg)",
  mat_p_vicat: "Vicat yumuşama",
  mat_p_hdt: "Isıl sapma (HDT)",
  mat_p_dens: "Yoğunluk",
  mat_p_ts: "Çekme dayanımı (XY)",
  mat_p_el: "Kopma uzaması (XY)",
  mat_p_em: "Eğilme modülü (XY)",
  mat_p_fs: "Eğilme dayanımı (XY)",
  mat_p_imp: "Darbe dayanımı (XY)",
  mat_p_noz: "Nozul sıc.",
  mat_p_bed: "Yatak sıc.",
  mat_p_dry: "Kurutma",
  mat_p_hard: "Sertleştirilmiş nozul",
  mat_p_enc: "Kapalı kabin",
  mat_p_tags: "Özellikler",
  mat_hard_0: "gerekmez",
  mat_hard_1: "gerekli",
  mat_enc_0: "hayır",
  mat_enc_1: "isteğe bağlı",
  mat_enc_2: "gerekli",
  mat_tag_matte: "mat yüzey",
  mat_tag_silk: "ipek parlaklık",
  mat_tag_multicolor: "çok renkli / geçişli",
  mat_tag_tough: "darbeye dayanıklı",
  mat_tag_metal: "metalik partikül",
  mat_tag_sparkle: "parıltı / cam partikül",
  mat_tag_marble: "mermer görünüm (taş tozu)",
  mat_tag_foaming: "baskıda köpürür (hafif)",
  mat_tag_wood: "ahşap partikül",
  mat_tag_glow: "karanlıkta parlar",
  mat_tag_translucent: "yarı saydam",
  mat_tag_cf: "karbon elyaf (CF)",
  mat_tag_gf: "cam elyaf (GF)",
  mat_tag_abrasive: "aşındırıcı (nozul aşınması)",
  mat_tag_solvent: "aseton ile düzeltilebilir",
  mat_tag_uv: "UV / hava dayanımlı",
  mat_tag_hightemp: "ısıya dayanıklı",
  mat_tag_flame: "alev geciktirici (UL94 V-0)",
  mat_tag_flex: "esnek (TPU)",
  mat_tag_hygro: "çok nem çeker",
  mat_tag_soluble: "suda çözünür",
  mat_tag_support: "destek malzemesi",
  ams2_empty: "Bos",
  ams2_section_material: "Malzeme",
  ams2_section_options: "Bu baski icin secenekler",
  ams2_opt_timelapse: "Zaman atlamali",
  ams2_opt_timelapse_hint: "Baskinin videosunu kaydet",
  ams2_opt_bed: "Tabla seviyeleme",
  ams2_opt_bed_hint: "Baskidan once otomatik",
  ams2_opt_flow: "Akis kalibrasyonu",
  ams2_opt_flow_hint: "Baskidan once kalibre et",
  ams2_opt_nozzle: "Nozul ofset kalibrasyonu",
  ams2_opt_nozzle_hint: "Atlamak icin isareti kaldirin",
  ams2_suggestion: "Onerilen",
  ams2_external: "Harici",
  ams2_external_sub: "AMS disindaki makara",
  ams2_no_match: "AMS'de eslesen renk bulunamadi - bir yuva secin veya Harici birakin.",
  ams2_no_filaments: "Dosyadan filament bilgisi okunamadi - baski AMS atamasi olmadan (harici makara) baslatilabilir.",
  ams2_no_trays: "Yazicidan guncel AMS yuva verisi yok - baski otomatik atama olmadan baslatilabilir.",
  modal_edit_printer_title: "Yazicayi duzenle",
  hint_keep_secret: "Bos birak = degismez",
  printer_saved: "Yazici kaydedildi.",
  gq_title: "Genel kuyruk",
  gq_hint: "Tum yazicilar TEK bir kuyruk paylasir: her is oraya gider ve siradaki bos yazici onu alabilir. Yalnizca tum yazicilar ayni aileye aitse mumkundur (ayni tur, Bambu Lab icin ayni yazici ailesi).",
  gq_label: "Genel kuyrugu etkinlestir",
  gq_reason_too_few: "Mumkun degil: en az 2 yazici gerekir.",
  gq_reason_mixed_type: "Mumkun degil: yazicilar farkli turlerde.",
  gq_reason_unsupported_type: "Mumkun degil: bu tur yazicilar kuyrugu desteklemiyor.",
  gq_reason_mixed_family: "Mumkun degil: yazicilarin tumu ayni aileye ait degil.",
  gq_enabled_toast: "Genel kuyruk etkinlestirildi - mevcut isler birlestirildi.",
  gq_disabled_toast: "Genel kuyruk devre disi - isler ilk yazicinin kuyrugunda.",
  log_title: "Gunluk",
  log_hint: "Panelin konsol ciktisi (son satirlar, otomatik yenilenir). Sorun gidermede, ornegin baski baslatirken yararlidir.",
  log_copy: "Kopyala",
  log_clear: "Temizle",
  log_autoscroll: "Otomatik kaydir",
  log_copied: "Gunluk kopyalandi.",
  log_copy_select: "Gunluk secildi - Ctrl+C ile kopyalayin.",
  upd_section_title: "Program guncellemesi",
  upd_section_hint: "GitHub deposunda daha yeni surumu kontrol eder ve kurar. Panel kisaca yeniden baslar (kaynak kod ve EXE).",
  upd_available: "Yeni surum {latest} mevcut (kurulu: {cur}).",
  upd_release_pending: "{v} surumu mevcut ancak EXE surumu henuz derlenmedi (GitHub Actions) - lutfen sonra tekrar deneyin.",
  upd_platform: "{v} surumu mevcut ancak bu platform icin paket yok.",
  upd_title: "Yeni surumu kontrol et ve GitHub'dan kur",
  upd_check_failed: "Guncelleme kontrolu basarisiz:",
  upd_up_to_date: "Zaten guncel (v{v}).",
  upd_confirm: "Yeni surum {latest} mevcut (kurulu: {cur}). GitHub'dan simdi kurulsun mu? Panel kisaca yeniden baslayacak.",
  upd_installing: "Guncelleme kuruluyor ...",
  upd_failed: "Guncelleme basarisiz:",
  upd_restarting: "v{v} surumune guncellendi - yeniden baslatiliyor ...",
  upd_manual_restart: "Panel yanit vermiyor - lutfen elle yeniden baslatip sayfayi yenileyin.",
  btn_back_to_operation: "Calismaya geri don",
  btn_save: "Kaydet",
  settings_language_title: "Dil",
  settings_language_hint: "Panelin arayuz dili - tum etiketlere, dugmelere ve ipucu metinlerine hemen uygulanir. Sunucudan gelen hata mesajlari bu ayardan bagimsiz olarak Almanca kalir.",
  settings_printers_title: "Yazicilari yonet",
  settings_printers_hint: "Ekle, kaldir, bir odaya ata ve goruntuleme sirasini degistir. Kamera gorunumu ve tum yazdirma islevleri calisma modunda kalir.",
  btn_add_printer: "+ Yazici ekle",
  settings_farmbot_hint: "Secilen uretici/aile ile eslesen, su anda bos olan bir yaziciya otomatik olarak atanan bagimsiz yazdirma gorevi kuyrugu/kuyruklari - her yazicinin kendi kuyrugundan bagimsizdir. Etkinlestirildiginde, calisma modunda yazicilarin ustunde her FarmBot icin ayri bir kart gorunur.",
  btn_add_farmbot: "+ FarmBot ekle",
  settings_groups_title: "Odalar / gruplar",
  settings_groups_hint: "Yazicilar calisma modunda odaya gore gruplanarak gosterilebilir. Bir odanin silinmesi HICBIR yaziciyi silmez - bu yazicilar daha sonra \"Oda yok\" altinda gorunur.",
  placeholder_new_group_name: "Yeni odanin adi (orn. atolye)",
  btn_add_group: "+ Oda olustur",
  settings_cameras_title: "Harici RTSP kameralar",
  settings_cameras_hint: "Yazicilara ait kameralara ek olarak, istenilen sayida baska RTSP(S) kamera eklenebilir (orn. oda genel gorunumu) - bunlar daha sonra calisma modunda, atanan odada (veya \"Oda yok\" altinda) kendi karti olarak gorunur. Gerekirse kendi oturum bilgileriyle (kullanici adi/sifre). X1/P1/P2/H2/X2 serisinin RTSPS kamerasi gibi FFmpeg gerektirir (bkz. README/LINUX-INSTALL.md).",
  btn_add_camera: "+ Kamera ekle",
  settings_mqtt_title: "MQTT cihazlari (sensorler/anahtarlar)",
  settings_mqtt_hint: "Yazicilardan bagimsiz, ozgurce tanimlanabilen sensorler (bir degerin gosterimi, gecmis grafigiyle) ve anahtarlar (sabit acma/kapama mesajlari gonderir) icin ikinci bir MQTT broker'i - yaziciya bagli veya bagimsiz olarak (olusturulurken \"Yazici yok\" secenegine bakin).",
  field_broker_settings: "Broker ayarlari",
  label_enabled: "Etkin",
  label_broker_address: "Broker adresi",
  label_port: "Port",
  label_username_optional: "Kullanici adi (istege bagli)",
  label_password_optional_unchanged: "Sifre (istege bagli, bos birakilirsa degismez)",
  label_use_tls: "TLS kullan",
  btn_save_broker_settings: "Broker ayarlarini kaydet",
  field_sensors_switches: "Sensorler ve anahtarlar",
  settings_history_title: "Yazdirma gecmisi",
  label_history_max_jobs: "Yazici basina saklanan maksimum yazdirma gorevi sayisi (bos = sinirsiz)",
  hint_history_save: "Yukarida \"← Calismaya geri don\" yanindaki \"Kaydet\" dugmesiyle kaydedilir (bkz. orada) - yalnizca bu alan icin gecerlidir.",
  modal_camera_add_title: "Kamera ekle",
  label_name: "Ad",
  label_rtsp_url: "RTSP(S) URL",
  hint_camera_credentials: "URL'nin kendisinde kimlik bilgisi olmadan - asagidaki iki alan otomatik olarak (ozel karakterler dahil) eklenir.",
  label_password_optional: "Sifre (istege bagli)",
  label_room_optional: "Oda (istege bagli)",
  option_no_room: "Oda yok",
  btn_cancel: "Vazgec",
  modal_add_printer_title: "Yeni yazici ekle",
  label_printer_type: "Yazici turu",
  type_formlabs: "Formlabs (yazici)",
  type_creality_other: "Creality (diger Klipper yazici)",
  label_device_ip: "Cihazin IP adresi",
  label_access_code: "Erisim kodu (LAN modu, yazici ekrani → ayarlar)",
  label_serial: "Seri numarasi",
  label_printer_family: "Yazici ailesi",
  hint_bambu_family: "Ilk dosya yukleme denemesinde hangi baglanti ayarinin kullanilacagini belirler (X1 ve A1 serisi farkli, kismen zit ayarlar gerektirir). Yanlis secim yapilirsa, ikinci denemede diger ayar otomatik olarak denenir - yazdirma her halde calisir, dogru secim sadece bir basarisiz denemeyi onler. H2, P1, P2 ve X2 serisi icin henuz kendi verisi yoktur - su an icin X1 serisiyle ayni ayari kullanirlar.",
  hint_formlabs: "Yerel olarak calisan \"PreFormServer\" (Formlabs Local API, PreForm kurulumunun bir parcasi) gerektirir - bkz. README.",
  label_api_key: "API anahtari",
  label_use_https: "HTTPS kullan",
  label_webcam_url_optional: "Webcam URL'si (istege bagli)",
  hint_creality_moonraker: "Yazicida Moonraker gerektirir (fabrika K1/K1C/K1 Max/K1 SE cihazlari once SSH ile \"root\" edilmelidir) - bkz. README.",
  label_api_key_optional_see_readme: "API anahtari (genellikle gerekli degildir, bkz. README)",
  label_moonraker_port: "Moonraker portu",
  hint_ultimaker_api: "Resmi, kimlik dogrulamasi gerektirmeyen yerel Ultimaker API'sini kullanir - oturum acma/API anahtari gerekmez, bkz. README.",
  label_port_optional: "Port (istege bagli)",
  btn_add: "Ekle",
  modal_ams_title: "AMS atamasini kontrol et",
  label_timelapse: "Bu baski icin hizlandirilmis kayit yap",
  label_bed_leveling: "Bu baski icin otomatik tabla seviyelemesi",
  label_flow_cali: "Bu baski icin akis kalibrasyonu",
  btn_start_print: "Yazdirmayi baslat",
  modal_history_title: "Yazdirma gecmisi",
  btn_close: "Kapat",
  sort_newest_first: "Siralama: once en yeni",
  modal_queue_title: "Kuyruk",
  btn_bed_empty_send_next: "Tabla bos - sonrakini gonder",
  dz_drop_to_queue: "Kuyruga eklemek icin dosyayi buraya birakin",
  dz_or: "veya",
  dz_choose_file: "Dosya sec",
  modal_assign_title: "Gorevi ata",
  label_target_printer: "Hedef yazici",
  btn_assign: "Ata",
  btn_start_next_print: "Sonraki yazdirmayi baslat",
  hint_farmbot_manual_reorder: "Sira ▲/▼ ile elle degistirilebilir - bir sonraki yuklenen dosyada otomatik olarak yeniden siralanir.",
  dz_drop_to_farmbot_queue: "Bu FarmBot'un kuyruguna eklemek icin dosyayi buraya birakin",
  modal_farmbot_bed_title: "Yazdirma tablasini bosalt",
  btn_other_printer: "Diger yazici",
  btn_bed_free: "Tabla bos",
  label_name_suffix_optional: "Ad eki (istege bagli)",
  label_manufacturer: "Uretici",
  hint_farmbot_ultimaker: "Yalnizca panel ile zaten eslestirilmis Ultimaker yazicilar dikkate alinir (bkz. \"Yazicilari yonet\").",
  label_workday_from: "Calisma gunu baslangici",
  label_workday_to: "Calisma gunu bitisi",
  label_max_queue_days: "Kuyrukta maksimum bekleme suresi (gun)",
  hint_max_queue_days: "Bu bekleme suresine ulasan gorevler, siranin bir sonraki otomatik yeniden hesaplanmasinda yazdirma suresinden bagimsiz olarak oncelikli islenir.",
  temp_nozzle: "Nozul",
  temp_bed: "Tabla",
  temp_chamber: "Hazne",
  tooltip_show_camera: "Kamerayi goster",
  tooltip_history: "Yazdirma gecmisi",
  ams_filament_title: "AMS / Filament",
  empty_no_printers: "Henuz yazici eklenmedi.",
  btn_add_printer_empty: "+ Yazici ekle",
  dz_hint_developer_mode: "Yazicida Gelistirici Modu / LAN modu gerektirir",
  dz_hint_cura_export: "Cura'dan disa aktarildi, orn. \"Dosyaya kaydet\" ile",
  camera_type_badge: "Kamera",
  switch_type_badge: "Anahtar",
  sensor_type_badge: "Sensor",
  btn_on: "Acik",
  btn_off: "Kapali",
  hint_octoprint_no_chamber: "OctoPrint hazne sicakligi saglamaz / AMS esdegeri yoktur.",
  hint_creality_chamber: "Moonraker uzerinden baglanmistir. Hazne sicakligi yalnizca Klipper kurulumunda ilgili bir sensor yapilandirilmissa gorunur.",
  hint_ultimaker_no_chamber: "Ultimaker masaustu yazicilarin hazne sicaklik sensoru yoktur.",
  title_progress_thumb: "Guncel/son yazdirma gorevinin onizlemesi",
  farmbot_sub_ultimaker: "Ultimaker",
  farmbot_sub_bambu: "Bambu Lab &middot; {family}",
  farmbot_sub_suffix: " &middot; Calisma gunu {start}&ndash;{end} &middot; maks. {days} gun bekleme",
  farmbot_fits_text: "{total} gorevden {fits} tanesi teorik olarak bugun hala baslatilabilir (bunlardan sonuncusu mesai disinda gozetimsiz yazdirmaya devam edebilir).",
  farmbot_queue_empty: "Kuyruk bos.",
  farmbot_queue_waiting_badge: "{count} bekliyor",
  btn_farmbot_queue: "Kuyruk",
  farmbot_dz_gcode: "Dilimlenmis .gcode dosyasini buraya birakin",
  farmbot_dz_gcode3mf: "Dilimlenmis .gcode.3mf dosyasini buraya birakin",
  btn_farmbot_start_next: "Sonraki yazdirmayi baslat",
  btn_edit: "Duzenle",
  btn_delete: "Sil",
  btn_show: "Goster",
  btn_remove: "Kaldir",
  btn_enable: "Etkinlestir",
  btn_disable: "Devre disi birak",
  empty_no_farmbots: "Henuz FarmBot olusturulmadi.",
  farmbot_disabled_hint: "(devre disi)",
  farmbot_manage_sub_suffix: " &middot; Calisma gunu {start}&ndash;{end} &middot; maks. {days} gun",
  sort_alpha: "Siralama: A-Z",
  history_empty: "Henuz panel uzerinden gonderilmis bir yazdirma gorevi yok.",
  farmbot_queue_modal_title_suffix: " - Kuyruk",
  farmbot_default_name: "FarmBot",
  loading_generic: "Yukleniyor ...",
  field_current_file: "Guncel dosya",
  btn_abort_print: "Iptal",
  confirm_abort_print: "Devam eden yazdirma gercekten iptal edilsin mi? Bu islem geri alinamaz.",
  toast_abort_sent: "Iptal talebi gonderildi.",
  toast_abort_failed: "Iptal basarisiz oldu.",
  toast_abort_network_error: "Iptal sirasinda ag hatasi olustu."
}
};

// native-script Namen fuer den Sprachwaehler (auch fuer das Erststart-
// Fenster, siehe showFirstRunLanguagePicker() - dort DARF nicht uebersetzt
// werden, da die Zielsprache beim ersten Aufruf noch unbekannt ist).
const LANGUAGE_NAMES = {
  de: "Deutsch",
  en: "English",
  fr: "Francais",
  es: "Espanol",
  zh: "中文",
  ja: "日本語",
  tr: "Turkce"
};

function t(key, vars){
  let entry = (I18N[currentLang] && I18N[currentLang][key]);
  if(entry === undefined) entry = (I18N.de && I18N.de[key]);
  if(entry === undefined) return key;
  if(vars){
    for(const k in vars){
      entry = entry.split('{' + k + '}').join(vars[k]);
    }
  }
  return entry;
}

// Wendet die aktuelle Sprache auf alle statisch im HTML vorhandenen,
// mit data-i18n(-placeholder|-title) markierten Elemente an. Dynamisch
// per JS erzeugte Inhalte (Kacheln, Modals mit generierten Listen) nutzen
// stattdessen direkt t() im jeweiligen Template-String und muessen daher
// nicht hier erfasst werden - sie werden beim naechsten Neuaufbau (z. B.
// naechster refresh()-Zyklus) automatisch in der neuen Sprache gezeichnet.
function applyTranslations(){
  document.documentElement.setAttribute('lang', currentLang);
  document.querySelectorAll('[data-i18n]').forEach(el => {
    el.textContent = t(el.getAttribute('data-i18n'));
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    el.setAttribute('placeholder', t(el.getAttribute('data-i18n-placeholder')));
  });
  document.querySelectorAll('[data-i18n-title]').forEach(el => {
    el.setAttribute('title', t(el.getAttribute('data-i18n-title')));
  });
}

async function changeLanguage(lang, skipSave){
  if(!I18N[lang]) return;
  currentLang = lang;
  applyTranslations();
  // v2.8.0: alle bereits gezeichneten dynamischen Bereiche neu aufbauen,
  // damit die per t() erzeugten Texte sofort in der neuen Sprache
  // erscheinen, statt erst beim naechsten periodischen refresh().
  try{ refresh(); }catch(e){}
  try{ if(typeof refreshPrinterManageList === 'function' && lastPrinterList) refreshPrinterManageList(lastPrinterList, lastGroupList); }catch(e){}
  try{ if(typeof refreshGroupsManageList === 'function' && lastGroupList) refreshGroupsManageList(lastGroupList); }catch(e){}
  try{ if(typeof refreshCamerasManageList === 'function' && lastCamsList) refreshCamerasManageList(lastCamsList); }catch(e){}
  try{ if(typeof refreshFarmbotManageList === 'function' && lastFarmbotList) refreshFarmbotManageList(lastFarmbotList); }catch(e){}
  if(!skipSave){
    try{
      await fetch('/api/settings', {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({language: lang})
      });
    }catch(e){}
  }
}

function populateLanguageSelect(){
  const sel = document.getElementById('languageSelect');
  if(!sel) return;
  sel.innerHTML = Object.keys(LANGUAGE_NAMES).map(code =>
    `<option value="${code}" ${code === currentLang ? 'selected' : ''}>${LANGUAGE_NAMES[code]}</option>`
  ).join('');
}

// v2.8.0: Erststart-Sprachauswahl - erscheint als allererstes, bevor
// irgendetwas anderes auf der Seite geladen wird, wenn beim Programmstart
// noch keine config.json existierte (siehe CONFIG_WAS_FRESH/first_run im
// Python-Teil). Nutzt bewusst NUR die nativen Sprachnamen (LANGUAGE_NAMES)
// statt uebersetzter Button-Texte, da die Zielsprache hier per Definition
// noch nicht feststeht.
function showFirstRunLanguagePicker(){
  const overlay = document.createElement('div');
  overlay.id = 'firstRunLangOverlay';
  overlay.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:9999;display:flex;align-items:center;justify-content:center;';
  const box = document.createElement('div');
  box.style.cssText = 'background:var(--bg-card,#1e1e24);color:var(--text,#eee);border-radius:12px;padding:28px 32px;max-width:360px;text-align:center;box-shadow:0 10px 40px rgba(0,0,0,0.5);';
  box.innerHTML = '<div style="font-size:15px;margin-bottom:16px;">Sprache / Language / Langue / Idioma / 语言 / 言語 / Dil</div>';
  const list = document.createElement('div');
  list.style.cssText = 'display:flex;flex-direction:column;gap:8px;';
  Object.keys(LANGUAGE_NAMES).forEach(code => {
    const btn = document.createElement('button');
    btn.className = 'btn';
    btn.style.width = '100%';
    btn.textContent = LANGUAGE_NAMES[code];
    btn.onclick = async () => {
      overlay.remove();
      await changeLanguage(code);
    };
    list.appendChild(btn);
  });
  box.appendChild(list);
  overlay.appendChild(box);
  document.body.appendChild(overlay);
}

const CAM_ICON = `<svg viewBox="0 0 24 24"><path d="M4 7h3l1.5-2h7L17 7h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2zm8 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8z"/></svg>`;
const HIST_ICON = `<svg viewBox="0 0 24 24"><path d="M13 3a9 9 0 1 0 8.94 10h-2.02A7 7 0 1 1 13 5v4l5-4-5-4z"/><path d="M12 8v5l4 2-.75 1.3L11 14V8z"/></svg>`;
const FILE_ICON = `<svg viewBox="0 0 24 24"><path d="M6 2h9l5 5v15H6zm8 1.5V8h4.5z"/></svg>`;
// MK6 v1.2.0: Warteschlangen-Symbol (Listen-Icon) fuer die Kachel.
const QUEUE_ICON = `<svg viewBox="0 0 24 24"><path d="M3 5h18v2H3zm0 6h18v2H3zm0 6h12v2H3z"/></svg>`;

// v2.2.14: formatiert die vom Backend gelieferten Rohsekunden
// ("duration_sec", siehe _extract_print_duration_seconds() in app.py)
// als kurze "Xh Ymin"-Anzeige fuer Verlaufs-/Warteschlangeneintraege.
// Liefert eine leere Zeichenkette, wenn keine Dauer bekannt ist (aeltere
// Eintraege ohne "duration_sec", oder wenn sich aus der Datei keine
// Schaetzung extrahieren liess) - der Aufrufer zeigt dann einfach keinen
// Zeit-Hinweis an, statt "unbekannt" o. ae. anzuzeigen.
function formatDuration(sec){
  if(sec === undefined || sec === null || isNaN(sec)) return '';
  const totalMin = Math.max(0, Math.round(sec / 60));
  const h = Math.floor(totalMin / 60);
  const m = totalMin % 60;
  return h > 0 ? `${h}h ${m}min` : `${m}min`;
}

// MK6 v1.2.0: nur fuer Bambu/Ultimaker relevant (nur diese unterstuetzen
// Druckauftraege per Dashboard-Upload, siehe PrintQueueStore-Kommentar) -
// die anderen Kartentypen bekommen bewusst KEIN Warteschlangen-Symbol.
function renderQueueIcon(p){
  const badge = p.queue_count ? `<span class="queue-badge">${p.queue_count}</span>` : '';
  return `<div class="queue-icon" title="Warteschlange" onclick="openQueueModal('${p.id}')">${QUEUE_ICON}${badge}</div>`;
}

const FL_LABELS = {
  formlabs:      { badge: 'Formlabs Drucker', file: 'Aktueller Druckauftrag', showMaterial: true  },
  formlabs_wash: { badge: 'Formlabs Wash L',  file: 'Aktueller Waschzyklus',  showMaterial: false },
  formlabs_cure: { badge: 'Formlabs Cure L',  file: 'Aktueller Haertezyklus', showMaterial: false }
};

const CREALITY_TYPES = ['creality_k1', 'creality_k1c', 'creality_k1max', 'creality_k1se', 'creality_other'];
const CREALITY_LABELS = {
  creality_k1:    'Creality K1',
  creality_k1c:   'Creality K1C',
  creality_k1max: 'Creality K1 Max',
  creality_k1se:  'Creality K1 SE',
  creality_other: 'Creality (Klipper)'
};

// v2.9.0: Druckertypen, fuer die das Dashboard einen laufenden Druck
// abbrechen kann (siehe DashboardApp.abort_print() im Python-Teil fuer
// die Begruendung, warum Formlabs bewusst aussen vor bleibt).
const ABORT_SUPPORTED_TYPES = ['bambu', 'octoprint', 'ultimaker', ...CREALITY_TYPES];

// Abbrechen-Knopf: nur fuer unterstuetzte Druckertypen UND nur, wenn
// aktuell wirklich etwas laeuft/pausiert ist (siehe stateClass()) -
// sonst wuerde ein Klick nur eine fuer den Nutzer verwirrende
// Fehlermeldung des Druckers ("kein Druckauftrag aktiv") ausloesen.
function abortButtonHtml(p){
  if(!ABORT_SUPPORTED_TYPES.includes(p.type)) return '';
  if(!['running', 'paused'].includes(stateClass(p.gcode_state))) return '';
  return `<button class="btn-mini btn-delete" onclick="abortPrint('${p.id}')">${t('btn_abort_print')}</button>`;
}

async function abortPrint(printerId){
  if(!confirm(t('confirm_abort_print'))) return;
  try{
    const res = await fetch('/api/printers/' + printerId + '/print/abort', { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if(!res.ok){
      showToast(data.error || t('toast_abort_failed'), 'err');
      return;
    }
    showToast(t('toast_abort_sent'), 'ok');
    refresh();
  }catch(e){
    showToast(t('toast_abort_network_error'), 'err');
  }
}

function toggleTypeFields(){
  const type = document.getElementById('f_type').value;
  document.getElementById('bambuFields').style.display = (type === 'bambu') ? 'block' : 'none';
  document.getElementById('octoprintFields').style.display = (type === 'octoprint') ? 'block' : 'none';
  document.getElementById('crealityFields').style.display = CREALITY_TYPES.includes(type) ? 'block' : 'none';
  document.getElementById('ultimakerFields').style.display = (type === 'ultimaker') ? 'block' : 'none';
  document.getElementById('formlabsHint').style.display =
    (type === 'formlabs' || type === 'formlabs_wash' || type === 'formlabs_cure') ? 'block' : 'none';
}

let editPrinterId = null;   // v2.16.0: gesetzt = Modal bearbeitet einen bestehenden Drucker
function setAddModalMode(editing){
  document.getElementById('addModalTitle').textContent = t(editing ? 'modal_edit_printer_title' : 'modal_add_printer_title');
  document.getElementById('addSubmitBtn').textContent = t(editing ? 'btn_save' : 'btn_add');
  document.getElementById('f_type').disabled = !!editing;   // Typ ist nach dem Anlegen nicht aenderbar
  const keep = editing ? t('hint_keep_secret') : '';
  ['f_code','f_apikey','f_creality_apikey'].forEach(id => { document.getElementById(id).placeholder = keep; });
}
async function openEditModal(id){
  let d;
  try{
    const res = await fetch('/api/printers/' + id + '/config');
    d = await res.json();
    if(!res.ok){ showToast(d.error || t('upd_check_failed'), 'err'); return; }
  } catch(e){ showToast(String(e), 'err'); return; }
  openAddModal();
  editPrinterId = id;
  setAddModalMode(true);
  document.getElementById('f_type').value = d.type;
  toggleTypeFields();
  document.getElementById('f_name').value = d.name || '';
  document.getElementById('f_ip').value = d.ip || '';
  if(d.type === 'bambu'){
    document.getElementById('f_serial').value = d.serial || '';
    document.getElementById('f_bambu_family').value = d.bambu_family || 'x1';
  } else if(d.type === 'octoprint'){
    document.getElementById('f_port').value = d.port || '';
    document.getElementById('f_https').checked = !!d.https;
    document.getElementById('f_webcam').value = d.webcam_url || '';
  } else if(CREALITY_TYPES.includes(d.type)){
    document.getElementById('f_creality_port').value = d.port || '';
    document.getElementById('f_creality_webcam').value = d.webcam_url || '';
  } else if(d.type === 'ultimaker'){
    document.getElementById('f_ultimaker_port').value = d.port || '';
    document.getElementById('f_ultimaker_webcam').value = d.webcam_url || '';
  }
}
function openAddModal(){
  editPrinterId = null;
  setAddModalMode(false);
  document.getElementById('addError').style.display='none';
  ['f_name','f_ip','f_code','f_serial','f_apikey','f_port','f_webcam',
   'f_creality_apikey','f_creality_port','f_creality_webcam',
   'f_ultimaker_port','f_ultimaker_webcam'].forEach(id => document.getElementById(id).value='');
  document.getElementById('f_https').checked = false;
  document.getElementById('f_bambu_family').value = 'x1';
  document.getElementById('f_type').value = 'bambu';
  toggleTypeFields();
  document.getElementById('addModal').classList.add('show');
}
function closeAddModal(){ document.getElementById('addModal').classList.remove('show'); }

async function submitAdd(){
  const type = document.getElementById('f_type').value;
  const body = {
    type: type,
    name: document.getElementById('f_name').value.trim(),
    ip: document.getElementById('f_ip').value.trim(),
  };
  if(type === 'bambu'){
    body.access_code = document.getElementById('f_code').value.trim();
    body.serial = document.getElementById('f_serial').value.trim();
    body.bambu_family = document.getElementById('f_bambu_family').value;
  } else if(type === 'octoprint'){
    body.api_key = document.getElementById('f_apikey').value.trim();
    body.port = document.getElementById('f_port').value.trim() || 80;
    body.https = document.getElementById('f_https').checked;
    body.webcam_url = document.getElementById('f_webcam').value.trim();
  } else if(CREALITY_TYPES.includes(type)){
    body.api_key = document.getElementById('f_creality_apikey').value.trim();
    body.port = document.getElementById('f_creality_port').value.trim() || 7125;
    body.webcam_url = document.getElementById('f_creality_webcam').value.trim();
  } else if(type === 'ultimaker'){
    body.port = document.getElementById('f_ultimaker_port').value.trim() || 80;
    body.webcam_url = document.getElementById('f_ultimaker_webcam').value.trim();
  }

  const res = await fetch(editPrinterId ? '/api/printers/' + editPrinterId : '/api/printers', {
    method: editPrinterId ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
  });
  const data = await res.json();
  if(!res.ok){
    const err = document.getElementById('addError');
    err.textContent = data.error || 'Fehler beim Hinzufuegen.';
    err.style.display='block';
    return;
  }
  if(editPrinterId) showToast(t('printer_saved'), 'ok');
  closeAddModal();
  // v2.3.0: die "+ Drucker hinzufuegen"-Schaltflaeche ist jetzt nur noch
  // im Einstellungen-Modus erreichbar - dort muss die Verwaltungsliste
  // selbst aktualisiert werden, refresh() allein wuerde nur die (dort
  // ausgeblendete) Bedienansicht aktualisieren.
  if(settingsMode) refreshSettingsPanel();
  else refresh();
}

// ----------------------------------------------------------------------
// v2.2.15: MQTT-Sensoren & Schalter komplett ueber die Web-Oberflaeche
// verwalten (Broker-Einstellungen + je Drucker Sensor-/Schalter-
// Eintraege) - vorher nur per manueller config.json-Bearbeitung
// moeglich. mqttEditState haelt fest, ob das Formular gerade einen
// bestehenden Eintrag bearbeitet (dann PUT statt POST beim Absenden).
// ----------------------------------------------------------------------
let mqttEditState = null; // { printerId, extraId } oder null (= "neu anlegen")

function toggleMqttKindFields(){
  const kind = document.getElementById('mq_kind').value;
  document.getElementById('mqttSensorFields').style.display = (kind === 'sensor') ? 'block' : 'none';
  document.getElementById('mqttSwitchFields').style.display = (kind === 'switch') ? 'block' : 'none';
}

function populateMqttPrinterSelect(selectedId){
  const sel = document.getElementById('mq_printer');
  // v2.5.0: zusaetzliche Option fuer einen Sensor/Schalter OHNE
  // Druckerzuordnung (leerer Wert) - behebt den Fehler, dass sich ohne
  // mindestens einen bestehenden Drucker ueberhaupt kein Sensor/Schalter
  // anlegen liess (siehe submitMqttExtra()).
  sel.innerHTML = '<option value="">Kein Drucker (eigenstaendig)</option>' +
    lastPrinterList.map(p => `<option value="${p.id}">${p.name}</option>`).join('');
  sel.value = selectedId || '';
}

async function renderMqttExtrasList(){
  const list = document.getElementById('mqttExtrasList');
  const rows = [];
  lastPrinterList.forEach(p => {
    (p.extras || []).forEach(e => {
      const displayLabel = { generic: 'Sensoren-Bereich', temperature: 'Temperaturen-Bereich', humidity: 'Feuchte-Bereich' }[e.display] || 'Sensoren-Bereich';
      const sub = (e.kind === 'switch')
        ? `Schalter &middot; Befehls-Topic: ${e.command_topic}`
        : `Sensor &middot; Topic: ${e.topic}${e.unit ? ' &middot; Einheit: ' + e.unit : ''} &middot; Anzeige: ${displayLabel}`;
      rows.push(`<div class="mqtt-extra-row">
        <div class="mqtt-extra-info">
          <div><b>${e.label}</b> (${p.name})</div>
          <div class="mqtt-extra-sub">${sub}</div>
        </div>
        <div>
          <button class="btn-mini" onclick="startEditMqttExtra('${p.id}','${e.id}')">${t('btn_edit')}</button>
          <button class="btn-mini btn-delete" onclick="deleteMqttExtra('${p.id}','${e.id}')">${t('btn_delete')}</button>
        </div>
      </div>`);
    });
  });
  // v2.5.0: eigenstaendige (druckerunabhaengige) Eintraege - frisch vom
  // Server geladen (nicht aus lastStandaloneExtrasList, damit die Liste
  // auch direkt nach dem Anlegen/Bearbeiten/Loeschen sofort aktuell ist,
  // ohne auf den naechsten regulaeren refresh()-Zyklus zu warten).
  try{
    const res = await fetch('/api/standalone_extras');
    lastStandaloneExtrasList = await res.json();
  } catch(e){ /* Liste bleibt auf dem letzten bekannten Stand */ }
  lastStandaloneExtrasList.forEach(e => {
    const displayLabel = { generic: 'Sensoren-Bereich', temperature: 'Temperaturen-Bereich', humidity: 'Feuchte-Bereich' }[e.display] || 'Sensoren-Bereich';
    const sub = (e.kind === 'switch')
      ? `Schalter &middot; Befehls-Topic: ${e.command_topic}`
      : `Sensor &middot; Topic: ${e.topic}${e.unit ? ' &middot; Einheit: ' + e.unit : ''} &middot; Anzeige: ${displayLabel}`;
    // v2.5.0: eigenstaendige Eintraege koennen, analog zu Druckern und
    // externen Kameras, einem Raum zugewiesen werden, damit sie sich im
    // Bedien-Modus sinnvoll einsortieren - ueber ein Dropdown direkt in
    // dieser Zeile (lastGroupList ist bereits ueber refreshSettingsPanel()
    // befuellt, bevor dieser Dialog aus dem Einstellungen-Modus heraus
    // geoeffnet werden kann).
    const groupOptions = '<option value="">Ohne Raum</option>' + lastGroupList.map(g =>
      `<option value="${g.id}" ${e.group_id === g.id ? 'selected' : ''}>${g.name}</option>`).join('');
    rows.push(`<div class="mqtt-extra-row">
      <div class="mqtt-extra-info">
        <div><b>${e.label}</b> (kein Drucker)</div>
        <div class="mqtt-extra-sub">${sub}</div>
      </div>
      <div>
        <select onchange="assignStandaloneExtraGroup('${e.id}', this.value)">${groupOptions}</select>
        <button class="btn-mini" onclick="startEditMqttExtra('','${e.id}')">${t('btn_edit')}</button>
        <button class="btn-mini btn-delete" onclick="deleteMqttExtra('','${e.id}')">${t('btn_delete')}</button>
      </div>
    </div>`);
  });
  list.innerHTML = rows.length ? rows.join('') : 'Noch keine Sensoren/Schalter angelegt.';
}

async function refreshMqttDiscovered(){
  const list = document.getElementById('mqttDiscoveredList');
  try{
    const res = await fetch('/api/extras_mqtt/discovered');
    const topics = await res.json();
    if(!topics || topics.length === 0){
      list.innerHTML = 'Noch keine Nachrichten vom Broker empfangen.';
      return;
    }
    list.innerHTML = topics.map(t =>
      `<div class="mqtt-discovered-row" onclick="useDiscoveredTopic('${t.topic}')">
        <span>${t.topic}</span><span>${t.value}</span>
      </div>`
    ).join('');
  } catch(e){
    list.innerHTML = 'Themenliste konnte nicht geladen werden.';
  }
}

function useDiscoveredTopic(topic){
  // Nur beim Sensor sinnvoll (Schalter-Topics werden von diesem
  // Dashboard selbst veroeffentlicht, nicht empfangen) - schaltet bei
  // Bedarf automatisch auf "Sensor" um, damit das richtige Feld sichtbar ist.
  document.getElementById('mq_kind').value = 'sensor';
  toggleMqttKindFields();
  document.getElementById('mq_topic').value = topic;
}

// v2.5.1: laedt die Broker-Einstellungen in die jetzt INLINE im
// "MQTT-Geraete"-Abschnitt sitzenden Felder und baut die Eintragsliste
// auf - wird von refreshSettingsPanel() aufgerufen (wie
// refreshPrinterManageList()/refreshGroupsManageList()/
// refreshCamerasManageList()), nicht mehr erst beim Oeffnen eines
// eigenen Modals (das gab es vor v2.5.1 nur fuer den MQTT-Bereich, als
// einzigen Abschnitt mit abweichendem Bedienkonzept).
async function refreshMqttSettingsSection(){
  renderMqttExtrasList();
  try{
    const res = await fetch('/api/extras_mqtt');
    const cfg = await res.json();
    document.getElementById('mq_enabled').checked = !!cfg.enabled;
    document.getElementById('mq_host').value = cfg.host || '';
    document.getElementById('mq_port').value = cfg.port || 1883;
    document.getElementById('mq_user').value = cfg.username || '';
    document.getElementById('mq_pass').value = '';
    document.getElementById('mq_tls').checked = !!cfg.tls;
  } catch(e){
    // Broker-Einstellungen konnten nicht geladen werden - Formular
    // bleibt leer, Sensor-/Schalter-Verwaltung funktioniert trotzdem.
  }
}

async function saveExtrasMqttSettings(){
  const body = {
    enabled: document.getElementById('mq_enabled').checked,
    host: document.getElementById('mq_host').value.trim(),
    port: document.getElementById('mq_port').value.trim() || 1883,
    username: document.getElementById('mq_user').value.trim(),
    tls: document.getElementById('mq_tls').checked,
  };
  const pass = document.getElementById('mq_pass').value;
  if(pass !== '') body.password = pass; // leer gelassen = Passwort unveraendert (siehe Backend)

  let data;
  try{
    const res = await fetch('/api/extras_mqtt', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
    });
    data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Speichern der Broker-Einstellungen.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Speichern der Broker-Einstellungen.', 'err');
    return;
  }
  document.getElementById('mq_pass').value = '';
  document.getElementById('mqttStatusHint').textContent =
    'Gespeichert - Verbindung wird neu aufgebaut. Empfangene Topics erscheinen nach kurzer Zeit im Anlegen-Dialog.';
}

function resetMqttExtraForm(){
  document.getElementById('mq_kind').value = 'sensor';
  document.getElementById('mq_label').value = '';
  document.getElementById('mq_topic').value = '';
  document.getElementById('mq_unit').value = '';
  document.getElementById('mq_display').value = 'generic';
  document.getElementById('mq_cmd_topic').value = '';
  document.getElementById('mq_payload_on').value = '';
  document.getElementById('mq_payload_off').value = '';
  document.getElementById('mq_kind').disabled = false;
  document.getElementById('mq_printer').disabled = false;
  toggleMqttKindFields();
}

// v2.5.1: oeffnet das Modal fuer einen NEUEN Eintrag - Gegenstueck zu
// startEditMqttExtra() weiter unten (Bearbeiten). Ersetzt das bisherige
// openMqttModal(), das zusaetzlich noch die Broker-Einstellungen und die
// komplette Liste geladen hat - beides sitzt seit v2.5.1 bereits inline
// im Einstellungen-Modus (siehe refreshMqttSettingsSection()).
function openAddMqttExtraModal(){
  mqttEditState = null;
  document.getElementById('mqttError').style.display = 'none';
  document.getElementById('mqttExtraModalTitle').textContent = 'Sensor/Schalter hinzufuegen';
  document.getElementById('mqttSubmitBtn').textContent = 'Hinzufuegen';
  resetMqttExtraForm();
  populateMqttPrinterSelect();
  refreshMqttDiscovered();
  document.getElementById('mqttExtraModal').classList.add('show');
}

function closeMqttExtraModal(){
  document.getElementById('mqttExtraModal').classList.remove('show');
  mqttEditState = null;
}

function startEditMqttExtra(printerId, extraId){
  // v2.5.0: printerId === '' bedeutet "eigenstaendiger Eintrag ohne
  // Drucker" - dann wird in lastStandaloneExtrasList statt in einem
  // bestimmten Drucker nachgeschlagen (siehe renderMqttExtrasList()).
  let e;
  if(printerId){
    const p = lastPrinterList.find(x => x.id === printerId);
    e = p && (p.extras || []).find(x => x.id === extraId);
  } else {
    e = lastStandaloneExtrasList.find(x => x.id === extraId);
  }
  if(!e) return;
  mqttEditState = { printerId, extraId };
  document.getElementById('mqttError').style.display = 'none';
  resetMqttExtraForm();
  populateMqttPrinterSelect(printerId);
  document.getElementById('mq_printer').disabled = true; // Zuordnung zum Drucker aendert sich beim Bearbeiten nicht
  document.getElementById('mq_kind').value = e.kind;
  document.getElementById('mq_kind').disabled = true; // Art (Sensor/Schalter) laesst sich nachtraeglich nicht wechseln
  toggleMqttKindFields();
  document.getElementById('mq_label').value = e.label || '';
  if(e.kind === 'switch'){
    document.getElementById('mq_cmd_topic').value = e.command_topic || '';
    document.getElementById('mq_payload_on').value = e.payload_on || '';
    document.getElementById('mq_payload_off').value = e.payload_off || '';
  } else {
    document.getElementById('mq_topic').value = e.topic || '';
    document.getElementById('mq_unit').value = e.unit || '';
    document.getElementById('mq_display').value = e.display || 'generic';
  }
  document.getElementById('mqttExtraModalTitle').textContent = 'Eintrag bearbeiten';
  document.getElementById('mqttSubmitBtn').textContent = 'Aktualisieren';
  refreshMqttDiscovered();
  document.getElementById('mqttExtraModal').classList.add('show');
}

async function submitMqttExtra(){
  const kind = document.getElementById('mq_kind').value;
  const body = {
    kind: kind,
    label: document.getElementById('mq_label').value.trim(),
  };
  if(kind === 'sensor'){
    body.topic = document.getElementById('mq_topic').value.trim();
    body.unit = document.getElementById('mq_unit').value.trim();
    body.display = document.getElementById('mq_display').value;
  } else {
    body.command_topic = document.getElementById('mq_cmd_topic').value.trim();
    body.payload_on = document.getElementById('mq_payload_on').value.trim();
    body.payload_off = document.getElementById('mq_payload_off').value.trim();
  }

  const err = document.getElementById('mqttError');
  let res;
  // v2.5.0: ein leerer printerId-Wert ("Kein Drucker (eigenstaendig)")
  // fuehrt jetzt zum neuen, druckerunabhaengigen Endpunkt statt zu einer
  // wortlosen Fehlermeldung - behebt den gemeldeten Fehler, dass sich
  // ohne Drucker-Zuordnung gar kein Sensor/Schalter anlegen liess.
  if(mqttEditState){
    res = mqttEditState.printerId
      ? await fetch('/api/printers/' + mqttEditState.printerId + '/extras/' + mqttEditState.extraId, {
          method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
        })
      : await fetch('/api/standalone_extras/' + mqttEditState.extraId, {
          method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
        });
  } else {
    const printerId = document.getElementById('mq_printer').value;
    res = printerId
      ? await fetch('/api/printers/' + printerId + '/extras', {
          method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
        })
      : await fetch('/api/standalone_extras', {
          method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
        });
  }
  const data = await res.json();
  if(!res.ok){
    err.textContent = data.error || 'Fehler beim Speichern.';
    err.style.display = 'block';
    return;
  }
  err.style.display = 'none';
  closeMqttExtraModal();
  await refresh();
  renderMqttExtrasList();
}

async function deleteMqttExtra(printerId, extraId){
  if(!confirm('Diesen Eintrag wirklich loeschen?')) return;
  if(printerId){
    await fetch('/api/printers/' + printerId + '/extras/' + extraId, { method:'DELETE' });
  } else {
    await fetch('/api/standalone_extras/' + extraId, { method:'DELETE' });
  }
  if(mqttEditState && mqttEditState.printerId === printerId && mqttEditState.extraId === extraId){
    closeMqttExtraModal();
  }
  await refresh();
  renderMqttExtrasList();
}

// v2.5.0: Raum-Zuweisung eines eigenstaendigen Sensors/Schalters - siehe
// renderMqttExtrasList() fuer das Dropdown, das dies aufruft.
async function assignStandaloneExtraGroup(extraId, groupId){
  await fetch('/api/standalone_extras/' + extraId + '/group', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({ group_id: groupId || null })
  });
  await refresh();
  renderMqttExtrasList();
}

async function deletePrinter(id){
  if(!confirm('Diesen Drucker wirklich entfernen?')) return;
  await fetch('/api/printers/' + id, { method:'DELETE' });
  // v2.3.0: wird jetzt nur noch aus dem Einstellungen-Modus heraus
  // aufgerufen (siehe refreshPrinterManageList()) - dort muss die
  // Verwaltungsliste selbst aktualisiert werden, refresh() allein wuerde
  // nur die (dort ausgeblendete) Bedienansicht aktualisieren.
  if(settingsMode) refreshSettingsPanel();
  else refresh();
}

function openCam(id){
  openCamUrl('/camera/' + id + '?_=' + Date.now());
}

// v2.3.0: aus openCam(id) herausgezogen, damit dasselbe Anzeige-Modal
// (inkl. Klartext-Fehleranzeige, siehe Kommentar unten) auch fuer die neuen,
// vom Drucker unabhaengigen externen RTSP-Kameras genutzt werden kann
// (siehe openExternalCam()) - reiner Code-Reuse, Verhalten fuer openCam(id)
// selbst unveraendert.
function openCamUrl(url){
  const img = document.getElementById('camImg');
  const errBox = document.getElementById('camError');
  errBox.style.display = 'none';
  errBox.textContent = '';
  img.style.display = '';
  // MK6 v2.2.22: bei Fehlern (z. B. "LAN Only Liveview" am Drucker nicht
  // aktiviert, FFmpeg fehlt, ...) liefert /camera/<id> seit der RTSPS-
  // Unterstuetzung fuer X1/P1/P2/H2/X2 einen kurzen Klartext-Fehler statt
  // eines Bildes - der bricht das <img> mit "onerror" ab. Statt nur ein
  // kaputtes Bild-Icon zu zeigen, wird derselbe Pfad dann noch einmal per
  // fetch() als Text abgerufen (schnelle, kurze Fehlerantwort - kein
  // zweiter Dauerstream) und die eigentliche, konkrete Fehlermeldung
  // angezeigt.
  img.onerror = function(){
    img.style.display = 'none';
    fetch(url).then(function(r){
      return r.text().then(function(t){ return {status: r.status, text: t}; });
    }).then(function(res){
      errBox.textContent = res.text || ('Kamera-Stream konnte nicht geladen werden (HTTP ' + res.status + ').');
      errBox.style.display = '';
    }).catch(function(){
      errBox.textContent = 'Kamera-Stream konnte nicht geladen werden.';
      errBox.style.display = '';
    });
  };
  img.src = url;
  document.getElementById('camModal').classList.add('show');
}
function closeCam(){
  const img = document.getElementById('camImg');
  document.getElementById('camModal').classList.remove('show');
  img.onerror = null;
  img.src = '';
  document.getElementById('camError').style.display = 'none';
}

// MK6: Druckauftrags-Verlauf (Untermenue je Drucker-Kachel) -----------
let historyModalPrinterId = null;
// MK6 v1.2.0: 'date' (Backend liefert bereits neueste zuerst) oder 'alpha'
// (Dateiname A-Z) - rein clientseitig, kein erneuter Server-Request noetig.
let historySortMode = 'date';
let lastHistoryEntries = [];

async function openHistoryModal(printerId){
  historyModalPrinterId = printerId;
  historySortMode = 'date';
  document.getElementById('historyModalBody').innerHTML = '<div class="history-empty">Wird geladen ...</div>';
  document.getElementById('historyModal').classList.add('show');
  await refreshHistoryModal();
}

function closeHistoryModal(){
  document.getElementById('historyModal').classList.remove('show');
  document.getElementById('historyModalBody').innerHTML = '';
  historyModalPrinterId = null;
}

async function refreshHistoryModal(){
  const printerId = historyModalPrinterId;
  if(!printerId) return;
  const body = document.getElementById('historyModalBody');
  let entries;
  try{
    const res = await fetch('/api/printers/' + printerId + '/history');
    entries = await res.json();
  } catch(e){
    body.innerHTML = '<div class="history-empty">Verlauf konnte nicht geladen werden.</div>';
    return;
  }
  if(historyModalPrinterId !== printerId) return; // Modal wurde inzwischen geschlossen/gewechselt
  lastHistoryEntries = entries || [];
  renderHistoryEntries();
}

function toggleHistorySort(){
  historySortMode = (historySortMode === 'date') ? 'alpha' : 'date';
  renderHistoryEntries();
}

function renderHistoryEntries(){
  const printerId = historyModalPrinterId;
  const body = document.getElementById('historyModalBody');
  const sortBtn = document.getElementById('historySortBtn');
  if(sortBtn){
    sortBtn.textContent = (historySortMode === 'date') ? t('sort_newest_first') : t('sort_alpha');
  }
  if(!lastHistoryEntries.length){
    body.innerHTML = `<div class="history-empty">${t('history_empty')}</div>`;
    return;
  }
  // 'date': Backend liefert bereits neueste zuerst - unveraendert uebernehmen.
  // 'alpha': Kopie sortieren, damit lastHistoryEntries (Backend-Reihenfolge)
  // beim naechsten Umschalten zurueck auf 'date' erhalten bleibt.
  const entries = (historySortMode === 'alpha')
    ? [...lastHistoryEntries].sort((a, b) => a.filename.localeCompare(b.filename, 'de'))
    : lastHistoryEntries;
  body.innerHTML = entries.map(e => {
    const thumb = e.has_image
      ? `<img class="history-thumb" src="/api/printers/${printerId}/history/${e.job_id}/thumbnail" alt="">`
      : `<div class="history-thumb-placeholder">${FILE_ICON}</div>`;
    const durText = formatDuration(e.duration_sec);
    const durHtml = durText ? ` &middot; Druckzeit ca. ${durText}` : '';
    return `
      <div class="history-item">
        ${thumb}
        <div class="history-body">
          <div class="history-filename">${e.filename}</div>
          <div class="history-date">${e.sent_at}${durHtml}</div>
        </div>
        <div class="history-actions">
          <button class="btn-mini" onclick="reprintHistoryEntry('${printerId}','${e.job_id}')">Erneut drucken</button>
          <button class="btn-mini" onclick="addHistoryEntryToQueue('${printerId}','${e.job_id}')">In Warteschlange</button>
          <button class="btn-mini" onclick="openAssignModal('history','${printerId}','${e.job_id}')">${t('btn_assign')}</button>
          <button class="btn-mini btn-delete" onclick="deleteHistoryEntry('${printerId}','${e.job_id}')">${t('btn_delete')}</button>
        </div>
      </div>`;
  }).join('');
}

async function deleteHistoryEntry(printerId, jobId){
  if(!confirm('Diesen Druckauftrag wirklich aus dem Verlauf entfernen?')) return;
  try{
    const res = await fetch('/api/printers/' + printerId + '/history/' + jobId, { method:'DELETE' });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Fehler beim Loeschen.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Loeschen.', 'err');
    return;
  }
  await refreshHistoryModal();
}

async function reprintHistoryEntry(printerId, jobId){
  try{
    const res = await fetch('/api/printers/' + printerId + '/history/' + jobId + '/reprint', { method: 'POST' });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim erneuten Senden.', 'err');
      return;
    }
    // MK6 v1.2.0: Drucker war beschaeftigt - Auftrag wurde in die
    // Warteschlange gelegt, statt sofort erneut gesendet zu werden.
    if(data.mode === 'queued'){
      closeHistoryModal();
      showToast(queuedToastText(data, 'Auftrag'), 'ok');
      return;
    }
    if(data.mode === 'ultimaker'){
      closeHistoryModal();
      showToast('Druckauftrag wird erneut gesendet ...', 'ok');
      // Kein echtes DOM-Element noetig - pollUltimakerProgress() will
      // darauf am Ende nur die 'uploading'-Klasse entfernen.
      await pollUltimakerProgress(printerId, data.job_id, { classList: { add(){}, remove(){} } });
    } else {
      closeHistoryModal();
      openAmsModal(printerId, data);
    }
  } catch(e){
    showToast('Netzwerkfehler beim erneuten Senden.', 'err');
  }
}

async function addHistoryEntryToQueue(printerId, jobId){
  try{
    const res = await fetch('/api/printers/' + printerId + '/history/' + jobId + '/queue', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({})
    });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Hinzufuegen zur Warteschlange.', 'err');
      return;
    }
    showToast('In die Warteschlange gelegt.', 'ok');
  } catch(e){
    showToast('Netzwerkfehler beim Hinzufuegen zur Warteschlange.', 'err');
  }
}

// MK6 v1.2.0: Warteschlange (Untermenue je Drucker-Kachel) ------------
let queueModalPrinterId = null;
let queueModalHasEntries = false;  // v2.0.1: fuer updateQueueSendButtonState()

async function openQueueModal(printerId){
  queueModalPrinterId = printerId;
  queueModalHasEntries = false;
  document.getElementById('queueModalBody').innerHTML = '<div class="history-empty">Wird geladen ...</div>';
  document.getElementById('queueModal').classList.add('show');
  await refreshQueueModal();
}

function closeQueueModal(){
  document.getElementById('queueModal').classList.remove('show');
  document.getElementById('queueModalBody').innerHTML = '';
  queueModalPrinterId = null;
}

// v2.0.1: Aktiviert/deaktiviert den "Druckraum leer"-Knopf anhand des
// zuletzt bekannten Druckerstatus (aus lastPrinterList, siehe refresh())
// - bei Bambu Lab wird dafuer EXPLIZIT der Status FINISH, IDLE oder (seit
// v2.1.1) FAILED verlangt (nicht nur "nicht am Drucken"), siehe
// DashboardApp.is_ready_for_next_print() fuer die serverseitige
// Gegenpruefung, die in jedem Fall zusaetzlich greift. Wird sowohl nach
// jedem Laden/Aendern der Warteschlange als auch bei jedem regulaeren
// 2,5-Sekunden-Status-Poll aufgerufen (siehe refresh()), damit der Knopf
// automatisch aktiv wird, sobald der laufende Druck fertig ist oder
// fehlgeschlagen ist, ohne dass der Nutzer das Modal schliessen/neu
// oeffnen muss.
// v2.1.1 - BUGFIX: vorher fehlte "FAILED" in dieser Liste (obwohl
// BAMBU_READY_FOR_NEXT_STATES es serverseitig bereits erlaubte) - ein
// fehlgeschlagener Druck liess den Knopf dauerhaft deaktiviert stehen,
// die Warteschlange war damit blockiert, bis ein neuer Druck ausserhalb
// der Warteschlange gestartet wurde.
function updateQueueSendButtonState(){
  const btn = document.getElementById('queueSendNextBtn');
  const hint = document.getElementById('queueSendHint');
  if(!btn || !queueModalPrinterId) return;
  const p = lastPrinterList.find(x => x.id === queueModalPrinterId);
  const state = (p && p.gcode_state) ? String(p.gcode_state).toUpperCase() : '';
  const isBambu = p && p.type === 'bambu';
  const ready = isBambu ? ['FINISH', 'IDLE', 'FAILED'].includes(state) : !PRINTER_BUSY_STATES_JS.includes(state);

  if(!queueModalHasEntries){
    btn.disabled = true;
    hint.textContent = 'Die Warteschlange ist leer.';
  } else if(!ready){
    btn.disabled = true;
    hint.textContent = isBambu
      ? `Warten, bis der Drucker fertig ist (aktueller Status: ${state || 'unbekannt'}).`
      : `Warten, bis der Drucker fertig ist (aktueller Status: ${state || 'unbekannt'}).`;
  } else {
    btn.disabled = false;
    hint.textContent = '';
  }
}

async function refreshQueueModal(){
  const printerId = queueModalPrinterId;
  if(!printerId) return;
  const body = document.getElementById('queueModalBody');
  let entries;
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue');
    entries = await res.json();
  } catch(e){
    body.innerHTML = '<div class="history-empty">Warteschlange konnte nicht geladen werden.</div>';
    queueModalHasEntries = false;
    updateQueueSendButtonState();
    return;
  }
  if(queueModalPrinterId !== printerId) return; // Modal wurde inzwischen geschlossen/gewechselt
  queueModalHasEntries = !!(entries && entries.length);
  updateQueueSendButtonState();
  if(!entries || entries.length === 0){
    body.innerHTML = '<div class="history-empty">Die Warteschlange ist leer.</div>';
    return;
  }
  // Aeltester (=naechster) Auftrag zuerst - siehe PrintQueueStore-Kommentar.
  body.innerHTML = entries.map((e, i) => {
    const thumb = e.has_image
      ? `<img class="history-thumb" src="/api/printers/${printerId}/queue/${e.job_id}/thumbnail" alt="">`
      : `<div class="history-thumb-placeholder">${FILE_ICON}</div>`;
    const label = (i === 0) ? '<b>Naechster:</b> ' : '';
    const durText = formatDuration(e.duration_sec);
    const durHtml = durText ? ` &middot; Druckzeit ca. ${durText}` : '';
    return `
      <div class="history-item queue-item">
        <div class="queue-order-btns">
          <button class="btn-mini" ${i === 0 ? 'disabled' : ''} title="Nach oben" onclick="moveQueueEntry('${printerId}','${e.job_id}',-1)">&uarr;</button>
          <button class="btn-mini" ${i === entries.length - 1 ? 'disabled' : ''} title="Nach unten" onclick="moveQueueEntry('${printerId}','${e.job_id}',1)">&darr;</button>
        </div>
        ${thumb}
        <div class="history-body">
          <div class="history-filename">${label}${e.filename}</div>
          <div class="history-date">In Warteschlange seit ${e.added_at}${durHtml}</div>
        </div>
        <div class="history-actions">
          <button class="btn-mini" onclick="openAssignModal('queue','${printerId}','${e.job_id}')">${t('btn_assign')}</button>
          <button class="btn-mini btn-delete" onclick="deleteQueueEntry('${printerId}','${e.job_id}')">${t('btn_delete')}</button>
        </div>
      </div>`;
  }).join('');
}

async function moveQueueEntry(printerId, jobId, direction){
  let entries;
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue');
    entries = await res.json();
  } catch(e){
    showToast('Netzwerkfehler beim Umsortieren.', 'err');
    return;
  }
  const ids = entries.map(e => e.job_id);
  const idx = ids.indexOf(jobId);
  const newIdx = idx + direction;
  if(idx < 0 || newIdx < 0 || newIdx >= ids.length) return;
  [ids[idx], ids[newIdx]] = [ids[newIdx], ids[idx]];
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue/reorder', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({order: ids})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Reihenfolge konnte nicht geaendert werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Umsortieren.', 'err');
    return;
  }
  await refreshQueueModal();
}

async function deleteQueueEntry(printerId, jobId){
  if(!confirm('Diesen Auftrag wirklich aus der Warteschlange entfernen?')) return;
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue/' + jobId, { method:'DELETE' });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Fehler beim Loeschen.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Loeschen.', 'err');
    return;
  }
  await refreshQueueModal();
}

// MK6 v2.1.0: gemeinsame Upload-Logik fuer "Datei auswaehlen" (addFileToQueue)
// UND Drag&Drop (dzDropQueue) im Warteschlangen-Modal - vermeidet doppelten
// Code fuer beide Wege, eine Datei in die Warteschlange zu legen.
async function uploadFileToQueue(printerId, file){
  if(!file || !printerId) return;
  const form = new FormData();
  form.append('file', file);
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue', { method:'POST', body: form });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Hinzufuegen zur Warteschlange.', 'err');
    } else {
      showToast('Datei wurde in die Warteschlange gelegt.', 'ok');
    }
  } catch(e){
    showToast('Netzwerkfehler beim Hochladen.', 'err');
  }
  await refreshQueueModal();
}

async function addFileToQueue(printerId, fileInput){
  const file = fileInput.files && fileInput.files[0];
  if(!file || !printerId) return;
  try{
    await uploadFileToQueue(printerId, file);
  } finally {
    fileInput.value = '';
  }
}

// MK6 v2.1.0: Drag&Drop einer Datei auf die Drop-Zone im Warteschlangen-Modal -
// analog zu dzDrop()/dzDropUltimaker() auf der Drucker-Kachel selbst. Die
// erwartete Dateiendung haengt vom Druckertyp des gerade geoeffneten Modals ab.
async function dzDropQueue(ev){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const printerId = queueModalPrinterId;
  if(!printerId) return;
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0) return;
  const file = files[0];

  const p = lastPrinterList.find(x => x.id === printerId);
  const isUltimaker = p && p.type === 'ultimaker';
  const name = file.name.toLowerCase();
  const okExt = isUltimaker ? name.endsWith('.gcode') : name.endsWith('.gcode.3mf');
  if(!okExt){
    showToast(isUltimaker ? 'Nur .gcode-Dateien werden unterstuetzt.' : 'Nur .gcode.3mf-Dateien werden unterstuetzt.', 'err');
    return;
  }

  zone.classList.add('uploading');
  try{
    await uploadFileToQueue(printerId, file);
  } finally {
    zone.classList.remove('uploading');
  }
}

async function sendNextQueued(printerId){
  if(!printerId) return;
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue/next', { method: 'POST' });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Naechster Auftrag konnte nicht gesendet werden.', 'err');
      return;
    }
    closeQueueModal();
    if(data.mode === 'ultimaker'){
      showToast('Naechster Druckauftrag wird gesendet ...', 'ok');
      await pollUltimakerProgress(printerId, data.job_id, { classList: { add(){}, remove(){} } });
    } else {
      openAmsModal(printerId, data);
    }
  } catch(e){
    showToast('Netzwerkfehler beim Senden.', 'err');
  }
}

// MK6 v1.2.0: Auftrag (Verlauf oder Warteschlange) einem anderen Drucker
// im Dashboard zuweisen -----------------------------------------------
let assignContext = null; // {kind: 'history'|'queue', printerId, jobId}

function openAssignModal(kind, printerId, jobId){
  assignContext = { kind, printerId, jobId };
  const sourceP = lastPrinterList.find(p => p.id === printerId);
  const sourceType = sourceP ? sourceP.type : null;
  // MK6 v2.1.0: bei Bambu Lab darf nur einem Drucker DERSELBEN Druckerfamilie
  // zugewiesen werden (z.B. nur A1 untereinander, nur X1 untereinander) -
  // analog zur Pruefung in _validate_assign_target() im Backend.
  const sourceFamily = sourceP ? sourceP.bambu_family : null;
  const sel = document.getElementById('assignTargetSelect');
  sel.innerHTML = lastPrinterList
    .filter(p => p.id !== printerId && p.type === sourceType &&
                 (sourceType !== 'bambu' || p.bambu_family === sourceFamily))
    .map(p => `<option value="${p.id}">${p.name} (${p.type === 'bambu' ? 'Bambu Lab' : 'Ultimaker'})</option>`)
    .join('');
  if(!sel.options.length){
    showToast(sourceType === 'bambu'
      ? 'Kein anderer Bambu-Lab-Drucker derselben Druckerfamilie im Dashboard vorhanden.'
      : 'Kein anderer passender Drucker im Dashboard vorhanden.', 'err');
    assignContext = null;
    return;
  }
  document.getElementById('assignModal').classList.add('show');
}

function closeAssignModal(){
  document.getElementById('assignModal').classList.remove('show');
  assignContext = null;
}

async function confirmAssign(){
  if(!assignContext) return;
  const targetId = document.getElementById('assignTargetSelect').value;
  const { kind, printerId, jobId } = assignContext;
  const url = (kind === 'queue')
    ? `/api/printers/${printerId}/queue/${jobId}/assign`
    : `/api/printers/${printerId}/history/${jobId}/queue`;
  try{
    const res = await fetch(url, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({target_printer_id: targetId})
    });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Zuweisung fehlgeschlagen.', 'err');
      return;
    }
    showToast('Auftrag wurde zugewiesen.', 'ok');
    closeAssignModal();
    if(kind === 'queue') await refreshQueueModal();
    else await refreshHistoryModal();
  } catch(e){
    showToast('Netzwerkfehler bei der Zuweisung.', 'err');
  }
}

async function extraCommand(printerId, extraId, action){
  await fetch(`/api/printers/${printerId}/extras/${extraId}/command`, {
    method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action})
  });
}

// v2.5.0: wie extraCommand(), fuer einen eigenstaendigen (nicht an einen
// Drucker gebundenen) Schalter - siehe cardForStandaloneExtra().
async function standaloneExtraCommand(extraId, action){
  await fetch(`/api/standalone_extras/${extraId}/command`, {
    method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action})
  });
}

// v2.0.1: JS-Spiegel von PRINTER_BUSY_STATES (app.py) - fuer
// updateQueueSendButtonState() (nicht-Bambu-Zweig). Bei Aenderung dort
// auch hier nachziehen.
const PRINTER_BUSY_STATES_JS = ['RUNNING','PRINTING','WASHING','CURING','BUSY','OPERATIONAL','PAUSE','PAUSED'];

function stateClass(state){
  if(!state) return '';
  const s = String(state).toUpperCase();
  if(['RUNNING','PRINTING','WASHING','CURING','BUSY','OPERATIONAL'].includes(s)) return 'running';
  if(['PAUSE','PAUSED'].includes(s)) return 'paused';
  return '';
}

function formatRemaining(totalMinutes){
  if(totalMinutes === undefined || totalMinutes === null) return '';
  const mins = Math.max(0, Math.round(totalMinutes));
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  if(h > 0){
    return `${h} h ${m} min verbleibend`;
  }
  return `${m} min verbleibend`;
}

// v2.1.0: rundet eine Temperaturangabe auf HOECHSTENS 2 Nachkommastellen
// (weniger, falls die Zahl von sich aus glatt ist - "23" statt "23.00").
// Manche Backends (v. a. Bambu-MQTT) liefern Temperaturen mit deutlich
// mehr Nachkommastellen, als fuer die Anzeige sinnvoll ist.
function formatTemp(v){
  if(v === undefined || v === null) return '–';
  const n = Math.round(v * 100) / 100;
  return Number.isFinite(n) ? n : '–';
}

// v2.2.0: kleines Verlaufsdiagramm je Temperaturanzeige -----------------
// Rein client-seitig im Browser-Speicher (kein Backend-Persistieren, kein
// zusaetzlicher API-Endpunkt noetig) - fuellt sich aus den ohnehin schon
// alle 2,5 Sekunden abgerufenen Status-Werten (siehe refresh()). Geht beim
// Neuladen der Seite verloren, das ist fuer eine kleine "Trend"-Anzeige
// bewusst in Ordnung (kein Anspruch auf dauerhafte Temperaturhistorie).
const tempHistory = {}; // printerId -> { [feldname]: number[] }
const TEMP_HISTORY_MAX_POINTS = 40; // ~100 Sekunden bei 2,5s-Poll-Takt

function recordTempHistory(printerId, field, value){
  if(value === undefined || value === null) return;
  const n = Number(value);
  if(!Number.isFinite(n)) return;
  if(!tempHistory[printerId]) tempHistory[printerId] = {};
  const bucket = tempHistory[printerId];
  const arr = bucket[field] || (bucket[field] = []);
  arr.push(n);
  if(arr.length > TEMP_HISTORY_MAX_POINTS) arr.shift();
}

// Baut ein kleines Inline-SVG-Liniendiagramm aus den zuletzt erfassten
// Werten - bewusst ohne externe Chart-Bibliothek (das Dashboard bleibt
// eine einzelne Datei / PyInstaller-onefile-tauglich, siehe Kommentar am
// Dateianfang). Liefert einen leeren String, solange weniger als 2 Punkte
// vorliegen (noch keine sinnvolle Linie moeglich, z. B. direkt nach dem
// Start des Dashboards).
// v2.2.2: "cssClass" waehlt die Farbe der Linie aus (siehe CSS -
// "temp-spark" = rot fuer Temperaturen, "humidity-spark" = blau fuer die
// AMS-Luftfeuchtigkeit) - beide nutzen denselben currentColor-Mechanismus,
// nur die jeweilige Klasse setzt eine andere Textfarbe.
function sparklineSvg(values, cssClass){
  if(!values || values.length < 2) return '';
  const w = 54, h = 18, pad = 2;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = (max - min) || 1; // vermeidet Division durch 0 bei konstanter Temperatur
  const step = (w - pad * 2) / (values.length - 1);
  const points = values.map((v, i) => {
    const x = pad + i * step;
    const y = h - pad - ((v - min) / range) * (h - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');
  return `<svg class="${cssClass || 'temp-spark'}" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}">` +
         `<polyline points="${points}" fill="none" stroke="currentColor" stroke-width="1.5" ` +
         `stroke-linejoin="round" stroke-linecap="round"/></svg>`;
}

// Gemeinsamer Baustein fuer alle Temperatur-Chips (Bambu/OctoPrint/
// Creality/Ultimaker) - erfasst den aktuellen Wert in tempHistory UND
// rendert Chip + Sparkline in einem Aufwasch, damit das nicht in jeder
// Karten-Renderfunktion einzeln dupliziert werden muss.
function tempChip(printerId, field, label, value, target){
  recordTempHistory(printerId, field, value);
  const history = (tempHistory[printerId] && tempHistory[printerId][field]) || [];
  // v2.8.0: label wird ueber den Feldnamen uebersetzt (I18N), statt den
  // vom Aufrufer uebergebenen deutschen Text direkt zu verwenden - der
  // dritte Parameter bleibt aus Kompatibilitaetsgruenden erhalten
  // (Fallback, falls field unbekannt ist), wird aber im Normalfall nicht
  // mehr benutzt.
  const key = {nozzle: 'temp_nozzle', bed: 'temp_bed', chamber: 'temp_chamber'}[field];
  const text = key ? t(key) : label;
  // v2.11.0: optionaler fuenfter Parameter "target" - ist er vorhanden
  // (nicht undefined/null), wird zusaetzlich zum Ist-Wert die Soll-
  // Temperatur mit "/" getrennt angezeigt ("210 / 220°C"). Fehlt er
  // (Drucker/Verbindungstyp liefert keine Soll-Temperatur), bleibt die
  // Anzeige unveraendert nur beim Ist-Wert - kein Platzhalter.
  const hasTarget = (target !== undefined && target !== null);
  const valueText = hasTarget ? `${formatTemp(value)} / ${formatTemp(target)}` : formatTemp(value);
  // v2.13.2: Label in eigenem Span ("chip-label"), damit es bei engem
  // Platz (siehe .ams-temp-row-CSS) per Ellipsis gekuerzt werden kann,
  // ohne den eigentlichen Messwert anzutasten.
  return `<div class="temp-chip"><span class="chip-label">${text}</span> <b>${valueText}&deg;C</b>${sparklineSvg(history)}</div>`;
}

// v2.2.0: kleines Vorschaubild des aktuellen/zuletzt gestarteten
// Druckauftrags neben dem Fortschrittsbalken - Quelle ist der neueste
// Verlaufseintrag dieses Druckers (current_thumb_job_id/
// current_thumb_has_image, siehe DashboardApp.all_status()), also
// dieselbe Vorschau wie im Verlaufs-Fenster. Bleibt leer, wenn (noch)
// kein ueber das Dashboard gesendeter Auftrag im Verlauf existiert -
// betrifft z. B. OctoPrint/Creality/Formlabs (kein Versand ueber das
// Dashboard moeglich) oder einen frisch angelegten Drucker.
function progressThumb(p){
  if(!p.current_thumb_has_image || !p.current_thumb_job_id) return '';
  return `<img class="progress-thumb" src="/api/printers/${p.id}/history/${p.current_thumb_job_id}/thumbnail" ` +
         `alt="" title="${t('title_progress_thumb')}">`;
}

// v2.2.3: Woertliche Einordnung der Bambu-Feuchte-Stufe (1 = trocken/gut
// bis 5 = feucht/schlecht - dieselbe Skala wie zuvor nur im Tooltip
// genannt). NUTZER-FEEDBACK v2.2.2: der Rohwert allein ("4") war ohne
// Hover auf den Massstab nicht als "eher schlecht" erkennbar - deshalb
// jetzt ZUSAETZLICH als sichtbares Wort neben der Zahl, nicht nur im
// Tooltip. "severity" steuert zusaetzlich die Ampelfarbe der Punkte
// (siehe humidityScale()).
const HUMIDITY_LEVELS = {
  1: { label: 'trocken',      severity: 'good' },
  2: { label: 'leicht feucht', severity: 'good' },
  3: { label: 'mittel',       severity: 'mid'  },
  4: { label: 'feucht',       severity: 'bad'  },
  5: { label: 'sehr feucht',  severity: 'bad'  },
};

// v2.2.2 (erweitert in v2.2.3 um Ampelfarbe + Wort-Label): kleiner 1-5-
// Massstab neben dem Feuchte-Rohwert, damit die Zahl allein eingeordnet
// werden kann. Fuenf Punkte, gefuellt bis einschliesslich der aktuellen
// Stufe UND in Ampelfarbe (gruen=trocken/gut, gelb=mittel, rot=feucht/
// schlecht) statt einheitlich blau - damit "gut oder schlecht" auch ohne
// Hover sofort erkennbar ist. Ein Tooltip nennt die Skala zusaetzlich in
// Worten.
function humidityScale(value){
  if(value === undefined || value === null) return '';
  const level = HUMIDITY_LEVELS[value];
  const severity = level ? level.severity : '';
  const dots = [1, 2, 3, 4, 5].map(i =>
    `<span class="humidity-dot${i <= value ? ' filled ' + severity : ''}"></span>`
  ).join('');
  return `<span class="humidity-scale" title="Feuchte-Stufe: 1 = trocken/gut, 5 = feucht/schlecht">${dots}</span>`;
}

// v2.2.3: sichtbares Wort-Label ("trocken"/"feucht"/...) direkt neben dem
// Zahlenwert, in derselben Ampelfarbe wie der Massstab - siehe
// HUMIDITY_LEVELS oben fuer den Hintergrund dieser Ergaenzung.
function humidityLabel(value){
  const level = HUMIDITY_LEVELS[value];
  if(!level) return '';
  return `<span class="humidity-label ${level.severity}">${level.label}</span>`;
}

// v2.2.1: Chip fuer die AMS-Luftfeuchtigkeit - nutzt bewusst dieselbe
// tempHistory-Infrastruktur wie tempChip() (generischer Werteverlauf,
// nicht spezifisch fuer Temperaturen), da eine Sparkline hier identisch
// funktioniert. Der Rohwert ist eine Bambu-eigene Stufe von 1 (trocken)
// bis 5 (feucht), KEIN Prozentwert - daher ohne Einheit angezeigt, dafuer
// seit v2.2.2 mit humidityScale() als Einordnungshilfe direkt daneben.
// v2.2.2: Sparkline-Linie in Blau (eigene CSS-Klasse "humidity-spark"),
// auf ausdruecklichen Nutzerwunsch von der roten Temperatur-Sparkline
// unterschieden.
// v2.2.7: Nutzer meldete bei einem H2S (AMS 2 Pro), dass der Drucker
// selbst 44% Luftfeuchte anzeigt, das Dashboard aber nur die Stufe "1"
// zeigte - fuer sich genommen nicht falsch, aber ohne die 1-5-Skala im
// Kopf nicht einzuordnen. Recherche ergab: das AMS 2 Pro liefert
// zusaetzlich zur Stufe ("humidity") den tatsaechlichen Prozentwert im
// Feld "humidity_raw" (aeltere AMS-Einheiten liefern dieses Feld gar
// nicht). Ist rawPercent vorhanden, wird JETZT der selbsterklaerende
// Prozentwert als Hauptanzeige verwendet (und auch im Verlaufsdiagramm
// aufgezeichnet) - Wort-Label und Ampel-Punkte bleiben dabei an der
// vom Drucker gelieferten Stufe ("value") ausgerichtet, da nur diese
// die vom Hersteller vorgesehene gut/mittel/schlecht-Einordnung traegt.
// v2.2.12: Nutzer bemerkte eine widerspruechliche Anzeige zwischen zwei
// Druckern - u. a. einen H2-Wert von 41% als "trocken", aber einen
// X1-Wert von 24% als "feucht" (obwohl 24% RH fuer sich genommen eher
// trockener wirkt als 41%). Ursache: Wort-Label und Ampel-Punkte wurden
// bisher IMMER aus der 1-5-Stufe ("value") abgeleitet, auch wenn
// zusaetzlich ein Prozentwert ("rawPercent") vorlag - beide Felder sind
// aber laut Recherche (maziggy/bambuddy Issue #3140) NICHT notwendig
// gleich skaliert: es gibt einen dokumentierten Bug/Eigenheit, wonach die
// 1-5-Rohstufe je nach AMS-Generation in ANDERER Reihenfolge gemeldet
// wird (mal 1=trocken...5=feucht, mal umgekehrt) - welche Richtung ein
// konkretes Geraet tatsaechlich meldet, ist nicht zuverlaessig bekannt
// und wird hier bewusst NICHT geraten (siehe UEBERGABE.md fuer die volle
// Herleitung). Ist ein Prozentwert vorhanden, ist er die praezisere,
// selbsterklaerende Angabe (kein Rate-Massstab noetig) - Wort-Label und
// Punkte werden deshalb JETZT NUR NOCH angezeigt, wenn KEIN Prozentwert
// vorliegt (aeltere AMS-Einheiten ohne humidity_raw). Damit widersprechen
// sich Anzeige und Einordnung nicht mehr.
function humidityChip(printerId, field, label, value, rawPercent){
  const hasRaw = (rawPercent !== undefined && rawPercent !== null);
  const recordedValue = hasRaw ? rawPercent : value;
  recordTempHistory(printerId, field, recordedValue);
  const history = (tempHistory[printerId] && tempHistory[printerId][field]) || [];
  const display = hasRaw ? `${rawPercent}%` : ((value === undefined || value === null) ? '–' : value);
  const levelKnown = !hasRaw && (value !== undefined && value !== null && HUMIDITY_LEVELS[value]);
  // v2.13.2: Label in eigenem Span ("chip-label"), damit es bei engem
  // Platz (siehe .ams-temp-row-CSS) per Ellipsis gekuerzt werden kann,
  // ohne den eigentlichen Messwert anzutasten.
  return `<div class="temp-chip"><span class="chip-label">${label}</span> <b>${display}</b>${levelKnown ? humidityLabel(value) : ''}${levelKnown ? humidityScale(value) : ''}` +
         `${sparklineSvg(history, 'humidity-spark')}</div>`;
}

// v2.2.16: Chip fuer einen MQTT-Extra-Sensor mit "display": "temperature"
// oder "humidity" (siehe Backend-Feld in _validate_extra_fields()) -
// nutzt bewusst dieselbe tempHistory/sparklineSvg-Infrastruktur wie
// tempChip()/humidityChip() oben, damit ein eigener MQTT-Temperatur-
// oder Feuchtesensor GENAUSO aussieht und sich GENAUSO verhaelt wie die
// vom Drucker selbst gelieferten Werte (Nutzerwunsch: "genau wie die vom
// Drucker uebermittelten Sensordaten"). Der Feld-Schluessel fuer
// tempHistory ist "extra_<id>" - eigener Namensraum, kollidiert also
// nicht mit den festen Feldern "nozzle"/"bed"/"chamber"/"ams_humidity_*".
// Der Rohwert kommt als Text vom zweiten MQTT-Broker (ExtrasMqttManager)
// und wird nur dann als Zahl behandelt/aufgezeichnet, wenn er sich auch
// tatsaechlich in eine Zahl umwandeln laesst (z. B. "23.4") - ein
// nicht-numerischer Sensorwert wird stattdessen unveraendert als Text
// angezeigt, OHNE Sparkline (die braeuchte zwingend Zahlen).
function extraChip(printerId, extra){
  const field = 'extra_' + extra.id;
  const raw = extra.value;
  const num = (raw === undefined || raw === null || raw === '') ? NaN : Number(raw);
  const isNumeric = Number.isFinite(num);
  if(isNumeric) recordTempHistory(printerId, field, num);
  const history = (tempHistory[printerId] && tempHistory[printerId][field]) || [];
  const shown = isNumeric ? formatTemp(num) : ((raw === undefined || raw === null || raw === '') ? '–' : raw);
  const unitSuffix = extra.unit ? extra.unit : '';
  const sparkClass = (extra.display === 'humidity') ? 'humidity-spark' : 'temp-spark';
  return `<div class="temp-chip">${extra.label} <b>${shown}${unitSuffix}</b>${isNumeric ? sparklineSvg(history, sparkClass) : ''}</div>`;
}

// Liefert die Chips ALLER Sensor-Extras eines Druckers, deren "display"
// auf "temperature" oder "humidity" gesetzt ist - zum Einfuegen direkt in
// die bestehende "Temperaturen"-Zeile jeder Karte (renderBambuCard etc.),
// bzw. bei Formlabs (kein eigener Temperaturen-Bereich) fuer eine
// eigens dafuer eingeblendete Zeile. renderExtras() unten blendet
// dieselben Eintraege bewusst aus dem generischen "Sensoren & Schalter"-
// Bereich aus, damit nichts doppelt erscheint.
function extraTempChips(printerId, extras){
  if(!extras || extras.length === 0) return '';
  return extras
    .filter(e => e.kind === 'sensor' && (e.display === 'temperature' || e.display === 'humidity'))
    .map(e => extraChip(printerId, e))
    .join('');
}

// v2.10.0: AMS-Einheit-ID aus dem "slot"-Bezeichner "<ams_unit>-<tray>"
// extrahieren (siehe DashboardApp._apply_print_report() im Python-Teil,
// derselbe Bezeichner, der bereits fuer "flat_index"/"ams_mapping"
// gebraucht wird - hier rein zur Anzeige, keine neue Datenquelle).
function amsUnitIdFromSlot(slot){
  if(!slot) return null;
  const parts = String(slot).split('-');
  return parts[0];
}

// Lesbare Beschriftung einer AMS-Einheit fuer die Anzeige. Eine AMS HT
// (Einheit-ID >= 128, siehe _is_ams_ht_slot() im Python-Teil) hat genau
// 1 Fach und wird als "AMS HT" beschriftet statt mit ihrer technischen,
// hochgezaehlten ID - mehrere AMS-HT-Einheiten in derselben Kette sind
// laut Python-Kommentar NICHT verifiziert, werden hier aber (falls
// doch vorhanden) ueber die mitgefuehrte ID unterscheidbar gehalten,
// statt sie faelschlich zusammenzufassen.
function amsUnitLabel(rawId){
  const id = parseInt(rawId, 10);
  if(!Number.isFinite(id)) return `AMS ${rawId}`;
  if(id >= 128) return id === 128 ? 'AMS HT' : `AMS HT (${id})`;
  return `AMS ${id}`;
}

// v2.10.0: Faecher nach AMS-Einheit gruppiert, damit bei mehreren an
// einen Drucker angeschlossenen AMS-Einheiten erkennbar ist, welche
// Materialrollen zusammen in derselben physischen Einheit stecken (auf
// ausdruecklichen Nutzerwunsch). Die Reihenfolge der Faecher bleibt
// dabei unveraendert (wie vom Drucker gemeldet) - es wird nur
// GRUPPIERT, nicht umsortiert. Ein Beschriftungs-Kopf je Einheit
// erscheint nur, wenn tatsaechlich MEHR als eine Einheit erkannt wurde
// - bei nur einer AMS-Einheit (der mit Abstand haeufigste Fall) sieht
// die Karte dadurch weiterhin genauso aus wie vor diesem Feature.
function groupAmsBySlotUnit(ams){
  const groups = [];
  const indexByUnit = {};
  (ams || []).forEach(t => {
    const unitId = amsUnitIdFromSlot(t.slot);
    if(!(unitId in indexByUnit)){
      indexByUnit[unitId] = groups.length;
      groups.push({ unitId, trays: [] });
    }
    groups[indexByUnit[unitId]].trays.push(t);
  });
  return groups;
}

function renderAms(printerId, ams, amsUnits, bambuFamily, externalSpoolActive){
  if(!ams || ams.length === 0){
    return '<div class="empty-ams">Kein AMS erkannt / keine Fach-Daten.</div>';
  }
  // v2.11.0: ist laut Drucker gerade eine externe Spule geladen (Feld
  // "ams.tray_now" == 254, siehe _apply_print_report()), ist KEIN
  // AMS-Fach aktiv - ohne diesen Hinweis wuerde man sich fragen, warum
  // kein Fach markiert ist, obwohl gerade gedruckt wird.
  const externalSpoolHtml = externalSpoolActive
    ? `<div class="ams-external-spool-hint">&#9654; Extern/manuell am Display geladen (kein AMS-Fach aktiv)</div>`
    : '';
  // v2.2.5: Bei der A1-Familie wird das "AMS Lite" verbaut, das (anders
  // als das vollwertige AMS der X1-Serie) KEINEN Feuchtesensor besitzt.
  // Auf ausdruecklichen Nutzerwunsch wird die Feuchteanzeige deshalb bei
  // bambuFamily === 'a1' GRUNDSAETZLICH unterdrueckt - unabhaengig davon,
  // ob/was das AMS Lite an "humidity"-Rohwert meldet (manche Firmware-
  // Staende liefern dort einen bedeutungslosen Platzhalterwert statt gar
  // kein Feld, siehe _apply_print_report() - der reine "Feld vorhanden?"-
  // Filter unten reicht bei der A1-Familie also nicht aus). Analog zur
  // bereits bestehenden Kammertemperatur-Ausblendung fuer A1 (v2.2.0).
  const isA1 = bambuFamily === 'a1';
  const humidityByUnit = {};
  (amsUnits || []).forEach(u => { humidityByUnit[u.id] = u; });

  const groups = groupAmsBySlotUnit(ams);
  const showUnitLabels = groups.length > 1;

  return groups.map(g => {
    const slotsHtml = g.trays.map(t => {
      const remain = (t.remain === undefined || t.remain === null || t.remain < 0) ? '–' : t.remain + '%';
      const width = (t.remain && t.remain > 0) ? t.remain : 0;
      // v2.11.0: markiert das Fach, dessen Material laut Drucker (Feld
      // "ams.tray_now", siehe _apply_print_report()) GERADE tatsaechlich
      // in den Druckkopf geladen ist - mit hervorgehobenem Rahmen und
      // einem kleinen Badge, damit es auch ohne Hover auffaellt.
      const activeClass = t.active ? ' ams-slot-active' : '';
      const activeBadge = t.active
        ? `<div class="ams-active-badge" title="Aktuell in den Druckkopf geladen">&#9654;</div>`
        : '';
      return `<div class="ams-slot${activeClass}">
        <div class="ams-swatch" style="background:${t.color}"></div>
        ${activeBadge}
        <div class="ams-meta" title="${t.type}">${t.type}</div>
        <div class="ams-track"><div class="ams-fill" style="width:${width}%; background:${t.color}"></div></div>
        <div class="ams-remain">${remain}</div>
      </div>`;
    }).join('');

    // v2.2.1/v2.2.7: Luftfeuchtigkeit je AMS-Einheit, mit
    // Verlaufsdiagramm - nur anzeigen, wenn fuer GENAU DIESE Einheit
    // tatsaechlich ein Wert vorliegt (manche AMS-Firmwarestaende liefern
    // das Feld gar nicht, siehe _apply_print_report()).
    const u = humidityByUnit[g.unitId];
    const hasHumidity = !isA1 && u && (
      (u.humidity !== undefined && u.humidity !== null) ||
      (u.humidity_raw !== undefined && u.humidity_raw !== null)
    );
    const humidityChipHtml = hasHumidity
      ? humidityChip(printerId, `ams_humidity_${g.unitId}`, `Feuchte ${amsUnitLabel(g.unitId)}`, u.humidity, u.humidity_raw)
      : '';

    // v2.11.0: Temperatur je AMS-Einheit - NUR anzeigen, wenn der
    // Drucker fuer GENAU DIESE Einheit tatsaechlich einen Wert
    // uebertraegt (Feld "temp", siehe _apply_print_report()); fehlt es,
    // wird bewusst KEIN Feld/Platzhalter dargestellt (Nutzerwunsch).
    const hasTemp = u && (u.temp !== undefined && u.temp !== null);
    const tempChipHtml = hasTemp
      ? tempChip(printerId, `ams_temp_${g.unitId}`, `Temp. ${amsUnitLabel(g.unitId)}`, u.temp)
      : '';

    // v2.13.0: Temperatur- und Feuchte-Chip werden jetzt in EINER
    // gemeinsamen ".temps"-Zeile ausgegeben (Temp. zuerst, dann
    // Feuchte), statt wie bisher in zwei getrennten
    // ".temps"-Divs untereinander - auf Nutzerwunsch sollen sich beide
    // Angaben nebeneinander (hintereinander) anordnen, nicht
    // uebereinander. ".temps" ist bereits ein Flex-Container (siehe
    // CSS), daher reicht es, beide Chips in denselben Container zu
    // packen; reicht der Platz nicht, umbricht die Zeile ganz normal
    // (flex-wrap, wie bei den anderen Temperatur-Zeilen im Dashboard).
    const tempHumidityHtml = (hasTemp || hasHumidity)
      ? `<div class="temps ams-temp-row">${tempChipHtml}${humidityChipHtml}</div>`
      : '';

    const labelHtml = showUnitLabels ? `<div class="ams-unit-label">${amsUnitLabel(g.unitId)}</div>` : '';
    return `<div class="ams-unit-group">${labelHtml}${slotsHtml}${tempHumidityHtml}</div>`;
  }).join('') + externalSpoolHtml;
}

function renderExtras(printerId, extras){
  if(!extras || extras.length === 0) return '';
  // v2.2.16: Sensoren mit "display": "temperature"/"humidity" erscheinen
  // stattdessen direkt in der Temperaturen-Zeile (siehe extraTempChips())
  // - hier ausblenden, damit sie nicht zusaetzlich ein zweites Mal im
  // generischen "Sensoren & Schalter"-Bereich auftauchen. Schalter sind
  // von dieser Unterscheidung nicht betroffen (kein "display"-Feld,
  // bleiben immer hier).
  const visible = extras.filter(e => !(e.kind === 'sensor' && (e.display === 'temperature' || e.display === 'humidity')));
  if(visible.length === 0) return '';
  return `<div class="extras-section">
    <div class="field-label">Sensoren &amp; Schalter</div>
    <div class="extras-row">
      ${visible.map(e => {
        if(e.kind === 'switch'){
          return `<div class="extra-switch">
            <span>${e.label}</span>
            <button class="btn-mini" onclick="extraCommand('${printerId}','${e.id}','on')">${t('btn_on')}</button>
            <button class="btn-mini off" onclick="extraCommand('${printerId}','${e.id}','off')">${t('btn_off')}</button>
          </div>`;
        }
        // v2.5.1: zeigt jetzt IMMER ein Verlaufsdiagramm (Sparkline), nicht
        // nur bei "display": "temperature"/"humidity" (siehe extraChip()
        // oben, dieselbe tempHistory-Infrastruktur, eigener Feld-
        // Namensraum "extra_<id>") - nur bei tatsaechlich numerischem Wert
        // (ein Text-Sensorwert wird weiterhin ohne Diagramm angezeigt).
        const raw = e.value;
        const num = (raw === undefined || raw === null || raw === '') ? NaN : Number(raw);
        const isNumeric = Number.isFinite(num);
        if(isNumeric) recordTempHistory(printerId, 'extra_' + e.id, num);
        const history = (tempHistory[printerId] && tempHistory[printerId]['extra_' + e.id]) || [];
        const val = isNumeric ? formatTemp(num) : ((raw === undefined || raw === null || raw === '') ? '–' : raw);
        return `<div class="extra-sensor"><span>${e.label}</span><b>${val}${e.unit ? ' ' + e.unit : ''}</b>${isNumeric ? sparklineSvg(history) : ''}</div>`;
      }).join('')}
    </div>
  </div>`;
}

// MK6 v1.2.0: letzte Druckerliste aus refresh() - wird ohne erneuten
// Netzwerk-Request fuer den Zuweisen-Dialog (openAssignModal()) genutzt,
// damit dort eine aktuelle Auswahl an Ziel-Druckern zur Verfuegung steht.
let lastPrinterList = [];

// v2.3.0: zuletzt vom Server geladene Raumliste - analog zu lastPrinterList
// fuer Stellen, die ohne erneuten Request darauf zugreifen (z. B. das
// Zuweisen-Dropdown in refreshPrinterManageList()).
let lastGroupList = [];
// v2.3.0: wie lastGroupList, fuer renameGroup()/editRtspCamera() - dort
// wird NICHT der Name/die URL als eingebetteter JS-String-Literal-Wert
// ins onclick-Attribut geschrieben (koennte bei Anfuehrungszeichen im
// Namen das HTML-Attribut vorzeitig beenden), sondern nur die ID - der
// aktuelle Name/die URL wird beim Aufruf aus dieser Liste nachgeschlagen.
let lastCamsList = [];

// v2.5.0: wie lastCamsList, fuer eigenstaendige (nicht an einen Drucker
// gebundene) MQTT-Sensoren/Schalter - siehe cardForStandaloneExtra() und
// die Verwaltung im "MQTT-Geraete"-Abschnitt des Einstellungen-Modus
// (renderMqttExtrasList()).
let lastStandaloneExtrasList = [];

function cardForPrinter(p){
  if(p.type === 'octoprint') return renderOctoPrintCard(p);
  if(p.type === 'formlabs' || p.type === 'formlabs_wash' || p.type === 'formlabs_cure') return renderFormlabsCard(p);
  if(CREALITY_TYPES.includes(p.type)) return renderCrealityCard(p);
  if(p.type === 'ultimaker') return renderUltimakerCard(p);
  return renderBambuCard(p);
}

// v2.4.0: Kachel fuer eine externe RTSP-Kamera - erscheint (seit v2.4.0,
// anstelle des vorherigen gemeinsamen "Kameras"-Knopfs/-Modals) direkt als
// eigenes Grid-Element neben den Drucker-Karten, im jeweils zugewiesenen
// Raum. Zeigt bewusst nur Name + Kamera-Symbol (keine Druckfunktionen).
function cardForCamera(c){
  return `
    <div class="camera-card">
      <div>
        <span class="name">${c.name}</span>
        <span class="type-badge">${t('camera_type_badge')}</span>
      </div>
      <div class="cam-icon" title="${t('tooltip_show_camera')}" onclick="openExternalCam('${c.id}')">${CAM_ICON}</div>
    </div>`;
}

// v2.5.0: Kachel fuer einen eigenstaendigen (nicht an einen Drucker
// gebundenen) MQTT-Sensor/Schalter - erscheint, analog zur Kamera-Kachel,
// direkt als eigenes Grid-Element im jeweils zugewiesenen Raum. Ein
// Schalter zeigt dieselben Ein/Aus-Knoepfe wie im druckergebundenen Fall
// (siehe renderExtras()), nur ueber standaloneExtraCommand() statt
// extraCommand() (anderer, druckerunabhaengiger Endpunkt).
function cardForStandaloneExtra(e){
  if(e.kind === 'switch'){
    return `
      <div class="camera-card">
        <div>
          <span class="name">${e.label}</span>
          <span class="type-badge">${t('switch_type_badge')}</span>
        </div>
        <div>
          <button class="btn-mini" onclick="standaloneExtraCommand('${e.id}','on')">${t('btn_on')}</button>
          <button class="btn-mini off" onclick="standaloneExtraCommand('${e.id}','off')">${t('btn_off')}</button>
        </div>
      </div>`;
  }
  // v2.5.1: Verlaufsdiagramm (Sparkline) auch fuer eigenstaendige Sensoren
  // - dieselbe tempHistory-Infrastruktur wie bei druckergebundenen Extras
  // (renderExtras()), nur unter einem eigenen, druckerunabhaengigen
  // "Pseudo-Drucker"-Schluessel "__standalone__" einsortiert, damit sich
  // eigenstaendige und druckergebundene Sensor-IDs nicht ueberschneiden
  // koennen.
  const raw = e.value;
  const num = (raw === undefined || raw === null || raw === '') ? NaN : Number(raw);
  const isNumeric = Number.isFinite(num);
  if(isNumeric) recordTempHistory('__standalone__', 'extra_' + e.id, num);
  const history = (tempHistory['__standalone__'] && tempHistory['__standalone__']['extra_' + e.id]) || [];
  const val = isNumeric ? formatTemp(num) : ((raw === undefined || raw === null || raw === '') ? '–' : raw);
  // v2.5.6: Sparkline-Farbe wie bei druckergebundenen Extras (siehe
  // extraChip() oben) nach "display" waehlen, statt immer die Default-
  // Farbe (temp-spark/rot) zu nehmen - ein eigenstaendiger Sensor mit
  // "display": "humidity" soll genauso blau sein wie derselbe Sensor,
  // waere er einem Drucker zugeordnet.
  const sparkClass = (e.display === 'humidity') ? 'humidity-spark' : 'temp-spark';
  return `
    <div class="camera-card">
      <div>
        <span class="name">${e.label}</span>
        <span class="type-badge">${t('sensor_type_badge')}</span>
      </div>
      <div><b>${val}${e.unit ? ' ' + e.unit : ''}</b>${isNumeric ? sparklineSvg(history, sparkClass) : ''}</div>
    </div>`;
}

async function refresh(){
  const [printers, groups, cams, standaloneExtras] = await Promise.all([
    fetch('/api/status').then(r => r.json()),
    fetch('/api/groups').then(r => r.json()).catch(() => lastGroupList),
    fetch('/api/rtsp-cameras').then(r => r.json()).catch(() => lastCamsList),
    fetch('/api/standalone_extras').then(r => r.json()).catch(() => lastStandaloneExtrasList)
  ]);
  lastPrinterList = printers;
  lastGroupList = groups;
  lastCamsList = cams;
  lastStandaloneExtrasList = standaloneExtras;
  // v2.6.0: FarmBot-Feld(er) oberhalb der Raeume - eigener, von Raeumen
  // unabhaengiger Abruf (siehe renderFarmbotPanel()/#farmbotPanel).
  refreshFarmbotPanel();
  if(farmbotQueueModalId) refreshFarmbotQueueModal();
  // v2.0.1: haelt den "Druckraum leer"-Knopf live aktuell, falls die
  // Warteschlange gerade offen ist (z. B. der Nutzer wartet darauf, dass
  // ein Bambu-Lab-Drucker fertig wird, ohne das Modal zu schliessen).
  if(queueModalPrinterId) updateQueueSendButtonState();
  const list = document.getElementById('printerList');

  if(printers.length === 0 && cams.length === 0 && standaloneExtras.length === 0){
    list.innerHTML = `<div class="empty-state">
      ${t('empty_no_printers')}
      <div><button class="btn" onclick="enterSettingsMode()">${t('btn_add_printer_empty')}</button></div>
    </div>`;
    return;
  }

  // v2.3.0/v2.4.0/v2.5.0: ohne angelegte Raeume unveraendertes Verhalten
  // (flache Liste, sortiert nach "order", Drucker vor Kameras vor
  // eigenstaendigen Sensoren/Schaltern) - mit Raeumen wird nach Raum
  // gruppiert angezeigt (Drucker, Kameras UND eigenstaendige Sensoren/
  // Schalter koennen alle einem Raum zugewiesen werden), leere Raeume
  // werden im Bedien-Modus nicht angezeigt (siehe Kommentar bei
  // .room-header/.room-group).
  const byOrder = (a, b) => (a.order || 0) - (b.order || 0);
  if(groups.length === 0){
    list.innerHTML = printers.slice().sort(byOrder).map(cardForPrinter).join('') +
                      cams.slice().sort(byOrder).map(cardForCamera).join('') +
                      standaloneExtras.slice().sort(byOrder).map(cardForStandaloneExtra).join('');
    return;
  }
  const printersByGroup = {};
  printers.forEach(p => {
    const gid = p.group_id || '__none__';
    (printersByGroup[gid] = printersByGroup[gid] || []).push(p);
  });
  const camsByGroup = {};
  cams.forEach(c => {
    const gid = c.group_id || '__none__';
    (camsByGroup[gid] = camsByGroup[gid] || []).push(c);
  });
  const standaloneByGroup = {};
  standaloneExtras.forEach(e => {
    const gid = e.group_id || '__none__';
    (standaloneByGroup[gid] = standaloneByGroup[gid] || []).push(e);
  });
  let html = '';
  groups.forEach(g => {
    const pMembers = (printersByGroup[g.id] || []).slice().sort(byOrder);
    const cMembers = (camsByGroup[g.id] || []).slice().sort(byOrder);
    const eMembers = (standaloneByGroup[g.id] || []).slice().sort(byOrder);
    if(pMembers.length === 0 && cMembers.length === 0 && eMembers.length === 0) return;
    html += `<div class="room-header">${g.name}</div>`;
    html += `<div class="room-group">${pMembers.map(cardForPrinter).join('')}${cMembers.map(cardForCamera).join('')}${eMembers.map(cardForStandaloneExtra).join('')}</div>`;
  });
  const pUngrouped = (printersByGroup['__none__'] || []).slice().sort(byOrder);
  const cUngrouped = (camsByGroup['__none__'] || []).slice().sort(byOrder);
  const eUngrouped = (standaloneByGroup['__none__'] || []).slice().sort(byOrder);
  if(pUngrouped.length || cUngrouped.length || eUngrouped.length){
    html += `<div class="room-header">Ohne Raum</div>`;
    html += `<div class="room-group">${pUngrouped.map(cardForPrinter).join('')}${cUngrouped.map(cardForCamera).join('')}${eUngrouped.map(cardForStandaloneExtra).join('')}</div>`;
  }
  list.innerHTML = html;
}

// v2.5.2: Hinweis, wenn die MQTT-Verbindung zu diesem Bambu-Drucker
// gerade nicht steht ("connected": false) - vorher blieben die zuletzt
// empfangenen Duese-/Bett-/Kammer-Werte beim Verbindungsabbruch
// UNVERAENDERT stehen (siehe PrinterConnection._on_disconnect() in
// app.py - setzt bewusst nur "connected", nicht die einzelnen
// Messwerte, zurueck), ohne das irgendwo kenntlich zu machen. Gemeldeter
// Fall: Status-Punkt dauerhaft rot, Temperaturen wirkten trotzdem wie
// "live", weil es sich um eingefrorene alte Werte handelte - die Kamera
// (voellig unabhaengig von dieser MQTT-Verbindung, siehe
// bambu_rtsp_mjpeg_generator()) zeigte parallel ein echtes Live-Bild,
// was den Eindruck "der Drucker ist doch erreichbar" verstaerkte.
function renderBambuCard(p){
  const online = p.connected;
  const pct = p.progress || 0;
  const remMin = formatRemaining(p.remaining_min);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${online ? 'online' : ''}"></span>
          <span class="name">${p.name}</span>
          <span class="ip">${p.ip}</span>
          <span class="type-badge">Bambu Lab</span>
        </div>
        <div class="head-right">
          <span class="state-badge ${stateClass(p.gcode_state)}">${p.gcode_state || 'UNKNOWN'}</span>
          <div class="cam-icon" title="${t('tooltip_show_camera')}" onclick="openCam('${p.id}')">${CAM_ICON}</div>
          <div class="hist-icon" title="${t('tooltip_history')}" onclick="openHistoryModal('${p.id}')">${HIST_ICON}</div>
          ${renderQueueIcon(p)}
        </div>
      </div>
      <div class="card-body">
        <div>
          <div class="field-label" data-i18n="field_current_file">Aktuelle Datei</div>
          <div class="file-name">${p.file_name || '-'} ${remMin ? ' &middot; ' + remMin : ''}</div>

          <div class="field-label">Fortschritt</div>
          <div class="progress-row">
            ${progressThumb(p)}
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
            <div class="progress-pct">${pct}%</div>
            ${abortButtonHtml(p)}
          </div>

          <div class="field-label">Temperaturen</div>
          ${online ? '' : `<div class="hint-text" style="margin-top:0;">
            Nicht verbunden - die folgenden Werte sind die zuletzt bekannten
            ${p.last_update ? '(Stand ' + p.last_update + ')' : ''}, KEINE
            Live-Daten mehr.
          </div>`}
          <div class="temps">
            ${p.bambu_family === 'a1' ? '' : tempChip(p.id, 'chamber', 'Kammer', p.chamber_temp)}
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
        </div>
        <div>
          <div class="ams-title">${t('ams_filament_title')}</div>
          ${renderAms(p.id, p.ams, p.ams_units, p.bambu_family, p.ams_external_spool_active)}
          ${renderDropZone(p.id)}
        </div>
      </div>
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

function renderDropZone(printerId){
  return `
    <div class="drop-zone" id="dz-${printerId}"
         ondragover="dzDragOver(event)"
         ondragleave="dzDragLeave(event)"
         ondrop="dzDrop(event,'${printerId}')">
      Fertig gesclicte .gcode.3mf-Datei hier ablegen zum Drucken
      <div class="dz-hint">${t('dz_hint_developer_mode')}</div>
    </div>`;
}

function dzDragOver(ev){
  ev.preventDefault();
  ev.currentTarget.classList.add('dragover');
}
function dzDragLeave(ev){
  ev.currentTarget.classList.remove('dragover');
}

// Merkt sich Zuordnungs-Modal-Zustand fuer den aktuell offenen Vorgang
let amsModalJobId = null;
let amsModalPrinterId = null;
let amsModalTotalFilaments = 0;

async function dzDrop(ev, printerId){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0) return;
  const file = files[0];

  if(!file.name.toLowerCase().endsWith('.gcode.3mf')){
    showToast('Nur .gcode.3mf-Dateien werden unterstuetzt.', 'err');
    return;
  }

  zone.classList.add('uploading');
  const form = new FormData();
  form.append('file', file);
  try{
    const res = await fetch('/api/printers/' + printerId + '/print/prepare', { method:'POST', body: form });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Vorbereiten des Druckauftrags.', 'err');
      return;
    }
    // MK6 v1.2.0: Drucker war beschaeftigt - Datei wurde automatisch in
    // die Warteschlange gelegt, statt den AMS-Dialog zu oeffnen.
    if(data.mode === 'queued'){
      showToast(queuedToastText(data, 'Datei'), 'ok');
      return;
    }
    openAmsModal(printerId, data);
  } catch(e){
    showToast('Netzwerkfehler beim Hochladen.', 'err');
  } finally {
    zone.classList.remove('uploading');
  }
}

// Grobe Zuordnung Hex-Farbe -> deutscher Farbname (naechster Treffer per
// RGB-Abstand). Eine exakte Farbe laesst sich nicht immer 1:1 in ein Wort
// uebersetzen - das ist eine bewusste, für die Anzeige ausreichende
// Näherung, keine Farbmanagement-Software. Der exakte Hex-Wert bleibt bei
// Bedarf als Tooltip (title-Attribut) abrufbar.
const NAMED_COLORS = [
  ['Schwarz', '000000'], ['Weiss', 'FFFFFF'], ['Grau', '808080'],
  ['Hellgrau', 'D3D3D3'], ['Dunkelgrau', '404040'],
  ['Rot', 'FF0000'], ['Dunkelrot', '8B0000'], ['Rosa', 'FFC0CB'],
  ['Pink', 'FF1493'], ['Magenta', 'FF00FF'],
  ['Orange', 'FFA500'], ['Gelb', 'FFFF00'], ['Hellgelb', 'FFFFE0'],
  ['Braun', '8B4513'], ['Beige', 'F5F5DC'],
  ['Gruen', '008000'], ['Hellgruen', '90EE90'], ['Dunkelgruen', '006400'],
  ['Olivgruen', '808000'],
  ['Tuerkis', '40E0D0'], ['Cyan', '00FFFF'],
  ['Blau', '0000FF'], ['Hellblau', 'ADD8E6'], ['Dunkelblau', '00008B'],
  ['Marineblau', '000080'],
  ['Lila', '800080'], ['Violett', '8A2BE2'],
  ['Gold', 'FFD700'], ['Silber', 'C0C0C0'], ['Kupfer', 'B87333'],
];

function hexToRgb(hex){
  const h = (hex || '').replace('#', '');
  return {
    r: parseInt(h.substring(0, 2), 16) || 0,
    g: parseInt(h.substring(2, 4), 16) || 0,
    b: parseInt(h.substring(4, 6), 16) || 0,
  };
}

// v2.18.0: Farbname jetzt ueber HSV statt "naechster Treffer im RGB-Raum".
// Fehler vorher: gedeckte Brauntoene (z. B. PLA Matte "Dark Brown",
// ca. #7D6556) lagen RGB-seitig naeher an "Grau" (#808080) als an dem
// satten "Braun" (#8B4513) und wurden als Grau angezeigt, obwohl der
// Farbbalken im Dashboard korrekt braun war. Jetzt: erst Neutralton
// (kaum Saettigung) -> Weiss/Grau/Schwarz nach Helligkeit, sonst nach
// Farbwinkel, mit Helligkeits-/Saettigungsstufen; Orange/Rot mit
// niedriger Helligkeit bzw. gedaempfter Saettigung = Braun-Familie.
// Weiterhin nur eine Naeherung fuer die Anzeige (Hex bleibt als Tooltip).
function colorNameFor(hex){
  const c = hexToRgb(hex);
  const r = c.r / 255, g = c.g / 255, b = c.b / 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  const v = mx, sat = mx === 0 ? 0 : d / mx;
  let h = 0;
  if(d > 0){
    if(mx === r) h = ((g - b) / d) % 6;
    else if(mx === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h = (h * 60 + 360) % 360;
  }
  if(v < 0.16) return 'Schwarz';
  if(sat < 0.12){                       // Neutralton
    if(v > 0.93) return 'Weiss';
    if(v > 0.78) return 'Hellgrau';
    if(v > 0.5) return 'Grau';
    return 'Dunkelgrau';
  }
  // Braun-Familie: warme Toene (Rot bis Orange/Gelbbraun) mit gedaempfter
  // Helligkeit oder Saettigung - aber NICHT das satte Dunkelrot (sat > .85).
  const reddish = (h >= 350 || h < 15);
  // helles Rosa (Rot-/Pinktoene mit wenig Saettigung, hell)
  if((reddish || (h >= 320 && h < 350)) && sat < 0.45 && v > 0.8) return 'Rosa';
  const warm = (h >= 355 || h < 50);
  const brownish = reddish ? (sat < 0.78 && v < 0.78)
                           : (sat < 0.85 && (v < 0.78 || sat < 0.5) && !(sat > 0.8 && v > 0.9));
  if(warm && brownish){
    if(v < 0.36) return 'Dunkelbraun';
    if(sat < 0.3 && v > 0.78) return 'Beige';
    if(v > 0.62 && sat < 0.55) return 'Hellbraun';
    return 'Braun';
  }
  if(reddish){
    return v < 0.6 ? 'Dunkelrot' : 'Rot';
  }
  if(h < 42) return (sat < 0.35 && v > 0.85) ? 'Beige' : 'Orange';
  if(h < 68){
    if(v < 0.6) return 'Olivgruen';
    if(sat < 0.35 && v > 0.85) return 'Hellgelb';
    return 'Gelb';
  }
  if(h < 80) return v < 0.6 ? 'Olivgruen' : 'Hellgruen';
  if(h < 165){
    if(v < 0.5) return 'Dunkelgruen';
    if(sat < 0.5 && v > 0.8) return 'Hellgruen';
    return 'Gruen';
  }
  if(h < 195) return sat < 0.5 && v > 0.8 ? 'Hellblau' : 'Tuerkis';
  if(h < 250){
    if(v < 0.6) return 'Dunkelblau';
    if(sat < 0.5 && v > 0.8) return 'Hellblau';
    return 'Blau';
  }
  if(h < 290) return v < 0.5 ? 'Dunkelblau' : (h < 270 ? 'Violett' : 'Lila');
  return (h < 320) ? 'Magenta' : 'Pink';
}

// v2.14.0: Hinweistext, wenn ein Auftrag automatisch in die Warteschlange
// gelegt wurde - je nach Grund ("offline" = Drucker nicht erreichbar,
// sonst beschaeftigt).
function queuedToastText(data, what){
  const why = (data && data.reason === 'offline') ? 'Drucker ist offline' : 'Drucker ist beschaeftigt';
  return why + ' - ' + what + ' wurde in die Warteschlange gelegt.';
}

function openAmsModal(printerId, data){
  amsModalJobId = data.job_id;
  amsModalPrinterId = printerId;
  // WICHTIG (v1.6.2): Anzahl ALLER im Projekt definierten Filamente
  // (nicht nur der hier angezeigten, ggf. gefilterten) - wird beim
  // Zusammenbauen des finalen ams_mapping-Arrays in confirmAmsModal()
  // gebraucht, siehe dortiger Kommentar.
  amsModalTotalFilaments = data.total_filaments || (data.filaments ? data.filaments.length : 0);

  document.getElementById('amsModalFilename').textContent = data.filename;
  resetAmsProgress();
  // v2.11.0: bei jedem neu geoeffneten Dialog zuruecksetzen - sonst
  // wuerde eine fuer einen vorherigen Druck angehakte Checkbox
  // faelschlich fuer den naechsten Druck uebernommen.
  document.getElementById('amsModalTimelapse').checked = false;
  // v2.12.0: ebenfalls bei jedem neu geoeffneten Dialog zuruecksetzen -
  // Standard hier bewusst AN (siehe Kommentar im HTML).
  document.getElementById('amsModalBedLeveling').checked = true;
  // v2.13.0: ebenfalls bei jedem neu geoeffneten Dialog zuruecksetzen -
  // Standard hier bewusst AN (siehe Kommentar im HTML).
  document.getElementById('amsModalFlowCali').checked = true;
  // v2.18.0: Duesenversatz-Kalibrierung - nur bei Mehr-Duesen-Druckern
  // sichtbar, Standard AN (= Befehl unveraendert, siehe _request_print()).
  document.getElementById('amsModalNozzleOffset').checked = true;
  document.getElementById('amsOptNozzle').hidden = !data.multi_nozzle;

  const rows = document.getElementById('amsModalRows');
  if(!data.filaments || data.filaments.length === 0){
    rows.innerHTML = `<div class="hint-text">${t('ams2_no_filaments')}</div>`;
  } else if(!data.ams_trays || data.ams_trays.length === 0){
    rows.innerHTML = `<div class="hint-text">${t('ams2_no_trays')}</div>`
      + data.filaments.map((f, i) => amsRowHtml(f, i, [])).join('');
  } else {
    rows.innerHTML = data.filaments.map((f, i) => amsRowHtml(f, i, data.ams_trays)).join('');
  }

  document.getElementById('amsModal').classList.add('show');
}

// v2.18.0: neue Darstellung - je Filament eine Karte mit antippbaren
// Fach-Kacheln (statt Radio-Buttons + Dropdown). Die Auswahl steht in
// row.dataset.choice (Zahl; -1 = Extern) und startet mit dem Vorschlag aus
// der Datei - dadurch ist die Logik in confirmAmsModal() identisch zu
// vorher ("Vorschlag" = suggested, sonst gewaehltes Fach).
function amsTrayTitle(t){
  const brand = (t.sub_brand || '').trim();
  return brand || t.type || '-';
}

function amsChipHtml(i, value, dotColor, title, sub, remain, isSuggested, isSelected, summary, isEmpty){
  const bar = (remain === null || remain === undefined || remain < 0) ? ''
    : `<div class="ams2-chip-bar"><i style="width:${Math.max(0, Math.min(100, remain))}%"></i></div>`;
  const dot = dotColor ? `<span class="ams2-dot" style="background:#${dotColor}"></span>`
                       : `<span class="ams2-dot" style="background:repeating-linear-gradient(45deg,#2a313b,#2a313b 4px,#1a2027 4px,#1a2027 8px)"></span>`;
  return `<button type="button" class="ams2-chip${isSelected ? ' selected' : ''}${isEmpty ? ' empty' : ''}"${isEmpty ? ' disabled' : ''} data-value="${value}" data-summary="${(summary || title).replace(/"/g, '&quot;')}" onclick="amsPick(${i}, ${value})">
      ${isSuggested ? `<span class="ams2-badge">${t('ams2_suggestion')}</span>` : ''}
      ${dot}
      <span class="ams2-chip-main">
        <div class="ams2-chip-title">${title}</div>
        <div class="ams2-chip-sub">${sub}</div>
        ${bar}
      </span>
    </button>`;
}

function amsRowHtml(filament, i, amsTrays){
  const suggested = (filament.suggested_tray === undefined) ? -1 : filament.suggested_tray;
  const suggestedTray = amsTrays.find(t => t.flat_index === suggested) || null;
  const hasSuggestion = suggested !== -1 && suggestedTray !== null;
  const filamentColorName = colorNameFor(filament.color);
  const filamentHexTitle = '#' + (filament.color || '').toUpperCase();

  // Mehrere physische AMS-Einheiten (v2.10.0): Faecher je Einheit
  // gruppiert mit Kopfzeile, Fach-Nummer = flat_index (unveraendert).
  const distinctUnits = new Set(amsTrays.map(tr => amsUnitIdFromSlot(tr.slot)));
  const showUnit = distinctUnits.size > 1;

  const chips = [];
  if(showUnit){
    groupAmsBySlotUnit(amsTrays).forEach(g => {
      chips.push(`<div class="ams2-unit">${amsUnitLabel(g.unitId)}</div>`);
      g.trays.forEach(tr => chips.push(amsChipHtml(i, tr.flat_index, tr.empty ? '' : tr.color,
        `Fach ${tr.flat_index}`, tr.empty ? t('ams2_empty') : `${amsTrayTitle(tr)} &middot; ${colorNameFor(tr.color)}`, tr.empty ? null : tr.remain,
        tr.flat_index === suggested && hasSuggestion, tr.flat_index === suggested && hasSuggestion,
        `${amsUnitLabel(g.unitId)} \u00b7 Fach ${tr.flat_index} \u00b7 ${amsTrayTitle(tr)}`, !!tr.empty)));
    });
  } else {
    amsTrays.forEach(tr => chips.push(amsChipHtml(i, tr.flat_index, tr.empty ? '' : tr.color,
      `AMS-Fach ${tr.flat_index}`, tr.empty ? t('ams2_empty') : `${amsTrayTitle(tr)} &middot; ${colorNameFor(tr.color)}`, tr.empty ? null : tr.remain,
      tr.flat_index === suggested && hasSuggestion, tr.flat_index === suggested && hasSuggestion,
      `AMS-Fach ${tr.flat_index} \u00b7 ${amsTrayTitle(tr)}`, !!tr.empty)));
  }
  // Extern (Wert -1) immer als letzte Kachel; ausgewaehlt, wenn die Datei
  // keinen passenden AMS-Treffer vorschlaegt.
  chips.push(amsChipHtml(i, -1, '', t('ams2_external'), t('ams2_external_sub'), null, false, !hasSuggestion));

  const chosenText = hasSuggestion
    ? `${showUnit ? amsUnitLabel(amsUnitIdFromSlot(suggestedTray.slot)) + ' &middot; Fach ' : 'AMS-Fach '}${suggestedTray.flat_index} &middot; ${amsTrayTitle(suggestedTray)}`
    : t('ams2_external');
  const note = (!hasSuggestion && amsTrays.length)
    ? `<div class="ams2-note">${t('ams2_no_match')}</div>` : '';

  return `
    <div class="ams-row ams2-card" data-filament-index="${i}" data-true-index="${filament.index}" data-suggested="${suggested}" data-choice="${hasSuggestion ? suggested : -1}">
      <div class="ams2-card-head">
        <div class="ams2-want" title="${filamentHexTitle}">
          <span class="ams2-dot" style="background:#${filament.color}"></span>
          <div>
            <div class="ams2-want-name">Filament ${i + 1}</div>
            <div class="ams2-want-sub">${filament.type || '-'} &middot; ${filamentColorName}</div>
          </div>
        </div>
        <span class="ams2-arrow">&rarr;</span>
        <div class="ams2-chosen" id="ams2-chosen-${i}">${chosenText}</div>
      </div>
      ${note}
      <div class="ams2-chips">${chips.join('')}</div>
    </div>`;
}

// Kachel antippen: Auswahl merken, Markierung + Kurzfassung oben aktualisieren.
function amsPick(i, value){
  const row = document.querySelector(`#amsModalRows .ams-row[data-filament-index="${i}"]`);
  if(!row) return;
  row.dataset.choice = String(value);
  row.querySelectorAll('.ams2-chip').forEach(c => c.classList.toggle('selected', c.dataset.value === String(value)));
  const sel = row.querySelector('.ams2-chip.selected');
  const target = document.getElementById('ams2-chosen-' + i);
  if(sel && target) target.textContent = sel.dataset.summary;
}

function closeAmsModal(){
  document.getElementById('amsModal').classList.remove('show');
  document.getElementById('amsModalRows').innerHTML = '';
  resetAmsProgress();
}

function resetAmsProgress(){
  document.getElementById('amsProgressWrap').style.display = 'none';
  document.getElementById('amsProgressBar').style.width = '0%';
  document.getElementById('amsProgressLabel').textContent = '';
  document.getElementById('amsModalConfirmBtn').disabled = false;
  document.getElementById('amsModalConfirmBtn').textContent = t('btn_start_print');
  document.getElementById('amsModalCancelBtn').disabled = false;
}

function setAmsProgress(percent, label){
  document.getElementById('amsProgressWrap').style.display = 'block';
  document.getElementById('amsProgressBar').style.width = Math.max(0, Math.min(100, percent)) + '%';
  document.getElementById('amsProgressLabel').textContent = label;
}

function formatBytes(n){
  if(n >= 1024 * 1024) return (n / (1024 * 1024)).toFixed(1) + ' MB';
  if(n >= 1024) return (n / 1024).toFixed(0) + ' KB';
  return n + ' B';
}

async function cancelAmsModal(){
  const jobId = amsModalJobId;
  const printerId = amsModalPrinterId;
  closeAmsModal();
  amsModalJobId = null;
  amsModalPrinterId = null;
  amsModalTotalFilaments = 0;
  if(jobId){
    try{ await fetch('/api/printers/' + printerId + '/print/cancel', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({job_id: jobId})
    }); } catch(e){ /* Aufraeumen ist best-effort */ }
  }
}

async function confirmAmsModal(){
  const jobId = amsModalJobId;
  const printerId = amsModalPrinterId;
  if(!jobId) return;

  const rows = document.querySelectorAll('#amsModalRows .ams-row');
  // WICHTIG (v1.6.2 - Bugfix "Zuordnungstabelle des AMS konnte nicht
  // abgerufen werden" bei Mehrfarb-Drucken): Der Drucker erwartet ein
  // ams_mapping-Array, dessen POSITIONEN den originalen Projekt-
  // Filament-IDs entsprechen (aus der .3mf), NICHT die Position in
  // dieser (ggf. gefilterten) Anzeige-Liste. Deshalb wird hier ein
  // VOLLSTAENDIG GROSSES Array (Laenge = amsModalTotalFilaments)
  // gebaut, mit -1 ("extern/manuell") an allen nicht angezeigten
  // Positionen, und jedes angezeigte Filament wird an seiner ECHTEN
  // Position (data-true-index, aus dem Backend uebernommen) einsortiert
  // - nicht an der Position in der Anzeige-Reihenfolge.
  const mapping = new Array(amsModalTotalFilaments || rows.length).fill(-1);
  const usedIdx = [];  // v2.14.0: benutzte Positionen, siehe api_print_confirm()
  rows.forEach(row => {
    const i = row.dataset.filamentIndex;
    const trueIndex = parseInt(row.dataset.trueIndex, 10);
    // v2.18.0: Auswahl kommt aus den Fach-Kacheln (data-choice, Start =
    // Vorschlag aus der Datei); Wert -1 = Extern wie bisher.
    const value = parseInt(row.dataset.choice, 10);
    if(!Number.isNaN(trueIndex) && trueIndex >= 0 && trueIndex < mapping.length){
      mapping[trueIndex] = value;
      usedIdx.push(trueIndex);
    }
  });

  const btn = document.getElementById('amsModalConfirmBtn');
  btn.disabled = true;
  btn.textContent = 'Wird gesendet ...';
  document.getElementById('amsModalCancelBtn').disabled = true;
  setAmsProgress(0, 'Wird gestartet ...');

  // v2.11.0: Zeitraffer-Einstellung aus der Checkbox mitsenden - siehe
  // api_print_confirm()/_request_print() auf Backend-Seite.
  const timelapse = document.getElementById('amsModalTimelapse').checked;
  // v2.12.0: Bettnivelierungs-Einstellung aus der Checkbox mitsenden -
  // siehe api_print_confirm()/_request_print() auf Backend-Seite.
  const bedLeveling = document.getElementById('amsModalBedLeveling').checked;
  // v2.13.0: Fluss-Kalibrierungs-Einstellung aus der Checkbox mitsenden -
  // siehe api_print_confirm()/_request_print() auf Backend-Seite.
  const flowCali = document.getElementById('amsModalFlowCali').checked;
  // v2.18.0: Duesenversatz-Kalibrierung (nur Mehr-Duesen-Drucker; bei
  // ausgeblendeter Option bleibt der Wert true = Befehl unveraendert).
  const nozzleOffsetCali = document.getElementById('amsModalNozzleOffset').checked;

  try{
    const res = await fetch('/api/printers/' + printerId + '/print/confirm', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({job_id: jobId, mapping: mapping, timelapse: timelapse, bed_leveling: bedLeveling, flow_cali: flowCali, nozzle_offset_cali: nozzleOffsetCali, used: usedIdx})
    });
    const data = await res.json();
    if(!res.ok){
      resetAmsProgress();
      showToast(data.error || 'Fehler beim Starten des Druckauftrags.', 'err');
      return;
    }
    await pollAmsProgress(printerId, jobId);
  } catch(e){
    resetAmsProgress();
    showToast('Netzwerkfehler beim Senden.', 'err');
  }
}

async function pollAmsProgress(printerId, jobId){
  while(amsModalJobId === jobId){
    await new Promise(r => setTimeout(r, 400));
    let data;
    try{
      const res = await fetch('/api/printers/' + printerId + '/print/progress/' + jobId);
      if(!res.ok){
        resetAmsProgress();
        showToast('Fortschritt konnte nicht abgefragt werden.', 'err');
        return;
      }
      data = await res.json();
    } catch(e){
      resetAmsProgress();
      showToast('Netzwerkfehler beim Abfragen des Fortschritts.', 'err');
      return;
    }

    if(data.phase === 'uploading'){
      setAmsProgress(data.percent, `Wird auf den Drucker geladen ... ${data.percent}% (${formatBytes(data.sent)} / ${formatBytes(data.total)})`);
    } else if(data.phase === 'done'){
      setAmsProgress(100, 'Fertig.');
      const ams = data.ams;
      if(ams && ams.total > 0){
        showToast(`Druckauftrag gesendet (${ams.matched}/${ams.total} Filamente AMS-zugeordnet).`, 'ok');
      } else {
        showToast('Druckauftrag gesendet (ohne AMS-Zuordnung).', 'ok');
      }
      amsModalJobId = null;
      amsModalPrinterId = null;
      amsModalTotalFilaments = 0;
      closeAmsModal();
      return;
    } else if(data.phase === 'error'){
      resetAmsProgress();
      showToast(data.error || 'Fehler beim Senden des Druckauftrags.', 'err');
      // Modal + Job bleiben erhalten - "Drucken starten" erneut moeglich,
      // ohne die Datei nochmal hochladen oder die Zuordnung neu waehlen
      // zu muessen (siehe DashboardApp.start_confirm_print_job()).
      return;
    }
  }
}

// Toasts: unabhaengig vom alle 2,5s neu gerenderten Drucker-Grid, damit
// Erfolgs-/Fehlermeldungen nicht durch refresh() sofort wieder
// verschwinden.
function showToast(message, kind){
  const container = document.getElementById('toastContainer');
  const el = document.createElement('div');
  el.className = 'toast ' + (kind === 'err' ? 'err' : 'ok');
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 7000);
}

function renderOctoPrintCard(p){
  const online = p.connected;
  const pct = p.progress || 0;
  const remMin = formatRemaining(p.remaining_min);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${online ? 'online' : ''}"></span>
          <span class="name">${p.name}</span>
          <span class="ip">${p.ip}</span>
          <span class="type-badge">OctoPrint</span>
        </div>
        <div class="head-right">
          <span class="state-badge ${stateClass(p.gcode_state)}">${p.gcode_state || 'UNKNOWN'}</span>
          <div class="cam-icon" title="${t('tooltip_show_camera')}" onclick="openCam('${p.id}')">${CAM_ICON}</div>
          <div class="hist-icon" title="${t('tooltip_history')}" onclick="openHistoryModal('${p.id}')">${HIST_ICON}</div>
        </div>
      </div>
      <div class="card-body">
        <div>
          <div class="field-label" data-i18n="field_current_file">Aktuelle Datei</div>
          <div class="file-name">${p.file_name || '-'} ${remMin ? ' &middot; ' + remMin : ''}</div>

          <div class="field-label">Fortschritt</div>
          <div class="progress-row">
            ${progressThumb(p)}
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
            <div class="progress-pct">${pct}%</div>
            ${abortButtonHtml(p)}
          </div>

          <div class="field-label">Temperaturen</div>
          <div class="temps">
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
          ${p.error ? `<div class="error-hint">${p.error}</div>` : ''}
        </div>
        <div>
          <div class="field-label">Hinweis</div>
          <div class="hint-text" style="margin:0;">${t('hint_octoprint_no_chamber')}</div>
        </div>
      </div>
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

function renderCrealityCard(p){
  const online = p.connected;
  const pct = p.progress || 0;
  const label = CREALITY_LABELS[p.type] || 'Creality (Klipper)';
  const hasChamber = (p.chamber_temp !== undefined && p.chamber_temp !== null);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${online ? 'online' : ''}"></span>
          <span class="name">${p.name}</span>
          <span class="ip">${p.ip}</span>
          <span class="type-badge">${label}</span>
        </div>
        <div class="head-right">
          <span class="state-badge ${stateClass(p.gcode_state)}">${p.gcode_state || 'UNKNOWN'}</span>
          <div class="cam-icon" title="${t('tooltip_show_camera')}" onclick="openCam('${p.id}')">${CAM_ICON}</div>
          <div class="hist-icon" title="${t('tooltip_history')}" onclick="openHistoryModal('${p.id}')">${HIST_ICON}</div>
        </div>
      </div>
      <div class="card-body">
        <div>
          <div class="field-label" data-i18n="field_current_file">Aktuelle Datei</div>
          <div class="file-name">${p.file_name || '-'}</div>

          <div class="field-label">Fortschritt</div>
          <div class="progress-row">
            ${progressThumb(p)}
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
            <div class="progress-pct">${pct}%</div>
            ${abortButtonHtml(p)}
          </div>

          <div class="field-label">Temperaturen</div>
          <div class="temps">
            ${hasChamber ? tempChip(p.id, 'chamber', 'Kammer', p.chamber_temp) : ''}
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
          ${p.error ? `<div class="error-hint">${p.error}</div>` : ''}
        </div>
        <div>
          <div class="field-label">Hinweis</div>
          <div class="hint-text" style="margin:0;">${t('hint_creality_chamber')}</div>
        </div>
      </div>
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

function renderUltimakerCard(p){
  const online = p.connected;
  const pct = p.progress || 0;
  const remMin = formatRemaining(p.remaining_min);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${online ? 'online' : ''}"></span>
          <span class="name">${p.name}</span>
          <span class="ip">${p.ip}</span>
          <span class="type-badge">Ultimaker</span>
        </div>
        <div class="head-right">
          <span class="state-badge ${stateClass(p.gcode_state)}">${p.gcode_state || 'UNKNOWN'}</span>
          <div class="cam-icon" title="${t('tooltip_show_camera')}" onclick="openCam('${p.id}')">${CAM_ICON}</div>
          <div class="hist-icon" title="${t('tooltip_history')}" onclick="openHistoryModal('${p.id}')">${HIST_ICON}</div>
          ${renderQueueIcon(p)}
        </div>
      </div>
      <div class="card-body">
        <div>
          <div class="field-label" data-i18n="field_current_file">Aktuelle Datei</div>
          <div class="file-name">${p.file_name || '-'} ${remMin ? ' &middot; ' + remMin : ''}</div>

          <div class="field-label">Fortschritt</div>
          <div class="progress-row">
            ${progressThumb(p)}
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
            <div class="progress-pct">${pct}%</div>
            ${abortButtonHtml(p)}
          </div>

          <div class="field-label">Temperaturen</div>
          <div class="temps">
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
          ${p.error ? `<div class="error-hint">${p.error}</div>` : ''}
        </div>
        <div>
          <div class="field-label">Druckauftrag senden</div>
          ${renderUltimakerDropZone(p.id, !!p.ultimaker_paired)}
          <div class="hint-text" style="margin-top:8px;">${t('hint_ultimaker_no_chamber')}</div>
        </div>
      </div>
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

function renderUltimakerDropZone(printerId, paired){
  if(!paired){
    return `
      <div class="drop-zone dz-disabled">
        Kopplung mit dem Drucker erforderlich, bevor Druckauftraege
        gesendet werden koennen.
        <div class="dz-hint">
          <button type="button" class="btn-mini" onclick="pairUltimaker('${printerId}')">Jetzt koppeln</button>
        </div>
      </div>`;
  }
  return `
    <div class="drop-zone" id="dz-${printerId}"
         ondragover="dzDragOver(event)"
         ondragleave="dzDragLeave(event)"
         ondrop="dzDropUltimaker(event,'${printerId}')">
      Fertig gesclicte .gcode-Datei hier ablegen zum Drucken
      <div class="dz-hint">${t('dz_hint_cura_export')}</div>
    </div>`;
}

async function pairUltimaker(printerId){
  showToast('Kopplungsanfrage gesendet - bitte am Drucker-Display bestaetigen...', 'ok');
  try{
    const res = await fetch('/api/printers/' + printerId + '/ultimaker/pair/start', { method: 'POST' });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Kopplungsanfrage fehlgeschlagen.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler bei der Kopplungsanfrage.', 'err');
    return;
  }

  // Server-seitiges Zeitlimit liegt bei 120s - hier etwas grosszuegiger,
  // damit ein knapp verpasster letzter Poll nicht faelschlich als
  // Netzwerkfehler statt als Ablauf gemeldet wird.
  const deadline = Date.now() + 130000;
  while(Date.now() < deadline){
    await new Promise(r => setTimeout(r, 2000));
    try{
      const res = await fetch('/api/printers/' + printerId + '/ultimaker/pair/status');
      const data = await res.json();
      if(!res.ok){
        showToast(data.error || 'Kopplung fehlgeschlagen.', 'err');
        return;
      }
      if(data.status === 'authorized'){
        showToast('Kopplung erfolgreich - Druckauftraege koennen jetzt gesendet werden.', 'ok');
        refresh();
        return;
      }
      if(data.status === 'unauthorized'){
        showToast('Kopplung am Drucker-Display abgelehnt.', 'err');
        return;
      }
      // status === 'pending' -> weiter warten
    } catch(e){
      showToast('Netzwerkfehler beim Pruefen der Kopplung.', 'err');
      return;
    }
  }
  showToast('Kopplung abgelaufen (keine Bestaetigung am Display) - bitte erneut versuchen.', 'err');
}

async function dzDropUltimaker(ev, printerId){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0) return;
  const file = files[0];

  if(!file.name.toLowerCase().endsWith('.gcode')){
    showToast('Nur fertig gesclicte .gcode-Dateien werden unterstuetzt.', 'err');
    return;
  }

  zone.classList.add('uploading');
  const form = new FormData();
  form.append('file', file);
  let jobId = null;
  try{
    const res = await fetch('/api/printers/' + printerId + '/ultimaker/print', { method: 'POST', body: form });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Senden des Druckauftrags.', 'err');
      zone.classList.remove('uploading');
      return;
    }
    // MK6 v1.2.0: Drucker war beschaeftigt - Datei wurde automatisch in
    // die Warteschlange gelegt, statt sofort gedruckt zu werden.
    if(data.mode === 'queued'){
      showToast(queuedToastText(data, 'Datei'), 'ok');
      zone.classList.remove('uploading');
      return;
    }
    jobId = data.job_id;
  } catch(e){
    showToast('Netzwerkfehler beim Hochladen.', 'err');
    zone.classList.remove('uploading');
    return;
  }
  await pollUltimakerProgress(printerId, jobId, zone);
}

async function pollUltimakerProgress(printerId, jobId, zone){
  while(true){
    await new Promise(r => setTimeout(r, 400));
    let data;
    try{
      const res = await fetch('/api/printers/' + printerId + '/print/progress/' + jobId);
      if(!res.ok) break;
      data = await res.json();
    } catch(e){
      break;
    }
    if(data.phase === 'error'){
      showToast(data.error || 'Fehler beim Senden des Druckauftrags.', 'err');
      break;
    }
    if(data.phase === 'done'){
      showToast('Druckauftrag gesendet.', 'ok');
      break;
    }
  }
  zone.classList.remove('uploading');
}

function renderFormlabsCard(p){
  const online = p.connected;
  const pct = p.progress || 0;
  const labels = FL_LABELS[p.type] || FL_LABELS.formlabs;
  // v2.2.16: Formlabs hat (anders als Bambu/OctoPrint/Creality/Ultimaker)
  // von Haus aus KEINE eigene Temperaturen-Zeile - wird nur eingeblendet,
  // wenn tatsaechlich mindestens ein MQTT-Extra-Sensor mit "display":
  // "temperature"/"humidity" an diesem Drucker haengt (sonst leere
  // Ueberschrift ohne Inhalt).
  const extraTemps = extraTempChips(p.id, p.extras);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${online ? 'online' : ''}"></span>
          <span class="name">${p.name}</span>
          <span class="ip">${p.ip}</span>
          <span class="type-badge">${labels.badge}</span>
        </div>
        <div class="head-right">
          <span class="state-badge ${stateClass(p.device_status)}">${p.device_status || 'UNKNOWN'}</span>
          <div class="hist-icon" title="${t('tooltip_history')}" onclick="openHistoryModal('${p.id}')">${HIST_ICON}</div>
        </div>
      </div>
      <div class="card-body single-col">
        <div>
          <div class="field-label">${labels.file}</div>
          <div class="file-name">${p.file_name || '-'}</div>

          <div class="field-label">Fortschritt</div>
          <div class="progress-row">
            ${progressThumb(p)}
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
            <div class="progress-pct">${pct}%</div>
          </div>

          ${labels.showMaterial ? `
          <div class="field-label">Geladenes Harz / Material</div>
          <div class="file-name">${p.material || '-'}</div>
          ` : ''}

          ${extraTemps ? `
          <div class="field-label">Temperaturen</div>
          <div class="temps">${extraTemps}</div>
          ` : ''}

          ${p.error ? `<div class="error-hint">${p.error}</div>` : ''}
        </div>
      </div>
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

async function loadVersion(){
  try{
    const res = await fetch('/api/version');
    const data = await res.json();
    document.getElementById('verBadge').textContent = 'v' + data.version;
  } catch(e){ /* Version ist rein informativ - Fehler hier ignorieren */ }
}

// v2.14.0: Update-Button. Beim Laden wird still geprueft (Button hebt sich
// hervor, wenn eine neuere Version im GitHub-Repo liegt); Klick = pruefen,
// bei neuer Version nach Rueckfrage installieren, danach warten bis das
// Dashboard neu gestartet ist und Seite neu laden.
let updateInfo = null;
function updReasonText(info){
  if(info.reason === 'release_pending') return t('upd_release_pending', {v: info.latest});
  if(info.reason === 'platform') return t('upd_platform', {v: info.latest});
  return '';
}
async function checkUpdateSilent(){
  try{
    const res = await fetch('/api/update/check');
    if(!res.ok) return;
    updateInfo = await res.json();
    const btn = document.getElementById('updateBtn');
    if(btn) btn.classList.toggle('has-update', !!(updateInfo.available && updateInfo.can_update));
    const st = document.getElementById('updateStatusText');
    if(st) st.textContent = updateInfo.available ? t('upd_available', {latest: updateInfo.latest, cur: updateInfo.current}) : '';
  } catch(e){ /* offline/GitHub nicht erreichbar - ignorieren */ }
}
async function updateClick(){
  const btn = document.getElementById('updateBtn');
  btn.disabled = true;
  try{
    const res = await fetch('/api/update/check');
    const info = await res.json();
    if(!res.ok){ showToast(t('upd_check_failed') + ' ' + (info.error || ''), 'err'); return; }
    updateInfo = info;
    if(!info.available){ showToast(t('upd_up_to_date', {v: info.current}), 'ok'); return; }
    if(!info.can_update){ showToast(updReasonText(info), 'err'); return; }
    if(!confirm(t('upd_confirm', {cur: info.current, latest: info.latest}))) return;
    showToast(t('upd_installing'), 'ok');
    const r2 = await fetch('/api/update/apply', {method:'POST'});
    if(!r2.ok){ showToast(t('upd_failed'), 'err'); return; }
    // Status pollen (EXE-Download kann dauern), danach auf Neustart warten
    let tries = 0, newVer = info.latest, restarting = false;
    const wait = async () => {
      tries++;
      try{
        if(!restarting){
          const s = await fetch('/api/update/status', {cache:'no-store'});
          if(s.ok){
            const j = await s.json();
            if(j.state === 'error'){ showToast(t('upd_failed') + ' ' + (j.message || ''), 'err'); return; }
            if(j.state === 'restarting'){ restarting = true; if(j.version) newVer = j.version; showToast(t('upd_restarting', {v: newVer}), 'ok'); }
          }
        } else {
          const v = await fetch('/api/version', {cache:'no-store'});
          if(v.ok){ const j = await v.json(); if(j.version === newVer){ location.reload(); return; } }
        }
      } catch(e){ restarting = true; /* Server gerade weg = Neustart laeuft */ }
      if(tries < 400) setTimeout(wait, restarting ? 1500 : 2000);
      else showToast(t('upd_manual_restart'), 'err');
    };
    setTimeout(wait, 2000);
  } catch(e){
    showToast(t('upd_check_failed') + ' ' + e, 'err');
  } finally {
    btn.disabled = false;
  }
}

// v2.32.0: Speicherort der Druckdateien
let storInfo = null, storBrowsePath = '', storBrowseParent = null, storPollTimer = null;
async function storageRefresh(){
  try{ storInfo = await fetch('/api/storage', {cache:'no-store'}).then(r => r.json()); }catch(e){ return; }
  const inp = document.getElementById('storDirInput');
  if(inp && document.activeElement !== inp) inp.value = storInfo.effective || '';
  if(inp) inp.placeholder = storInfo.default || '';
  const info = document.getElementById('storInfo');
  if(info) info.textContent = t('stor_current') + ' ' + storInfo.effective + (storInfo.is_default ? ' (' + t('stor_default_tag') + ')' : '')
    + ' \u2013 ' + t('stor_size', {n: storInfo.files, s: formatBytes(storInfo.bytes)});
  const st = storInfo.status || {};
  if(st.state === 'running') storageShowProgress(st);
}
function storageShowProgress(st){
  const bar = document.getElementById('storBar'), fill = document.getElementById('storBarFill'), txt = document.getElementById('storStatus');
  const b = document.getElementById('storApplyBtn');
  if(b) b.disabled = true;
  bar.style.display = '';
  const pct = st.total_bytes ? Math.min(99, Math.round(100 * st.done_bytes / st.total_bytes)) : 50;
  fill.style.width = pct + '%';
  txt.textContent = st.phase === 'finish' ? t('stor_finishing')
    : t('stor_moving', {a: st.done_files, b: st.total_files, s: formatBytes(st.done_bytes), p: formatBytes(st.total_bytes)});
  if(!storPollTimer) storPollTimer = setInterval(storagePoll, 1000);
}
async function storagePoll(){
  let d;
  try{ d = await fetch('/api/storage', {cache:'no-store'}).then(r => r.json()); }catch(e){ return; }
  const st = d.status || {};
  if(st.state === 'running'){ storageShowProgress(st); return; }
  clearInterval(storPollTimer); storPollTimer = null;
  const b = document.getElementById('storApplyBtn'); if(b) b.disabled = false;
  document.getElementById('storBar').style.display = 'none';
  const txt = document.getElementById('storStatus');
  if(st.state === 'error'){
    txt.textContent = '';
    showToast((st.message || t('stor_failed')) + (st.errors && st.errors.length ? ' ' + st.errors[0] : ''), 'err');
  } else if(st.state === 'done'){
    txt.textContent = t('stor_done');
    showToast(t('stor_done'), 'ok');
  }
  storageRefresh();
}
function storageReset(){
  document.getElementById('storDirInput').value = (storInfo && storInfo.default) || '';
}
async function storageApply(){
  const inp = document.getElementById('storDirInput');
  const path = inp.value.trim();
  const move = document.getElementById('storMove').checked;
  if(!path){ showToast(t('stor_need_path'), 'err'); return; }
  if(storInfo && path === storInfo.effective){ showToast(t('stor_same'), 'err'); return; }
  if(!confirm(t(move ? 'stor_confirm_move' : 'stor_confirm_switch', {p: path}))) return;
  let res, data;
  try{
    res = await fetch('/api/storage/apply', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({path, move})});
    data = await res.json().catch(() => ({}));
  }catch(e){ showToast(t('stor_failed'), 'err'); return; }
  if(!res.ok){ showToast(data.error || t('stor_failed'), 'err'); return; }
  if(move){ storageShowProgress(data.status || {state:'running', phase:'copy', done_files:0, total_files:0, done_bytes:0, total_bytes:0}); }
  else { showToast(t('stor_switched'), 'ok'); storageRefresh(); }
}
function storageBrowseOpen(){
  document.getElementById('storModal').classList.add('show');
  storageBrowse(document.getElementById('storDirInput').value.trim());
}
async function storageBrowse(path){
  const err = document.getElementById('storModalError');
  err.style.display = 'none';
  let res, d;
  try{
    res = await fetch('/api/storage/browse?path=' + encodeURIComponent(path || ''));
    d = await res.json();
  }catch(e){ err.textContent = t('stor_failed'); err.style.display = 'block'; return; }
  if(!res.ok){ err.textContent = d.error || t('stor_failed'); err.style.display = 'block'; return; }
  storBrowsePath = d.path; storBrowseParent = d.parent;
  document.getElementById('storPathInput').value = d.path;
  document.getElementById('storUpBtn').disabled = !d.parent;
  document.getElementById('storWritable').textContent = d.writable ? '' : t('stor_not_writable');
  const roots = document.getElementById('storRoots'); roots.innerHTML = '';
  (d.roots || []).forEach(r => {
    const b = document.createElement('button'); b.className = 'btn btn-ghost'; b.textContent = r;
    b.onclick = () => storageBrowse(r); roots.appendChild(b);
  });
  const list = document.getElementById('storDirList'); list.innerHTML = '';
  if(!d.dirs.length){ const e = document.createElement('div'); e.className = 'stor-empty'; e.textContent = t('stor_empty'); list.appendChild(e); }
  d.dirs.forEach(n => {
    const el = document.createElement('div'); el.className = 'stor-item'; el.textContent = '\uD83D\uDCC1 ' + n;
    el.onclick = () => storageBrowse(d.path.replace(/[\\/]+$/, '') + d.sep + n);
    list.appendChild(el);
  });
}
function storageBrowseUp(){ if(storBrowseParent) storageBrowse(storBrowseParent); }
async function storageMkdir(){
  const name = prompt(t('stor_newfolder_prompt'));
  if(!name) return;
  let res, d;
  try{
    res = await fetch('/api/storage/mkdir', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({parent: storBrowsePath, name})});
    d = await res.json().catch(() => ({}));
  }catch(e){ showToast(t('stor_failed'), 'err'); return; }
  if(!res.ok){ showToast(d.error || t('stor_failed'), 'err'); return; }
  storageBrowse(d.path);
}
function storagePick(){
  document.getElementById('storDirInput').value = storBrowsePath;
  document.getElementById('storModal').classList.remove('show');
}

// v2.31.0: Dienst neu starten - wartet, bis der Server mit anderer Boot-ID wieder antwortet, und laedt die Seite neu.
async function restartClick(){
  if(!confirm(t('restart_confirm'))) return;
  const btn = document.getElementById('restartBtn'), st = document.getElementById('restartStatusText');
  btn.disabled = true;
  let boot = null;
  try{ const v = await fetch('/api/version', {cache:'no-store'}).then(r => r.json()); boot = v.boot; }catch(e){}
  try{
    const r = await fetch('/api/restart', {method:'POST'});
    if(!r.ok){ showToast(t('restart_failed'), 'err'); btn.disabled = false; return; }
  }catch(e){ showToast(t('restart_failed'), 'err'); btn.disabled = false; return; }
  showToast(t('restart_running'), 'ok'); if(st) st.textContent = t('restart_running');
  let tries = 0, down = false;
  const wait = async () => {
    tries++;
    try{
      const v = await fetch('/api/version', {cache:'no-store'});
      if(v.ok){ const j = await v.json(); if((boot && j.boot !== boot) || (!boot && down)){ location.reload(); return; } }
    }catch(e){ down = true; }
    if(tries < 200) setTimeout(wait, 1500);
    else { showToast(t('upd_manual_restart'), 'err'); btn.disabled = false; if(st) st.textContent = ''; }
  };
  setTimeout(wait, 2500);
}

// v2.15.0: Log-Anzeige (Einstellungen). Pollt /api/log nur, solange der
// Einstellungen-Modus offen ist.
let logLast = 0, logTimer = null;
async function pollLog(){
  try{
    const res = await fetch('/api/log?since=' + logLast, {cache:'no-store'});
    if(!res.ok) return;
    const d = await res.json();
    const box = document.getElementById('logBox');
    if(d.last < logLast){ box.textContent = ''; }   // Server neu gestartet/geleert
    if(d.lines.length){
      box.textContent += (box.textContent ? '\n' : '') + d.lines.map(l => l.t + '  ' + l.text).join('\n');
      const all = box.textContent.split('\n');
      if(all.length > 1500) box.textContent = all.slice(-1500).join('\n');
      const as = document.getElementById('logAutoScroll');
      if(as && as.checked) box.scrollTop = box.scrollHeight;
    }
    logLast = d.last;
  } catch(e){}
}
function startLogPolling(){ if(logTimer) return; pollLog(); logTimer = setInterval(pollLog, 2000); }
function stopLogPolling(){ if(logTimer){ clearInterval(logTimer); logTimer = null; } }
async function clearLog(){
  try{ await fetch('/api/log/clear', {method:'POST'}); } catch(e){}
  document.getElementById('logBox').textContent = '';
  logLast = 0;
}
async function copyLog(){
  const txt = document.getElementById('logBox').textContent;
  try{ await navigator.clipboard.writeText(txt); showToast(t('log_copied'), 'ok'); }
  catch(e){
    const r = document.createRange(); r.selectNodeContents(document.getElementById('logBox'));
    const sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
    showToast(t('log_copy_select'), 'ok');
  }
}

// v2.16.0: globale Warteschlange (Einstellungen)
async function refreshGlobalQueueSection(){
  const cb = document.getElementById('globalQueueToggle');
  const why = document.getElementById('globalQueueReason');
  if(!cb) return;
  try{
    const d = await fetch('/api/global_queue', {cache:'no-store'}).then(r => r.json());
    cb.checked = !!d.enabled;
    cb.disabled = !d.eligible;                       // ausgegraut, wenn nicht moeglich
    cb.parentElement.style.opacity = d.eligible ? '1' : '0.5';
    why.textContent = d.eligible ? '' : t('gq_reason_' + d.reason);
  } catch(e){}
}
async function toggleGlobalQueue(cb){
  try{
    const res = await fetch('/api/global_queue', {method:'POST', headers:{'Content-Type':'application/json'},
                                                   body: JSON.stringify({enabled: cb.checked})});
    const d = await res.json();
    if(!res.ok){ showToast(d.error || t('upd_failed'), 'err'); }
    else showToast(t(d.enabled ? 'gq_enabled_toast' : 'gq_disabled_toast'), 'ok');
  } catch(e){ showToast(String(e), 'err'); }
  refreshGlobalQueueSection();
  refresh();
}

// MK6: Kartenlayout 1/2/3/4-spaltig (4 seit v2.4.0), Auswahl wird lokal im
// Browser gemerkt (localStorage) - reine Anzeige-Praeferenz, kein Server-/
// config.json-Zustand, da jeder Nutzer/Browser sein eigenes Layout haben kann.
function getLayoutCols(){
  try{
    const v = parseInt(localStorage.getItem('dashboardLayoutCols'), 10);
    return [1,2,3,4].includes(v) ? v : 1;
  } catch(e){ return 1; }
}
function setLayoutCols(cols){
  const list = document.getElementById('printerList');
  list.classList.remove('cols-2','cols-3','cols-4');
  if(cols === 2) list.classList.add('cols-2');
  if(cols === 3) list.classList.add('cols-3');
  if(cols === 4) list.classList.add('cols-4');
  document.querySelectorAll('.layout-btn').forEach(b=>{
    b.classList.toggle('active', parseInt(b.dataset.cols,10) === cols);
  });
  try{ localStorage.setItem('dashboardLayoutCols', String(cols)); } catch(e){ /* z.B. privater Modus - Auswahl bleibt dann nur fuer diese Sitzung aktiv */ }
}

// v2.4.0: kein gemeinsames Kameras-Modal mehr - externe RTSP-Kameras
// erscheinen als eigene Kachel (siehe cardForCamera()); die Anzeige selbst
// laeuft weiterhin ueber dasselbe Kamera-Modal wie die Drucker-Kamera
// (openCamUrl()).
function openExternalCam(camId){
  openCamUrl('/camera/rtsp/' + camId + '?_=' + Date.now());
}

// ----------------------------------------------------------------------
// v2.3.0: Einstellungen-Modus - Drucker-/Raum-/Kamera-Verwaltung sowie
// Verlaufs-Einstellung. Siehe #settingsPanel-Markup sowie die Backend-
// Routen /api/groups, /api/rtsp-cameras, /api/printers/reorder,
// /api/printers/<id>/group, /api/settings.
// ----------------------------------------------------------------------
let settingsMode = false;


// ======================================================================
// v2.19.0: Material-Reiter (Bestand / Datenbank / Vergleich)
// v2.20.0: eigene Materialien, Rollen-Lagerbestand, Nachbestellliste
// Datenquellen: siehe MATERIAL_DB im Backend. Vorschaubilder sind
// generierte Spulen-Illustrationen (matSpoolSvg), keine Produktfotos.
// ======================================================================
let matDb = null, matStock = {items:[], fav_lines:[], custom_lines:[]}, matView = 'stock';
let matCmp = [null, null], matQ = '', matFam = '', matBrand = '', matGid = 0, matOpen = {}, matForm = null;
const MAT_PROPS = [
  ['tm','mat_p_tm','°C',null],['tg','mat_p_tg','°C',null],['vicat','mat_p_vicat','°C','max'],
  ['hdt','mat_p_hdt','°C','max'],['dens','mat_p_dens','g/cm³',null],['shore','mat_p_shore','',null],
  ['ts','mat_p_ts','MPa','max'],
  ['el','mat_p_el','%','max'],['em','mat_p_em','MPa','max'],['fs','mat_p_fs','MPa','max'],
  ['imp','mat_p_imp','kJ/m²','max'],['noz','mat_p_noz','°C',null],['bed','mat_p_bed','°C',null],
  ['dry','mat_p_dry','',null],['hard','mat_p_hard','',null],['enc','mat_p_enc','',null]
];
const MAT_NUM_KEYS = ['tm','tg','vicat','hdt','dens','ts','el','em','fs','imp'];
const MAT_TAGS = ['matte','silk','multicolor','tough','metal','sparkle','marble','foaming','wood','glow','translucent','cf','gf','abrasive','solvent','uv','hightemp','flame','flex','hygro','soluble','support'];
function matEsc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function matJa(s){ return JSON.stringify(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
function matAllLines(){ return (matDb ? matDb.lines : []).concat(matStock.custom_lines || []); }
function matHas(line, color){ return matStock.items.some(i => i.line === line && i.color === color); }
function matItem(line, color){ return matStock.items.find(i => i.line === line && i.color === color); }
function matLine(id){ return matAllLines().find(l => l.id === id); }
function matFmt(l, k){
  const v = l.props[k];
  if(v === undefined || v === null || v === '') return '';
  if(k === 'noz' || k === 'bed') return v[0] + ' – ' + v[1] + ' °C';
  if(k === 'dry') return v[0] + ' °C / ' + v[1] + ' h';
  if(k === 'hard') return t('mat_hard_' + v);
  if(k === 'enc') return t('mat_enc_' + v);
  const unit = MAT_PROPS.find(p => p[0] === k)[2];
  return (v + ' ' + unit).trim();
}
function matSpoolSvg(hexes, tags, isClear){
  const id = 'mg' + (++matGid);
  const hx = (hexes && hexes.length) ? hexes.map(h => '#' + h) : null;
  let fill;
  if(!hx) fill = '#3a4250';
  else if(hx.length === 1) fill = hx[0];
  else fill = 'url(#' + id + 'g)';
  const stops = hx && hx.length > 1 ? hx.map((h,i) => '<stop offset="' + Math.round(i*100/(hx.length-1)) + '%" stop-color="' + h + '"/>').join('') : '';
  const shiny = tags.some(x => ['silk','metal','sparkle','marble'].includes(x));
  const clear = tags.includes('translucent') || isClear;
  const glow = tags.includes('glow');
  let s = '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">';
  s += '<defs>' + (stops ? '<linearGradient id="' + id + 'g" x1="0" y1="0" x2="1" y2="1">' + stops + '</linearGradient>' : '')
     + '<linearGradient id="' + id + 's" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".45" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".25"/></linearGradient></defs>';
  s += '<circle cx="32" cy="32" r="30" fill="#20252c" stroke="' + (glow ? '#7dff9a' : '#3a4250') + '" stroke-width="' + (glow ? 2.5 : 1.5) + '"/>';
  s += '<circle cx="32" cy="32" r="24" fill="' + fill + '"' + (clear ? ' fill-opacity=".55"' : '') + '/>';
  if(shiny) s += '<circle cx="32" cy="32" r="24" fill="url(#' + id + 's)"/>';
  if(tags.includes('sparkle')) s += '<g fill="#fff" fill-opacity=".8"><circle cx="20" cy="22" r="1"/><circle cx="40" cy="16" r="1.2"/><circle cx="46" cy="38" r="1"/><circle cx="26" cy="44" r="1.1"/><circle cx="36" cy="30" r=".8"/></g>';
  s += '<circle cx="32" cy="32" r="9" fill="#12151a" stroke="#3a4250"/><circle cx="32" cy="32" r="3" fill="#0a0c0f"/>';
  if(!hx) s += '<text x="32" y="38" text-anchor="middle" font-size="18" fill="#8891a0">?</text>';
  return s + '</svg>';
}
function matSaveStock(){
  return fetch('/api/materials/stock', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(matStock)})
    .then(r => r.json()).then(d => { if(d && d.items) matStock = d; }).catch(() => {});
}
function showMainTab(name){
  const matOpenNow = document.getElementById('materialPanel').style.display === 'block';
  const farmOpenNow = document.getElementById('farmPanel').style.display === 'block';
  if(settingsMode) exitSettingsMode();
  if(name === 'material'){
    if(farmOpenNow) closeFarm();
    if(!matOpenNow) openMaterial();
  } else if(name === 'farm'){
    if(matOpenNow) closeMaterial();
    if(!farmOpenNow) openFarm();
  } else {
    if(matOpenNow) closeMaterial();
    if(farmOpenNow) closeFarm();
  }
}

// ---------- v2.24.0: aktuell im AMS eingelegte Rollen (aus /api/status) im Materiallager ----------
let matLoaded = {rows:[], sig:'', nPrn:0, nRolls:0}, matLoadedTimer = null;
function matNormName(x){ return String(x || '').toLowerCase().replace(/^bambu\s*(lab)?\s*/, '').replace(/[^a-z0-9+]+/g, ' ').trim(); }
function matRgb(h){ h = String(h || '').replace('#', ''); return /^[0-9a-fA-F]{6}/.test(h) ? [0,2,4].map(i => parseInt(h.substr(i, 2), 16)) : null; }
function matDist(a, b){ return Math.sqrt((a[0]-b[0])**2 + (a[1]-b[1])**2 + (a[2]-b[2])**2); }
function matFindLineFor(type, sub){
  const ls = matAllLines(), ns = matNormName(sub);
  if(ns){
    let l = ls.find(x => matNormName(x.id) === ns);
    if(l) return l;
    l = ls.find(x => { const n = matNormName(x.id); return n.length >= 5 && (ns.endsWith(n) || n.endsWith(ns)); });
    if(l) return l;
  }
  return null;
}
function matFindColorFor(l, hex){
  const rgb = matRgb(hex); if(!l || !rgb) return null;
  let best = null, bd = 1e9;
  l.colors.forEach(c => (c.hex || []).forEach(hx => { const r = matRgb(hx); if(!r) return; const d = matDist(rgb, r); if(d < bd){ bd = d; best = c; } }));
  return best && bd <= 36 ? best : null;
}
function matSlotLabel(slot){
  const pr = String(slot || '').split('-'), u = parseInt(pr[0], 10), k = parseInt(pr[1], 10);
  if(isNaN(u)) return String(slot || '');
  if(u >= 128) return t('mat_slot_ht');
  return t('mat_slot_ams', {u:u + 1, t:(isNaN(k) ? 1 : k + 1)});
}
function matBuildLoaded(list){
  const rows = {}, prn = new Set(); let nRolls = 0;
  (list || []).forEach(p => {
    if(!p || !p.connected || !Array.isArray(p.ams)) return;
    p.ams.forEach(sl => {
      if(!sl || sl.empty) return;
      const type = String(sl.type || '').trim(), sub = String(sl.sub_brand || '').trim();
      if(!type && !sub) return;
      const hex = fHex(sl.color, '#888888'), l = matFindLineFor(type, sub), c = l ? matFindColorFor(l, hex) : null;
      const key = (l ? 'L:' + l.id : 'U:' + (sub || type)) + '|' + (c ? c.name : hex.toLowerCase());
      const r = rows[key] = rows[key] || {line:l ? l.id : null, label:l ? l.id : (sub || type), family:l ? l.family : type, color:c ? c.name : null, hex:(c && c.hex && c.hex[0]) ? fHex(c.hex[0], hex) : hex, count:0, where:[]};
      r.count++; nRolls++; prn.add(p.id);
      r.where.push({name:p.name || p.id, slot:matSlotLabel(sl.slot), remain:(sl.remain != null && sl.remain >= 0) ? sl.remain : null});
    });
  });
  const out = Object.values(rows).sort((a, b) => b.count - a.count || a.label.localeCompare(b.label));
  return {rows:out, nPrn:prn.size, nRolls:nRolls, sig:JSON.stringify(out.map(r => [r.label, r.color, r.hex, r.count, r.where.map(w => [w.name, w.slot, w.remain])]))};
}
function matLoadedCount(lineId, colorName){
  let n = 0; matLoaded.rows.forEach(r => { if(r.line === lineId && r.color === colorName) n += r.count; }); return n;
}
function matLoadedWhere(lineId, colorName){
  const out = []; matLoaded.rows.forEach(r => { if(r.line === lineId && r.color === colorName) r.where.forEach(w => out.push(w.name + ' \u00b7 ' + w.slot + (w.remain != null ? ' \u00b7 ' + w.remain + ' %' : ''))); }); return out;
}
// Eingelegte Rollen ohne passenden Bestandseintrag: nur ein kleiner Hinweis (kein eigener Abschnitt)
function matLoadedExtra(){
  const rest = matLoaded.rows.filter(r => !(r.line && r.color && matItem(r.line, r.color)));
  if(!rest.length) return '';
  return '<div class="mt-note mt-extra">&#9881; ' + matEsc(t('mat_loaded_extra', {list:rest.map(r => r.label + (r.color ? ' ' + r.color : ' ' + r.hex.toUpperCase()) + (r.count > 1 ? ' \u00d7' + r.count : '')).join(', ')})) + '</div>';
}
function matLoadedHtml(){
  const L = matLoaded;
  let h = '<div class="mt-loaded" id="matLoaded"><div class="mt-loaded-h">&#9881; ' + matEsc(t('mat_loaded_h')) + '<span>' + matEsc(L.rows.length ? t('mat_loaded_sum', {n:L.nRolls, p:L.nPrn}) : '') + '</span></div>';
  if(!L.rows.length) return h + '<div class="mt-empty" style="padding:8px 0">' + matEsc(t('mat_loaded_none')) + '</div></div>';
  h += '<div class="mt-loaded-grid">';
  L.rows.forEach(r => {
    h += '<div class="mt-loaded-row"><span class="mt-sw" style="background:' + matEsc(r.hex) + '"></span><div class="mt-lr-main"><b>' + matEsc(r.label) + '</b>'
      + (r.color ? ' &middot; ' + matEsc(r.color) : ' &middot; <span style="color:var(--text-dim)">' + matEsc(r.hex.toUpperCase()) + (r.line ? '' : ' (' + matEsc(t('mat_loaded_unk')) + ')') + '</span>')
      + '<div class="mt-lr-where">' + r.where.map(w => '<span class="mt-chip">' + matEsc(w.name) + ' &middot; ' + matEsc(w.slot) + (w.remain != null ? ' &middot; ' + w.remain + ' %' : '') + '</span>').join('') + '</div></div>'
      + '<span class="mt-lr-n">' + r.count + '&times;</span></div>';
  });
  return h + '</div></div>';
}
async function matLoadedPoll(){
  if(document.getElementById('materialPanel').style.display !== 'block') return;
  try{
    const list = await fetch('/api/status').then(r => r.json());
    const nl = matBuildLoaded(list);
    if(nl.sig !== matLoaded.sig){
      matLoaded = nl;
      const a = document.activeElement;
      if(matView === 'stock' && !matForm && !(a && a.closest && a.closest('#materialPanel') && /INPUT|TEXTAREA|SELECT/.test(a.tagName))) renderMaterial();
    }
  }catch(e){ /* naechster Versuch */ }
}
function matLoadedStart(){ matLoadedStop(); matLoaded.sig = '\u0000'; matLoadedPoll(); matLoadedTimer = setInterval(matLoadedPoll, 5000); }
function matLoadedStop(){ if(matLoadedTimer){ clearInterval(matLoadedTimer); matLoadedTimer = null; } }
async function openMaterial(){
  document.getElementById('operatorControls').style.display = 'none';
  document.getElementById('tabPrinters').classList.remove('on');
  document.getElementById('tabMaterial').classList.add('on');
  document.getElementById('printerList').style.display = 'none';
  document.getElementById('farmbotPanel').style.display = 'none';
  document.getElementById('materialPanel').style.display = 'block';
  try{
    if(!matDb) matDb = await fetch('/api/materials/db').then(r => r.json());
    matStock = await fetch('/api/materials/stock').then(r => r.json());
  }catch(e){ /* Offline-Daten fehlen: leere Ansicht */ }
  if(!matDb) matDb = {lines:[]};
  matStock.custom_lines = matStock.custom_lines || [];
  renderMaterial();
  matLoadedStart();
}
function closeMaterial(){
  matLoadedStop();
  document.getElementById('operatorControls').style.display = 'flex';
  document.getElementById('tabPrinters').classList.add('on');
  document.getElementById('tabMaterial').classList.remove('on');
  document.getElementById('printerList').style.display = '';
  document.getElementById('farmbotPanel').style.display = '';
  document.getElementById('materialPanel').style.display = 'none';
  refresh();
}
function matSetView(v){ matView = v; matForm = null; renderMaterial(); }
function matQtySet(line, color, v){
  const it = matItem(line, color); if(!it) return;
  const n = parseInt(v, 10);
  it.qty = isNaN(n) ? 0 : Math.max(0, Math.min(9999, n));
  matSaveStock().then(renderMaterial);
}
function matDownload(name, text, mime){
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type:mime}));
  a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
}
function matExportJson(){
  const d = {format:'mk6-material-stock', version:1, exported:new Date().toISOString(),
    items:matStock.items, fav_lines:matStock.fav_lines, line_order:matStock.line_order || [], custom_lines:matStock.custom_lines || []};
  matDownload('materiallager_' + new Date().toISOString().slice(0,10) + '.json', JSON.stringify(d, null, 1), 'application/json');
}
function matExportCsv(){
  const q = (v) => '"' + String(v == null ? '' : v).replace(/"/g,'""') + '"';
  const rows = [[t('mat_title'), t('mat_f_family'), t('mat_f_colname'), t('mat_code'), t('mat_qty'), t('mat_fav'), t('mat_reorder'), t('mat_custom')]];
  matStock.items.forEach(i => {
    const l = matLine(i.line); if(!l) return;
    const c = l.colors.find(x => x.name === i.color);
    rows.push([l.id, l.family, i.color, c && c.code ? c.code : '', i.qty == null ? 1 : i.qty, i.fav ? 1 : 0, i.reorder ? 1 : 0, l.custom ? 1 : 0]);
  });
  matDownload('materiallager_' + new Date().toISOString().slice(0,10) + '.csv', '\ufeff' + rows.map(r => r.map(q).join(';')).join('\r\n'), 'text/csv;charset=utf-8');
}
function matLineOrder(){
  const present = Array.from(new Set(matStock.items.map(i => i.line).concat(matStock.fav_lines))).filter(id => matLine(id));
  const ord = (matStock.line_order || []).filter(id => present.includes(id));
  const rest = present.filter(id => !ord.includes(id)).sort((a,b) => (matStock.fav_lines.includes(b) - matStock.fav_lines.includes(a)) || a.localeCompare(b));
  return ord.concat(rest);
}
function matDiam(l){ return l && l.diam ? l.diam : 1.75; }
function matMoveLine(id, d){
  const o = matLineOrder(), i = o.indexOf(id);
  if(i < 0) return;
  let j = i + d;
  const dm = matDiam(matLine(id));
  while(j >= 0 && j < o.length && matDiam(matLine(o[j])) !== dm) j += d;
  if(j < 0 || j >= o.length) return;
  const tmp = o[i]; o[i] = o[j]; o[j] = tmp;
  matStock.line_order = o;
  matSaveStock().then(renderMaterial);
}
function matMoveItem(line, color, d){
  const idx = matStock.items.map((x,k) => x.line === line ? k : -1).filter(k => k >= 0);
  const pos = idx.findIndex(k => matStock.items[k].color === color), np = pos + d;
  if(pos < 0 || np < 0 || np >= idx.length) return;
  const a = idx[pos], b = idx[np], tmp = matStock.items[a];
  matStock.items[a] = matStock.items[b]; matStock.items[b] = tmp;
  matSaveStock().then(renderMaterial);
}
function matToggleLineFav(id){
  const f = matStock.fav_lines, i = f.indexOf(id);
  if(i >= 0) f.splice(i,1); else f.push(id);
  matSaveStock().then(renderMaterial);
}
function matToggleItem(line, color){
  const i = matStock.items.findIndex(x => x.line === line && x.color === color);
  if(i >= 0) matStock.items.splice(i,1); else matStock.items.push({line:line, color:color, fav:false, photo:null, qty:1, reorder:false});
  matSaveStock().then(renderMaterial);
}
function matToggleItemFav(line, color){
  const it = matItem(line, color);
  if(it){ it.fav = !it.fav; matSaveStock().then(renderMaterial); }
}
function matQty(line, color, d){
  const it = matItem(line, color);
  if(it){ it.qty = Math.max(0, Math.min(9999, (it.qty == null ? 1 : it.qty) + d)); matSaveStock().then(renderMaterial); }
}
function matToggleReorder(line, color){
  let it = matItem(line, color);
  if(!it){ it = {line:line, color:color, fav:false, photo:null, qty:0, reorder:true}; matStock.items.push(it); }
  else it.reorder = !it.reorder;
  matSaveStock().then(renderMaterial);
}
function matPhoto(line, color){
  const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'image/*';
  inp.onchange = () => {
    const f = inp.files[0]; if(!f) return;
    const img = new Image(), url = URL.createObjectURL(f);
    img.onload = () => {
      const m = 160, sc = Math.min(1, m / Math.max(img.width, img.height));
      const c = document.createElement('canvas'); c.width = Math.round(img.width*sc); c.height = Math.round(img.height*sc);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      const it = matItem(line, color);
      if(it){ it.photo = c.toDataURL('image/jpeg', 0.7); matSaveStock().then(renderMaterial); }
    };
    img.src = url;
  };
  inp.click();
}
function matPhotoRm(line, color){
  const it = matItem(line, color);
  if(it){ it.photo = null; matSaveStock().then(renderMaterial); }
}
function matSetCmp(slot, id){ matCmp[slot] = id || null; renderMaterial(); }
function matCmpFrom(slot, id){ matCmp[slot] = id; matView = 'cmp'; renderMaterial(); }
function matTagsHtml(l){ return l.tags.map(x => '<span class="mt-tag">' + matEsc(t('mat_tag_' + x)) + '</span>').join(''); }
function matColorTile(l, c, inStock, owned){
  const clear = /clear|transparent|translucent/i.test(c.name);
  const ja = matJa;
  const A = ja(l.id) + ',' + ja(c.name);
  const isZero = owned && owned.qty === 0;
  let h = '<div class="mt-col' + (inStock ? ' own' : '') + (isZero ? ' zero' : '') + '">';
  if(owned && owned.photo) h += '<img class="mt-photo" src="' + owned.photo + '" alt="">';
  else h += matSpoolSvg(c.hex, l.tags, clear);
  h += '<div class="nm">' + matEsc(c.name) + '</div>';
  const nLd = matLoadedCount(l.id, c.name);
  if(nLd) h = h.replace('<div class="mt-col', '<div class="mt-col loaded') + '<span class="mt-inprn" title="' + matEsc(t('mat_loaded_h') + ':\n' + matLoadedWhere(l.id, c.name).join('\n')) + '"><svg viewBox="0 0 12 12" width="11" height="11"><rect x="1.5" y="1.5" width="9" height="9" rx="1.6" fill="none" stroke="currentColor" stroke-width="1.4"/><circle cx="6" cy="6.6" r="1.7" fill="currentColor"/></svg>' + (nLd > 1 ? nLd : '') + '</span>';
  const code = c.code ? (c.code + (c.variant ? ' · ' + c.variant : '')) : '–';
  h += '<div class="cd" title="' + matEsc(t('mat_code')) + '">' + matEsc(code) + '</div>';
  if(owned){
    h += '<div class="qty"><button class="btn-mini" onclick=\'matQty(' + A + ',-1)\'>−</button> <input type="number" min="0" max="9999" value="' + (owned.qty == null ? 1 : owned.qty) + '" title="' + matEsc(t('mat_qty')) + '" onchange=\'matQtySet(' + A + ',this.value)\'> <button class="btn-mini" onclick=\'matQty(' + A + ',1)\'>+</button> ' + (isZero ? '<div class="zl">' + matEsc(t('mat_zero')) + '</div>' : '') + '</div>';
    h += '<div style="margin-bottom:2px"><button class="btn-mini" title="' + matEsc(t('mat_move_left')) + '" onclick=\'matMoveItem(' + A + ',-1)\'>&#9664;</button> <button class="btn-mini" title="' + matEsc(t('mat_move_right')) + '" onclick=\'matMoveItem(' + A + ',1)\'>&#9654;</button></div>';
    h += '<button class="mt-star fv' + (owned.fav ? ' on' : '') + '" title="' + matEsc(t('mat_fav')) + '" onclick=\'matToggleItemFav(' + A + ')\'>&#9733;</button>';
    h += '<button class="btn-mini" title="' + matEsc(t('mat_reorder')) + '" onclick=\'matToggleReorder(' + A + ')\'>&#128722;</button>';
    if(owned.photo) h += '<button class="btn-mini" title="' + matEsc(t('mat_photo_rm')) + '" onclick=\'matPhotoRm(' + A + ')\'>&#8856;</button>';
    h += '<button class="btn-mini" title="' + matEsc(t('mat_remove')) + '" onclick=\'matToggleItem(' + A + ')\'>&#10005;</button>';
  } else {
    h += '<button class="btn-mini" onclick=\'matToggleItem(' + A + ')\'>' + (inStock ? '&#10003; ' + matEsc(t('mat_in_stock')) : '+ ' + matEsc(t('mat_add'))) + '</button>';
    h += '<button class="btn-mini" title="' + matEsc(t('mat_reorder')) + '" onclick=\'matToggleReorder(' + A + ')\'>&#128722;</button>';
  }
  return h + '</div>';
}
function matPropsTable(l){
  let h = '<table class="mt-props">';
  for(const [k,lab] of MAT_PROPS){
    const v = matFmt(l,k); if(!v) continue;
    h += '<tr><th>' + matEsc(t(lab)) + '</th><td>' + matEsc(v) + '</td></tr>';
  }
  return h + '<tr><th>' + matEsc(t('mat_p_tags')) + '</th><td>' + (matTagsHtml(l) || '–') + '</td></tr></table>';
}
function matCardHead(l, nShown){
  const fav = matStock.fav_lines.includes(l.id);
  const ja = matJa(l.id);
  let h = '<button class="mt-star' + (fav ? ' on' : '') + '" title="' + matEsc(t('mat_fav')) + '" onclick="event.preventDefault();event.stopPropagation();matToggleLineFav(' + ja + ')">&#9733;</button>'
    + '<span class="mt-name">' + matEsc(l.id) + '</span><span class="mt-fam">' + matEsc(l.family) + '</span>';
  if(l.custom) h += '<span class="mt-fam" style="color:var(--accent)">' + matEsc(t('mat_custom')) + '</span>';
  h += '<span class="mt-fam">' + String(matDiam(l)).replace('.', ',') + ' mm</span>';
  h += '<span style="color:var(--text-dim);font-size:12px">' + matEsc(t('mat_colors_n', {n:(nShown == null ? l.colors.length : nShown)})) + '</span>';
  if(l.custom) h += '<button class="btn-mini" onclick="event.preventDefault();event.stopPropagation();matFormOpen(' + ja + ')">' + matEsc(t('mat_edit')) + '</button>'
    + '<button class="btn-mini" onclick="event.preventDefault();event.stopPropagation();matCustomDelete(' + ja + ')">' + matEsc(t('mat_delete')) + '</button>';
  return h;
}
function matRenderStock(){
  const byLine = {};
  matStock.items.forEach(i => { (byLine[i.line] = byLine[i.line] || []).push(i); });
  const allIds = matLineOrder();
  let rolls = 0; matStock.items.forEach(i => { rolls += (i.qty == null ? 1 : i.qty); });
  let h = '<div class="mt-note">' + matEsc(t('mat_total_rolls', {n:rolls})) + '</div>' + matLoadedExtra();
  if(!allIds.length) return h + '<div class="mt-empty">' + matEsc(t('mat_empty_stock')) + '</div>';
  [1.75, 2.85].forEach(dm => {
  const all = allIds.filter(id => matDiam(matLine(id)) === dm);
  if(!all.length) return;
  let nd = 0; all.forEach(id => { (byLine[id] || []).forEach(i => { nd += (i.qty == null ? 1 : i.qty); }); });
  h += '<h3 class="mt-diam">' + matEsc(t('mat_diam_h', {d:String(dm).replace('.', ','), n:nd})) + '</h3><div class="mt-cards">';
  all.forEach((id, n) => {
    const l = matLine(id);
    const items = byLine[id] || [];
    // v2.29.0: Typen mit wenigen Farben stehen nebeneinander (mehrere Zeilen werden zusammengefasst)
    const small = items.length <= 5;
    h += '<div class="mt-card' + (small ? ' sm' : '') + '"' + (small ? ' style="--n:' + Math.max(2, items.length) + '"' : '') + '><div class="mt-head">' + matCardHead(l, items.length)
      + '<span style="margin-left:auto"><button class="btn-mini" title="' + matEsc(t('mat_move_up')) + '"' + (n === 0 ? ' disabled' : '') + ' onclick="matMoveLine(' + matJa(id) + ',-1)">&#9650;</button> <button class="btn-mini" title="' + matEsc(t('mat_move_down')) + '"' + (n === all.length - 1 ? ' disabled' : '') + ' onclick="matMoveLine(' + matJa(id) + ',1)">&#9660;</button></span></div><div class="mt-body"><div class="mt-grid">';
    for(const it of items){
      const c = l.colors.find(x => x.name === it.color) || {name:it.color, hex:[], code:null, variant:null};
      h += matColorTile(l, c, true, it);
    }
    h += '</div><details class="mt-par"><summary>' + matEsc(t('mat_param')) + '</summary>'
      + '<div style="margin-bottom:8px"><button class="btn-mini" onclick="matCmpFrom(0,' + matJa(l.id) + ')">' + matEsc(t('mat_cmp_set_a')) + '</button> <button class="btn-mini" onclick="matCmpFrom(1,' + matJa(l.id) + ')">' + matEsc(t('mat_cmp_set_b')) + '</button></div>'
      + matPropsTable(l) + '</details></div></div>';
  });
  h += '</div>';
  });
  return h;
}
function matRenderOrder(){
  const rows = [];
  matStock.items.filter(i => i.reorder).forEach(i => {
    const l = matLine(i.line); if(!l) return;
    const c = l.colors.find(x => x.name === i.color) || {name:i.color, hex:[], code:null, variant:null};
    rows.push({l:l, c:c, it:i});
  });
  if(!rows.length) return '<div class="mt-empty">' + matEsc(t('mat_order_empty')) + '</div>';
  rows.sort((a,b) => a.l.id.localeCompare(b.l.id) || a.c.name.localeCompare(b.c.name));
  let h = '<div class="mt-bar"><button class="btn" onclick="matOrderCopy()">' + matEsc(t('mat_order_copy')) + '</button> <span class="mt-note" style="margin:8px 0">' + matEsc(t('mat_order_n', {n:rows.length})) + '</span></div>';
  h += '<table class="mt-props"><tr><th></th><th>' + matEsc(t('mat_title')) + '</th><th>' + matEsc(t('mat_code')) + '</th><th>' + matEsc(t('mat_qty')) + '</th><th></th></tr>';
  for(const r of rows){
    const A = matJa(r.l.id) + ',' + matJa(r.c.name);
    h += '<tr><td style="width:56px">' + (r.it.photo ? '<img class="mt-photo" style="width:44px;height:44px;border-radius:50%;object-fit:cover" src="' + r.it.photo + '" alt="">' : '<div style="width:44px">' + matSpoolSvg(r.c.hex, r.l.tags, /clear|transparent|translucent/i.test(r.c.name)) + '</div>') + '</td>'
      + '<td>' + matEsc(r.l.id) + ' – <b>' + matEsc(r.c.name) + '</b></td><td style="font-family:var(--mono)">' + matEsc(r.c.code || '–') + '</td><td>' + (r.it.qty == null ? 1 : r.it.qty) + '</td>'
      + '<td><button class="btn-mini" onclick=\'matToggleReorder(' + A + ')\'>' + matEsc(t('mat_order_unmark')) + '</button></td></tr>';
  }
  return h + '</table>';
}
function matOrderCopy(){
  const lines = [];
  matStock.items.filter(i => i.reorder).forEach(i => {
    const l = matLine(i.line); if(!l) return;
    const c = l.colors.find(x => x.name === i.color);
    lines.push(l.id + ' – ' + i.color + (c && c.code ? ' (' + c.code + ')' : '') + ' – ' + t('mat_qty') + ': ' + (i.qty == null ? 1 : i.qty));
  });
  lines.sort();
  const txt = lines.join('\n');
  const done = () => alert(t('mat_order_copied'));
  if(navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(done, () => prompt('', txt));
  else prompt('', txt);
}
function matRenderDb(){
  const fams = Array.from(new Set(matAllLines().map(l => l.family)));
  return '<div class="mt-bar"><input type="search" value="' + matEsc(matQ) + '" placeholder="' + matEsc(t('mat_search')) + '" oninput="matQ=this.value;matRerenderList()">'
    + '<select onchange="matBrand=this.value;matRerenderList()"><option value="">' + matEsc(t('mat_brand_all')) + '</option>'
    + [['bambu','Bambu Lab'],['ultimaker','UltiMaker'],['custom',t('mat_custom')]].map(b => '<option value="' + b[0] + '"' + (b[0] === matBrand ? ' selected' : '') + '>' + matEsc(b[1]) + '</option>').join('') + '</select>'
    + '<select onchange="matFam=this.value;matRerenderList()"><option value="">' + matEsc(t('mat_all')) + '</option>'
    + fams.map(f => '<option' + (f === matFam ? ' selected' : '') + '>' + matEsc(f) + '</option>').join('') + '</select>'
    + '<button class="btn" onclick="matFormOpen(null)">+ ' + matEsc(t('mat_new')) + '</button></div><div id="matList"></div>';
}
function matRerenderList(){
  const q = matQ.trim().toLowerCase(), box = document.getElementById('matList');
  if(!box) return;
  let h = '';
  for(const l of matAllLines()){
    if(matFam && l.family !== matFam) continue;
    if(matBrand && (l.brand || (l.custom ? 'custom' : 'bambu')) !== matBrand) continue;
    const cols = q ? l.colors.filter(c => c.name.toLowerCase().includes(q) || (c.code || '').includes(q)) : l.colors;
    if(q && !cols.length && !l.id.toLowerCase().includes(q)) continue;
    const shown = (q && cols.length) ? cols : l.colors;
    const ja = matJa(l.id);
    h += '<details class="mt-card"' + ((matOpen[l.id] || q) ? ' open' : '') + ' ontoggle="matOpen[' + ja + ']=this.open"><summary>' + matCardHead(l) + '</summary><div class="mt-body">'
      + '<div style="margin-bottom:8px"><button class="btn-mini" onclick="matCmpFrom(0,' + ja + ')">' + matEsc(t('mat_cmp_set_a')) + '</button> <button class="btn-mini" onclick="matCmpFrom(1,' + ja + ')">' + matEsc(t('mat_cmp_set_b')) + '</button></div>'
      + matPropsTable(l) + '<div class="mt-grid">';
    if(matOpen[l.id] || q) for(const c of shown) h += matColorTile(l, c, matHas(l.id, c.name), matItem(l.id, c.name) || null);
    h += '</div></div></details>';
  }
  box.innerHTML = h || '<div class="mt-empty">–</div>';
  box.querySelectorAll('details.mt-card').forEach(d => {
    d.addEventListener('toggle', () => { if(d.open && !d.querySelector('.mt-col')) matRerenderList(); });
  });
}
function matRenderCmp(){
  const opts = (sel) => '<option value="">–</option>' + matAllLines().map(l => '<option value="' + matEsc(l.id) + '"' + (l.id === sel ? ' selected' : '') + '>' + matEsc(l.id) + '</option>').join('');
  let h = '<div class="mt-cmpsel"><span>' + matEsc(t('mat_cmp_a')) + '</span><select onchange="matSetCmp(0,this.value)">' + opts(matCmp[0]) + '</select>'
    + '<span>' + matEsc(t('mat_cmp_b')) + '</span><select onchange="matSetCmp(1,this.value)">' + opts(matCmp[1]) + '</select></div>';
  const a = matCmp[0] && matLine(matCmp[0]), b = matCmp[1] && matLine(matCmp[1]);
  if(!a || !b) return h + '<div class="mt-empty">' + matEsc(t('mat_cmp_pick')) + '</div>';
  h += '<table class="mt-props cmp"><tr><th></th><th>' + matEsc(a.id) + '</th><th>' + matEsc(b.id) + '</th></tr>';
  h += '<tr><th></th><td>' + matSpoolSvg((a.colors.find(c => c.hex.length) || {}).hex, a.tags, false) + '</td><td>' + matSpoolSvg((b.colors.find(c => c.hex.length) || {}).hex, b.tags, false) + '</td></tr>';
  h += '<tr><th>' + matEsc(t('mat_p_colors')) + '</th><td>' + a.colors.length + '</td><td>' + b.colors.length + '</td></tr>';
  for(const [k,lab,unit,better] of MAT_PROPS){
    const va = a.props[k], vb = b.props[k];
    if((va === undefined || va === null) && (vb === undefined || vb === null)) continue;
    let ca = '', cb = '';
    if(better === 'max' && typeof va === 'number' && typeof vb === 'number' && va !== vb){ if(va > vb) ca = 'best'; else cb = 'best'; }
    h += '<tr><th>' + matEsc(t(lab)) + '</th><td class="' + ca + '">' + matEsc(matFmt(a,k)) + '</td><td class="' + cb + '">' + matEsc(matFmt(b,k)) + '</td></tr>';
  }
  h += '<tr><th>' + matEsc(t('mat_p_tags')) + '</th><td>' + (matTagsHtml(a) || '–') + '</td><td>' + (matTagsHtml(b) || '–') + '</td></tr></table>';
  return h + '<div class="mt-note">' + matEsc(t('mat_best_note')) + '</div>';
}
// ---- Eigene Materialien (v2.20.0) ----
function matFormOpen(id){
  const src = id ? matLine(id) : null;
  matForm = src ? JSON.parse(JSON.stringify(src)) : {id:'', family:'', props:{}, tags:[], colors:[{name:'', hex:['808080'], code:''}]};
  matForm._orig = id || null;
  matView = 'db'; renderMaterial();
}
function matFormCancel(){ matForm = null; renderMaterial(); }
function matFormCollect(){
  const g = (i) => { const e = document.getElementById(i); return e ? e.value.trim() : ''; };
  const f = matForm; if(!f) return;
  f.id = g('mfName'); f.family = g('mfFam'); f.diam = parseFloat(g('mfDiam')) || 1.75;
  const props = {};
  for(const k of MAT_NUM_KEYS){ const v = g('mf_' + k); if(v !== '' && !isNaN(Number(v))) props[k] = Number(v); }
  for(const k of ['noz','bed','dry']){
    const a = g('mf_' + k + '0'), b = g('mf_' + k + '1');
    if(a !== '' && b !== '' && !isNaN(Number(a)) && !isNaN(Number(b))) props[k] = [Number(a), Number(b)];
  }
  const hd = g('mf_hard'); if(hd !== '') props.hard = Number(hd);
  const en = g('mf_enc'); if(en !== '') props.enc = Number(en);
  const sh = g('mf_shore'); if(sh) props.shore = sh;
  f.props = props;
  f.tags = MAT_TAGS.filter(x => { const e = document.getElementById('mft_' + x); return e && e.checked; });
  const cols = [];
  document.querySelectorAll('.mf-col').forEach(r => {
    cols.push({name:r.querySelector('.mfc-n').value.trim(), hex:[r.querySelector('.mfc-h').value.replace('#','').toUpperCase()], code:r.querySelector('.mfc-c').value.trim()});
  });
  f.colors = cols;
}
function matFormAddColor(){ matFormCollect(); matForm.colors.push({name:'', hex:['808080'], code:''}); renderMaterial(); }
function matFormRmColor(i){ matFormCollect(); matForm.colors.splice(i,1); renderMaterial(); }
function matFormSave(){
  matFormCollect();
  const f = matForm, err = document.getElementById('mfErr');
  const dup = matAllLines().some(l => l.id === f.id && l.id !== f._orig);
  if(!f.id || dup){ err.textContent = t('mat_f_err_name'); return; }
  const cl = {id:f.id, family:f.family || t('mat_custom'), props:f.props, tags:f.tags, custom:true, diam:f.diam || 1.75, brand:'custom',
    colors:f.colors.filter(c => c.name).map(c => ({name:c.name, hex:c.hex, code:c.code || null, variant:null}))};
  const list = matStock.custom_lines;
  if(f._orig){
    const i = list.findIndex(l => l.id === f._orig);
    if(i >= 0) list[i] = cl;
    if(f._orig !== cl.id){
      matStock.items.forEach(it => { if(it.line === f._orig) it.line = cl.id; });
      matStock.fav_lines = matStock.fav_lines.map(x => x === f._orig ? cl.id : x);
    }
  } else list.push(cl);
  matForm = null;
  matSaveStock().then(renderMaterial);
}
function matCustomDelete(id){
  if(!confirm(t('mat_del_confirm', {name:id}))) return;
  matStock.custom_lines = matStock.custom_lines.filter(l => l.id !== id);
  matStock.items = matStock.items.filter(i => i.line !== id);
  matStock.fav_lines = matStock.fav_lines.filter(x => x !== id);
  matSaveStock().then(renderMaterial);
}
function matRenderForm(){
  const f = matForm, inp = (id, v, w) => '<input id="' + id + '" value="' + matEsc(v == null ? '' : v) + '" style="width:' + (w || 90) + 'px">';
  const P = f.props;
  let h = '<div class="mt-card"><div class="mt-body" style="padding-top:16px"><div class="mt-form">';
  h += '<label>' + matEsc(t('mat_f_name')) + '</label>' + inp('mfName', f.id, 240)
     + '<label>' + matEsc(t('mat_f_family')) + '</label>' + inp('mfFam', f.family, 140)
     + '<label>' + matEsc(t('mat_f_diam')) + '</label><select id="mfDiam"><option value="1.75"' + (matDiam(f) === 1.75 ? ' selected' : '') + '>1,75 mm</option><option value="2.85"' + (matDiam(f) === 2.85 ? ' selected' : '') + '>2,85 mm</option></select>';
  for(const k of MAT_NUM_KEYS){
    const lab = MAT_PROPS.find(p => p[0] === k);
    h += '<label>' + matEsc(t(lab[1])) + ' (' + lab[2] + ')</label>' + inp('mf_' + k, P[k], 90);
  }
  for(const k of ['noz','bed','dry']){
    const lab = MAT_PROPS.find(p => p[0] === k), v = P[k] || ['',''];
    h += '<label>' + matEsc(t(lab[1])) + ' (' + (k === 'dry' ? '°C / h' : '°C') + ')</label><span>' + inp('mf_' + k + '0', v[0], 70) + ' – ' + inp('mf_' + k + '1', v[1], 70) + '</span>';
  }
  h += '<label>' + matEsc(t('mat_p_shore')) + '</label>' + inp('mf_shore', P.shore, 90);
  h += '<label>' + matEsc(t('mat_p_hard')) + '</label><select id="mf_hard"><option value="">–</option><option value="0"' + (P.hard === 0 ? ' selected' : '') + '>' + matEsc(t('mat_hard_0')) + '</option><option value="1"' + (P.hard === 1 ? ' selected' : '') + '>' + matEsc(t('mat_hard_1')) + '</option></select>';
  h += '<label>' + matEsc(t('mat_p_enc')) + '</label><select id="mf_enc"><option value="">–</option>' + [0,1,2].map(n => '<option value="' + n + '"' + (P.enc === n ? ' selected' : '') + '>' + matEsc(t('mat_enc_' + n)) + '</option>').join('') + '</select>';
  h += '</div><div style="margin:12px 0"><b>' + matEsc(t('mat_p_tags')) + '</b><br>'
     + MAT_TAGS.map(x => '<label class="mt-chk"><input type="checkbox" id="mft_' + x + '"' + (f.tags.includes(x) ? ' checked' : '') + '> ' + matEsc(t('mat_tag_' + x)) + '</label>').join('') + '</div>';
  h += '<div><b>' + matEsc(t('mat_f_colors')) + '</b></div>';
  f.colors.forEach((c, i) => {
    h += '<div class="mf-col"><input class="mfc-n" placeholder="' + matEsc(t('mat_f_colname')) + '" value="' + matEsc(c.name) + '"> <input class="mfc-h" type="color" value="#' + ((c.hex && c.hex[0]) || '808080') + '"> <input class="mfc-c" placeholder="' + matEsc(t('mat_f_code')) + '" value="' + matEsc(c.code || '') + '" style="width:130px"> <button class="btn-mini" onclick="matFormRmColor(' + i + ')">&#10005;</button></div>';
  });
  h += '<div style="margin:8px 0"><button class="btn-mini" onclick="matFormAddColor()">+ ' + matEsc(t('mat_f_addcolor')) + '</button></div>';
  h += '<div id="mfErr" style="color:var(--danger);min-height:18px;font-size:12px"></div>';
  h += '<button class="btn" onclick="matFormSave()">' + matEsc(t('mat_save')) + '</button> <button class="btn btn-ghost" onclick="matFormCancel()">' + matEsc(t('mat_cancel')) + '</button>';
  return h + '</div></div>';
}
function renderMaterial(){
  const box = document.getElementById('materialPanel'); if(!box) return;
  const tab = (v, key) => '<button class="mt-tab' + (matView === v ? ' on' : '') + '" onclick="matSetView(\'' + v + '\')">' + matEsc(t(key)) + '</button>';
  const nOrd = matStock.items.filter(i => i.reorder && matLine(i.line)).length;
  const editing = matView === 'db' || !!matForm;
  let h = '<div class="mt-tabs">';
  if(editing) h += '<span style="font-weight:700">' + matEsc(t('mat_edit_stock')) + '</span><button class="btn" onclick="matSetView(\'stock\')">&#10003; ' + matEsc(t('mat_done')) + '</button>';
  else h += tab('stock','mat_tab_stock') + tab('cmp','mat_tab_cmp') + tab('order','mat_tab_order') + (nOrd ? '<span class="mt-fam">' + nOrd + '</span>' : '')
    + '<span style="flex:1"></span><button class="btn" onclick="matSetView(\'db\')">&#9998; ' + matEsc(t('mat_edit_stock')) + '</button>'
    + '<button class="btn btn-ghost" onclick="matExportJson()">&#8681; ' + matEsc(t('mat_export_json')) + '</button><button class="btn btn-ghost" onclick="matExportCsv()">&#8681; ' + matEsc(t('mat_export_csv')) + '</button>';
  h += '</div>';
  if(matForm) h += matRenderForm();
  else if(matView === 'stock') h += matRenderStock();
  else if(matView === 'db') h += matRenderDb();
  else if(matView === 'order') h += matRenderOrder();
  else h += matRenderCmp();
  h += '<div class="mt-note">' + matEsc(t('mat_src_note')) + '</div>';
  box.innerHTML = h;
  if(matView === 'db' && !matForm) matRerenderList();
  if(!box.__matAlign){ box.__matAlign = true; box.addEventListener('toggle', () => matAlignRows(), true); window.addEventListener('resize', () => { clearTimeout(matAlignRows.t); matAlignRows.t = setTimeout(matAlignRows, 80); }); }
  matAlignRows(); requestAnimationFrame(matAlignRows); setTimeout(matAlignRows, 300);
  if(document.fonts && document.fonts.ready) document.fonts.ready.then(matAlignRows);
}
// v2.31.1: Karten einer Zeile bekommen gleich hohe Kopfzeilen und Kachelbereiche, damit alle Kacheln auf einer Linie liegen
function matAlignRows(){
  const box = document.getElementById('materialPanel'); if(!box || box.offsetParent === null) return;
  box.querySelectorAll('.mt-cards').forEach(cs => {
    const cards = Array.from(cs.children).filter(c => c.classList.contains('mt-card'));
    const head = (c) => c.querySelector(':scope > .mt-head'), grid = (c) => c.querySelector('.mt-grid');
    cards.forEach(c => { const hd = head(c), gr = grid(c); if(hd) hd.style.minHeight = ''; if(gr) gr.style.minHeight = ''; });
    const rows = new Map();
    cards.forEach(c => { const k = Math.round(c.offsetTop/4); if(!rows.has(k)) rows.set(k, []); rows.get(k).push(c); });
    rows.forEach(list => {
      if(list.length < 2) return;
      let mh = 0; list.forEach(c => { const hd = head(c); if(hd) mh = Math.max(mh, hd.offsetHeight); });
      list.forEach(c => { const hd = head(c); if(hd) hd.style.minHeight = mh + 'px'; });
      let gh = 0; list.forEach(c => { const gr = grid(c); if(gr) gh = Math.max(gh, gr.offsetHeight); });
      list.forEach(c => { const gr = grid(c); if(gr) gr.style.minHeight = gh + 'px'; });
    });
  });
}

// ======================================================================
// v2.22.0: DruckerFarm - virtuelle Werkstatt (isometrisches SVG)
// Regale, Arbeitsplatten, stilisierte Bambu-Lab-/UltiMaker-Drucker und AMS,
// frei platzierbar; Drucker/AMS werden realen Druckern zugewiesen und zeigen
// deren Status (Animation: Druckt / Leerlauf / Offline / Fehler).
// Die Modelle sind stilisierte Nachbauten (keine Fotos/CAD-Daten).
// ======================================================================
// v2.23.0: frontale Ansicht (schiefe Parallelprojektion): x -> rechts, z -> hoch, Tiefe y nur leicht nach oben/rechts versetzt
const FARM_BT = 5, FARM_RAD = 8, FARM_TW = 30, FARM_KX = 5, FARM_KY = 6, FARM_ZS = 1.5, FARM_W = 22, FARM_D = 12;
const FARM_MODELS = {
  // fw/fd = Gehaeuse in Zellen (1 Zelle = 20 cm); Farben/Aufbau nach Herstellerfotos (v2.22.2); h in cm
  bambu_x1c:   {brand:'bambu', name:'Bambu Lab X1 Carbon', w:2, d:2, fw:1.95, fd:1.95, h:46, style:'enc', body:'#b4b8be', lid:'#b4b8be', top:'glass', screen:'raised', bh:4, th:8, glassA:0.74, txt:'X1-Carbon', txtU:0.72},
  bambu_x1e:   {brand:'bambu', name:'Bambu Lab X1E', w:2, d:2, fw:1.95, fd:1.95, h:46, style:'enc', body:'#b4b8be', lid:'#b4b8be', top:'glass', screen:'raised', bh:4, th:8, glassA:0.74, txt:'X1E', txtU:0.72},
  bambu_p1s:   {brand:'bambu', name:'Bambu Lab P1S', w:2, d:2, fw:1.95, fd:1.95, h:46, style:'enc', body:'#34373c', lid:'#3a3d42', top:'solid', screen:'flat', logoCol:'#26282c', bh:4, th:7, glassA:0.7, txt:'P1S', txtCol:'#9aa0a8', txtU:0.74},
  bambu_p2s:   {brand:'bambu', name:'Bambu Lab P2S', w:2, d:2, fw:1.96, fd:2.03, h:48, style:'enc', body:'#8e939a', lid:'#8e939a', top:'solid', screen:'raised', logoCol:'#1c1e21', bh:4, th:8, glassA:0.7, txt:'P2S', txtCol:'#2a2c30', txtU:0.74},
  bambu_p1p:   {brand:'bambu', name:'Bambu Lab P1P', w:2, d:2, fw:1.95, fd:1.95, h:40, style:'frame', body:'#3a3d42', lid:'#2a2d31', bh:6},
  bambu_x2d:   {brand:'bambu', name:'Bambu Lab X2D (Maße geschätzt)', w:2, d:2, fw:1.98, fd:2.0, h:50, style:'enc', body:'#43474d', lid:'#43474d', sideCol:'#43474d', side:'glass', top:'glass', screen:'raised', bh:4, th:8, glassA:0.76, txt:'X2D', txtCol:'#c9ced5', txtU:0.7},
  bambu_a1:    {brand:'bambu', name:'Bambu Lab A1', w:2, d:2, fw:1.92, fd:2.05, h:43, style:'slinger', body:'#d6d8dc', lid:'#a5aab1', bh:6, cols:2, txt:'A1'},
  bambu_a1mini:{brand:'bambu', name:'Bambu Lab A1 mini', w:2, d:2, fw:1.74, fd:1.58, h:36, style:'slinger', body:'#d6d8dc', lid:'#a5aab1', bh:6, cols:1},
  bambu_a2l:   {brand:'bambu', name:'Bambu Lab A2L (Maße geschätzt)', w:3, d:3, fw:2.5, fd:2.6, h:56, style:'slinger', body:'#dcdee1', lid:'#a5aab1', bh:7, cols:2, txt:'A2L'},
  bambu_h2d:   {brand:'bambu', name:'Bambu Lab H2D', w:3, d:3, fw:2.57, fd:2.46, h:63, style:'enc', body:'#222427', lid:'#222427', sideCol:'#b9bdc2', pillar:'#c9ccd0', side:'glass', top:'glass', screen:'raised', bh:4, th:9, heads:2, glassA:0.74, txt:'H2D', txtCol:'#d9dce0', txtU:0.78},
  bambu_h2s:   {brand:'bambu', name:'Bambu Lab H2S (Maße geschätzt)', w:2, d:2, fw:1.98, fd:1.96, h:52, style:'enc', body:'#222427', lid:'#222427', sideCol:'#b9bdc2', pillar:'#c9ccd0', top:'glass', screen:'raised', logoCol:'#17191c', bh:4, th:8, heads:2, glassA:0.74, txt:'H2S', txtCol:'#d9dce0', txtU:0.78},
  bambu_h2c:   {brand:'bambu', name:'Bambu Lab H2C (Maße geschätzt)', w:3, d:3, fw:2.57, fd:2.46, h:63, style:'enc', body:'#1d1f22', lid:'#1d1f22', sideCol:'#2a2c30', side:'glass', top:'glass', screen:'raised', bh:4, th:9, heads:2, glassA:0.74, txt:'H2C', txtCol:'#d9dce0', txtU:0.78},
  um_s7:       {brand:'ultimaker', name:'UltiMaker S7', w:3, d:3, fw:2.48, fd:2.3, h:52, style:'ums', body:'#e3e6e9', lid:'#eceef0', light:true, doors:1},
  um_s5:       {brand:'ultimaker', name:'UltiMaker S5', w:3, d:3, fw:2.48, fd:2.3, h:52, style:'ums', body:'#e3e6e9', lid:'#eceef0', light:true, doors:2},
  um_s3:       {brand:'ultimaker', name:'UltiMaker S3', w:2, d:2, fw:1.97, fd:1.75, h:38, style:'ums', body:'#e3e6e9', lid:'#eceef0', light:true, doors:1},
  um_3:        {brand:'ultimaker', name:'Ultimaker 3', w:2, d:2, fw:1.71, fd:1.9, h:40, style:'ums', body:'#26282c', lid:'#2e3136', doors:1},
  um_2plus:    {brand:'ultimaker', name:'Ultimaker 2+', w:2, d:2, fw:1.79, fd:1.71, h:39, style:'umopen', body:'#ececee', lid:'#ececee'}
};
const FARM_AMS_MODELS = {
  ams:     {name:'AMS', w:2, d:2, h:30, slots:4, style:'cover', body:'#3d4046'},
  ams2pro: {name:'AMS 2 Pro', w:2, d:2, h:30, slots:4, style:'cover', body:'#2a2c30'},
  amslite: {name:'AMS lite', w:2, d:2, h:36, slots:4, style:'lite', body:'#8a9099'},
  amsht:   {name:'AMS HT', w:1, d:2, h:30, slots:1, style:'cover', body:'#2a2c30'}
};
let FARM = {mode:'build', zoom:1, layout:{objects:[]}, edit:false, sel:null, status:{}, printers:[], sig:{}, timer:null, saveT:null, drag:null, grid:true, loaded:false};
function fP(x,y,z){ return [x*FARM_TW - y*FARM_KX, y*FARM_KY - z*FARM_ZS]; }
function fPts(a){ return a.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' '); }
function fShade(hex, f){
  hex = hex.replace('#','');
  const c = [0,2,4].map(i => parseInt(hex.substr(i,2),16));
  return '#' + c.map(v => Math.max(0, Math.min(255, Math.round(f >= 1 ? v + (255-v)*(f-1) : v*f))).toString(16).padStart(2,'0')).join('');
}
function fPoly(pts, fill, extra){ return '<polygon points="' + fPts(pts) + '" fill="' + fill + '" ' + (extra || '') + '/>'; }
function fRound(wpx, hpx){ return Math.max(0.7, Math.min(FARM_RAD, Math.min(wpx, hpx)*0.3)); }
function fRoundPoly(pts, fill, e, rr){
  // abgerundete Kanten: Flaeche mit gleichfarbigem, rund verbundenem Rand
  const sk = ((e && e.indexOf('stroke') >= 0) || String(fill).indexOf('rgba') === 0) ? '' : ' stroke="' + fill + '" stroke-width="' + (rr*1.1).toFixed(1) + '" stroke-linejoin="round"';
  return fPoly(pts, fill, (e || '') + sk);
}
function fBox(x,y,z,w,d,h,col,extra){
  const top = fShade(col,1.22), l = fShade(col,0.82), r = fShade(col,0.58), e = extra || '';
  const a = fP(x,y+d,z+h), b = fP(x+w,y+d,z), rr = fRound(Math.abs(b[0]-a[0]), Math.abs(b[1]-a[1]));
  return fRoundPoly([fP(x,y,z+h),fP(x+w,y,z+h),fP(x+w,y+d,z+h),fP(x,y+d,z+h)], top, e, rr)
       + fRoundPoly([fP(x+w,y,z),fP(x+w,y+d,z),fP(x+w,y+d,z+h),fP(x+w,y,z+h)], r, e, rr)
       + fFrontRect(a, b, rr*1.35, l, e);
}
// Frontflaeche mit duenner Kontur und weichem Glanz (Stil: Zeichnung statt flacher Block)
function fFrontRect(a, b, rx, fill, e){
  const ww = Math.max(0.1, b[0]-a[0]), hh = Math.max(0.1, b[1]-a[1]);
  const st = (e && e.indexOf('stroke') >= 0) ? '' : ' stroke="rgba(8,10,14,.55)" stroke-width=".7"';
  let r = '<rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + hh.toFixed(1) + '" rx="' + rx.toFixed(1) + '" fill="' + fill + '" ' + (e || '') + st + '/>';
  if(ww > 14 && hh > 6 && String(fill).indexOf('rgba') !== 0) r += '<rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + hh.toFixed(1) + '" rx="' + rx.toFixed(1) + '" fill="url(#pfSheen)" pointer-events="none"/>';
  return r;
}
// Flaeche auf der vorderen linken (L: y=y+d) bzw. rechten (R: x=x+w) Seite; u 0..1, v in cm ueber z
function fFq(face,x,y,z,w,d,u0,u1,v0,v1,fill,extra){
  const pt = (u,v) => face === 'L' ? fP(x+u*w, y+d, z+v) : fP(x+w, y+u*d, z+v);
  if(face === 'L'){
    const a = pt(u0,v1), b = pt(u1,v0), ww = Math.abs(b[0]-a[0]), hh = Math.abs(b[1]-a[1]);
    const rxx = (extra && extra.indexOf('data-sharp') >= 0) ? 0.8 : fRound(ww, hh)*1.5;
    if(String(fill).indexOf('rgba') === 0) return '<rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + Math.max(0.1, ww).toFixed(1) + '" height="' + Math.max(0.1, hh).toFixed(1) + '" rx="' + rxx.toFixed(1) + '" fill="' + fill + '" ' + (extra || '') + '/>';
    return fFrontRect(a, b, rxx, fill, extra || '');
  }
  return fRoundPoly([pt(u0,v0),pt(u1,v0),pt(u1,v1),pt(u0,v1)], fill, extra, 2.2);
}
// Innenwand: 'Y' = Wand bei y (zeigt nach vorn), 'X' = Wand bei x
function fWall(kind,x,y,z,w,d,v0,v1,fill){
  const pt = kind === 'Y' ? (u,v) => fP(x+u*w, y, z+v) : (u,v) => fP(x, y+u*d, z+v);
  return fPoly([pt(0,v0),pt(1,v0),pt(1,v1),pt(0,v1)], fill);
}
function fAnim(period){ const p = period; return 'animation-duration:' + p + 's;animation-delay:-' + ((performance.now()/1000) % p).toFixed(2) + 's;'; }
function fVec(kind, cells){ // Screen-Vektor fuer Verschiebung entlang x oder y
  return kind === 'x' ? [cells*FARM_TW, 0] : [-cells*FARM_KX, cells*FARM_KY];
}
function fHex(h, dflt){ if(!h) return dflt; h = String(h).replace('#',''); return /^[0-9a-fA-F]{6}/.test(h) ? '#' + h.slice(0,6) : dflt; }

// ---------- Zustand eines realen Druckers ----------
function farmState(st){
  if(!st || !st.connected) return 'offline';
  const g = String(st.gcode_state || '').toUpperCase();
  if(['FAILED','ERROR','FAULT'].includes(g) || (st.error && g !== 'IDLE')) return 'error';
  const sc = stateClass(g);
  if(sc === 'running') return 'printing';
  if(sc === 'paused') return 'paused';
  return 'idle';
}
function farmStateText(s){ return t('farm_state_' + s); }
function farmProg(st){ const v = Number(st && st.progress); return (isFinite(v) ? Math.max(0, Math.min(100, v)) : 0) / 100; }
function farmAmsSlots(o){
  const st = FARM.status[o.printer_id]; if(!st || !Array.isArray(st.ams)) return null;
  const n = (FARM_AMS_MODELS[o.model] || FARM_AMS_MODELS.ams).slots, u = String(o.ams_unit || 0);
  const mine = st.ams.filter(s => String(s.slot || '').split('-')[0] === u);
  const out = [];
  for(let k = 0; k < n; k++){
    const s = mine.find(m => String(m.slot).split('-')[1] === String(k)) || mine[k] || null;
    out.push(s);
  }
  return out;
}

// ---------- Layout / Stuetzen ----------
function farmDims(o){
  if(o.type === 'room') return farmRoomDims(o);
  if(o.type === 'printer'){ const m = FARM_MODELS[o.model] || FARM_MODELS.bambu_x1c; return {w:m.w, d:m.d, h:m.h}; }
  if(o.type === 'ams'){ const m = FARM_AMS_MODELS[o.model] || FARM_AMS_MODELS.ams; return {w:m.w, d:m.d, h:m.h}; }
  if(o.type === 'shelf') return {w:o.w, d:o.d, h:farmShelfTop(o)};
  return {w:o.w, d:o.d, h:75};
}
function farmBoardZ(sh, k){ const b = sh && Array.isArray(sh.bz) ? sh.bz[k] : null; return (typeof b === 'number' && isFinite(b)) ? b : 10 + 85*k; }
function farmEnsureBz(sh){ const L = 5; if(!Array.isArray(sh.bz)) sh.bz = []; for(let k = 0; k < L; k++) if(typeof sh.bz[k] !== 'number') sh.bz[k] = 10 + 85*k; return sh.bz; }
function farmShelfTop(sh){ let m = 0; for(let k = 0; k < (sh.levels || 3); k++) m = Math.max(m, farmBoardZ(sh, k)); return m + FARM_BT; }
function farmSetBoard(k, v){
  const o = FARM.sel && farmObj(FARM.sel); if(!o || o.type !== 'shelf') return;
  farmEnsureBz(o)[k] = Math.max(0, Math.min(270, Math.round((parseInt(v, 10) || 0)/5)*5));
  farmRedraw(); farmRenderSide(); farmSave();
}
function farmSupportOf(o){
  if(o.type !== 'printer' && o.type !== 'ams') return null;
  const dm = farmDims(o), cx = o.x + dm.w/2, cy = o.y + dm.d/2;
  return FARM.layout.objects.find(f => (f.type === 'shelf' || f.type === 'bench') && cx >= f.x && cx < f.x + f.w && cy >= f.y && cy < f.y + f.d) || null;
}
function farmPrinterUnder(o){
  if(o.type !== 'ams') return null;
  const dm = farmDims(o), cx = o.x + dm.w/2, cy = o.y + dm.d/2, so = (farmSupportOf(o) || {}).id || '';
  // v2.28.0: nur wenn AMS und Drucker auf demselben Regalboden/derselben Platte stehen - ein anderer Boden (z. B. direkt
  // ueber dem Drucker) gilt als eigener Stellplatz, das AMS springt dann nicht mehr auf den Drucker.
  return FARM.layout.objects.find(p => p.type === 'printer' && cx >= p.x && cx < p.x + farmDims(p).w && cy >= p.y && cy < p.y + farmDims(p).d
    && ((farmSupportOf(p) || {}).id || '') === so && (p.level || 0) === (o.level || 0)) || null;
}
function farmZ(o){
  if(o.type === 'room') return o.z || 0;
  const pu = farmPrinterUnder(o); if(pu) return farmZ(pu) + farmDims(pu).h;
  const s = farmSupportOf(o); if(!s) return 0;
  if(s.type === 'bench') return 75;
  const k = Math.max(0, Math.min((s.levels || 3) - 1, o.level || 0));
  return farmBoardZ(s, k) + FARM_BT;
}
function farmObj(id){ return FARM.layout.objects.find(o => o.id === id); }
function farmClamp(o){
  const dm = farmDims(o);
  if(o.type === 'room'){ o.y = 0; o.x = Math.max(0, Math.min(FARM_W - dm.w, Math.round((o.x || 0)*2)/2)); o.z = Math.max(0, Math.min(FARM_WALLH - dm.h, Math.round((o.z || 0)/5)*5)); return; }
  o.x = Math.max(0, Math.min(FARM_W - dm.w, Math.round(o.x)));
  o.y = Math.max(0, Math.min(FARM_D - dm.d, Math.round(o.y)));
}
function farmSave(){
  clearTimeout(FARM.saveT);
  FARM.saveT = setTimeout(() => {
    fetch('/api/farm/layout', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(FARM.layout)}).catch(() => {});
  }, 400);
}

// ---------- Moebel ----------
function farmBenchSvg(o){
  const z0 = 0, w = o.w, d = o.d, lt = 0.18;
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-furn">';
  [[0,0],[w-lt,0],[0,d-lt],[w-lt,d-lt]].forEach(c => { s += fBox(o.x+c[0], o.y+c[1], 0, lt, lt, 69, '#6a727c'); });
  s += fBox(o.x+0.05, o.y+0.05, 36, w-0.1, d-0.1, 2, '#6d757e');
  s += fBox(o.x, o.y, 69, w, d, 6, '#b9792f') + fRect(o.x, o.y + d, 69, w, 0.004, 0.996, 5.1, 5.8, 'rgba(255,255,255,.35)', 0.5);
  return s + farmHit(o, w, d, 75) + '</g>';
}
function farmShelfParts(o){
  const w = o.w, d = o.d, L = o.levels || 3, pt = 0.18, top = farmDims(o).h;
  const a = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-furn">' + farmHit(o, w, d, top) + fBox(o.x, o.y, 0, pt, pt, top, '#4a515b');
  let b = fBox(o.x + w - pt, o.y, 0, pt, pt, top, '#4a515b') + fBox(o.x, o.y + d - pt, 0, pt, pt, top, '#79818b')
          + fBox(o.x + w - pt, o.y + d - pt, 0, pt, pt, top, '#79818b');
  // Schrauben an den vorderen Pfosten (je Boden eine, dazu Lochreihe unten)
  const fy = o.y + d;
  for(let k = 0; k < L; k++) [o.x + pt/2, o.x + w - pt/2].forEach(xx => { b += fCircF(xx, fy, 0, 1, 0, farmBoardZ(o,k) - 4, 1.0, '#6a727b', 'stroke="#2b3036" stroke-width=".5"'); });
  [o.x + pt/2, o.x + w - pt/2].forEach(xx => { [3, 8].forEach(zz => { b += fCircF(xx, fy, 0, 1, 0, zz, 0.9, '#1f2327'); }); });
  const boards = [];
  for(let k = 0; k < L; k++){
    const bz = farmBoardZ(o,k);
    boards.push('<g class="pf-board" data-board="' + k + '">' + fBox(o.x, o.y, bz, w, d, FARM_BT, '#b9792f')
      + fRect(o.x, fy, bz, w, 0.004, 0.996, FARM_BT - 0.9, FARM_BT - 0.2, 'rgba(255,255,255,.35)', 0.5)
      + fRect(o.x, fy, bz, w, 0.004, 0.996, 0.0, 0.7, 'rgba(0,0,0,.25)', 0.5) + '</g>');
  }
  return {head:a, boards:boards, front:b + '</g>'};
}
function farmHit(o, w, d, h){
  const x = o.x, y = o.y, z = farmZ(o);
  return '<polygon class="pf-hit" points="' + fPts([fP(x,y,z+h),fP(x+w,y,z+h),fP(x+w,y,z),fP(x+w,y+d,z),fP(x,y+d,z),fP(x,y+d,z+h)]) + '"/>';
}

// ---------- Spulen (AMS) ----------
function farmSpoolR(xk, y, z, ucm, vcm, r, color, remain, empty){
  const o = fP(xk, y, z);
  let s = '<g transform="matrix(-1.1,0.55,0,-1.1,' + o[0].toFixed(1) + ',' + o[1].toFixed(1) + ')">';
  if(empty){
    return s + '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + r + '" fill="none" stroke="#6b727c" stroke-width="0.8" stroke-dasharray="2 2"/></g>';
  }
  const hub = 3.4, rf = hub + (r - 1.5 - hub) * Math.max(0.12, Math.min(1, remain == null || remain < 0 ? 1 : remain/100));
  s += '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + r + '" fill="#e8eaee" fill-opacity=".92" stroke="#8a919b" stroke-width=".6"/>';
  s += '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + rf.toFixed(1) + '" fill="' + color + '"/>';
  s += '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + (rf*0.62).toFixed(1) + '" fill="' + fShade(color, 0.8) + '" fill-opacity=".55"/>';
  s += '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + hub + '" fill="#2a2d33"/></g>';
  return s;
}
// ---------- Drucker (v2.23.0: frontale Ansicht, viele Details nach Herstellerfotos) ----------
// Frontebene = Ebene y konstant: dort bleiben Rechtecke/Kreise/Text unverzerrt.
function fRect(x, y, z, w, u0, u1, v0, v1, fill, rx, ex){
  const a = fP(x + u0*w, y, z + v1), b = fP(x + u1*w, y, z + v0);
  return '<rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + Math.max(0.1, b[0] - a[0]).toFixed(1) + '" height="' + Math.max(0.1, b[1] - a[1]).toFixed(1) + '" rx="' + (rx || 0) + '" fill="' + fill + '" ' + (ex || '') + '/>';
}
function fCircF(x, y, z, w, u, v, r, fill, ex){
  const c = fP(x + u*w, y, z + v);
  return '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + (r*FARM_ZS).toFixed(1) + '" fill="' + fill + '" ' + (ex || '') + '/>';
}
function fTxt(x, y, z, w, u, v, txt, size, fill, anchor, ex){
  const c = fP(x + u*w, y, z + v);
  return '<text class="pf-txt" x="' + c[0].toFixed(1) + '" y="' + c[1].toFixed(1) + '" font-size="' + (size*FARM_ZS).toFixed(1) + '" fill="' + fill + '" text-anchor="' + (anchor || 'middle') + '" ' + (ex || '') + '>' + txt + '</text>';
}
function farmTube(x1, y1, z1, x2, y2, z2, lift, col, sw){
  const a = fP(x1, y1, z1), b = fP(x2, y2, z2), cx = (a[0] + b[0])/2, cy = Math.min(a[1], b[1]) - lift;
  return '<path d="M' + a[0].toFixed(1) + ',' + a[1].toFixed(1) + ' Q' + cx.toFixed(1) + ',' + cy.toFixed(1) + ' ' + b[0].toFixed(1) + ',' + b[1].toFixed(1) + '" fill="none" stroke="' + (col || '#f1f3f5') + '" stroke-width="' + (sw || 1.7) + '" stroke-linecap="round"/>';
}
// geneigtes Display (vorn oben): UI mit Punktereihe, Wahlrad und Tasten
function farmScreenUI(x0, x1, yf, z, on){
  const bl = fP(x0, yf, z), br = fP(x1, yf, z), tl = fP(x0, yf - 0.55, z + 5), tr = fP(x1, yf - 0.55, z + 5);
  const Q = (u, v) => [bl[0] + u*(br[0] - bl[0]) + v*(tl[0] - bl[0]), bl[1] + u*(br[1] - bl[1]) + v*(tl[1] - bl[1])];
  const hpx = Math.abs(bl[1] - tl[1]), wpx = Math.abs(br[0] - bl[0]);
  let s = fPoly([bl, br, tr, tl], '#1b1d21', 'stroke="#3a3e45" stroke-width=".8"');
  const inner = [Q(0.04,0.1), Q(0.96,0.1), Q(0.96,0.9), Q(0.04,0.9)];
  s += fPoly(inner, on ? '#0d1115' : '#090b0d');
  if(!on) return s;
  for(let k = 0; k < 4; k++){ const c = Q(0.09, 0.22 + k*0.17); s += '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + Math.max(0.7, hpx*0.055).toFixed(1) + '" fill="' + (k === 0 ? '#3fb950' : '#5b6670') + '"/>'; }
  const dc = Q(0.44, 0.5), dr = Math.max(2, Math.min(hpx*0.32, wpx*0.16));
  s += '<circle cx="' + dc[0].toFixed(1) + '" cy="' + dc[1].toFixed(1) + '" r="' + dr.toFixed(1) + '" fill="#16221a" stroke="#3fb950" stroke-width=".6"/><circle cx="' + dc[0].toFixed(1) + '" cy="' + dc[1].toFixed(1) + '" r="' + (dr*0.35).toFixed(1) + '" fill="#3fb950"/>';
  for(let k = 0; k < 3; k++) s += fPoly([Q(0.70, 0.2 + k*0.22), Q(0.92, 0.2 + k*0.22), Q(0.92, 0.33 + k*0.22), Q(0.70, 0.33 + k*0.22)], '#46505a');
  return s;
}
// Kern: Druckbett, Teil, Portal, Druckkopf
function farmCore(c){
  const x = c.x, y = c.y, w = c.w, d = c.d, objCol = '#ff9142';
  let s = '';
  const part = (bedTop, objH) => {
    let r = '';
    if(objH > 0){ const o1 = objH*0.55, o2 = objH - o1;
      r += fBox(x + w*0.33, y + d*0.33, bedTop, w*0.34, d*0.34, o1, objCol);
      if(o2 > 0.3) r += fBox(x + w*0.4, y + d*0.4, bedTop + o1, w*0.2, d*0.2, o2, fShade(objCol, 1.12)); }
    return r;
  };
  const headFront = (hx, hy, hz, hw, fan) => fBox(hx, hy, hz, hw, 0.44, 5.0, c.headCol || '#bfc3c9')
      + (fan ? fCircF(hx, hy + 0.44, hz, 1, 0.5, 2.9, 1.7, '#14161a', 'stroke="#5b6168" stroke-width=".7"') : '')
      + fBox(hx + hw*0.3, hy + 0.1, hz - 1.7, hw*0.4, 0.2, 1.7, objCol);
  if(c.kind === 'corexy'){
    const objMax = Math.max(1, c.nzZ - c.bedLow - 2), objH = c.active ? Math.max(0.6, c.prog * objMax) : 0;
    const bedTop = c.active ? c.nzZ - 0.6 - objH : c.bedLow + 1.6;
    s += fBox(x + w*0.46, y + d*0.46, c.bedBase, 0.4, 0.4, bedTop - 1.6 - c.bedBase, '#5a6068');
    s += fBox(x + w*0.1, y + d*0.1, bedTop - 1.6, w*0.8, d*0.8, 1.6, '#5d646d');
    s += fBox(x + w*0.12, y + d*0.12, bedTop - 0.5, w*0.76, d*0.76, 0.5, c.bedPlate || '#aeb4bd');
    if(c.strip) s += fBox(x + w*0.14, y + d*0.9, bedTop - 1.2, w*0.72, 0.08, 0.7, c.strip);
    s += fRect(x, y + d*0.9 + 0.08, bedTop - 1.6, w, 0.16, 0.84, 0.15, 1.35, 'rgba(255,255,255,.28)', 0);
    s += part(bedTop, objH);
    s += fBox(x + 0.05, y + 0.05, c.nzZ + 0.4, 0.14, d - 0.1, 1.2, '#7d848e') + fBox(x + w - 0.19, y + 0.05, c.nzZ + 0.4, 0.14, d - 0.1, 1.2, '#7d848e');
    const hx = fVec('x', w*0.52), hy = fVec('y', d*0.46);
    s += '<g class="pf-heady" style="--tx:' + hy[0] + 'px;--ty:' + hy[1] + 'px;' + fAnim(2.6) + '">'
       + fBox(x + 0.1, y + d*0.2, c.nzZ + 0.5, w - 0.2, 0.16, 1.6, '#9aa1ab')
       + '<g class="pf-headx" style="--tx:' + hx[0] + 'px;--ty:' + hx[1] + 'px;' + fAnim(1.8) + '">'
       + headFront(x + w*0.2, y + d*0.17, c.nzZ - 3.6, 0.55, !c.noFan)
       + (c.heads > 1 ? fBox(x + w*0.2 + 0.3, y + d*0.17 + 0.18, c.nzZ - 5.2, 0.16, 0.16, 1.8, '#ffd23f') : '')
       + '</g></g>';
  } else { // slinger: Bett faehrt in y, Portal steigt mit dem Teil
    const objMax = Math.max(1, c.maxZ - c.bedTop - 6), objH = c.active ? Math.max(0.6, c.prog * objMax) : 0;
    const nz = c.bedTop + objH + 1.2, bv = fVec('y', d*0.24), hx = fVec('x', w*0.5), ry = y + d*0.3;
    s += '<g class="pf-bedy" style="--tx:' + bv[0] + 'px;--ty:' + bv[1] + 'px;' + fAnim(3.4) + '">'
       + fBox(x + w*0.1, y + d*0.1, c.bedTop - 1.6, w*0.8, d*0.8, 1.6, '#6b7179')
       + fBox(x + w*0.12, y + d*0.12, c.bedTop - 0.5, w*0.76, d*0.76, 0.5, c.bedPlate || '#202226')
       + fRect(x, y + d*0.9 + 0.1, c.bedTop - 0.5, w, 0.2, 0.8, 0.0, 0.5, 'rgba(255,255,255,.25)', 0)
       + part(c.bedTop, objH) + '</g>';
    c.cols.forEach(cx => { s += fBox(cx, ry, c.z + c.bh, 0.3, 0.34, c.maxZ - c.z - c.bh, c.colCol); s += fBox(cx - 0.03, ry - 0.03, c.maxZ - 2.0, 0.36, 0.4, 2.0, '#6b7077'); });
    if(c.topBeam) s += fBox(c.cols[0], ry, c.maxZ - 2.6, c.cols[c.cols.length - 1] + 0.3 - c.cols[0], 0.34, 2.6, c.colCol);
    s += fBox(x + 0.05, ry, nz + 0.4, w - 0.1, 0.36, 2.6, c.railCol || '#8d939b');
    let dots = ''; for(let k = 0; k < 9; k++) dots += fCircF(x + 0.1, ry + 0.36, nz + 0.4, w - 0.2, 0.08 + k*0.105, 1.3, 0.28, '#4d535b');
    s += dots;
    s += fBox(x + 0.0, ry - 0.1, nz - 3.2, 0.22, 0.4, 3.4, '#2f3238') + fBox(x + 0.02, ry + 0.3, nz - 2.4, 0.18, 0.08, 1.0, '#c0392b');
    s += '<g class="pf-headx" style="--tx:' + hx[0] + 'px;--ty:' + hx[1] + 'px;' + fAnim(1.8) + '">'
       + fBox(x + w*0.2, ry - 0.06, nz - 3.4, 0.56, 0.5, 5.4, '#d9dce0')
       + fCircF(x + w*0.2, ry + 0.44, nz - 3.4, 0.56, 0.5, 3.4, 1.5, '#17191c', 'stroke="#e3b341" stroke-width="1"')
       + fBox(x + w*0.2 + 0.08, ry + 0.04, nz - 5.0, 0.16, 0.16, 1.7, objCol)
       + farmTube(x + w*0.2 + 0.2, ry + 0.2, nz + 2.4, x + w*0.9, ry, nz + 5, 22, '#3b4048', 1.3)
       + farmTube(x + w*0.2 + 0.28, ry + 0.2, nz + 2.4, x + w*0.9, ry, nz + 2, 16, '#8fa3a8', 1.1) + '</g>';
  }
  return s;
}
// Fortschrittsbalken auf der Vorderkante des Regalbodens: Fuellstand = Druckfortschritt, Text = Restzeit bzw. Zustand
function farmBarTime(st){
  const m = Number(st && st.remaining_min);
  return (isFinite(m) && m >= 0) ? Math.floor(m/60) + ':' + String(Math.round(m % 60)).padStart(2, '0') : '';
}
function farmBar(o, m, st, state, prog){
  const sp = farmSupportOf(o); if(!sp) return '';
  const zb = sp.type === 'bench' ? 69 : farmBoardZ(sp, Math.max(0, Math.min((sp.levels || 3) - 1, o.level || 0))), hb = sp.type === 'bench' ? 6 : FARM_BT;
  const fy = sp.y + sp.d, u0 = (o.x - sp.x)/1 , w = m.w, pad = w*0.08;
  const col = {printing:'#ff9142', paused:'#e3b341', error:'#f85149', idle:'#3fb950', offline:'#6e7681'}[state] || '#6e7681';
  const frac = state === 'printing' || state === 'paused' ? Math.max(0.08, prog) : 1;
  const txt = state === 'printing' ? (farmBarTime(st) || Math.round(prog*100) + ' %') : (state === 'paused' ? 'II ' + farmBarTime(st) : t('farm_bar_' + state));
  const a = fP(o.x + pad, fy, zb + hb - 0.8), b = fP(o.x + w - pad, fy, zb + 0.8), ww = b[0] - a[0], hh = b[1] - a[1];
  if(ww < 8 || hh < 3) return '';
  const rx = hh/2;
  let r = '<g class="pf-bar" pointer-events="none"><rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + hh.toFixed(1) + '" rx="' + rx.toFixed(1) + '" fill="#11151a" stroke="rgba(0,0,0,.6)" stroke-width=".5"/>';
  r += '<rect x="' + (a[0] + 0.4).toFixed(1) + '" y="' + (a[1] + 0.4).toFixed(1) + '" width="' + Math.max(hh - 0.8, (ww - 0.8)*frac).toFixed(1) + '" height="' + (hh - 0.8).toFixed(1) + '" rx="' + (rx - 0.4).toFixed(1) + '" fill="' + col + '" opacity="' + (state === 'offline' ? '.55' : '1') + '"/>';
  r += '<text x="' + (a[0] + ww/2).toFixed(1) + '" y="' + (a[1] + hh*0.5 + hh*0.24).toFixed(1) + '" text-anchor="middle" font-size="' + (hh*0.62).toFixed(1) + '" font-weight="700" fill="#fff" stroke="rgba(0,0,0,.55)" stroke-width=".35" paint-order="stroke">' + matEsc(txt) + '</text></g>';
  return r;
}
function farmPrinterSvg(o){
  const m = FARM_MODELS[o.model] || FARM_MODELS.bambu_x1c, st = FARM.status[o.printer_id];
  const state = o.printer_id ? farmState(st) : 'offline';
  const active = state === 'printing' || state === 'paused', prog = active ? farmProg(st) : 0;
  const z = farmZ(o), fw = m.fw || m.w, fd = m.fd || m.d, h = m.h;
  const x = o.x + (m.w - fw)/2, y = o.y + (m.d - fd)/2, w = fw, d = fd, fy = y + d;
  const online = state !== 'offline';
  const bh = m.bh || 4, th = m.th || 7, bodyR = fShade(m.sideCol || m.body, m.sideCol ? 0.78 : 0.62);
  const F = (u0, u1, v0, v1, fill, ex) => fFq('L', x, y, z, w, d, u0, u1, v0, v1, fill, ex || '');
  const midV = (bh + h - th)/2;
  const lightPoly = zz => '<g class="pf-light">' + fPoly([fP(x+0.1,y+0.1,z+zz),fP(x+w-0.1,y+0.1,z+zz),fP(x+w-0.1,y+d-0.1,z+zz),fP(x+0.1,y+d-0.1,z+zz)], 'rgba(255,250,235,.5)') + '</g>';
  const topPoly = (col, extra) => fRoundPoly([fP(x,y,z+h),fP(x+w,y,z+h),fP(x+w,y+d,z+h),fP(x,y+d,z+h)], col, extra || '', 3.2);
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" data-state="' + state + '" class="pf-g">';
  { const sc = fP(x + w/2, y + d*0.72, z); s += '<ellipse cx="' + sc[0].toFixed(1) + '" cy="' + (sc[1] + 0.5).toFixed(1) + '" rx="' + (w*FARM_TW*0.62).toFixed(1) + '" ry="' + (Math.max(3, d*FARM_KY*0.55)).toFixed(1) + '" fill="url(#pfShadow)" pointer-events="none"/>'; }
  if(m.style === 'enc'){
    const inner = h - th - bh;
    s += fBox(x, y, z, w, d, bh, m.body);
    s += fWall('Y', x, y, z, w, d, bh, h - th, '#15171a') + fWall('X', x, y, z, w, d, bh, h - th, '#101215');
    s += fBox(x + 0.2, y + 0.25, z + bh, 0.07, 0.07, inner, '#838992') + fBox(x + 0.42, y + 0.25, z + bh, 0.07, 0.07, inner, '#838992');
    s += fBox(x + w*0.6, y + 0.14, z + bh + inner*0.3, w*0.26, 0.52, inner*0.55, '#0e1012');
    s += farmCore({kind:'corexy', x:x, y:y, w:w, d:d, z:z, nzZ:z + h - th - 9, bedLow:z + bh + 3, bedBase:z + bh, prog:prog, active:active, heads:m.heads || 1, strip:m.strip});
    s += lightPoly(h - th - 0.4);
    s += fFq('R', x, y, z, w, d, 0, 1, bh, h - th, bodyR);
    if(m.side === 'glass') s += fFq('R', x, y, z, w, d, 0.08, 0.92, bh + 5, h - th - 4, 'rgba(22,26,32,.72)', 'stroke="#545b65" stroke-width=".8"');
    else if(m.logo !== false){
      s += fFq('R', x, y, z, w, d, 0.40, 0.62, midV - 7, midV + 9, m.logoCol || '#17191c');
      s += fFq('R', x, y, z, w, d, 0.40, 0.62, midV + 1.5, midV + 2.5, bodyR);
    }
    // Frontscheibe + Rahmen
    s += F(0.035, 0.965, bh, h - th, 'rgba(14,18,23,' + (m.glassA || 0.7) + ')', 'stroke="' + (m.frameLine || '#6b727c') + '" stroke-width="1" data-sharp="1"');
    s += F(0.07, 0.19, bh + 2, h - th - 2, 'rgba(255,255,255,.05)', 'data-sharp="1"') + F(0.2, 0.25, bh + 2, h - th - 2, 'rgba(255,255,255,.04)', 'data-sharp="1"');
    if(m.pillar) s += F(0, 0.04, bh, h, m.pillar);
    [[0.075, h - th - 2.4], [0.12, h - th - 2.4], [0.075, bh + 2.4], [0.12, bh + 2.4]].forEach(c => { s += fCircF(x, fy, z, w, c[0], c[1], 0.75, '#1b1d21', 'stroke="#4a4f57" stroke-width=".5"'); });
    // Griff
    s += fRect(x, fy, z, w, 0.915, 0.965, midV - 4.2, midV + 4.2, '#d9dde2', 2.2, 'stroke="#8f959d" stroke-width=".5"');
    s += fTxt(x, fy, z, w, 0.94, midV - 0.6, 'Bambu Lab', 1.3, '#6c727a', 'middle', 'transform="rotate(-90 ' + fP(x + 0.94*w, fy, z + midV)[0].toFixed(1) + ' ' + fP(x + 0.94*w, fy, z + midV)[1].toFixed(1) + ')"');
    // Kopfband
    s += F(0, 1, h - th, h, fShade(m.lid, 0.84)) + fFq('R', x, y, z, w, d, 0, 1, h - th, h, fShade(m.sideCol || m.lid, 0.7));
    s += F(0.0, 1, h - th, h - th + 0.5, 'rgba(0,0,0,.28)');
    if(m.txt) s += fTxt(x, fy, z, w, m.txtU || 0.8, h - th*0.5 - 0.9, m.txt, th*0.42, m.txtCol || '#3d4147', 'middle', 'font-weight="600"');
    if(m.top === 'glass'){
      s += topPoly(fShade(m.lid, 1.15));
      s += fPoly([fP(x+w*0.05,y+d*0.06,z+h),fP(x+w*0.95,y+d*0.06,z+h),fP(x+w*0.95,y+d*0.94,z+h),fP(x+w*0.05,y+d*0.94,z+h)], 'rgba(20,24,29,.66)');
    } else s += topPoly(fShade(m.lid, 1.12)) + fPoly([fP(x+w*0.2,y+d*0.2,z+h),fP(x+w*0.8,y+d*0.2,z+h),fP(x+w*0.8,y+d*0.25,z+h),fP(x+w*0.2,y+d*0.25,z+h)], fShade(m.lid, 0.8));
    // Display
    if(m.screen === 'raised') s += farmScreenUI(x + w*0.03, x + w*0.41, fy - 0.05, z + h, online);
    else if(m.screen === 'flat'){
      const px = x + w*0.04, pw = w*0.36;
      s += fBox(px, fy - 0.42, z + h, pw, 0.4, 1.8, '#26282c');
      s += fRect(px, fy - 0.02, z + h, pw, 0.06, 0.58, 0.3, 1.5, online ? '#a9c2a2' : '#242a24', 0.6, 'stroke="#0d0f11" stroke-width=".5"');
      s += fCircF(px, fy - 0.02, z + h, pw, 0.8, 0.9, 0.8, '#6a6f78', 'stroke="#2a2c30" stroke-width=".4"');
    }
  } else if(m.style === 'frame'){ // P1P: offene Front/Oberseite
    s += fBox(x, y, z, w, d, bh, m.body);
    s += fWall('Y', x, y, z, w, d, bh, h - 3, '#2a2d31') + fWall('X', x, y, z, w, d, bh, h - 3, '#1d1f23');
    s += farmCore({kind:'corexy', x:x, y:y, w:w, d:d, z:z, nzZ:z + h - 12, bedLow:z + bh + 3, bedBase:z + bh, prog:prog, active:active, heads:1});
    s += fFq('R', x, y, z, w, d, 0, 1, bh, h - 3, bodyR);
    [[0,d-0.16],[w-0.16,d-0.16]].forEach(c => { s += fBox(x + c[0], y + c[1], z + bh, 0.16, 0.16, h - bh - 3, '#2b2e33'); });
    s += fBox(x, y, z + h - 3, w, 0.2, 3, m.lid) + fBox(x, y + d - 0.2, z + h - 3, w, 0.2, 3, m.lid);
    s += fRect(x, fy, z, w, 0.06, 0.38, 1.2, bh - 1.2, online ? '#a9c2a2' : '#242a24', 0.6) + fCircF(x, fy, z, w, 0.5, bh/2, 1.1, '#6a6f78');
    s += fTxt(x, fy, z, w, 0.78, h - 1.6, 'P1P', 2.2, '#9aa0a8', 'middle', 'font-weight="600"');
  } else if(m.style === 'slinger'){ // A1 / A1 mini / A2L
    const cols = m.cols === 1 ? [x + w - 0.42] : [x + 0.08, x + w - 0.4];
    s += fBox(x, y, z, w, d, bh, m.body);
    s += fBox(x + 0.05, y + 0.05, z + bh, w - 0.1, d - 0.1, 0.5, fShade(m.body, 1.08));
    s += farmCore({kind:'slinger', x:x, y:y, w:w, d:d, z:z, bh:bh, bedTop:z + bh + 3.2, maxZ:z + h, prog:prog, active:active, cols:cols, colCol:m.lid, topBeam:m.cols !== 1, railCol:'#9aa0a8'});
    // Display vorn rechts (geneigt) + Beschriftung
    s += farmScreenUI(x + w*0.6, x + w*0.9, fy - 0.04, z + bh, online);
    s += fTxt(x, fy, z, w, 0.25, bh*0.45, 'Bambu Lab', 1.6, '#6b7077', 'middle', 'font-weight="600"');
    s += fTxt(x, fy, z, w, 0.88, h - 1.4, m.cols === 1 ? 'A1 mini' : (m.txt || 'A1'), 1.6, '#e7e9ec', 'middle', 'font-weight="600"');
  } else if(m.style === 'ums'){ // UltiMaker S-Serie / UM3
    const lt = !!m.light, dh = 8, glassCol = lt ? 'rgba(135,190,222,.42)' : 'rgba(60,85,105,.34)', hm = dh + (h - 4 - dh)*0.5;
    s += fBox(x, y, z, w, d, dh, m.body);
    s += fWall('Y', x, y, z, w, d, dh, h - 4, lt ? '#a9c9da' : '#14161a') + fWall('X', x, y, z, w, d, dh, h - 4, lt ? '#8db0c3' : '#0e1013');
    s += fBox(x + w*0.08, y + 0.3, z + dh, 0.12, 0.12, h - 4 - dh, '#4a525a') + fBox(x + w*0.9, y + 0.3, z + dh, 0.12, 0.12, h - 4 - dh, '#4a525a') + fBox(x + w*0.5 - 0.03, y + 0.3, z + dh, 0.06, 0.06, h - 4 - dh, '#6b747c');
    s += farmCore({kind:'corexy', x:x, y:y, w:w, d:d, z:z, nzZ:z + h - 15, bedLow:z + dh + 3, bedBase:z + dh, prog:prog, active:active, heads:2, bedPlate:lt ? '#6f8a98' : '#aeb4bd', headCol:'#f1f3f5', noFan:false});
    s += lightPoly(h - 4.4);
    s += fFq('R', x, y, z, w, d, 0, 1, dh, h - 4, bodyR);
    s += F(0.03, 0.97, dh, h - 4, glassCol, 'stroke="' + (lt ? '#c9ced3' : '#3a4048') + '" stroke-width="1"');
    s += F(0.1, 0.24, dh + 2, h - 6, 'rgba(255,255,255,.12)');
    if(m.doors === 2) s += F(0.497, 0.503, dh, h - 4, lt ? '#dfe3e6' : '#14161a');
    const hv = lt ? '#2f6372' : '#c9ced5';
    s += fRect(x, fy, z, w, 0.04, 0.066, hm - 7, hm + 7, hv, 1.2) + fRect(x, fy, z, w, 0.934, 0.96, hm - 7, hm + 7, hv, 1.2);
    // Display unten mit Text, USB-Port, Schrauben
    s += fRect(x, fy, z, w, 0.36, 0.64, 1.3, dh - 1.5, '#0c0e11', 1, 'stroke="#2a2d31" stroke-width=".6"');
    if(online){ s += fRect(x, fy, z, w, 0.40, 0.60, dh*0.48, dh*0.48 + 0.7, '#9fd4ff', 0.3) + fRect(x, fy, z, w, 0.43, 0.57, dh*0.28, dh*0.28 + 0.5, '#57606a', 0.3); }
    s += fRect(x, fy, z, w, 0.12, 0.17, 2.6, 3.8, '#2a2d31', 0.4);
    [[0.03, 2.2], [0.97, 2.2], [0.03, h - 2.2], [0.97, h - 2.2]].forEach(c => { s += fCircF(x, fy, z, w, c[0], c[1], 0.45, lt ? '#9aa1a8' : '#555b63'); });
    s += fBox(x, y, z + h - 4, w, d, 4, m.lid);
    s += fTxt(x, fy, z, w, 0.5, h - 2.7, 'Ultimaker', 2.0, lt ? '#4e555c' : '#c9ced5', 'middle', 'font-weight="700"');
    s += farmTube(x + w*0.48, y + d*0.5, z + h, x + w*0.3, y + 0.1, z + h - 2, 22, '#f4f6f8', 1.4) + farmTube(x + w*0.52, y + d*0.5, z + h, x + w*0.7, y + 0.1, z + h - 2, 20, '#f4f6f8', 1.4);
  } else { // umopen: Ultimaker 2+ (weisser Rahmen, offene Front, Display + Drehknopf unten)
    const bw = 8, wh = '#ecedef';
    s += fBox(x, y, z, w, d, bw, wh);
    s += fWall('Y', x, y, z, w, d, bw, h - 5, '#e4e6e9') + fWall('X', x, y, z, w, d, bw, h - 5, '#d3d6da');
    s += fBox(x + w*0.28, y + 0.2, z + bw, 0.1, 0.1, h - bw - 6, '#9aa0a8') + fBox(x + w*0.62, y + 0.2, z + bw, 0.1, 0.1, h - bw - 6, '#9aa0a8');
    s += fBox(x + w*0.28 - 0.05, y + 0.12, z + bw + 7, w*0.34 + 0.2, 0.3, 1.4, '#6b7078');
    s += farmCore({kind:'corexy', x:x, y:y, w:w, d:d, z:z, nzZ:z + h - 11, bedLow:z + bw + 3, bedBase:z + bw, prog:prog, active:active, heads:1, bedPlate:'#9fc0c8', headCol:'#2f3238', noFan:true});
    s += fFq('R', x, y, z, w, d, 0, 1, bw, h - 5, fShade(wh, 0.66));
    s += F(0, 0.075, bw, h, wh) + F(0.925, 1, bw, h, wh) + F(0, 1, h - 6.5, h, wh);
    s += F(0.075, 0.925, bw, bw + 0.8, '#d7dadd');
    s += fTxt(x, fy, z, w, 0.5, h - 4.4, 'Ultimaker', 2.6, '#2d3035', 'middle', 'font-weight="700" font-style="italic"') + fTxt(x, fy, z, w, 0.73, h - 2.6, '2', 1.5, '#2d3035', 'middle');
    s += fRect(x, fy, z, w, 0.10, 0.19, 2.4, 3.8, '#2a2d31', 0.4) + fRect(x, fy, z, w, 0.115, 0.175, 3.0, 3.3, '#3b82d4', 0.2);
    s += fRect(x, fy, z, w, 0.28, 0.52, 2.0, bw - 2.0, online ? '#d9433f' : '#3a1d1d', 0.5, 'stroke="#222" stroke-width=".6"');
    if(online) s += fRect(x, fy, z, w, 0.31, 0.49, 3.6, 4.2, '#ffd9d7', 0.2) + fRect(x, fy, z, w, 0.31, 0.43, 5.0, 5.5, '#ffb3ae', 0.2);
    s += fCircF(x, fy, z, w, 0.68, bw/2, 3.2, '#f7f7f8', 'stroke="#c3c6ca" stroke-width=".8"') + fCircF(x, fy, z, w, 0.68, bw/2, 2.0, '#ebecee', 'stroke="#d0d3d6" stroke-width=".5"');
    [[0.03, 2.2], [0.97, 2.2], [0.03, h - 3], [0.97, h - 3]].forEach(c => { s += fCircF(x, fy, z, w, c[0], c[1], 0.5, '#8d9298'); });
    s += topPoly('rgba(52,56,62,.22)', 'stroke="#aeb3b9" stroke-width=".8"');
    [[0, 0], [w - 0.3, 0], [0, d - 0.3], [w - 0.3, d - 0.3]].forEach(c => { s += fBox(x + c[0], y + c[1], z + h - 1.6, 0.3, 0.3, 1.6, '#2c2f34'); });
    s += fBox(x + 0.3, y + 0.05, z + h - 0.9, w - 0.6, 0.12, 0.9, '#8d9298') + fBox(x + 0.3, y + d - 0.17, z + h - 0.9, w - 0.6, 0.12, 0.9, '#8d9298');
    s += farmTube(x + w*0.26, y + d*0.45, z + h, x + w*0.3, y + 0.1, z + h - 2, 34, '#f4f6f8', 1.5) + farmTube(x + w*0.27, y + d*0.45, z + h, x + w*0.31, y + 0.1, z + h - 3, 30, '#26282c', 2.6);
  }
  const lampPos = fP(x + w, y + d, z + h - 3);
  s += '<circle class="pf-lamp" cx="' + lampPos[0].toFixed(1) + '" cy="' + lampPos[1].toFixed(1) + '" r="2.2" style="' + fAnim(1.4) + '"/>';
  const wp = fP(x + w/2, y + d/2, z + h + 26);
  s += '<g class="pf-warn" transform="translate(' + wp[0].toFixed(1) + ',' + wp[1].toFixed(1) + ')" style="' + fAnim(0.9) + '"><polygon points="0,-11 11,9 -11,9" fill="#ff5d5d" stroke="#fff" stroke-width="1.2"/><text y="6" text-anchor="middle" font-size="13" font-weight="700" fill="#fff">!</text></g>';
  s += farmBar(o, m, st, state, prog);
  let lp = fP(o.x + m.w/2, o.y + m.d, z);
  { const sp = farmSupportOf(o); if(sp){ const zb = sp.type === 'bench' ? 69 : farmBoardZ(sp, Math.max(0, Math.min((sp.levels || 3) - 1, o.level || 0))); lp = fP(o.x + m.w/2, sp.y + sp.d, zb); lp[1] -= 5; } }
  const nm = (farmPrinterName(o) || '').slice(0, 18);
  if(nm) s += '<text class="pf-label" x="' + lp[0].toFixed(1) + '" y="' + (lp[1] + 14).toFixed(1) + '" text-anchor="middle">' + matEsc(nm) + '</text>';
  return s + farmHit(o, m.w, m.d, h) + '</g>';
}
// ---------- AMS: dunkle Box, Feeder-Kegel, Haube, Rollen in echter Farbe ----------
function farmAmsRoll(x, yr, z, w, u0, u1, v0, R, color, remain, empty, noData){
  // Rolle von vorn: Filament-Zylinder (Hoehe = Durchmesser) + durchscheinende Flansche
  const vc = v0 + R, hub = 3.2;
  let s = '';
  if(!empty){
    const rem = (remain == null || remain < 0) ? 100 : remain, rf = hub + (R - 1.2 - hub)*Math.max(0.12, Math.min(1, rem/100));
    const c = noData ? '#8c939c' : color, uu0 = u0 + (u1 - u0)*0.14, uu1 = u1 - (u1 - u0)*0.14, rr = Math.max(hub + 0.5, rf);
    s += fRect(x, yr, z, w, uu0, uu1, vc - rr, vc + rr, c, 1.2);
    s += fRect(x, yr, z, w, uu0, uu1, vc + rr*0.45, vc + rr, 'rgba(255,255,255,.22)', 1.2);
    s += fRect(x, yr, z, w, uu0, uu1, vc - rr, vc - rr*0.5, 'rgba(0,0,0,.28)', 1.2);
  }
  const fl = (u0 + (u1 - u0)*0.02), fl2 = (u0 + (u1 - u0)*0.14), fr1 = (u1 - (u1 - u0)*0.14), fr2 = (u1 - (u1 - u0)*0.02);
  s += fRect(x, yr, z, w, fl, fl2, v0, v0 + 2*R, 'rgba(235,240,245,.50)', 1.5, 'stroke="#aab3bd" stroke-width=".5"');
  s += fRect(x, yr, z, w, fr1, fr2, v0, v0 + 2*R, 'rgba(235,240,245,.50)', 1.5, 'stroke="#aab3bd" stroke-width=".5"');
  return s;
}
function farmAmsSvg(o){
  const m = FARM_AMS_MODELS[o.model] || FARM_AMS_MODELS.ams, z = farmZ(o), x = o.x, h = m.h, w = m.w;
  const onPr = !!farmPrinterUnder(o), y = o.y + (onPr ? 0.4 : 0), d = m.d - (onPr ? 0.4 : 0), fy = y + d;
  const slots = farmAmsSlots(o), n = m.slots, R = 9.5;
  const slotData = k => { const sl = slots ? slots[k] : null; const empty = !!slots && (!sl || !!sl.empty); return {sl:sl, empty:empty, color:sl && !empty ? fHex(sl.color, '#888888') : '#888888', remain:sl ? sl.remain : null}; };
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-g pf-ams">';
  if(m.style === 'lite'){
    const yr = y + d*0.6, yb = y + d*0.3;
    s += fBox(x + 0.1, y + d*0.2, z, w - 0.2, d*0.6, 2.4, '#7a8089');
    s += fBox(x + w*0.46, y + d*0.4, z + 2.4, w*0.08, 0.3, 28, '#c6c9ce');
    for(let k = 3; k >= 0; k--){
      const row = k < 2 ? 0 : 1, u0 = row ? 0.5 + (k - 2)*0.25 : k*0.25, v0 = row ? 13 : 3, sd = slotData(k);
      s += farmAmsRoll(x, row ? yb : yr, z, w, u0 + 0.01, u0 + 0.24, v0, R, sd.color, sd.remain, sd.empty, !slots);
      s += fRect(x, row ? yb : yr, z, w, u0 + 0.06, u0 + 0.19, v0 + 2*R + 0.2, v0 + 2*R + 3.6, '#2f3238', 1.2) + fCircF(x, row ? yb : yr, z, w, u0 + 0.125, v0 + 2*R + 2.0, 0.7, '#e0a53a');
    }
    s += farmTube(x + w*0.2, yb, z + 34, x - 0.4, yb, z + 24, 16, '#3b4048', 1.2) + farmTube(x + w*0.32, yb, z + 34, x - 0.4, yb, z + 20, 12, '#8fa3a8', 1.0);
    return s + farmHit(o, w, d, h) + '</g>';
  }
  const bh = 11, yr = y + d*0.5, ams2 = o.model !== 'ams';
  s += fBox(x, y, z, w, d, bh, m.body);
  for(let k = 0; k < n; k++){
    const uc = (k + 0.5)/n, cb = 0.30/n, ct = 0.24/n;
    s += fPoly([fP(x + (uc - cb)*w, fy, z + 1.2), fP(x + (uc + cb)*w, fy, z + 1.2), fP(x + (uc + ct)*w, fy, z + bh - 2.2), fP(x + (uc - ct)*w, fy, z + bh - 2.2)], ams2 ? '#212326' : '#d4d6da', 'stroke="' + (ams2 ? '#3a3d42' : '#9aa0a8') + '" stroke-width=".5"');
    s += fRect(x, fy, z, w, uc - 0.11/n, uc + 0.11/n, bh - 2.2, bh - 0.6, '#e0a53a', 0.5) + fRect(x, fy, z, w, uc - 0.06/n, uc + 0.06/n, bh - 1.8, bh - 1.0, '#7a5a1c', 0.3);
  }
  s += fFq('L', x, y, z, w, d, 0, 1, 0, bh, 'rgba(24,26,30,.38)');
  for(let k = 0; k < n; k++){ const sd = slotData(k); s += farmAmsRoll(x, yr, z, w, k/n + 0.003, (k + 1)/n - 0.003, bh, R, sd.color, sd.remain, sd.empty, !slots); }
  s += fFq('R', x, y, z, w, d, 0, 1, 0, bh, fShade(m.body, 0.7)) + fFq('R', x, y, z, w, d, 0.02, 0.98, bh, h, 'rgba(200,220,235,.10)');
  s += fPoly([fP(x,fy,z+bh),fP(x+w,fy,z+bh),fP(x+w,fy,z+h-4),fP(x+w*0.965,fy,z+h),fP(x+w*0.035,fy,z+h),fP(x,fy,z+h-4)], 'rgba(200,220,235,.12)', 'stroke="#9aa4ae" stroke-width=".7"');
  s += fPoly([fP(x,y,z+h),fP(x+w,y,z+h),fP(x+w,fy,z+h),fP(x,fy,z+h)], 'rgba(200,220,235,.20)', 'stroke="#9aa4ae" stroke-width=".6"');
  s += fRect(x, fy, z, w, 0, 1, bh - 0.5, bh + 0.4, fShade(m.body, 1.3), 0);
  s += fTxt(x, fy, z, w, 0.07, bh - 3.0, o.model === 'amsht' ? 'AMS HT' : (ams2 ? 'AMS 2 Pro' : 'AMS'), 2.6, 'rgba(235,238,242,.85)', 'start', 'font-weight="700"');
  s += fCircF(x, fy, z, w, 0.94, bh - 2.0, 0.6, '#3fb950');
  return s + farmHit(o, w, d, h) + '</g>';
}
function farmPrinterName(o){
  if(o.type === 'ams'){ const p = FARM.printers.find(p => p.id === o.printer_id); return p ? 'AMS ' + ((o.ams_unit || 0) + 1) + ' · ' + p.name : (FARM_AMS_MODELS[o.model] || {}).name; }
  const p = FARM.printers.find(p => p.id === o.printer_id); return p ? p.name : '';
}

// ---------- Raum-Objekte an der Rueckwand: Abluft, Sensor-Anzeige, Kamera, Leuchte (v2.29.0) ----------
const FARM_ROOM = {fan:{w:2, h:40}, lamp:{w:1.2, h:14}, camera:{w:0.9, h:20}};
const FARM_WALLH = 290;
FARM.vals = {}; FARM.sw = {}; FARM.hist = {}; FARM.sig2 = {extras:[], cameras:[], topics:[]};
function farmRoomDims(o){
  if(o.kind === 'sensor'){ const n = o.topic2 ? 2 : 1; return {w:Math.max(2, Math.min(6, o.w || 4)), d:0.2, h:(n*38 + 8)/FARM_ZS}; }
  const m = FARM_ROOM[o.kind] || FARM_ROOM.fan; return {w:m.w, d:0.2, h:m.h};
}
function farmNum(v){
  if(v == null) return NaN;
  const s = String(v).replace(',', '.'), n = parseFloat(s);
  if(isFinite(n)) return n;
  const m = s.match(/-?\d+(\.\d+)?/); return m ? parseFloat(m[0]) : NaN;
}
function farmOn(o){
  const v = o.topic ? FARM.vals[o.topic] : null;
  if(v != null){
    const list = String(o.on_vals || 'on,1,true,ein,an').toLowerCase().split(',').map(x => x.trim()).filter(Boolean);
    return list.includes(String(v).trim().toLowerCase());
  }
  return FARM.sw[o.id] === 'on';
}
function farmHistPush(){
  const seen = new Set();
  FARM.layout.objects.forEach(o => {
    if(o.type !== 'room' || o.kind !== 'sensor') return;
    [o.topic, o.topic2].forEach(tp => {
      if(!tp || seen.has(tp)) return; seen.add(tp);
      const n = farmNum(FARM.vals[tp]); if(!isFinite(n)) return;
      const h = FARM.hist[tp] = FARM.hist[tp] || []; h.push(n); if(h.length > 90) h.shift();
    });
  });
}
function farmFanSvg(o, x, z, w, h){
  const on = farmOn(o), c = fP(x + w/2, 0, z + h/2), r = h*0.42*FARM_ZS, top = z + h, ceil = FARM_WALLH - 6;
  let s = '';
  if(top + 14 < ceil){ // Abluftkanal bis zur Decke
    s += fRect(x, 0, top - 2, w, 0.22, 0.78, 0, ceil - top + 2, '#2b323b', 0, 'stroke="#1b2128" stroke-width=".7"');
    for(let zz = top + 8; zz < ceil - 6; zz += 14) s += fRect(x, 0, zz, w, 0.2, 0.8, 0, 2, '#3b444f', 0);
    s += fRect(x, 0, ceil, w, 0.14, 0.86, 0, 6, '#3b444f', 1, 'stroke="#1b2128" stroke-width=".6"');
    if(on){ const p = fP(x + w/2, 0, top + 10), run = Math.max(10, (ceil - top - 16)*FARM_ZS);
      for(let k = 0; k < 3; k++) s += '<path class="pf-air" d="M' + (p[0] - 4).toFixed(1) + ',' + p[1].toFixed(1) + ' l4,-5 l4,5" fill="none" stroke="#9fd0ff" stroke-width="1.4" stroke-linecap="round" style="--air:' + run.toFixed(0) + 'px;animation-delay:-' + (k*0.55).toFixed(2) + 's"/>'; }
  }
  s += fRect(x, 0, z, w, 0, 1, 0, h, '#3a424c', 4, 'stroke="#1c2229" stroke-width="1"');
  s += fRect(x, 0, z, w, 0.04, 0.96, 2, h - 2, '#2c333c', 3);
  s += '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + (r*1.08).toFixed(1) + '" fill="#0d1115" stroke="#59626d" stroke-width="1.2"/>';
  let bl = ''; for(let k = 0; k < 5; k++) bl += '<path transform="rotate(' + (k*72) + ')" d="M0,0 C' + (r*0.15).toFixed(1) + ',' + (-r*0.5).toFixed(1) + ' ' + (r*0.75).toFixed(1) + ',' + (-r*0.8).toFixed(1) + ' ' + (r*0.92).toFixed(1) + ',' + (-r*0.15).toFixed(1) + ' C' + (r*0.6).toFixed(1) + ',' + (-r*0.1).toFixed(1) + ' ' + (r*0.3).toFixed(1) + ',0 0,0Z" fill="#7d8792" stroke="#4a525c" stroke-width=".5"/>';
  s += '<g transform="translate(' + c[0].toFixed(1) + ',' + c[1].toFixed(1) + ')"><g class="pf-spin' + (on ? ' on' : '') + '">' + bl + '<circle r="' + (r*0.16).toFixed(1) + '" fill="#4a525c"/></g>'
     + '<circle r="' + r.toFixed(1) + '" fill="none" stroke="#59626d" stroke-width=".8" stroke-dasharray="1.5 2.5"/><path d="M' + (-r).toFixed(1) + ',0 H' + r.toFixed(1) + ' M0,' + (-r).toFixed(1) + ' V' + r.toFixed(1) + '" stroke="#59626d" stroke-width=".6" opacity=".7"/></g>';
  const led = fP(x + w*0.88, 0, z + 4);
  s += '<circle cx="' + led[0].toFixed(1) + '" cy="' + led[1].toFixed(1) + '" r="1.8" fill="' + (on ? '#3fb950' : '#6e7681') + '"/>';
  return s;
}
function farmLampSvg(o, x, z, w, h){
  const on = farmOn(o); let s = '';
  if(on){
    const lo = Math.max(0, z - 70);
    s += fPoly([fP(x + 0.1, 0.2, z), fP(x + w - 0.1, 0.2, z), fP(x + w + 1.8, 0.2, lo), fP(x - 1.8, 0.2, lo)], 'rgba(255,226,140,.15)', 'pointer-events="none"');
    const g = fP(x + w/2, 0, z + h*0.3); s += '<circle cx="' + g[0].toFixed(1) + '" cy="' + g[1].toFixed(1) + '" r="' + (h*1.1*FARM_ZS).toFixed(1) + '" fill="rgba(255,226,140,.16)" pointer-events="none"/>';
  }
  s += fRect(x, 0, z + h - 3, w, 0.35, 0.65, 0, 3, '#4a525c', 1);
  s += fRect(x, 0, z, w, 0, 1, 0, h*0.8, on ? '#ffe9a8' : '#59626d', 3, 'stroke="#1c2229" stroke-width=".8"');
  s += fRect(x, 0, z, w, 0.08, 0.92, h*0.15, h*0.35, on ? '#fff6d6' : '#6a737e', 2);
  return s;
}
function farmCamSvg(o, x, z, w, h){
  let s = fBox(x + w*0.38, 0, z + 12, 0.2, 0.16, 8, '#6a727c');
  s += fBox(x + w*0.3, 0.1, z + 7, 0.28, 0.5, 4, '#59626d');
  s += fBox(x, 0.1, z + 2, w*0.95, 0.75, 10.5, '#dfe3e8');
  s += fBox(x - 0.04, 0.08, z + 12, w*0.95 + 0.08, 0.8, 1.4, '#b9bec6');
  const fy = 0.1 + 0.75;
  s += fCircF(x, fy, z + 2, w*0.95, 0.5, 5.2, 3.6, '#101216', 'stroke="#5b6168" stroke-width=".8"');
  s += fCircF(x, fy, z + 2, w*0.95, 0.5, 5.2, 2.2, '#1f3a5a');
  s += fCircF(x, fy, z + 2, w*0.95, 0.42, 6.2, 0.7, 'rgba(255,255,255,.75)');
  if(o.cam) s += fCircF(x, fy, z + 2, w*0.95, 0.88, 9.0, 0.8, '#ff4d4d', 'class="pf-rec"');
  return s;
}
function farmSensorSvg(o){
  const dm = farmRoomDims(o), pw = dm.w*FARM_TW, n = o.topic2 ? 2 : 1, ph = n*38 + 8, a = fP(o.x, 0, (o.z || 0) + dm.h);
  let s = '<g transform="translate(' + a[0].toFixed(1) + ',' + a[1].toFixed(1) + ')">';
  s += '<rect width="' + pw + '" height="' + ph + '" rx="4" fill="#10161d" stroke="#3a424c" stroke-width="1.2"/><rect x="1.5" y="1.5" width="' + (pw - 3) + '" height="' + (ph - 3) + '" rx="3" fill="url(#pfSheen)" pointer-events="none"/>';
  for(let c = 0; c < n; c++){
    const suf = c ? '2' : '', tp = o['topic' + suf], nm = o[c ? 'name2' : 'name1'] || '', un = o['unit' + suf] || '', kd = o[c ? 'k2' : 'k1'] || 'other';
    const col = {temp:'#ff9142', hum:'#58a6ff', other:'#3fb950'}[kd] || '#3fb950', y0 = 4 + c*38, v = tp ? FARM.vals[tp] : null, num = farmNum(v);
    const txt = !tp ? '' : (v == null ? '–' : (isFinite(num) ? String(Math.round(num*10)/10) : String(v).slice(0, 8)));
    s += '<text class="pf-txt" x="6" y="' + (y0 + 9) + '" font-size="7.5" fill="#8b98a6">' + matEsc(nm) + '</text>';
    s += '<text class="pf-txt" x="6" y="' + (y0 + 29) + '" font-size="' + (pw >= 110 ? 17 : 14) + '" font-weight="700" fill="#e6edf3" text-anchor="start">' + matEsc(txt) + '<tspan font-size="8.5" font-weight="400" fill="' + col + '" dx="2">' + matEsc(un) + '</tspan></text>';
    const hs = (tp && FARM.hist[tp]) || [], gx = pw*0.5, gw = pw - gx - 6, gy = y0 + 6, gh = 26;
    if(hs.length >= 2){
      const mn = Math.min.apply(null, hs), mx = Math.max.apply(null, hs), rg = (mx - mn) || 1;
      const pts = hs.map((val, i) => (gx + gw*i/(hs.length - 1)).toFixed(1) + ',' + (gy + gh - 2 - (gh - 4)*(val - mn)/rg).toFixed(1)).join(' ');
      s += '<polyline points="' + pts + '" fill="none" stroke="' + col + '" stroke-width="1.3" stroke-linejoin="round" stroke-linecap="round"/>';
    } else if(tp) s += '<line x1="' + gx + '" y1="' + (gy + gh/2) + '" x2="' + (gx + gw) + '" y2="' + (gy + gh/2) + '" stroke="#3a424c" stroke-dasharray="2 2"/>';
    if(c < n - 1) s += '<line x1="5" y1="' + (y0 + 35) + '" x2="' + (pw - 5) + '" y2="' + (y0 + 35) + '" stroke="#232a33"/>';
  }
  return s + '</g>';
}
function farmRoomSvg(o){
  const dm = farmRoomDims(o), z = o.z || 0, x = o.x, w = dm.w, h = dm.h;
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-g pf-room" data-kind="' + o.kind + '">';
  s += '<polygon class="pf-hit" points="' + fPts([fP(x - 0.1, 0, z - 3), fP(x + w + 0.1, 0, z - 3), fP(x + w + 0.1, 0, z + h + 3), fP(x - 0.1, 0, z + h + 3)]) + '"/>';
  if(o.kind === 'fan') s += farmFanSvg(o, x, z, w, h);
  else if(o.kind === 'lamp') s += farmLampSvg(o, x, z, w, h);
  else if(o.kind === 'camera') s += farmCamSvg(o, x, z, w, h);
  else s += farmSensorSvg(o);
  if(o.label) s += fTxt(x, 0, z, w, 0.5, -8, matEsc(o.label), 6.5, '#9aa7b4');
  return s + '</g>';
}
function farmRoomSig(o){
  if(o.kind === 'fan' || o.kind === 'lamp') return (farmOn(o) ? 1 : 0) + '|' + (o.topic || '') + '|' + (o.label || '');
  if(o.kind === 'sensor') return [o.topic, o.topic2].map(tp => tp ? (FARM.vals[tp] + ':' + ((FARM.hist[tp] || []).length)) : '-').join('|');
  return String(o.cam || '');
}
function farmRoomTip(o){
  let h = '<b>' + matEsc(o.label || t('farm_' + o.kind)) + '</b>';
  if(o.kind === 'fan' || o.kind === 'lamp'){
    const known = (o.topic && FARM.vals[o.topic] != null) || FARM.sw[o.id], on = farmOn(o);
    h += '<br><span class="pf-st pf-st-' + (on ? 'idle' : 'offline') + '">' + matEsc(t(on ? 'farm_tip_on' : 'farm_tip_off')) + '</span>' + (known ? '' : ' <span class="dim">(' + matEsc(t('farm_tip_unknown')) + ')</span>');
    if(o.ref) h += '<br><span class="dim">' + matEsc(t('farm_tip_click_toggle')) + '</span>';
  } else if(o.kind === 'sensor'){
    [['topic','name1','unit'], ['topic2','name2','unit2']].forEach(f => {
      if(!o[f[0]]) return;
      const v = FARM.vals[o[f[0]]];
      h += '<br>' + matEsc(o[f[1]] || o[f[0]]) + ': ' + (v == null ? '–' : matEsc(String(v)) + ' ' + matEsc(o[f[2]] || ''));
    });
  } else {
    const nm = farmCamName(o.cam);
    h += '<br>' + (nm ? matEsc(nm) + '<br><span class="dim">' + matEsc(t('farm_tip_click_cam')) + '</span>' : '<span class="dim">' + matEsc(t('farm_tip_unassigned')) + '</span>');
  }
  return h;
}
function farmCamName(ref){
  if(!ref) return '';
  if(ref.startsWith('p:')){ const p = FARM.printers.find(q => q.id === ref.slice(2)); return p ? p.name : ''; }
  const c = (FARM.sig2.cameras || []).find(q => q.ref === ref); return c ? c.name : '';
}
function farmSvgPt(ev){
  const svg = document.getElementById('farmSvg'), pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
  return pt.matrixTransform(svg.querySelector('g').getScreenCTM().inverse());
}
function farmNewRoom(kind, id){
  const dm = farmRoomDims({kind:kind, w:4, topic2:''}), z = {fan:200, lamp:150, camera:200, sensor:120}[kind] || 150;
  let x = 0.5;
  const occ = (xx) => FARM.layout.objects.some(q => q.type === 'room' && Math.abs((q.z || 0) - z) < 60 && xx < q.x + farmRoomDims(q).w && xx + dm.w > q.x);
  for(let xx = 0.5; xx + dm.w <= FARM_W; xx += 0.5){ if(!occ(xx)){ x = xx; break; } }
  const o = {id:id, type:'room', kind:kind, x:x, y:0, z:z, level:0, label:''};
  if(kind === 'sensor'){ o.w = 4; o.k1 = 'temp'; o.unit = '°C'; o.k2 = 'hum'; o.unit2 = '%'; }
  return o;
}
function farmSetRoom(k, v){
  const o = FARM.sel && farmObj(FARM.sel); if(!o || o.type !== 'room') return;
  if(['x','z','w'].includes(k)){ v = parseFloat(String(v).replace(',', '.')); if(!isFinite(v)) return; }
  else v = String(v).trim();
  o[k] = v; farmClamp(o); farmRedraw(); farmRenderSide(); farmSave();
}
function farmPickSensor(ch, ref){
  const o = FARM.sel && farmObj(FARM.sel); if(!o || o.type !== 'room') return;
  const e = (FARM.sig2.extras || []).find(q => q.ref === ref); if(!e) return;
  const suf = ch === 2 ? '2' : '';
  o['topic' + suf] = e.topic; o['unit' + suf] = e.unit || ''; o[ch === 2 ? 'name2' : 'name1'] = e.name;
  o[ch === 2 ? 'k2' : 'k1'] = e.display === 'temperature' ? 'temp' : (e.display === 'humidity' ? 'hum' : 'other');
  farmClamp(o); farmRedraw(); farmRenderSide(); farmSave();
}
async function farmToggle(o){
  if(!o.ref) return;
  const to = farmOn(o) ? 'off' : 'on';
  FARM.sw[o.id] = to; farmRefreshDynamic();
  try{
    const r = await fetch('/api/farm/switch', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ref:o.ref, action:to})});
    if(!r.ok){ delete FARM.sw[o.id]; const j = await r.json().catch(() => ({})); showToast(j.error || 'Fehler beim Schalten.', 'err'); farmRefreshDynamic(); }
  }catch(e){ delete FARM.sw[o.id]; farmRefreshDynamic(); }
}
// v2.30.0: G-Code-Datei auf einen Drucker der Werkstatt ziehen = wie Ablegen auf dem Hochlade-Feld der Drucker-Karte
function farmDropTarget(ev){
  const g = ev.target.closest ? ev.target.closest('[data-oid]') : null, o = g ? farmObj(g.getAttribute('data-oid')) : null;
  return (o && (o.type === 'printer' || o.type === 'ams')) ? {o:o, g:g} : null;
}
function farmDropClear(){ document.querySelectorAll('.pf-dropover').forEach(e => e.classList.remove('pf-dropover')); }
function farmDragOver(ev){
  if(!ev.dataTransfer || !Array.from(ev.dataTransfer.types || []).includes('Files')) return;
  ev.preventDefault(); farmDropClear();
  const d = farmDropTarget(ev); if(d) d.g.classList.add('pf-dropover');
}
function farmDragLeave(ev){ if(!ev.relatedTarget || !ev.currentTarget.contains(ev.relatedTarget)) farmDropClear(); }
async function farmDrop(ev){
  if(!ev.dataTransfer || !ev.dataTransfer.files || !ev.dataTransfer.files.length) return;
  ev.preventDefault(); farmDropClear();
  const d = farmDropTarget(ev);
  if(!d){ showToast(t('farm_drop_none'), 'err'); return; }
  const pid = d.o.printer_id;
  if(!pid){ showToast(t('farm_drop_unassigned'), 'err'); return; }
  const st = FARM.status[pid], type = (st && st.type) || ((FARM.printers.find(q => q.id === pid) || {}).type);
  const zone = document.getElementById('dz-' + pid) || document.createElement('div');
  const fake = {preventDefault(){}, currentTarget:zone, dataTransfer:ev.dataTransfer};
  if(type === 'bambu') await dzDrop(fake, pid);
  else if(type === 'ultimaker') await dzDropUltimaker(fake, pid);
  else showToast(t('farm_drop_unsupported'), 'err');
}
function farmClick(ev){
  if(FARM.edit) return;
  const g = ev.target.closest ? ev.target.closest('[data-oid]') : null; if(!g) return;
  const o = farmObj(g.getAttribute('data-oid')); if(!o || o.type !== 'room') return;
  if(o.kind === 'fan' || o.kind === 'lamp') farmToggle(o);
  else if(o.kind === 'camera' && o.cam){ if(o.cam.startsWith('p:')) openCam(o.cam.slice(2)); else if(o.cam.startsWith('c:')) openExternalCam(o.cam.slice(2)); }
}
function farmRoomProps(o){
  const E = (v) => matEsc(v == null ? '' : String(v));
  const txt = (k, lab) => '<label>' + E(t(lab)) + '</label><input type="text" value="' + E(o[k]) + '" onchange="farmSetRoom(\'' + k + '\',this.value)">';
  const nu = (k, lab, min, max, step) => '<label>' + E(t(lab)) + '</label><input type="number" min="' + min + '" max="' + max + '" step="' + step + '" value="' + (o[k] == null ? 0 : o[k]) + '" onchange="farmSetRoom(\'' + k + '\',this.value)">';
  const ex = FARM.sig2.extras || [];
  const sel = (k, lab, opts, cur) => '<label>' + E(t(lab)) + '</label><select onchange="farmSetRoom(\'' + k + '\',this.value)"><option value="">' + E(t('farm_pick')) + '</option>'
    + opts.map(p => '<option value="' + E(p[0]) + '"' + (p[0] === cur ? ' selected' : '') + '>' + E(p[1]) + '</option>').join('') + '</select>';
  let h = '<div><b>' + E(t('farm_' + o.kind)) + '</b></div>' + txt('label', 'farm_label') + nu('x', 'farm_xpos', 0, 22, 0.5) + nu('z', 'farm_height', 0, 280, 5);
  const dl = '<datalist id="farmTopics">' + (FARM.sig2.topics || []).map(tp => '<option value="' + E(tp) + '">').join('') + '</datalist>';
  if(o.kind === 'fan' || o.kind === 'lamp'){
    h += sel('ref', 'farm_switch_src', ex.filter(e => e.kind === 'switch').map(e => [e.ref, (e.owner ? e.owner + ' · ' : '') + e.name]), o.ref);
    h += '<label>' + E(t('farm_state_src')) + '</label><select onchange="farmSetRoom(\'topic\',this.value)"><option value="">' + E(t('farm_pick')) + '</option>'
      + ex.filter(e => e.kind === 'sensor' && e.topic).map(e => '<option value="' + E(e.topic) + '"' + (e.topic === o.topic ? ' selected' : '') + '>' + E((e.owner ? e.owner + ' · ' : '') + e.name) + '</option>').join('') + '</select>';
    h += '<label>' + E(t('farm_topic')) + '</label><input type="text" list="farmTopics" value="' + E(o.topic) + '" onchange="farmSetRoom(\'topic\',this.value)">' + dl;
    h += txt('on_vals', 'farm_on_vals');
  } else if(o.kind === 'sensor'){
    h += '<label>' + E(t('farm_width')) + '</label><select onchange="farmSetRoom(\'w\',this.value)">' + [2,3,4,5,6].map(n => '<option value="' + n + '"' + (n === (o.w || 4) ? ' selected' : '') + '>' + n + '</option>').join('') + '</select>';
    [1, 2].forEach(ch => {
      const suf = ch === 2 ? '2' : '', kk = ch === 2 ? 'k2' : 'k1', nn = ch === 2 ? 'name2' : 'name1';
      h += '<div style="margin-top:10px"><b>' + E(t('farm_channel', {n:ch})) + '</b></div>';
      h += '<label>' + E(t('farm_pick_sensor')) + '</label><select onchange="farmPickSensor(' + ch + ',this.value)"><option value="">' + E(t('farm_pick')) + '</option>'
        + ex.filter(e => e.kind === 'sensor').map(e => '<option value="' + E(e.ref) + '"' + (e.topic && e.topic === o['topic' + suf] ? ' selected' : '') + '>' + E((e.owner ? e.owner + ' · ' : '') + e.name) + '</option>').join('') + '</select>';
      h += '<label>' + E(t('farm_topic')) + '</label><input type="text" list="farmTopics" value="' + E(o['topic' + suf]) + '" onchange="farmSetRoom(\'topic' + suf + '\',this.value)">' + (ch === 1 ? dl : '');
      h += txt(nn, 'farm_label') + txt('unit' + suf, 'farm_unit');
      h += '<label>' + E(t('farm_kind')) + '</label><select onchange="farmSetRoom(\'' + kk + '\',this.value)">' + ['temp','hum','other'].map(k => '<option value="' + k + '"' + (k === (o[kk] || 'other') ? ' selected' : '') + '>' + E(t('farm_k_' + k)) + '</option>').join('') + '</select>';
    });
    h += '<div class="dim" style="font-size:11px;margin-top:6px">' + E(t('farm_hist_hint')) + '</div>';
  } else {
    h += '<label>' + E(t('farm_cam_src')) + '</label><select onchange="farmSetRoom(\'cam\',this.value)"><option value="">' + E(t('farm_pick')) + '</option>'
      + FARM.printers.filter(p => p.type !== 'formlabs').map(p => '<option value="p:' + E(p.id) + '"' + (o.cam === 'p:' + p.id ? ' selected' : '') + '>' + E(p.name) + '</option>').join('')
      + (FARM.sig2.cameras || []).map(c => '<option value="' + E(c.ref) + '"' + (o.cam === c.ref ? ' selected' : '') + '>' + E(c.name) + '</option>').join('') + '</select>';
  }
  return h + '<div class="dim" style="font-size:11px;margin-top:6px">' + E(t('farm_room_hint')) + '</div>';
}

// ---------- Gesamtszene ----------
function farmSig(o){
  if(o.type === 'room') return farmRoomSig(o);
  if(o.type === 'printer'){ const st = FARM.status[o.printer_id]; return farmState(st) + '|' + Math.round(farmProg(st)*100) + '|' + (o.printer_id || '') + '|' + (st ? st.remaining_min : ''); }
  if(o.type === 'ams'){ const sl = farmAmsSlots(o); return (sl || []).map(s => s ? (s.color + ':' + s.remain + ':' + (s.empty ? 1 : 0)) : '-').join(',') + '|' + (FARM.status[o.printer_id] ? 1 : 0); }
  return '';
}
function farmObjSvg(o){
  if(o.type === 'room') return farmRoomSvg(o);
  if(o.type === 'printer') return farmPrinterSvg(o);
  if(o.type === 'ams') return farmAmsSvg(o);
  if(o.type === 'bench') return farmBenchSvg(o);
  return '';
}
function farmSceneSvg(){
  const objs = FARM.layout.objects, W = FARM_W, D = FARM_D, wallH = 290;
  const ox = D*FARM_KX + 20, oy = wallH*FARM_ZS + 10, vw = W*FARM_TW + D*FARM_KX + 40, vh = oy + D*FARM_KY + 30;
  let s = '<svg id="farmSvg" class="' + (FARM.edit ? 'edit m-' + FARM.mode : '') + '" style="width:' + Math.round(FARM.zoom*100) + '%;height:calc(var(--farmH, 70vh) * ' + FARM.zoom + ')" viewBox="0 0 ' + vw + ' ' + vh + '" preserveAspectRatio="xMidYMid meet"><g transform="translate(' + ox + ',' + oy + ')">';
  s += '<defs><linearGradient id="pfWall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f2630"/><stop offset="1" stop-color="#151b22"/></linearGradient>'
    + '<linearGradient id="pfSide" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#181e26"/><stop offset="1" stop-color="#11161c"/></linearGradient>'
    + '<linearGradient id="pfFloor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#141a21"/><stop offset="1" stop-color="#0e1318"/></linearGradient>'
    + '<linearGradient id="pfSheen" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".35" stop-color="#fff" stop-opacity=".02"/><stop offset="1" stop-color="#000" stop-opacity=".16"/></linearGradient>'
    + '<linearGradient id="pfCone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe0f0" stop-opacity=".13"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
    + '<radialGradient id="pfShadow"><stop offset="0" stop-color="#000" stop-opacity=".42"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient></defs>';
  s += fPoly([fP(0,0,0),fP(0,D,0),fP(0,D,wallH),fP(0,0,wallH)], 'url(#pfSide)', 'stroke="#232a35"');
  s += fPoly([fP(0,0,0),fP(W,0,0),fP(W,0,wallH),fP(0,0,wallH)], 'url(#pfWall)', 'stroke="#232a35"');
  s += fPoly([fP(0,0,0),fP(W,0,0),fP(W,D,0),fP(0,D,0)], 'url(#pfFloor)', 'stroke="#2a323d" id="farmFloor"');
  // Deckenlampen mit Lichtkegel ueber jedem Regal (nur wenn unter der Decke Platz ist)
  objs.filter(f => f.type === 'shelf').forEach(f => {
    const top = farmDims(f).h, lz = wallH - 22, cx = f.x + f.w/2, hw = Math.min(f.w*0.32, 3.2);
    if(top + 18 > lz) return;
    const ly = Math.max(0.3, Math.min(f.y + 0.3, 1.2));
    s += fPoly([fP(cx - hw*0.9, ly, lz), fP(cx + hw*0.9, ly, lz), fP(cx + hw*1.9, ly, 0), fP(cx - hw*1.9, ly, 0)], 'url(#pfCone)', 'pointer-events="none"');
    s += '<path d="M' + fP(cx - hw*0.7, ly, lz).join(',') + ' L' + fP(cx - hw*0.7, ly, wallH).join(',') + ' M' + fP(cx + hw*0.7, ly, lz).join(',') + ' L' + fP(cx + hw*0.7, ly, wallH).join(',') + '" stroke="#2a323d" stroke-width="1"/>';
    s += fPoly([fP(cx - hw, ly, lz), fP(cx + hw, ly, lz), fP(cx + hw, ly, lz - 3), fP(cx - hw, ly, lz - 3)], '#6c757e', 'stroke="#2f363c" stroke-width=".7"');
    s += fPoly([fP(cx - hw*0.88, ly, lz - 3), fP(cx + hw*0.88, ly, lz - 3), fP(cx + hw*0.88, ly, lz - 4.2), fP(cx - hw*0.88, ly, lz - 4.2)], '#dfe9f2', 'pointer-events="none"');
  });
  if(FARM.grid){
    let g = '';
    for(let i = 1; i < W; i++){ const a = fP(i,0,0), b = fP(i,D,0); g += '<line x1="' + a[0] + '" y1="' + a[1] + '" x2="' + b[0] + '" y2="' + b[1] + '"/>'; }
    for(let j = 1; j < D; j++){ const a = fP(0,j,0), b = fP(W,j,0); g += '<line x1="' + a[0] + '" y1="' + a[1] + '" x2="' + b[0] + '" y2="' + b[1] + '"/>'; }
    s += '<g class="pf-grid">' + g + '</g>';
  }
  objs.filter(o => o.type === 'room').forEach(o => { s += farmRoomSvg(o); });
  // Sortierung: Einheiten (Moebel + getragene Objekte) nach Mitteltiefe
  const furn = objs.filter(o => o.type === 'shelf' || o.type === 'bench');
  const items = objs.filter(o => o.type === 'printer' || o.type === 'ams');
  const carried = new Map(furn.map(f => [f.id, []])), floor = [];
  items.forEach(it => { const sp = farmSupportOf(it); if(sp) carried.get(sp.id).push(it); else floor.push(it); });
  const units = [];
  // Reihenfolge hinten -> vorne (Tiefe der Vorderkante y+d), bei Gleichstand links -> rechts, AMS nach dem Drucker
  const dkey = (it) => { const dm = farmDims(it); return (it.y + dm.d + (it.type === 'ams' ? 0.05 : 0))*100 + it.x*0.01; };
  furn.forEach(f => units.push({key:(f.y + f.d)*100 + f.x*0.01 - 0.5, f:f}));
  floor.forEach(it => units.push({key:dkey(it), it:it}));
  units.sort((a,b) => a.key - b.key);
  units.forEach(u => {
    if(u.it){ s += farmObjSvg(u.it); return; }
    const f = u.f, list = carried.get(f.id).slice().sort((a,b) => dkey(a) - dkey(b));
    if(f.type === 'bench'){ s += farmBenchSvg(f); list.forEach(it => { s += farmObjSvg(it); }); return; }
    const parts = farmShelfParts(f);
    s += parts.head;
    const order = Array.from({length:(f.levels || 3)}, (_, k) => k).sort((a, b) => farmBoardZ(f, a) - farmBoardZ(f, b));
    for(const k of order){
      s += parts.boards[k];
      list.filter(it => Math.max(0, Math.min((f.levels || 3) - 1, it.level || 0)) === k).forEach(it => { s += farmObjSvg(it); });
    }
    s += parts.front;
  });
  const sel = FARM.sel && farmObj(FARM.sel);
  if(FARM.edit && sel && sel.type === 'room'){
    const dm = farmDims(sel), z = sel.z || 0;
    s += '<polygon class="pf-sel" points="' + fPts([fP(sel.x - 0.1,0,z - 3),fP(sel.x + dm.w + 0.1,0,z - 3),fP(sel.x + dm.w + 0.1,0,z + dm.h + 3),fP(sel.x - 0.1,0,z + dm.h + 3)]) + '"/>';
  } else if(FARM.edit && sel){
    const dm = farmDims(sel), z = farmZ(sel);
    s += '<polygon class="pf-sel" points="' + fPts([fP(sel.x,sel.y,z),fP(sel.x+dm.w,sel.y,z),fP(sel.x+dm.w,sel.y+dm.d,z),fP(sel.x,sel.y+dm.d,z)]) + '"/>';
  }
  return s + '</g></svg>';
}
function farmRedraw(){
  const box = document.getElementById('farmScene'); if(!box) return;
  box.innerHTML = farmSceneSvg();
  FARM.sig = {};
  FARM.layout.objects.forEach(o => { FARM.sig[o.id] = farmSig(o); });
}
function farmRefreshDynamic(){
  FARM.layout.objects.forEach(o => {
    if(o.type !== 'printer' && o.type !== 'ams' && o.type !== 'room') return;
    const sg = farmSig(o);
    if(FARM.sig[o.id] === sg) return;
    FARM.sig[o.id] = sg;
    const el = document.getElementById('o-' + o.id);
    if(el) el.outerHTML = farmObjSvg(o);
  });
}
// ---------- Tooltip ----------
function farmTipHtml(o){
  if(o.type === 'room') return farmRoomTip(o);
  let h = '';
  if(o.type === 'shelf' || o.type === 'bench') return '<b>' + matEsc(t(o.type === 'shelf' ? 'farm_shelf' : 'farm_bench')) + '</b>';
  const m = o.type === 'printer' ? FARM_MODELS[o.model] : FARM_AMS_MODELS[o.model];
  const p = FARM.printers.find(p => p.id === o.printer_id), st = FARM.status[o.printer_id];
  h += '<b>' + matEsc(m ? m.name : '') + '</b>';
  if(!p) return h + '<br><span class="dim">' + matEsc(t('farm_tip_unassigned')) + '</span>';
  h += '<br>' + matEsc(p.name);
  if(o.type === 'printer'){
    const state = farmState(st);
    h += '<br><span class="pf-st pf-st-' + state + '">' + matEsc(farmStateText(state)) + '</span>';
    if(st && st.connected){
      if(state === 'printing' || state === 'paused'){
        h += '<br>' + matEsc(t('farm_tip_file')) + ': ' + matEsc(st.file_name || '-');
        h += '<br>' + matEsc(t('farm_tip_progress')) + ': ' + Math.round(Number(st.progress) || 0) + ' %';
        if(st.remaining_min != null) h += ' · ' + matEsc(formatRemaining(st.remaining_min));
      }
      if(st.nozzle_temp != null) h += '<br>' + matEsc(t('farm_tip_nozzle')) + ': ' + formatTemp(st.nozzle_temp) + ' °C';
      if(st.bed_temp != null) h += '<br>' + matEsc(t('farm_tip_bed')) + ': ' + formatTemp(st.bed_temp) + ' °C';
      if(st.chamber_temp != null) h += '<br>' + matEsc(t('farm_tip_chamber')) + ': ' + formatTemp(st.chamber_temp) + ' °C';
    }
    if(st && (st.type === 'bambu' || st.type === 'ultimaker')) h += '<br><span class="dim">' + matEsc(t('farm_tip_drop')) + '</span>';
  } else {
    const sl = farmAmsSlots(o);
    if(!sl) h += '<br><span class="dim">' + matEsc(t('farm_state_offline')) + '</span>';
    else sl.forEach((s, k) => {
      h += '<br><span class="pf-dot" style="background:' + (s && !s.empty ? fHex(s.color, '#888') : 'transparent') + '"></span> ' + (k + 1) + ': '
        + (s && !s.empty ? matEsc((s.sub_brand || s.type || '') + (s.remain >= 0 ? ' · ' + s.remain + ' %' : '')) : matEsc(t('farm_empty_slot')));
    });
    // v2.30.0: Temperatur und Feuchte der AMS-Einheit
    const un = st && Array.isArray(st.ams_units) ? st.ams_units.find(u => String(u.id) === String(o.ams_unit || 0)) : null;
    if(un){
      if(un.temp != null) h += '<br>' + matEsc(t('farm_tip_ams_temp')) + ': ' + formatTemp(un.temp) + ' °C';
      if(un.humidity_raw != null) h += '<br>' + matEsc(t('farm_tip_ams_hum')) + ': ' + matEsc(String(un.humidity_raw)) + ' %';
      else if(un.humidity != null){ const lv = HUMIDITY_LEVELS[un.humidity]; h += '<br>' + matEsc(t('farm_tip_ams_hum')) + ': ' + matEsc(t('farm_tip_level', {n:un.humidity})) + (lv ? ' (' + matEsc(lv.label) + ')' : ''); }
    }
  }
  return h;
}
function farmTip(ev){
  const tip = document.getElementById('farmTip'); if(!tip) return;
  const g = ev.target.closest ? ev.target.closest('[data-oid]') : null;
  if(!g || FARM.drag){ tip.style.display = 'none'; return; }
  const o = farmObj(g.getAttribute('data-oid')); if(!o){ tip.style.display = 'none'; return; }
  tip.innerHTML = farmTipHtml(o); tip.style.display = 'block';
  const r = document.getElementById('farmWrap').getBoundingClientRect();
  tip.style.left = Math.min(r.width - 310, ev.clientX - r.left + 14) + 'px'; tip.style.top = (ev.clientY - r.top + 14) + 'px';
}
// ---------- Interaktion ----------
function farmFloorPt(ev){
  const svg = document.getElementById('farmSvg'); if(!svg) return null;
  const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
  const g = svg.querySelector('g'), m = g.getScreenCTM(); if(!m) return null;
  const p = pt.matrixTransform(m.inverse());
  const fy = p.y/FARM_KY;
  return {x:(p.x + fy*FARM_KX)/FARM_TW, y:fy};
}
function farmDown(ev){
  if(!FARM.edit) return;
  const g = ev.target.closest ? ev.target.closest('[data-oid]') : null;
  if(!g){ FARM.sel = null; farmRedraw(); farmRenderSide(); return; }
  const o = farmObj(g.getAttribute('data-oid')); if(!o) return;
  const bd = ev.target.closest ? ev.target.closest('[data-board]') : null;
  if(bd && o.type === 'shelf' && FARM.mode === 'build' && !ev.shiftKey){
    const k = parseInt(bd.getAttribute('data-board'), 10), svg = document.getElementById('farmSvg'), pt = svg.createSVGPoint();
    pt.x = ev.clientX; pt.y = ev.clientY;
    const sy = pt.matrixTransform(svg.querySelector('g').getScreenCTM().inverse()).y;
    FARM.sel = o.id; farmEnsureBz(o);
    FARM.drag = {kind:'board', id:o.id, k:k, sy:sy, z0:farmBoardZ(o, k), moved:false};
    farmRenderSide(); ev.preventDefault(); return;
  }
  if(farmIsFurn(o) !== (FARM.mode === 'build')){ FARM.sel = null; farmRedraw(); farmRenderSide(); return; }
  if(o.type === 'room'){
    const q = farmSvgPt(ev); FARM.sel = o.id;
    FARM.drag = {id:o.id, kind:'wall', gx:q.x/FARM_TW, gz:-q.y/FARM_ZS, ox:o.x, oz:o.z || 0, moved:false};
    farmRedraw(); farmRenderSide(); ev.preventDefault(); return;
  }
  FARM.sel = o.id;
  const fp = farmFloorPt(ev);
  FARM.drag = {id:o.id, fx:fp ? fp.x : 0, fy:fp ? fp.y : 0, ox:o.x, oy:o.y, moved:false, items:farmCarried(o).map(c => ({o:c, ox:c.x, oy:c.y}))};
  farmRedraw(); farmRenderSide();
  ev.preventDefault();
}
function farmMove(ev){
  if(FARM.drag && FARM.drag.kind === 'board'){
    const o = farmObj(FARM.drag.id), svg = document.getElementById('farmSvg'); if(!o || !svg) return;
    const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
    const p = pt.matrixTransform(svg.querySelector('g').getScreenCTM().inverse());
    const z = Math.max(0, Math.min(270, Math.round((FARM.drag.z0 - (p.y - FARM.drag.sy)/FARM_ZS)/5)*5));
    if(z !== farmBoardZ(o, FARM.drag.k)){ farmEnsureBz(o)[FARM.drag.k] = z; FARM.drag.moved = true; farmRedraw(); }
    return;
  }
  if(FARM.drag && FARM.drag.kind === 'wall'){
    const o = farmObj(FARM.drag.id); if(!o) return;
    const q = farmSvgPt(ev);
    o.x = FARM.drag.ox + (q.x/FARM_TW - FARM.drag.gx); o.z = FARM.drag.oz + (-q.y/FARM_ZS - FARM.drag.gz);
    farmClamp(o); FARM.drag.moved = true; farmRedraw();
    return;
  }
  if(FARM.drag){
    const o = farmObj(FARM.drag.id), fp = farmFloorPt(ev); if(!o || !fp) return;
    o.x = FARM.drag.ox + (fp.x - FARM.drag.fx); o.y = FARM.drag.oy + (fp.y - FARM.drag.fy);
    farmClamp(o); farmCarryMove(o, FARM.drag.items || [], o.x - FARM.drag.ox, o.y - FARM.drag.oy); FARM.drag.moved = true; farmRedraw();
    return;
  }
  farmTip(ev);
}
function farmAutoAms(o){
  if(!o || o.type !== 'ams') return;
  // Beim Ablegen ueber einem Drucker (Footprint) auf dessen Boden: AMS kommt auf den Drucker (Ebene des Druckers).
  const cx = o.x + farmDims(o).w/2, cy = o.y + farmDims(o).d/2;
  const hit = FARM.layout.objects.find(q => q.type === 'printer' && cx >= q.x && cx < q.x + farmDims(q).w && cy >= q.y && cy < q.y + farmDims(q).d && ((farmSupportOf(q) || {}).id || '') === ((farmSupportOf(o) || {}).id || ''));
  if(hit && !o.manual_level) o.level = hit.level || 0;
  const p = farmPrinterUnder(o);
  if(p){ o.level = p.level || 0; if(!o.printer_id && p.printer_id && (FARM.printers.find(q => q.id === p.printer_id) || {}).type === 'bambu') o.printer_id = p.printer_id; }
}
function farmUp(){
  if(FARM.drag){ const moved = FARM.drag.moved, o = farmObj(FARM.drag.id), kind = FARM.drag.kind; FARM.drag = null; if(moved){ if(kind !== 'board') farmAutoAms(o); farmRedraw(); farmSave(); farmRenderSide(); } }
}
function farmKey(ev){
  if(!FARM.edit || !FARM.sel || document.getElementById('farmPanel').style.display !== 'block') return;
  if(['INPUT','SELECT','TEXTAREA'].includes((ev.target.tagName || ''))) return;
  const o = farmObj(FARM.sel); if(!o) return;
  if(o.type === 'room'){
    const rm = {ArrowLeft:[-0.5,0], ArrowRight:[0.5,0], ArrowUp:[0,5], ArrowDown:[0,-5]}[ev.key];
    if(rm){ o.x += rm[0]; o.z = (o.z || 0) + rm[1]; farmClamp(o); farmRedraw(); farmSave(); farmRenderSide(); ev.preventDefault(); return; }
    if(ev.key === 'Delete') farmDelete();
    return;
  }
  const mv = {ArrowLeft:[-1,1], ArrowRight:[1,-1], ArrowUp:[-1,-1], ArrowDown:[1,1]}[ev.key];
  if(mv){ const car = farmCarried(o).map(c => ({o:c, ox:c.x, oy:c.y})), px = o.x, py = o.y; o.x += mv[0]; o.y += mv[1]; farmClamp(o); farmCarryMove(o, car, o.x - px, o.y - py); farmRedraw(); farmSave(); farmRenderSide(); ev.preventDefault(); }
  else if(ev.key === 'Delete'){ farmDelete(); }
}
function farmFindSpot(w, d, isItem){
  const objs = FARM.layout.objects, occ = (x, y, o) => { const dm = farmDims(o); return x < o.x + dm.w && x + w > o.x && y < o.y + dm.d && y + d > o.y; };
  const cat = (o) => (o.type === 'shelf' || o.type === 'bench') === !isItem ? [o] : [];
  const same = objs.filter(o => ((o.type === 'shelf' || o.type === 'bench') !== isItem));
  if(isItem){
    const sup = objs.filter(o => o.type === 'bench' || o.type === 'shelf');
    for(const s of sup) for(let y = s.y; y + d <= s.y + s.d; y++) for(let x = s.x; x + w <= s.x + s.w; x++){
      if(!same.some(o => { const sp = farmSupportOf(o); return sp && sp.id === s.id && (s.type === 'bench' || (o.level || 0) === 0) && occ(x, y, o); })) return {x:x, y:y, onSup:s};
    }
  }
  for(let y = 1; y + d <= FARM_D; y++) for(let x = 1; x + w <= FARM_W; x++){
    if(!same.some(o => occ(x, y, o)) && !(isItem && farmSupportOf({type:'printer', model:'bambu_x1c', x:x, y:y, level:0}))) return {x:x, y:y};
  }
  return {x:0, y:0};
}
function farmAdd(kind, model){
  const id = 'f' + Date.now().toString(36) + Math.floor(Math.random()*1000).toString(36);
  let o;
  if(kind === 'shelf'){ const sp = farmFindSpot(7, 3, false); o = {id:id, type:'shelf', x:sp.x, y:sp.y, w:7, d:3, levels:3, level:0}; }
  else if(kind === 'bench'){ const sp = farmFindSpot(7, 3, false); o = {id:id, type:'bench', x:sp.x, y:sp.y, w:7, d:3, level:0}; }
  else if(kind === 'room'){ o = farmNewRoom(model, id); }
  else {
    const m = kind === 'printer' ? FARM_MODELS[model] : FARM_AMS_MODELS[model], sp = farmFindSpot(m.w, m.d, true);
    o = {id:id, type:kind, x:sp.x, y:sp.y, level:0, model:model, printer_id:''};
    if(kind === 'ams') o.ams_unit = 0;
  }
  FARM.layout.objects.push(o); FARM.sel = id; farmRedraw(); farmRenderSide(); farmSave();
}
function farmDelete(){
  FARM.layout.objects = FARM.layout.objects.filter(o => o.id !== FARM.sel); FARM.sel = null;
  farmRedraw(); farmRenderSide(); farmSave();
}
function farmClear(){
  if(!confirm(t('farm_clear_confirm'))) return;
  FARM.layout.objects = []; FARM.sel = null; farmRedraw(); farmRenderSide(); farmSave();
}
function farmSetProp(k, v){
  const o = farmObj(FARM.sel); if(!o) return;
  if(['x','y','w','d','levels','level','ams_unit'].includes(k)) v = parseInt(v, 10) || 0;
  if(k === 'w') v = Math.max(1, Math.min(20, v)); if(k === 'd') v = Math.max(1, Math.min(12, v)); if(k === 'levels') v = Math.max(1, Math.min(5, v));
  o[k] = v;
  if(k === 'level' && o.type === 'ams') o.manual_level = true;
  if(k === 'model' && o.type === 'printer'){ const pr = FARM.printers.find(p => p.id === o.printer_id); if(pr && FARM_MODELS[v] && pr.type !== FARM_MODELS[v].brand) o.printer_id = ''; }
  farmClamp(o); farmRedraw(); farmRenderSide(); farmSave();
}
function farmHasDevices(){ return FARM.layout.objects.some(o => o.type === 'printer' || o.type === 'ams'); }
function farmToggleEdit(){ FARM.edit = !FARM.edit; FARM.sel = null; if(FARM.edit) FARM.mode = farmHasDevices() ? 'dev' : 'build'; farmRenderAll(); }
function farmSetMode(m){ FARM.mode = m; FARM.sel = null; farmRedraw(); farmRenderSide(); }
function farmIsFurn(o){ return !!o && (o.type === 'shelf' || o.type === 'bench'); }
// Dinge, die auf einem Moebelstueck stehen (werden beim Verschieben des Regals mitgenommen)
function farmCarried(f){ return farmIsFurn(f) ? FARM.layout.objects.filter(i => (i.type === 'printer' || i.type === 'ams') && (farmSupportOf(i) || {}).id === f.id) : []; }
function farmCarryMove(f, items, dx, dy){ items.forEach(c => { c.o.x = c.ox + dx; c.o.y = c.oy + dy; farmClamp(c.o); }); }
function farmDup(){
  const o = FARM.sel && farmObj(FARM.sel); if(!farmIsFurn(o)) return;
  const sp = farmFindSpot(o.w, o.d, false), id = 'f' + Date.now().toString(36) + Math.floor(Math.random()*1000).toString(36);
  const c = {id:id, type:o.type, x:sp.x, y:sp.y, w:o.w, d:o.d, level:0}; if(o.type === 'shelf'){ c.levels = o.levels || 3; if(Array.isArray(o.bz)) c.bz = o.bz.slice(); }
  FARM.layout.objects.push(c); FARM.sel = id; farmRedraw(); farmRenderSide(); farmSave();
}
function farmToggleGrid(v){ FARM.grid = !!v; farmRedraw(); }
function farmRenderSide(){
  const box = document.getElementById('farmSide'); if(!box) return;
  if(!FARM.edit){ box.style.display = 'none'; return; }
  box.style.display = 'block';
  const btn = (kind, model, label) => '<button class="btn-mini" onclick="farmAdd(\'' + kind + '\',\'' + model + '\')">+ ' + matEsc(label) + '</button> ';
  const build = FARM.mode === 'build', nF = FARM.layout.objects.filter(farmIsFurn).length;
  let h = '<div class="farm-modes"><button class="mt-tab' + (build ? ' on' : '') + '" onclick="farmSetMode(\'build\')">1 &middot; ' + matEsc(t('farm_mode_build')) + '</button><button class="mt-tab' + (build ? '' : ' on') + '" onclick="farmSetMode(\'dev\')">2 &middot; ' + matEsc(t('farm_mode_dev')) + '</button></div>';
  h += '<div class="dim" style="margin:6px 0 8px;font-size:11.5px">' + matEsc(t(build ? 'farm_build_hint' : 'farm_dev_hint')) + (!build && !nF ? ' ' + matEsc(t('farm_dev_nofurn')) : '') + '</div>';
  h += '<h3>' + matEsc(t('farm_add')) + '</h3>';
  if(build) h += '<div class="farm-pal"><b>' + matEsc(t('farm_furniture')) + '</b><br>' + btn('shelf','', t('farm_shelf')) + btn('bench','', t('farm_bench')) + '</div>';
  else h += '<div class="farm-pal"><b>Bambu Lab</b><br>' + Object.keys(FARM_MODELS).filter(k => FARM_MODELS[k].brand === 'bambu').map(k => btn('printer', k, FARM_MODELS[k].name.replace('Bambu Lab ',''))).join('') + '</div>';
  if(!build) h += '<div class="farm-pal"><b>UltiMaker</b><br>' + Object.keys(FARM_MODELS).filter(k => FARM_MODELS[k].brand === 'ultimaker').map(k => btn('printer', k, FARM_MODELS[k].name.replace('UltiMaker ',''))).join('') + '</div>'
    + '<div class="farm-pal"><b>AMS</b><br>' + Object.keys(FARM_AMS_MODELS).map(k => btn('ams', k, FARM_AMS_MODELS[k].name)).join('') + '</div>'
    + '<div class="farm-pal"><b>' + matEsc(t('farm_room')) + '</b><br>' + ['fan','sensor','camera','lamp'].map(k => btn('room', k, t('farm_' + k))).join('') + '</div>';
  h += '<h3>' + matEsc(t('farm_sel')) + '</h3>';
  const o = FARM.sel && farmObj(FARM.sel);
  if(!o) h += '<div class="dim">' + matEsc(t('farm_none_sel')) + '</div>';
  else {
    const num = (k, lab, min, max) => '<label>' + matEsc(t(lab)) + '</label><input type="number" min="' + min + '" max="' + max + '" value="' + (o[k] == null ? 0 : o[k]) + '" onchange="farmSetProp(\'' + k + '\',this.value)">';
    h += '<div class="farm-props">';
    if(o.type === 'shelf' || o.type === 'bench'){
      h += '<div><b>' + matEsc(t(o.type === 'shelf' ? 'farm_shelf' : 'farm_bench')) + '</b></div>' + num('w','farm_w',1,20) + num('d','farm_d',1,12);
      if(o.type === 'shelf'){
        h += num('levels','farm_levels',1,5);
        for(let k = 0; k < (o.levels || 3); k++) h += '<label>' + matEsc(t('farm_board_h', {n:k + 1})) + '</label><input type="number" min="0" max="270" step="5" value="' + farmBoardZ(o, k) + '" onchange="farmSetBoard(' + k + ',this.value)">';
        h += '<div class="dim" style="font-size:11px;margin-top:4px">' + matEsc(t('farm_board_hint')) + '</div>';
      }
    } else if(o.type === 'printer'){
      const list = Object.keys(FARM_MODELS);
      h += '<label>' + matEsc(t('farm_model')) + '</label><select onchange="farmSetProp(\'model\',this.value)">' + list.map(k => '<option value="' + k + '"' + (k === o.model ? ' selected' : '') + '>' + matEsc(FARM_MODELS[k].name) + '</option>').join('') + '</select>';
      const brand = FARM_MODELS[o.model].brand, cands = FARM.printers.filter(p => p.type === brand);
      h += '<label>' + matEsc(t('farm_real')) + '</label><select onchange="farmSetProp(\'printer_id\',this.value)"><option value="">' + matEsc(t('farm_unassigned')) + '</option>'
        + cands.map(p => '<option value="' + matEsc(p.id) + '"' + (p.id === o.printer_id ? ' selected' : '') + '>' + matEsc(p.name) + (FARM.layout.objects.some(x => x.type === 'printer' && x.id !== o.id && x.printer_id === p.id) ? ' ✓' : '') + '</option>').join('') + '</select>';
    } else if(o.type === 'room'){
      h += farmRoomProps(o);
    } else {
      h += '<label>' + matEsc(t('farm_model')) + '</label><select onchange="farmSetProp(\'model\',this.value)">' + Object.keys(FARM_AMS_MODELS).map(k => '<option value="' + k + '"' + (k === o.model ? ' selected' : '') + '>' + matEsc(FARM_AMS_MODELS[k].name) + '</option>').join('') + '</select>';
      h += '<label>' + matEsc(t('farm_ams_printer')) + '</label><select onchange="farmSetProp(\'printer_id\',this.value)"><option value="">' + matEsc(t('farm_unassigned')) + '</option>'
        + FARM.printers.filter(p => p.type === 'bambu').map(p => '<option value="' + matEsc(p.id) + '"' + (p.id === o.printer_id ? ' selected' : '') + '>' + matEsc(p.name) + '</option>').join('') + '</select>';
      h += '<label>' + matEsc(t('farm_ams_unit')) + '</label><select onchange="farmSetProp(\'ams_unit\',this.value)">' + [0,1,2,3].map(n => '<option value="' + n + '"' + (n === (o.ams_unit || 0) ? ' selected' : '') + '>' + (n + 1) + '</option>').join('') + '</select>';
    }
    if(o.type === 'printer' || o.type === 'ams'){
      const sp = farmSupportOf(o);
      if(sp && sp.type === 'shelf'){
        if(o.type === 'ams') h += '<div class="dim" style="font-size:11px;margin:6px 0 2px">' + matEsc(t('farm_ams_hint')) + '</div>';
        h += '<label>' + matEsc(t('farm_level')) + '</label><select onchange="farmSetProp(\'level\',this.value)">' + Array.from({length:sp.levels || 3}, (_, k) => '<option value="' + k + '"' + (k === (o.level || 0) ? ' selected' : '') + '>' + (k + 1) + '</option>').join('') + '</select>';
      }
    }
    h += '<div style="margin-top:10px">' + (farmIsFurn(o) ? '<button class="btn-mini" onclick="farmDup()">' + matEsc(t('farm_dup')) + '</button> ' : '') + '<button class="btn-mini danger" onclick="farmDelete()">' + matEsc(t('farm_delete')) + '</button></div></div>';
  }
  h += '<h3>' + matEsc(t('farm_workshop')) + '</h3><label class="mt-chk"><input type="checkbox"' + (FARM.grid ? ' checked' : '') + ' onchange="farmToggleGrid(this.checked)"> ' + matEsc(t('farm_grid')) + '</label><div style="margin-top:8px"><button class="btn-mini danger" onclick="farmClear()">' + matEsc(t('farm_clear')) + '</button></div>';
  h += '<div class="dim" style="margin-top:12px;font-size:11px">' + matEsc(t('farm_help')) + '</div>';
  box.innerHTML = h;
}
function farmFit(){
  const sc = document.getElementById('farmScroll'); if(!sc) return;
  const top = sc.getBoundingClientRect().top + (window.scrollY || 0);
  document.documentElement.style.setProperty('--farmH', Math.max(340, Math.floor(window.innerHeight - top - 66)) + 'px');
}
if(!window.__farmFitBound){ window.__farmFitBound = true; window.addEventListener('resize', () => { if(document.getElementById('farmScroll')) farmFit(); }); }
function farmDownload(blob, name){
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
}
// Statische SVG-Datei der Werkstatt (ohne Bearbeitungs-Elemente, mit Druckernamen, Stil eingebettet)
function farmExportSvg(scale){
  const se = FARM.edit, ss = FARM.sel, sz = FARM.zoom;
  FARM.edit = false; FARM.sel = null; FARM.zoom = 1;
  let svg; try{ svg = farmSceneSvg(); } finally { FARM.edit = se; FARM.sel = ss; FARM.zoom = sz; }
  const vb = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/), vw = parseFloat(vb[1]), vh = parseFloat(vb[2]);
  let css = '';
  for(const sh of document.styleSheets){
    let rules; try{ rules = sh.cssRules; }catch(e){ continue; }
    for(const r of rules){ const tx = r.cssText || ''; if(/\.pf-|farmSvg|pfMove|pfBlink|pfBreath|pfSpin|pfAir/.test(tx)) css += tx + '\n'; }
  }
  css = css.replace(/var\(--sans\)/g, 'Arial, Helvetica, sans-serif') + '.pf-label{opacity:1 !important}';
  svg = svg.replace(/^<svg id="farmSvg"[^>]*? viewBox/, '<svg xmlns="http://www.w3.org/2000/svg" font-family="Arial, Helvetica, sans-serif" id="farmSvg" width="' + Math.round(vw*scale) + '" height="' + Math.round(vh*scale) + '" viewBox');
  svg = svg.replace('<g transform', '<style>' + css.replace(/</g, '&lt;') + '</style><rect x="0" y="0" width="' + vw + '" height="' + vh + '" fill="#0c1015"/><g transform');
  return {svg:svg, w:Math.round(vw*scale), h:Math.round(vh*scale)};
}
function farmExport(kind){
  const stamp = new Date().toISOString().slice(0, 10), e = farmExportSvg(kind === 'svg' ? 1 : 2.5);
  if(kind === 'svg'){ farmDownload(new Blob([e.svg], {type:'image/svg+xml'}), 'Werkstatt-' + stamp + '.svg'); return; }
  const url = URL.createObjectURL(new Blob([e.svg], {type:'image/svg+xml;charset=utf-8'})), img = new Image();
  img.onload = () => {
    const cv = document.createElement('canvas'); cv.width = e.w; cv.height = e.h;
    const cx = cv.getContext('2d'); cx.drawImage(img, 0, 0, e.w, e.h); URL.revokeObjectURL(url);
    cv.toBlob(b => { if(b) farmDownload(b, 'Werkstatt-' + stamp + '.png'); }, 'image/png');
  };
  img.onerror = () => { URL.revokeObjectURL(url); };
  img.src = url;
}
function farmZoomBy(d){ FARM.zoom = Math.max(1, Math.min(4, Math.round((FARM.zoom + d)*4)/4)); farmRedraw(); const z = document.getElementById('farmZoomLbl'); if(z) z.textContent = Math.round(FARM.zoom*100) + ' %'; }
function farmRenderAll(){
  const box = document.getElementById('farmPanel'); if(!box) return;
  box.innerHTML = '<div class="mt-tabs"><span style="font-weight:700">' + matEsc(t('tab_farm')) + '</span><span style="flex:1"></span>'
    + '<span class="farm-zoom" title="' + matEsc(t('farm_export')) + '">' + matEsc(t('farm_export')) + ': <button class="btn-mini" onclick="farmExport(\'png\')">PNG</button> <button class="btn-mini" onclick="farmExport(\'svg\')">SVG</button></span> '
    + '<span class="farm-zoom" title="' + matEsc(t('farm_zoom')) + '"><button class="btn-mini" onclick="farmZoomBy(-0.5)">&minus;</button> <span id="farmZoomLbl">' + Math.round(FARM.zoom*100) + ' %</span> <button class="btn-mini" onclick="farmZoomBy(0.5)">+</button></span> '
    + '<button class="btn' + (FARM.edit ? '' : ' btn-ghost') + '" onclick="farmToggleEdit()">' + (FARM.edit ? '&#10003; ' + matEsc(t('mat_done')) : '&#9881; ' + matEsc(t('farm_settings'))) + '</button></div>'
    + '<div class="farm-layout"><div id="farmSide" class="farm-side"></div><div id="farmWrap" class="farm-wrap"><div id="farmScroll" class="farm-scroll"><div id="farmScene"></div></div><div id="farmTip" class="farm-tip"></div></div></div>';
  const wrap = document.getElementById('farmWrap');
  wrap.onpointerdown = farmDown; wrap.onpointermove = farmMove; wrap.onclick = farmClick; wrap.ondragover = farmDragOver; wrap.ondragleave = farmDragLeave; wrap.ondrop = farmDrop; wrap.onmouseleave = () => { const tp = document.getElementById('farmTip'); if(tp) tp.style.display = 'none'; };
  farmFit(); farmRedraw(); farmRenderSide();
}
async function farmPoll(){
  try{
    const list = await fetch('/api/status').then(r => r.json());
    FARM.status = {}; list.forEach(p => { FARM.status[p.id] = p; });
    FARM.printers = list.map(p => ({id:p.id, name:p.name, type:p.type || 'bambu'}));
    if(FARM.layout.objects.some(o => o.type === 'room') || FARM.edit){
      try{
        const tps = new Set(); FARM.layout.objects.forEach(o => { if(o.type === 'room') [o.topic, o.topic2].forEach(x => { if(x) tps.add(x); }); });
        const q = Array.from(tps).map(x => 't=' + encodeURIComponent(x)).concat(FARM.edit ? ['disc=1'] : []).join('&');
        const sg = await fetch('/api/farm/signals' + (q ? '?' + q : '')).then(r => r.json());
        FARM.sig2.extras = sg.extras || []; FARM.sig2.cameras = sg.cameras || []; if(sg.topics) FARM.sig2.topics = sg.topics;
        FARM.vals = sg.values || {}; farmHistPush();
      }catch(e){ /* Signale optional */ }
    }
    farmRefreshDynamic();
    if(FARM.edit && !FARM.drag && !document.activeElement.closest('#farmSide')) farmRenderSide();
  }catch(e){ /* naechster Versuch */ }
}
async function openFarm(){
  document.getElementById('operatorControls').style.display = 'none';
  document.getElementById('printerList').style.display = 'none';
  document.getElementById('farmbotPanel').style.display = 'none';
  document.getElementById('materialPanel').style.display = 'none';
  document.getElementById('farmPanel').style.display = 'block';
  document.getElementById('tabPrinters').classList.remove('on');
  document.getElementById('tabMaterial').classList.remove('on');
  document.getElementById('tabFarm').classList.add('on');
  if(!FARM.loaded){
    try{ FARM.layout = await fetch('/api/farm/layout').then(r => r.json()); FARM.loaded = true; }catch(e){}
    if(!FARM.layout || !Array.isArray(FARM.layout.objects)) FARM.layout = {objects:[]};
    FARM.layout.objects.forEach(farmClamp);
  }
  await farmPoll();
  farmRenderAll();
  clearInterval(FARM.timer); FARM.timer = setInterval(farmPoll, 3000);
}
function closeFarm(){
  clearInterval(FARM.timer); FARM.timer = null;
  document.getElementById('farmPanel').style.display = 'none';
  document.getElementById('tabFarm').classList.remove('on');
  document.getElementById('operatorControls').style.display = 'flex';
  document.getElementById('tabPrinters').classList.add('on');
  document.getElementById('printerList').style.display = '';
  document.getElementById('farmbotPanel').style.display = '';
  refresh();
}
document.addEventListener('keydown', farmKey);
document.addEventListener('pointerup', farmUp);

function enterSettingsMode(){
  checkUpdateSilent();
  startLogPolling();
  settingsMode = true;
  document.getElementById('operatorControls').style.display = 'none';
  document.getElementById('settingsModeControls').style.display = 'flex';
  document.getElementById('printerList').style.display = 'none';
  // v2.6.0: FarmBot-Feld(er) gehoeren zum Bedien-Modus, nicht zur
  // Einstellungen-Verwaltung (dafuer gibt es den eigenen Abschnitt
  // "FarmBot" im Einstellungen-Modus) - siehe #farmbotPanel.
  document.getElementById('farmbotPanel').style.display = 'none';
  document.getElementById('settingsPanel').style.display = 'block';
  refreshSettingsPanel();
}
function exitSettingsMode(){
  stopLogPolling();
  settingsMode = false;
  document.getElementById('operatorControls').style.display = 'flex';
  document.getElementById('settingsModeControls').style.display = 'none';
  document.getElementById('printerList').style.display = '';
  document.getElementById('farmbotPanel').style.display = '';
  document.getElementById('settingsPanel').style.display = 'none';
  refresh();
}

async function refreshSettingsPanel(){
  let printers, groups, cams, settings;
  try{
    [printers, groups, cams, settings] = await Promise.all([
      fetch('/api/status').then(r => r.json()),
      fetch('/api/groups').then(r => r.json()),
      fetch('/api/rtsp-cameras').then(r => r.json()),
      fetch('/api/settings').then(r => r.json()),
    ]);
  } catch(e){
    showToast('Einstellungen konnten nicht geladen werden.', 'err');
    return;
  }
  lastPrinterList = printers;
  lastGroupList = groups;
  refreshPrinterManageList(printers, groups);
  refreshGlobalQueueSection();
  refreshGroupsManageList(groups);
  refreshCamerasManageList(cams, groups);
  // v2.6.0: FarmBot-Verwaltung - eigener Abruf, unabhaengig von den
  // obigen Listen (siehe refreshFarmbotManageList()).
  fetch('/api/farmbots').then(r => r.json()).then(refreshFarmbotManageList)
    .catch(() => showToast('FarmBot-Liste konnte nicht geladen werden.', 'err'));
  // v2.5.1: MQTT-Bereich jetzt inline statt in einem eigenen Modal - wird
  // hier wie die anderen Verwaltungslisten mit aktualisiert (lastGroupList
  // ist zu diesem Zeitpunkt bereits befuellt, siehe renderMqttExtrasList()
  // fuer die dortige Raum-Zuweisung eigenstaendiger Eintraege).
  refreshMqttSettingsSection();
  const histInput = document.getElementById('historyMaxJobsInput');
  histInput.value = (settings.history_max_jobs === null || settings.history_max_jobs === undefined)
    ? '' : settings.history_max_jobs;
  // v2.8.0: Sprachauswahl im Einstellungsbereich immer passend zur
  // aktuell aktiven Sprache anzeigen (falls z. B. ueber eine andere
  // Sitzung/Geraet geaendert).
  if(settings.language && settings.language !== currentLang){
    currentLang = settings.language;
    applyTranslations();
  }
  populateLanguageSelect();
  storageRefresh();
}

function refreshPrinterManageList(printers, groups){
  const el = document.getElementById('printerManageList');
  if(!printers.length){
    el.innerHTML = `<div class="hint-text">${t('empty_no_printers')}</div>`;
    return;
  }
  const sorted = printers.slice().sort((a,b) => (a.order||0) - (b.order||0));
  const groupOptions = currentGroupId => groups.map(gr =>
    `<option value="${gr.id}" ${currentGroupId === gr.id ? 'selected' : ''}>${gr.name}</option>`).join('');
  el.innerHTML = sorted.map((p, i) => `
    <div class="manage-row">
      <div class="queue-order-btns">
        <button class="btn-mini" ${i === 0 ? 'disabled' : ''} title="Nach oben" onclick="movePrinterOrder('${p.id}',-1)">&uarr;</button>
        <button class="btn-mini" ${i === sorted.length - 1 ? 'disabled' : ''} title="Nach unten" onclick="movePrinterOrder('${p.id}',1)">&darr;</button>
      </div>
      <div class="manage-info">
        ${p.name}
        <div class="manage-sub">${p.ip} &middot; ${p.type}</div>
      </div>
      <div class="manage-actions">
        <select onchange="assignPrinterGroup('${p.id}', this.value)">
          <option value="">Kein Raum</option>
          ${groupOptions(p.group_id)}
        </select>
        <button class="btn-mini" title="${t('btn_edit')}" onclick="openEditModal('${p.id}')">${t('btn_edit')}</button>
        <button class="btn-mini btn-delete" title="${t('btn_remove')}" onclick="deletePrinter('${p.id}')">&times;</button>
      </div>
    </div>`).join('');
}

async function movePrinterOrder(printerId, direction){
  const ids = lastPrinterList.slice().sort((a,b) => (a.order||0) - (b.order||0)).map(p => p.id);
  const idx = ids.indexOf(printerId);
  const newIdx = idx + direction;
  if(idx < 0 || newIdx < 0 || newIdx >= ids.length) return;
  [ids[idx], ids[newIdx]] = [ids[newIdx], ids[idx]];
  try{
    const res = await fetch('/api/printers/reorder', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({order: ids})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Reihenfolge konnte nicht geaendert werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Umsortieren.', 'err');
    return;
  }
  refreshSettingsPanel();
}

async function assignPrinterGroup(printerId, groupId){
  try{
    const res = await fetch('/api/printers/' + printerId + '/group', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({group_id: groupId || null})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Raum konnte nicht zugewiesen werden.', 'err');
    }
  } catch(e){
    showToast('Netzwerkfehler bei der Raum-Zuweisung.', 'err');
  }
  refreshSettingsPanel();
}

function refreshGroupsManageList(groups){
  const el = document.getElementById('groupsManageList');
  if(!groups.length){
    el.innerHTML = '<div class="hint-text">Noch keine Raeume angelegt.</div>';
    return;
  }
  const sorted = groups.slice().sort((a,b) => (a.order||0) - (b.order||0));
  el.innerHTML = sorted.map((g, i) => `
    <div class="manage-row">
      <div class="queue-order-btns">
        <button class="btn-mini" ${i === 0 ? 'disabled' : ''} title="Nach oben" onclick="moveGroupOrder('${g.id}',-1)">&uarr;</button>
        <button class="btn-mini" ${i === sorted.length - 1 ? 'disabled' : ''} title="Nach unten" onclick="moveGroupOrder('${g.id}',1)">&darr;</button>
      </div>
      <div class="manage-info">${g.name}</div>
      <div class="manage-actions">
        <button class="btn-mini" title="Umbenennen" onclick="renameGroup('${g.id}')">Umbenennen</button>
        <button class="btn-mini btn-delete" title="${t('btn_remove')}" onclick="deleteGroup('${g.id}')">&times;</button>
      </div>
    </div>`).join('');
}

async function createGroup(){
  const input = document.getElementById('newGroupName');
  const name = input.value.trim();
  if(!name){ showToast('Bitte einen Namen fuer den Raum eingeben.', 'err'); return; }
  try{
    const res = await fetch('/api/groups', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Raum konnte nicht angelegt werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Anlegen des Raums.', 'err');
    return;
  }
  input.value = '';
  refreshSettingsPanel();
}

async function renameGroup(groupId){
  const current = lastGroupList.find(g => g.id === groupId);
  const name = window.prompt('Neuer Name fuer den Raum:', current ? current.name : '');
  if(name === null) return;
  const trimmed = name.trim();
  if(!trimmed) return;
  try{
    const res = await fetch('/api/groups/' + groupId, {
      method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name: trimmed})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Raum konnte nicht umbenannt werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Umbenennen.', 'err');
    return;
  }
  refreshSettingsPanel();
}

async function deleteGroup(groupId){
  if(!window.confirm('Diesen Raum wirklich entfernen? Zugewiesene Drucker werden NICHT geloescht, ' +
                      'nur die Raum-Zuordnung wird entfernt (erscheinen danach unter "Ohne Raum").')) return;
  try{
    await fetch('/api/groups/' + groupId, { method:'DELETE' });
  } catch(e){
    showToast('Netzwerkfehler beim Entfernen des Raums.', 'err');
  }
  refreshSettingsPanel();
}

async function moveGroupOrder(groupId, direction){
  const ids = lastGroupList.slice().sort((a,b) => (a.order||0) - (b.order||0)).map(g => g.id);
  const idx = ids.indexOf(groupId);
  const newIdx = idx + direction;
  if(idx < 0 || newIdx < 0 || newIdx >= ids.length) return;
  [ids[idx], ids[newIdx]] = [ids[newIdx], ids[idx]];
  try{
    const res = await fetch('/api/groups/reorder', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({order: ids})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Reihenfolge konnte nicht geaendert werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Umsortieren.', 'err');
    return;
  }
  refreshSettingsPanel();
}

function refreshCamerasManageList(cams, groups){
  lastCamsList = cams;
  const el = document.getElementById('camerasManageList');
  if(!cams.length){
    el.innerHTML = '<div class="hint-text">Noch keine externen Kameras hinterlegt.</div>';
    return;
  }
  const groupOptions = currentGroupId => groups.map(gr =>
    `<option value="${gr.id}" ${currentGroupId === gr.id ? 'selected' : ''}>${gr.name}</option>`).join('');
  el.innerHTML = cams.slice().sort((a,b) => (a.order||0) - (b.order||0)).map(c => `
    <div class="manage-row">
      <div class="manage-info">
        ${c.name}
        <div class="manage-sub">${c.url}${c.username ? ' &middot; Anmeldung hinterlegt' : ''}</div>
      </div>
      <div class="manage-actions">
        <select onchange="assignCameraGroup('${c.id}', this.value)">
          <option value="">Kein Raum</option>
          ${groupOptions(c.group_id)}
        </select>
        <button class="btn-mini" title="${t('btn_show')}" onclick="openExternalCam('${c.id}')">${t('btn_show')}</button>
        <button class="btn-mini" title="${t('btn_edit')}" onclick="openCameraModal('${c.id}')">${t('btn_edit')}</button>
        <button class="btn-mini btn-delete" title="${t('btn_remove')}" onclick="deleteRtspCamera('${c.id}')">&times;</button>
      </div>
    </div>`).join('');
}

async function assignCameraGroup(camId, groupId){
  try{
    const res = await fetch('/api/rtsp-cameras/' + camId + '/group', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({group_id: groupId || null})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Raum konnte nicht zugewiesen werden.', 'err');
    }
  } catch(e){
    showToast('Netzwerkfehler bei der Raum-Zuweisung.', 'err');
  }
  refreshSettingsPanel();
}

// v2.4.0: EIN Modal fuer Anlegen UND Bearbeiten einer externen RTSP-
// Kamera (statt der vorherigen window.prompt()-Kette) - noetig, weil seit
// v2.4.0 zusaetzlich Benutzername/Passwort UND eine Raum-Auswahl erfasst
// werden sollen, was per prompt() nicht mehr vernuenftig bedienbar waere.
// camId gesetzt = Bearbeiten (Felder vorausgefuellt aus lastCamsList),
// sonst Anlegen.
let cameraModalEditId = null;

function openCameraModal(camId){
  cameraModalEditId = camId || null;
  const cam = camId ? lastCamsList.find(c => c.id === camId) : null;
  document.getElementById('cameraModalTitle').textContent = cam ? 'Kamera bearbeiten' : 'Kamera hinzufuegen';
  document.getElementById('cameraModalError').style.display = 'none';
  document.getElementById('cam_name').value = cam ? cam.name : '';
  document.getElementById('cam_url').value = cam ? cam.url : '';
  document.getElementById('cam_username').value = cam ? (cam.username || '') : '';
  document.getElementById('cam_password').value = cam ? (cam.password || '') : '';
  const groupSelect = document.getElementById('cam_group');
  groupSelect.innerHTML = '<option value="">Kein Raum</option>' +
    lastGroupList.map(g => `<option value="${g.id}" ${cam && cam.group_id === g.id ? 'selected' : ''}>${g.name}</option>`).join('');
  document.getElementById('cameraModal').classList.add('show');
}
function closeCameraModal(){
  document.getElementById('cameraModal').classList.remove('show');
  cameraModalEditId = null;
}

async function submitCameraModal(){
  const name = document.getElementById('cam_name').value.trim();
  const url = document.getElementById('cam_url').value.trim();
  const username = document.getElementById('cam_username').value.trim();
  const password = document.getElementById('cam_password').value;
  const groupId = document.getElementById('cam_group').value;
  const errBox = document.getElementById('cameraModalError');
  errBox.style.display = 'none';
  if(!name || !url){
    errBox.textContent = 'Name und RTSP(S)-URL sind Pflichtfelder.';
    errBox.style.display = 'block';
    return;
  }
  const isEdit = !!cameraModalEditId;
  // v2.4.0: beim Anlegen nimmt POST /api/rtsp-cameras group_id direkt
  // entgegen (ein Request genuegt); PUT (Bearbeiten) aendert die Raum-
  // Zuordnung bewusst NICHT mit, um ein versehentliches Leeren beim
  // Weglassen des Felds auszuschliessen - dafuer dort die eigene Route
  // (wie bei Druckern/assignPrinterGroup), daher der zweite Aufruf unten.
  const body = isEdit ? { name, url, username, password } : { name, url, username, password, group_id: groupId || null };
  const endpoint = isEdit ? '/api/rtsp-cameras/' + cameraModalEditId : '/api/rtsp-cameras';
  let res, data;
  try{
    res = await fetch(endpoint, {
      method: isEdit ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
    });
    data = await res.json().catch(() => ({}));
  } catch(e){
    errBox.textContent = 'Netzwerkfehler beim Speichern der Kamera.';
    errBox.style.display = 'block';
    return;
  }
  if(!res.ok){
    errBox.textContent = data.error || 'Kamera konnte nicht gespeichert werden.';
    errBox.style.display = 'block';
    return;
  }
  if(isEdit){
    await fetch('/api/rtsp-cameras/' + cameraModalEditId + '/group', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({group_id: groupId || null})
    });
  }
  closeCameraModal();
  refreshSettingsPanel();
}

async function deleteRtspCamera(camId){
  if(!window.confirm('Diese Kamera wirklich entfernen?')) return;
  try{
    await fetch('/api/rtsp-cameras/' + camId, { method:'DELETE' });
  } catch(e){
    showToast('Netzwerkfehler beim Entfernen der Kamera.', 'err');
  }
  refreshSettingsPanel();
}

async function saveHistorySettings(){
  const raw = document.getElementById('historyMaxJobsInput').value.trim();
  let value = null;
  if(raw !== ''){
    const n = parseInt(raw, 10);
    if(isNaN(n) || n < 0){
      showToast("Bitte eine positive ganze Zahl oder leer lassen (unbegrenzt).", 'err');
      return;
    }
    value = n;
  }
  try{
    const res = await fetch('/api/settings', {
      method:'PUT', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({history_max_jobs: value})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Einstellung konnte nicht gespeichert werden.', 'err');
      return;
    }
    showToast('Einstellung gespeichert.', 'ok');
  } catch(e){
    showToast('Netzwerkfehler beim Speichern.', 'err');
  }
}

// ----------------------------------------------------------------------
// v2.6.0 NEUES FEATURE: FarmBot - eigenstaendige, drucker-unabhaengige
// Warteschlange mit automatischer Terminierung und Zuweisung an einen
// freien Drucker der gewaehlten Hersteller-/Familienauswahl. Siehe
// DashboardApp-Abschnitt "FarmBot" in app.py fuer den vollstaendigen
// Ablauf und die Begruendung der einzelnen Entscheidungen.
// ----------------------------------------------------------------------
let lastFarmbotList = [];

async function refreshFarmbotPanel(){
  let farmbots;
  try{
    farmbots = await fetch('/api/farmbots').then(r => r.json());
  } catch(e){
    return; // best effort - ein fehlender Abruf soll refresh() nicht blockieren
  }
  lastFarmbotList = farmbots;
  const el = document.getElementById('farmbotPanel');
  if(!el) return;
  const enabled = farmbots.filter(f => f.enabled);
  if(enabled.length === 0){
    el.innerHTML = '';
    return;
  }
  el.innerHTML = enabled.map(cardForFarmbot).join('');
}

function cardForFarmbot(fb){
  const isUltimaker = fb.manufacturer === 'ultimaker';
  const sub = (isUltimaker ? t('farmbot_sub_ultimaker') : t('farmbot_sub_bambu', {family: (fb.bambu_family || '').toUpperCase()}))
    + t('farmbot_sub_suffix', {start: fb.work_start, end: fb.work_end, days: fb.max_queue_days});
  const fitsText = fb.queue_count
    ? t('farmbot_fits_text', {fits: fb.fits_in_workday, total: fb.queue_count})
    : t('farmbot_queue_empty');
  return `
    <div class="farmbot-card">
      <div class="card-head">
        <div>
          <div class="name">${fb.display_name}</div>
          <div class="farmbot-sub">${sub}</div>
        </div>
        <div class="farmbot-actions">
          <span class="type-badge">${t('farmbot_queue_waiting_badge', {count: fb.queue_count})}</span>
          <button class="btn-mini" onclick="openFarmbotQueueModal('${fb.id}')">${t('btn_farmbot_queue')}</button>
        </div>
      </div>
      <div class="hint-text">${fitsText}</div>
      <div class="drop-zone" id="farmbot-dz-${fb.id}"
           ondragover="dzDragOver(event)" ondragleave="dzDragLeave(event)"
           ondrop="farmbotDzDrop(event,'${fb.id}')">
        ${isUltimaker ? t('farmbot_dz_gcode') : t('farmbot_dz_gcode3mf')}
      </div>
      <div class="modal-actions" style="padding-top:12px;">
        <button class="btn" onclick="farmbotStartNext('${fb.id}')">${t('btn_farmbot_start_next')}</button>
      </div>
    </div>`;
}

// v2.6.0: gemeinsame Upload-Logik fuer Drag&Drop direkt auf die Karte,
// Drag&Drop in das Warteschlangen-Modal UND den Datei-Auswahl-Button dort
// - siehe farmbotDzDrop()/farmbotDzDropIntoModal()/addFileToFarmbotQueue().
async function uploadFileToFarmbot(farmbotId, file, zoneEl){
  const fb = lastFarmbotList.find(f => f.id === farmbotId);
  const wantsGcode = fb && fb.manufacturer === 'ultimaker';
  const lower = file.name.toLowerCase();
  if(wantsGcode ? !lower.endsWith('.gcode') : !lower.endsWith('.gcode.3mf')){
    showToast(wantsGcode
      ? 'Nur fertig gesclicte .gcode-Dateien werden unterstuetzt (Export aus Cura).'
      : 'Nur fertig gesclicte .gcode.3mf-Dateien werden unterstuetzt (Export aus Bambu Studio/OrcaSlicer).', 'err');
    return;
  }
  if(zoneEl) zoneEl.classList.add('uploading');
  const form = new FormData();
  form.append('file', file);
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/jobs', { method:'POST', body: form });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Hinzufuegen zur FarmBot-Warteschlange.', 'err');
      return;
    }
    showToast('Zur FarmBot-Warteschlange hinzugefuegt.', 'ok');
  } catch(e){
    showToast('Netzwerkfehler beim Hochladen.', 'err');
    return;
  } finally {
    if(zoneEl) zoneEl.classList.remove('uploading');
  }
  await refreshFarmbotPanel();
  if(farmbotQueueModalId === farmbotId) await refreshFarmbotQueueModal();
}

async function farmbotDzDrop(ev, farmbotId){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0) return;
  await uploadFileToFarmbot(farmbotId, files[0], zone);
}

async function farmbotDzDropIntoModal(ev){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0 || !farmbotQueueModalId) return;
  await uploadFileToFarmbot(farmbotQueueModalId, files[0], zone);
}

async function addFileToFarmbotQueue(farmbotId, inputEl){
  const file = inputEl.files[0];
  inputEl.value = '';
  if(!file) return;
  await uploadFileToFarmbot(farmbotId, file, null);
}

// v2.6.0: Warteschlangen-Modal eines FarmBot - Aufbau/Verhalten bewusst
// angelehnt an das Warteschlangen-Modal eines einzelnen Druckers
// (openQueueModal()/refreshQueueModal()), aber OHNE manuelle Umsortier-
// Pfeile (die Reihenfolge wird hier immer automatisch neu berechnet,
// siehe DashboardApp._reorder_farmbot_queue()).
let farmbotQueueModalId = null;

async function openFarmbotQueueModal(farmbotId){
  farmbotQueueModalId = farmbotId;
  const fb = lastFarmbotList.find(f => f.id === farmbotId);
  document.getElementById('farmbotQueueModalTitle').textContent =
    (fb ? fb.display_name : t('farmbot_default_name')) + t('farmbot_queue_modal_title_suffix');
  document.getElementById('farmbotQueueModalBody').innerHTML = `<div class="history-empty">${t('loading_generic')}</div>`;
  document.getElementById('farmbotQueueModal').classList.add('show');
  await refreshFarmbotQueueModal();
}

function closeFarmbotQueueModal(){
  document.getElementById('farmbotQueueModal').classList.remove('show');
  document.getElementById('farmbotQueueModalBody').innerHTML = '';
  farmbotQueueModalId = null;
}

async function refreshFarmbotQueueModal(){
  const farmbotId = farmbotQueueModalId;
  if(!farmbotId) return;
  const body = document.getElementById('farmbotQueueModalBody');
  const hint = document.getElementById('farmbotQueueHint');
  const btn = document.getElementById('farmbotQueueNextBtn');
  let entries;
  try{
    entries = await fetch('/api/farmbots/' + farmbotId + '/jobs').then(r => r.json());
  } catch(e){
    body.innerHTML = '<div class="history-empty">Warteschlange konnte nicht geladen werden.</div>';
    return;
  }
  if(farmbotQueueModalId !== farmbotId) return; // Modal wurde inzwischen geschlossen/gewechselt
  btn.disabled = !(entries && entries.length);
  hint.textContent = (entries && entries.length) ? '' : 'Die Warteschlange ist leer.';
  if(!entries || entries.length === 0){
    body.innerHTML = '<div class="history-empty">Die Warteschlange ist leer.</div>';
    return;
  }
  // Aeltester (=naechster) Auftrag zuerst - siehe PrintQueueStore-Kommentar.
  // v2.7.0: Pfeile fuer haendische Umsortierung (siehe moveFarmbotQueueEntry())
  // - wird beim naechsten Datei-Upload automatisch wieder ueberschrieben
  // (siehe Hinweistext unten und DashboardApp.add_farmbot_job()).
  body.innerHTML = entries.map((e, i) => {
    const thumb = e.has_image
      ? `<img class="history-thumb" src="/api/farmbots/${farmbotId}/jobs/${e.job_id}/thumbnail" alt="">`
      : `<div class="history-thumb-placeholder">${FILE_ICON}</div>`;
    const label = (i === 0) ? '<b>Naechster:</b> ' : '';
    const durText = formatDuration(e.duration_sec);
    const durHtml = durText ? ` &middot; Druckzeit ca. ${durText}` : ' &middot; Druckzeit unbekannt (wird ans Ende gestellt)';
    return `
      <div class="history-item queue-item">
        <div class="queue-order-btns">
          <button class="btn-mini" ${i === 0 ? 'disabled' : ''} title="Nach oben" onclick="moveFarmbotQueueEntry('${farmbotId}','${e.job_id}',-1)">&uarr;</button>
          <button class="btn-mini" ${i === entries.length - 1 ? 'disabled' : ''} title="Nach unten" onclick="moveFarmbotQueueEntry('${farmbotId}','${e.job_id}',1)">&darr;</button>
        </div>
        ${thumb}
        <div class="history-body">
          <div class="history-filename">${label}${e.filename}</div>
          <div class="history-date">In Warteschlange seit ${e.added_at}${durHtml}</div>
        </div>
        <div class="history-actions">
          <button class="btn-mini btn-delete" onclick="deleteFarmbotQueueEntry('${farmbotId}','${e.job_id}')">${t('btn_delete')}</button>
        </div>
      </div>`;
  }).join('');
}

// v2.7.0: haendische Umsortierung der FarmBot-Warteschlange, auf
// ausdruecklichen Nutzerwunsch - Aufbau identisch zu moveQueueEntry()
// (Warteschlange eines einzelnen Druckers). Die so gewaehlte Reihenfolge
// bleibt bestehen, bis der naechste Auftrag hinzugefuegt wird - DANACH
// sortiert DashboardApp.add_farmbot_job() automatisch wieder neu (siehe
// _reorder_farmbot_queue()), unveraendert wie seit v2.6.0.
async function moveFarmbotQueueEntry(farmbotId, jobId, direction){
  let entries;
  try{
    entries = await fetch('/api/farmbots/' + farmbotId + '/jobs').then(r => r.json());
  } catch(e){
    showToast('Netzwerkfehler beim Umsortieren.', 'err');
    return;
  }
  const ids = entries.map(e => e.job_id);
  const idx = ids.indexOf(jobId);
  const newIdx = idx + direction;
  if(idx < 0 || newIdx < 0 || newIdx >= ids.length) return;
  [ids[idx], ids[newIdx]] = [ids[newIdx], ids[idx]];
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/jobs/reorder', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({order: ids})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Reihenfolge konnte nicht geaendert werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Umsortieren.', 'err');
    return;
  }
  await refreshFarmbotQueueModal();
}

async function deleteFarmbotQueueEntry(farmbotId, jobId){
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/jobs/' + jobId, { method:'DELETE' });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Warteschlangen-Eintrag konnte nicht geloescht werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Loeschen.', 'err');
    return;
  }
  await refreshFarmbotPanel();
  if(farmbotQueueModalId === farmbotId) await refreshFarmbotQueueModal();
}

// v2.6.0: "Naechsten Druck starten" - zweistufig: pick_farmbot_job()
// (serverseitig OHNE Seiteneffekt) ermittelt Auftrag + Zieldrucker und
// meldet, ob eine Kamera-Bestaetigung "Druckraum frei" noetig ist (siehe
// DashboardApp.pick_farmbot_job() - nur wenn der Zieldrucker zuvor etwas
// fertig gedruckt hat); erst danach fuehrt farmbotDoAssign() die
// tatsaechliche Zuweisung/den Druckstart aus (assign_farmbot_job()).
let farmbotPendingPick = null;

async function farmbotStartNext(farmbotId, excludePrinterIds){
  let data;
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/pick', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ exclude_printer_ids: excludePrinterIds || [] })
    });
    data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Aktuell kein naechster Druck moeglich.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler.', 'err');
    return;
  }
  farmbotPendingPick = {
    farmbotId: farmbotId,
    jobId: data.job_id,
    printerId: data.printer_id,
    excludePrinterIds: (excludePrinterIds || []).slice(),
  };
  if(data.needs_bed_confirm){
    openFarmbotBedModal(data);
  } else {
    await farmbotDoAssign();
  }
}

// v2.6.0: Kamera-Bestaetigung "Druckraum frei" - nur wenn der Zieldrucker
// zuvor etwas fertig gedruckt hat (siehe pick_farmbot_job()). "Anderer
// Drucker" wiederholt die Auswahl unter Ausschluss dieses Druckers.
function openFarmbotBedModal(data){
  document.getElementById('farmbotBedModalHint').textContent =
    `"${data.filename}" soll auf "${data.printer_name}" gedruckt werden - dieser Drucker hat zuvor bereits ` +
    `etwas fertig gedruckt. Bitte zunaechst den Druckraum leeren, dann bestaetigen - oder einen anderen ` +
    `Drucker waehlen lassen.`;
  const img = document.getElementById('farmbotBedCamImg');
  img.onerror = function(){ img.style.display = 'none'; };
  img.style.display = '';
  img.src = '/camera/' + data.printer_id + '?_=' + Date.now();
  document.getElementById('farmbotBedModal').classList.add('show');
}

function closeFarmbotBedModal(){
  const img = document.getElementById('farmbotBedCamImg');
  img.onerror = null;
  img.src = '';
  document.getElementById('farmbotBedModal').classList.remove('show');
}

async function farmbotBedOtherPrinter(){
  if(!farmbotPendingPick) return;
  const { farmbotId, printerId, excludePrinterIds } = farmbotPendingPick;
  farmbotPendingPick = null;
  closeFarmbotBedModal();
  await farmbotStartNext(farmbotId, excludePrinterIds.concat([printerId]));
}

async function farmbotBedConfirmFree(){
  closeFarmbotBedModal();
  await farmbotDoAssign();
}

async function farmbotDoAssign(){
  if(!farmbotPendingPick) return;
  const { farmbotId, jobId, printerId } = farmbotPendingPick;
  farmbotPendingPick = null;
  let data;
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/assign', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ job_id: jobId, printer_id: printerId })
    });
    data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Starten des Druckauftrags.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Starten.', 'err');
    return;
  }
  if(data.mode === 'bambu'){
    // v2.6.0: Zuordnung erfolgt bewusst HIER (nach Drucker-Auswahl UND
    // Bestaetigung der Verfuegbarkeit) - siehe assign_farmbot_job(). Der
    // bestehende AMS-Dialog kuemmert sich um den Rest (confirmAmsModal()
    // sendet an /api/printers/<id>/print/confirm, identisch zum manuellen
    // Drag&Drop-Upload).
    openAmsModal(data.printer_id, data);
  } else {
    showToast('Druck gestartet.', 'ok');
  }
  await refreshFarmbotPanel();
  if(farmbotQueueModalId === farmbotId) await refreshFarmbotQueueModal();
}

// v2.6.0: FarmBot-Verwaltung im Einstellungen-Modus (Anlegen/Bearbeiten/
// Loeschen/Aktivieren) - Aufbau angelehnt an refreshCamerasManageList()/
// openCameraModal().
function refreshFarmbotManageList(farmbots){
  lastFarmbotList = farmbots;
  const el = document.getElementById('farmbotManageList');
  if(!farmbots.length){
    el.innerHTML = `<div class="hint-text">${t('empty_no_farmbots')}</div>`;
    return;
  }
  el.innerHTML = farmbots.map(fb => `
    <div class="manage-row">
      <div class="manage-info">
        ${fb.display_name}${fb.enabled ? '' : ` <span class="hint-text">(${t('farmbot_disabled_hint')})</span>`}
        <div class="manage-sub">
          ${fb.manufacturer === 'bambu' ? t('farmbot_sub_bambu', {family: (fb.bambu_family || '').toUpperCase()}) : t('farmbot_sub_ultimaker')}
          ${t('farmbot_manage_sub_suffix', {start: fb.work_start, end: fb.work_end, days: fb.max_queue_days})}
        </div>
      </div>
      <div class="manage-actions">
        <button class="btn-mini" onclick="toggleFarmbotEnabled('${fb.id}', ${!fb.enabled})">${fb.enabled ? t('btn_disable') : t('btn_enable')}</button>
        <button class="btn-mini" title="${t('btn_edit')}" onclick="startEditFarmbot('${fb.id}')">${t('btn_edit')}</button>
        <button class="btn-mini btn-delete" title="${t('btn_remove')}" onclick="deleteFarmbot('${fb.id}')">&times;</button>
      </div>
    </div>`).join('');
}

async function toggleFarmbotEnabled(farmbotId, newEnabled){
  const fb = lastFarmbotList.find(f => f.id === farmbotId);
  if(!fb) return;
  await saveFarmbotFields(farmbotId, Object.assign({}, fb, { enabled: newEnabled }));
}

let farmbotModalEditId = null;

function toggleFarmbotManufacturerFields(){
  const isUltimaker = document.getElementById('fb_manufacturer').value === 'ultimaker';
  document.getElementById('farmbotBambuFields').style.display = isUltimaker ? 'none' : '';
  document.getElementById('farmbotUltimakerHint').style.display = isUltimaker ? '' : 'none';
}

function openAddFarmbotModal(){
  farmbotModalEditId = null;
  document.getElementById('farmbotModalTitle').textContent = 'FarmBot hinzufuegen';
  document.getElementById('farmbotModalError').style.display = 'none';
  document.getElementById('fb_name_suffix').value = '';
  document.getElementById('fb_enabled').checked = true;
  document.getElementById('fb_manufacturer').value = 'bambu';
  document.getElementById('fb_bambu_family').value = 'x1';
  document.getElementById('fb_work_start').value = '08:00';
  document.getElementById('fb_work_end').value = '18:00';
  document.getElementById('fb_max_queue_days').value = '3';
  toggleFarmbotManufacturerFields();
  document.getElementById('farmbotModal').classList.add('show');
}

function startEditFarmbot(farmbotId){
  const fb = lastFarmbotList.find(f => f.id === farmbotId);
  if(!fb) return;
  farmbotModalEditId = farmbotId;
  document.getElementById('farmbotModalTitle').textContent = 'FarmBot bearbeiten';
  document.getElementById('farmbotModalError').style.display = 'none';
  document.getElementById('fb_name_suffix').value = fb.name_suffix || '';
  document.getElementById('fb_enabled').checked = !!fb.enabled;
  document.getElementById('fb_manufacturer').value = fb.manufacturer;
  document.getElementById('fb_bambu_family').value = fb.bambu_family || 'x1';
  document.getElementById('fb_work_start').value = fb.work_start;
  document.getElementById('fb_work_end').value = fb.work_end;
  document.getElementById('fb_max_queue_days').value = fb.max_queue_days;
  toggleFarmbotManufacturerFields();
  document.getElementById('farmbotModal').classList.add('show');
}

function closeFarmbotModal(){
  document.getElementById('farmbotModal').classList.remove('show');
  farmbotModalEditId = null;
}

function collectFarmbotModalFields(){
  return {
    name_suffix: document.getElementById('fb_name_suffix').value.trim(),
    enabled: document.getElementById('fb_enabled').checked,
    manufacturer: document.getElementById('fb_manufacturer').value,
    bambu_family: document.getElementById('fb_bambu_family').value,
    work_start: document.getElementById('fb_work_start').value.trim(),
    work_end: document.getElementById('fb_work_end').value.trim(),
    max_queue_days: document.getElementById('fb_max_queue_days').value.trim(),
  };
}

async function submitFarmbotModal(){
  const data = collectFarmbotModalFields();
  const errBox = document.getElementById('farmbotModalError');
  errBox.style.display = 'none';
  const isEdit = !!farmbotModalEditId;
  let res, resData;
  try{
    res = await fetch(isEdit ? '/api/farmbots/' + farmbotModalEditId : '/api/farmbots', {
      method: isEdit ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data)
    });
    resData = await res.json().catch(() => ({}));
  } catch(e){
    errBox.textContent = 'Netzwerkfehler beim Speichern.';
    errBox.style.display = 'block';
    return;
  }
  if(!res.ok){
    errBox.textContent = resData.error || 'FarmBot konnte nicht gespeichert werden.';
    errBox.style.display = 'block';
    return;
  }
  closeFarmbotModal();
  showToast('Gespeichert.', 'ok');
  refreshSettingsPanel();
}

async function saveFarmbotFields(farmbotId, data){
  try{
    const res = await fetch('/api/farmbots/' + farmbotId, {
      method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data)
    });
    if(!res.ok){
      const resData = await res.json().catch(() => ({}));
      showToast(resData.error || 'Aenderung konnte nicht gespeichert werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Speichern.', 'err');
    return;
  }
  refreshSettingsPanel();
}

async function deleteFarmbot(farmbotId){
  try{
    const res = await fetch('/api/farmbots/' + farmbotId, { method:'DELETE' });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'FarmBot konnte nicht entfernt werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Entfernen.', 'err');
    return;
  }
  showToast('FarmBot entfernt.', 'ok');
  refreshSettingsPanel();
}

// v2.8.0: Sprache muss vor dem ersten refresh()/applyTranslations()-Lauf
// feststehen, da sonst Kacheln kurz in der falschen Sprache aufblitzen
// wuerden. Bei frischer Installation (noch keine config.json beim
// Programmstart, siehe CONFIG_WAS_FRESH/first_run) wird stattdessen
// zunaechst die Sprachauswahl gezeigt - erst danach startet der normale
// Seitenaufbau (inkl. periodischem refresh()).
async function initLanguageAndStart(){
  let settings = {};
  try{
    settings = await fetch('/api/settings').then(r => r.json());
  }catch(e){}
  if(settings && settings.language && I18N[settings.language]){
    currentLang = settings.language;
  }
  applyTranslations();
  populateLanguageSelect();
  setLayoutCols(getLayoutCols());
  loadVersion();
  checkUpdateSilent();
  if(settings && settings.first_run){
    showFirstRunLanguagePicker();
  }
  refresh();
  setInterval(refresh, 2500);
}
initLanguageAndStart();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    _cleanup_old_binaries()
    host = dash.cfg["server"].get("host", "0.0.0.0")
    port = int(dash.cfg["server"].get("port", 8000))
    print(f"Dashboard laeuft auf http://{host}:{port}  (im lokalen Netz erreichbar ueber die IP dieses PCs)")
    app.run(host=host, port=port, debug=False, threaded=True)
