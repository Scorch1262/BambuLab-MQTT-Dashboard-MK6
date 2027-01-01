"""Gesamte Konfiguration und alle gespeicherten Daten als Zip-Datei.

Das Zip wird beim Herunterladen stueckweise erzeugt (kein Zwischenspeichern) -
wichtig auf kleinen Geraeten, weil die Druckdateien gross werden koennen.
"""

import os
import zipfile
from datetime import datetime

from drucker_dashboard.paths import STORAGE_SUBDIRS, base_dir, files_root
from drucker_dashboard.version import APP_VERSION

# Liegen immer im Programmordner
DATA_FILES = (
    "config.json",
    "material_stock.json",
    "farm_layout.json",
    "spare_parts_stock.json",
    "maintenance_log.json",
    "maintenance_state.json",
)
PHOTO_DIR = "spare_photos"
_SKIP_SUFFIXES = (".tmp", ".part")
_CHUNK = 256 * 1024

README_TEXT = """Sicherung des Drucker-Dashboards v{version} vom {date}

ACHTUNG: config.json enthaelt Zugangsdaten (Access Codes, API-Keys, Passwoerter).

Zurueckspielen: im Dashboard unter Einstellungen (ganz unten) "Sicherung einspielen".

Von Hand, falls das Dashboard nicht startet: Dashboard beenden, den Inhalt dieser Datei
in den Programmordner kopieren (vorhandene Dateien ersetzen), Dashboard starten.
Ist ein eigener Speicherort fuer Druckdateien eingestellt, gehoeren die Ordner
{folders} dorthin.
"""


def storage_reachable(configured: str) -> bool:
    """False, wenn ein eigener Speicherort eingestellt, aber gerade nicht da ist."""
    if not configured:
        return True
    return os.path.realpath(files_root()) == os.path.realpath(os.path.abspath(configured))


def backup_entries() -> list:
    """Liste (Pfad auf der Platte, Name im Zip) aller Daten."""
    base, root = base_dir(), files_root()
    entries = [(os.path.join(base, name), name) for name in DATA_FILES]
    entries = [e for e in entries if os.path.isfile(e[0])]
    for parent, folder in [(base, PHOTO_DIR)] + [(root, sub) for sub in STORAGE_SUBDIRS]:
        for path, _dirs, names in os.walk(os.path.join(parent, folder)):
            for name in sorted(names):
                if not name.endswith(_SKIP_SUFFIXES):
                    full = os.path.join(path, name)
                    entries.append((full, os.path.relpath(full, parent).replace(os.sep, "/")))
    return entries


def backup_summary() -> dict:
    files = size = 0
    for path, _name in backup_entries():
        try:
            size += os.path.getsize(path)
            files += 1
        except OSError:
            pass
    return {"files": files, "bytes": size}


def backup_filename() -> str:
    return f"drucker-dashboard-sicherung-{datetime.now():%Y%m%d-%H%M}-v{APP_VERSION}.zip"


class _Pipe:
    """Nimmt die Ausgabe von zipfile auf, bis sie an den Browser weitergegeben ist."""

    def __init__(self):
        self.parts = []

    def write(self, data):
        self.parts.append(bytes(data))
        return len(data)

    def flush(self):
        pass

    def take(self) -> bytes:
        data, self.parts = b"".join(self.parts), []
        return data


def stream_backup():
    """Erzeugt das Zip als Folge von Byte-Bloecken."""
    pipe = _Pipe()
    entries = backup_entries()
    with zipfile.ZipFile(pipe, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        info = README_TEXT.format(
            version=APP_VERSION, date=f"{datetime.now():%d.%m.%Y %H:%M}", folders=", ".join(STORAGE_SUBDIRS)
        )
        archive.writestr("LIESMICH.txt", info)
        for path, name in entries:
            try:
                source = open(path, "rb")
            except OSError:
                continue  # inzwischen geloescht (z. B. aelterer Verlaufseintrag)
            with source, archive.open(name, "w", force_zip64=True) as target:
                while True:
                    chunk = source.read(_CHUNK)
                    if not chunk:
                        break
                    target.write(chunk)
                    data = pipe.take()
                    if data:
                        yield data
            yield pipe.take()
    yield pipe.take()
