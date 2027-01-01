"""Materialfaecher anderer Hersteller im selben Format wie beim Bambu-AMS.

Jede Funktion liefert (Faecher, Einheiten). Fach-Schluessel: "<Einheit>-<Fach ab 0>".
"""

import configparser

EMPTY_COLOR = "transparent"


def tray(unit, index, kind, color, active=False, remain=-1, empty=False):
    return {
        "slot": f"{unit}-{index}",
        "type": "-" if empty else (kind or "?"),
        "sub_brand": "",
        "empty": empty,
        "color": EMPTY_COLOR if empty or not color else color,
        "remain": -1 if empty or remain is None else remain,
        "active": bool(active) and not empty,
    }


def unit(unit_id, label, temp=None, humidity=None):
    """humidity = relative Feuchte in Prozent."""
    return {
        "id": str(unit_id),
        "label": label,
        "temp": _number(temp),
        "humidity": None,
        "humidity_raw": _number(humidity),
    }


def _number(value):
    try:
        return round(float(value))
    except (TypeError, ValueError):
        return None


def _hex(value):
    """ "#RRGGBB" aus "#RRGGBB", "RRGGBBAA", "0RRGGBB" (Creality) oder None."""
    text = str(value or "").strip().lstrip("#")
    if len(text) == 7 and text.startswith("0"):
        text = text[1:]
    if len(text) not in (6, 8) or any(c not in "0123456789abcdefABCDEF" for c in text):
        return None
    return "#" + text[:6]


def _word(value):
    text = str(value or "").strip()
    return "" if text.upper() in ("", "NONE", "-1", "UNKNOWN") else text


# ----------------------------------------------------------------- Flashforge
def flashforge(detail):
    station = detail.get("matlStationInfo") or {}
    current = station.get("currentSlot")
    trays = [
        tray(
            0,
            int(s["slotId"]) - 1,
            _word(s.get("materialName")),
            _hex(s.get("materialColor")),
            active=s.get("slotId") == current,
            empty=not s.get("hasFilament"),
        )
        for s in station.get("slotInfos") or []
        if s.get("slotId")
    ]
    return trays, [unit(0, "Materialstation")] if trays else []


# ----------------------------------------------------------------- Anycubic ACE
def merge_anycubic(boxes, report):
    """ "multiColorBox"-Berichte sind unvollstaendig: je Box und Fach zusammenfuehren."""
    for box in report.get("multi_color_box") or []:
        if not isinstance(box, dict) or box.get("id") is None:
            continue
        known = boxes.setdefault(box["id"], {"slots": {}})
        drying = box.get("drying_status") or {}
        for key, value in (
            ("temp", box.get("temp")),
            ("humidity", box.get("humidity") if box.get("humidity") is not None else drying.get("humidity")),
            ("loaded_slot", box.get("loaded_slot")),
        ):
            if value is not None:
                known[key] = value
        for slot in box.get("slots") or []:
            if isinstance(slot, dict) and slot.get("index") is not None:
                known["slots"][slot["index"]] = slot


def anycubic(boxes):
    trays, units = [], []
    for box_id, box in sorted(boxes.items()):
        if not box["slots"]:
            continue
        key = box_id if box_id >= 0 else "x"  # -1 = fest eingebauter Wechsler (Kobra X)
        units.append(unit(key, "ACE" if box_id >= 0 else "Faecher", box.get("temp"), box.get("humidity")))
        for index, slot in sorted(box["slots"].items()):
            rgb = slot.get("color")
            color = "#%02x%02x%02x" % tuple(rgb[:3]) if isinstance(rgb, list) and len(rgb) >= 3 else None
            # Entnommene Spule: Status 4 und "nicht bekannt", Sorte und Farbe bleiben stehen
            empty = slot.get("status") == 4 and slot.get("edit_status") == 2
            trays.append(
                tray(
                    key,
                    index,
                    _word(slot.get("type")),
                    color,
                    active=box.get("loaded_slot") == index,
                    remain=slot.get("consumables_percent"),
                    empty=empty,
                )
            )
    return trays, units


