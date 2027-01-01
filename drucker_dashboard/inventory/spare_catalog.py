"""Lager und Wartung: spare_catalog."""

import re

from drucker_dashboard.resources import load_json_resource


_SPARE_IMG_B64 = load_json_resource("spare_images.json")


# ----------------------------------------------------------------------
# Ersatzteile (Katalog + Bestand) und Wartungsbuch je Drucker
# ----------------------------------------------------------------------
# Katalog nach den Kategorien/Teilegruppen des Bambu-Lab-Stores (Spare Parts,
# Hotends, Build Plates, Consumables, Upgrade Parts). Eine Zeile je Teil:
# Kategorie | Name | Familien | Symbol | Artikelnr. | Preis EUR ("a" = ab-Preis; nur wo auf
# EU-Store-Seiten gesehen, Stand 20.12.2026, sonst leer). Familien: x1, p1, a1, h2, p2 sowie ams (AMS/AMS lite/
# 2 Pro/HT). Die Zuordnung zu Familien ist eine Naeherung (siehe README).
# ---- Ersatzteil-Katalog (je Druckermodell, nicht mehr "fuer alle") ----------------
# Modelle (Schluessel -> Anzeigename, Serie). Teile gelten nur fuer die genannten Modelle.
SPARE_MODELS = [
    ("a1m", "A1 mini", "A1"),
    ("a1", "A1", "A1"),
    ("a2l", "A2L", "A2"),
    ("p1p", "P1P", "P1"),
    ("p1s", "P1S", "P1"),
    ("x1c", "X1 / X1C", "X1"),
    ("x1e", "X1E", "X1"),
    ("p2s", "P2S", "P2"),
    ("x2d", "X2D", "X2"),
    ("h2d", "H2D", "H2"),
    ("h2s", "H2S", "H2"),
    ("h2c", "H2C", "H2"),
    ("h3c", "H3C", "H3"),
    ("p3c", "P3C", "P3"),
    ("ams", "AMS", "AMS"),
    ("amslite", "AMS lite", "AMS"),
    ("ams2pro", "AMS 2 Pro", "AMS"),
    ("amsht", "AMS HT", "AMS"),
]


SPARE_PART_FAMS = [m[0] for m in SPARE_MODELS]


SPARE_MODEL_LABEL = {m[0]: m[1] for m in SPARE_MODELS}


# Gruppen-Kuerzel fuer die Rohliste (nur Tipparbeit, werden zu Modellen aufgeloest)
_SPARE_GROUPS = {
    "X1": ["x1c", "x1e"],
    "P1": ["p1p", "p1s"],
    "A1S": ["a1m", "a1"],
    "P2X2": ["p2s", "x2d"],
    "H2": ["h2d", "h2s", "h2c"],
    "XP": ["x1c", "x1e", "p1p", "p1s"],
    "ALLP": ["a1m", "a1", "a2l", "p1p", "p1s", "x1c", "x1e", "p2s", "x2d", "h2d", "h2s", "h2c", "h3c", "p3c"],
    "ALLAMS": ["ams", "amslite", "ams2pro", "amsht"],
}


