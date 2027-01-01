"""Web-Schnittstellen: system."""

from drucker_dashboard.version import APP_VERSION
from flask import Blueprint
from flask import jsonify
from flask import request
import threading
import uuid

from drucker_dashboard.console import LOG_BUFFER
from drucker_dashboard.updater import _restart_process


bp = Blueprint("system", __name__)


@bp.route("/api/log", methods=["GET"])
def api_log():
    """Log-Zeilen seit Laufnummer ?since=<n> (Standard 0)."""
    try:
        since = int(request.args.get("since", "0"))
    except ValueError:
        since = 0
    lines, last = LOG_BUFFER.since(since)
    return jsonify({"lines": lines, "last": last})


@bp.route("/api/log/clear", methods=["POST"])
def api_log_clear():
    LOG_BUFFER.clear()
    return jsonify({"ok": True})


BOOT_ID = uuid.uuid4().hex[:12]  # Aendert sich bei jedem Prozessstart (Erkennung eines Neustarts im Browser)


@bp.route("/api/version", methods=["GET"])
def api_version():
    return jsonify({"version": APP_VERSION, "boot": BOOT_ID})


@bp.route("/api/restart", methods=["POST"])
def api_restart():
    """Dienst neu starten (Button in den Einstellungen) - gleicher Mechanismus wie nach einem Update."""
    print("Neustart ueber die Einstellungen angefordert.")
    threading.Thread(target=_restart_process, daemon=True).start()
    return jsonify({"ok": True})
