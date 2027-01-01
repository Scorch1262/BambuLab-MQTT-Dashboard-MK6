"""Filament-, AMS- und Plattendaten von Bambu-Lab-Druckauftraegen."""

import json
import re
import xml.etree.ElementTree as ET
import zipfile
from drucker_dashboard.printers.bambu.slots import flat_index, unit_tray


def _bambu_plate_number(local_path: str) -> int:
    """Nummer der Platte, die in der .gcode.3mf steckt. Bambu Studio
    speichert eine einzeln exportierte Platte N (N >= 2) als
    "Metadata/plate_N.gcode" (plus plate_N.png und <plate> index=N in
    slice_info.config) - frueher wurde fest Platte 1 angenommen, dadurch
    wurden bei Platte 2+ alle Projekt-Filamente zur Zuweisung angeboten
    (und der Druckbefehl verwies auf ein nicht vorhandenes plate_1.gcode).
    Enthaelt die Datei mehrere Platten, wird wie bisher Platte 1 genommen,
    sonst die kleinste vorhandene Nummer. Fehler/Unbekanntes -> 1."""
    try:
        with zipfile.ZipFile(local_path) as zf:
            nums = sorted(
                int(m.group(1)) for m in (re.match(r"^Metadata/plate_(\d+)\.gcode$", n) for n in zf.namelist()) if m
            )
    except Exception:
        return 1
    if not nums or 1 in nums:
        return 1
    return nums[0]


# ----------------------------------------------------------------------
# MQTT-Client fuer einen einzelnen Bambu Lab Drucker
# ----------------------------------------------------------------------
def _decode_chamber_temp(v, status=None):
    """X1C/X1E/H2S melden die Kammertemperatur (device.ctc.info.temp)
    bei aktiver Kammerheizung als gepackten 32-Bit-Wert: untere 16 Bit =
    Ist-Temperatur, obere 16 Bit = Soll-Temperatur (z. B. 3932220 =
    0x3C003C = 60 / 60 Grad). Ohne Kammersoll (< 60 Grad) ist der Wert die
    reine Ist-Temperatur. Aus dem Nutzerbefund abgeleitet (Anzeige 3932220
    bei 60 Grad, Wert aendert sich mit der Kammertemperatur); nicht an
    echter Hardware verifiziert."""
    try:
        n = int(v)
    except (TypeError, ValueError):
        try:
            return float(v)
        except (TypeError, ValueError):
            return v
    if n >= 0x10000:
        tgt = (n >> 16) & 0xFFFF
        if status is not None:
            status["chamber_target_temp"] = tgt
        return n & 0xFFFF
    if status is not None:
        status["chamber_target_temp"] = None
    return v if isinstance(v, float) else n


def _parse_3mf_filaments(local_path: str):
    """Liest Filamentfarbe/-typ aus einer .gcode.3mf (ZIP-Container) und
    schraenkt sie auf die fuer DIESEN Druck (Plate 1 - das Dashboard
    druckt immer "Metadata/plate_1.gcode", siehe _request_print)
    tatsaechlich benoetigten Filamente ein.

    Quelle/Struktur (siehe docs/historie.md fuer Details, keine geratenen
    Felder): "Metadata/project_settings.config" (JSON) enthaelt die
    Arrays "filament_colour"/"filament_type" fuer ALLE im Projekt
    konfigurierten Filamente (0-basiert, parallel) - das koennen mehr
    sein, als auf einer einzelnen Platte tatsaechlich verwendet werden.
    "Metadata/slice_info.config" (XML) enthaelt pro Plate die WIRKLICH
    verbrauchten Filamente als <filament id="1" .../>-Elemente
    (1-basiert!). Nur diese Schnittmenge wird angezeigt/zugeordnet.

    Rein defensiv: Ist project_settings.config nicht auswertbar, wird
    eine leere Liste zurueckgegeben. Ist slice_info.config nicht
    vorhanden/auswertbar oder liefert keine Treffer fuer Plate 1, wird
    NICHT geraten, sondern auf die vollstaendige Filamentliste aus
    project_settings.config zurueckgefallen (sicherer, nur etwas
    weniger praezise als die Plate-gefilterte Liste).

    Gibt ein Tupel (filamente, gesamtanzahl) zurueck. WICHTIG (v1.6.2 -
    Bugfix): jedes Filament behaelt sein ORIGINALES 0-basiertes
    "index"-Feld aus project_settings.config, auch nach dem Filtern -
    dieser Wert MUSS als Position im finalen "ams_mapping"-Array an den
    Drucker verwendet werden (nicht die Position in der gefilterten
    Liste!), siehe ausfuehrliche Begruendung bei
    PrinterConnection.preview_print()."""
    try:
        with zipfile.ZipFile(local_path) as zf:
            with zf.open("Metadata/project_settings.config") as f:
                cfg = json.load(f)
    except Exception:
        return [], 0

    colours = cfg.get("filament_colour")
    types = cfg.get("filament_type")
    if not isinstance(colours, list) or not colours:
        return [], 0
    if not isinstance(types, list):
        types = []

    all_filaments = []
    for i, colour in enumerate(colours):
        ftype = types[i] if i < len(types) else ""
        all_filaments.append(
            {
                "index": i,
                "color": _normalize_hex(colour),
                "type": (ftype or "").strip().upper(),
            }
        )
    total_count = len(all_filaments)

    used_indices = _parse_plate1_used_filament_indices(local_path)
    if used_indices:
        filtered = [f for f in all_filaments if f["index"] in used_indices]
        if filtered:
            return filtered, total_count
    return all_filaments, total_count