# Zeilen: cat|name|modelle|icon|artikelnr|preis(EUR, a=ab)|flag|hinweis
# flag "u" = Zuordnung nach Bauart, NICHT durch Store/Haendlerangabe belegt -> Karte zeigt "Passung pruefen".
_SPARE_PARTS_RAW = """
plate|Smooth PEI Plate 256×256 mm|a1,P1,X1|plate
plate|Textured PEI Plate 256×256 mm|a1,P1,X1|plate
plate|Dual-Texture PEI Plate 256×256 mm|a1,P1,X1|plate
plate|Cool Plate SuperTack 256×256 mm|a1,P1,X1|plate||a11.99
plate|Cool Plate 256×256 mm (älteres Modell)|a1,P1,X1|plate|||u
plate|High Temperature Plate 256×256 mm|a1,P1,X1|plate|||u
plate|3D Effect Plate 256×256 mm|a1,P1,X1|plate|||u
plate|Engineering Plate 256×256 mm|a1,P1,X1,P2X2|plate|FAP042
plate|Textured PEI Plate P2S|p2s|plate|||u|Eigene P2S-Variante laut Händler. Ob die 256×256-Platten von A1/P1/X1 passen, ist nicht von Bambu bestätigt.
plate|Smooth PEI Plate A1 mini 180×180 mm|a1m|plate|FAP008
plate|Textured PEI Plate A1 mini 180×180 mm|a1m|plate|FAP009
plate|Dual-Texture PEI Plate A1 mini 180×180 mm|a1m|plate|FAP012
plate|Smooth PEI Plate 350×320 mm|h2d,h2s|plate
plate|Textured PEI Plate 350×320 mm|h2d,h2s|plate
plate|Dual-Texture PEI Plate 350×320 mm|h2d,h2s|plate|||u
plate|Cool Plate SuperTack 350×320 mm|h2d,h2s|plate|||u
plate|Engineering Plate 350×320 mm|h2d,h2s|plate|FAP038
plate|Textured PEI Plate 330×320 mm|h2c,a2l|plate|FAP035||u|A2L-Zuordnung (Bettgröße 330×320) laut Händlerseite, nicht von Bambu bestätigt.
plate|Engineering Plate 330×320 mm|h2c,a2l|plate|FAP039||u|A2L-Zuordnung laut Händler-Verpackungsangabe "H2C/A2L".
plate|Cool Plate SuperTack Pro 330×320 mm|h2c|plate|FAP032
plate|Glass Cover Plate X1/P1|XP|glass|FAS001
plate|Glass Cover Plate P2S/X2D|P2X2|glass|FAS069
hotend|Hotend, Stainless Steel Nozzle 0.2 mm (A1 Series)|a1m,a1,a2l|nozzle|FAH018
hotend|Hotend, Stainless Steel Nozzle 0.4 mm (A1 Series)|a1m,a1,a2l|nozzle|FAH007
hotend|Hotend, Hardened Steel Nozzle 0.4 mm (A1 Series)|a1m,a1,a2l|nozzle|FAH019
hotend|Hotend, Hardened Steel Nozzle 0.6 mm (A1 Series)|a1m,a1,a2l|nozzle|FAH020
hotend|Hotend, Hardened Steel Nozzle 0.8 mm (A1 Series)|a1m,a1,a2l|nozzle|FAH021
hotend|Hotend Heating Assembly (A1 Series)|a1m,a1|heater||20.99
hotend|Hotend Silicone Sock (A1 Series)|a1m,a1|sock|FAH006
hotend|Complete Hotend Assembly X1 / X1C|x1c|hotend|||u|Nicht für X1E.
hotend|Complete Hotend Assembly X1E|x1e|hotend|||u|Eigener Aufbau, nicht mit dem X1C-Hotend austauschbar.
hotend|Complete Hotend Assembly P1|P1|hotend||a15.99
hotend|Hotend, Stainless Steel Nozzle 0.2 mm (X1)|x1c|nozzle|||u
hotend|Hotend, Stainless Steel Nozzle 0.4 mm (X1)|x1c|nozzle|||u
hotend|Hotend, Stainless Steel Nozzle 0.6 mm (X1)|x1c|nozzle|||u
hotend|Hotend, Stainless Steel Nozzle 0.8 mm (X1)|x1c|nozzle|||u
hotend|Hotend, Hardened Steel Nozzle 0.4 mm (X1)|x1c|nozzle|FAH001-N-1
hotend|Hotend, Hardened Steel Nozzle 0.6 mm (X1)|x1c|nozzle|||u
hotend|Hotend, Hardened Steel Nozzle 0.8 mm (X1)|x1c|nozzle|||u
hotend|Hotend, Stainless Steel Nozzle 0.2 mm (P1)|P1|nozzle|||u
hotend|Hotend, Stainless Steel Nozzle 0.4 mm (P1)|P1|nozzle|||u
hotend|Hotend, Stainless Steel Nozzle 0.6 mm (P1)|P1|nozzle|||u
hotend|Hotend, Stainless Steel Nozzle 0.8 mm (P1)|P1|nozzle|||u
hotend|Hotend, Hardened Steel Nozzle 0.4 mm (P1)|P1|nozzle|FAH001-N-1
hotend|Hotend, Hardened Steel Nozzle 0.6 mm (P1)|P1|nozzle|||u
hotend|Hotend, Hardened Steel Nozzle 0.8 mm (P1)|P1|nozzle|FAH003-P
hotend|Hotend, Stainless Steel Nozzle 0.2 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH026 / FAH059||| Beim H2C nur am linken (Lift-)Hotend; H2D-Doppeldüse nur mit gleicher Düsenart und -größe.
hotend|Hotend, Hardened Steel Nozzle 0.4 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH023 / FAH060||| Beim H2C nur am linken (Lift-)Hotend.
hotend|Hotend, Hardened Steel Nozzle 0.6 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH024 / FAH061||| Beim H2C nur am linken (Lift-)Hotend.
hotend|Hotend, Hardened Steel Nozzle 0.8 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH025 / FAH062||| Beim H2C nur am linken (Lift-)Hotend.
hotend|High Flow Hotend, Hardened Steel 0.4 mm (H2/P2S/X2D)|H2,P2X2|nozzle|||| Beim H2C nur am linken (Lift-)Hotend.
hotend|High Flow Hotend, Hardened Steel 0.6 mm (H2/P2S/X2D)|H2,P2X2|nozzle|||| Beim H2C nur am linken (Lift-)Hotend.
hotend|High Flow Hotend, Hardened Steel 0.8 mm (H2/P2S/X2D)|H2,P2X2|nozzle|||| Beim H2C nur am linken (Lift-)Hotend.
hotend|Hotend, Tungsten Carbide Nozzle 0.4 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH040|||Wolframkarbid-Düse. Beim H2C nur am linken (Lift-)Hotend.
hotend|Hotend, Tungsten Carbide Nozzle 0.6 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH041|||Wolframkarbid-Düse. Beim H2C nur am linken (Lift-)Hotend.
hotend|Hotend, Tungsten Carbide Nozzle 0.8 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH042|||Wolframkarbid-Düse. Beim H2C nur am linken (Lift-)Hotend.
hotend|High Flow Hotend, Tungsten Carbide 0.4 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH043|||Wolframkarbid-Düse. Beim H2C nur am linken (Lift-)Hotend.
hotend|High Flow Hotend, Tungsten Carbide 0.6 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH044|||Wolframkarbid-Düse. Beim H2C nur am linken (Lift-)Hotend.
hotend|High Flow Hotend, Tungsten Carbide 0.8 mm (H2/P2S/X2D)|H2,P2X2|nozzle|FAH045|||Wolframkarbid-Düse. Beim H2C nur am linken (Lift-)Hotend.
hotend|Induction Hotend (rechts) 0.6 mm, Hardened Steel (H2C)|h2c|nozzle|FAH052
hotend|High Flow Induction Hotend (rechts) 0.4 mm (H2C)|h2c|nozzle|FAH054
hotend|High Flow Induction Hotend (rechts) 0.6 mm (H2C)|h2c|nozzle|FAH055
hotend|Silicone Sock for Induction Hotend (H2C)|h2c|sock
hotend|Hotend Heating Assembly H2D|h2d|heater
hotend|Hotend Heating Assembly H2S|h2s|heater|FAH046
hotend|Hotend Heating Assembly P2S|p2s|heater
hotend|Hotend Silicone Sock (H2D/H2S/H2C)|H2|sock|FAH022
hotend|Hotend Silicone Sock (P2S/X2D)|P2X2|sock
hotend|Hotend Silicone Sock (X1/P1)|XP|sock|FAH001-S-3|a2.99
hotend|Hotend Heater Cartridge (X1/P1)|XP|heater||a15.99|u
hotend|Hotend Thermistor (X1/P1)|XP|sensor||a15.99|u
extruder|Extruder Unit (A1 Series)|a1m,a1|extruder|FAE014-N|34.99
extruder|Extruder Gear Assembly (A1 Series)|a1m,a1|gear|FAE008
extruder|Extruder Gear Assembly (A2L)|a2l|gear
extruder|Extruder Motor (A1 Series)|a1m,a1|motor
extruder|Filament Sensor (A1 Series)|a1m,a1|sensor|FAE010|6.14
extruder|Filament Sensor Base (A1 Series)|a1m,a1|sensor
extruder|Toolhead Block (A1 Series)|a1m,a1|toolhead
extruder|Hardened Extruder Gear Assembly (X1/P1)|XP|gear|FAE015||u|Für X1E nur prüfen: X1E hat abweichende Hotend-/Extruderanschlüsse.
extruder|Extruder Unit X1 / X1C|x1c|extruder|||u
extruder|Extruder Unit P1|P1|extruder|||u
extruder|Extruder Unit (H2)|H2|extruder|||u
extruder|Extruder Unit (P2S/X2D)|P2X2|extruder|||u
extruder|Filament Cutter Blades, 3 pcs (X1/P1/A1/H2S)|XP,a1,h2s|cutter|FAC034
extruder|Filament Cutter Lever (A1 Series)|a1m,a1|cutter||3.99
extruder|Filament Cutter Lever A2L|a2l|cutter
extruder|Filament Cutter Lever P2S|p2s|cutter|FAC168
extruder|Filament Cutter Stopper H2S|h2s|cutter|FAC148-V1
extruder|Cutting Upgrade Kit (H2 Series / A2L)|H2,a2l|cutter|SC006
toolhead|Toolhead Front Cover (A1 Series)|a1m,a1|toolhead
toolhead|Toolhead Rear Housing (A1 Series)|a1m,a1|toolhead
toolhead|Toolhead Board (A1 Series)|a1m,a1|board
toolhead|Toolhead Front Cover H2S|h2s|toolhead|FAE029
toolhead|Toolhead Rear Cover H2S|h2s|toolhead|FAE030
toolhead|Front Cover H2S|h2s|toolhead|FAS065
toolhead|Front Cover H2C|h2c|toolhead|FAS084
toolhead|Extruder Interface Board V9 / TH Board V9 (X1)|x1c|board|||u|Nicht für X1E.
toolhead|Nozzle Wiper, 3 pcs (X1/P1)|XP|wiper|FAW001
toolhead|Heatbed Nozzle Wiper A1|a1|wiper||3.99
toolhead|Heatbed Nozzle Wiper A1 mini|a1m|wiper||6.99
toolhead|Nozzle Wiping Pad (P2S/X2D)|P2X2|wiper
toolhead|Nozzle Wiping Pad (H2D/H2C)|h2d,h2c|wiper
toolhead|Nozzle Eddy Sensor (H2 Series)|H2|sensor
cooling|Part Cooling Fan (A1 Series)|a1m,a1|fan||10.99
cooling|Part Cooling Fan H2S|h2s|fan|FAF020
cooling|Hotend Cooling Fan (A1 Series)|a1m,a1|fan|FAF007|a11.99
cooling|Hotend Cooling Fan X1|x1c|fan||13.99|u
cooling|Hotend Cooling Fan P1|P1|fan|FAF002-P||u
cooling|Auxiliary Part Cooling Fan (X1/P1)|XP|fan|FAF001-G|32.79
cooling|Chamber Temperature Regulator Fan (X1/P1)|x1c,p1p,p1s|fan|||| Nicht für X1E (laut Händlerangabe).
cooling|Control Board Fan (X1/P1)|XP|fan|FAF005-N|10.99|u
cooling|Hotend Air Duct H2|H2|duct|FAH027||u
cooling|Adaptive Airflow Assembly - Bambu Lab H3C|h3c|duct
cooling|Chamber Cooling Fan - Bambu Lab H3C|h3c|fan
cooling|Hotend Cooling Fan - Bambu Lab H3C|h3c|fan
cooling|Power Supply Cooling Fan - Bambu Lab H3C|h3c|fan
cooling|PrintTool Cooling Fan - Bambu Lab H3C|h3c|fan
cooling|Part Cooling Fan - Bambu Lab H3C|h3c|fan
hotend|Bambu Hotend - Bambu Lab H3C/P3C|h3c,p3c|hotend
hotend|Bambu Hotend for 2.85mm Filament - Bambu Lab H3C/P3C|h3c,p3c|nozzle
tubing|PTFE Tube Connector / Coupler (X1/P1)|XP|fitting|FAZ006
tubing|PTFE Tube Connector A1 mini|a1m|fitting
tubing|4-in-1 PTFE Adapter (X1/P1/A1/H2/X2D)|XP,a1,H2,x2d|fitting|||u
tubing|4-in-1 PTFE Adapter V2 (A2L)|a2l|fitting
tubing|PTFE Tube from AMS 2 Pro to H2|H2|tube
tubing|PTFE Tube, 4000 mm (cut to size)|ALLAMS|tube|FAT003
tubing|Screws Kit (A1 Series / AMS lite)|a1m,a1,amslite|screws
motion|X-Axis Assembly A1 mini|a1m|rod||57.99
motion|X Motor A1 mini|a1m|motor||25.99
motion|Z Motor A1 mini|a1m|motor||20.99
motion|Z-Axis Coupler A1 mini|a1m|rod||5.99
motion|Z-Axis Top Cover A1 mini|a1m|housing||3.99
motion|X/Y-Axis Pulley A1 mini|a1m|belt
motion|Y-Axis Tensioner A1 mini|a1m|belt|FAC028
motion|Y Belt A1|a1|belt||6.99
motion|Y Belt A1 mini|a1m|belt
motion|Baseplate A1 mini|a1m|housing
motion|Supportive Footpad A1|a1|foot||4.99
motion|XY Belt Tensioner (H2 Series)|H2|belt|FAB009
motion|XY Motor H2|H2|motor|FAM016||u
motion|XY Belt Tensioner with Pulley (X1/P1)|XP|belt|FAC033
motion|Motor Driver Pulley (X1/P1)|XP|gear|FAC057
motion|Idler Pulley (X1/P1)|XP|gear|FAC049
motion|Z-Axis Tensioner (X1/P1)|XP|belt|FAC052-V1
motion|Z Timing Belt Pulley (X1/P1)|XP|belt|FAB005
motion|X-Axis Carbon Rods Assembly (X1/P1)|XP|rod|FAC003||u
motion|Z Motor (X1/P1)|XP|motor|FAM003||u
electronics|Mainboard (MC Board) X1|X1|board|||u
electronics|Mainboard P1|P1|board|||u
electronics|Mainboard A1 mini|a1m|board|||u
electronics|Mainboard A1|a1|board|||u
electronics|Mainboard A2L|a2l|board|||u
electronics|Mainboard P2S/X2D|P2X2|board|||u
electronics|Mainboard H2|H2|board|||u
electronics|AC Board (X1/P1)|XP|board|DLB017
electronics|AC Board H2 (110 V)|H2|board|DLB030||u
electronics|Power Supply Unit|ALLP|psu|||u|Je Modell eigene Ausführung – Bestellnummer im Bambu-Store für dein Modell prüfen.
electronics|Touch Screen A1 mini|a1m|screen||25.99
electronics|Touch Screen A1|a1|screen
electronics|Touch Screen X1|X1|screen|DIS006|160
electronics|Screen P1|P1|screen|DIS002
electronics|Touch Screen H2|H2|screen|||u
electronics|Touch Screen P2S/X2D|P2X2|screen|||u
electronics|Screen FPC Cable (P2S/X2D)|P2X2|cable|CAB048
electronics|Live View Camera A1 mini|a1m|camera||31.99
electronics|Live View Camera A1|a1|camera||31.99
electronics|Camera Module X1/P1S|x1c,x1e,p1s|camera||a53.99|u
electronics|Camera Module H2|H2|camera|||u
electronics|Heatbed Sensor Unit (X1/P1P)|x1c,p1p|sensor|FAC005|5.99
electronics|Heatbed Signal Cable (X1/P1P)|x1c,p1p|cable
electronics|WiFi Antenna (P1 / A1 mini)|P1,a1m|cable
electronics|USB-C Cable A1 mini|a1m|cable||7.99
electronics|Logo LED Cable|XP|led|CAB013||u
heatbed|Heatbed Unit A1 mini|a1m|heatbed||41.99
heatbed|Heatbed Cable A1 mini|a1m|cable||6.99
heatbed|Heatbed Assembly A1|a1|heatbed||a41.99|u
heatbed|Heatbed Assembly X1|X1|heatbed|||u
heatbed|Heatbed Assembly P1|P1|heatbed|||u
heatbed|Heatbed Assembly H2|H2|heatbed|||u
heatbed|X1E Chamber Heater Unit|x1e|heater|FAC038
housing|Front Housing Assembly X1|x1c|housing|FAZ001
housing|Front Door Mounting Kit (P2S/X2D)|P2X2|door|FAS075
housing|Front Door Mounting Kit (X1/P1S)|x1c,p1s|door|FAS002-A1||u
housing|Spool Holder A1|a1|spool||9.99
housing|Spool Holder A1 mini|a1m|spool
housing|Enclosure Plastic Bottom Ring H2|H2|housing|FAS050||u
housing|Inner Lining Upper Cover H2|H2|housing|FAS051||u
housing|Power Socket H2|H2|socket|FAC097||u
ams|AMS Mainboard|ams|board|SAA024
ams|AMS 2 Pro Mainboard|ams2pro|board|DLB022
ams|AMS 2 Pro Power Board|ams2pro|board|DLB023
ams|AMS 2 Pro Driven Support Shaft Assembly|ams2pro|rod|SAA033
ams|AMS HT Heating Unit|amsht|heater|SAA052
ams|AMS HT Power Socket|amsht|socket|SAA057
ams|AMS HT PTFE Tube|amsht|tube|FAT011
ams|Bambu Bus Cable 6 pin (AMS 2 Pro / AMS HT)|ams2pro,amsht|cable|CAB035
ams|AMS Hub (X1/P1)|XP|ams||54.99
ams|AMS lite Spool Holder|amslite|spool|||u
consumable|Activated Carbon Air Filter (X1/P1S)|x1c,x1e,p1s|filter|AFL001
consumable|Glue Stick for Build Plate|ALLP|glue
consumable|Liquid Glue for Build Plate|ALLP|glue
consumable|Lubricant Grease|ALLP,ALLAMS|grease||4.99
consumable|Lubricant Oil|ALLP,ALLAMS|oil
consumable|Bambu Scraper|ALLP|scraper
upgrade|AMS 2 Pro Upgrade Kit|XP|ams
upgrade|P1P Enclosure Kit|p1p|housing
upgrade|Laser Module Upgrade Kit|H2|laser|||u
upgrade|Laser Protective Goggles|H2|goggles|||u
"""


