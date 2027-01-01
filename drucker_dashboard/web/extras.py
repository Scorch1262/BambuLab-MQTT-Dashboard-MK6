"""Web-Schnittstellen: extras."""

from flask import Blueprint
from flask import jsonify
from flask import request

from drucker_dashboard.state import dash


bp = Blueprint("extras", __name__)


@bp.route("/api/status", methods=["GET"])
def api_status():
    return jsonify(dash.all_status())


@bp.route("/api/printers/<printer_id>/extras/<extra_id>/command", methods=["POST"])
def api_extra_command(printer_id, extra_id):
    data = request.get_json(force=True) or {}
    action = (data.get("action") or "").strip().lower()
    if action not in ("on", "off"):
        return jsonify({"error": "action muss 'on' oder 'off' sein."}), 400
    ok, err = dash.send_extra_command(printer_id, extra_id, action)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


# Verwaltung des zweiten MQTT-Brokers und der Sensoren/Schalter
# je Drucker ueber die Web-Oberflaeche (siehe DashboardApp-Methoden
# oben) - vorher nur per manueller config.json-Bearbeitung moeglich.
@bp.route("/api/extras_mqtt", methods=["GET"])
def api_get_extras_mqtt():
    return jsonify(dash.get_extras_mqtt_settings())


@bp.route("/api/extras_mqtt", methods=["POST"])
def api_update_extras_mqtt():
    data = request.get_json(force=True) or {}
    ok, err, settings = dash.update_extras_mqtt_settings(data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(settings)


@bp.route("/api/extras_mqtt/discovered", methods=["GET"])
def api_extras_mqtt_discovered():
    return jsonify(dash.get_discovered_mqtt_topics())


@bp.route("/api/printers/<printer_id>/extras", methods=["POST"])
def api_add_extra(printer_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.add_extra(printer_id, data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(entry), 201


@bp.route("/api/printers/<printer_id>/extras/<extra_id>", methods=["PUT"])
def api_update_extra(printer_id, extra_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.update_extra(printer_id, extra_id, data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(entry)


@bp.route("/api/printers/<printer_id>/extras/<extra_id>", methods=["DELETE"])
def api_delete_extra(printer_id, extra_id):
    ok = dash.delete_extra(printer_id, extra_id)
    if not ok:
        return jsonify({"error": "Eintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


# Eigenstaendige (vom Drucker unabhaengige) MQTT-Sensoren/Schalter -
# siehe DashboardApp.add_standalone_extra() fuer den Hintergrund.
@bp.route("/api/standalone_extras", methods=["GET"])
def api_get_standalone_extras():
    return jsonify(dash.get_standalone_extras())


@bp.route("/api/standalone_extras", methods=["POST"])
def api_add_standalone_extra():
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.add_standalone_extra(data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(entry), 201


@bp.route("/api/standalone_extras/<extra_id>", methods=["PUT"])
def api_update_standalone_extra(extra_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.update_standalone_extra(extra_id, data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(entry)


@bp.route("/api/standalone_extras/<extra_id>", methods=["DELETE"])
def api_delete_standalone_extra(extra_id):
    ok = dash.delete_standalone_extra(extra_id)
    if not ok:
        return jsonify({"error": "Eintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/standalone_extras/<extra_id>/group", methods=["POST"])
def api_assign_standalone_extra_group(extra_id):
    data = request.get_json(force=True) or {}
    group_id = data.get("group_id") or None
    if not dash.assign_standalone_extra_group(extra_id, group_id):
        return jsonify({"error": "Eintrag oder Raum nicht gefunden."}), 400
    return jsonify({"ok": True})


@bp.route("/api/standalone_extras/<extra_id>/command", methods=["POST"])
def api_standalone_extra_command(extra_id):
    data = request.get_json(force=True) or {}
    action = (data.get("action") or "").strip().lower()
    if action not in ("on", "off"):
        return jsonify({"error": "action muss 'on' oder 'off' sein."}), 400
    ok, err = dash.send_standalone_extra_command(extra_id, action)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})