def _parse_plate1_used_filament_indices(local_path: str):
    """Liest "Metadata/slice_info.config" (XML) und liefert die Menge
    der auf Plate 1 tatsaechlich verbrauchten Filament-Indizes
    (0-basiert), oder None, wenn die Datei fehlt/nicht auswertbar ist
    bzw. keine Plate mit index=1 gefunden wird - der Aufrufer faellt
    dann bewusst auf die volle Filamentliste zurueck statt zu raten."""
    try:
        with zipfile.ZipFile(local_path) as zf:
            with zf.open("Metadata/slice_info.config") as f:
                root = ET.parse(f).getroot()
    except Exception:
        return None

    want = str(_bambu_plate_number(local_path))
    for plate in root.findall("plate"):
        index_val = None
        for meta in plate.findall("metadata"):
            if meta.get("key") == "index":
                index_val = meta.get("value")
                break
        if index_val != want:
            continue
        indices = set()
        for fil in plate.findall("filament"):
            fid = fil.get("id")
            if fid is None:
                continue
            try:
                indices.add(int(fid) - 1)  # 1-basiert (slice_info) -> 0-basiert
            except ValueError:
                continue
        return indices or None

    return None


def _normalize_hex(value):
    if not isinstance(value, str):
        return ""
    v = value.strip().lstrip("#").upper()
    return v[0:6] if len(v) >= 6 else ""


def _slot_to_flat_index(slot: str) -> int:
    """Wandelt den Slot-Bezeichner "<ams_unit>-<tray>" (wie ihn
    _apply_print_report weiter oben erzeugt) in den flachen AMS-Index
    um, den "ams_mapping" erwartet (Community-Konvention: 4 Faecher pro
    AMS-Einheit, siehe docs/historie.md Abschnitt 7 - nicht offiziell von
    Bambu dokumentiert).

    WICHTIG (v2.2.21 - jetzt per echtem MQTT-Mitschnitt verifiziert,
    siehe docs/historie.md): eine AMS HT (Einheit-ID >= 128, siehe
    _is_ams_ht_slot()) hat nur 1 Fach und wird NICHT nach dem "*4"-Schema
    behandelt - der vom Nutzer per Diagnose-Log eingefangene,
    echte project_file-Befehl von Bambu Studio zeigt fuer ein HT-Fach
    (Einheit-ID 128, Fach-ID 0) direkt den Wert 128 im "ams_mapping"-
    Array - OHNE Multiplikation. Fuer reguläre Einheiten (ID < 128)
    bleibt die bisherige, ebenfalls durch denselben Mitschnitt bestaetigte
    Formel (Einheit 0, Fach 1 -> Wert 1) unveraendert."""
    try:
        unit_str, tray_str = slot.split("-", 1)
        return flat_index(int(unit_str), int(tray_str))
    except Exception:
        return -1


def _flat_index_to_ams_pair(index, unit_ids=()):
    """Kehrt _slot_to_flat_index() um: liefert (ams_id, slot_id) fuer
    einen gueltigen flachen Index, oder None fuer "kein Fach" (-1 oder
    nicht auswertbar). Rein mechanische Umkehrung der oben verifizierten
    Formel - KEINE neue Vermutung. Wird fuer das Zusatzfeld
    "ams_mapping2" gebraucht (siehe _request_print(), v2.2.21): der vom
    Nutzer eingefangene echte project_file-Befehl von Bambu Studio fuer
    einen H2D Pro enthielt NEBEN dem flachen "ams_mapping"-Array
    zusaetzlich ein paralleles "ams_mapping2"-Array mit expliziten
    {"ams_id": ..., "slot_id": ...}-Paaren pro Filament (Platzhalter
    {"ams_id": 255, "slot_id": 255} fuer nicht benoetigte Positionen -
    ANDERE Konvention als das "-1" von "ams_mapping"!)."""
    try:
        flat = int(index)
    except (TypeError, ValueError):
        return None
    return unit_tray(flat, unit_ids)


