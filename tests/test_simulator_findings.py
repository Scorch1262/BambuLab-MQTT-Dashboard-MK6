import json
import socket

import pytest

from drucker_dashboard.gcode.targets import _gcode_model_key
from drucker_dashboard.printers.anycubic import AnycubicConnection
from drucker_dashboard.printers.creality import CrealityConnection
from drucker_dashboard.printers.elegoo import ElegooConnection
from drucker_dashboard.printers.makerbot import MakerBotConnection


@pytest.mark.parametrize(
    "last,state", [("finished", "FINISH"), ("failed", "FAILED"), ("stoped", "ABORTED"), (None, "IDLE")]
)
def test_anycubic_end_of_job(last, state):
    conn = AnycubicConnection({"id": "a", "ip": "10.0.0.5"})
    data = {"state": "free", "project": None}
    if last:
        data["last_project"] = {"state": last, "filename": "a.gcode", "progress": 100, "remain_time": 3}
    conn.apply_report("info", data)
    assert conn.status["gcode_state"] == state
    assert conn.status["remaining_min"] is None


def test_anycubic_camera_uses_session_url(monkeypatch):
    conn = AnycubicConnection({"id": "a", "ip": "10.0.0.5"})
    sent = []

    def publish(kind, action, data=None):
        sent.append(action)
        if action == "startCapture":
            conn.apply_report("video", {"urls": {"rtspUrl": "http://192.168.9.9:18088/live/abc"}})

    monkeypatch.setattr(conn, "publish", publish)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    assert conn.start_capture() == "http://10.0.0.5:18088/live/abc"
    assert sent == ["stopCapture", "startCapture"]


def test_elegoo_resin_time_and_progress():
    conn = ElegooConnection({"id": "e", "ip": "10.0.0.5"})
    info = {"Status": 3, "CurrentLayer": 54, "TotalLayer": 100, "CurrentTicks": 960_000, "TotalTicks": 1_800_000}
    conn._apply({"CurrentStatus": [1], "PrintInfo": info})
    assert (conn.status["progress"], conn.status["remaining_min"]) == (54.0, 14)


@pytest.mark.parametrize("name", ["XL", "XLP", "XLP5T", "XL5IS", "Original Prusa XL+ 2T"])
def test_prusa_xl_plus_models(name):
    assert _gcode_model_key(name) == "xl"


@pytest.mark.parametrize("ptype,name", [("snapmaker_u1", "temperature_sensor cavity"), ("qidi", "heater_generic hot")])
def test_chamber_sensor_names(monkeypatch, ptype, name):
    conn = CrealityConnection({"id": "c", "ip": "10.0.0.5", "type": ptype})
    monkeypatch.setattr(conn, "_get", lambda _p: {"result": {"objects": ["extruder", name]}})
    conn._discover_objects()
    assert conn._chamber_object_name == name


def test_snapmaker_camera(monkeypatch):
    conn = CrealityConnection({"id": "c", "ip": "10.0.0.5", "type": "snapmaker_u1"})
    sent = []

    class Socket:
        def __init__(self, *_a, **_k):
            pass

        def send(self, text):
            sent.append(json.loads(text)["method"])

        def recv(self):
            return json.dumps({"id": 4711, "result": {}})

        def close(self):
            pass

    monkeypatch.setattr("drucker_dashboard.printers.creality.WebSocket", Socket)
    monkeypatch.setattr(conn, "_monitor_image", lambda: b"\xff\xd8x\xff\xd9")
    monkeypatch.setattr("time.sleep", lambda _s: None)
    assert b"\xff\xd8x" in next(conn.monitor_generator())
    assert sent == ["camera.start_monitor"]


def test_makerbot_single_frames(monkeypatch):
    """Ohne Dauerstrom werden Einzelbilder angefordert."""

    class Rpc:
        sock = type("S", (), {"settimeout": lambda *_: None})()
        sent = []

        def send(self, method):
            self.sent.append(method)

        def close(self):
            pass

    def read(self):
        if self.sent[-1] == "request_camera_stream":
            raise socket.timeout  # noqa: UP041
        return "jpeg", b"\xff\xd8x\xff\xd9"

    Rpc.read = read
    conn = MakerBotConnection({"id": "m", "ip": "10.0.0.5"})
    monkeypatch.setattr(conn, "_open", Rpc)
    assert b"\xff\xd8x" in next(conn.mjpeg_generator())
    assert Rpc.sent == ["request_camera_stream", "request_camera_frame"]
