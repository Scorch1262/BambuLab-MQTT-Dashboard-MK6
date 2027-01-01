"""Druckverlauf auf der Festplatte."""

from datetime import datetime
from typing import Optional
import json
import os
import shutil
import threading
import uuid

from drucker_dashboard.config import _safe_seg
from drucker_dashboard.constants import PRINT_HISTORY_MAX_JOBS
from drucker_dashboard.gcode.preview import _extract_print_duration_seconds, _extract_thumbnail
from drucker_dashboard.paths import files_root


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

    # Instanz-Attribut statt fester Klassenkonstante - wird beim
    # Anlegen aus config.json ("history_max_jobs") gespeist, siehe
    # _resolve_history_max_jobs(). None bedeutet "kein Limit".
    def __init__(self, max_jobs_per_printer: Optional[int] = PRINT_HISTORY_MAX_JOBS):
        self._lock = threading.Lock()
        self.max_jobs_per_printer = max_jobs_per_printer

    def dir_for(self, printer_id: str) -> str:
        d = os.path.join(files_root(), "print_history", _safe_seg(printer_id))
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
                # self.max_jobs_per_printer kann jetzt None sein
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
                    removed = entries[self.max_jobs_per_printer :]
                    entries = entries[: self.max_jobs_per_printer]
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
        """Aktualisiert einen BESTEHENDEN Verlaufseintrag auf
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
