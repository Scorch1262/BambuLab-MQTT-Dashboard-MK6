"""Pruefung, ob G-Code zum Zieldrucker passt."""

import json
import os
import re
import zipfile

from drucker_dashboard.constants import CREALITY_TYPES, PRUSA_TYPES, LAN_TYPES


# ----------------------------------------------------------------------
# Pruefung des Ziel-Druckers einer Bambu-Datei
# ----------------------------------------------------------------------
BAMBU_FAMILY_LABELS = {
    "x1": "X1-Serie (X1C, X1E)",
    "a1": "A1-Serie (A1, A1 Mini)",
    "h2": "H2-Serie (H2S, H2D, H2D Pro, H2C)",
    "p1": "P1-Serie (P1P, P1S)",
    "p2": "P2-Serie (P2S)",
    "x2": "X2-Serie (X2D)",
    "a2": "A2-Serie (A2L)",
    "h3": "H3-Serie (H3C)",
    "p3": "P3-Serie (P3C)",
}


# Offene Rahmen-Drucker ohne Kammer (A1-Serie und A2L): keine Kammertemperatur,
# AMS lite ohne Feuchtesensor, Arbeitslicht statt Kammerlicht, kein "request"-Abo.
BAMBU_OPEN_FRAME_FAMILIES = {"a1", "a2"}


# Drucker, die fertige G-Code-Dateien annehmen (Direktdruck + Warteschlange wie Bambu)
GCODE_TYPES = ("ultimaker", "octoprint") + CREALITY_TYPES + PRUSA_TYPES + LAN_TYPES


_TYPE_MODEL_KEY = {
    "prusa_core_one": "coreone",
    "prusa_core_one_l": "coreonel",
    "prusa_mk3": "mk3",
    "prusa_mk4": "mk4",
    "prusa_mk39": "mk39",
    "prusa_mk35": "mk35",
    "prusa_mini": "mini",
    "prusa_xl": "xl",
    "creality_k1": "k1",
    "creality_k1c": "k1c",
    "creality_k1max": "k1max",
    "creality_k1se": "k1se",
}


def _gcode_exts(ptype: str) -> tuple:
    if ptype == "prusa_sl1":
        return (".sl1", ".sl1s")
    if ptype == "prusa_other":
        return (".gcode", ".bgcode", ".sl1", ".sl1s")
    if ptype in PRUSA_TYPES:
        return (".gcode", ".bgcode")
    return {"makerbot": (".makerbot",), "flashforge": (".gcode", ".gx")}.get(ptype, (".gcode",))


def _gcode_model_key(text):
    """Vergleichsschluessel zu einem Modellnamen aus Slicer oder Einstellungen (None = nicht aussagekraeftig)."""
    t = re.sub(r"[^a-z0-9.+]", "", str(text or "").lower())
    t = re.sub(r"^(original)?(prusaresearch|prusa|creality|ultimaker)", "", t).lstrip("i") if t else t
    if not t or "generic" in t:
        return None
    for pattern, key in (
        (r"coreonel", "coreonel"),
        (r"coreone", "coreone"),
        (r"mk4(s|is|mmu3)?$|mk4s", "mk4"),
        (r"mk3\.9", "mk39"),
        (r"mk3\.5", "mk35"),
        (r"mk3", "mk3"),
        (r"mini", "mini"),
        (r"xl[p+]?(\d+t?)?(is)?$", "xl"),
        (r"k1max", "k1max"),
        (r"k1se", "k1se"),
        (r"k1c", "k1c"),
        (r"k1$", "k1"),
    ):
        if re.match(pattern, t):
            return key
    return t


def _detect_gcode_model(local_path):
    """Druckermodell, fuer das eine .gcode-/.bgcode-Datei erzeugt wurde (Text) oder None.
    Quellen: "; printer_model = X" (PrusaSlicer/OrcaSlicer), "printer_model=X" (bgcode-Metadaten),
    "M862.3 P "X"" (Prusa) und ";TARGET_MACHINE.NAME:X" (Cura)."""
    try:
        size = os.path.getsize(local_path)
        with open(local_path, "rb") as f:
            data = f.read(512 * 1024)
            if size > len(data):
                f.seek(max(len(data), size - 512 * 1024))
                data += b"\n" + f.read()
    except OSError:
        return None
    patterns = [
        rb"(?m)^;\s*printer_model\s*=\s*([^\r\n]+)",
        rb"(?m)^;TARGET_MACHINE\.NAME:([^\r\n]+)",
        rb'(?m)^M862\.3 P\s*"([^"\r\n]+)"',
    ]
    if data[:4] == b"GCDE":
        patterns.insert(0, rb"(?<![a-z_])printer_model=([^\r\n\x00]{1,40})")
    for pat in patterns:
        m = re.search(pat, data)
        if m:
            return m.group(1).decode("utf-8", "replace").strip().strip('"')[:60] or None
    return None