SPARE_PART_CATS = [
    "plate",
    "hotend",
    "extruder",
    "toolhead",
    "cooling",
    "tubing",
    "motion",
    "electronics",
    "heatbed",
    "housing",
    "ams",
    "consumable",
    "upgrade",
]


def _spare_expand_models(tok: str) -> list:
    out = []
    for t_ in tok.split(","):
        t_ = t_.strip()
        for m in _SPARE_GROUPS.get(t_) or [t_]:
            if m in SPARE_MODEL_LABEL and m not in out:
                out.append(m)
    return out


# Anzeigenamen wie im Bambu-Lab-Store. Die IDs (und damit Bestaende) haengen weiter am Katalognamen.
# Nur Schreibweisen, die in Store-Seiten belegt sind; alles andere behaelt den Katalognamen.
# Die Zusaetze in Klammern (Groesse, Duese, Serie) stammen aus diesem Katalog, um Varianten zu unterscheiden.
def _spare_shop_names(name: str) -> dict:
    out = {}
    m = re.match(
        r"^(Textured PEI|Smooth PEI|Dual-Texture PEI|Engineering|Cool Plate SuperTack) (?:Plate )?(?!Pro)(.+)$", name
    )
    if m:
        kind, rest = m.group(1), m.group(2).replace("Plate ", "")
        base = {"Cool Plate SuperTack": "Bambu Cool Plate SuperTack"}.get(kind, "Bambu %s Plate" % kind)
        out["en"] = "%s (%s)" % (base, rest)
        if kind == "Textured PEI":
            out["de"] = "Bambu-strukturierte PEI-Platte (%s)" % rest
            out["es"] = "Plato PEI texturizado bambú (%s)" % rest
        return out
    m = re.match(
        r"^(High Flow )?Hotend, (Stainless Steel Nozzle|Hardened Steel Nozzle|Hardened Steel) ([\d.]+) mm \((.+)\)$",
        name,
    )
    if m:
        high, mat, size, ser = m.groups()
        series = {"A1 Series": "A1/A2", "P1": "P1 Series", "X1": "X1C", "H2/P2S/X2D": "H2/P2S/X2D"}.get(ser)
        if series:
            out["en"] = "Bambu %sHotend - %s (%s mm, %s)" % (high or "", series, size, mat.replace(" Nozzle", ""))
        return out
    if name in _SPARE_STORE_EN:
        out["en"] = _SPARE_STORE_EN[name]
    if name in _SPARE_STORE_DE:
        out["de"] = _SPARE_STORE_DE[name]
    return out


_SPARE_STORE_EN = {
    "Hotend Heating Assembly (A1 Series)": "Hotend Heating Assembly - A1 Series",
    "Hotend Heating Assembly H2D": "Hotend Heating Assembly - H2D and H2C",
    "Hotend Heating Assembly P2S": "Hotend Heating Assembly - P2S",
    "Hotend Silicone Sock (A1 Series)": "Silicone Sock for Hotend (A1 Series)",
    "Hotend Silicone Sock (H2D/H2S/H2C)": "Silicone Sock for Hotend (H2D/H2S/H2C)",
    "Hotend Silicone Sock (P2S/X2D)": "Silicone Sock for Hotend (P2S/X2D)",
    "Hotend Silicone Sock (X1/P1)": "Silicone Sock for Hotend (X1/P1)",
    "Extruder Unit (A1 Series)": "Extruder Unit - A1 Series",
    "Extruder Motor (A1 Series)": "Extruder Motor - A1 Series",
    "Extruder Gear Assembly (A2L)": "Extruder Gear Assembly - A2L",
    "Hardened Extruder Gear Assembly (X1/P1)": "Hardened Steel Extruder Gear Assembly",
    "Extruder Unit X1 / X1C": "Hardened Steel Extruder Unit - X1C",
    "Filament Cutter Lever (A1 Series)": "Filament Cutter Lever - A1 Series",
    "Filament Cutter Lever A2L": "Filament Cutter Lever - A2L",
    "Filament Cutter Blades, 3 pcs (X1/P1/A1/H2S)": "Replacement Filament Cutter",
    "Hotend Cooling Fan (A1 Series)": "Hotend Cooling Fan - A1 Series",
    "Hotend Cooling Fan X1": "Cooling Fan for Hotend - X1C",
    "Hotend Cooling Fan P1": "Cooling Fan for Hotend - P1 Series",
    "Auxiliary Part Cooling Fan (X1/P1)": "Auxiliary Part Cooling Fan",
    "Chamber Temperature Regulator Fan (X1/P1)": "Chamber Temperature Regulator Fan",
    "Control Board Fan (X1/P1)": "Control Board Fan",
    "4-in-1 PTFE Adapter (X1/P1/A1/H2/X2D)": "Bambu 4-in-1 PTFE Adapter",
    "PTFE Tube, 4000 mm (cut to size)": "PTFE Tubes (4000 mm)",
    "Screws Kit (A1 Series / AMS lite)": "Screws Kit - A1 Series and AMS lite",
    "X-Axis Assembly A1 mini": "X-Axis Assembly - A1 mini",
    "Z-Axis Coupler A1 mini": "Z-Axis Coupler - A1 mini",
    "Z-Axis Top Cover A1 mini": "Z-Axis Top Cover - A1 mini",
    "X/Y-Axis Pulley A1 mini": "XY-Axis Pulley - A1 mini",
    "Y-Axis Tensioner A1 mini": "Y-Axis Tensioner - A1 mini",
    "Y Belt A1": "Y Belt - A1",
    "Y Belt A1 mini": "Y Belt - A1 mini",
    "Baseplate A1 mini": "Baseplate - A1 mini",
    "Supportive Footpad A1": "Supportive Footpad - A1",
    "Spool Holder A1": "Spool Holder - A1",
    "Heatbed Cable A1 mini": "Heatbed Cable - A1 mini",
    "Heatbed Unit A1 mini": "Heatbed Unit - A1 mini",
    "Heatbed Nozzle Wiper A1 mini": "Heatbed Nozzle Wiper - A1 mini",
    "Heatbed Nozzle Wiper A1": "Heatbed Nozzle Wiper - A1/A2L",
    "Touch Screen A1 mini": "Touch Screen - A1 mini",
    "Touch Screen A1": "Touch Screen - A1/A2L",
    "Live View Camera A1 mini": "Live View Camera - A1 mini",
    "Live View Camera A1": "Live View Camera - A1",
    "USB-C Cable A1 mini": "Bambu USB-C Cable - A1 mini",
    "Glue Stick for Build Plate": "Glue Stick",
    "Liquid Glue for Build Plate": "Liquid Glue",
}


_SPARE_STORE_DE = {
    "Hotend Cooling Fan X1": "Lüfter für Hotend - X1-Serie",
    "Hotend Cooling Fan P1": "Lüfter für Hotend - P1-Serie",
    "Bambu Hotend for 2.85mm Filament - Bambu Lab H3C/P3C": "Bambu Hotend für 2.85mm Filament - Bambu Lab H3C/P3C",
}


