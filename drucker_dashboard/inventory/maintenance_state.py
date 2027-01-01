"""Lager und Wartung: maintenance_state."""

from datetime import datetime
from datetime import timedelta
import os
import threading
import time

from drucker_dashboard.constants import PRUSA_TYPES
from drucker_dashboard.inventory.jsonfile import _read_json_file, _write_json_atomic
from drucker_dashboard.paths import base_dir
from drucker_dashboard.state import dash


# ----------------------------------------------------------------------
# Druckstunden und Wartungszustand
# Intervalle: Herstellerangaben (Quelle je Profil). "d" = Tage, "h" = Druckstunden,
# Liste = nach Nutzung (>=5 h/Tag, 1-5 h/Tag, <1 h/Tag) wie bei Bambu P2S/X2D.
# ----------------------------------------------------------------------
_BW = "https://wiki.bambulab.com/en/"


_H2_TASKS = [
    ("x_lube", "d", 30),
    ("y_lube", "d", 91),
    ("z_lube", "d", 91),
    ("chamber_clean", "d", 91),
    ("head_bed_clean", "d", 91),
    ("camera", "d", 91),
    ("chamber_fans", "d", 91),
    ("filter_cover", "d", 91),
]


MAINT_PROFILES = {
    "x1": {
        "label": "Bambu Lab X1 / X1C / X1E",
        "src": _BW + "x1/maintenance/basic-maintenance",
        "tasks": [
            ("carbon_rods", "d", 30),
            ("z_lube", "d", 91),
            ("rods_rust", "d", 91),
            ("carbon_filter", "d", 91),
            ("fans", "d", 7),
        ],
    },
    "p1": {
        "label": "Bambu Lab P1P / P1S",
        "src": _BW + "p1/maintenance/p1p-maintenance",
        "tasks": [("carbon_rods", "d", 30), ("z_lube", "d", 91), ("rods_rust", "d", 91), ("fans", "d", 7)],
    },
    "a1": {
        "label": "Bambu Lab A1",
        "src": _BW + "a1/maintenance/basic-maintenance",
        "tasks": [
            ("rails_lube", "d", 30),
            ("hotend_clean", "d", 30),
            ("z_lube", "d", 91),
            ("idler", "d", 91),
            ("fans", "d", 7),
        ],
    },
    "a1mini": {
        "label": "Bambu Lab A1 mini",
        "src": _BW + "a1-mini/maintenance/period-maintenance",
        "tasks": [
            ("rails_lube", "d", 30),
            ("hotend_clean", "d", 30),
            ("z_lube", "d", 91),
            ("idler", "d", 91),
            ("fans", "d", 7),
        ],
    },
    "p2s": {
        "label": "Bambu Lab P2S",
        "src": _BW + "p2s/maintenance/period-maintenance",
        "tasks": [("xy_lube", "d", [30, 61, 91]), ("z_lube", "d", [91, 122, 152]), ("camera", "d", 182)],
    },
    "x2d": {
        "label": "Bambu Lab X2D",
        "src": _BW + "p2s/maintenance/lubricate-x-y-z-axis",
        "tasks": [("xy_lube", "d", [30, 61, 91]), ("z_lube", "d", [91, 122, 152]), ("camera", "d", 182)],
    },
    "h2d": {
        "label": "Bambu Lab H2D",
        "src": _BW + "h2/maintenance/period-maintenance",
        "tasks": _H2_TASKS + [("nozzle_lift", "d", 30)],
    },
    "h2s": {
        "label": "Bambu Lab H2S",
        "src": _BW + "h2s/maintenance/period-maintenance",
        "tasks": _H2_TASKS + [("extruder_gear", "d", 91)],
    },
    "h2c": {
        "label": "Bambu Lab H2C",
        "src": _BW + "h2c/maintenance/period-maintenance",
        "secondary": True,
        "tasks": _H2_TASKS,
    },
    "prusa_mk4": {
        "label": "Prusa MK4/S, MK3.9/S",
        "src": "https://help.prusa3d.com/article/regular-printer-maintenance-mk4-s-mk3-9-s_419000",
        "tasks": [("axes_check", "h", 200), ("fans", "h", 300), ("electronics", "h", 600)],
    },
    "prusa_core": {
        "label": "Prusa CORE One",
        "src": "https://help.prusa3d.com/article/regular-printer-maintenance-core-one_829710",
        "tasks": [
            ("rails_clean", "h", 200),
            ("rail_grease", "d", 91),
            ("y_rods", "h", 200),
            ("fans", "h", 300),
            ("electronics", "h", 600),
        ],
    },
    "prusa_xl": {
        "label": "Prusa XL",
        "src": "https://help.prusa3d.com/article/regular-printer-maintenance-xl_401237",
        "tasks": [("axes_check", "h", 200), ("fans", "h", 300), ("electronics", "h", 600)],
    },
    "prusa_mini": {
        "label": "Prusa MINI/MINI+",
        "src": "https://help.prusa3d.com/article/regular-maintenance-mini-mini_133222",
        "tasks": [("y_rods", "h", 200)],
    },
    "creality_k1": {
        "label": "Creality K1-Serie",
        "src": "https://wiki.creality.com/en/k1-flagship-series/k1c/maintenance-tips",
        "tasks": [("x_rod", "h", 300), ("yz_rods", "h", 300), ("z_lube", "h", 300)],
    },
    "um_s": {
        "label": "UltiMaker S3 / S5 / S7",
        "src": "https://support.ultimaker.com/hc/en-us/articles/360013135039-Maintenance-schedule-of-the-Ultimaker-S5",
        "tasks": [
            ("printer_clean", "d", 30),
            ("axles_lube", "d", 30),
            ("play_axles", "d", 91),
            ("short_belts", "d", 91),
            ("head_fan", "d", 91),
            ("nozzle_cover", "d", 91),
            ("z_lube", "d", 91),
            ("feeders_clean", "d", 91),
            ("cores_clean", "d", 91),
            ("feeder_lube", "d", 365),
            ("bowden", "d", 365),
            ("sys_fans", "d", 365),
            ("hinges", "d", 365),
        ],
    },
    "none": {"label": "", "src": "", "tasks": []},
}


