"""Web-Schnittstellen: updates."""

from flask import Blueprint
from flask import jsonify
import threading

from drucker_dashboard.updater import _update_state, _update_worker, update_check


bp = Blueprint("updates", __name__)


@bp.route("/api/update/check", methods=["GET"])
def api_update_check():
    try:
        return jsonify(update_check())
    except Exception as e:
        return jsonify({"error": f"GitHub nicht erreichbar: {e}"}), 502


@bp.route("/api/update/apply", methods=["POST"])
def api_update_apply():
    """Startet das Update im Hintergrund (EXE-Download kann dauern);
    Fortschritt/Ergebnis per GET /api/update/status."""
    if _update_state["state"] in ("running", "restarting"):
        return jsonify({"ok": True, "state": _update_state["state"]})
    _update_state.update({"state": "running", "message": "", "version": None})
    threading.Thread(target=_update_worker, daemon=True).start()
    return jsonify({"ok": True, "state": "running"})


@bp.route("/api/update/status", methods=["GET"])
def api_update_status():
    return jsonify(dict(_update_state))