# Ersatzteilnamen und -hinweise in allen Oberflaechensprachen
_SP_TR = {
    "Mainboard (MC Board) X1": (
        "Hauptplatine (MC-Board) X1",
        "Carte mère (carte MC) X1",
        "Placa base (placa MC) X1",
        "主板（MC 板）X1",
        "メイン基板（MCボード）X1",
        "Ana kart (MC kartı) X1",
    ),
    "4-in-1 PTFE Adapter": (
        "4-in-1-PTFE-Adapter",
        "Adaptateur PTFE 4 en 1",
        "Adaptador PTFE 4 en 1",
        "四合一 PTFE 接头",
        "4-in-1 PTFEアダプター",
        "4'ü 1 arada PTFE adaptörü",
    ),
    "4-in-1 PTFE Adapter V2": (
        "4-in-1-PTFE-Adapter V2",
        "Adaptateur PTFE 4 en 1 V2",
        "Adaptador PTFE 4 en 1 V2",
        "四合一 PTFE 接头 V2",
        "4-in-1 PTFEアダプター V2",
        "4'ü 1 arada PTFE adaptörü V2",
    ),
    "AC Board": ("Netzplatine (AC)", "Carte d'alimentation AC", "Placa de CA", "交流电源板", "AC基板", "AC kartı"),
    "AMS 2 Pro Driven Support Shaft Assembly": (
        "AMS 2 Pro angetriebene Stützwelle",
        "Ensemble arbre de support entraîné AMS 2 Pro",
        "Conjunto de eje de apoyo motriz AMS 2 Pro",
        "AMS 2 Pro 主动支撑轴组件",
        "AMS 2 Pro 駆動サポートシャフト一式",
        "AMS 2 Pro tahrikli destek mili takımı",
    ),
    "AMS 2 Pro Mainboard": (
        "AMS 2 Pro Hauptplatine",
        "Carte mère AMS 2 Pro",
        "Placa base AMS 2 Pro",
        "AMS 2 Pro 主板",
        "AMS 2 Pro メイン基板",
        "AMS 2 Pro ana kartı",
    ),
    "AMS 2 Pro Power Board": (
        "AMS 2 Pro Stromversorgungsplatine",
        "Carte d'alimentation AMS 2 Pro",
        "Placa de alimentación AMS 2 Pro",
        "AMS 2 Pro 电源板",
        "AMS 2 Pro 電源基板",
        "AMS 2 Pro güç kartı",
    ),
    "AMS 2 Pro Upgrade Kit": (
        "AMS 2 Pro Upgrade-Kit",
        "Kit de mise à niveau AMS 2 Pro",
        "Kit de actualización AMS 2 Pro",
        "AMS 2 Pro 升级套件",
        "AMS 2 Pro アップグレードキット",
        "AMS 2 Pro yükseltme kiti",
    ),
    "AMS HT Heating Unit": (
        "AMS HT Heizeinheit",
        "Unité de chauffe AMS HT",
        "Unidad calefactora AMS HT",
        "AMS HT 加热单元",
        "AMS HT 加熱ユニット",
        "AMS HT ısıtma ünitesi",
    ),
    "AMS HT PTFE Tube": (
        "AMS HT PTFE-Schlauch",
        "Tube PTFE AMS HT",
        "Tubo PTFE AMS HT",
        "AMS HT PTFE 管",
        "AMS HT PTFEチューブ",
        "AMS HT PTFE hortumu",
    ),
    "AMS HT Power Socket": (
        "AMS HT Netzbuchse",
        "Prise d'alimentation AMS HT",
        "Toma de corriente AMS HT",
        "AMS HT 电源插座",
        "AMS HT 電源ソケット",
        "AMS HT güç soketi",
    ),
    "AMS Hub": ("AMS-Hub", "Hub AMS", "Hub AMS", "AMS 集线器", "AMSハブ", "AMS hub"),
    "AMS Mainboard": (
        "AMS-Hauptplatine",
        "Carte mère AMS",
        "Placa base AMS",
        "AMS 主板",
        "AMS メイン基板",
        "AMS ana kartı",
    ),
    "AMS lite Spool Holder": (
        "AMS lite Spulenhalter",
        "Porte-bobine AMS lite",
        "Portabobinas AMS lite",
        "AMS lite 料盘架",
        "AMS lite スプールホルダー",
        "AMS lite makara tutucu",
    ),
    "Activated Carbon Air Filter": (
        "Aktivkohle-Luftfilter",
        "Filtre à air au charbon actif",
        "Filtro de aire de carbón activo",
        "活性炭空气滤芯",
        "活性炭エアフィルター",
        "Aktif karbon hava filtresi",
    ),
    "Adaptive Airflow Assembly": (
        "Adaptive Luftführung",
        "Ensemble de flux d'air adaptatif",
        "Conjunto de flujo de aire adaptativo",
        "自适应风道组件",
        "アダプティブエアフロー一式",
        "Uyarlanabilir hava akışı takımı",
    ),
    "Auxiliary Part Cooling Fan": (
        "Zusatz-Bauteillüfter",
        "Ventilateur auxiliaire de refroidissement",
        "Ventilador auxiliar de pieza",
        "辅助部件冷却风扇",
        "補助パーツ冷却ファン",
        "Yardımcı parça soğutma fanı",
    ),
    "Bambu Bus Cable 6 pin": (
        "Bambu-Bus-Kabel 6-polig",
        "Câble Bambu Bus 6 broches",
        "Cable Bambu Bus de 6 pines",
        "Bambu 总线线缆 6 针",
        "Bambu Busケーブル 6ピン",
        "Bambu Bus kablosu 6 pin",
    ),
    "Bambu Hotend": (
        "Bambu Hotend",
        "Hotend Bambu",
        "Hotend Bambu",
        "Bambu 热端",
        "Bambu ホットエンド",
        "Bambu hotend",
    ),
    "Bambu Hotend for 2.85mm Filament": (
        "Bambu Hotend für 2,85-mm-Filament",
        "Hotend Bambu pour filament 2,85 mm",
        "Hotend Bambu para filamento de 2,85 mm",
        "2.85 mm 耗材用 Bambu 热端",
        "2.85mmフィラメント用 Bambu ホットエンド",
        "2,85 mm filament için Bambu hotend",
    ),
    "Bambu Scraper": (
        "Bambu Spachtel",
        "Spatule Bambu",
        "Espátula Bambu",
        "Bambu 铲刀",
        "Bambu スクレーパー",
        "Bambu spatula",
    ),
    "Baseplate": ("Grundplatte", "Plaque de base", "Placa base inferior", "底板", "ベースプレート", "Taban plakası"),
    "Camera Module": (
        "Kameramodul",
        "Module caméra",
        "Módulo de cámara",
        "摄像头模组",
        "カメラモジュール",
        "Kamera modülü",
    ),
    "Camera Module X1/P1S": (
        "Kameramodul X1/P1S",
        "Module caméra X1/P1S",
        "Módulo de cámara X1/P1S",
        "摄像头模组 X1/P1S",
        "カメラモジュール X1/P1S",
        "Kamera modülü X1/P1S",
    ),
    "Chamber Cooling Fan": (
        "Bauraum-Kühllüfter",
        "Ventilateur de refroidissement de chambre",
        "Ventilador de refrigeración de cámara",
        "腔体冷却风扇",
        "庫内冷却ファン",
        "Hazne soğutma fanı",
    ),
    "Chamber Temperature Regulator Fan": (
        "Bauraum-Temperaturlüfter",
        "Ventilateur de régulation de température de chambre",
        "Ventilador regulador de temperatura de cámara",
        "腔温调节风扇",
        "庫内温度調整ファン",
        "Hazne sıcaklık ayar fanı",
    ),
    "Complete Hotend Assembly": (
        "Komplettes Hotend",
        "Hotend complet",
        "Hotend completo",
        "完整热端组件",
        "ホットエンド一式",
        "Komple hotend",
    ),
    "Control Board Fan": (
        "Steuerplatinen-Lüfter",
        "Ventilateur de carte de contrôle",
        "Ventilador de la placa de control",
        "控制板风扇",
        "制御基板ファン",
        "Kontrol kartı fanı",
    ),
    "Cutting Upgrade Kit": (
        "Schneid-Upgrade-Kit",
        "Kit de mise à niveau de découpe",
        "Kit de actualización de corte",
        "切割升级套件",
        "カットアップグレードキット",
        "Kesim yükseltme kiti",
    ),
    "Enclosure Plastic Bottom Ring": (
        "Unterer Gehäusering (Kunststoff)",
        "Anneau inférieur plastique du caisson",
        "Aro inferior de plástico de la carcasa",
        "外壳塑料底圈",
        "筐体下部樹脂リング",
        "Kasa plastik alt çerçevesi",
    ),
    "Extruder Gear Assembly": (
        "Extruder-Zahnradsatz",
        "Ensemble d'engrenages d'extrudeur",
        "Conjunto de engranajes del extrusor",
        "挤出机齿轮组件",
        "エクストルーダーギア一式",
        "Ekstruder dişli takımı",
    ),
    "Extruder Interface Board V9 / TH Board V9": (
        "Extruder-Schnittstellenplatine V9 / TH-Platine V9",
        "Carte d'interface extrudeur V9 / carte TH V9",
        "Placa de interfaz del extrusor V9 / placa TH V9",
        "挤出机接口板 V9 / TH 板 V9",
        "エクストルーダーIF基板 V9 / TH基板 V9",
        "Ekstruder arayüz kartı V9 / TH kartı V9",
    ),
    "Extruder Motor": (
        "Extrudermotor",
        "Moteur d'extrudeur",
        "Motor del extrusor",
        "挤出电机",
        "エクストルーダーモーター",
        "Ekstruder motoru",
    ),
    "Extruder Unit": (
        "Extrudereinheit",
        "Unité d'extrusion",
        "Unidad extrusora",
        "挤出机单元",
        "エクストルーダーユニット",
        "Ekstruder ünitesi",
    ),
    "Filament Cutter Blades, 3 pcs": (
        "Filamentschneider-Klingen, 3 Stück",
        "Lames de coupe-filament, 3 pièces",
        "Cuchillas del cortador de filamento, 3 uds.",
        "切料刀片（3 片）",
        "フィラメントカッター刃 3枚",
        "Filament kesici bıçakları, 3 adet",
    ),
    "Filament Cutter Lever": (
        "Filamentschneider-Hebel",
        "Levier du coupe-filament",
        "Palanca del cortador de filamento",
        "切料杆",
        "カッターレバー",
        "Filament kesici kolu",
    ),
    "Filament Cutter Stopper": (
        "Filamentschneider-Anschlag",
        "Butée du coupe-filament",
        "Tope del cortador de filamento",
        "切料挡块",
        "カッターストッパー",
        "Filament kesici dayanağı",
    ),
    "Filament Sensor": (
        "Filamentsensor",
        "Capteur de filament",
        "Sensor de filamento",
        "耗材传感器",
        "フィラメントセンサー",
        "Filament sensörü",
    ),
    "Filament Sensor Base": (
        "Filamentsensor-Sockel",
        "Support du capteur de filament",
        "Base del sensor de filamento",
        "耗材传感器底座",
        "フィラメントセンサーベース",
        "Filament sensörü yuvası",
    ),
    "Front Cover": ("Frontabdeckung", "Capot avant", "Cubierta frontal", "前盖", "フロントカバー", "Ön kapak"),
    "Front Door Mounting Kit": (
        "Montagesatz Fronttür",
        "Kit de fixation de porte avant",
        "Kit de montaje de la puerta frontal",
        "前门安装套件",
        "フロントドア取付キット",
        "Ön kapı montaj kiti",
    ),
    "Front Housing Assembly": (
        "Vorderes Gehäuseteil",
        "Ensemble boîtier avant",
        "Conjunto de carcasa frontal",
        "前壳组件",
        "フロントハウジング一式",
        "Ön gövde takımı",
    ),
    "Glass Cover Plate": (
        "Glasdeckel",
        "Couvercle en verre",
        "Tapa de cristal",
        "玻璃顶盖",
        "ガラストップカバー",
        "Cam üst kapak",
    ),
    "Glass Cover Plate X1/P1": (
        "Glasdeckel X1/P1",
        "Couvercle en verre X1/P1",
        "Tapa de cristal X1/P1",
        "玻璃顶盖 X1/P1",
        "ガラストップカバー X1/P1",
        "Cam üst kapak X1/P1",
    ),
    "Glue Stick for Build Plate": (
        "Klebestift für die Druckplatte",
        "Bâton de colle pour plateau",
        "Barra de pegamento para la placa",
        "打印板固体胶",
        "ビルドプレート用スティックのり",
        "Tabla için stick yapıştırıcı",
    ),
    "Hardened Extruder Gear Assembly": (
        "Gehärteter Extruder-Zahnradsatz",
        "Ensemble d'engrenages d'extrudeur trempés",
        "Conjunto de engranajes de extrusor endurecidos",
        "硬化钢挤出齿轮组件",
        "硬化鋼エクストルーダーギア一式",
        "Sertleştirilmiş ekstruder dişli takımı",
    ),
    "Heatbed Assembly": (
        "Heizbett komplett",
        "Ensemble plateau chauffant",
        "Conjunto de cama caliente",
        "热床组件",
        "ヒートベッド一式",
        "Isıtmalı tabla takımı",
    ),
    "Heatbed Cable": (
        "Heizbettkabel",
        "Câble du plateau chauffant",
        "Cable de la cama caliente",
        "热床线缆",
        "ヒートベッドケーブル",
        "Isıtmalı tabla kablosu",
    ),
    "Heatbed Nozzle Wiper": (
        "Düsenabstreifer am Heizbett",
        "Essuie-buse du plateau",
        "Limpiador de boquilla de la cama",
        "热床擦嘴片",
        "ベッド側ノズルワイパー",
        "Tabla nozul silici",
    ),
    "Heatbed Sensor Unit": (
        "Heizbett-Sensoreinheit",
        "Capteur du plateau chauffant",
        "Unidad sensora de la cama",
        "热床传感器单元",
        "ヒートベッドセンサー",
        "Tabla sensör ünitesi",
    ),
    "Heatbed Signal Cable": (
        "Heizbett-Signalkabel",
        "Câble de signal du plateau",
        "Cable de señal de la cama",
        "热床信号线",
        "ベッド信号ケーブル",
        "Tabla sinyal kablosu",
    ),
    "Heatbed Unit": (
        "Heizbetteinheit",
        "Unité plateau chauffant",
        "Unidad de cama caliente",
        "热床单元",
        "ヒートベッドユニット",
        "Isıtmalı tabla ünitesi",
    ),
    "Hotend Air Duct": (
        "Hotend-Luftkanal",
        "Conduit d'air du hotend",
        "Conducto de aire del hotend",
        "热端风道",
        "ホットエンドエアダクト",
        "Hotend hava kanalı",
    ),
    "Hotend Cooling Fan": (
        "Hotend-Lüfter",
        "Ventilateur du hotend",
        "Ventilador del hotend",
        "热端冷却风扇",
        "ホットエンド冷却ファン",
        "Hotend soğutma fanı",
    ),
    "Hotend Heater Cartridge": (
        "Hotend-Heizpatrone",
        "Cartouche chauffante du hotend",
        "Cartucho calefactor del hotend",
        "热端加热棒",
        "ホットエンドヒーターカートリッジ",
        "Hotend ısıtıcı kartuşu",
    ),
    "Hotend Heating Assembly": (
        "Hotend-Heizeinheit",
        "Bloc chauffant du hotend",
        "Conjunto calefactor del hotend",
        "热端加热组件",
        "ホットエンド加熱部",
        "Hotend ısıtıcı grubu",
    ),
    "Hotend Silicone Sock": (
        "Silikonsocke für Hotend",
        "Chaussette silicone pour hotend",
        "Funda de silicona para hotend",
        "热端硅胶套",
        "ホットエンド用シリコンソック",
        "Hotend silikon kılıfı",
    ),
    "Hotend Thermistor": (
        "Hotend-Thermistor",
        "Thermistance du hotend",
        "Termistor del hotend",
        "热端热敏电阻",
        "ホットエンドサーミスター",
        "Hotend termistörü",
    ),
    "Idler Pulley": (
        "Umlenkrolle",
        "Poulie folle",
        "Polea tensora libre",
        "惰轮",
        "アイドラープーリー",
        "Avara kasnak",
    ),
    "Inner Lining Upper Cover": (
        "Obere Innenverkleidung",
        "Habillage intérieur supérieur",
        "Cubierta superior del revestimiento interior",
        "内衬上盖",
        "内張り上部カバー",
        "İç kaplama üst kapağı",
    ),
    "Laser Module Upgrade Kit": (
        "Lasermodul-Upgrade-Kit",
        "Kit de mise à niveau module laser",
        "Kit de actualización de módulo láser",
        "激光模块升级套件",
        "レーザーモジュールアップグレードキット",
        "Lazer modülü yükseltme kiti",
    ),
    "Laser Protective Goggles": (
        "Laserschutzbrille",
        "Lunettes de protection laser",
        "Gafas de protección láser",
        "激光防护眼镜",
        "レーザー保護メガネ",
        "Lazer koruyucu gözlük",
    ),
    "Liquid Glue for Build Plate": (
        "Flüssigkleber für die Druckplatte",
        "Colle liquide pour plateau",
        "Pegamento líquido para la placa",
        "打印板液体胶",
        "ビルドプレート用液体のり",
        "Tabla için sıvı yapıştırıcı",
    ),
    "Live View Camera": (
        "Live-View-Kamera",
        "Caméra Live View",
        "Cámara Live View",
        "实时监控摄像头",
        "ライブビューカメラ",
        "Canlı izleme kamerası",
    ),
    "Logo LED Cable": (
        "Kabel für Logo-LED",
        "Câble LED du logo",
        "Cable del LED del logo",
        "标志 LED 线缆",
        "ロゴLEDケーブル",
        "Logo LED kablosu",
    ),
    "Lubricant Grease": ("Schmierfett", "Graisse lubrifiante", "Grasa lubricante", "润滑脂", "潤滑グリス", "Gres yağı"),
    "Lubricant Oil": ("Schmieröl", "Huile lubrifiante", "Aceite lubricante", "润滑油", "潤滑油", "Yağlama yağı"),
    "Mainboard": ("Hauptplatine", "Carte mère", "Placa base", "主板", "メイン基板", "Ana kart"),
    "Motor Driver Pulley": (
        "Motor-Antriebsrolle",
        "Poulie motrice",
        "Polea motriz del motor",
        "电机主动轮",
        "モーター駆動プーリー",
        "Motor tahrik kasnağı",
    ),
    "Nozzle Eddy Sensor": (
        "Wirbelstromsensor der Düse",
        "Capteur à courants de Foucault de buse",
        "Sensor de corrientes de Foucault de la boquilla",
        "喷嘴涡流传感器",
        "ノズル渦電流センサー",
        "Nozul girdap akımı sensörü",
    ),
    "Nozzle Wiper, 3 pcs": (
        "Düsenabstreifer, 3 Stück",
        "Essuie-buses, 3 pièces",
        "Limpiadores de boquilla, 3 uds.",
        "喷嘴擦拭片（3 片）",
        "ノズルワイパー 3個",
        "Nozul silici, 3 adet",
    ),
    "Nozzle Wiping Pad": (
        "Düsen-Reinigungspad",
        "Tampon de nettoyage de buse",
        "Almohadilla limpiaboquillas",
        "喷嘴擦拭垫",
        "ノズルクリーニングパッド",
        "Nozul temizleme pedi",
    ),
    "P1P Enclosure Kit": (
        "P1P Gehäuse-Kit",
        "Kit caisson P1P",
        "Kit de cerramiento P1P",
        "P1P 外壳套件",
        "P1P エンクロージャーキット",
        "P1P kabin kiti",
    ),
    "PTFE Tube Connector": (
        "PTFE-Schlauchverbinder",
        "Raccord de tube PTFE",
        "Conector de tubo PTFE",
        "PTFE 管接头",
        "PTFEチューブコネクター",
        "PTFE hortum bağlantısı",
    ),
    "PTFE Tube Connector / Coupler": (
        "PTFE-Schlauchverbinder / Kupplung",
        "Raccord / coupleur de tube PTFE",
        "Conector / acoplador de tubo PTFE",
        "PTFE 管接头 / 连接器",
        "PTFEチューブコネクター / カプラー",
        "PTFE hortum bağlantısı / kaplini",
    ),
    "PTFE Tube from AMS 2 Pro to H2": (
        "PTFE-Schlauch von AMS 2 Pro zum H2",
        "Tube PTFE de l'AMS 2 Pro vers H2",
        "Tubo PTFE de AMS 2 Pro a H2",
        "AMS 2 Pro 到 H2 的 PTFE 管",
        "AMS 2 ProからH2へのPTFEチューブ",
        "AMS 2 Pro'dan H2'ye PTFE hortum",
    ),
    "PTFE Tube, 4000 mm": (
        "PTFE-Schlauch, 4000 mm",
        "Tube PTFE, 4000 mm",
        "Tubo PTFE, 4000 mm",
        "PTFE 管 4000 mm",
        "PTFEチューブ 4000 mm",
        "PTFE hortum, 4000 mm",
    ),
    "Part Cooling Fan": (
        "Bauteillüfter",
        "Ventilateur de refroidissement des pièces",
        "Ventilador de refrigeración de pieza",
        "部件冷却风扇",
        "パーツ冷却ファン",
        "Parça soğutma fanı",
    ),
    "Power Socket": (
        "Netzbuchse",
        "Prise d'alimentation",
        "Toma de corriente",
        "电源插座",
        "電源ソケット",
        "Güç soketi",
    ),
    "Power Supply Cooling Fan": (
        "Netzteillüfter",
        "Ventilateur d'alimentation",
        "Ventilador de la fuente",
        "电源散热风扇",
        "電源冷却ファン",
        "Güç kaynağı fanı",
    ),
    "Power Supply Unit": (
        "Netzteil",
        "Bloc d'alimentation",
        "Fuente de alimentación",
        "电源",
        "電源ユニット",
        "Güç kaynağı",
    ),
    "PrintTool Cooling Fan": (
        "PrintTool-Lüfter",
        "Ventilateur PrintTool",
        "Ventilador PrintTool",
        "打印工具冷却风扇",
        "PrintTool冷却ファン",
        "PrintTool soğutma fanı",
    ),
    "Screen": ("Bildschirm", "Écran", "Pantalla", "屏幕", "画面", "Ekran"),
    "Screen FPC Cable": (
        "FPC-Kabel für Bildschirm",
        "Câble FPC d'écran",
        "Cable FPC de pantalla",
        "屏幕 FPC 排线",
        "画面FPCケーブル",
        "Ekran FPC kablosu",
    ),
    "Screws Kit": ("Schraubensatz", "Kit de vis", "Kit de tornillos", "螺丝套件", "ネジセット", "Vida seti"),
    "Silicone Sock for Induction Hotend": (
        "Silikonsocke für Induktions-Hotend",
        "Chaussette silicone pour hotend à induction",
        "Funda de silicona para hotend de inducción",
        "感应热端硅胶套",
        "IHホットエンド用シリコンソック",
        "İndüksiyon hotend silikon kılıfı",
    ),
    "Spool Holder": ("Spulenhalter", "Porte-bobine", "Portabobinas", "料盘架", "スプールホルダー", "Makara tutucu"),
    "Supportive Footpad": (
        "Stützfuß",
        "Patin de soutien",
        "Pata de apoyo",
        "支撑脚垫",
        "サポートフットパッド",
        "Destek ayağı",
    ),
    "Toolhead Block": (
        "Werkzeugkopf-Block",
        "Bloc de tête d'outil",
        "Bloque del cabezal",
        "工具头主体",
        "ツールヘッドブロック",
        "Baskı kafası bloğu",
    ),
    "Toolhead Board": (
        "Werkzeugkopf-Platine",
        "Carte de tête d'outil",
        "Placa del cabezal",
        "工具头板",
        "ツールヘッド基板",
        "Baskı kafası kartı",
    ),
    "Toolhead Front Cover": (
        "Werkzeugkopf-Frontabdeckung",
        "Capot avant de tête d'outil",
        "Cubierta frontal del cabezal",
        "工具头前盖",
        "ツールヘッド前カバー",
        "Baskı kafası ön kapağı",
    ),
    "Toolhead Rear Cover": (
        "Werkzeugkopf-Rückabdeckung",
        "Capot arrière de tête d'outil",
        "Cubierta trasera del cabezal",
        "工具头后盖",
        "ツールヘッド後カバー",
        "Baskı kafası arka kapağı",
    ),
    "Toolhead Rear Housing": (
        "Hinteres Werkzeugkopf-Gehäuse",
        "Boîtier arrière de tête d'outil",
        "Carcasa trasera del cabezal",
        "工具头后壳",
        "ツールヘッド後部ハウジング",
        "Baskı kafası arka gövdesi",
    ),
    "Touch Screen": (
        "Touchscreen",
        "Écran tactile",
        "Pantalla táctil",
        "触摸屏",
        "タッチスクリーン",
        "Dokunmatik ekran",
    ),
    "USB-C Cable": ("USB-C-Kabel", "Câble USB-C", "Cable USB-C", "USB-C 线缆", "USB-Cケーブル", "USB-C kablosu"),
    "WiFi Antenna": ("WLAN-Antenne", "Antenne Wi-Fi", "Antena wifi", "Wi-Fi 天线", "Wi-Fiアンテナ", "Wi-Fi anteni"),
    "X Motor": ("X-Motor", "Moteur X", "Motor X", "X 轴电机", "X軸モーター", "X motoru"),
    "X-Axis Assembly": (
        "X-Achsen-Baugruppe",
        "Ensemble axe X",
        "Conjunto del eje X",
        "X 轴组件",
        "X軸一式",
        "X ekseni takımı",
    ),
    "X-Axis Carbon Rods Assembly": (
        "X-Achse mit Carbonstangen",
        "Ensemble tiges carbone axe X",
        "Conjunto de varillas de carbono del eje X",
        "X 轴碳杆组件",
        "X軸カーボンロッド一式",
        "X ekseni karbon mil takımı",
    ),
    "X/Y-Axis Pulley": (
        "Riemenrolle X/Y-Achse",
        "Poulie axe X/Y",
        "Polea del eje X/Y",
        "X/Y 轴带轮",
        "X/Y軸プーリー",
        "X/Y ekseni kasnağı",
    ),
    "X1E Chamber Heater Unit": (
        "X1E Bauraumheizung",
        "Unité de chauffage de chambre X1E",
        "Calefactor de cámara X1E",
        "X1E 腔体加热单元",
        "X1E 庫内ヒーター",
        "X1E hazne ısıtıcısı",
    ),
    "XY Belt Tensioner": (
        "XY-Riemenspanner",
        "Tendeur de courroie XY",
        "Tensor de correa XY",
        "XY 皮带张紧器",
        "XYベルトテンショナー",
        "XY kayış gergisi",
    ),
    "XY Belt Tensioner with Pulley": (
        "XY-Riemenspanner mit Rolle",
        "Tendeur de courroie XY avec poulie",
        "Tensor de correa XY con polea",
        "带轮 XY 皮带张紧器",
        "プーリー付きXYベルトテンショナー",
        "Kasnaklı XY kayış gergisi",
    ),
    "XY Motor": ("XY-Motor", "Moteur XY", "Motor XY", "XY 电机", "XYモーター", "XY motoru"),
    "Y Belt": ("Y-Riemen", "Courroie Y", "Correa Y", "Y 轴皮带", "Y軸ベルト", "Y kayışı"),
    "Y-Axis Tensioner": (
        "Y-Achsen-Spanner",
        "Tendeur axe Y",
        "Tensor del eje Y",
        "Y 轴张紧器",
        "Y軸テンショナー",
        "Y ekseni gergisi",
    ),
    "Z Motor": ("Z-Motor", "Moteur Z", "Motor Z", "Z 轴电机", "Z軸モーター", "Z motoru"),
    "Z Timing Belt Pulley": (
        "Z-Zahnriemenrolle",
        "Poulie de courroie crantée Z",
        "Polea de correa dentada Z",
        "Z 轴同步带轮",
        "Z軸タイミングプーリー",
        "Z triger kasnağı",
    ),
    "Z-Axis Coupler": (
        "Z-Achsen-Kupplung",
        "Accouplement axe Z",
        "Acoplador del eje Z",
        "Z 轴联轴器",
        "Z軸カップラー",
        "Z ekseni kaplini",
    ),
    "Z-Axis Tensioner": (
        "Z-Achsen-Spanner",
        "Tendeur axe Z",
        "Tensor del eje Z",
        "Z 轴张紧器",
        "Z軸テンショナー",
        "Z ekseni gergisi",
    ),
    "Z-Axis Top Cover": (
        "Obere Abdeckung Z-Achse",
        "Capot supérieur axe Z",
        "Tapa superior del eje Z",
        "Z 轴顶盖",
        "Z軸トップカバー",
        "Z ekseni üst kapağı",
    ),
    "Textured PEI Plate": (
        "Strukturierte PEI-Platte",
        "Plateau PEI texturé",
        "Placa PEI texturizada",
        "纹理 PEI 打印板",
        "テクスチャPEIプレート",
        "Dokulu PEI tabla",
    ),
    "Smooth PEI Plate": (
        "Glatte PEI-Platte",
        "Plateau PEI lisse",
        "Placa PEI lisa",
        "光面 PEI 打印板",
        "スムースPEIプレート",
        "Pürüzsüz PEI tabla",
    ),
    "Dual-Texture PEI Plate": (
        "Doppelseitige PEI-Platte (glatt/strukturiert)",
        "Plateau PEI double texture",
        "Placa PEI de doble textura",
        "双面纹理 PEI 打印板",
        "両面テクスチャPEIプレート",
        "Çift dokulu PEI tabla",
    ),
    "Engineering Plate": (
        "Engineering-Platte",
        "Plateau Engineering",
        "Placa de ingeniería",
        "工程打印板",
        "エンジニアリングプレート",
        "Mühendislik tablası",
    ),
    "High Temperature Plate": (
        "Hochtemperatur-Platte",
        "Plateau haute température",
        "Placa de alta temperatura",
        "高温打印板",
        "高温プレート",
        "Yüksek sıcaklık tablası",
    ),
    "Cool Plate SuperTack Pro": (
        "Cool Plate SuperTack Pro",
        "Plateau froid SuperTack Pro",
        "Placa fría SuperTack Pro",
        "SuperTack Pro 低温打印板",
        "SuperTack Pro クールプレート",
        "SuperTack Pro soğuk tabla",
    ),
    "Cool Plate SuperTack": (
        "Cool Plate SuperTack",
        "Plateau froid SuperTack",
        "Placa fría SuperTack",
        "SuperTack 低温打印板",
        "SuperTack クールプレート",
        "SuperTack soğuk tabla",
    ),
    "Cool Plate": ("Cool Plate", "Plateau froid", "Placa fría", "低温打印板", "クールプレート", "Soğuk tabla"),
    "3D Effect Plate": (
        "3D-Effekt-Platte",
        "Plateau à effet 3D",
        "Placa de efecto 3D",
        "3D 纹理打印板",
        "3Dエフェクトプレート",
        "3D efekt tablası",
    ),
}