def _printer_model_key(cfg, status=None):
    """Schluessel des Druckers: Feld "gcode_model" hat Vorrang, dann der Typ, dann die Meldung des Druckers."""
    for value in (
        _gcode_model_key(cfg.get("gcode_model")),
        _TYPE_MODEL_KEY.get(cfg.get("type")),
        _gcode_model_key((status or {}).get("model")),
    ):
        if value:
            return value
    return None


# Modell-IDs aus slice_info.config ("printer_model_id"). Bestaetigt durch
# Bambu-/Orca-Profildaten: BL-P001 = X1C, C13 = X1E, C11 = P1P, C12 = P1S,
# N1 = A1 mini, N7 = P2S. N2S (A1), O1D (H2D), O1S (H2S), O1E (H2D Pro),
# O1C (H2C) sind aus dem Gedaechtnis ergaenzt und nur Rueckfall, falls der
# Modellname in der Datei fehlt.
_BAMBU_MODEL_ID_FAMILY = {
    "BL-P001": "x1",
    "BL-P002": "x1",
    "C13": "x1",
    "C11": "p1",
    "C12": "p1",
    "N1": "a1",
    "N2S": "a1",
    "O1D": "h2",
    "O1S": "h2",
    "O1E": "h2",
    "O1C": "h2",
    "O1C2": "h2",
    "N7": "p2",
    "N9": "a2",
    "N10": "h3",
}


def _bambu_family_from_text(text):
    """Leitet die Druckerfamilie aus einem Modellnamen wie
    'Bambu Lab X1 Carbon' oder 'Bambu Lab H2D 0.4 nozzle' ab (None, wenn
    nicht erkennbar - dann wird NICHT geprueft/gewarnt)."""
    t = str(text or "").lower()
    if not t:
        return None
    if re.search(r"\bh2[dsc]\b|\bh2\b", t):
        return "h2"
    if re.search(r"\bx2d?\b", t):
        return "x2"
    if re.search(r"\ba2l?\b", t):
        return "a2"
    if re.search(r"\bh3c?\b", t):
        return "h3"
    if re.search(r"\bp3c?\b", t):
        return "p3"
    if re.search(r"\bp2s\b", t):
        return "p2"
    if re.search(r"\bp1[ps]?\b", t):
        return "p1"
    if re.search(r"\ba1\b", t):
        return "a1"
    if re.search(r"\bx1(?:c|e|\b)", t):
        return "x1"
    return None


def _detect_bambu_target(local_path):
    """Liest aus einer gesliceten .gcode.3mf, fuer welchen Drucker sie
    erzeugt wurde. Rueckgabe {"family", "model", "source"} oder None, wenn
    sich nichts Verlaessliches finden laesst. Quellen in dieser
    Reihenfolge: "printer_model" / "printer_settings_id" in
    Metadata/project_settings.config (JSON), "printer_model_id" in
    Metadata/slice_info.config, zuletzt der Config-Block am Ende von
    Metadata/plate_N.gcode ("; printer_model = ...")."""
    try:
        with zipfile.ZipFile(local_path) as zf:
            names = set(zf.namelist())
            texts = []
            if "Metadata/project_settings.config" in names:
                try:
                    cfg = json.loads(zf.read("Metadata/project_settings.config").decode("utf-8", "replace"))
                    for key in ("printer_model", "printer_settings_id", "printer_variant"):
                        v = cfg.get(key)
                        if isinstance(v, list):
                            v = v[0] if v else ""
                        if v:
                            texts.append((str(v), "project_settings:" + key))
                except Exception:
                    pass
            for text, src in texts:
                fam = _bambu_family_from_text(text)
                if fam:
                    model = re.sub(r"(?i)^bambu\s*lab\s*", "", text).strip()
                    return {"family": fam, "model": model, "source": src}
            if "Metadata/slice_info.config" in names:
                raw = zf.read("Metadata/slice_info.config").decode("utf-8", "replace")
                m = re.search(r'key="printer_model_id"\s+value="([^"]+)"', raw)
                if m:
                    mid = m.group(1).strip()
                    fam = _BAMBU_MODEL_ID_FAMILY.get(mid.upper())
                    if fam:
                        return {"family": fam, "model": mid, "source": "slice_info:printer_model_id"}
            gnames = sorted(n for n in names if n.startswith("Metadata/plate_") and n.endswith(".gcode"))
            if gnames:
                info = zf.getinfo(gnames[0])
                with zf.open(gnames[0]) as gf:
                    if info.file_size > 400000:
                        gf.seek(info.file_size - 400000) if gf.seekable() else None
                    tail = gf.read().decode("utf-8", "replace")
                m = re.search(r"^;\s*printer_model\s*=\s*(.+)$", tail, re.M)
                if m:
                    fam = _bambu_family_from_text(m.group(1))
                    if fam:
                        return {
                            "family": fam,
                            "model": re.sub(r"(?i)^bambu\s*lab\s*", "", m.group(1)).strip(),
                            "source": "gcode:printer_model",
                        }
    except Exception:
        return None
    return None
