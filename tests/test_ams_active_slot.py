"""Zeiger auf das aktive AMS-Fach, wenn beim H2S eine Rolle leer laeuft."""

import pytest

from drucker_dashboard.printers.bambu.connection_class import PrinterConnection


def tray(i, kind="", color="FFFFFFFF"):
    return {"id": str(i), "tray_type": kind, "tray_color": color if kind else "00000000"}


FULL = [tray(0, "PA-GF", "353533FF"), tray(1, "PLA"), tray(2, "PLA", "FF0000FF"), tray(3)]
RUNOUT = [FULL[0], FULL[1], tray(2), FULL[3]]


def connection():
    return PrinterConnection({"id": "p", "name": "H2S", "ip": "127.0.0.1", "serial": "S", "access_code": "1"})


def report(conn, state, trays, now, tar):
    ams = {"ams": [{"id": "0", "tray": trays}], "tray_now": str(now), "tray_tar": str(tar)}
    conn._apply_print_report({"gcode_state": state, "ams": ams})
    return [s["slot"] for s in conn.status["ams"] if s["active"]]


@pytest.mark.parametrize("now,tar", [(0, 0), (0, 255), (255, 0), (255, 255)])
def test_runout_never_points_to_other_material(now, tar):
    conn = connection()
    assert report(conn, "RUNNING", FULL, 2, 2) == ["0-2"]
    assert report(conn, "PAUSE", RUNOUT, now, tar) == []
    assert report(conn, "PAUSE", RUNOUT, now, tar) == []
    refilled = [FULL[0], FULL[1], tray(2), tray(3, "PLA", "FF0000FF")]
    assert report(conn, "PAUSE", refilled, 3, 3) == ["0-3"]


def test_jump_before_pause_is_taken_back():
    conn = connection()
    report(conn, "RUNNING", FULL, 2, 2)
    report(conn, "RUNNING", FULL, 0, 0)
    assert report(conn, "PAUSE", RUNOUT, 0, 0) == []
    assert report(conn, "RUNNING", [*RUNOUT[:2], FULL[2], FULL[3]], 2, 2) == ["0-2"]


def test_planned_material_change_still_followed():
    conn = connection()
    report(conn, "RUNNING", FULL, 2, 2)
    assert report(conn, "RUNNING", FULL, 0, 0) == ["0-0"]