# Reihenfolge: en, fr, es, zh, ja, tr (Schluessel ist der deutsche Hinweis)
_SP_NOTES = {
    "Beim H2C nur am linken (Lift-)Hotend.": (
        "On the H2C only for the left (lift) hotend.",
        "Sur la H2C, uniquement pour le hotend gauche (relevable).",
        "En la H2C, solo para el hotend izquierdo (elevable).",
        "H2C 上仅用于左侧（升降）热端。",
        "H2Cでは左（昇降）ホットエンドのみ。",
        "H2C'de yalnızca sol (kalkar) hotend için.",
    ),
    "Beim H2C nur am linken (Lift-)Hotend; H2D-Doppeldüse nur mit gleicher Düsenart und -größe.": (
        "On the H2C left (lift) hotend only; H2D dual nozzles need matching type and size.",
        "H2C : hotend gauche uniquement ; double buse H2D : même type et diamètre.",
        "H2C: solo hotend izquierdo; doble boquilla H2D: mismo tipo y tamaño.",
        "H2C 仅左热端；H2D 双喷嘴需类型和尺寸一致。",
        "H2Cは左のみ。H2Dのデュアルは同じ種類・径が必要。",
        "H2C'de yalnızca sol; H2D çift nozulda aynı tip ve çap gerekir.",
    ),
    "Nicht für X1E (laut Händlerangabe).": (
        "Not for X1E (according to the retailer).",
        "Pas pour X1E (selon le revendeur).",
        "No para X1E (según el distribuidor).",
        "不适用于 X1E（据经销商）。",
        "X1Eには非対応（販売店情報）。",
        "X1E için değil (satıcıya göre).",
    ),
    "A2L-Zuordnung (Bettgröße 330×320) laut Händlerseite, nicht von Bambu bestätigt.": (
        "A2L fit (bed 330×320) from a retailer page, not confirmed by Bambu.",
        "Compatibilité A2L (plateau 330×320) selon un revendeur, non confirmée par Bambu.",
        "Compatibilidad con A2L (cama 330×320) según un distribuidor, no confirmada por Bambu.",
        "A2L 适配（热床 330×320）来自经销商页面，Bambu 未确认。",
        "A2L対応（330×320）は販売店情報で、Bambu未確認。",
        "A2L uyumu (tabla 330×320) satıcı bilgisidir, Bambu onaylamadı.",
    ),
    'A2L-Zuordnung laut Händler-Verpackungsangabe "H2C/A2L".': (
        'A2L fit based on retailer packaging text "H2C/A2L".',
        "Compatibilité A2L selon l'emballage « H2C/A2L ».",
        "Compatibilidad con A2L según el envase «H2C/A2L».",
        "A2L 适配依据包装标注“H2C/A2L”。",
        "A2L対応はパッケージ表記「H2C/A2L」に基づく。",
        "A2L uyumu ambalajdaki “H2C/A2L” yazısına dayanır.",
    ),
    "Eigene P2S-Variante laut Händler. Ob die 256×256-Platten von A1/P1/X1 passen, ist nicht von Bambu bestätigt.": (
        "Separate P2S version according to the retailer. Bambu has not confirmed that 256×256 plates of A1/P1/X1 fit.",
        "Version P2S spécifique selon le revendeur. Compatibilité des plateaux 256×256 A1/P1/X1 non confirmée par Bambu.",
        "Versión propia para P2S según el distribuidor. Bambu no confirma que sirvan las placas 256×256 de A1/P1/X1.",
        "经销商称有 P2S 专用版。A1/P1/X1 的 256×256 板是否适用未经 Bambu 确认。",
        "販売店によるとP2S専用品。A1/P1/X1の256×256板が合うかはBambu未確認。",
        "Satıcıya göre P2S'ye özel. A1/P1/X1 256×256 tablaların uyduğu Bambu tarafından onaylanmadı.",
    ),
    "Eigener Aufbau, nicht mit dem X1C-Hotend austauschbar.": (
        "Different design, not interchangeable with the X1C hotend.",
        "Conception différente, non interchangeable avec le hotend X1C.",
        "Diseño propio, no intercambiable con el hotend X1C.",
        "结构不同，不能与 X1C 热端互换。",
        "独自構造。X1Cのホットエンドとは互換なし。",
        "Farklı yapı, X1C hotend ile değiştirilemez.",
    ),
    "Für X1E nur prüfen: X1E hat abweichende Hotend-/Extruderanschlüsse.": (
        "Check before using on X1E: its hotend/extruder connectors differ.",
        "À vérifier pour X1E : connecteurs hotend/extrudeur différents.",
        "Comprobar en X1E: conectores de hotend/extrusor distintos.",
        "用于 X1E 前请核对：热端/挤出机接口不同。",
        "X1Eは要確認：コネクターが異なる。",
        "X1E için kontrol edin: hotend/ekstruder soketleri farklı.",
    ),
    "Je Modell eigene Ausführung – Bestellnummer im Bambu-Store für dein Modell prüfen.": (
        "Separate version per model – check the order number for your model in the Bambu store.",
        "Version propre à chaque modèle : vérifiez la référence dans la boutique Bambu.",
        "Versión distinta por modelo: comprueba la referencia en la tienda Bambu.",
        "各型号版本不同，请在 Bambu 商城核对订购号。",
        "機種ごとに異なる。Bambuストアで品番を確認。",
        "Modele göre farklı: Bambu mağazasında sipariş numarasını kontrol edin.",
    ),
    "Nicht für X1E.": (
        "Not for X1E.",
        "Pas pour X1E.",
        "No para X1E.",
        "不适用于 X1E。",
        "X1Eには非対応。",
        "X1E için değil.",
    ),
    "Wolframkarbid-Düse. Beim H2C nur am linken (Lift-)Hotend.": (
        "Tungsten carbide nozzle. On the H2C only for the left (lift) hotend.",
        "Buse en carbure de tungstène. H2C : hotend gauche uniquement.",
        "Boquilla de carburo de tungsteno. H2C: solo hotend izquierdo.",
        "碳化钨喷嘴。H2C 上仅用于左侧热端。",
        "タングステンカーバイドノズル。H2Cは左のみ。",
        "Tungsten karbür nozul. H2C'de yalnızca sol hotend.",
    ),
}


