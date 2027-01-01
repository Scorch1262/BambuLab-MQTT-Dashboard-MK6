"""Web-Schnittstellen: history_queue."""

from flask import Blueprint
from flask import jsonify
from flask import request
from flask import send_file
from werkzeug.utils import secure_filename
import os
import tempfile

from drucker_dashboard.gcode.targets import GCODE_TYPES, _gcode_exts
from drucker_dashboard.state import dash
from drucker_dashboard.stores.standard_parts import PARTS_KEY
from drucker_dashboard.web.shared import _mismatch_response


bp = Blueprint("history_queue", __name__)


# ----------------------------------------------------------------------
# MK6 NEUES FEATURE: Druckauftrags-Verlauf pro Drucker (siehe
# PrintHistoryStore/DashboardApp.reprint_from_history() weiter oben)
# ----------------------------------------------------------------------
@bp.route("/api/printers/<printer_id>/history", methods=["GET"])
def api_print_history(printer_id):
    """Liste der zuletzt ueber das Dashboard an diesen Drucker
    gesendeten Druckauftraege (neueste zuerst), fuer das Untermenue der
    Drucker-Kachel."""
    return jsonify(dash.with_costs(dash.history, printer_id, dash.get_print_history(printer_id), printer_id))


@bp.route("/api/printers/<printer_id>/history/<job_id>/thumbnail", methods=["GET"])
def api_print_history_thumbnail(printer_id, job_id):
    path = dash.get_print_history_thumbnail_path(printer_id, job_id)
    if not path:
        return "Kein Vorschaubild vorhanden.", 404
    return send_file(path, mimetype="image/png")


@bp.route("/api/printers/<printer_id>/history/<job_id>", methods=["DELETE"])
def api_print_history_delete(printer_id, job_id):
    """Entfernt einen einzelnen Verlaufseintrag (Datei + ggf.
    Vorschaubild + Index-Eintrag) dauerhaft aus dem Zwischenspeicher."""
    ok = dash.delete_print_history_entry(printer_id, job_id)
    if not ok:
        return jsonify({"error": "Verlaufseintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/printers/<printer_id>/history/<job_id>/reprint", methods=["POST"])
def api_print_history_reprint(printer_id, job_id):
    """Startet einen gespeicherten Druckauftrag erneut - siehe
    DashboardApp.reprint_from_history() fuer den Ablauf. Bei Bambu-
    Druckern liefert die Antwort dieselben Felder wie /print/prepare
    (job_id, filename, filaments, ams_trays, total_filaments), damit das
    Frontend denselben AMS-Zuordnungsdialog (openAmsModal()) weiter-
    verwenden kann; bei Ultimaker nur job_id (Fortschritt ueber den
    bestehenden generischen /print/progress/<job_id>-Endpunkt). MK6
    ist der Drucker gerade beschaeftigt, liefert die Antwort
    stattdessen mode "queued" + queue_entry (Auftrag wurde in die
    Warteschlange gelegt, siehe DashboardApp.reprint_from_history())."""
    ok, err, result = dash.reprint_from_history(printer_id, job_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, **result})


@bp.route("/api/printers/<printer_id>/history/<job_id>/queue", methods=["POST"])
def api_print_history_to_queue(printer_id, job_id):
    """Legt einen Verlaufseintrag in eine Warteschlange -
    standardmaessig die EIGENE des Druckers ("In Warteschlange legen"),
    optional per Body {"target_printer_id": "..."} die eines ANDEREN
    Druckers im Dashboard ("Zuweisen"). Der Verlaufseintrag selbst bleibt
    unangetastet erhalten (siehe DashboardApp.add_history_entry_to_queue())."""
    data = request.get_json(force=True) or {}
    target_printer_id = data.get("target_printer_id") or printer_id
    ok, err, entry = dash.add_history_entry_to_queue(printer_id, job_id, target_printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})


# ----------------------------------------------------------------------
# MK6 v1.2.0 NEUES FEATURE: Warteschlange pro Drucker (siehe
# PrintQueueStore/DashboardApp.start_next_queued_print() weiter oben)
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# Standardteile
# ----------------------------------------------------------------------
@bp.route("/api/standard-parts", methods=["GET"])
def api_parts_list():
    return jsonify(dash.parts_list())


@bp.route("/api/standard-parts/mark", methods=["POST"])
def api_parts_mark():
    data = request.get_json(force=True) or {}
    ok, err, entry, already = dash.parts_mark(data.get("kind"), data.get("printer_id"), data.get("job_id"))
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "part": entry, "already": already})


@bp.route("/api/standard-parts/<part_id>", methods=["DELETE"])
def api_parts_delete(part_id):
    if not dash.parts_delete(part_id):
        return jsonify({"error": "Standardteil nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/standard-parts/<part_id>/thumbnail", methods=["GET"])
def api_parts_thumbnail(part_id):
    path = dash.parts.get_thumbnail_path(PARTS_KEY, part_id)
    if not path:
        return "Kein Vorschaubild vorhanden.", 404
    return send_file(path, mimetype="image/png")


@bp.route("/api/standard-parts/<part_id>/group", methods=["POST"])
def api_parts_set_group(part_id):
    data = request.get_json(force=True) or {}
    if not dash.parts_set_group(part_id, data.get("group_id")):
        return jsonify({"error": "Teil oder Projekt nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/standard-parts/<part_id>/queue", methods=["POST"])
def api_parts_to_queue(part_id):
    data = request.get_json(force=True) or {}
    ok, err, entry = dash.parts_to_queue(part_id, data.get("target_printer_id"))
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})


