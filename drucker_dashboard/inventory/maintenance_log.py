"""Lager und Wartung: maintenance_log."""

from datetime import datetime

from drucker_dashboard.inventory.jsonfile import (
    MAINT_KINDS,
    MAINT_LOG_PATH,
    SPARE_STOCK_PATH,
    _clean_int,
    _maint_lock,
    _read_json_file,
    _spare_lock,
    _write_json_atomic,
)
from drucker_dashboard.inventory.spare_parts import _clean_spare_stock, _load_spare_stock


# ---- Wartungsbuch ------------------------------------------------------
def _load_maint() -> dict:
    d = _read_json_file(MAINT_LOG_PATH, {"printers": {}, "entries": []})
    d.setdefault("printers", {})
    d.setdefault("entries", [])
    return d


def _maint_snapshot_printers(data, printers_cfg, removed_id=None) -> bool:
    """Merkt sich jeden jemals eingetragenen Drucker (Name/Typ/Familie), damit sein
    Wartungsbuch auch nach dem Loeschen des Druckers lesbar bleibt."""
    changed = False
    now = datetime.now().strftime("%Y-%m-%d")
    live = set()
    for p in printers_cfg:
        pid = str(p.get("id", ""))
        if not pid:
            continue
        live.add(pid)
        snap = {
            "name": str(p.get("name") or pid)[:80],
            "type": str(p.get("type") or "")[:30],
            "family": str(p.get("bambu_family") or "")[:10],
            "deleted": False,
        }
        old = data["printers"].get(pid)
        if old is None:
            snap["first_seen"] = now
            data["printers"][pid] = snap
            changed = True
        else:
            snap["first_seen"] = old.get("first_seen", now)
            if {k: old.get(k) for k in snap} != snap:
                data["printers"][pid] = snap
                changed = True
    for pid, old in data["printers"].items():
        if pid not in live and not old.get("deleted"):
            old["deleted"] = True
            old["deleted_on"] = now
            changed = True
    return changed


def maint_sync(printers_cfg):
    with _maint_lock:
        d = _load_maint()
        if _maint_snapshot_printers(d, printers_cfg):
            _write_json_atomic(MAINT_LOG_PATH, d)
        return d


def _parse_date(s):
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        return None


def _clean_maint_entry(e, cat_names) -> tuple:
    date = _parse_date(e.get("date"))
    if not date:
        return None, "Datum fehlt oder ist ungueltig (JJJJ-MM-TT)."
    title = str(e.get("title", "")).strip()[:160]
    if not title:
        return None, "Bitte eine Bezeichnung eingeben."
    hours = e.get("hours")
    if hours in ("", None):
        hours = None
    else:
        try:
            hours = float(hours)
        except (TypeError, ValueError):
            return None, "Druckstunden muessen eine Zahl sein."
        if not (0 <= hours <= 1_000_000):
            return None, "Druckstunden ausserhalb des gueltigen Bereichs."
        hours = round(hours, 1)
    kind = e.get("kind") if e.get("kind") in MAINT_KINDS else "other"
    parts = []
    for p in (e.get("parts") or [])[:50]:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id", ""))[:80]
        nm = str(p.get("name", ""))[:120] or cat_names.get(pid, "")
        if not pid or not nm:
            continue
        parts.append({"id": pid, "name": nm, "qty": _clean_int(p.get("qty"), 1, 999, 1)})
    cost = e.get("cost")
    if cost in ("", None):
        cost = None
    else:
        try:
            cost = round(float(cost), 2)
        except (TypeError, ValueError):
            return None, "Kosten muessen eine Zahl sein."
        if not (0 <= cost <= 10_000_000):
            return None, "Kosten ausserhalb des gueltigen Bereichs."
    return {
        "date": date,
        "hours": hours,
        "kind": kind,
        "title": title,
        "note": str(e.get("note", ""))[:2000],
        "parts": parts,
        "cost": cost,
    }, None


def _maint_part_totals(parts) -> dict:
    out = {}
    for p in parts or []:
        if p.get("id") and p["id"] != "free":
            out[p["id"]] = out.get(p["id"], 0) + int(p.get("qty") or 0)
    return out


def _maint_apply_stock(parts, already) -> tuple:
    """Gleicht den Bestand an die Teile eines Eintrags an. `already` = {id: bereits abgezogen}.
    Gibt (neu abgezogen {id: menge}, [Namen ohne ausreichenden Bestand]) zurueck."""
    target = _maint_part_totals(parts)
    names = {p["id"]: p["name"] for p in parts or []}
    taken, short = dict(already or {}), []
    with _spare_lock:
        st = _load_spare_stock()
        by = {i["id"]: i for i in st["items"]}
        for pid in set(target) | set(taken):
            want, have = target.get(pid, 0), taken.get(pid, 0)
            it = by.get(pid)
            if want > have:
                n = min(want - have, it["qty"]) if it else 0
                if it:
                    it["qty"] -= n
                if n < want - have:
                    short.append(names.get(pid, pid))
                have += n
            elif want < have:
                if it:
                    it["qty"] = min(9999, it["qty"] + have - want)
                have = want
            if have:
                taken[pid] = have
            else:
                taken.pop(pid, None)
        _write_json_atomic(SPARE_STOCK_PATH, _clean_spare_stock(st))
    return taken, short