_SP_LANGS = ("de", "fr", "es", "zh", "ja", "tr")


_SP_MODEL = (
    r"(?:A1 mini|A1 Series|A1/A2L|A1|A2L|X1 / X1C|X1/X1C|X1E|X1C|X1|P1P|P1S|P1|P2S/X2D|P2S|H2D/H2C|H2S|H2D|H2C|H2)"
)


_SP_HOTEND = {
    "de": (
        "Hotend",
        "High-Flow-",
        "Edelstahldüse",
        "gehärtete Stahldüse",
        "Wolframkarbid-Düse",
        "Induktions-Hotend (rechts)",
    ),
    "en": (
        "Hotend",
        "High Flow ",
        "stainless steel nozzle",
        "hardened steel nozzle",
        "tungsten carbide nozzle",
        "Induction Hotend (right)",
    ),
    "fr": (
        "Hotend",
        "High Flow ",
        "buse inox",
        "buse acier trempé",
        "buse carbure de tungstène",
        "Hotend à induction (droite)",
    ),
    "es": (
        "Hotend",
        "High Flow ",
        "boquilla inoxidable",
        "boquilla de acero endurecido",
        "boquilla de carburo de tungsteno",
        "Hotend de inducción (derecho)",
    ),
    "zh": ("热端", "高流量", "不锈钢喷嘴", "硬化钢喷嘴", "碳化钨喷嘴", "感应热端（右）"),
    "ja": (
        "ホットエンド",
        "高流量",
        "ステンレスノズル",
        "硬化鋼ノズル",
        "タングステンカーバイドノズル",
        "IHホットエンド（右）",
    ),
    "tr": (
        "Hotend",
        "Yüksek akışlı ",
        "paslanmaz nozul",
        "sertleştirilmiş çelik nozul",
        "tungsten karbür nozul",
        "İndüksiyon hotend (sağ)",
    ),
}


