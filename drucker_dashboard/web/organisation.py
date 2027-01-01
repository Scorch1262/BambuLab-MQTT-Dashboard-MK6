"""Web-Schnittstellen: organisation."""

from flask import Blueprint
from flask import Response
from flask import jsonify
from flask import request

from drucker_dashboard.cameras import build_rtsp_url_with_auth, generic_rtsp_mjpeg_generator
from drucker_dashboard.paths import _find_ffmpeg_binary
from drucker_dashboard.state import dash


bp = Blueprint("organisation", __name__)


@bp.route("/api/printers/<printer_id>/group", methods=["POST"])
def api_assign_printer_group(printer_id):
    """Weist einen Drucker einem Raum/einer Gruppe zu (oder entfernt die
    Zuordnung), Body {"group_id": "<id>"} bzw. {"group_id": null}."""
    data = request.get_json(force=True) or {}
    group_id = data.get("group_id")
    if group_id is not None and not isinstance(group_id, str):
        return jsonify({"error": "group_id muss eine Zeichenkette oder null sein."}), 400
    if not dash.assign_printer_group(printer_id, group_id):
        return jsonify({"error": "Drucker oder Raum nicht gefunden."}), 404
    return jsonify({"ok": True})


# ----------------------------------------------------------------------
# Raeume/Gruppen - siehe DashboardApp-Methoden fuer Details.
# ----------------------------------------------------------------------
@bp.route("/api/groups", methods=["GET"])
def api_list_groups():
    return jsonify(dash.get_groups())


@bp.route("/api/groups", methods=["POST"])
def api_add_group():
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name ist ein Pflichtfeld."}), 400
    return jsonify(dash.add_group(name)), 201


@bp.route("/api/groups/<group_id>", methods=["PUT"])
def api_rename_group(group_id):
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name ist ein Pflichtfeld."}), 400
    if not dash.rename_group(group_id, name):
        return jsonify({"error": "Raum nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/groups/<group_id>", methods=["DELETE"])
def api_delete_group(group_id):
    if not dash.remove_group(group_id):
        return jsonify({"error": "Raum nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/groups/reorder", methods=["POST"])
def api_reorder_groups():
    data = request.get_json(force=True) or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "order (Liste von Raum-IDs) fehlt."}), 400
    if not dash.reorder_groups(order):
        return jsonify({"error": "Reihenfolge passt nicht zu den aktuell angelegten Raeumen."}), 409
    return jsonify({"ok": True})


# ----------------------------------------------------------------------
# Frei konfigurierbare, vom Drucker unabhaengige RTSP(S)-Kameras -
# siehe DashboardApp-Methoden sowie generic_rtsp_mjpeg_generator().
# ----------------------------------------------------------------------
@bp.route("/api/rtsp-cameras", methods=["GET"])
def api_list_rtsp_cameras():
    return jsonify(dash.get_rtsp_cameras())


@bp.route("/api/rtsp-cameras", methods=["POST"])
def api_add_rtsp_camera():
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    url = (data.get("url") or "").strip()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    group_id = data.get("group_id")
    if not name or not url:
        return jsonify({"error": "Name und RTSP(S)-URL sind Pflichtfelder."}), 400
    if not (url.lower().startswith("rtsp://") or url.lower().startswith("rtsps://")):
        return jsonify({"error": "Die URL muss mit rtsp:// oder rtsps:// beginnen."}), 400
    if group_id is not None and not isinstance(group_id, str):
        return jsonify({"error": "group_id muss eine Zeichenkette oder null sein."}), 400
    if group_id is not None and not any(g["id"] == group_id for g in dash.cfg.get("groups", [])):
        return jsonify({"error": "Raum nicht gefunden."}), 404
    cam = dash.add_rtsp_camera(name, url, username=username, password=password, group_id=group_id)
    return jsonify(cam), 201


@bp.route("/api/rtsp-cameras/<camera_id>", methods=["PUT"])
def api_update_rtsp_camera(camera_id):
    data = request.get_json(force=True) or {}
    name = (data.get("name") or "").strip()
    url = (data.get("url") or "").strip()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not name or not url:
        return jsonify({"error": "Name und RTSP(S)-URL sind Pflichtfelder."}), 400
    if not (url.lower().startswith("rtsp://") or url.lower().startswith("rtsps://")):
        return jsonify({"error": "Die URL muss mit rtsp:// oder rtsps:// beginnen."}), 400
    if not dash.update_rtsp_camera(camera_id, name, url, username=username, password=password):
        return jsonify({"error": "Kamera nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/rtsp-cameras/<camera_id>", methods=["DELETE"])
def api_delete_rtsp_camera(camera_id):
    if not dash.remove_rtsp_camera(camera_id):
        return jsonify({"error": "Kamera nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/rtsp-cameras/<camera_id>/group", methods=["POST"])
def api_assign_rtsp_camera_group(camera_id):
    """Weist eine externe RTSP-Kamera einem Raum zu (oder entfernt die
    Zuordnung), Body {"group_id": "<id>"} bzw. {"group_id": null} - siehe
    api_assign_printer_group() fuer dasselbe Muster bei Druckern."""
    data = request.get_json(force=True) or {}
    group_id = data.get("group_id")
    if group_id is not None and not isinstance(group_id, str):
        return jsonify({"error": "group_id muss eine Zeichenkette oder null sein."}), 400
    if not dash.assign_rtsp_camera_group(camera_id, group_id):
        return jsonify({"error": "Kamera oder Raum nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/camera/rtsp/<camera_id>")
def rtsp_camera_stream(camera_id):
    cam = dash.get_rtsp_camera(camera_id)
    if not cam:
        return "Kamera nicht gefunden", 404
    ffmpeg_path = _find_ffmpeg_binary()
    if not ffmpeg_path:
        return (
            "FFmpeg wurde nicht gefunden (weder neben dem Programm noch "
            "ueber PATH). Externe RTSP-Kameras brauchen FFmpeg - siehe README."
        ), 500
    try:
        # Benutzername/Passwort (getrennt gespeichert, siehe
        # add_rtsp_camera()) erst hier, unmittelbar vor dem FFmpeg-Aufruf,
        # in die URL eingebaut - build_rtsp_url_with_auth() dort fuer die
        # Begruendung (Sonderzeichen im Passwort).
        url = build_rtsp_url_with_auth(cam["url"], cam.get("username", ""), cam.get("password", ""))
        gen = generic_rtsp_mjpeg_generator(url, ffmpeg_path, cam["name"])
        return Response(gen, mimetype="multipart/x-mixed-replace; boundary=frame")
    except Exception as e:
        return f"Kamera nicht erreichbar: {e}", 502
