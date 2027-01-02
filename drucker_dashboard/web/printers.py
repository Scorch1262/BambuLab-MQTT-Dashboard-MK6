"""Web-Schnittstellen: printers."""

from flask import Blueprint
from flask import jsonify
from flask import request
import ipaddress

from drucker_dashboard.config import _valid_webcam_url
from drucker_dashboard.constants import (
    CREALITY_TYPES,
    FORMLABS_TYPES,
    KNOWN_TYPES,
    LAN_DEFAULT_PORTS,
    LAN_TYPES,
    PRUSA_TYPES,
)
from drucker_dashboard.printers.bambu.ftps import BAMBU_FAMILY_TO_FTPS_PROFILE
from drucker_dashboard.integrations.progress_mqtt import clean_progress_config
from drucker_dashboard.power import clean_power_config
from drucker_dashboard.state import dash


bp = Blueprint("printers", __name__)


# ----------------------------------------------------------------------
# REST-API
# ----------------------------------------------------------------------
@bp.route("/api/printers", methods=["GET"])
def api_list_printers():
    return jsonify(dash.all_status())


@bp.route("/api/printers", methods=["POST"])
def api_add_printer():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    ip = (data.get("ip") or "").strip()
    ptype = (data.get("type") or "bambu").strip().lower()

    if ptype not in KNOWN_TYPES:
        return jsonify({"error": "Unbekannter Druckertyp."}), 400
    if not name or not ip:
        return jsonify({"error": "Name und IP sind Pflichtfelder."}), 400
    try:
        ipaddress.ip_address(ip)
    except ValueError:
        return jsonify({"error": "Ungueltige IP-Adresse."}), 400
    power, power_error = clean_power_config(data.get("power"))
    if power_error:
        return jsonify({"error": power_error}), 400
    progress, progress_error = clean_progress_config(data)
    if progress_error:
        return jsonify({"error": progress_error}), 400

    if ptype in FORMLABS_TYPES:
        printer = dash.add_printer(name, ip, ptype=ptype)

    elif ptype == "octoprint":
        api_key = (data.get("api_key") or "").strip()
        if not api_key:
            return jsonify({"error": "Fuer OctoPrint ist der API-Key ein Pflichtfeld."}), 400
        try:
            port = int(data.get("port") or 80)
        except ValueError:
            return jsonify({"error": "Ungueltiger Port."}), 400
        https = bool(data.get("https"))
        webcam_url = (data.get("webcam_url") or "").strip()
        if not _valid_webcam_url(webcam_url):
            return jsonify({"error": "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen."}), 400
        printer = dash.add_printer(
            name,
            ip,
            ptype="octoprint",
            api_key=api_key,
            port=port,
            https=https,
            webcam_url=webcam_url,
            gcode_model=data.get("gcode_model"),
        )

    elif ptype in CREALITY_TYPES:
        # Moonraker erlaubt vertrauenswuerdige LAN-IPs standardmaessig ohne
        # API-Key (siehe [authorization] trusted_clients in moonraker.conf)
        # - der Key ist hier deshalb optional, anders als bei OctoPrint.
        api_key = (data.get("api_key") or "").strip()
        try:
            port = int(data.get("port") or 7125)
        except ValueError:
            return jsonify({"error": "Ungueltiger Port."}), 400
        webcam_url = (data.get("webcam_url") or "").strip()
        if not _valid_webcam_url(webcam_url):
            return jsonify({"error": "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen."}), 400
        printer = dash.add_printer(
            name,
            ip,
            ptype=ptype,
            api_key=api_key,
            port=port,
            webcam_url=webcam_url,
            gcode_model=data.get("gcode_model"),
        )

    elif ptype in PRUSA_TYPES:
        password = (data.get("password") or "").strip()
        if not password:
            return jsonify({"error": "Fuer Prusa ist das PrusaLink-Passwort ein Pflichtfeld."}), 400
        try:
            port = int(data.get("port") or 80)
        except ValueError:
            return jsonify({"error": "Ungueltiger Port."}), 400
        webcam_url = (data.get("webcam_url") or "").strip()
        if not _valid_webcam_url(webcam_url):
            return jsonify({"error": "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen."}), 400
        printer = dash.add_printer(
            name,
            ip,
            ptype=ptype,
            port=port,
            webcam_url=webcam_url,
            username=(data.get("username") or "").strip(),
            password=password,
            gcode_model=data.get("gcode_model"),
        )

    elif ptype in LAN_TYPES:
        serial = (data.get("serial") or "").strip()
        access_code = (data.get("access_code") or "").strip()
        if ptype == "flashforge" and not (serial and access_code):
            return jsonify({"error": "Fuer Flashforge sind Seriennummer und Check Code Pflichtfelder."}), 400
        try:
            port = int(data.get("port") or LAN_DEFAULT_PORTS[ptype])
        except ValueError:
            return jsonify({"error": "Ungueltiger Port."}), 400
        webcam_url = (data.get("webcam_url") or "").strip()
        if not _valid_webcam_url(webcam_url):
            return jsonify({"error": "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen."}), 400
        printer = dash.add_printer(
            name,
            ip,
            ptype=ptype,
            port=port,
            serial=serial,
            access_code=access_code,
            webcam_url=webcam_url,
        )

    elif ptype == "ultimaker":
        # Die Ultimaker-API benoetigt fuer reine Status-Abfragen (die
        # dieses Dashboard ausschliesslich macht) keinerlei Login/Key.
        try:
            port = int(data.get("port") or 80)
        except ValueError:
            return jsonify({"error": "Ungueltiger Port."}), 400
        webcam_url = (data.get("webcam_url") or "").strip()
        if not _valid_webcam_url(webcam_url):
            return jsonify({"error": "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen."}), 400
        printer = dash.add_printer(name, ip, ptype="ultimaker", port=port, webcam_url=webcam_url)

    else:
        access_code = (data.get("access_code") or "").strip()
        serial = (data.get("serial") or "").strip()
        if not access_code or not serial:
            return jsonify({"error": "Fuer Bambu Lab Drucker sind Access Code und Seriennummer Pflichtfelder."}), 400
        # WICHTIG: Druckerfamilie bestimmt, welches FTPS-
        # Verbindungsprofil beim allerersten Upload-Versuch benutzt
        # wird (siehe PrinterConnection._ftps_upload() und
        # FTPS_PROFILES) - vermeidet unnoetige Fehlversuche, wenn das
        # Druckermodell bereits bekannt ist. "x1" bleibt der Standard
        # (Ruestet auch bestehende Konfigurationen ohne dieses Feld ab -
        # siehe load_config()), da die X1-Serie zuerst zuverlaessig
        # geloest wurde und mehr Nutzer betreffen duerfte.
        # WICHTIG: "h2" (H2S/H2D/H2D Pro/H2C), "p1"
        # (P1P/P1S), "p2" (P2S) und "x2" (X2D) als weitere Familien
        # ergaenzt - gueltige Werte ergeben sich direkt aus
        # BAMBU_FAMILY_TO_FTPS_PROFILE (siehe dortiger Kommentar fuer
        # die Begruendung, warum sie vorerst alle das X1-Profil nutzen -
        # das ist jeweils eine begruendete, aber unbestaetigte Annahme).
        # Sollte sich das fuer eine Familie als falsch herausstellen,
        # ist die einzige noetige Aenderung ein neuer Eintrag in
        # BAMBU_FAMILY_TO_FTPS_PROFILE (und ggf. ein eigenes Profil in
        # FTPS_PROFILES, falls X1 nicht passt).
        bambu_family = (data.get("bambu_family") or "x1").strip().lower()
        bambu_family = {"a2l": "a2", "h3c": "h3", "p3c": "p3"}.get(bambu_family, bambu_family)
        if bambu_family not in BAMBU_FAMILY_TO_FTPS_PROFILE:
            bambu_family = "x1"
        printer = dash.add_printer(
            name, ip, ptype="bambu", access_code=access_code, serial=serial, bambu_family=bambu_family
        )

    if power:
        dash.set_power_config(printer["id"], power)
        printer = dict(printer, power=power)
    if progress.get("progress_topic"):
        dash.set_progress_config(printer["id"], progress)
        printer = dict(printer, **progress)
    return jsonify(printer), 201


