"""Lager und Wartung: spare_parts."""

import os
import re

from drucker_dashboard.inventory.jsonfile import (
    SPARE_STOCK_PATH,
    _clean_int,
    _clean_price,
    _read_json_file,
    _write_json_atomic,
)
from drucker_dashboard.inventory.spare_catalog import SPARE_PARTS_IDS, SPARE_PART_CATS, SPARE_PART_FAMS, _SPARE_LEGACY
from drucker_dashboard.paths import base_dir


# alte Familien-Schluessel (v3.1/3.2) -> Modelle
_SPARE_OLD_FAM = {
    "x1": ["x1c", "x1e"],
    "p1": ["p1p", "p1s"],
    "a1": ["a1m", "a1"],
    "h2": ["h2d", "h2s", "h2c"],
    "p2": ["p2s"],
    "x2": ["x2d"],
    "a2": ["a2l"],
    "h3": ["h3c"],
    "p3": ["p3c"],
    "ams": ["ams", "amslite", "ams2pro", "amsht"],
}


def _migrate_spare_legacy(d: dict) -> bool:
    """Alte allgemeine Katalog-IDs (vor v3.3.0) -> eigene Teile "(alt)", Bestand/Preis/Notiz bleiben erhalten."""
    changed = False
    have = {c.get("id") for c in d.get("custom", []) if isinstance(c, dict)}
    for it in d.get("items", []):
        if not isinstance(it, dict):
            continue
        pid = str(it.get("id", ""))
        if pid in _SPARE_LEGACY and pid not in SPARE_PARTS_IDS:
            nm, cat, icon = _SPARE_LEGACY[pid]
            nid = ("custom-alt-" + pid)[:60]
            if nid not in have:
                d.setdefault("custom", []).append(
                    {
                        "id": nid,
                        "cat": cat,
                        "name": nm + " (alt)",
                        "fams": [],
                        "icon": icon,
                        "sku": "",
                        "custom": True,
                        "legacy": True,
                    }
                )
                have.add(nid)
            it["id"] = nid
            changed = True
    return changed


def _load_spare_stock() -> dict:
    d = _read_json_file(SPARE_STOCK_PATH, {"items": [], "custom": []})
    d.setdefault("items", [])
    d.setdefault("custom", [])
    changed = _migrate_spare_legacy(d)
    clean = _clean_spare_stock(d)  # ergaenzt u. a. "listed" bei Bestaenden aus v3.1.x
    if changed or clean != d:
        try:
            _write_json_atomic(SPARE_STOCK_PATH, clean)
        except OSError:
            pass
    return clean


def _clean_spare_stock(data) -> dict:
    items, seen = [], set()
    customs, cids = [], set()
    for c in (data.get("custom") or [])[:300]:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id", ""))[:60]
        name = str(c.get("name", "")).strip()[:120]
        if not cid.startswith("custom-") or not name or cid in cids:
            continue
        cids.add(cid)
        cat = c.get("cat") if c.get("cat") in SPARE_PART_CATS else "consumable"
        fams = []
        for f in c.get("fams") or []:
            for m in _SPARE_OLD_FAM.get(f) or [f]:
                if m in SPARE_PART_FAMS and m not in fams:
                    fams.append(m)
        icon = str(c.get("icon", "kit"))[:20]
        cust = {
            "id": cid,
            "cat": cat,
            "name": name,
            "fams": fams,
            "icon": icon,
            "sku": str(c.get("sku", ""))[:40],
            "custom": True,
        }
        if c.get("legacy"):
            cust["legacy"] = True
        customs.append(cust)
    for it in (data.get("items") or [])[:3000]:
        if not isinstance(it, dict):
            continue
        pid = str(it.get("id", ""))[:80]
        if pid in seen or (pid not in SPARE_PARTS_IDS and pid not in cids):
            continue
        seen.add(pid)
        items.append(
            {
                "id": pid,
                "qty": _clean_int(it.get("qty"), 0, 9999, 0),
                "min": _clean_int(it.get("min"), 0, 9999, 0),
                "reorder": bool(it.get("reorder")),
                "listed": bool(it["listed"])
                if "listed" in it
                else bool(
                    _clean_int(it.get("qty"), 0, 9999, 0) > 0
                    or _clean_int(it.get("min"), 0, 9999, 0) > 0
                    or it.get("reorder")
                ),
                "price": _clean_price(it.get("price")),
                "note": str(it.get("note", ""))[:200],
            }
        )
    return {"items": items, "custom": customs}


# Eigene Fotos je Teil (z. B. aus der Herstellerseite kopiert); liegen nur lokal
SPARE_PHOTO_DIR = os.path.join(base_dir(), "spare_photos")


SPARE_PHOTO_MAX = 400 * 1024


def _spare_photo_path(pid: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", pid or ""):
        return None
    return os.path.join(SPARE_PHOTO_DIR, pid + ".jpg")


def _spare_photos() -> dict:
    try:
        with os.scandir(SPARE_PHOTO_DIR) as it:
            return {f.name[:-4]: int(f.stat().st_mtime * 1000) for f in it if f.name.endswith(".jpg")}
    except OSError:
        return {}
