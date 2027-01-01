"""Web-Schnittstellen: maintenance."""

from datetime import datetime
from flask import Blueprint
from flask import jsonify
from flask import request
import uuid

from drucker_dashboard.inventory.jsonfile import (
    MAINT_KINDS,
    MAINT_LOG_PATH,
    _maint_lock,
    _spare_lock,
    _write_json_atomic,
)
from drucker_dashboard.inventory.maintenance_log import (
    _clean_maint_entry,
    _load_maint,
    _maint_apply_stock,
    _maint_snapshot_printers,
    _parse_date,
    maint_sync,
)
from drucker_dashboard.inventory.maintenance_state import (
    MAINT_PROFILES,
    MAINT_STATE_PATH,
    _maint_number,
    _maint_state_for,
    _maintstate_lock,
    _ms_data,
    _ms_printer,
)
from drucker_dashboard.inventory.spare_catalog import SPARE_PARTS_DB
from drucker_dashboard.inventory.spare_parts import _load_spare_stock
from drucker_dashboard.state import dash


bp = Blueprint("maintenance", __name__)


@bp.route("/api/maintenance", methods=["GET"])
def api_maint_get():
    """Alle Wartungsbuecher: Drucker (auch geloeschte) + Eintraege (neueste zuerst)."""
    d = maint_sync(dash.cfg["printers"])
    return jsonify({"printers": d["printers"], "entries": d["entries"], "kinds": MAINT_KINDS})


