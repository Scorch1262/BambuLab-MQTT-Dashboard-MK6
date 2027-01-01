"""Materialfaecher anderer Hersteller."""

import json

from drucker_dashboard.printers import slots
from drucker_dashboard.printers.anycubic import AnycubicConnection
from drucker_dashboard.printers.creality import CrealityConnection


def short(trays):
    return [(t["slot"], t["type"], t["color"], t["active"]) for t in trays]


def test_flashforge():
    detail = {
        "matlStationInfo": {
            "currentSlot": 2,
            "slotInfos": [
                {"slotId": 1, "hasFilament": False, "materialName": "", "materialColor": ""},
                {"slotId": 2, "hasFilament": True, "materialName": "PETG", "materialColor": "#FF0000"},
            ],
        }
    }
    trays, units = slots.flashforge(detail)
    assert short(trays) == [("0-0", "-", "transparent", False), ("0-1", "PETG", "#FF0000", True)]
    assert units[0]["label"] == "Materialstation"
    assert slots.flashforge({}) == ([], [])


def test_anycubic_merges_partial_reports():
    conn = AnycubicConnection({"id": "a", "ip": "10.0.0.5"})
    slot = {"index": 0, "type": "PLA", "color": [255, 0, 0], "status": 5, "consumables_percent": 80}
    box = {"id": 0, "temp": 35, "humidity": 24, "loaded_slot": 0, "slots": [slot]}
    conn.apply_report("multiColorBox", {"multi_color_box": [box]})
    conn.apply_report("multiColorBox", {"multi_color_box": [{"id": 0, "slots": []}]})
    assert short(conn.status["ams"]) == [("0-0", "PLA", "#ff0000", True)]
    assert conn.status["ams_units"][0]["humidity_raw"] == 24


def test_snapmaker():
    config = {
        "filament_exist": [True, False],
        "filament_type": ["PLA", "PETG"],
        "filament_sub_type": ["Matte", "NONE"],
        "filament_color_rgba": ["080A0DFF", "FFFFFFFF"],
    }
    trays, _ = slots.snapmaker(config, "extruder")
    assert short(trays) == [("0-0", "PLA Matte", "#080A0D", True), ("0-1", "-", "transparent", False)]


def test_qidi():
    catalog = slots.qidi_catalog("[colordict]\n1 = #FAFAFA\n[fila1]\nfilament = PLA\nmin_temp = 190\n")
    variables = {"box_count": 1, "last_load_slot": "slot0", "slot0": 2, "filament_slot0": 1, "color_slot0": 1}
    variables.update({"slot1": 0, "slot2": 1, "filament_slot2": "QFG00", "color_slot2": ["228332"]})
    trays, units = slots.qidi(variables, catalog, {1: {"temperature": 30.4, "humidity": 18}})
    assert short(trays)[:3] == [
        ("1-0", "PLA", "#FAFAFA", True),
        ("1-1", "-", "transparent", False),
        ("1-2", "QFG00", "#228332", False),
    ]
    assert (units[0]["temp"], units[0]["humidity_raw"]) == (30, 18)


def test_cfs_klipper():
    box = {
        "same_material": [["005001", "0ffffff", ["T1A"], "PLA"]],
        "T1": {
            "state": "connect",
            "filament": "A",
            "temperature": "27",
            "dry_and_humidity": "34",
            "material_type": ["005001", "-1", "-1", "-1"],
            "color_value": ["0ffffff", "-1", "-1", "-1"],
        },
        "T2": {"state": "None"},
    }
    trays, units = slots.cfs_klipper(box)
    assert short(trays)[:2] == [("1-0", "PLA", "#ffffff", True), ("1-1", "-", "transparent", False)]
    assert len(units) == 1 and units[0]["temp"] == 27


def test_cfs_over_websocket(monkeypatch):
    material = {"id": 2, "type": "PETG", "color": "#0000000", "percent": 63, "state": 1, "selected": 1}
    info = {"materialBoxs": [{"id": 0, "type": 1, "materials": [{"id": 0}]}, {"id": 1, "materials": [material]}]}

    class Socket:
        def __init__(self, *_a, **_k):
            pass

        def send(self, _text):
            pass

        def recv(self):
            return json.dumps({"boxsInfo": info})

        def close(self):
            pass

    monkeypatch.setattr("drucker_dashboard.printers.creality.WebSocket", Socket)
    conn = CrealityConnection({"id": "c", "ip": "10.0.0.5", "type": "creality_k2"})
    conn._apply_slots({})
    assert short(conn.status["ams"]) == [("1-2", "PETG", "#000000", True)]
    assert conn.status["ams"][0]["remain"] == 63


def test_slot_objects_only_when_present():
    conn = CrealityConnection({"id": "c", "ip": "10.0.0.5", "type": "snapmaker_u1"})
    assert conn._find_slot_objects(["toolhead", "print_task_config", "box"]) == ["print_task_config", "toolhead"]
    other = CrealityConnection({"id": "d", "ip": "10.0.0.6", "type": "octoprint"})
    assert other._find_slot_objects(["box"]) == []
