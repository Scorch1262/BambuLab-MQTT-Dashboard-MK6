"""Lager und Wartung: farm."""

import collections
import json
import os
import re
import threading
import time
import uuid

from drucker_dashboard.paths import base_dir
from drucker_dashboard.state import dash


# ----------------------------------------------------------------------
# DruckerFarm - virtuelle Werkstatt (Regale, Arbeitsplatten,
# Drucker, AMS). Das Layout liegt in farm_layout.json neben der config.json;
# die Darstellung (isometrisches SVG) entsteht komplett im Browser.
# ----------------------------------------------------------------------
FARM_LAYOUT_PATH = os.path.join(base_dir(), "farm_layout.json")


FARM_TYPES = {"shelf", "bench", "printer", "ams", "room", "wall", "text"}


FARM_ROOM_KINDS = {"fan", "sensor", "camera", "lamp"}


FARM_SENSOR_KINDS = {"temp", "hum", "other"}


_farm_lock = threading.Lock()


def _farm_int(v, lo, hi, default):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return default
    return max(lo, min(hi, int(round(v))))


def _clean_farm_object(o):
    if not isinstance(o, dict) or o.get("type") not in FARM_TYPES:
        return None
    t = o["type"]
    out = {
        "id": str(o.get("id", ""))[:40] or uuid.uuid4().hex[:10],
        "type": t,
        "x": _farm_int(o.get("x"), 0, 60, 0),
        "y": _farm_int(o.get("y"), 0, 60, 0),
        "level": _farm_int(o.get("level"), 0, 5, 0),
    }
    if t == "room":
        # Raum-Objekte (Abluft, Sensor-Anzeige, Kamera, Leuchte) haengen an der Rueckwand (x in halben Zellen, z in cm)
        kind = o.get("kind") if o.get("kind") in FARM_ROOM_KINDS else "fan"
        xv = o.get("x")
        out["kind"] = kind
        out["x"] = (
            max(0.0, min(60.0, round(float(xv) * 2) / 2))
            if isinstance(xv, (int, float)) and not isinstance(xv, bool)
            else 0.0
        )
        out["y"] = 0
        out["level"] = 0
        out["z"] = _farm_int(o.get("z"), 0, 290, 150)

        def _s(key, n):
            v = o.get(key)
            return str(v).strip()[:n] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""

        out["label"] = _s("label", 40)
        if kind in ("fan", "lamp"):
            out["ref"] = _s("ref", 120)
            out["topic"] = _s("topic", 200)
            out["on_vals"] = _s("on_vals", 80)
        elif kind == "sensor":
            out["w"] = _farm_int(o.get("w"), 2, 6, 4)
            for suf in ("", "2"):
                out["topic" + suf] = _s("topic" + suf, 200)
                out["unit" + suf] = _s("unit" + suf, 12)
            out["name1"] = _s("name1", 30)
            out["name2"] = _s("name2", 30)
            out["k1"] = o.get("k1") if o.get("k1") in FARM_SENSOR_KINDS else "other"
            out["k2"] = o.get("k2") if o.get("k2") in FARM_SENSOR_KINDS else "other"
        else:
            out["cam"] = _s("cam", 80)
            out["dir"] = "l" if o.get("dir") == "l" else "r"  # Blickrichtung zur Seite
        return out
    if t in ("shelf", "bench"):
        out["w"] = _farm_int(o.get("w"), 1, 20, 6)
        out["d"] = _farm_int(o.get("d"), 1, 12, 3)
        if t == "shelf":
            out["levels"] = _farm_int(o.get("levels"), 1, 5, 3)
            # Frei platzierbare Regalboeden - Hoehe (cm ueber dem Boden) je Boden
            bz = o.get("bz")
            if isinstance(bz, list):
                out["bz"] = [_farm_int(v, 0, 270, 10 + 85 * i) for i, v in enumerate(bz[:5])]
    elif t == "text":
        # Textfeld in der Werkstatt (Beschriftung am Boden/Raum)
        tx = o.get("text")
        out["text"] = (
            str(tx).strip()[:60] if isinstance(tx, (str, int, float)) and not isinstance(tx, bool) else ""
        ) or "Text"
        out["size"] = _farm_int(o.get("size"), 1, 5, 2)
        col = o.get("color")
        out["color"] = col if isinstance(col, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", col) else "#e6edf3"
        out["bold"] = bool(o.get("bold"))
        out["level"] = 0
    elif t == "wall":
        # Trennwand (mehrere Raeume): orient "x" = quer (links-rechts), "y" = tief (vorne-hinten), Laenge in Zellen, Hoehe in cm, optional Tuer
        out["orient"] = "y" if o.get("orient") == "y" else "x"
        out["len"] = _farm_int(o.get("len"), 1, 60, 6)
        out["h"] = _farm_int(o.get("h"), 50, 290, 290)
        out["door"] = bool(o.get("door"))
        out["level"] = 0
    else:
        out["model"] = str(o.get("model", ""))[:30]
        out["printer_id"] = str(o.get("printer_id") or "")[:60]
        if t == "ams":
            out["ams_unit"] = _farm_int(o.get("ams_unit"), 0, 7, 0)
            # Regalboden wurde bewusst gewaehlt (z. B. direkt ueber dem Drucker) -> nicht auf den Drucker springen
            out["manual_level"] = bool(o.get("manual_level"))
    return out


# Sensorverlauf der DruckerFarm wird im Server gesammelt, damit er auch ohne geoeffnete Ansicht
# weiterlaeuft. Nur im Arbeitsspeicher (beginnt nach einem Neustart neu); 90 Werte im 3-s-Takt wie bisher.
FARM_HIST_LEN = 90


FARM_HIST_INTERVAL = 3.0


_farm_hist = {}


_farm_hist_lock = threading.Lock()


def _farm_sensor_topics() -> set:
    with _farm_lock:
        try:
            with open(FARM_LAYOUT_PATH, "r", encoding="utf-8") as f:
                objs = json.load(f).get("objects", [])
        except (OSError, ValueError, AttributeError):
            return set()
    out = set()
    for o in objs if isinstance(objs, list) else []:
        if isinstance(o, dict) and o.get("type") == "room" and o.get("kind") == "sensor":
            out.update(str(o[k]) for k in ("topic", "topic2") if o.get(k))
    return out


def _farm_hist_sample():
    topics = _farm_sensor_topics()
    values = {tp: dash.extras.get_value(tp) for tp in topics}
    with _farm_hist_lock:
        for tp in [t for t in _farm_hist if t not in topics]:
            del _farm_hist[tp]
        for tp, v in values.items():
            m = re.search(r"-?\d+(\.\d+)?", str(v).replace(",", ".")) if v is not None else None
            if m:
                _farm_hist.setdefault(tp, collections.deque(maxlen=FARM_HIST_LEN)).append(float(m.group(0)))


def _farm_hist_worker():
    while True:
        time.sleep(FARM_HIST_INTERVAL)
        try:
            _farm_hist_sample()
        except Exception as exc:  # der Sammler darf nie enden
            print(f"[MK6] Farm-Verlauf: {exc}")


threading.Thread(target=_farm_hist_worker, daemon=True, name="farm-hist").start()
