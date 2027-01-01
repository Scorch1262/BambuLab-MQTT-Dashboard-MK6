"""DashboardApp, Teil: settings."""

import os
import shutil
import threading
import uuid
from drucker_dashboard import config

from drucker_dashboard.config import _resolve_history_max_jobs, save_config
from drucker_dashboard.constants import FORMLABS_PRINTER_TYPES, SUPPORTED_LANGUAGES
from drucker_dashboard.paths import STORAGE_SUBDIRS, base_dir, files_root, set_storage_dir
from drucker_dashboard.printers.formlabs import FL_CLOUD
from drucker_dashboard.storage_files import (
    MERGE_KEYS,
    _storage_copy_one,
    _storage_merge_list,
    _storage_prune_empty,
    _storage_scan,
)


class DashboardAppSettingsMixin:
    # ------------------------------------------------------------------
    # Einstellungen-Modus - bislang nur per Hand in config.json
    # aenderbarer "history_max_jobs" (siehe _resolve_history_max_jobs())
    # jetzt zusaetzlich ueber die Web-Oberflaeche aenderbar. Analog zu
    # update_extras_mqtt_settings() wird der Effekt (Limit des bereits
    # laufenden PrintHistoryStore) SOFORT uebernommen, kein Neustart noetig.
    # ------------------------------------------------------------------
    def get_settings(self):
        return {
            "history_max_jobs": self.cfg.get("history_max_jobs"),
            # Siehe SUPPORTED_LANGUAGES/CONFIG_WAS_FRESH/update_language().
            "language": self.cfg.get("language", "de"),
            "design": self.design(),
            "first_run": config.CONFIG_WAS_FRESH,
            "storage_dir": self.cfg.get("storage_dir", "") or "",
            # Secret wird NIE zurueckgegeben, nur ob eines gesetzt ist
            "formlabs_cloud": {
                "client_id": self.cfg["formlabs_cloud"].get("client_id", ""),
                "has_secret": bool(self.cfg["formlabs_cloud"].get("client_secret")),
            },
        }

    # Formlabs-Cloud-Zugangsdaten speichern; leeres Secret = bisheriges
    # behalten. Danach werden die Formlabs-Druckerkarten neu verbunden
    # (Cloud-Modus bei gesetzten Zugangsdaten, sonst PreFormServer).
    def update_formlabs_cloud(self, client_id, client_secret):
        fc = self.cfg["formlabs_cloud"]
        fc["client_id"] = (client_id or "").strip()
        if client_secret:
            fc["client_secret"] = str(client_secret).strip()
        if not fc["client_id"]:
            fc["client_secret"] = ""
        save_config(self.cfg)
        FL_CLOUD.configure(fc["client_id"], fc["client_secret"])
        for p in list(self.cfg["printers"]):
            if p.get("type") in FORMLABS_PRINTER_TYPES:
                old = self.connections.pop(p["id"], None)
                if old:
                    old.stop()
                self._start_printer(p)
        return True

    def update_preform_autostart(self, enabled, exe):
        pa = self.cfg["preform_autostart"]
        pa["enabled"] = bool(enabled)
        pa["exe"] = (exe or "").strip().strip('"')
        save_config(self.cfg)
        return True

    def test_formlabs_cloud(self):
        """Ruft /printers/ ab und liefert Alias/Seriennummer/Status zur Kontrolle."""
        if not FL_CLOUD.configured():
            return False, "Client-ID und Client-Secret eintragen und speichern.", []
        try:
            lst = FL_CLOUD.printers(force=True)
        except Exception as e:
            return False, str(e), []
        out = []
        for pr in lst:
            ps = pr.get("printer_status") or {}
            out.append(
                {
                    "alias": pr.get("alias") or "",
                    "serial": pr.get("serial") or "",
                    "type": pr.get("machine_type_id") or "",
                    "status": ps.get("status") or "",
                }
            )
        return True, None, out

    def update_history_max_jobs(self, raw_value):
        self.cfg["history_max_jobs"] = raw_value
        save_config(self.cfg)
        self.history.max_jobs_per_printer = _resolve_history_max_jobs(raw_value)
        return True

    # ------------------------------------------------------------------
    # Speicherort der Druckdateien (Einstellungen)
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
                    return (
                        False,
                        "Der Zielordner darf nicht in den Datenordnern des alten Speicherorts liegen (und umgekehrt).",
                    )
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
        self._storage_move = {
            "state": "running",
            "total_files": len(files),
            "total_bytes": need,
            "done_files": 0,
            "done_bytes": 0,
            "errors": [],
            "phase": "copy",
        }
        threading.Thread(target=self._storage_move_worker, args=(old_root, target, stored, files), daemon=True).start()
        return True, None

    def _storage_switch(self, stored):
        self.cfg["storage_dir"] = stored
        self.cfg["standard_parts_moved"] = True  # ab jetzt ziehen sie beim Wechsel mit um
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
                if os.path.basename(rel) in MERGE_KEYS:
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
            # Phase 2: kurz sperren, Nachzügler kopieren, Listen zusammenführen, umschalten
            st["phase"] = "finish"
            locks = [
                self.history._lock,
                self.queue._lock,
                self.farmbot_queue._lock,
                self._parts_lock,  # Reihenfolge wie bei den Standardteilen: erst _parts_lock
                self.parts._lock,
            ]
            for lk in locks:
                lk.acquire()
            try:
                final = _storage_scan(old_root)
                for rel, _sz in final:
                    if os.path.basename(rel) in MERGE_KEYS:
                        _storage_merge_list(os.path.join(old_root, rel), os.path.join(target, rel))
                    else:
                        _storage_copy_one(old_root, target, rel)
                bad = []
                for rel, _sz in final:
                    a, b = os.path.join(old_root, rel), os.path.join(target, rel)
                    if not os.path.exists(b) or (
                        os.path.basename(rel) not in MERGE_KEYS and os.path.getsize(a) != os.path.getsize(b)
                    ):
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

    def design(self):
        """Aussehen der Oberflaeche: "classic" (bisher, Standard) oder "v2" (Dashboard-Design v2.1.0)."""
        return "v2" if self.cfg.get("design") == "v2" else "classic"

    def update_design(self, design):
        if design not in ("classic", "v2"):
            return False, "Unbekanntes Design."
        self.cfg["design"] = design
        save_config(self.cfg)
        return True, None

    def update_language(self, lang):
        """Auf ausdruecklichen Nutzerwunsch - Oberflaechensprache,
        umschaltbar im Einstellungen-Modus UND (beim allerersten Start
        ohne vorhandene config.json) ueber den Sprachauswahl-Dialog, der
        dann als Erstes beim Oeffnen der Seite erscheint (siehe
        CONFIG_WAS_FRESH/get_settings()). Setzt CONFIG_WAS_FRESH IMMER mit
        zurueck, auch wenn der Nutzer zufaellig die bereits aktive Sprache
        erneut waehlt - der Dialog darf in diesem Prozess danach in jedem
        Fall nicht mehr erscheinen."""
        if lang not in SUPPORTED_LANGUAGES:
            return False, "Unbekannter Sprachcode."
        self.cfg["language"] = lang
        save_config(self.cfg)
        config.CONFIG_WAS_FRESH = False
        return True, None
