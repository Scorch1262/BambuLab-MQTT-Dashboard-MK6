"""Nummerierung der AMS-Faecher (flacher Index wie in "ams.tray_now" und "ams_mapping").

Belegt durch Statusmitschnitte (greghesp/ha-bambulab, mock_data) und Bambu Studio
(DevAms::GetTrayId): normales AMS = Einheit * 4 + Fach, AMS HT = Einheit-ID (ab 128),
AMS lite des A2L (Einheit 16) ab 24, AMS 3H des H3C (Einheit 32) ab 28,
AMS 3P des P3C (Einheit 33 bzw. 36) ab 37.
"""

A2L_LITE_UNIT = 16
_HT_UNIT_MIN = 128


def special_unit(unit: int):
    """(Startindex, Fachzahl, Name) fuer Einheiten mit eigenem Nummernbereich, sonst None."""
    if unit == A2L_LITE_UNIT:
        return 24, 4, "AMS lite"
    if unit == 32:
        return 28, 9, "AMS 3H"
    if 33 <= unit <= 39:
        return 37, 7, "AMS 3P"
    return None


def flat_index(unit: int, tray: int) -> int:
    if unit >= _HT_UNIT_MIN:
        return unit + tray
    special = special_unit(unit)
    if special:
        return special[0] + tray
    return unit * 4 + tray


def unit_tray(flat: int, unit_ids=()):
    """Umkehrung von flat_index(). unit_ids: vom Drucker gemeldete AMS-Einheiten."""
    if flat < 0:
        return None
    if flat >= _HT_UNIT_MIN:
        return flat, 0
    known = [u for u in unit_ids if special_unit(u)]
    for unit in [*known, A2L_LITE_UNIT, 32, 33]:
        base, size, _ = special_unit(unit)
        if base <= flat < base + size:
            return unit, flat - base
    return flat // 4, flat % 4


def decode_snow(snow: int):
    """Feld "device.extruder.info[].snow" (Einheit * 256 + Fach).

    Rueckgabe: ("tray", flacher Index), ("external", None) oder (None, None).
    """
    if snow in (0xFF, 0xFFFF):
        return None, None
    unit, tray = snow >> 8, snow & 0xFF
    if unit in (254, 255):
        return (None, None) if tray == 0xFF else ("external", None)
    if tray == 0xFF:
        return None, None
    return "tray", flat_index(unit, tray)


def local_tray_now(tray_now: int, unit_trays: dict) -> int:
    """ "ams.tray_now" kann bei Sonder-Einheiten die Fachnummer innerhalb der Einheit sein.

    unit_trays: {Einheit: {gemeldete Fachnummern}}. Gehoert der Wert zu keiner normalen
    Einheit, aber zu einer Sonder-Einheit, wird er in den flachen Index umgerechnet.
    """
    if tray_now in (254, 255) or tray_now // 4 in unit_trays:
        return tray_now
    for unit, trays in unit_trays.items():
        if special_unit(unit) and tray_now in trays:
            return flat_index(unit, tray_now)
    return tray_now
