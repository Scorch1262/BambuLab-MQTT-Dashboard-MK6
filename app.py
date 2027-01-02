#!/usr/bin/env python3
"""Startdatei des Drucker-Dashboards: ``python app.py``.

Der Programmcode liegt im Paket ``drucker_dashboard``.
"""

import os
import re
import sys

APP_VERSION = "4.11.1"  # auch in drucker_dashboard/version.py

PACKAGE = "drucker_dashboard"
REPO = "Scorch1262/BambuLab-MQTT-Dashboard-MK6"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _package_version():
    try:
        with open(os.path.join(BASE_DIR, PACKAGE, "version.py"), encoding="utf-8") as f:
            match = re.search(r'APP_VERSION = "([\d.]+)"', f.read())
        return tuple(int(x) for x in match.group(1).split("."))
    except (OSError, AttributeError):
        return None


def _fetch_package():
    import io
    import shutil
    import urllib.request
    import zipfile

    archive, error = None, None
    for ref in (f"tags/v{APP_VERSION}", "heads/main"):
        try:
            url = f"https://codeload.github.com/{REPO}/zip/refs/{ref}"
            with urllib.request.urlopen(url, timeout=60) as response:
                archive = response.read()
            break
        except OSError as exc:
            error = exc
    if archive is None:
        raise RuntimeError(f"Download fehlgeschlagen: {error}")
    staging = os.path.join(BASE_DIR, PACKAGE + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        for info in z.infolist():
            parts = info.filename.split("/")[1:]
            if info.is_dir() or not parts or parts[0] != PACKAGE or ".." in parts:
                continue
            target = os.path.join(staging, *parts[1:])
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(z.read(info))
    if not os.path.isfile(os.path.join(staging, "version.py")):
        raise RuntimeError(f"Archiv enthaelt kein Paket {PACKAGE}")
    shutil.rmtree(os.path.join(BASE_DIR, PACKAGE), ignore_errors=True)
    os.replace(staging, os.path.join(BASE_DIR, PACKAGE))


def _ensure_package():
    """Die Update-Funktion bis v3.x laedt nur app.py - dann wird das Paket hier nachgeladen.
    Gelingt das nicht, wird die vorige Version (app.py.bak) wiederhergestellt."""
    if getattr(sys, "frozen", False):
        return
    found = _package_version()
    if found is not None and found >= tuple(int(x) for x in APP_VERSION.split(".")):
        return
    print(f"Lade Programmpaket fuer v{APP_VERSION} ...")
    try:
        _fetch_package()
    except Exception as exc:
        previous = os.path.join(BASE_DIR, "app.py.bak")
        print(f"FEHLER: {exc}")
        if found is None and os.path.isfile(previous):
            print("Stelle die vorige Version wieder her.")
            os.replace(previous, os.path.join(BASE_DIR, "app.py"))
            os.execv(sys.executable, [sys.executable, os.path.join(BASE_DIR, "app.py"), *sys.argv[1:]])
        sys.exit(1)


def main(argv):
    _ensure_package()
    command = argv[0] if argv else ""
    if command == "--ftps-upload-worker":  # Upload in eigenem Prozess (siehe printers/bambu)
        from drucker_dashboard import console  # noqa: F401  (zeilenweise Ausgabe)
        from drucker_dashboard.printers.bambu.ftps import _run_ftps_upload_worker

        _run_ftps_upload_worker(argv[1:])
    elif command == "--version":
        print(APP_VERSION)
    else:
        from drucker_dashboard.macos import relaunch_in_terminal

        if relaunch_in_terminal(argv):
            return
        from drucker_dashboard.server import run

        run()


if __name__ == "__main__":
    main(sys.argv[1:])
