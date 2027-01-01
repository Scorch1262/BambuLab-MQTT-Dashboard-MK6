"""Web-Schnittstellen: farm."""

from flask import Blueprint
from flask import jsonify
from flask import request
import json
import os

from drucker_dashboard.inventory.farm import (
    FARM_LAYOUT_PATH,
    _clean_farm_object,
    _farm_hist,
    _farm_hist_lock,
    _farm_lock,
)
from drucker_dashboard.state import dash


bp = Blueprint("farm", __name__)


# Signale fuer die Raum-Objekte der DruckerFarm (Sensoren/Schalter des zweiten MQTT-Brokers + Kameras)
@bp.route("/api/farm/signals", methods=["GET"])
def api_farm_signals():
    extras = []
    for pc in dash.cfg.get("printers", []):
        for ex in pc.get("extras", []):
            if ex.get("kind") not in ("sensor", "switch"):
                continue
            item = {
                "ref": "p:%s:%s" % (pc.get("id"), ex.get("id")),
                "kind": ex.get("kind"),
                "name": ex.get("label") or "",
                "owner": pc.get("name") or "",
                "topic": ex.get("topic") or "",
                "unit": ex.get("unit") or "",
                "display": ex.get("display") or "generic",
            }
            extras.append(item)
    for ex in dash.cfg.get("standalone_extras", []):
        if ex.get("kind") not in ("sensor", "switch"):
            continue
        extras.append(
            {
                "ref": "s:%s" % ex.get("id"),
                "kind": ex.get("kind"),
                "name": ex.get("label") or "",
                "owner": "",
                "topic": ex.get("topic") or "",
                "unit": ex.get("unit") or "",
                "display": ex.get("display") or "generic",
            }
        )
    values = {}
    for tp in request.args.getlist("t")[:60]:
        v = dash.extras.get_value(tp)
        if v is not None:
            values[tp] = v
    cams = [{"ref": "c:%s" % c.get("id"), "name": c.get("name") or ""} for c in dash.get_rtsp_cameras()]
    with _farm_hist_lock:
        hist = {tp: list(_farm_hist[tp]) for tp in request.args.getlist("t")[:60] if tp in _farm_hist}
    out = {"extras": extras, "values": values, "cameras": cams, "hist": hist}
    if request.args.get("disc"):
        out["topics"] = [x["topic"] for x in dash.extras.list_topics(300)]
    return jsonify(out)


@bp.route("/api/farm/switch", methods=["POST"])
def api_farm_switch():
    data = request.get_json(force=True, silent=True) or {}
    ref = str(data.get("ref") or "")
    action = str(data.get("action") or "").strip().lower()
    if action not in ("on", "off"):
        return jsonify({"error": "action muss 'on' oder 'off' sein."}), 400
    parts = ref.split(":")
    if len(parts) == 3 and parts[0] == "p":
        ok, err = dash.send_extra_command(parts[1], parts[2], action)
    elif len(parts) == 2 and parts[0] == "s":
        ok, err = dash.send_standalone_extra_command(parts[1], action)
    else:
        return jsonify({"error": "Ungueltiger Schalter."}), 400
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True})


@bp.route("/api/farm/layout", methods=["GET"])
def api_farm_layout_get():
    with _farm_lock:
        try:
            with open(FARM_LAYOUT_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("objects"), list):
                return jsonify(data)
        except (OSError, ValueError):
            pass
    return jsonify({"objects": []})


@bp.route("/api/farm/layout", methods=["PUT"])
def api_farm_layout_put():
    data = request.get_json(force=True, silent=True) or {}
    objs_in = data.get("objects", [])
    if not isinstance(objs_in, list) or len(objs_in) > 400:
        return jsonify({"error": "objects muss eine Liste (max. 400) sein."}), 400
    objs, seen = [], set()
    for o in objs_in:
        c = _clean_farm_object(o)
        if c and c["id"] not in seen:
            seen.add(c["id"])
            objs.append(c)
    out = {"objects": objs}
    with _farm_lock:
        tmp = FARM_LAYOUT_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        os.replace(tmp, FARM_LAYOUT_PATH)
    return jsonify(out)