@bp.route("/api/maintenance/<printer_id>", methods=["POST"])
def api_maint_add(printer_id):
    e = request.get_json(force=True, silent=True) or {}
    names = {p["id"]: p["name"] for p in SPARE_PARTS_DB}
    with _spare_lock:
        for c in _load_spare_stock()["custom"]:
            names[c["id"]] = c["name"]
    clean, err = _clean_maint_entry(e, names)
    if err:
        return jsonify({"error": err}), 400
    with _maint_lock:
        d = _load_maint()
        _maint_snapshot_printers(d, dash.cfg["printers"])
        if printer_id not in d["printers"]:
            return jsonify({"error": "Unbekannter Drucker."}), 404
        clean["id"] = uuid.uuid4().hex[:12]
        clean["printer_id"] = printer_id
        clean["created"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        d["entries"].append(clean)
        _write_json_atomic(MAINT_LOG_PATH, d)
    short = []
    if e.get("deduct"):
        taken, short = _maint_apply_stock(clean["parts"], {})
        with _maint_lock:
            d = _load_maint()
            for x in d["entries"]:
                if x.get("id") == clean["id"]:
                    x["deducted"] = taken
                    clean["deducted"] = taken
            _write_json_atomic(MAINT_LOG_PATH, d)
    return jsonify({"ok": True, "entry": clean, "short": short})


@bp.route("/api/maintenance/<printer_id>/<entry_id>", methods=["PUT"])
def api_maint_edit(printer_id, entry_id):
    e = request.get_json(force=True, silent=True) or {}
    clean, err = _clean_maint_entry(e, {p["id"]: p["name"] for p in SPARE_PARTS_DB})
    if err:
        return jsonify({"error": err}), 400
    with _maint_lock:
        d = _load_maint()
        for i, old in enumerate(d["entries"]):
            if old.get("id") == entry_id and old.get("printer_id") == printer_id:
                clean.update({"id": entry_id, "printer_id": printer_id, "created": old.get("created", "")})
                short = []
                if e.get("deduct"):
                    clean["deducted"], short = _maint_apply_stock(clean["parts"], old.get("deducted"))
                elif old.get("deducted"):
                    clean["deducted"] = old["deducted"]
                d["entries"][i] = clean
                _write_json_atomic(MAINT_LOG_PATH, d)
                return jsonify({"ok": True, "entry": clean, "short": short})
    return jsonify({"error": "Eintrag nicht gefunden."}), 404


@bp.route("/api/maintenance/<printer_id>/<entry_id>", methods=["DELETE"])
def api_maint_delete(printer_id, entry_id):
    with _maint_lock:
        d = _load_maint()
        n = len(d["entries"])
        d["entries"] = [x for x in d["entries"] if not (x.get("id") == entry_id and x.get("printer_id") == printer_id)]
        if len(d["entries"]) == n:
            return jsonify({"error": "Eintrag nicht gefunden."}), 404
        _write_json_atomic(MAINT_LOG_PATH, d)
    return jsonify({"ok": True})


@bp.route("/api/maintstate", methods=["GET"])
def api_maintstate():
    with _maintstate_lock:
        out = [_maint_state_for(p) for p in dash.cfg["printers"]]
        _write_json_atomic(MAINT_STATE_PATH, _ms_data())
    return jsonify({"printers": out, "profiles": [{"id": k, "label": v["label"]} for k, v in MAINT_PROFILES.items()]})


@bp.route("/api/maintstate/<printer_id>", methods=["PUT"])
def api_maintstate_put(printer_id):
    """Profil waehlen oder den am Drucker abgelesenen Stundenstand eintragen."""
    if not dash.get_printer_cfg(printer_id):
        return jsonify({"error": "Drucker nicht gefunden."}), 404
    data = request.get_json(force=True, silent=True) or {}
    with _maintstate_lock:
        r = _ms_printer(printer_id)
        if "profile" in data:
            if data["profile"] not in MAINT_PROFILES and data["profile"] != "auto":
                return jsonify({"error": "Unbekanntes Profil."}), 400
            r["profile"] = data["profile"]
        if "hours" in data:
            h = _maint_number(data["hours"], 0, 200000)
            if h is None:
                return jsonify({"error": "Ungueltige Stundenzahl."}), 400
            r["base_h"], r["base_at_s"] = h, r["counted_s"]
        _write_json_atomic(MAINT_STATE_PATH, _ms_data())
    return jsonify({"ok": True})


@bp.route("/api/maintstate/<printer_id>/task", methods=["POST"])
def api_maintstate_task(printer_id):
    """action: done (date, log, title) | interval (value) | add (name, value) | delete (key)."""
    p = dash.get_printer_cfg(printer_id)
    if not p:
        return jsonify({"error": "Drucker nicht gefunden."}), 404
    data = request.get_json(force=True, silent=True) or {}
    action, key = data.get("action"), str(data.get("key") or "")
    log_entry = None
    with _maintstate_lock:
        r = _ms_printer(printer_id)
        known = {t_["key"] for t_ in _maint_state_for(p)["tasks"]}
        if action == "add":
            name = str(data.get("name") or "").strip()[:80]
            value = _maint_number(data.get("value"), 1, 100000)
            if not name or value is None or len(r["custom"]) >= 30:
                return jsonify({"error": "Name und Intervall in Druckstunden (mind. 1) angeben."}), 400
            r["custom"].append({"id": "c_" + uuid.uuid4().hex[:8], "name": name, "unit": "h", "interval": value})
        elif key not in known:
            return jsonify({"error": "Aufgabe nicht gefunden."}), 404
        elif action == "done":
            day = _parse_date(data.get("date")) or datetime.now().strftime("%Y-%m-%d")
            if day > datetime.now().strftime("%Y-%m-%d"):
                return jsonify({"error": "Das Datum liegt in der Zukunft."}), 400
            # bei rueckdatiertem Eintrag die seither gezaehlten Stunden beruecksichtigen
            since = sum(v for k, v in r["days"].items() if k > day)
            conn = dash.connections.get(printer_id)
            tot = conn.status.get("total_print_s") if conn else None
            old = r["tasks"][key]
            r["tasks"][key] = {
                "date": day,
                "c_at": r["counted_s"] - since,
                "p_at": None if tot is None else max(0.0, tot - since),
                "assumed": False,
            }
            if old.get("interval"):
                r["tasks"][key]["interval"] = old["interval"]
            if data.get("log"):
                state = _maint_state_for(p)
                task = next(t_ for t_ in state["tasks"] if t_["key"] == key)
                hours = (
                    state["hours"]
                    if state["hours_source"] != "counted" and day == datetime.now().strftime("%Y-%m-%d")
                    else None
                )
                log_entry, err = _clean_maint_entry(
                    {
                        "date": day,
                        "kind": "maintenance",
                        "hours": None if hours is None else round(hours),
                        "title": str(data.get("title") or "").strip() or task["name"] or key,
                    },
                    {},
                )
                if err:
                    return jsonify({"error": err}), 400
        elif action == "interval":
            if data.get("value") in (None, ""):
                r["tasks"][key].pop("interval", None)
            else:
                value = _maint_number(data.get("value"), 1, 100000)
                if value is None:
                    return jsonify({"error": "Ungueltiges Intervall."}), 400
                r["tasks"][key]["interval"] = value
        elif action == "delete" and key.startswith("c_"):
            r["custom"] = [c for c in r["custom"] if c["id"] != key]
            r["tasks"].pop(key, None)
        else:
            return jsonify({"error": "Unbekannte Aktion."}), 400
        _write_json_atomic(MAINT_STATE_PATH, _ms_data())
    if log_entry:
        with _maint_lock:
            d = _load_maint()
            _maint_snapshot_printers(d, dash.cfg["printers"])
            log_entry.update(
                id=uuid.uuid4().hex[:12], printer_id=printer_id, created=datetime.now().strftime("%Y-%m-%d %H:%M")
            )
            d["entries"].append(log_entry)
            _write_json_atomic(MAINT_LOG_PATH, d)
    return jsonify({"ok": True, "logged": bool(log_entry)})
