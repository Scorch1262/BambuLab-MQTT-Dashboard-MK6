"""Web-Schnittstellen: printing."""

from flask import Blueprint
from flask import jsonify
from flask import request
from werkzeug.utils import secure_filename
import os
import shutil
import tempfile

from drucker_dashboard.gcode.targets import GCODE_TYPES, _gcode_exts
from drucker_dashboard.state import dash
from drucker_dashboard.web.shared import _mismatch_response


bp = Blueprint("printing", __name__)


@bp.route("/api/printers/<printer_id>/print/prepare", methods=["POST"])
def api_print_prepare(printer_id):
    """Schritt 1: Nimmt eine per Drag & Drop hochgeladene, bereits
    gesclicte .gcode.3mf-Datei entgegen, liest die Filament-Infos aus
    und schlaegt eine AMS-Zuordnung vor - laedt aber noch NICHTS auf den
    Drucker hoch und startet noch keinen Druck. Der Nutzer bestaetigt
    oder korrigiert die Zuordnung im Browser, danach folgt /print/confirm."""
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Keine Datei erhalten."}), 400

    filename = secure_filename(f.filename)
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

    # Ziel-Drucker der Datei pruefen (409 + Alternativen); mit
    # force=1 (Nutzer bestaetigt im Popup) wird die Pruefung uebersprungen.
    if request.form.get("force") != "1":
        mismatch = dash.check_upload_target(printer_id, tmp_path)
        if mismatch:
            try:
                os.remove(tmp_path)
                os.rmdir(tmp_dir)
            except Exception:
                pass
            mismatch["error"] = "Die Datei wurde fuer einen anderen Druckertyp erzeugt."
            mismatch["filename"] = filename
            return jsonify(mismatch), 409

    # Ist der Drucker gerade beschaeftigt, wird NICHT der
    # AMS-Zuordnungsdialog geoeffnet, sondern die Datei landet in dessen
    # Warteschlange (siehe PrintQueueStore-Kommentar) - der Nutzer sendet
    # sie spaeter ueber "Druckraum leer" (POST .../queue/next).
    # Zusaetzlich auch bei OFFLINE-Drucker (reason "offline").
    reason = dash.queue_reason(printer_id)
    if reason:
        ok, err, entry = dash.enqueue_upload(printer_id, tmp_path, filename)
        if not ok:
            return jsonify({"error": err}), 400
        return jsonify({"ok": True, "mode": "queued", "queue_entry": entry, "reason": reason})

    ok, err, job_id, preview = dash.prepare_print_job(printer_id, tmp_path, filename)
    if not ok:
        try:
            os.remove(tmp_path)
            os.rmdir(tmp_dir)
        except Exception:
            pass
        return jsonify({"error": err}), 400

    return jsonify(
        {
            "ok": True,
            "job_id": job_id,
            "filename": filename,
            "filaments": preview["filaments"],
            "ams_trays": preview["ams_trays"],
            "multi_nozzle": bool(preview.get("multi_nozzle", False)),
            "total_filaments": preview.get("total_filaments", len(preview["filaments"])),
        }
    )


@bp.route("/api/printers/<printer_id>/print/confirm", methods=["POST"])
def api_print_confirm(printer_id):
    """Schritt 2: Startet FTPS-Upload + Druckstart der in /print/prepare
    zwischengespeicherten Datei mit der vom Nutzer bestaetigten bzw. im
    Browser korrigierten AMS-Zuordnung IM HINTERGRUND und antwortet
    sofort. Fortschritt wird ueber GET .../print/progress/<job_id>
    abgefragt (Polling)."""
    data = request.get_json(force=True) or {}
    job_id = data.get("job_id")
    mapping = data.get("mapping")
    # Optionales Feld "timelapse" (true/false) - vom Nutzer im
    # AMS-Zuweisungs-Dialog gewaehlt, steuert das gleichnamige Feld im
    # project_file-Befehl (siehe _request_print()). Fehlt es (aeltere
    # Frontend-Version im Browser-Cache, Reprint/FarmBot-Pfad ohne eigene
    # Checkbox), bleibt der bisherige Standard False erhalten.
    timelapse = bool(data.get("timelapse", False))
    # Optionales Feld "bed_leveling" (true/false) - vom Nutzer im
    # AMS-Zuweisungs-Dialog gewaehlt, steuert das gleichnamige Feld im
    # project_file-Befehl (siehe _request_print()). Fehlt es (aeltere
    # Frontend-Version im Browser-Cache, Reprint/FarmBot-Pfad ohne eigene
    # Checkbox), bleibt der bisherige Standard True erhalten.
    bed_leveling = bool(data.get("bed_leveling", True))
    # Optionales Feld "flow_cali" (true/false) - vom Nutzer im
    # AMS-Zuweisungs-Dialog gewaehlt, steuert das gleichnamige Feld im
    # project_file-Befehl (siehe _request_print()). Fehlt es (aeltere
    # Frontend-Version im Browser-Cache, Reprint/FarmBot-Pfad ohne eigene
    # Checkbox), bleibt der bisherige Standard True erhalten.
    flow_cali = bool(data.get("flow_cali", True))
    # Optionale Liste "used" der benutzten Filament-Positionen
    # (siehe send_print()/_request_print()); fehlt sie -> None.
    # Optionales Feld "nozzle_offset_cali" (true/false) - nur
    # relevant fuer Mehr-Duesen-Drucker; fehlt es, bleibt Standard True
    # (= Befehl unveraendert, siehe _request_print()).
    nozzle_offset_cali = bool(data.get("nozzle_offset_cali", True))
    used = data.get("used")
    if used is not None and not (isinstance(used, list) and all(isinstance(u, int) for u in used)):
        return jsonify({"error": "used muss eine Liste ganzer Zahlen sein."}), 400
    if not job_id:
        return jsonify({"error": "job_id fehlt."}), 400
    if mapping is not None and not isinstance(mapping, list):
        return jsonify({"error": "mapping muss eine Liste sein."}), 400

    ok, err = dash.start_confirm_print_job(
        job_id, mapping, timelapse, bed_leveling, flow_cali, used, nozzle_offset_cali
    )
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "job_id": job_id})


