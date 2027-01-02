"""Nachgebaute Drucker (OctoPrint, Moonraker, PrusaLink) und ein kleiner MQTT-Broker fuer die Tests."""

import json
import socket
import struct
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATE = {"octo": "Operational", "moon": "standby", "prusa": "IDLE", "completion": None}


class H(BaseHTTPRequestHandler):
    log = []

    def log_message(s, *a):
        pass

    def j(s, o, code=200):
        b = json.dumps(o).encode()
        s.send_response(code)
        s.send_header("Content-Type", "application/json")
        s.send_header("Content-Length", str(len(b)))
        s.end_headers()
        s.wfile.write(b)

    def auth(s):
        if not s.headers.get("Authorization", "").startswith("Digest "):
            s.send_response(401)
            s.send_header("WWW-Authenticate", 'Digest realm="P", nonce="abc", qop="auth"')
            s.send_header("Content-Length", "0")
            s.end_headers()
            return False
        return True

    def body(s):
        return s.rfile.read(int(s.headers.get("Content-Length", 0)))

    def do_GET(s):
        p = s.path
        if p == "/api/printer":
            return s.j({"state": {"text": STATE["octo"]}, "temperature": {}})
        if p.startswith("/api/job"):
            return s.j({"job": {"file": {"name": None}}, "progress": {"completion": STATE["completion"]}})
        if p.startswith("/printer/objects/query"):
            return s.j({"result": {"status": {"print_stats": {"state": STATE["moon"]}}}})
        if p.startswith("/printer/") or p.startswith("/server/"):
            return s.j({"result": {"objects": [], "job_totals": {}}})
        if p.startswith("/api/v1/printer") or p == "/api/v1/print_job":
            return s.j({"message": "no"}, 404)
        if not s.auth():
            return
        if p == "/api/v1/status":
            return s.j({"printer": {"state": STATE["prusa"]}})
        if p == "/api/v1/storage":
            return s.j({"storage_list": [{"path": "/usb", "type": "USB", "available": True}]})
        s.j({}, 404)

    def do_POST(s):
        s.body()
        if s.path == "/api/files/local":
            return s.j({"done": True, "effectivePrint": True}, 201)
        if s.path == "/server/files/upload":
            return s.j({"result": {"print_started": True}}, 201)
        if s.path.startswith("/api/v1/"):
            return s.j({"message": "ok", "id": "x", "key": "k"}, 201)
        s.j({}, 200)

    def do_PUT(s):
        if not s.auth():
            s.body()
            return
        s.body()
        s.j({}, 201)

    def do_DELETE(s):
        s.j({}, 204)


def http(port):
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# Minimaler MQTT-3.1.1-Broker (QoS 0, mit retain)
class Broker:
    def __init__(s, port):
        s.msgs = []
        s.clients = {}
        s.retained = {}
        s.sock = socket.socket()
        s.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.sock.bind(("127.0.0.1", port))
        s.sock.listen()
        threading.Thread(target=s._accept, daemon=True).start()

    def _accept(s):
        while True:
            c, _ = s.sock.accept()
            threading.Thread(target=s._client, args=(c,), daemon=True).start()

    def _read(s, c, n):
        b = b""
        while len(b) < n:
            d = c.recv(n - len(b))
            if not d:
                raise EOFError
            b += d
        return b

    @staticmethod
    def _pkt(h, body):
        n = len(body)
        length = bytearray()
        while True:
            d = n % 128
            n //= 128
            length.append(d | (128 if n else 0))
            if not n:
                break
        return bytes([h]) + bytes(length) + body

    def publish(s, topic, payload, retain=False):
        if retain:
            s.retained[topic] = payload
        body = struct.pack(">H", len(topic.encode())) + topic.encode() + payload.encode()
        for c, subs in list(s.clients.items()):
            if any(s._match(f, topic) for f in subs):
                try:
                    c.sendall(s._pkt(0x30, body))
                except OSError:
                    pass

    @staticmethod
    def _match(f, t):
        f = f.split("/")
        t = t.split("/")
        for i, p in enumerate(f):
            if p == "#":
                return True
            if i >= len(t) or (p != "+" and p != t[i]):
                return False
        return len(f) == len(t)

    def _client(s, c):
        try:
            while True:
                h = s._read(c, 1)[0]
                mult = 1
                n = 0
                while True:
                    d = s._read(c, 1)[0]
                    n += (d & 127) * mult
                    mult *= 128
                    if not d & 128:
                        break
                b = s._read(c, n) if n else b""
                t = h >> 4
                if t == 1:
                    s.clients[c] = []
                    c.sendall(b"\x20\x02\x00\x00")
                elif t == 8:
                    pid = b[:2]
                    i = 2
                    codes = b""
                    new = []
                    while i < len(b):
                        size = struct.unpack(">H", b[i : i + 2])[0]
                        f = b[i + 2 : i + 2 + size].decode()
                        i += 3 + size
                        new.append(f)
                        codes += b"\x00"
                    s.clients[c] += new
                    c.sendall(s._pkt(0x90, pid + codes))
                    for tp, pl in s.retained.items():
                        if any(s._match(f, tp) for f in new):
                            c.sendall(s._pkt(0x31, struct.pack(">H", len(tp.encode())) + tp.encode() + pl.encode()))
                elif t == 3:
                    size = struct.unpack(">H", b[:2])[0]
                    tp = b[2 : 2 + size].decode()
                    off = 2 + size + (2 if h & 6 else 0)
                    pl = b[off:].decode(errors="replace")
                    s.msgs.append((tp, pl))
                    if h & 6:
                        c.sendall(b"\x40\x02" + b[2 + size : 4 + size])
                    s.publish(tp, pl, bool(h & 1))
                elif t == 12:
                    c.sendall(b"\xd0\x00")
                elif t == 14:
                    break
        except (EOFError, OSError):
            pass
        finally:
            s.clients.pop(c, None)
