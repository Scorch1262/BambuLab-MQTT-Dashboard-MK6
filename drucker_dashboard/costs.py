"""Kosten eines Druckteils: Material (aus der Druckdatei) und Strom (Laufzeit x Leistung x Strompreis).

Alles wird beim Anzeigen aus der gespeicherten Datei berechnet - dadurch gelten die Angaben
auch fuer Auftraege, die schon in Verlauf, Warteschlange oder Projekten liegen.
"""

import json
import math
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from functools import lru_cache

from drucker_dashboard.gcode.preview import _extract_print_duration_seconds
from drucker_dashboard.resources import load_json_resource

PRICES = load_json_resource("material_prices.json")

DENSITY = {
    "PLA": 1.24,
    "TPLA": 1.22,
    "PETG": 1.27,
    "CPE": 1.27,
    "ABS": 1.04,
    "ASA": 1.07,
    "TPU": 1.21,
    "PC": 1.2,
    "PA": 1.14,
    "PLA-CF": 1.3,
}

# Mittlere Leistungsaufnahme beim Drucken in Watt: Richtwerte, je Drucker in den Einstellungen aenderbar
DEFAULT_WATTS = {
    "bambu": 120,
    "ultimaker": 220,
    "formlabs": 100,
    "creality": 150,
    "prusa": 100,
    "elegoo": 150,
    "flashforge": 150,
    "anycubic": 150,
    "qidi": 200,
    "snapmaker": 150,
    "makerbot": 150,
    "octoprint": 120,
}
BAMBU_WATTS = {"a1": 90, "a2": 100, "h2": 200, "h3": 200}
TYPE_WATTS = {"prusa_mini": 80, "prusa_xl": 150, "prusa_sl1": 60, "prusa_core_one_l": 130}

VENDOR_LABELS = {
    "bambu": "Bambu Lab",
    "prusa": "Prusa",
    "ultimaker": "UltiMaker",
    "creality": "Creality",
    "elegoo": "Elegoo",
    "qidi": "QIDI",
    "snapmaker": "Snapmaker",
    "flashforge": "Flashforge",
    "anycubic": "Anycubic",
    "formlabs": "Formlabs",
    "generic": "Sonstige",
}

_TAIL = 768 * 1024


def vendor_of(ptype: str) -> str:
    ptype = ptype or "bambu"
    if ptype == "makerbot":
        return "ultimaker"
    for vendor in VENDOR_LABELS:
        if ptype.startswith(vendor):
            return vendor
    return "generic"


def default_watts(printer: dict) -> int:
    ptype = printer.get("type") or "bambu"
    if ptype == "bambu":
        return BAMBU_WATTS.get(printer.get("bambu_family"), DEFAULT_WATTS["bambu"])
    if ptype in TYPE_WATTS:
        return TYPE_WATTS[ptype]
    if ptype == "makerbot":
        return DEFAULT_WATTS["makerbot"]
    return DEFAULT_WATTS.get(vendor_of(ptype), 120)


def material_key(name: str) -> str:
    """Slicer- oder Herstellerbezeichnung auf eine Preisgruppe abbilden ('' = unbekannt)."""
    text = re.sub(r"[^A-Z0-9]+", " ", str(name or "").upper()).strip()
    words = text.split()
    if "TOUGH" in words and "PLA" in words:
        return "TPLA"
    if "PLA" in words and "CF" in words:
        return "PLA-CF"
    for key, aliases in (
        ("PETG", ("PETG", "PET")),
        ("PLA", ("PLA",)),
        ("ABS", ("ABS",)),
        ("ASA", ("ASA",)),
        ("TPU", ("TPU", "FLEX")),
        ("CPE", ("CPE",)),
        ("PC", ("PC",)),
        ("PA", ("PA", "NYLON", "PA6", "PA12", "PAHT")),
    ):
        if any(word in aliases for word in words):
            return key
    return ""