@bp.route("/api/printers/<printer_id>/print/progress/<job_id>", methods=["GET"])
def api_print_progress(printer_id, job_id):
    """Fortschritt eines per /print/confirm gestarteten Uploads.
    phase: "uploading" | "done" | "error". Wird vom Browser alle paar
    hundert Millisekunden abgefragt, um Prozent-Anzeige + Fortschritts-
    balken zu aktualisieren."""
    progress = dash.get_print_progress(job_id)
    if not progress:
        return jsonify({"error": "Kein laufender Vorgang mit dieser job_id gefunden."}), 404
    return jsonify(progress)


@bp.route("/api/printers/<printer_id>/print/cancel", methods=["POST"])
def api_print_cancel(printer_id):
    """Bricht einen vorbereiteten (aber noch nicht bestaetigten)
    Druckauftrag ab und raeumt die zwischengespeicherte Datei auf."""
    data = request.get_json(force=True) or {}
    job_id = data.get("job_id")
    if not job_id:
        return jsonify({"error": "job_id fehlt."}), 400
    dash.cancel_print_job(job_id)
    return jsonify({"ok": True})


# Bricht einen auf dem Drucker BEREITS LAUFENDEN Druck ab - zu
# unterscheiden von /print/cancel oben (das verwirft nur einen noch nicht
# bestaetigten, vorbereiteten Auftrag vor dem eigentlichen Senden). Siehe
# DashboardApp.abort_print() fuer den Dispatch nach Druckertyp.
@bp.route("/api/printers/<printer_id>/light", methods=["POST"])
def api_printer_light(printer_id):
    """Beleuchtung ein-/ausschalten (aktuell Bambu Lab)."""
    data = request.get_json(force=True) or {}
    ok, err = dash.set_printer_light(printer_id, bool(data.get("on")))
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


@bp.route("/api/printers/<printer_id>/print/abort", methods=["POST"])
def api_print_abort(printer_id):
    ok, err = dash.abort_print(printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


@bp.route("/api/printers/<printer_id>/ultimaker/pair/start", methods=["POST"])
def api_ultimaker_pair_start(printer_id):
    """Schritt 1 der Ultimaker-Kopplung: fordert beim Drucker eine neue
    id/key-Kombination an. Der Drucker zeigt danach am eigenen Display
    eine Bestaetigungs-Abfrage - das Frontend muss danach wiederholt
    /ultimaker/pair/status abfragen, bis der Nutzer dort reagiert hat."""
    ok, err = dash.start_ultimaker_pairing(printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


@bp.route("/api/printers/<printer_id>/ultimaker/pair/status", methods=["GET"])
def api_ultimaker_pair_status(printer_id):
    """Wird vom Frontend gepollt, waehrend auf die Bestaetigung am
    Drucker-Display gewartet wird. status: "pending" | "authorized" |
    "unauthorized"."""
    ok, err, status = dash.check_ultimaker_pairing(printer_id)
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"status": status})


@bp.route("/api/printers/<printer_id>/file/print", methods=["POST"])
@bp.route("/api/printers/<printer_id>/prusa/print", methods=["POST"])
@bp.route("/api/printers/<printer_id>/ultimaker/print", methods=["POST"])
def api_file_print(printer_id):
    """G-Code an Ultimaker, OctoPrint, Creality oder Prusa - sofort drucken oder einreihen.
    Fortschritt ueber GET /api/printers/<id>/print/progress/<job_id>."""
    p = dash.get_printer_cfg(printer_id)
    if not p or p.get("type") not in GCODE_TYPES:
        return jsonify({"error": "Dieser Druckertyp nimmt keine G-Code-Dateien an."}), 400
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "Keine Datei erhalten."}), 400
    filename = secure_filename(f.filename)
    exts = _gcode_exts(p["type"])
    if not filename.lower().endswith(exts):
        return jsonify({"error": "Nur fertig gesclicte %s-Dateien werden unterstuetzt." % " / ".join(exts)}), 400
    tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
    tmp_path = os.path.join(tmp_dir, filename)
    f.save(tmp_path)
    refused = _mismatch_response(printer_id, tmp_path, filename)
    if refused:
        return refused

    reason = dash.queue_reason(printer_id) or ("busy" if dash.upload_active(printer_id) else None)
    if reason:
        ok, err, entry = dash.enqueue_upload(printer_id, tmp_path, filename)
        if not ok:
            return jsonify({"error": err}), 400
        return jsonify({"ok": True, "mode": "queued", "queue_entry": entry, "reason": reason})

    ok, err, job_id = dash.send_file_print_now(printer_id, tmp_path, filename)
    if not ok:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "job_id": job_id})