@bp.route("/api/printers/<printer_id>", methods=["PUT"])
def api_update_printer(printer_id):
    """Bestehenden Drucker bearbeiten (Einstellungen)."""
    data = request.get_json(force=True) or {}
    power, power_error = clean_power_config(data.get("power"))
    if power_error:
        return jsonify({"error": power_error}), 400
    progress, progress_error = clean_progress_config(data)
    if progress_error:
        return jsonify({"error": progress_error}), 400
    ok, err, cfg = dash.update_printer(printer_id, data)
    if not ok:
        return jsonify({"error": err}), (404 if err == "Drucker nicht gefunden." else 400)
    if "power" in data:  # fehlt das Feld, bleibt der Schalter unveraendert
        dash.set_power_config(printer_id, power)
    dash.set_progress_config(printer_id, progress)  # fehlende Felder bleiben unveraendert
    return jsonify({"ok": True})


@bp.route("/api/printers/<printer_id>/config", methods=["GET"])
def api_printer_config(printer_id):
    """Felder fuers Bearbeiten-Formular (ohne Geheimnisse)."""
    d = dash.get_printer_edit_fields(printer_id)
    if d is None:
        return jsonify({"error": "Drucker nicht gefunden."}), 404
    return jsonify(d)


@bp.route("/api/printers/<printer_id>/power", methods=["POST"])
def api_printer_power(printer_id):
    """Netzschalter: {"action": "on"|"off", "confirm": bool} (confirm: trotz laufendem Druck)."""
    data = request.get_json(force=True, silent=True) or {}
    action = data.get("action")
    if action not in ("on", "off"):
        return jsonify({"error": "action muss 'on' oder 'off' sein."}), 400
    ok, code, error = dash.send_power_command(printer_id, action, confirmed=bool(data.get("confirm")))
    if not ok:
        status = {"not_configured": 404, "printing": 409}.get(code, 503)
        return jsonify({"error": error, "code": code}), status
    return jsonify({"ok": True})


