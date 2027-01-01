"""Eine heruntergeladene Sicherung wieder einspielen.

In zwei Schritten, damit das laufende Programm nichts ueberschreiben kann:
1. prepare_restore() prueft die Zip-Datei und entpackt sie in einen Zwischenordner.
2. apply_pending_restore() tauscht die Daten beim naechsten Start aus, bevor etwas geladen wird.

Der bisherige Stand bleibt im Ordner "vor_wiederherstellung" erhalten.
"""

import json
import os
import re
import shutil
import zipfile

from drucker_dashboard.backup import DATA_FILES, PHOTO_DIR
from drucker_dashboard.paths import STORAGE_SUBDIRS, base_dir
from drucker_dashboard.version import APP_VERSION

STAGE_DIR = ".wiederherstellung_neu"
ASIDE_DIR = "vor_wiederherstellung"
_MARKER = "bereit.json"
_INFO = "LIESMICH.txt"
_RESERVE = 20 * 1024 * 1024
_FOLDERS = (PHOTO_DIR,) + STORAGE_SUBDIRS


class RestoreError(Exception):
    """code: not_zip, not_backup, newer, no_space (Text dazu steht in der Oberflaeche)."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _version(text):
    return tuple(int(x) for x in text.split("."))


def _allowed(name: str) -> bool:
    if name in DATA_FILES:
        return True
    parts = name.split("/")
    return (
        len(parts) > 1
        and parts[0] in _FOLDERS
        and not any(p in ("", ".", "..") or "\\" in p or ":" in p for p in parts)
    )


def _check(archive: zipfile.ZipFile) -> list:
    """Gibt die einzuspielenden Eintraege zurueck oder wirft RestoreError."""
    names = archive.namelist()
    if _INFO not in names or "config.json" not in names:
        raise RestoreError("not_backup")
    found = re.search(r" v(\d+\.\d+\.\d+) ", archive.read(_INFO).decode("utf-8", "replace").split("\n")[0])
    if not found:
        raise RestoreError("not_backup")
    if _version(found.group(1)) > _version(APP_VERSION):
        raise RestoreError("newer")
    entries = [i for i in archive.infolist() if i.filename != _INFO and not i.is_dir()]
    if not all(_allowed(i.filename) for i in entries):
        raise RestoreError("not_backup")
    for name in DATA_FILES:
        if name in names:
            try:
                data = json.loads(archive.read(name).decode("utf-8"))
            except ValueError:
                raise RestoreError("not_backup")
            if name == "config.json" and not (isinstance(data, dict) and isinstance(data.get("printers"), list)):
                raise RestoreError("not_backup")
    return entries


def prepare_restore(zip_path: str, current_cfg: dict, storage_root: str) -> int:
    """Prueft und entpackt die Sicherung. Die vorhandenen Daten bleiben unveraendert.

    Port/Adresse des Servers und der Speicherort der Druckdateien bleiben die dieses
    Geraets - die Sicherung kann von einem anderen Rechner stammen."""
    base = base_dir()
    stages = {os.path.join(base, STAGE_DIR), os.path.join(storage_root, STAGE_DIR)}
    for stage in stages:
        shutil.rmtree(stage, ignore_errors=True)
    try:
        with zipfile.ZipFile(zip_path) as archive:
            entries = _check(archive)
            if sum(i.file_size for i in entries) + _RESERVE > shutil.disk_usage(storage_root).free:
                raise RestoreError("no_space")
            for info in entries:
                top = info.filename.split("/")[0]
                parent = storage_root if top in STORAGE_SUBDIRS else base
                target = os.path.join(parent, STAGE_DIR, *info.filename.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with archive.open(info) as source, open(target, "wb") as f:
                    shutil.copyfileobj(source, f, 256 * 1024)

        config_path = os.path.join(base, STAGE_DIR, "config.json")
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        cfg["server"] = current_cfg.get("server", cfg.get("server"))
        cfg["storage_dir"] = current_cfg.get("storage_dir", "")
        cfg["standard_parts_moved"] = True
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)

        # Erst jetzt den aelteren "Stand davor" entfernen und die Wiederherstellung freigeben
        for parent in (base, storage_root):
            shutil.rmtree(os.path.join(parent, ASIDE_DIR), ignore_errors=True)
        marker = os.path.join(base, STAGE_DIR, _MARKER)
        items = sorted({i.filename.split("/")[0] for i in entries})
        with open(marker + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"root": storage_root, "items": items}, f)
        os.replace(marker + ".tmp", marker)
        return len(entries)
    except Exception as e:
        for stage in stages:
            shutil.rmtree(stage, ignore_errors=True)
        if isinstance(e, zipfile.BadZipFile):
            raise RestoreError("not_zip")
        raise


def apply_pending_restore() -> None:
    """Beim Programmstart: eine vorbereitete Wiederherstellung ausfuehren.
    Kann nach einem Abbruch (Stromausfall) gefahrlos erneut laufen."""
    base = base_dir()
    stage = os.path.join(base, STAGE_DIR)
    marker = os.path.join(stage, _MARKER)
    if not os.path.isfile(marker):
        shutil.rmtree(stage, ignore_errors=True)  # Rest eines abgebrochenen Hochladens
        return
    try:
        with open(marker, "r", encoding="utf-8") as f:
            plan = json.load(f)
        root, items = plan["root"], plan["items"]
        if not os.path.isdir(root):
            print(f"[MK6] Wiederherstellung wartet: Speicherort {root} ist nicht erreichbar.")
            return
        targets = [(base, n) for n in DATA_FILES + (PHOTO_DIR,)] + [(root, n) for n in STORAGE_SUBDIRS]
        for parent, name in targets:
            current = os.path.join(parent, name)
            new = os.path.join(parent, STAGE_DIR, name)
            old = os.path.join(parent, ASIDE_DIR, name)
            if name in items and not os.path.exists(new):
                continue  # schon erledigt
            if os.path.exists(current) and not os.path.exists(old):
                os.makedirs(os.path.dirname(old), exist_ok=True)
                os.replace(current, old)
            if os.path.exists(new):
                os.replace(new, current)
        os.remove(marker)
        for folder in {stage, os.path.join(root, STAGE_DIR)}:
            shutil.rmtree(folder, ignore_errors=True)
        print(f"[MK6] Sicherung eingespielt. Der Stand davor liegt im Ordner {ASIDE_DIR}.")
    except Exception as e:
        print(f"[MK6] Wiederherstellung fehlgeschlagen: {e}")
