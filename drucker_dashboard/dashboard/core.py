"""DashboardApp, Teil: core."""

import os
import threading

from drucker_dashboard.config import _resolve_history_max_jobs, load_config, save_config
from drucker_dashboard.constants import CREALITY_TYPES, FORMLABS_PRINTER_TYPES, FORMLABS_TYPES, PRUSA_TYPES
from drucker_dashboard.integrations.extras_mqtt import ExtrasMqttManager
from drucker_dashboard.integrations.preform import PreFormServerManager
from drucker_dashboard.integrations.progress_mqtt import ProgressPublisher
from drucker_dashboard.paths import base_dir, files_root, set_storage_dir
from drucker_dashboard.printers.anycubic import AnycubicConnection
from drucker_dashboard.printers.bambu.connection_class import PrinterConnection
from drucker_dashboard.printers.creality import CrealityConnection
from drucker_dashboard.printers.elegoo import ElegooConnection
from drucker_dashboard.printers.flashforge import FlashforgeConnection
from drucker_dashboard.printers.formlabs import FL_CLOUD, FormlabsCloudConnection, FormlabsLocalApiConnection
from drucker_dashboard.printers.makerbot import MakerBotConnection
from drucker_dashboard.printers.octoprint import OctoPrintConnection
from drucker_dashboard.printers.prusa import PrusaLinkConnection
from drucker_dashboard.printers.snapmaker import SnapmakerConnection
from drucker_dashboard.printers.ultimaker import UltimakerConnection
from drucker_dashboard.stores.history import PrintHistoryStore
from drucker_dashboard.stores.queue import PrintQueueStore
from drucker_dashboard.storage_files import recover_standard_parts
from drucker_dashboard.stores.standard_parts import StandardPartsStore

LAN_CONNECTIONS = {
    "anycubic_kobra": AnycubicConnection,
    "elegoo_cc": ElegooConnection,
    "flashforge": FlashforgeConnection,
    "snapmaker2": SnapmakerConnection,
    "makerbot": MakerBotConnection,
}


class DashboardAppCoreMixin:
    PRINT_JOB_MAX_AGE_SEC = 20 * 60  # Aufraeumen liegen gebliebener Temp-Dateien

    def __init__(self):
        self.cfg = load_config()
        set_storage_dir(self.cfg.get("storage_dir"))  # v2.32.0
        self._recover_standard_parts()
        FL_CLOUD.configure(
            self.cfg["formlabs_cloud"].get("client_id"), self.cfg["formlabs_cloud"].get("client_secret")
        )  # v2.36.0
        self.preform = PreFormServerManager(self.cfg)  # v2.37.0
        import atexit

        atexit.register(self.preform.stop)
        # (Autostart erst nach dem Laden der Drucker, siehe unten)
        self._storage_lock = threading.Lock()
        self._storage_move = {"state": "idle"}
        self.connections = {}
        # Limit aus config.json ("history_max_jobs") statt der
        # bisher fest codierten Konstante - siehe _resolve_history_max_jobs().
        self.history = PrintHistoryStore(_resolve_history_max_jobs(self.cfg.get("history_max_jobs")))
        self.queue = PrintQueueStore()  # Siehe PrintQueueStore-Kommentar
        self.parts = StandardPartsStore()  # Standardteile
        self._parts_lock = threading.Lock()
        self.extras = ExtrasMqttManager(self.cfg)
        self.extras.start()
        self.preform.maybe_autostart()  # Vor den Verbindungen, Formlabs-Karten finden ihn dann sofort
        for p in self.cfg["printers"]:
            self._start_printer(p)
        self._print_jobs = {}  # job_id -> {local_path, remote_name, printer_id, created,
        #            history_ref, queue_ref} (letzte zwei: MK6 v1.2.0)
        self._just_started = {}  # printer_id -> Zeitpunkt des letzten Druckstarts
        self._print_jobs_lock = threading.Lock()
        self._print_progress = {}  # job_id -> {phase, sent, total, percent, error, ams}
        self._print_progress_lock = threading.Lock()
        # printer_id -> (auth_id, auth_key, gestartet_um) - siehe
        # start_ultimaker_pairing()/check_ultimaker_pairing(). Nur
        # WAEHREND einer laufenden Kopplung befuellt, danach entfernt
        # (erfolgreich: id/key wandern dauerhaft in config.json).
        self._ultimaker_pending_auth = {}
        # ------------------------------------------------------------------
        # FarmBot - siehe Klassenkommentar beim Abschnitt "FarmBot"
        # weiter unten (nahe pick_farmbot_job()) fuer die vollstaendige
        # Beschreibung. Eigene PrintQueueStore-Instanz (siehe dortiger
        # Kommentar: gleiche Ablage-/Dauer-Schaetzungs-Logik, eigener
        # Ordner "farmbot_queue/<farmbot_id>/", damit FarmBot-Warteschlangen
        # niemals mit den Warteschlangen einzelner Drucker (self.queue)
        # verwechselt/vermischt werden koennen - siehe docs/historie.md v2.6.0,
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
        ProgressPublisher(self).start()

    def _recover_standard_parts(self):
        """Einmalig nach dem Update: zurueckgebliebene Standardteile an den Speicherort holen."""
        if not self.cfg.get("storage_dir") or self.cfg.get("standard_parts_moved"):
            return
        root = files_root()
        if os.path.realpath(root) == os.path.realpath(base_dir()):
            return  # Speicherort gerade nicht erreichbar - beim naechsten Start erneut
        try:
            count = recover_standard_parts(base_dir(), root)
        except Exception as e:
            print(f"[MK6] Standardteile konnten nicht uebernommen werden (bleiben im Programmordner): {e}")
            return
        if count:
            print(f"[MK6] {count} Dateien der Standardteile an den Speicherort {root} uebernommen.")
        self.cfg["standard_parts_moved"] = True
        save_config(self.cfg)

    def _start_printer(self, printer_cfg: dict):
        # MK6: Verlaufsordner fuer JEDEN Drucker anlegen, unabhaengig vom
        # Typ und noch bevor je ein Druckauftrag gesendet wurde (siehe
        # PrintHistoryStore-Kommentar) - deckt sowohl beim Programmstart
        # aus config.json geladene als auch ueber add_printer() neu
        # angelegte Drucker ab, da beide Wege ueber diese Methode laufen.
        self.history.ensure_dir(printer_cfg["id"])
        self.queue.ensure_dir(printer_cfg["id"])  # Siehe PrintQueueStore-Kommentar
        ptype = printer_cfg.get("type", "bambu")
        if ptype in FORMLABS_PRINTER_TYPES and FL_CLOUD.configured():
            # Cloud-Modus (kein PreFormServer noetig), siehe FormlabsCloudClient
            conn = FormlabsCloudConnection(printer_cfg, FL_CLOUD)
        elif ptype in FORMLABS_TYPES:
            conn = FormlabsLocalApiConnection(printer_cfg, self.cfg.get("preform_server"))
        elif ptype == "octoprint":
            conn = OctoPrintConnection(printer_cfg)
        elif ptype in CREALITY_TYPES:
            conn = CrealityConnection(printer_cfg)
        elif ptype == "ultimaker":
            conn = UltimakerConnection(printer_cfg)
        elif ptype in PRUSA_TYPES:
            conn = PrusaLinkConnection(printer_cfg)
        elif ptype in LAN_CONNECTIONS:
            conn = LAN_CONNECTIONS[ptype](printer_cfg, lambda: save_config(self.cfg))
        else:
            conn = PrinterConnection(printer_cfg)
        self.connections[printer_cfg["id"]] = conn
        conn.start()
