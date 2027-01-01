"""Gemeinsame Konstanten: Druckertypen, Standardkonfiguration, Zustaende."""

# Nach oben vorgezogen (war urspruenglich erst nach DEFAULT_CONFIG
# definiert), damit DEFAULT_CONFIG unten direkt darauf verweisen kann statt
# den Wert 30 ein zweites Mal hart zu codieren.
PRINT_HISTORY_MAX_JOBS = 30  # Standardwert, ueber config.json ueberschreibbar (siehe _resolve_history_max_jobs())


DEFAULT_CONFIG = {
    "server": {"host": "0.0.0.0", "port": 8000},
    "preform_server": "http://localhost:44388",
    "formlabs_cloud": {"client_id": "", "client_secret": ""},  # v2.36.0
    "preform_autostart": {"enabled": False, "exe": ""},  # v2.37.0
    # Oberflaechensprache (siehe SUPPORTED_LANGUAGES weiter unten
    # Und den Abschnitt "Mehrsprachigkeit" in docs/historie.md) - "de" als
    # Standardwert, damit bestehende config.json-Dateien ohne dieses Feld
    # (siehe load_config()-Migration) unveraendert auf Deutsch weiterlaufen.
    "language": "de",
    # Ueber config.json einstellbar (siehe _resolve_history_max_jobs()
    # und README Abschnitt 3) - Standardwert unveraendert wie zuvor fest
    # codiert (PRINT_HISTORY_MAX_JOBS = 30).
    "history_max_jobs": PRINT_HISTORY_MAX_JOBS,
    "extras_mqtt": {"enabled": False, "host": "", "port": 1883, "username": "", "password": "", "tls": False},
    # Raeume/Gruppen (siehe DashboardApp.add_group() etc.) - jede
    # Gruppe nur {"id","name","order"}, die Zuordnung eines Druckers zu
    # einer Gruppe steht beim jeweiligen Drucker selbst ("group_id",
    # siehe load_config()-Migration unten), nicht umgekehrt bei der
    # Gruppe - vermeidet zwei Quellen der Wahrheit fuer dieselbe Relation.
    "groups": [],
    # Frei benennbare, vom Drucker UNABHAENGIGE RTSP(S)-Kameras
    # (z. B. eine Raumuebersichtskamera) - siehe DashboardApp.
    # add_rtsp_camera()/generic_rtsp_mjpeg_generator().
    "rtsp_cameras": [],
    # MQTT-Sensoren/Schalter, die KEINEM Drucker zugeordnet sind
    # (z. B. ein Raumthermometer) - vorher musste jeder Sensor/Schalter
    # zwingend an einen bestehenden Drucker haengen ("extras" je Drucker),
    # siehe DashboardApp.add_standalone_extra()/README Abschnitt 8.
    "standalone_extras": [],
    "printers": [],
    # Eigenstaendige Druckauftrags-Warteschlangen mit automatischer
    # Terminierung und Drucker-Zuweisung - siehe DashboardApp.add_farmbot()
    # und den Abschnitt "FarmBot" weiter unten.
    "farmbots": [],
}


FORMLABS_TYPES = (
    "formlabs",
    "formlabs_wash",
    "formlabs_cure",
    # Form Studio 1 (Drucker) und Form Studio Wash+Cure -
    # gleiche Anbindung wie die uebrigen Formlabs-Typen
    "formlabs_studio1",
    "formlabs_studio_wc",
)


FORMLABS_PRINTER_TYPES = ("formlabs", "formlabs_studio1")  # Typen, die Materialien/Cloud-Status haben


# Alle Creality-"Versionen" nutzen technisch dieselbe Anbindung (Moonraker-
# API, siehe CrealityConnection) - die verschiedenen Typwerte dienen nur
# der Beschriftung/Auswahl im Formular, nicht einer unterschiedlichen
# technischen Anbindung.
# Enthaelt alle Klipper/Moonraker-Drucker, auch die anderer Hersteller.
CREALITY_TYPES = (
    "creality_k1",
    "creality_k1c",
    "creality_k1max",
    "creality_k1se",
    "creality_other",
    "qidi",
    "snapmaker_u1",
    "elegoo_neptune",
    "anycubic_rinkhals",
)


# Drucker mit eigenem LAN-Protokoll (printers/elegoo.py, flashforge.py, snapmaker.py, makerbot.py)
LAN_TYPES = ("elegoo_cc", "flashforge", "snapmaker2", "makerbot", "anycubic_kobra")
LAN_DEFAULT_PORTS = {
    "elegoo_cc": 3030,
    "flashforge": 8898,
    "snapmaker2": 8080,
    "makerbot": 9999,
    "anycubic_kobra": 18910,
}


GLOBAL_QUEUE_KEY = "__global__"  # Schluessel der globalen Warteschlange im PrintQueueStore


# Prusa-Drucker ueber die lokale PrusaLink-API (Prusa-Link-Web spec/openapi.yaml). Alle Modelle
# nutzen dieselbe Anbindung; der Typ bestimmt Beschriftung und Wartungsprofil.
PRUSA_TYPES = (
    "prusa_core_one",
    "prusa_core_one_l",
    "prusa_mk4",
    "prusa_mk39",
    "prusa_mk35",
    "prusa_mk3",
    "prusa_mini",
    "prusa_xl",
    "prusa_sl1",
    "prusa_other",
)


KNOWN_TYPES = ("bambu",) + FORMLABS_TYPES + ("octoprint",) + CREALITY_TYPES + ("ultimaker",) + PRUSA_TYPES + LAN_TYPES