def stock_prices(stock: dict, lines: list) -> dict:
    """Preise aus dem Materiallager als {(Hersteller, Material): Mittelwert}; Hersteller None = alle."""
    by_id = {line.get("id"): line for line in list(lines) + list(stock.get("custom_lines") or [])}
    collected = {}
    for line_id, price in (stock.get("prices") or {}).items():
        line = by_id.get(line_id)
        if not line or not isinstance(price, (int, float)):
            continue
        if line.get("family") == "Resin":
            material = "RESIN"
        else:
            material = material_key(line_id) or material_key(line.get("family"))
        if not material:
            continue
        for brand in (line.get("brand") or "bambu", None):
            collected.setdefault((brand, material), []).append(float(price))
    return {key: sum(values) / len(values) for key, values in collected.items()}


def price_for(vendor: str, material: str, overrides: dict, stock: dict = None):
    """(Preis je kg bzw. Liter, True wenn nur ein Richtwert/Ersatzpreis verwendet wird)."""
    stock = stock or {}
    if (vendor, material) in stock:
        return stock[(vendor, material)], False
    own = (overrides or {}).get(f"{vendor}/{material}")
    if isinstance(own, (int, float)):
        return float(own), False
    table = PRICES.get("prices", {})
    if vendor != "generic" and material in table.get(vendor, {}):
        return float(table[vendor][material]["price"]), False
    if (None, material) in stock:
        return stock[(None, material)], False
    fallback = table.get("generic", {})
    return float((fallback.get(material) or fallback["PLA"])["price"]), True


def _numbers(text: str) -> list:
    out = []
    for part in re.split(r"[;,]", text):
        try:
            value = float(part.strip().rstrip("m"))
        except ValueError:
            continue
        out.append(value if math.isfinite(value) and value >= 0 else 0.0)
    return out


def _grams_from_length(metres: float, diameter: float, material: str) -> float:
    volume_cm3 = math.pi * (diameter / 20) ** 2 * metres * 100
    return volume_cm3 * DENSITY.get(material, 1.24)


def parse_gcode_text(text: str, diameter: float = 1.75) -> list:
    """Verbrauch als Liste (Material, Gramm) aus den Kommentaren von Prusa/Orca oder Cura."""

    def find(pattern):
        match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
        return match.group(1).strip() if match else ""

    types = [material_key(t) for t in re.split(r"[;,]", find(r"^;?\s*filament_type\s*=\s*(.+)$"))]
    declared = find(r"^;?\s*filament_diameter\s*=\s*([\d.]+)")
    if declared:
        diameter = float(declared)

    grams = _numbers(find(r"^;?\s*filament used \[g\]\s*=\s*(.+)$"))
    if not any(grams):
        grams = _numbers(find(r"^;?\s*total filament used \[g\]\s*=\s*(.+)$"))
    if any(grams):
        return [(types[i] if i < len(types) else types[0] if types else "", g) for i, g in enumerate(grams) if g]

    # UltiMaker (Griffin-Kopf): Volumen je Extruder in mm3
    result = []
    for index in range(2):
        volume = _numbers(find(rf"^;EXTRUDER_TRAIN\.{index}\.MATERIAL\.VOLUME_USED:(.+)$"))
        if volume and volume[0]:
            material = material_key(find(rf"^;EXTRUDER_TRAIN\.{index}\.MATERIAL\.TYPE:(.+)$"))
            result.append((material, volume[0] / 1000 * DENSITY.get(material, 1.24)))
    if result:
        return result

    material = types[0] if types and types[0] else material_key(find(r"^;MATERIAL_TYPE:(.+)$"))
    millimetres = _numbers(find(r"^;?\s*filament used \[mm\]\s*=\s*(.+)$"))
    metres = [m / 1000 for m in millimetres] or _numbers(find(r"^;Filament used:\s*(.+)$"))
    return [(material, _grams_from_length(m, diameter, material)) for m in metres if m]


def _read_ends(path: str) -> str:
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        data = f.read(_TAIL)
        if size > _TAIL:
            f.seek(max(_TAIL, size - _TAIL))
            data += b"\n" + f.read()
    return data.decode("utf-8", errors="ignore")


