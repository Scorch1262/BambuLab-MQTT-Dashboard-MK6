"""Neue LAN-Anbindungen gegen kleine nachgebaute Drucker (ohne Hardware)."""

import base64
import hashlib
import json
import socket
import struct
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from drucker_dashboard.printers.elegoo import ElegooConnection, job_state
from drucker_dashboard.printers.flashforge import FlashforgeConnection
from drucker_dashboard.printers.makerbot import MakerBotConnection
from drucker_dashboard.printers.snapmaker import SnapmakerConnection
from drucker_dashboard.printers.ultimaker import UltimakerConnection


def serve_http(reply):
    """reply(method, path, headers, body) -> (status, dict)"""

    class Handler(BaseHTTPRequestHandler):
        def _handle(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            code, data = reply(self.command, self.path, self.headers, body)
            raw = json.dumps(data).encode() if data is not None else b""
            self.send_response(code)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        do_GET = do_POST = _handle

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def cfg(port, **extra):
    return dict({"id": "p", "ip": "127.0.0.1", "port": port}, **extra)


def test_flashforge(tmp_path):
    seen = []

    def reply(method, path, headers, body):
        seen.append((path, headers, body))
        detail = {"status": "printing", "printProgress": 0.45, "estimatedTime": 600, "rightTemp": 209, "platTemp": 58}
        return 200, {"code": 0, "detail": detail}

    server = serve_http(reply)
    conn = FlashforgeConnection(cfg(server.server_port, serial="SN", access_code="abc"))
    conn._refresh()
    assert conn.status["gcode_state"] == "PRINTING"
    assert (conn.status["progress"], conn.status["remaining_min"]) == (45.0, 10)
    assert conn.status["chamber_temp"] is None
    conn.cancel_print()
    assert json.loads(seen[-1][2])["payload"]["args"]["action"] == "cancel"
    file = tmp_path / "a.gcode"
    file.write_text("G28\n")
    conn.send_print(str(file), "a.gcode")
    assert seen[-1][0] == "/uploadGcode" and seen[-1][1]["printNow"] == "true"
    assert b'name="gcodeFile"; filename="a.gcode"' in seen[-1][2]
    server.shutdown()


def test_snapmaker_waits_for_touchscreen(tmp_path):
    state = {"confirmed": False}

    def reply(method, path, headers, body):
        if path.endswith("/connect"):
            return 200, {"token": "T"}
        if "/status" in path:
            if not state["confirmed"]:
                return 204, None
            return 200, {"status": "RUNNING", "progress": 0.5, "remainingTime": 120, "fileName": "a.gcode"}
        return 200, {}

    server = serve_http(reply)
    saved = []
    conn = SnapmakerConnection(cfg(server.server_port), lambda: saved.append(True))
    conn._refresh()
    assert not conn.status["connected"] and "Touchscreen" in conn.status["error"]
    state["confirmed"] = True
    conn._refresh()
    assert conn.status["gcode_state"] == "PRINTING" and conn.status["remaining_min"] == 2
    assert conn.cfg["token"] == "T" and saved
    server.shutdown()


@pytest.mark.parametrize(
    "machine,job,expected",
    [([0], 0, "IDLE"), ([1], 13, "PRINTING"), ([1], 6, "PAUSED"), ([0], 9, "FINISH"), ([0], 8, "ABORTED")],
)
def test_elegoo_states(machine, job, expected):
    assert job_state(machine, job) == expected


def test_elegoo_websocket():
    server = socket.create_server(("127.0.0.1", 0))

    def run():
        client, _ = server.accept()
        request = client.recv(4096).decode()
        key = request.split("Sec-WebSocket-Key: ")[1].split("\r\n")[0]
        accept = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        client.sendall(b"HTTP/1.1 101 Switching\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
        payload = json.dumps(
            {
                "MainboardID": "abc",
                "Status": {
                    "CurrentStatus": [1],
                    "TempOfNozzle": 210.4,
                    "PrintInfo": {"Status": 13, "Progress": 40, "CurrentTicks": 60, "TotalTicks": 360},
                },
            }
        ).encode()
        client.sendall(b"\x81\x7e" + struct.pack(">H", len(payload)) + payload)
        client.recv(4096)
        client.close()

    threading.Thread(target=run, daemon=True).start()
    conn = ElegooConnection(cfg(server.getsockname()[1]))
    with pytest.raises(ConnectionError):
        conn._refresh()
    assert conn.status["gcode_state"] == "PRINTING"
    assert (conn.status["progress"], conn.status["remaining_min"], conn.status["nozzle_temp"]) == (40.0, 5, 210.4)


class FakeMakerBot:
    """JSON-RPC-Gegenstelle mit Kamerabild und Dateiempfang."""

    JPEG = b"\xff\xd8\xff\xdb" + b"x" * 100 + b"\xff\xd9"

    def __init__(self):
        self.server = socket.create_server(("127.0.0.1", 0))
        self.port = self.server.getsockname()[1]
        self.methods, self.received, self.crc = [], b"", None
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            client, _ = self.server.accept()
            threading.Thread(target=self._talk, args=(client,), daemon=True).start()

    def _talk(self, client):
        buf, raw_left, raw_id = b"", 0, None
        decoder = json.JSONDecoder()
        while True:
            chunk = client.recv(65536)
            if not chunk:
                return
            buf += chunk
            while buf:
                if raw_left:
                    part, buf = buf[:raw_left], buf[raw_left:]
                    self.received += part
                    raw_left -= len(part)
                    if not raw_left:
                        client.sendall(json.dumps({"id": raw_id, "result": True}).encode())
                    continue
                if not buf.startswith(b"{"):
                    return
                try:
                    msg, end = decoder.raw_decode(buf.decode("latin-1"))
                except ValueError:
                    break
                buf = buf[end:]
                self.methods.append(msg["method"])
                if msg["method"] == "put_raw":
                    raw_left, raw_id = msg["params"]["length"], msg["id"]
                    continue
                if msg["method"] == "put_term":
                    self.crc = msg["params"]["crc"]
                client.sendall(json.dumps({"id": msg["id"], "result": {}}).encode())
                if msg["method"] == "request_camera_stream":
                    header = struct.pack(">IIII", len(self.JPEG) + 16, 640, 480, 2)
                    client.sendall(b'{"method":"camera_frame","params":{}}' + header + self.JPEG)


def test_makerbot(tmp_path):
    bot = FakeMakerBot()
    answers = iter(["pending", "accepted"])

    def reply(method, path, headers, body):
        if "response_type=code" in path:
            return 200, {"answer_code": "c"}
        if "response_type=answer" in path:
            return 200, {"answer": next(answers), "code": "perm"}
        return 200, {"access_token": "tok"}

    http = serve_http(reply)
    conn = MakerBotConnection(cfg(bot.port, ip=f"127.0.0.1:{http.server_port}"))
    conn.cfg["ip"] = "127.0.0.1"
    conn._auth_get = lambda **p: reply("GET", "&".join(f"{k}={v}" for k, v in p.items()), {}, b"")[1]
    with pytest.raises(RuntimeError, match="bestaetigen"):
        conn._access_token()
    assert conn._access_token() == "tok" and conn.cfg["auth_code"] == "perm"

    assert conn.camera_frame() == bot.JPEG
    file = tmp_path / "a.makerbot"
    file.write_bytes(bytes(range(256)) * 500)
    conn.send_print(str(file), "a.makerbot")
    assert bot.received == file.read_bytes() and bot.crc == zlib.crc32(file.read_bytes())

    conn._apply({"current_process": {"step": "suspended", "progress": 30, "time_remaining": 300}})
    assert (conn.status["gcode_state"], conn.status["remaining_min"]) == ("PAUSED", 5)
    conn._apply({"current_process": {"step": "printing", "cancelled": True}})
    assert conn.status["gcode_state"] == "ABORTED"
    conn._apply({"current_process": None})
    assert conn.status["gcode_state"] == "IDLE"
    http.shutdown()


@pytest.mark.parametrize(
    "printer,job,state,busy",
    [
        ("printing", {"state": "paused"}, "PAUSED", False),
        ("printing", {"state": "wait_cleanup", "result": "Aborted"}, "ABORTED", True),
        ("printing", {"state": "wait_cleanup", "result": "Finished"}, "FINISH", True),
        ("idle", None, "IDLE", False),
        ("error", {"state": "printing"}, "ERROR", False),
    ],
)
def test_ultimaker_job_state(printer, job, state, busy):
    conn = UltimakerConnection(cfg(80))
    conn.status["gcode_state"] = printer.upper()
    conn._apply_job_state(printer, job)
    assert (conn.status["gcode_state"], conn.status["awaiting_cleanup"]) == (state, busy)