# Bestaetigt per Recherche (Bambu-Produktseite fuer die AMS HT
# UND zwei unabhaengige, aktiv gepflegte Community-Projekte, die reale
# MQTT-Rohdaten zeigen - bambulab/BambuStudio Issue #7931 sowie
# TigerTag-Project/TigerSpool-RFID Issue #8): eine AMS HT hat GENAU 1
# Fach (nicht 4 wie AMS/AMS Pro/AMS 2 Pro) und meldet sich im MQTT-
# Status mit der AMS-Einheit-ID 128 (Tray-ID 0), NICHT mit einer
# fortlaufenden kleinen Zahl wie reguläre Einheiten (0, 1, 2, ...).
# Weitere AMS-HT-Einheiten in derselben Kette duerften ab 128 weiter
# hochzaehlen - das ist aber NICHT verifiziert, daher wird hier bewusst
# nur grob "Einheit-ID >= 128" als "ist eine AMS HT" gewertet (jede
# normale AMS-Einheit hat eine kleine ID im niedrigen einstelligen
# Bereich, 128 ist dafuer niemals plausibel).
def _is_ams_ht_slot(slot) -> bool:
    """Prueft anhand des Slot-Bezeichners "<ams_unit>-<tray>", ob das
    Fach zu einer AMS HT gehoert (Einheit-ID >= 128, siehe Kommentar
    oben). Liefert False bei nicht auswertbarem Slot-String (dann wird
    das Fach wie eine normale AMS-Einheit behandelt - kein Falsch-
    Positiv-Risiko, da eine echte AMS HT immer eine gueltige Zahl >= 128
    liefert)."""
    if not slot:
        return False
    try:
        unit_str, _tray_str = str(slot).split("-", 1)
        return int(unit_str) >= 128
    except (ValueError, TypeError):
        return False


def _types_compatible(want_type: str, tray_type: str) -> bool:
    """Prueft, ob zwei Materialtyp-Bezeichnungen (z. B. "PLA", "PLA
    BASIC", "ASA-CF") als kompatibel gelten duerfen fuer die
    automatische AMS-Zuordnung.

    WICHTIG (Bugfix): Ein reiner Teilstring-Vergleich ("want_type in
    tray_type or tray_type in want_type") hat einen gefaehrlichen
    Nebeneffekt: "ASA" ist ein Teilstring von "ASA-CF" - ein Fach mit
    normalem ASA wuerde damit faelschlich als passend fuer ein
    ASA-CF-Filament gelten (und umgekehrt), obwohl das voellig
    unterschiedliche Materialien mit unterschiedlichen Druck-
    eigenschaften sind (das gilt analog fuer alle Verbundwerkstoff-
    Varianten: PLA-CF, PETG-CF, PA-CF, PPS-CF, ABS-GF usw.). Traf das
    zufaellig auf ein farblich uebereinstimmendes Fach mit dem falschen
    Grundmaterial, wurde es automatisch vorgeschlagen und (wenn vom
    Nutzer uebernommen) an den Drucker gesendet - der RFID-Chip im Fach
    meldet dann ein anderes Material als im Slicer hinterlegt, was am
    Drucker typischerweise eine Bestaetigungs-Abfrage auf dem Display
    ausloest, die ohne jemanden vor Ort wie ein "Haengenbleiben beim
    Materialladen" wirkt.

    Deshalb: der Teil nach einem "-" (Verbundwerkstoff-Suffix wie "CF",
    "GF") muss auf beiden Seiten identisch sein - "ASA" (kein Suffix)
    und "ASA-CF" (Suffix "CF") gelten damit NICHT mehr als kompatibel.
    Der Teil vor dem "-" darf weiterhin locker verglichen werden (z. B.
    "PLA" vs. "PLA BASIC", beide ohne Suffix)."""
    if not want_type or not tray_type:
        return True  # nichts zum Vergleichen - nicht blockieren
    if want_type == tray_type:
        return True
    want_base, _, want_suffix = want_type.partition("-")
    tray_base, _, tray_suffix = tray_type.partition("-")
    if want_suffix != tray_suffix:
        return False  # z. B. "ASA" vs. "ASA-CF" - unterschiedliche Materialien
    return want_base in tray_base or tray_base in want_base