MAINT_STATE_PATH = os.path.join(base_dir(), "maintenance_state.json")


# Faellig wird ausschliesslich nach Druckstunden. Kalenderangaben der Hersteller
# werden mit dieser angenommenen Nutzung umgerechnet (7 Tage = 20 h, 91 Tage = 270 h).
MAINT_HOURS_PER_DAY = 3


def _days_to_hours(days: float) -> int:
    return max(1, int(round(days * MAINT_HOURS_PER_DAY / 10.0)) * 10)


_maintstate_lock = threading.Lock()


_maintstate = None


MAINT_SAMPLE_SEC = 10


def _maint_auto_profile(p: dict) -> str:
    t_ = p.get("type", "bambu")
    name = (p.get("name") or "").lower()
    if t_ == "bambu":
        fam = p.get("bambu_family", "x1")
        if fam == "a1":
            return "a1mini" if "mini" in name else "a1"
        if fam == "h2":
            return "h2c" if "h2c" in name else "h2d" if "h2d" in name else "h2s"
        return {"x1": "x1", "p1": "p1", "p2": "p2s", "x2": "x2d"}.get(fam, "none")
    if t_ in PRUSA_TYPES:
        return {
            "prusa_mk4": "prusa_mk4",
            "prusa_mk39": "prusa_mk4",
            "prusa_core_one": "prusa_core",
            "prusa_core_one_l": "prusa_core",
            "prusa_mk3": "prusa_mk4",
            "prusa_mini": "prusa_mini",
            "prusa_xl": "prusa_xl",
        }.get(t_, "none")
    if t_.startswith("creality_k1"):
        return "creality_k1"
    return "um_s" if t_ == "ultimaker" else "none"


def _ms_data() -> dict:
    """Muss unter _maintstate_lock aufgerufen werden."""
    global _maintstate
    if _maintstate is None:
        d = _read_json_file(MAINT_STATE_PATH, {"printers": {}})
        _maintstate = d if isinstance(d, dict) and isinstance(d.get("printers"), dict) else {"printers": {}}
    return _maintstate


def _ms_printer(pid: str) -> dict:
    r = _ms_data()["printers"].setdefault(pid, {})
    r.setdefault("counted_s", 0.0)
    r.setdefault("base_h", None)
    r.setdefault("base_at_s", 0.0)
    r.setdefault("since", datetime.now().strftime("%Y-%m-%d"))
    r.setdefault("days", {})
    r.setdefault("tasks", {})
    r.setdefault("custom", [])
    return r


def _is_printing(status: dict) -> bool:
    if not status.get("connected"):
        return False
    st = str(status.get("gcode_state") or "").upper()
    return st == "RUNNING" or st.startswith("PRINTING") or str(status.get("device_status") or "").upper() == "PRINTING"


def _maint_count(printing_ids, seconds):
    today = datetime.now().strftime("%Y-%m-%d")
    with _maintstate_lock:
        for pid in printing_ids:
            r = _ms_printer(pid)
            r["counted_s"] += seconds
            r["days"][today] = r["days"].get(today, 0) + seconds
            for old in sorted(r["days"])[:-400]:
                del r["days"][old]


def _maint_save():
    with _maintstate_lock:
        _write_json_atomic(MAINT_STATE_PATH, _ms_data())