def _read_bambu(path: str) -> list:
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("Metadata/slice_info.config"))
    plate = root.find("plate")
    if plate is None:
        return []
    out = []
    for filament in plate.findall("filament"):
        grams = _numbers(filament.get("used_g", ""))
        if grams and grams[0]:
            out.append((material_key(filament.get("type")), grams[0]))
    return out


def _read_makerbot(path: str):
    with zipfile.ZipFile(path) as zf:
        meta = json.loads(zf.read("meta.json"))
    masses = meta.get("extrusion_masses_g") or [meta.get("extrusion_mass_g")]
    names = meta.get("materials") or [meta.get("material")]
    items = [
        (material_key(names[min(i, len(names) - 1)]), float(g))
        for i, g in enumerate(masses)
        if isinstance(g, (int, float)) and g > 0
    ]
    return items, meta.get("duration_s")


def _read_sl1(path: str):
    with zipfile.ZipFile(path) as zf:
        text = zf.read("config.ini").decode("utf-8", errors="ignore")
    values = dict(re.findall(r"^(\w+)\s*=\s*(.+?)\s*$", text, re.MULTILINE))
    used = _numbers(values.get("usedMaterial", ""))
    seconds = _numbers(values.get("printTime", ""))
    return [("RESIN", used[0])] if used else [], seconds[0] if seconds else None


@lru_cache(maxsize=512)
def _facts(path: str, filename: str, diameter: float, _mtime: float):
    lower = filename.lower()
    items, seconds = [], None
    try:
        if lower.endswith(".3mf"):
            items = _read_bambu(path)
        elif lower.endswith(".makerbot"):
            items, seconds = _read_makerbot(path)
        elif lower.endswith((".sl1", ".sl1s")):
            items, seconds = _read_sl1(path)
        else:
            text = _read_ends(path)
            items = parse_gcode_text(text, diameter)
            header = re.search(r"^;PRINT\.TIME:(\d+)", text, re.MULTILINE)
            seconds = float(header.group(1)) if header else None
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, ET.ParseError):
        pass  # beschaedigte oder unbekannte Datei: keine Angabe statt Fehler
    seconds = seconds or _extract_print_duration_seconds(path, filename)
    return tuple(items), seconds


def job_cost(path: str, filename: str, printer: dict, settings: dict, seconds=None, stock=None):
    """Kostenangabe zu einer gespeicherten Druckdatei oder None, wenn sie nichts hergibt."""
    if not path or not os.path.isfile(path):
        return None
    ptype = printer.get("type") or "bambu"
    diameter = 2.85 if ptype == "ultimaker" else 1.75
    items, file_seconds = _facts(path, filename, diameter, os.path.getmtime(path))
    seconds = seconds or file_seconds
    vendor = vendor_of(ptype)

    amount, material_eur, assumed, materials = 0.0, 0.0, False, []
    for material, quantity in items:
        price, estimated = price_for(vendor, material or "PLA", settings.get("material_prices"), stock)
        amount += quantity
        material_eur += quantity / 1000 * price
        assumed = assumed or estimated or not material
        materials.append(material or "?")

    energy_price = settings.get("energy_price_kwh")
    watts = (settings.get("power_watts") or {}).get(printer.get("id")) or default_watts(printer)
    kwh = watts * seconds / 3_600_000 if seconds else None
    energy_eur = kwh * energy_price if kwh is not None and energy_price is not None else None
    if not items and kwh is None:
        return None
    unit = "ml" if vendor == "formlabs" or ptype == "prusa_sl1" else "g"
    return {
        "material_eur": round(material_eur, 2) if items else None,
        "energy_eur": round(energy_eur, 2) if energy_eur is not None else None,
        "amount": round(amount, 1) if items else None,
        "unit": unit,
        "materials": sorted(set(materials)),
        "seconds": int(seconds) if seconds else None,
        "kwh": round(kwh, 3) if kwh is not None else None,
        "assumed": assumed,
    }
