"""Lager und Wartung: jsonfile."""

import json
import os
import threading

from drucker_dashboard.paths import base_dir


SPARE_STOCK_PATH = os.path.join(base_dir(), "spare_parts_stock.json")


MAINT_LOG_PATH = os.path.join(base_dir(), "maintenance_log.json")


MAINT_KINDS = [
    "maintenance",
    "repair",
    "upgrade",
    "part_change",
    "calibration",
    "error",
    "solution",
    "delivery",
    "pickup",
    "status",
    "note",
    "other",
]


_spare_lock = threading.Lock()


_maint_lock = threading.Lock()


def _read_json_file(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, type(default)):
            return data
    except (OSError, ValueError):
        pass
    return default


def _write_json_atomic(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _clean_int(v, lo, hi, dflt=0):
    return v if (isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi) else dflt


def _clean_price(v):
    """Nutzerpreis in EUR (None = kein eigener Preis, Katalogpreis gilt)."""
    if v in (None, ""):
        return None
    try:
        v = round(float(v), 2)
    except (TypeError, ValueError):
        return None
    return v if 0 <= v <= 100000 else None
