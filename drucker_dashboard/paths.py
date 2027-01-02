"""Pfade fuer Programm, Konfiguration und Druckdateien."""

import os
import shutil
import sys
import threading

from drucker_dashboard.macos import bundle_dir


# ----------------------------------------------------------------------
# Pfade: Config liegt neben der EXE (bzw. neben app.py im Dev-Betrieb)
# ----------------------------------------------------------------------
def base_dir() -> str:
    """Ordner fuer Konfiguration und Daten."""
    data_dir = os.environ.get("DASHBOARD_DATA_DIR", "").strip()
    if data_dir:  # Container: Daten getrennt vom Programm
        os.makedirs(data_dir, exist_ok=True)
        return data_dir
    bundle = bundle_dir()
    if bundle:
        # In der macOS-App duerfen keine Daten liegen (ein Update ersetzt sie). Liegt die App im Ordner einer
        # bisherigen Installation (config.json daneben), werden diese Daten weiter benutzt.
        beside = os.path.dirname(bundle)
        if os.path.isfile(os.path.join(beside, "config.json")):
            return beside
        data = os.path.expanduser("~/Library/Application Support/DruckerDashboard")
        os.makedirs(data, exist_ok=True)
        return data
    if getattr(sys, "frozen", False):  # laeuft als PyInstaller-EXE
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def program_dir() -> str:
    """Ordner der mitgelieferten Programme (FFmpeg, FtpsUploadHelper, PreFormServer)."""
    bundle = bundle_dir()
    if bundle:
        return os.path.join(bundle, "Contents", "Resources")
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Frei waehlbarer Speicherort fuer Druckdateien (Druckverlauf,
# Warteschlangen, FarmBot-Warteschlange). Leer = Ordner neben dem Programm
# (wie bisher). config.json, Materiallager und Farm-Layout bleiben immer
# neben dem Programm.
STORAGE_SUBDIRS = ("print_history", "print_queue", "farmbot_queue", "standard_parts")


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
            print(
                f"[MK6] Warnung: Speicherort {_STORAGE_DIR!r} ist nicht erreichbar - "
                f"verwende vorübergehend den Programmordner."
            )
    return base_dir()


def _find_ftps_upload_helper():
    """Sucht nach einer separat mitgelieferten FtpsUploadHelper-exe im
    selben Ordner wie das Hauptprogramm. Siehe ausfuehrliche Begruendung
    bei PrinterConnection._ftps_upload_once(): eine separate
    Helfer-exe statt eines Selbstaufrufs mit verstecktem Kommandozeilen-
    Flag, um Sicherheitssoftware-Heuristiken nicht zu triggern. Gibt
    None zurueck, wenn keine gefunden wird - der Aufrufer faellt dann
    auf den Selbstaufruf-Mechanismus zurueck (z. B. im Entwicklungs-
    betrieb ohne vorherigen Build der Helfer-exe)."""
    name = "FtpsUploadHelper.exe" if os.name == "nt" else "FtpsUploadHelper"
    candidate = os.path.join(program_dir(), name)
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
    candidate = os.path.join(program_dir(), name)
    if os.path.isfile(candidate):
        return candidate
    return shutil.which("ffmpeg")


CONFIG_PATH = os.path.join(base_dir(), "config.json")


LOCK = threading.Lock()