def _color_distance(hex_a: str, hex_b: str) -> int:
    """Euklidischer Abstand zweier 6-stelliger Hex-Farbwerte im RGB-Raum
    (0 = identisch, hoeher = unaehnlicher). Liefert eine sehr grosse Zahl
    (kein Match moeglich), wenn einer der beiden Werte nicht als 6-
    stellige Hex-Farbe geparst werden kann."""
    try:
        ar, ag, ab = int(hex_a[0:2], 16), int(hex_a[2:4], 16), int(hex_a[4:6], 16)
        br, bg, bb = int(hex_b[0:2], 16), int(hex_b[2:4], 16), int(hex_b[4:6], 16)
    except (ValueError, IndexError):
        return 10**9
    return int(((ar - br) ** 2 + (ag - bg) ** 2 + (ab - bb) ** 2) ** 0.5)


# WICHTIG (v1.6.6 - Bugfix): Bewusst gewaehlte, KONSERVATIVE Toleranz
# fuer die Farb-Zuordnung (siehe _find_matching_tray() unten). Vorher
# wurde ein EXAKTER Hex-Vergleich verlangt - das fuehrte zu einem
# bestaetigten, reproduzierbaren Fall: Die Slicer-Datei verlangte
# "PLA Blau", das AMS hatte tatsaechlich ein Fach mit blauem PLA
# bestueckt, trotzdem meldete der Dialog "Keine passende Farbe im AMS
# gefunden" - weil der vom Slicer verwendete Blau-Hexwert nicht
# BYTE-GENAU mit dem vom AMS/RFID gemeldeten Blau-Hexwert
# uebereinstimmte (beide von einem Menschen zweifellos als "Blau"
# bezeichnet, aber technisch unterschiedliche Werte, z. B. durch
# unterschiedliche Bambu-Filament-Profile). Der Wert 30 ist bewusst
# ENG gewaehlt (typische kleine Profil-/Rundungsabweichungen werden
# erfasst) - er reicht NICHT aus, um z. B. "Gruen" und "Hellgruen"
# (deutlich groesserer, beabsichtigter Farbunterschied) miteinander zu
# verwechseln, da eine falsche automatische Zuordnung (Druck in der
# physisch falschen Farbe) ein schlechteres Ergebnis waere als der
# sichere Rueckfall auf "Extern/manuell am Display".
COLOR_MATCH_TOLERANCE = 30


def _find_matching_tray(filament: dict, ams_trays: list, used_slots: set):
    """Sucht das AM BESTEN passende, noch nicht verwendete AMS-Fach:
    Farbe muss innerhalb von COLOR_MATCH_TOLERANCE liegen (siehe dort -
    bewusst eng, um keine tatsaechlich unterschiedlichen Farben zu
    verwechseln) und der Typ muss plausibel uebereinstimmen (z. B.
    angefordertes "PLA" passt zu Fach-Typ "PLA Basic", aber "ASA" passt
    NICHT zu "ASA-CF" - siehe _types_compatible()). Bei mehreren
    passenden Faechern gewinnt das mit der GERINGSTEN Farbabweichung
    (bei einem exakten Treffer aendert sich dadurch nichts). Liefert
    None statt zu raten, wenn nichts hinreichend gut passt.

    Seit v2.2.21 OHNE Sonderbehandlung von AMS-HT-Faechern (v2.2.20 hatte
    sie hier noch ausgeschlossen, siehe _slot_to_flat_index() fuer den
    seitdem korrigierten/verifizierten Hintergrund)."""
    want_color = filament.get("color") or ""
    want_type = filament.get("type") or ""
    if not want_color:
        return None
    best = None
    best_distance = None
    for tray in ams_trays:
        slot = tray.get("slot")
        if not slot or slot in used_slots:
            continue
        if tray.get("empty"):
            # Leeres Fach nie vorschlagen (z. B. schwarzes
            # Filament gegen die Platzhalterfarbe 000000 eines leeren Fachs)
            continue
        tray_color = _normalize_hex(tray.get("color"))
        if not tray_color:
            continue
        distance = _color_distance(want_color, tray_color)
        if distance > COLOR_MATCH_TOLERANCE:
            continue
        tray_type = (tray.get("type") or "").strip().upper()
        if not _types_compatible(want_type, tray_type):
            continue
        if best is None or distance < best_distance:
            best = tray
            best_distance = distance
    return best
