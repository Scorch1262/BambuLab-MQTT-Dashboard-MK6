"""Warteschlangen auf der Festplatte."""

from datetime import datetime
import json
import os
import shutil
import threading
import uuid

from drucker_dashboard.config import _safe_seg
from drucker_dashboard.gcode.preview import _extract_print_duration_seconds, _extract_thumbnail
from drucker_dashboard.paths import files_root


# ----------------------------------------------------------------------
# MK6 v1.2.0 NEUES FEATURE: Warteschlange je Drucker - wird beim
# Hochladen eines Druckauftrags befuellt, wenn der Ziel-Drucker gerade
# beschaeftigt ist (siehe PRINTER_BUSY_STATES/DashboardApp.
# is_printer_busy()), statt den Auftrag sofort zu senden. Der Nutzer kann
# die Warteschlange einsehen, umsortieren, Eintraege loeschen, manuell
# weitere Auftraege (auch aus dem Verlauf, auch fuer einen ANDEREN
# Drucker) hinzufuegen, und nach Fertigstellung des laufenden Drucks per
# Schaltflaeche ("Druckraum leer") den jeweils aeltesten Auftrag an den
# Drucker senden lassen. Siehe README Abschnitt 3j und docs/historie.md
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

    `root` waehlt den obersten Ablageordner (Default weiterhin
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
        d = os.path.join(files_root(), self._root, _safe_seg(printer_id))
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