_SP_SERIES = {
    "de": "%s-Serie",
    "en": "%s Series",
    "fr": "série %s",
    "es": "serie %s",
    "zh": "%s 系列",
    "ja": "%sシリーズ",
    "tr": "%s serisi",
}


_SP_OLD = {
    "de": "älteres Modell",
    "en": "older model",
    "fr": "ancien modèle",
    "es": "modelo anterior",
    "zh": "旧款",
    "ja": "旧モデル",
    "tr": "eski model",
}


def _sp_model(text: str, lang: str) -> str:
    text = re.sub(r"\b(A1|A2|H2|P1|X1) Series\b", lambda m: _SP_SERIES[lang] % m.group(1), text)
    return text.replace("älteres Modell", _SP_OLD[lang]).replace(
        "cut to size",
        {
            "de": "zum Zuschneiden",
            "fr": "à couper",
            "es": "para cortar",
            "zh": "可裁切",
            "ja": "カットして使用",
            "tr": "kesilerek",
        }.get(lang, "cut to size"),
    )


def _sp_translate(name: str, lang: str):
    """Uebersetzter Teilename oder None."""
    w = _SP_HOTEND[lang]
    col = _SP_LANGS.index(lang) if lang in _SP_LANGS else None
    m = re.match(
        r"^(High Flow )?Hotend, (Stainless Steel|Hardened Steel|Tungsten Carbide)(?: Nozzle)? ([\d.]+) mm \((.+)\)$",
        name,
    )
    if m:
        high, mat, size, ser = m.groups()
        noz = w[{"Stainless Steel": 2, "Hardened Steel": 3, "Tungsten Carbide": 4}[mat]]
        return "%s%s, %s %s mm (%s)" % (w[1] if high else "", w[0], noz, size, _sp_model(ser, lang))
    m = re.match(r"^(High Flow )?Induction Hotend \(rechts\) ([\d.]+) mm(, Hardened Steel)? \((.+)\)$", name)
    if m:
        high, size, steel, ser = m.groups()
        return "%s%s %s mm%s (%s)" % (w[1] if high else "", w[5], size, ", " + w[3] if steel else "", ser)
    if col is None:
        return None
    if name in _SP_TR:
        return _SP_TR[name][col]
    for base in sorted(_SP_TR, key=len, reverse=True):
        if name.startswith(base + " "):
            rest = name[len(base) :].strip()
            if rest.startswith("- Bambu Lab "):
                return "%s - %s" % (_SP_TR[base][col], rest[2:])
            tokens = re.fullmatch(r"(%s)?\s*(?:\((.*)\))?" % _SP_MODEL, rest)
            size = re.fullmatch(r"(?:(%s) )?(\d+×\d+ mm)(?: \((.+)\))?" % _SP_MODEL, rest)
            if size:
                parts = [p for p in size.groups() if p]
            elif tokens:
                parts = [p for p in tokens.groups() if p]
            else:
                continue
            return "%s (%s)" % (_SP_TR[base][col], _sp_model(", ".join(parts), lang))
    return None


def _spare_store_names(name: str) -> dict:
    """Namen je Sprache: Store-Schreibweise, wo bekannt, sonst Uebersetzung."""
    out = _spare_shop_names(name)
    for lang in _SP_LANGS:
        if lang not in out:
            v = _sp_translate(name, lang)
            if v:
                out[lang] = v
    if "en" not in out:
        v = _sp_translate(name, "en") if "(rechts)" in name else None
        out["en"] = v or name.replace("älteres Modell", "older model")
    return out


def _spare_note_names(note: str) -> dict:
    note = note.strip()
    row = _SP_NOTES.get(note)
    return dict(zip(("en", "fr", "es", "zh", "ja", "tr"), row), de=note) if row else {}


# Teilebilder sind gerenderte 3D-Modelle (WebP, eingebettet in _SPARE_IMG_B64 weiter unten).
def _spare_img(icon: str, name: str) -> str:
    n = name.lower()
    if "4-in-1" in n:
        return "fitting4"
    if "pulley" in n and "tensioner" not in n:
        return "pulley"
    if icon == "plate":
        for key, img in (
            ("dual", "plate_dual"),
            ("smooth", "plate_smooth"),
            ("supertack", "plate_cool"),
            ("cool plate", "plate_cool"),
            ("engineering", "plate_eng"),
            ("high temperature", "plate_eng"),
            ("3d effect", "plate_effect"),
        ):
            if key in n:
                return img
        return "plate_textured"
    if icon == "nozzle":
        if "tungsten" in n:
            return "nozzle_wc_hf" if "high flow" in n else "nozzle_wc"
        if "induction" in n:
            return "nozzle_ind"
        if "high flow" in n:
            return "nozzle_hf"
        return "nozzle_ss" if "stainless" in n else "nozzle_hs"
    if icon == "fan":
        return "fan_blower" if re.search(r"part cooling|auxiliary", n) else "fan"
    if icon == "cutter":
        return "cutter_blade" if "blades" in n else "cutter"
    if icon == "cable":
        return "cable_usb" if "usb" in n else "cable_fpc" if "fpc" in n else "antenna" if "antenna" in n else "cable"
    if icon == "heater":
        return "heater_ceramic" if "cartridge" in n else "heater"
    if icon == "ams":
        return "ams_hub" if "hub" in n else "ams"
    if icon == "glue":
        return "glue_liquid" if "liquid" in n else "glue"
    return icon


def _build_spare_parts_db() -> list:
    out, seen = [], {}
    for ln in _SPARE_PARTS_RAW.strip().splitlines():
        cat, name, models, icon, sku, price, flag, note = (ln.split("|") + [""] * 8)[:8]
        price_from = price.startswith("a")
        try:
            price = round(float(price.lstrip("a")), 2) if price else None
        except ValueError:
            price = None
        fl = _spare_expand_models(models)
        base = re.sub(r"[^a-z0-9]+", "-", (cat + "-" + name).lower()).strip("-")
        key, n = base, 2
        while key in seen:
            key = base + "-" + str(n)
            n += 1
        seen[key] = True
        out.append(
            {
                "id": key,
                "cat": cat,
                "name": name,
                "fams": fl,
                "icon": icon,
                "sku": sku.strip(),
                "price": price,
                "price_from": price_from,
                "unverified": flag == "u",
                "note": note.strip(),
                "names": _spare_store_names(name),
                "notes": _spare_note_names(note),
                "img": _spare_img(icon, name),
            }
        )
    return out


