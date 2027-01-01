"""Web-Schnittstellen: materials."""

from flask import Blueprint
from flask import jsonify
from flask import request
import json
import os

from drucker_dashboard.inventory.materials import (
    MATERIAL_DB,
    MATERIAL_STOCK_PATH,
    _clean_custom_line,
    _load_material_stock,
    _material_lock,
)
from drucker_dashboard.inventory.jsonfile import _clean_price


bp = Blueprint("materials", __name__)


@bp.route("/api/materials/db", methods=["GET"])
def api_materials_db():
    return jsonify(MATERIAL_DB)


@bp.route("/api/materials/stock", methods=["GET"])
def api_materials_stock():
    with _material_lock:
        return jsonify(_load_material_stock())


@bp.route("/api/materials/stock", methods=["PUT"])
def api_materials_stock_put():
    data = request.get_json(force=True, silent=True) or {}
    items_in = data.get("items", [])
    favs_in = data.get("fav_lines", [])
    custom_in = data.get("custom_lines", [])
    if not isinstance(items_in, list) or not isinstance(favs_in, list) or not isinstance(custom_in, list):
        return jsonify({"error": "items, fav_lines und custom_lines muessen Listen sein."}), 400
    if len(items_in) > 2000 or len(favs_in) > 200 or len(custom_in) > 200:
        return jsonify({"error": "Zu viele Eintraege."}), 400
    items = []
    seen = set()
    for it in items_in:
        if not isinstance(it, dict):
            continue
        line = str(it.get("line", ""))[:80]
        color = str(it.get("color", ""))[:120]
        if not line or (line, color) in seen:
            continue
        seen.add((line, color))
        photo = it.get("photo")
        if not (isinstance(photo, str) and photo.startswith("data:image/") and len(photo) <= 300_000):
            photo = None
        qty = it.get("qty", 1)
        qty = qty if (isinstance(qty, int) and not isinstance(qty, bool) and 0 <= qty <= 9999) else 1
        items.append(
            {
                "line": line,
                "color": color,
                "fav": bool(it.get("fav")),
                "photo": photo,
                "qty": qty,
                "reorder": bool(it.get("reorder")),
                "min": (lambda m: m if (isinstance(m, int) and not isinstance(m, bool) and 0 <= m <= 9999) else 0)(
                    it.get("min", 0)
                ),
            }
        )
    favs = [str(x)[:80] for x in favs_in if isinstance(x, str)][:200]
    order_in = data.get("line_order", [])
    order = [str(x)[:80] for x in order_in if isinstance(x, str)][:400] if isinstance(order_in, list) else []
    customs = []
    cseen = set(line["id"] for line in MATERIAL_DB["lines"])
    for c in custom_in:
        cl = _clean_custom_line(c)
        if cl and cl["id"] not in cseen:
            cseen.add(cl["id"])
            customs.append(cl)
    prices_in = data.get("prices")
    prices = {}
    if isinstance(prices_in, dict):
        for line, value in list(prices_in.items())[:600]:
            price = _clean_price(value.replace(",", ".") if isinstance(value, str) else value)
            if price is not None:
                prices[str(line)[:80]] = price
    out = {"items": items, "fav_lines": favs, "custom_lines": customs, "line_order": order, "prices": prices}
    with _material_lock:
        tmp = MATERIAL_STOCK_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        os.replace(tmp, MATERIAL_STOCK_PATH)
    return jsonify(out)
