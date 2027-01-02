"""Selbst-Update aus dem GitHub-Repository."""

from drucker_dashboard.version import APP_VERSION
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile

from drucker_dashboard.macos import bundle_dir
from drucker_dashboard.paths import program_dir


# ----------------------------------------------------------------------
# Selbst-Update aus dem GitHub-Repo (Update-Button in den
# Einstellungen)
# ----------------------------------------------------------------------
# Quelle: oeffentliches Repo, Standard-Branch "main".
#  - Quellcode-Betrieb: Quellcode-Archiv laden, app.py, ftps_upload_helper.py und
#    das Paket drucker_dashboard/ pruefen (compile) und tauschen (.bak bleibt).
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


UPDATE_FILES = ("app.py", "ftps_upload_helper.py")
UPDATE_PACKAGE = "drucker_dashboard"


_update_lock = threading.Lock()


_update_state = {"state": "idle", "message": "", "version": None}


def _parse_semver(v):
    try:
        return tuple(int(x) for x in str(v).strip().lstrip("vV").split(".")[:3])
    except Exception:
        return None


def _update_fetch(name, timeout=30):
    req = urllib.request.Request(
        UPDATE_RAW_BASE + name, headers={"User-Agent": "mk6-dashboard-updater", "Cache-Control": "no-cache"}
    )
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
    return f"https://github.com/{UPDATE_REPO}/releases/download/v{version}/DruckerDashboard-v{version}-{suf}.zip"