@bp.route("/api/global_queue", methods=["GET"])
def api_global_queue_get():
    ok, reason = dash.global_queue_eligibility()
    return jsonify({"enabled": dash.global_queue_active(), "eligible": ok, "reason": reason})


@bp.route("/api/global_queue", methods=["POST"])
def api_global_queue_set():
    data = request.get_json(force=True) or {}
    ok, err = dash.set_global_queue(bool(data.get("enabled")))
    if not ok:
        return jsonify({"error": err}), 400
    el, reason = dash.global_queue_eligibility()
    return jsonify({"ok": True, "enabled": dash.global_queue_active(), "eligible": el, "reason": reason})


@bp.route("/api/printers/<printer_id>", methods=["DELETE"])
def api_delete_printer(printer_id):
    dash.remove_printer(printer_id)
    return jsonify({"ok": True})


@bp.route("/api/printers/reorder", methods=["POST"])
def api_reorder_printers():
    """Setzt eine vollstaendig neue Anzeige-Reihenfolge ueber ALLE Drucker
    (unabhaengig von deren Raum-Zuordnung), Body {"order": [printer_id, ...]}
    - siehe DashboardApp.reorder_printers() fuer die Validierung."""
    data = request.get_json(force=True) or {}
    order = data.get("order")
    if not isinstance(order, list) or not order:
        return jsonify({"error": "order (Liste von Drucker-IDs) fehlt."}), 400
    if not dash.reorder_printers(order):
        return jsonify({"error": "Reihenfolge passt nicht zu den aktuell angelegten Druckern."}), 409
    return jsonify({"ok": True})