def _maint_hours_worker():
    last = time.time()
    saved, dirty = last, False
    while True:
        time.sleep(MAINT_SAMPLE_SEC)
        try:
            now = time.time()
            step, last = min(now - last, MAINT_SAMPLE_SEC * 3), now  # Standby-Zeiten des Rechners nicht mitzaehlen
            busy = [pid for pid, c in list(dash.connections.items()) if _is_printing(c.status)]
            if busy:
                _maint_count(busy, step)
                dirty = True
            if dirty and now - saved >= 60:
                _maint_save()
                saved, dirty = now, False
        except Exception as exc:
            print(f"[MK6] Druckstunden-Zaehlung: {exc}")


threading.Thread(target=_maint_hours_worker, daemon=True, name="maint-hours").start()


def _maint_avg_hours_per_day(r: dict, today):
    try:
        days = (today - datetime.strptime(r["since"], "%Y-%m-%d").date()).days + 1
    except ValueError:
        return None
    if days < 7:
        return None
    window = min(days, 30)
    first = (today - timedelta(days=window - 1)).isoformat()
    return sum(v for k, v in r["days"].items() if k >= first) / 3600.0 / window


def _maint_state_for(p: dict) -> dict:
    """Muss unter _maintstate_lock aufgerufen werden."""
    pid = p["id"]
    r = _ms_printer(pid)
    today = datetime.now().date()
    conn = dash.connections.get(pid)
    from_printer = conn.status.get("total_print_s") if conn else None
    if from_printer is not None:
        hours, source = from_printer / 3600.0, "printer"
    elif r["base_h"] is not None:
        hours, source = r["base_h"] + (r["counted_s"] - r["base_at_s"]) / 3600.0, "start"
    else:
        hours, source = r["counted_s"] / 3600.0, "counted"
    prof_id = r.get("profile") if r.get("profile") in MAINT_PROFILES else _maint_auto_profile(p)
    prof = MAINT_PROFILES[prof_id]
    avg = _maint_avg_hours_per_day(r, today)
    day_keys = {k for k, u, _ in prof["tasks"] if u == "d"}
    if r.get("unit_v") != 2:  # Altbestand aus v3.6/3.7: Tage -> Druckstunden
        for c in r["custom"]:
            if c.get("unit") == "d":
                c["unit"], c["interval"] = "h", _days_to_hours(c["interval"])
        for k, st in r["tasks"].items():
            if k in day_keys and st.get("interval"):
                st["interval"] = _days_to_hours(st["interval"])
        r["unit_v"] = 2
    defs = [
        {
            "key": k,
            "interval": (_days_to_hours(iv[1] if isinstance(iv, list) else iv) if u == "d" else iv),
            "name": None,
            "custom": False,
        }
        for k, u, iv in prof["tasks"]
    ]
    defs += [{"key": c["id"], "interval": c["interval"], "name": c["name"], "custom": True} for c in r["custom"]]
    tasks = []
    for d in defs:
        iv = d["interval"]
        st = r["tasks"].get(d["key"])
        if st is None:
            st = r["tasks"][d["key"]] = {
                "date": today.isoformat(),
                "c_at": r["counted_s"],
                "p_at": from_printer,
                "assumed": True,
            }
        override = st.get("interval")
        if override:
            iv = override
        if from_printer is not None and st.get("p_at") is None:
            st["p_at"] = max(0.0, from_printer - (r["counted_s"] - st.get("c_at", 0)))
        used = (
            (from_printer - st["p_at"]) if from_printer is not None else (r["counted_s"] - st.get("c_at", 0))
        ) / 3600.0
        used = max(0, used)
        remaining = iv - used
        tasks.append(
            {
                "key": d["key"],
                "name": d["name"],
                "custom": d["custom"],
                "unit": "h",
                "interval": iv,
                "used": round(used, 1),
                "remaining": round(remaining, 1),
                "changed": bool(override),
                "pct": max(0, min(100, round(remaining * 100.0 / iv))) if iv else 0,
                "assumed": bool(st.get("assumed")),
                "date": st.get("date"),
            }
        )
    tasks.sort(key=lambda x: (x["pct"], x["remaining"]))
    return {
        "id": pid,
        "name": p.get("name"),
        "type": p.get("type", "bambu"),
        "profile": prof_id,
        "profile_label": prof["label"],
        "src": prof["src"],
        "secondary": bool(prof.get("secondary")),
        "hours": round(hours, 1),
        "hours_source": source,
        "since": r["since"],
        "avg_per_day": None if avg is None else round(avg, 1),
        "pct": tasks[0]["pct"] if tasks else None,
        "tasks": tasks,
    }


def _maint_number(v, lo, hi):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if lo <= v <= hi else None