# Alte (v3.1.0-3.2.x) allgemeine Katalog-IDs -> Name/Kategorie/Symbol. Bestaende mit diesen IDs werden beim
# Laden in eigene Teile "(alt)" umgewandelt, damit nichts verloren geht und das Modell neu zugeordnet werden kann.
_SPARE_LEGACY = {
    "plate-cool-plate-supertack": ["Cool Plate SuperTack", "plate", "plate"],
    "plate-smooth-pei-plate": ["Smooth PEI Plate", "plate", "plate"],
    "plate-textured-pei-plate": ["Textured PEI Plate", "plate", "plate"],
    "plate-dual-texture-pei-plate": ["Dual-Texture PEI Plate", "plate", "plate"],
    "plate-3d-effect-plate": ["3D Effect Plate", "plate", "plate"],
    "plate-cool-plate": ["Cool Plate", "plate", "plate"],
    "plate-engineering-plate": ["Engineering Plate", "plate", "plate"],
    "plate-high-temperature-plate": ["High Temperature Plate", "plate", "plate"],
    "plate-glass-cover-plate": ["Glass Cover Plate", "plate", "glass"],
    "hotend-hotend-assembly-complete": ["Hotend Assembly (complete)", "hotend", "hotend"],
    "hotend-hotend-assembly-complete-p1": ["Hotend Assembly (complete)", "hotend", "hotend"],
    "hotend-hotend-assembly-complete-a1": ["Hotend Assembly (complete)", "hotend", "hotend"],
    "hotend-hotend-assembly-complete-h2": ["Hotend Assembly (complete)", "hotend", "hotend"],
    "hotend-h2d-high-flow-hotend": ["H2D High Flow Hotend", "hotend", "hotend"],
    "hotend-hardened-steel-nozzle-hotend-0-4-mm": ["Hardened Steel Nozzle Hotend 0.4 mm", "hotend", "hotend"],
    "hotend-hardened-steel-nozzle-hotend-0-8-mm": ["Hardened Steel Nozzle Hotend 0.8 mm", "hotend", "hotend"],
    "hotend-stainless-steel-nozzle-0-4-mm": ["Stainless Steel Nozzle 0.4 mm", "hotend", "nozzle"],
    "hotend-stainless-steel-nozzle-0-2-mm": ["Stainless Steel Nozzle 0.2 mm", "hotend", "nozzle"],
    "hotend-stainless-steel-nozzle-0-6-mm": ["Stainless Steel Nozzle 0.6 mm", "hotend", "nozzle"],
    "hotend-stainless-steel-nozzle-0-8-mm": ["Stainless Steel Nozzle 0.8 mm", "hotend", "nozzle"],
    "hotend-hardened-steel-nozzle-0-4-mm": ["Hardened Steel Nozzle 0.4 mm", "hotend", "nozzle"],
    "hotend-hardened-steel-nozzle-0-6-mm": ["Hardened Steel Nozzle 0.6 mm", "hotend", "nozzle"],
    "hotend-hardened-steel-nozzle-0-8-mm": ["Hardened Steel Nozzle 0.8 mm", "hotend", "nozzle"],
    "hotend-tungsten-carbide-nozzle": ["Tungsten Carbide Nozzle", "hotend", "nozzle"],
    "hotend-hotend-heating-assembly": ["Hotend Heating Assembly", "hotend", "heater"],
    "hotend-hotend-silicone-sock-3-pcs": ["Hotend Silicone Sock (3 pcs)", "hotend", "sock"],
    "hotend-hotend-silicone-sock-3-pcs-h2": ["Hotend Silicone Sock (3 pcs)", "hotend", "sock"],
    "hotend-hotend-heater-cartridge": ["Hotend Heater Cartridge", "hotend", "heater"],
    "hotend-hotend-thermistor": ["Hotend Thermistor", "hotend", "sensor"],
    "hotend-hotend-ptfe-tube": ["Hotend PTFE Tube", "hotend", "tube"],
    "extruder-extruder-unit": ["Extruder Unit", "extruder", "extruder"],
    "extruder-extruder-unit-h2": ["Extruder Unit", "extruder", "extruder"],
    "extruder-extruder-assembly": ["Extruder Assembly", "extruder", "extruder"],
    "extruder-hardened-steel-extruder-gear-assembly": ["Hardened Steel Extruder Gear Assembly", "extruder", "gear"],
    "extruder-extruder-gear-set": ["Extruder Gear Set", "extruder", "gear"],
    "extruder-extruder-motor": ["Extruder Motor", "extruder", "motor"],
    "extruder-filament-sensor": ["Filament Sensor", "extruder", "sensor"],
    "extruder-filament-sensor-base": ["Filament Sensor Base", "extruder", "sensor"],
    "extruder-filament-cutter-blade-3-pcs": ["Filament Cutter Blade (3 pcs)", "extruder", "cutter"],
    "extruder-toolhead-block": ["Toolhead Block", "extruder", "toolhead"],
    "toolhead-toolhead-front-cover": ["Toolhead Front Cover", "toolhead", "toolhead"],
    "toolhead-toolhead-rear-cover": ["Toolhead Rear Cover", "toolhead", "toolhead"],
    "toolhead-toolhead-cable-ribbon-ffc": ["Toolhead Cable (Ribbon/FFC)", "toolhead", "cable"],
    "toolhead-toolhead-board-hotend-board": ["Toolhead Board (Hotend Board)", "toolhead", "board"],
    "toolhead-nozzle-wiper-3-pcs": ["Nozzle Wiper (3 pcs)", "toolhead", "wiper"],
    "toolhead-heatbed-nozzle-wiper": ["Heatbed Nozzle Wiper", "toolhead", "wiper"],
    "toolhead-nozzle-wiping-pad": ["Nozzle Wiping Pad", "toolhead", "wiper"],
    "cooling-auxiliary-part-cooling-fan": ["Auxiliary Part Cooling Fan", "cooling", "fan"],
    "cooling-part-cooling-fan": ["Part Cooling Fan", "cooling", "fan"],
    "cooling-hotend-cooling-fan": ["Hotend Cooling Fan", "cooling", "fan"],
    "cooling-hotend-cooling-fan-p1": ["Hotend Cooling Fan", "cooling", "fan"],
    "cooling-hotend-cooling-fan-a1-h2-p2-x2-a2": ["Hotend Cooling Fan", "cooling", "fan"],
    "cooling-hotend-cooling-fan-air-duct": ["Hotend Cooling Fan Air Duct", "cooling", "duct"],
    "cooling-chamber-cooling-fan": ["Chamber Cooling Fan", "cooling", "fan"],
    "cooling-control-board-fan": ["Control Board Fan", "cooling", "fan"],
    "cooling-heatbed-power-supply-fan": ["Heatbed/Power Supply Fan", "cooling", "fan"],
    "tubing-ptfe-tube-toolhead": ["PTFE Tube (Toolhead)", "tubing", "tube"],
    "tubing-ptfe-tube-ams-hub-4000-mm": ["PTFE Tube - AMS Hub (4000 mm)", "tubing", "tube"],
    "tubing-ptfe-tube-connector-coupler": ["PTFE Tube Connector / Coupler", "tubing", "fitting"],
    "tubing-4-in-1-ptfe-adapter": ["4-in-1 PTFE Adapter", "tubing", "fitting"],
    "tubing-spare-screws-set": ["Spare Screws Set", "tubing", "screws"],
    "motion-xy-belt-x1-p1-series": ["XY Belt (X1/P1 series)", "motion", "belt"],
    "motion-xy-belt-tensioner-with-pulley": ["XY Belt Tensioner with Pulley", "motion", "belt"],
    "motion-motor-driver-pulley": ["Motor Driver Pulley", "motion", "gear"],
    "motion-x-axis-carbon-rods-assembly": ["X-Axis Carbon Rods Assembly", "motion", "rod"],
    "motion-linear-rod-rail-set": ["Linear Rod / Rail Set", "motion", "rod"],
    "motion-z-motor": ["Z Motor", "motion", "motor"],
    "motion-z-motor-lead-screw": ["Z Motor / Lead Screw", "motion", "motor"],
    "motion-xy-motor": ["XY Motor", "motion", "motor"],
    "motion-xy-motor-h2": ["XY Motor", "motion", "motor"],
    "motion-lead-screw-z-coupler": ["Lead Screw / Z Coupler", "motion", "rod"],
    "motion-anti-vibration-feet": ["Anti-Vibration Feet", "motion", "foot"],
    "electronics-mainboard": ["Mainboard", "electronics", "board"],
    "electronics-motor-driver-board": ["Motor Driver Board", "electronics", "board"],
    "electronics-ac-board-110-v": ["AC Board (110 V)", "electronics", "board"],
    "electronics-ac-board-230-v": ["AC Board (230 V)", "electronics", "board"],
    "electronics-power-supply-unit": ["Power Supply Unit", "electronics", "psu"],
    "electronics-power-socket": ["Power Socket", "electronics", "socket"],
    "electronics-screen-touch": ["Screen (Touch)", "electronics", "screen"],
    "electronics-screen": ["Screen", "electronics", "screen"],
    "electronics-screen-touch-a1-h2-p2-x2-a2": ["Screen (Touch)", "electronics", "screen"],
    "electronics-camera-module": ["Camera Module", "electronics", "camera"],
    "electronics-vision-encoder": ["Vision Encoder", "electronics", "camera"],
    "electronics-status-indicator": ["Status Indicator", "electronics", "led"],
    "electronics-led-light-strip-chamber-light": ["LED Light Strip / Chamber Light", "electronics", "led"],
    "electronics-heatbed-sensor-unit": ["Heatbed Sensor Unit", "electronics", "sensor"],
    "electronics-heatbed-thermistor": ["Heatbed Thermistor", "electronics", "sensor"],
    "electronics-cable-set-heatbed-motor": ["Cable Set (Heatbed/Motor)", "electronics", "cable"],
    "electronics-wi-fi-antenna-cable": ["Wi-Fi / Antenna Cable", "electronics", "cable"],
    "heatbed-heatbed-assembly": ["Heatbed Assembly", "heatbed", "heatbed"],
    "heatbed-heatbed-assembly-p1": ["Heatbed Assembly", "heatbed", "heatbed"],
    "heatbed-heatbed-assembly-a1": ["Heatbed Assembly", "heatbed", "heatbed"],
    "heatbed-heatbed-assembly-h2": ["Heatbed Assembly", "heatbed", "heatbed"],
    "heatbed-x1e-chamber-heater-unit": ["X1E Chamber Heater Unit", "heatbed", "heater"],
    "heatbed-heatbed-cable": ["Heatbed Cable", "heatbed", "cable"],
    "housing-front-housing-assembly": ["Front Housing Assembly", "housing", "housing"],
    "housing-front-door-glass-door": ["Front Door / Glass Door", "housing", "door"],
    "housing-top-glass-top-cover": ["Top Glass / Top Cover", "housing", "housing"],
    "housing-enclosure-plastic-bottom-ring": ["Enclosure Plastic Bottom Ring", "housing", "housing"],
    "housing-inner-lining-upper-cover": ["Inner Lining Upper Cover", "housing", "housing"],
    "housing-spool-holder": ["Spool Holder", "housing", "spool"],
    "housing-purge-waste-chute": ["Purge/Waste Chute", "housing", "housing"],
    "ams-ams-mainboard": ["AMS Mainboard", "ams", "board"],
    "ams-ams-2-pro-mainboard": ["AMS 2 Pro Mainboard", "ams", "board"],
    "ams-ams-2-pro-power-board": ["AMS 2 Pro Power Board", "ams", "board"],
    "ams-ams-ht-heating-unit": ["AMS HT Heating Unit", "ams", "heater"],
    "ams-bambu-bus-cable-6-pin-ams-2-pro-ht": ["Bambu Bus Cable (6 pin, AMS 2 Pro / HT)", "ams", "cable"],
    "ams-ams-filament-buffer": ["AMS Filament Buffer", "ams", "ams"],
    "ams-ams-spool-driving-parts": ["AMS Spool Driving Parts", "ams", "gear"],
    "ams-ams-feed-motor-gear": ["AMS Feed Motor / Gear", "ams", "motor"],
    "ams-ams-filament-sensor": ["AMS Filament Sensor", "ams", "sensor"],
    "ams-ams-humidity-sensor": ["AMS Humidity Sensor", "ams", "sensor"],
    "ams-ams-desiccant-seal-kit": ["AMS Desiccant / Seal Kit", "ams", "filter"],
    "ams-ams-hub": ["AMS Hub", "ams", "ams"],
    "ams-ams-lite-spool-holder": ["AMS lite Spool Holder", "ams", "spool"],
    "consumable-activated-carbon-air-filter": ["Activated Carbon Air Filter", "consumable", "filter"],
    "consumable-smoke-purifier": ["Smoke Purifier", "consumable", "filter"],
    "consumable-glue-stick-for-build-plate": ["Glue Stick for Build Plate", "consumable", "glue"],
    "consumable-liquid-glue-for-build-plate": ["Liquid Glue for Build Plate", "consumable", "glue"],
    "consumable-lubricant-grease": ["Lubricant Grease", "consumable", "grease"],
    "consumable-lubricant-oil": ["Lubricant Oil", "consumable", "oil"],
    "consumable-bambu-scraper": ["Bambu Scraper", "consumable", "scraper"],
    "consumable-replacement-filament-cutter": ["Replacement Filament Cutter", "consumable", "cutter"],
    "consumable-cutting-essentials-refill-pack": ["Cutting Essentials Refill Pack", "consumable", "kit"],
    "consumable-maintenance-kit": ["Maintenance Kit", "consumable", "kit"],
    "upgrade-ams-2-pro-upgrade-kit": ["AMS 2 Pro Upgrade Kit", "upgrade", "ams"],
    "upgrade-p1p-enclosure-kit": ["P1P Enclosure Kit", "upgrade", "housing"],
    "upgrade-laser-module-laser-upgrade-kit": ["Laser Module / Laser Upgrade Kit", "upgrade", "laser"],
    "upgrade-cutting-module": ["Cutting Module", "upgrade", "cutter"],
    "upgrade-laser-protective-goggles": ["Laser Protective Goggles", "upgrade", "goggles"],
}


SPARE_PARTS_DB = _build_spare_parts_db()


SPARE_PARTS_IDS = {p["id"] for p in SPARE_PARTS_DB}
