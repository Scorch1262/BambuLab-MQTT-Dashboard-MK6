"""Besonderheiten der macOS-App (``DruckerDashboard.app``)."""

import os
import subprocess
import sys


def bundle_dir():
    """Pfad der ``.app``, wenn das Programm darin laeuft, sonst None."""
    if not getattr(sys, "frozen", False):
        return None
    macos = os.path.dirname(os.path.abspath(sys.executable))
    contents = os.path.dirname(macos)
    app = os.path.dirname(contents)
    if os.path.basename(macos) == "MacOS" and os.path.basename(contents) == "Contents" and app.endswith(".app"):
        return app
    return None


def relaunch_in_terminal(argv) -> bool:
    """Ein Doppelklick auf die App hat kein Fenster. Dann dasselbe Programm im Terminal starten, damit die Meldungen
    sichtbar sind und sich das Dashboard durch Schliessen des Fensters beenden laesst. True: dieser Prozess ist fertig.
    """
    # "-psn_..." haengen aeltere macOS-Versionen beim Start aus dem Finder an
    if any(not arg.startswith("-psn_") for arg in argv) or not bundle_dir():
        return False
    if sys.stdin is not None and sys.stdin.isatty():
        return False
    return subprocess.run(["open", "-a", "Terminal", os.path.abspath(sys.executable)]).returncode == 0
