"""Vorschaubild und Druckdauer aus G-Code lesen."""

import base64 as _b64
import os
import re
import xml.etree.ElementTree as ET
import zipfile

from drucker_dashboard.printers.bambu.filament import _bambu_plate_number


def _extract_thumbnail(local_path: str, filename: str):
    """Versucht, ein Vorschaubild fuer einen Verlaufseintrag zu gewinnen.
    Rein informativ (siehe PrintHistoryStore) - liefert bewusst None statt
    eine Ausnahme zu werfen, wenn nichts Passendes gefunden wird.

    Bambu (.gcode.3mf, ein ZIP-Container): Bambu Studio/OrcaSlicer legen
    dort ein Plate-Vorschaubild ab, ueblicherweise unter
    "Metadata/plate_1.png" (Plate 1 - dieses Dashboard druckt immer
    "Metadata/plate_1.gcode", siehe PrinterConnection._request_print()),
    bei manchen Slicer-/Profilversionen alternativ unter
    "Metadata/top_1.png". Community-Tools, die dieselben .gcode.3mf-
    Dateien auswerten, nutzen dieselben Pfade zur Anzeige einer
    Druckvorschau - keine geratenen Felder.

    Ultimaker (.gcode, reiner Cura-Textexport): anders als beim klar
    dokumentierten ZIP-Format von Bambu gibt es fuer eingebettete
    Vorschaubilder in .gcode-Kommentaren keine einheitlich verifizierte
    Struktur ueber alle Cura-Versionen/Profile hinweg. Es wird deshalb
    bewusst KEIN Versuch unternommen, hier zu raten - Eintraege ohne
    Bild zeigen im Verlauf stattdessen ein generisches Datei-Icon, das
    ist kein Fehler."""
    lower = filename.lower()
    if lower.endswith(".gcode.3mf"):
        try:
            with zipfile.ZipFile(local_path) as zf:
                names = zf.namelist()
                pn = _bambu_plate_number(local_path)
                for cand in (
                    "Metadata/plate_%d.png" % pn,
                    "Metadata/top_%d.png" % pn,
                    "Metadata/plate_1.png",
                    "Metadata/top_1.png",
                ):
                    if cand in names:
                        return zf.read(cand)
                # Fallback: irgendein Plate-Vorschaubild, falls die
                # bekannten Namen nicht passen (z. B. abweichende
                # Plate-Nummer bei aelteren/neueren Slicer-Versionen).
                for n in names:
                    if n.startswith("Metadata/plate_") and n.lower().endswith(".png"):
                        return zf.read(n)
        except Exception:
            return None
    if lower.endswith(".gcode"):  # PNG-Vorschau aus Slicer-Kommentaren (PrusaSlicer/OrcaSlicer)
        try:
            with open(local_path, "rb") as f:
                head = f.read(1024 * 1024)
            best = None
            for m in re.finditer(rb"(?ms)^; thumbnail begin (\d+)[x ](\d+) \d+\s*\n(.*?)^; thumbnail end", head):
                raw = _b64.b64decode(re.sub(rb"[;\s]", b"", m.group(3)))
                if raw.startswith(b"\x89PNG") and (best is None or int(m.group(1)) > best[0]):
                    best = (int(m.group(1)), raw)
            return best[1] if best else None
        except Exception:
            return None
    return None


# Geschaetzte Druckzeit fuer Verlaufs-/Warteschlangeneintraege
# (siehe README Abschnitt 3h/3j sowie docs/historie.md). Rein informativ, wie
# schon bei _extract_thumbnail() oben - ein Fehlschlag liefert bewusst
# None statt eine Ausnahme, der Eintrag wird dadurch nicht ungueltig.
_CURA_TIME_RE = re.compile(rb"^\s*;\s*TIME\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*$", re.MULTILINE)


_CURA_TIME_SCAN_BYTES = 65536  # das Zeitkommentar steht bei Cura im Kopfbereich