# ----------------------------------------------------------------- Snapmaker U1
def snapmaker(config, active_extruder):
    present = config.get("filament_exist") or []
    kinds = config.get("filament_type") or []
    subs = config.get("filament_sub_type") or []
    colors = config.get("filament_color_rgba") or []
    trays = []
    for i, exists in enumerate(present):
        parts = [_word(values[i]) for values in (kinds, subs) if i < len(values)]
        name = "extruder" if i == 0 else f"extruder{i}"
        trays.append(
            tray(
                0,
                i,
                " ".join(p for p in parts if p),
                _hex(colors[i]) if i < len(colors) else None,
                active=active_extruder == name,
                empty=not exists,
            )
        )
    return trays, [unit(0, "Druckkoepfe")] if trays else []


# ----------------------------------------------------------------- QIDI Box
def qidi_catalog(text):
    """officiall_filas_list.cfg: [filaN] filament = ..., [colordict] N = #RRGGBB."""
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        parser.read_string(text)
    except configparser.Error:
        return {}, {}
    names = {s[4:]: parser[s].get("filament", "") for s in parser.sections() if s.startswith("fila")}
    colors = dict(parser["colordict"]) if parser.has_section("colordict") else {}
    return names, colors


def _single(value):
    """Neuere Firmware meldet die Farbe als Liste ['228332']."""
    if isinstance(value, list):
        value = value[0] if value else ""
    return str(value if value is not None else "").strip().strip("\"'")


def qidi(variables, catalog, environment):
    names, colors = catalog
    loaded = _single(variables.get("last_load_slot"))
    trays, units = [], []
    for box in range(1, min(int(_number(variables.get("box_count")) or 0), 4) + 1):
        env = environment.get(box) or {}
        units.append(unit(box, "QIDI Box", env.get("temperature"), env.get("humidity")))
        for i in range(4):
            n = (box - 1) * 4 + i
            filament = _single(variables.get(f"filament_slot{n}"))
            color = _single(variables.get(f"color_slot{n}"))
            color = colors.get(color) if len(color) < 6 else color
            trays.append(
                tray(
                    box,
                    i,
                    names.get(filament) or (filament if not filament.isdigit() else ""),
                    _hex(color),
                    active=loaded == f"slot{n}",
                    empty=_single(variables.get(f"slot{n}")) == "0",
                )
            )
    return trays, units


# ----------------------------------------------------------------- Creality CFS
def cfs_klipper(box):
    """Klipper-Objekt "box" (K1-Aufruestsatz, K2, Hi): je Einheit T1..T4 vier Faecher A..D."""
    names = {}
    for entry in box.get("same_material") or []:
        if isinstance(entry, list) and len(entry) >= 4:
            names[entry[0]] = entry[3]
    trays, units = [], []
    for number in range(1, 5):
        data = box.get(f"T{number}") or {}
        if data.get("state") != "connect":
            continue
        units.append(unit(number, "CFS", data.get("temperature"), data.get("dry_and_humidity")))
        kinds, colors = data.get("material_type") or [], data.get("color_value") or []
        for i, letter in enumerate("ABCD"):
            code = str(kinds[i]) if i < len(kinds) else "-1"
            color = colors[i] if i < len(colors) else "-1"
            trays.append(
                tray(
                    number,
                    i,
                    names.get(code, ""),
                    _hex(color),
                    active=data.get("filament") == letter,
                    empty=code == "-1" and str(color) == "-1",
                )
            )
    return trays, units


def cfs_websocket(info):
    """Antwort "boxsInfo" auf Port 9999 (type 0 = CFS, type 1 = externer Spulenhalter)."""
    trays, units = [], []
    for box in info.get("materialBoxs") or []:
        external = box.get("type") == 1
        materials = box.get("materials") or []
        if external and not any(_word(m.get("type")) for m in materials):
            continue
        key = box.get("id", 0)
        units.append(unit(key, "Extern" if external else "CFS", box.get("temp"), box.get("humidity")))
        for m in materials:
            kind = _word(m.get("type"))
            trays.append(
                tray(
                    key,
                    m.get("id", 0),
                    kind,
                    _hex(m.get("color")),
                    active=m.get("selected") == 1,
                    remain=m.get("percent"),
                    empty=not kind and not m.get("state"),
                )
            )
    return trays, units
