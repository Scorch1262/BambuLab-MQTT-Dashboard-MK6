"""Lager und Wartung: materials."""

import json
import os
import re
import threading

from drucker_dashboard.paths import base_dir
from drucker_dashboard.resources import load_json_resource


MATERIAL_DB = load_json_resource("material_db.json")


MATERIAL_STOCK_PATH = os.path.join(base_dir(), "material_stock.json")


_material_lock = threading.Lock()


def _load_material_stock() -> dict:
    try:
        with open(MATERIAL_STOCK_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {"items": [], "fav_lines": [], "custom_lines": [], "line_order": []}


MATERIAL_TAGS = {
    "matte",
    "silk",
    "multicolor",
    "tough",
    "metal",
    "sparkle",
    "marble",
    "foaming",
    "wood",
    "glow",
    "translucent",
    "cf",
    "gf",
    "abrasive",
    "solvent",
    "uv",
    "hightemp",
    "flame",
    "flex",
    "hygro",
    "soluble",
    "support",
}


MATERIAL_NUM_KEYS = ("tm", "tg", "vicat", "hdt", "dens", "ts", "el", "em", "fs", "imp")


_HEX6 = re.compile(r"^[0-9A-Fa-f]{6}$")


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return v if -1000 <= v <= 100000 else None


def _pair(v):
    if isinstance(v, list) and len(v) == 2 and _num(v[0]) is not None and _num(v[1]) is not None:
        return [v[0], v[1]]
    return None


def _clean_custom_line(c):
    """Eigenes Material validieren/normalisieren (None = verwerfen)."""
    if not isinstance(c, dict):
        return None
    cid = str(c.get("id", "")).strip()[:60]
    if not cid:
        return None
    props_in = c.get("props") if isinstance(c.get("props"), dict) else {}
    props = {}
    for k in MATERIAL_NUM_KEYS:
        n = _num(props_in.get(k))
        if n is not None:
            props[k] = n
    for k in ("noz", "bed", "dry"):
        pr = _pair(props_in.get(k))
        if pr:
            props[k] = pr
    if props_in.get("hard") in (0, 1):
        props["hard"] = props_in["hard"]
    if props_in.get("enc") in (0, 1, 2):
        props["enc"] = props_in["enc"]
    if isinstance(props_in.get("shore"), str) and props_in["shore"].strip():
        props["shore"] = props_in["shore"].strip()[:10]
    tags = [x for x in (c.get("tags") or []) if x in MATERIAL_TAGS]
    colors = []
    for col in (c.get("colors") or [])[:200]:
        if not isinstance(col, dict) or not str(col.get("name", "")).strip():
            continue
        hexes = [
            h.lstrip("#").upper()
            for h in (col.get("hex") or [])[:4]
            if isinstance(h, str) and _HEX6.match(h.lstrip("#"))
        ]
        code = col.get("code")
        colors.append(
            {
                "name": str(col["name"]).strip()[:60],
                "code": (str(code)[:20] if code else None),
                "variant": None,
                "hex": hexes,
                "dir": None,
            }
        )
    diam = 2.85 if c.get("diam") in (2.85, "2.85") else 1.75
    return {
        "id": cid,
        "family": (str(c.get("family", "")).strip()[:20] or "Eigene"),
        "props": props,
        "tags": tags,
        "colors": colors,
        "custom": True,
        "diam": diam,
        "brand": "custom",
    }
