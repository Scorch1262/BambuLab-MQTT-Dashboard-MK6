"""Web-Schnittstellen: farmbot."""

from flask import Blueprint
from flask import jsonify
from flask import request
from flask import send_file
from werkzeug.utils import secure_filename
import os
import tempfile

from drucker_dashboard.state import dash


bp = Blueprint("farmbot", __name__)


# ----------------------------------------------------------------------
# v2.6.0 NEUES FEATURE: FarmBot - eigenstaendige, drucker-unabhaengige
# Warteschlange mit automatischer Terminierung und Zuweisung an einen
# freien Drucker der gewaehlten Hersteller-/Familienauswahl. Siehe
# DashboardApp-Abschnitt "FarmBot" (nahe pick_farmbot_job()) fuer die
# vollstaendige Beschreibung des Ablaufs.
# ----------------------------------------------------------------------
@bp.route("/api/farmbots", methods=["GET"])
def api_list_farmbots():
    return jsonify(dash.get_farmbots_status())


@bp.route("/api/farmbots", methods=["POST"])
def api_add_farmbot():
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.add_farmbot(data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "farmbot": entry})


@bp.route("/api/farmbots/<farmbot_id>", methods=["PUT"])
def api_update_farmbot(farmbot_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.update_farmbot(farmbot_id, data)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "farmbot": entry})


@bp.route("/api/farmbots/<farmbot_id>", methods=["DELETE"])
def api_delete_farmbot(farmbot_id):
    ok = dash.delete_farmbot(farmbot_id)
    if not ok:
        return jsonify({"error": "FarmBot nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/farmbots/<farmbot_id>/jobs", methods=["GET"])
def api_farmbot_jobs(farmbot_id):
    """Liste der wartenden Druckauftraege dieses FarmBot, AELTESTER
    (=naechster) zuerst - fuer die Warteschlangen-Ansicht im FarmBot-
    Feld des Dashboards."""
    return jsonify(dash.get_farmbot_jobs(farmbot_id))


@bp.route("/api/farmbots/<farmbot_id>/jobs", methods=["POST"])
def api_farmbot_jobs_add(farmbot_id):
    """Nimmt eine per Drag & Drop in das FarmBot-Feld gelegte Datei
    entgegen - welche Dateiendung erlaubt ist, richtet sich nach der
    Hersteller-Auswahl dieses FarmBot (Bambu: .gcode.3mf, Ultimaker:
    .gcode), genau wie bei der Warteschlange eines einzelnen Druckers
    (siehe api_print_queue_add()). Die Reihenfolge wird danach
    automatisch neu berechnet (siehe DashboardApp._reorder_farmbot_queue())."""
    fb = dash.get_farmbot_cfg(farmbot_id)
    if not fb:
        return jsonify({"error": "FarmBot nicht gefunden."}), 404
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Keine Datei erhalten."}), 400

    filename = secure_filename(f.filename)
    if fb["manufacturer"] == "ultimaker":
        if not filename.lower().endswith(".gcode"):
            return jsonify({"error": "Nur fertig gesclicte .gcode-Dateien werden unterstuetzt (Export aus Cura)."}), 400
    else:
        if not filename.lower().endswith(".gcode.3mf"):
            return jsonify(
                {
                    "error": "Nur fertig gesclicte .gcode.3mf-Dateien werden unterstuetzt "
                    "(Export aus Bambu Studio/OrcaSlicer)."
                }
            ), 400

    tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
    tmp_path = os.path.join(tmp_dir, filename)
    f.save(tmp_path)

    ok, err, entry = dash.add_farmbot_job(farmbot_id, tmp_path, filename)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})


@bp.route("/api/farmbots/<farmbot_id>/jobs/<job_id>/thumbnail", methods=["GET"])
def api_farmbot_job_thumbnail(farmbot_id, job_id):
    path = dash.get_farmbot_job_thumbnail_path(farmbot_id, job_id)
    if not path:
        return "Kein Vorschaubild vorhanden.", 404
    return send_file(path, mimetype="image/png")


@bp.route("/api/farmbots/<farmbot_id>/jobs/<job_id>", methods=["DELETE"])
def api_farmbot_job_delete(farmbot_id, job_id):
    ok = dash.delete_farmbot_job(farmbot_id, job_id)
    if not ok:
        return jsonify({"error": "Warteschlangen-Eintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/farmbots/<farmbot_id>/jobs/reorder", methods=["POST"])
def api_farmbot_jobs_reorder(farmbot_id):
    """Setzt eine vollstaendig neue, haendisch vom Nutzer
    gewaehlte Reihenfolge, Body {"order": [job_id, ...]} - siehe
    PrintQueueStore.reorder() fuer die Validierung. Diese manuelle
    Reihenfolge bleibt bestehen, bis der naechste Auftrag hinzugefuegt
    wird - DANACH wird automatisch wieder neu sortiert (siehe
    DashboardApp.add_farmbot_job()/_reorder_farmbot_queue())."""
    data = request.get_json(force=True) or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "order (Liste von job_ids) fehlt."}), 400
    ok = dash.reorder_farmbot_queue(farmbot_id, order)
    if not ok:
        return jsonify(
            {
                "error": "Reihenfolge passt nicht zur aktuellen Warteschlange (evtl. zwischenzeitlich "
                "geaendert) - bitte Ansicht neu laden."
            }
        ), 409
    return jsonify({"ok": True})


@bp.route("/api/farmbots/<farmbot_id>/pick", methods=["POST"])
def api_farmbot_pick(farmbot_id):
    """Ermittelt OHNE Seiteneffekt den naechsten Auftrag + einen dazu
    passenden, gerade freien Zieldrucker (siehe DashboardApp.
    pick_farmbot_job()) - fuer den 'Naechsten Druck starten'-Knopf.
    Body optional {"exclude_printer_ids": [...]}, genutzt, wenn der
    Nutzer im Kamera-Dialog 'anderer Drucker' waehlt."""
    data = request.get_json(force=True) or {}
    exclude = data.get("exclude_printer_ids") or []
    ok, err, result = dash.pick_farmbot_job(farmbot_id, exclude_printer_ids=exclude)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, **result})


@bp.route("/api/farmbots/<farmbot_id>/assign", methods=["POST"])
def api_farmbot_assign(farmbot_id):
    """Fuehrt das Ergebnis von /pick tatsaechlich aus (siehe DashboardApp.
    assign_farmbot_job()), Body {"job_id": "...", "printer_id": "..."}.
    Bei Bambu-Druckern liefert die Antwort dieselben Felder wie
    /print/prepare (job_id, filename, filaments, ams_trays,
    total_filaments) - das Frontend oeffnet darauf denselben bestehenden
    AMS-Zuordnungsdialog und bestaetigt ueber den bestehenden Endpunkt
    POST /api/printers/<printer_id>/print/confirm; bei Ultimaker wurde der
    Druck bereits gestartet, Fortschritt ueber den bestehenden Endpunkt
    GET /api/printers/<printer_id>/print/progress/<job_id>."""
    data = request.get_json(force=True) or {}
    job_id = data.get("job_id")
    printer_id = data.get("printer_id")
    if not job_id or not printer_id:
        return jsonify({"error": "job_id und printer_id sind Pflichtfelder."}), 400
    ok, err, result = dash.assign_farmbot_job(farmbot_id, job_id, printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "printer_id": printer_id, **result})