# FarmBot unterstuetzt bewusst nur Druckertypen, fuer die bereits
# ein automatisierter Upload+Druckstart ohne Nutzer-Interaktion am
# Drucker selbst existiert (siehe prepare_print_job()/send_ultimaker_
# print_now()) - OctoPrint und Creality/Klipper haben aktuell KEINEN
# solchen Pfad (nur manuelle Bedienung), waeren also fuer eine
# Automatische Warteschlange nicht sinnvoll nutzbar. Siehe docs/historie.md
# v2.6.0 fuer die bewusste Entscheidung, das vorerst NICHT zusaetzlich
# nachzuruesten.
FARMBOT_MANUFACTURERS = ("bambu", "ultimaker")


# Mehrsprachigkeit - die eigentlichen Uebersetzungen liegen
# vollstaendig im Frontend (siehe I18N-Objekt im <script>-Block von
# INDEX_HTML); das Backend kennt nur die gueltigen Sprachcodes zur
# Validierung von config.json/PUT /api/settings. Server-Fehlermeldungen
# (jsonify({"error": ...})) bleiben bewusst auf Deutsch - siehe
# docs/historie.md v2.8.0 fuer die Begruendung dieser Abgrenzung.
SUPPORTED_LANGUAGES = ("de", "en", "fr", "es", "zh", "ja", "tr")


# True, solange seit dem Start dieses Prozesses noch KEINE
# config.json existierte (vor dem allerersten load_config()-Aufruf unten)
# UND seitdem noch keine Einstellung gespeichert wurde - siehe
# get_settings()/update_language() sowie den Sprachauswahl-Dialog, der
# serverseitig genau in diesem Fall beim Oeffnen der Seite als Erstes
# angezeigt werden soll (auf ausdruecklichen Nutzerwunsch). Wird beim
# ersten erfolgreichen PUT /api/settings wieder auf False gesetzt, damit
# der Dialog in diesem Prozess danach nicht erneut erscheint.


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
# DashboardApp.start_confirm_print_job()/send_file_print_now());
# fuer alle anderen Typen bleibt der angelegte Ordner leer, das
# Untermenue zeigt dann "noch keine Druckauftraege" an. Der Ordner wird
# bewusst bereits beim Anlegen/Start jedes Druckers erzeugt (nicht erst
# beim ersten Druck), damit er zuverlaessig vorhanden ist, sobald der
# Nutzer manuell hineinschauen moechte.
#
# Die maximale Anzahl aufbewahrter Eintraege pro Drucker ist
# jetzt ueber "history_max_jobs" in config.json einstellbar (Zahl, oder
# null/"unendlich" fuer unbegrenzt) - PRINT_HISTORY_MAX_JOBS (oben, vor
# DEFAULT_CONFIG definiert) ist dabei nur noch der Standardwert, falls
# das Feld in config.json fehlt. Siehe _resolve_history_max_jobs().
# ----------------------------------------------------------------------

# Zustaende, in denen ein Drucker als "beschaeftigt" gilt (ein
# Druckauftrag belegt gerade den Druckraum) - dieselbe Zustandsmenge wie
# stateClass() im Frontend fuer den "running"/"paused"-Badge verwendet,
# hier aber fuer eine Backend-Entscheidung: neue Druckauftraege werden in
# diesem Zustand NICHT an den Drucker geschickt, sondern in dessen
# Warteschlange gelegt (siehe PrintQueueStore, DashboardApp.
# is_printer_busy()/enqueue_upload()/start_next_queued_print()). PAUSE/
# PAUSED zaehlt bewusst mit dazu - der vorherige Auftrag ist dann noch
# nicht abgeschlossen, der Druckraum also weiterhin belegt.
PRINTER_BUSY_STATES = {
    "RUNNING",
    "PRINTING",
    "WASHING",
    "CURING",
    "BUSY",
    "OPERATIONAL",
    "PAUSE",
    "PAUSED",
}


# Fuer Bambu Lab reicht "nicht in PRINTER_BUSY_STATES" allein NICHT
# aus, um die Warteschlange fortzusetzen ("Druckraum leer") - dazwischen
# liegende Uebergangszustaende wie z. B. "PREPARE"/"SLICING" (Drucker
# bereitet bereits den naechsten, ihm intern bekannten Vorgang vor bzw.
# raeumt noch auf) sind zwar nicht in PRINTER_BUSY_STATES, aber ebenfalls
# NICHT "fertig". DashboardApp.is_ready_for_next_print() verlangt bei
# Bambu deshalb EXPLIZIT einen dieser Zustaende: "FINISH" (Druck soeben
# abgeschlossen), "IDLE" (Drucker war zuvor gar nicht am Drucken - z. B.
# frisch gestarteter/verbundener Drucker mit bereits vorbefuellter
# Warteschlange) oder "FAILED" (Druck abgebrochen/fehlgeschlagen - seit
# Der Druckraum ist dann GENAUSO frei wie nach "FINISH", der
# Nutzer muss nur wie gewohnt selbst pruefen/aufraeumen, bevor er
# "Druckraum leer" klickt. Ohne diesen Zustand blieb die Warteschlange
# nach einem fehlgeschlagenen Druck dauerhaft blockiert, da der Drucker
# in "FAILED" verharrt, bis der naechste Druckauftrag gestartet wird -
# ein tatsaechlicher Bug, kein Uebergangszustand wie "PREPARE"/"SLICING").
BAMBU_READY_FOR_NEXT_STATES = {"FINISH", "IDLE", "FAILED"}
