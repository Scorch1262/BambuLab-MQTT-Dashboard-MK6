"""Web-Schnittstellen: spare_parts."""

from flask import Blueprint
from flask import Response
from flask import jsonify
from flask import request
import base64 as _b64
import os

from drucker_dashboard.inventory.jsonfile import SPARE_STOCK_PATH, _spare_lock, _write_json_atomic
from drucker_dashboard.inventory.spare_catalog import (
    SPARE_MODELS,
    SPARE_PARTS_DB,
    SPARE_PART_CATS,
    SPARE_PART_FAMS,
    _SPARE_IMG_B64,
)
from drucker_dashboard.inventory.spare_parts import (
    SPARE_PHOTO_DIR,
    SPARE_PHOTO_MAX,
    _clean_spare_stock,
    _load_spare_stock,
    _spare_photo_path,
    _spare_photos,
)


bp = Blueprint("spare_parts", __name__)


@bp.route("/api/spareparts", methods=["GET"])
def api_spareparts_get():
    with _spare_lock:
        stock = _load_spare_stock()
    return jsonify(
        {
            "db": SPARE_PARTS_DB,
            "cats": SPARE_PART_CATS,
            "fams": SPARE_PART_FAMS,
            "models": [{"key": k, "label": lb, "series": se} for k, lb, se in SPARE_MODELS],
            "stock": stock,
            "photos": _spare_photos(),
        }
    )


@bp.route("/api/spareparts/photo/<pid>", methods=["GET", "PUT", "DELETE"])
def api_spareparts_photo(pid):
    path = _spare_photo_path(pid)
    if not path:
        return jsonify({"error": "Ungueltige Teile-ID."}), 400
    if request.method == "GET":
        try:
            with open(path, "rb") as f:
                return Response(
                    f.read(),
                    mimetype="image/jpeg",
                    headers={"Cache-Control": "public, max-age=604800", "X-Content-Type-Options": "nosniff"},
                )
        except OSError:
            return jsonify({"error": "Kein Foto."}), 404
    if request.method == "DELETE":
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return jsonify({"ok": True, "photos": _spare_photos()})
    known = {p["id"] for p in SPARE_PARTS_DB}
    with _spare_lock:
        known.update(c["id"] for c in _load_spare_stock()["custom"])
    if pid not in known:
        return jsonify({"error": "Unbekanntes Teil."}), 404
    if (request.content_length or 0) > SPARE_PHOTO_MAX * 2:
        return jsonify({"error": "Bild zu gross."}), 413
    data = request.get_json(force=True, silent=True) or {}
    url = str(data.get("image") or "")
    head = "data:image/jpeg;base64,"
    try:
        raw = _b64.b64decode(url[len(head) :], validate=True) if url.startswith(head) else b""
    except ValueError:
        raw = b""
    if not raw.startswith(b"\xff\xd8\xff") or len(raw) > SPARE_PHOTO_MAX:
        return jsonify({"error": "Kein gueltiges JPEG oder zu gross."}), 400
    os.makedirs(SPARE_PHOTO_DIR, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(raw)
    os.replace(tmp, path)
    return jsonify({"ok": True, "photos": _spare_photos()})


@bp.route("/api/spareparts/img/<name>.webp", methods=["GET"])
def api_spareparts_img(name):
    b64 = _SPARE_IMG_B64.get(name) or _SPARE_IMG_B64["kit"]
    return Response(_b64.b64decode(b64), mimetype="image/webp", headers={"Cache-Control": "public, max-age=604800"})


@bp.route("/api/spareparts/stock", methods=["PUT"])
def api_spareparts_stock_put():
    data = request.get_json(force=True, silent=True) or {}
    if not isinstance(data.get("items", []), list) or not isinstance(data.get("custom", []), list):
        return jsonify({"error": "items und custom muessen Listen sein."}), 400
    clean = _clean_spare_stock(data)
    with _spare_lock:
        _write_json_atomic(SPARE_STOCK_PATH, clean)
    return jsonify(clean)