def _release_asset_exists(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "mk6-dashboard-updater"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return 200 <= r.status < 300
    except Exception:
        return False


def _in_container() -> bool:
    """Im Container wird nicht selbst aktualisiert: Aenderungen gingen beim naechsten Neuanlegen verloren."""
    return bool(os.environ.get("DASHBOARD_CONTAINER"))


def update_check():
    """Liefert dict(current, latest, available, can_update, frozen, reason)."""
    frozen = bool(getattr(sys, "frozen", False))
    info = {
        "current": APP_VERSION,
        "latest": None,
        "available": False,
        "can_update": True,
        "frozen": frozen,
        "reason": None,
    }
    src = _update_fetch("app.py")
    latest = _update_remote_version(src)
    info["latest"] = latest
    a, b = _parse_semver(latest), _parse_semver(APP_VERSION)
    info["available"] = bool(a and b and a > b)
    if _in_container() and info["available"]:
        info["can_update"] = False
        info["reason"] = "container"
    if frozen and info["available"]:
        url = _release_asset_url(latest)
        if not url:
            info["can_update"] = False
            info["reason"] = "platform"
        elif not _release_asset_exists(url):
            info["can_update"] = False
            info["reason"] = "release_pending"
    return info


def _download_source_archive(version):
    """Quellcode als Zip: bevorzugt der Versions-Tag, sonst der Standard-Branch."""
    base = f"https://codeload.github.com/{UPDATE_REPO}/zip/refs/"
    error = None
    for ref in (f"tags/v{version}", f"heads/{UPDATE_BRANCH}"):
        try:
            req = urllib.request.Request(base + ref, headers={"User-Agent": "mk6-dashboard-updater"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:
            error = e
    raise RuntimeError(f"download: {error}")


def _source_files(archive: bytes, new_ver: str) -> dict:
    """Liest die Programmdateien aus dem Archiv und prueft sie, bevor etwas ersetzt wird."""
    files = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for info in z.infolist():
            name = info.filename.split("/", 1)[-1]  # ohne den Ordner "<repo>-<ref>/"
            wanted = name in UPDATE_FILES or name.startswith(UPDATE_PACKAGE + "/")
            if not wanted or info.is_dir() or ".." in name.split("/") or "__pycache__" in name:
                continue
            files[name] = z.read(info)
    for required in ("app.py", f"{UPDATE_PACKAGE}/version.py"):
        if required not in files:
            raise RuntimeError(f"{required} fehlt im Archiv")
    if _update_remote_version(files["app.py"]) != new_ver:
        raise RuntimeError("Archiv passt nicht zur angekuendigten Version")
    for name, data in files.items():
        if name.endswith(".py"):
            compile(data, name, "exec")
    return files


def _update_apply_source(files: dict) -> None:
    """Ersetzt Programmdateien. Das Paket wird vollstaendig vorbereitet und dann
    getauscht; die vorige Version bleibt als *.bak erhalten. Nutzerdaten liegen
    ausserhalb und werden nicht angefasst."""
    base = program_dir()
    package = os.path.join(base, UPDATE_PACKAGE)
    staging, backup = package + ".new", package + ".bak"
    shutil.rmtree(staging, ignore_errors=True)
    for name, data in files.items():
        if not name.startswith(UPDATE_PACKAGE + "/"):
            continue
        target = os.path.join(staging, *name.split("/")[1:])
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(data)
    shutil.rmtree(backup, ignore_errors=True)
    if os.path.isdir(package):
        os.replace(package, backup)
    os.replace(staging, package)
    for name in UPDATE_FILES:
        if name not in files:
            continue
        path = os.path.join(base, name)
        if os.path.exists(path):
            shutil.copy2(path, path + ".bak")
        with open(path + ".new", "wb") as f:
            f.write(files[name])
        os.replace(path + ".new", path)


def _replace_bundle(zpath, tmpdir, bundle):
    """Tauscht die ganze macOS-App. Die bisherige bleibt als "<name>.app.old" bis zum naechsten Start."""
    unpacked = os.path.join(tmpdir, "app")
    # ditto erhaelt Ausfuehrrechte und Verknuepfungen (zipfile nicht)
    subprocess.run(["ditto", "-x", "-k", zpath, unpacked], check=True)
    new = os.path.join(unpacked, "DruckerDashboard.app")
    if not os.path.isfile(os.path.join(new, "Contents", "MacOS", "DruckerDashboard")):
        raise RuntimeError("DruckerDashboard.app fehlt im Release-Paket.")
    old = bundle + ".old"
    shutil.rmtree(old, ignore_errors=True)
    os.rename(bundle, old)
    try:
        shutil.move(new, bundle)
    except Exception:
        shutil.rmtree(bundle, ignore_errors=True)
        os.rename(old, bundle)  # Rollback
        raise


def _update_apply_frozen(new_ver):
    """Laedt das Release-Zip und tauscht die laufende EXE/Binary aus."""
    url = _release_asset_url(new_ver)
    if not url:
        raise RuntimeError("Fuer diese Plattform gibt es kein Release-Paket.")
    if not _release_asset_exists(url):
        raise RuntimeError(
            "Das Release fuer diese Version ist noch nicht verfuegbar (GitHub Actions baut noch) - bitte spaeter erneut versuchen."
        )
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
        bundle = bundle_dir()
        if bundle:
            _replace_bundle(zpath, tmpdir, bundle)
            return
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
                os.replace(target, old)  # Umbenennen geht auch bei laufender EXE
            try:
                shutil.copy2(src_path, target)
                if not is_win:
                    os.chmod(target, 0o755)
            except Exception:
                if os.path.exists(old) and not os.path.exists(target):
                    os.replace(old, target)  # Rollback
                raise
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def update_apply():
    """Laedt, validiert und ersetzt die Dateien. Gibt (ok, meldung, neue_version)."""
    frozen = bool(getattr(sys, "frozen", False))
    if _in_container():
        return False, "Im Container bitte das Image neu bauen: git pull && docker compose up -d --build", None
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
        try:
            _update_apply_source(_source_files(_download_source_archive(new_ver), new_ver))
        except Exception as e:
            return False, str(e), None
        return True, "ok", new_ver


def _cleanup_old_binaries():
    """Entfernt nach einem EXE-Update uebrig gebliebene <name>.old-Dateien."""
    if not getattr(sys, "frozen", False):
        return
    bundle = bundle_dir()
    if bundle:
        shutil.rmtree(bundle + ".old", ignore_errors=True)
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
                    ["cmd", "/c", 'timeout /t 3 /nobreak >nul & start "" "' + exe + '"'],
                    env=env,
                    cwd=os.path.dirname(exe),
                    creationflags=0x00000008 | 0x00000200,
                    close_fds=True,
                )  # DETACHED|NEW_GROUP
                os._exit(0)
            os.execve(exe, [exe] + sys.argv[1:], env)
        else:
            if not sys.platform.startswith("win"):
                # Werkzeug legt den Listen-Socket vererbbar an - nach execv blieb er offen und blockierte den Port
                # ("Address already in use"). Alle Dateideskriptoren ab 3 vor dem Neustart schliessen.
                try:
                    sys.stdout.flush()
                    sys.stderr.flush()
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
