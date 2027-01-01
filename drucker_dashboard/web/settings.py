"""Web-Schnittstellen: settings."""

import os
import shutil
import tempfile
import threading

from flask import Blueprint
from flask import Response
from flask import jsonify
from flask import request

from drucker_dashboard.backup import backup_filename, backup_summary, storage_reachable, stream_backup
from drucker_dashboard.paths import files_root
from drucker_dashboard.restore import RestoreError, prepare_restore
from drucker_dashboard.state import dash
from drucker_dashboard.updater import _restart_process


bp = Blueprint("settings", __name__)


# ----------------------------------------------------------------------
# Einstellungen (aktuell: maximale Anzahl Verlaufseintraege) -
# siehe DashboardApp.get_settings()/update_history_max_jobs().
# ----------------------------------------------------------------------
@bp.route("/api/settings", methods=["GET"])
def api_get_settings():
    return jsonify(dash.get_settings())


@bp.route("/api/settings", methods=["PUT"])
def api_update_settings():
    data = request.get_json(force=True) or {}
    if "history_max_jobs" in data:
        raw_value = data["history_max_jobs"]
        # Das Frontend sendet entweder eine ganze Zahl oder null
        # ("unbegrenzt") - siehe saveHistorySettings() im <script>-Block.
        # Strings (z. B. "unendlich") bleiben fuer die manuelle
        # config.json-Bearbeitung weiterhin gueltig (siehe
        # _resolve_history_max_jobs()).
        if raw_value is not None and not isinstance(raw_value, (int, str)):
            return jsonify({"error": "history_max_jobs muss eine Zahl, null oder 'unendlich' sein."}), 400
        if isinstance(raw_value, bool):
            return jsonify({"error": "history_max_jobs muss eine Zahl, null oder 'unendlich' sein."}), 400
        dash.update_history_max_jobs(raw_value)
    if "design" in data:
        ok, err = dash.update_design(data["design"])
        if not ok:
            return jsonify({"error": err}), 400
    if "language" in data:
        ok, err = dash.update_language(data["language"])
        if not ok:
            return jsonify({"error": err}), 400
    return jsonify(dash.get_settings())


# PreFormServer vom Dashboard aus verwalten
@bp.route("/api/preformserver", methods=["GET"])
def api_preform_info():
    return jsonify(dash.preform.info())


@bp.route("/api/preformserver", methods=["PUT"])
def api_preform_save():
    data = request.get_json(force=True) or {}
    dash.update_preform_autostart(data.get("enabled"), data.get("exe", ""))
    return jsonify(dash.preform.info())


@bp.route("/api/preformserver/start", methods=["POST"])
def api_preform_start():
    dash.preform.start()
    return jsonify(dash.preform.info())


@bp.route("/api/preformserver/stop", methods=["POST"])
def api_preform_stop():
    dash.preform.stop()
    return jsonify(dash.preform.info())


# Formlabs-Cloud (Web API) - Zugangsdaten speichern / testen
@bp.route("/api/formlabs-cloud", methods=["PUT"])
def api_formlabs_cloud_save():
    data = request.get_json(force=True) or {}
    dash.update_formlabs_cloud(data.get("client_id", ""), data.get("client_secret", ""))
    return jsonify(dash.get_settings()["formlabs_cloud"])


@bp.route("/api/formlabs-cloud/test", methods=["POST"])
def api_formlabs_cloud_test():
    ok, err, printers = dash.test_formlabs_cloud()
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"printers": printers})


# Speicherort der Druckdateien (Einstellungen)
@bp.route("/api/storage", methods=["GET"])
def api_storage():
    return jsonify(dash.storage_info())


@bp.route("/api/storage/browse", methods=["GET"])
def api_storage_browse():
    res, err = dash.storage_browse(request.args.get("path", ""))
    if err:
        return jsonify({"error": err}), 400
    return jsonify(res)


@bp.route("/api/storage/mkdir", methods=["POST"])
def api_storage_mkdir():
    data = request.get_json(force=True) or {}
    full, err = dash.storage_mkdir(data.get("parent", ""), data.get("name", ""))
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"path": full})


@bp.route("/api/storage/apply", methods=["POST"])
def api_storage_apply():
    data = request.get_json(force=True) or {}
    ok, err = dash.storage_apply(data.get("path", ""), bool(data.get("move")))
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(dash.storage_info())


# Herunterladen der gesamten Konfiguration und aller Daten
def _backup_blocked():
    """Grund, warum gerade keine vollstaendige Sicherung moeglich ist (oder None)."""
    if not storage_reachable(dash.cfg.get("storage_dir", "")):
        return "storage"
    if dash.storage_info()["status"].get("state") == "running":
        return "moving"
    return None


@bp.route("/api/backup", methods=["GET"])
def api_backup_info():
    reason = _backup_blocked()
    return jsonify({"ok": False, "reason": reason} if reason else dict(backup_summary(), ok=True))


@bp.route("/api/backup/download", methods=["GET"])
def api_backup_download():
    reason = _backup_blocked()
    if reason:
        return jsonify({"error": reason}), 409
    headers = {
        "Content-Disposition": f'attachment; filename="{backup_filename()}"',
        "Cache-Control": "no-store",
    }
    return Response(stream_backup(), mimetype="application/zip", headers=headers)


_restore_lock = threading.Lock()


@bp.route("/api/backup/restore", methods=["POST"])
def api_backup_restore():
    """Nimmt die Zip-Datei als Anfrageinhalt entgegen und startet danach neu."""
    reason = _backup_blocked()
    if reason or not _restore_lock.acquire(blocking=False):
        return jsonify({"error": reason or "busy"}), 409
    upload = None
    try:
        root = files_root()
        # nicht nach /tmp: auf dem Router liegt das im Arbeitsspeicher
        if (request.content_length or 0) > shutil.disk_usage(root).free:
            return jsonify({"error": "no_space"}), 400
        handle, upload = tempfile.mkstemp(suffix=".zip.part", dir=root)
        with os.fdopen(handle, "wb") as f:
            shutil.copyfileobj(request.stream, f, 256 * 1024)
        files = prepare_restore(upload, dash.cfg, root)
    except RestoreError as e:
        return jsonify({"error": e.code}), 400
    except OSError as e:
        print(f"[MK6] Sicherung konnte nicht eingespielt werden: {e}")
        return jsonify({"error": "failed"}), 500
    finally:
        if upload and os.path.exists(upload):
            os.remove(upload)
        _restore_lock.release()
    print("Sicherung hochgeladen - Neustart zum Einspielen.")
    threading.Thread(target=_restart_process, daemon=True).start()
    return jsonify({"ok": True, "files": files})