def _extract_print_duration_seconds(local_path: str, filename: str):
    """Versucht, die vom Slicer geschaetzte Druckzeit (in Sekunden) aus
    der Datei zu lesen. Rein informativ (siehe PrintHistoryStore/
    PrintQueueStore) - liefert None statt einer Ausnahme, wenn nichts
    Passendes gefunden wird.

    Bambu (.gcode.3mf): "Metadata/slice_info.config" (dieselbe XML-Datei,
    die bereits fuer die Filamentzuordnung ausgewertet wird, siehe
    _parse_plate1_used_filament_indices()) enthaelt pro <plate> ein
    <metadata key="prediction" value="..."/> - dokumentiert als
    geschaetzte Druckzeit in SEKUNDEN fuer diese Plate (Community-
    dokumentiertes 3mf-Format, siehe docs/historie.md). Es wird gezielt die
    Plate mit index=1 verwendet (dieselbe, die das Dashboard tatsaechlich
    druckt, siehe PrinterConnection._request_print()).

    Ultimaker (.gcode, Cura-Export): Cura schreibt im Kopfbereich des
    gcode unabhaengig von der gewaehlten Gcode-Variante eine Zeile
    ";TIME:<sekunden>" (die von CuraEngine berechnete Gesamtdruckzeit,
    von der zeilenweisen ";TIME_ELAPSED:..."-Fortschrittsangabe
    innerhalb des Codes zu unterscheiden). Es werden defensiv nur die
    ersten 64 KB der Datei durchsucht (der Kommentar steht im
    Kopfbereich, ein voller Scan waere bei grossen Dateien unnoetig
    teuer) - wird dort nichts gefunden, wird NICHT im gesamten Rest der
    Datei weitergesucht, sondern None zurueckgegeben (kein Ratefeld)."""
    lower = filename.lower()
    if lower.endswith(".gcode.3mf"):
        try:
            with zipfile.ZipFile(local_path) as zf:
                with zf.open("Metadata/slice_info.config") as f:
                    root = ET.parse(f).getroot()
        except Exception:
            return None
        pn_s = str(_bambu_plate_number(local_path))
        for plate in root.findall("plate"):
            index_val = None
            prediction_val = None
            for meta in plate.findall("metadata"):
                key = meta.get("key")
                if key == "index":
                    index_val = meta.get("value")
                elif key == "prediction":
                    prediction_val = meta.get("value")
            if index_val == pn_s and prediction_val is not None:
                try:
                    return int(round(float(prediction_val)))
                except (TypeError, ValueError):
                    return None
        return None
    if lower.endswith((".gcode", ".bgcode")):
        try:
            with open(local_path, "rb") as f:
                head = f.read(_CURA_TIME_SCAN_BYTES)
                size = os.path.getsize(local_path)
                f.seek(max(0, size - 512 * 1024))
                tail = f.read()
        except Exception:
            return None
        m = _CURA_TIME_RE.search(head)
        if not m:  # PrusaSlicer/OrcaSlicer: "1d 2h 3m 4s"
            for part in (tail, head):
                x = re.search(rb"estimated printing time \(normal mode\)\s*=\s*([0-9dhms ]+)", part)
                if x:
                    unit = {b"d": 86400, b"h": 3600, b"m": 60, b"s": 1}
                    total = sum(int(n) * unit[u] for n, u in re.findall(rb"(\d+)([dhms])", x.group(1)))
                    return total or None
            return None
        try:
            return int(round(float(m.group(1))))
        except (TypeError, ValueError):
            return None
    return None


def _format_duration_hm(seconds):
    """Formatiert Sekunden als 'Xh Ymin'-Kurzform fuers Backend-Logging
    (das Frontend formatiert dieselben Rohsekunden fuer die Anzeige
    unabhaengig selbst, siehe formatDuration() im <script>-Block)."""
    if seconds is None:
        return "unbekannt"
    total_min = max(0, int(round(seconds / 60)))
    h, m = divmod(total_min, 60)
    return f"{h}h {m}min" if h else f"{m}min"