@bp.route("/api/standard-parts/groups", methods=["POST"])
def api_parts_group_create():
    data = request.get_json(force=True) or {}
    ok, err, g = dash.parts_group_create(data.get("name"), data.get("part_ids") or [])
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "group": g})


@bp.route("/api/standard-parts/groups/<group_id>", methods=["PUT"])
def api_parts_group_update(group_id):
    data = request.get_json(force=True) or {}
    ok, err, g = dash.parts_group_update(group_id, data.get("name"), data.get("color"))
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "group": g})


@bp.route("/api/standard-parts/groups/<group_id>", methods=["DELETE"])
def api_parts_group_delete(group_id):
    if not dash.parts_group_delete(group_id):
        return jsonify({"error": "Projekt nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/printers/<printer_id>/queue", methods=["GET"])
def api_print_queue(printer_id):
    """Liste der wartenden Druckauftraege dieses Druckers, AELTESTER
    (=naechster) zuerst, fuer das Warteschlangen-Untermenue der Kachel."""
    return jsonify(dash.with_costs(dash.queue, dash._qk(printer_id), dash.get_print_queue(printer_id), printer_id))


@bp.route("/api/printers/<printer_id>/queue", methods=["POST"])
def api_print_queue_add(printer_id):
    """Legt eine Datei manuell in die Warteschlange - UNABHAENGIG vom
    Beschaeftigt-Status des Druckers (fuer vorausschauendes Einreihen
    mehrerer Auftraege, auch waehrend der Drucker gerade idle ist)."""
    p = dash.get_printer_cfg(printer_id)
    if not p:
        return jsonify({"error": "Drucker nicht gefunden."}), 404
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Keine Datei erhalten."}), 400

    filename = secure_filename(f.filename)
    ptype = p.get("type", "bambu")
    if ptype == "bambu":
        if not filename.lower().endswith(".gcode.3mf"):
            return jsonify(
                {
                    "error": "Nur fertig gesclicte .gcode.3mf-Dateien werden unterstuetzt "
                    "(Export aus Bambu Studio/OrcaSlicer)."
                }
            ), 400
    elif ptype in GCODE_TYPES:
        if not filename.lower().endswith(_gcode_exts(ptype)):
            return jsonify(
                {"error": "Nur fertig gesclicte %s-Dateien werden unterstuetzt." % " / ".join(_gcode_exts(ptype))}
            ), 400
    else:
        return jsonify({"error": "Eine Warteschlange wird fuer diesen Druckertyp nicht unterstuetzt."}), 400

    tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
    tmp_path = os.path.join(tmp_dir, filename)
    f.save(tmp_path)
    refused = _mismatch_response(printer_id, tmp_path, filename)
    if refused:
        return refused

    ok, err, entry = dash.enqueue_upload(printer_id, tmp_path, filename)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})


@bp.route("/api/printers/<printer_id>/queue/<job_id>/thumbnail", methods=["GET"])
def api_print_queue_thumbnail(printer_id, job_id):
    path = dash.get_print_queue_thumbnail_path(printer_id, job_id)
    if not path:
        return "Kein Vorschaubild vorhanden.", 404
    return send_file(path, mimetype="image/png")


@bp.route("/api/printers/<printer_id>/queue/<job_id>", methods=["DELETE"])
def api_print_queue_delete(printer_id, job_id):
    """Entfernt einen einzelnen Warteschlangen-Eintrag (Datei + ggf.
    Vorschaubild + Index-Eintrag) dauerhaft."""
    ok = dash.delete_print_queue_entry(printer_id, job_id)
    if not ok:
        return jsonify({"error": "Warteschlangen-Eintrag nicht gefunden."}), 404
    return jsonify({"ok": True})


@bp.route("/api/printers/<printer_id>/queue/reorder", methods=["POST"])
def api_print_queue_reorder(printer_id):
    """Setzt eine vollstaendig neue Reihenfolge, Body {"order": [job_id, ...]}
    - siehe PrintQueueStore.reorder() fuer die Validierung."""
    data = request.get_json(force=True) or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "order (Liste von job_ids) fehlt."}), 400
    ok = dash.reorder_print_queue(printer_id, order)
    if not ok:
        return jsonify(
            {
                "error": "Reihenfolge passt nicht zur aktuellen Warteschlange (evtl. zwischenzeitlich "
                "geaendert) - bitte Ansicht neu laden."
            }
        ), 409
    return jsonify({"ok": True})


@bp.route("/api/printers/<printer_id>/queue/next", methods=["POST"])
def api_print_queue_next(printer_id):
    """'Druckraum leer' - startet den aeltesten Auftrag der Warteschlange,
    siehe DashboardApp.start_next_queued_print(). Antwortformat identisch
    zu /history/<job_id>/reprint (mode "bambu"/"ultimaker")."""
    ok, err, result = dash.start_next_queued_print(printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, **result})


@bp.route("/api/printers/<printer_id>/queue/<job_id>/assign", methods=["POST"])
def api_print_queue_assign(printer_id, job_id):
    """Weist einen Warteschlangen-Eintrag einem ANDEREN Drucker im
    Dashboard zu (verschiebt ihn in dessen Warteschlange), Body
    {"target_printer_id": "..."}."""
    data = request.get_json(force=True) or {}
    target_printer_id = data.get("target_printer_id")
    if not target_printer_id:
        return jsonify({"error": "target_printer_id fehlt."}), 400
    ok, err, entry = dash.move_queue_entry(printer_id, job_id, target_printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "queue_entry": entry})
