"""Anbindung: UltiMaker MakerBot (Method-Reihe, Replicator+, Sketch-Reihe).

JSON-RPC auf TCP-Port 9999, Anmeldung ueber HTTP (/auth, Port 80) mit Bestaetigung
am Drucker. Nach der Community-Bibliothek github.com/tjhorner/makerbot-rpc;
vom Hersteller nicht dokumentiert.
"""

import itertools
import json
import socket
import struct
import time
import urllib.parse
import uuid
import zlib

from drucker_dashboard.printers.lan import PollingConnection, request_json, rounded

CLIENT = {"client_id": "MakerWare", "client_secret": "secret"}  # fest im Protokoll
BLOCK = 50000


def _json_end(buf: bytes) -> int:
    """Ende (exklusiv) des JSON-Objekts am Pufferanfang, 0 = noch unvollstaendig."""
    depth, in_text, escaped = 0, False, False
    for i, byte in enumerate(buf):
        if in_text:
            if escaped:
                escaped = False
            elif byte == 0x5C:
                escaped = True
            elif byte == 0x22:
                in_text = False
        elif byte == 0x22:
            in_text = True
        elif byte in b"{[":
            depth += 1
        elif byte in b"}]":
            depth -= 1
            if depth <= 0:
                return i + 1
    return 0


class Rpc:
    """Eine JSON-RPC-Verbindung; der Strom enthaelt JSON und (Kamera) Binaerdaten."""

    def __init__(self, host, port, timeout=8):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.buf = b""
        self.ids = itertools.count(1)
        self.info = None  # letzte system_notification
        self.got_info = False

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def _fill(self):
        chunk = self.sock.recv(65536)
        if not chunk:
            raise ConnectionError("MakerBot hat die Verbindung geschlossen.")
        self.buf += chunk
        if len(self.buf) > 16_000_000:
            raise ConnectionError("MakerBot sendet unerwartete Daten.")

    def read(self):
        """Liefert ("json", Objekt) oder ("jpeg", Bytes)."""
        while True:
            self.buf = self.buf.lstrip()  # nur zwischen Nachrichten
            if self.buf[:1] == b"{":
                end = _json_end(self.buf)
                if end:
                    raw, self.buf = self.buf[:end], self.buf[end:]
                    msg = json.loads(raw.decode("utf-8", errors="replace"))
                    if msg.get("method") in ("system_notification", "state_notification"):
                        self.info = (msg.get("params") or {}).get("info") or {}
                        self.got_info = True
                    if msg.get("method") == "camera_frame":
                        return "jpeg", self._read_frame()
                    return "json", msg
            elif self.buf:
                raise ConnectionError("MakerBot sendet unerwartete Daten.")
            self._fill()

    def _need(self, n):
        while len(self.buf) < n:
            self._fill()

    def _read_frame(self):
        # Entweder 16-Byte-Kopf (Gesamtlaenge, Breite, Hoehe, Format) + Bild oder direkt ein JPEG.
        # Nicht vorab von Leerraum befreien: der Kopf beginnt mit Nullbytes.
        self._need(1)
        self.buf = self.buf.lstrip(b"\r\n")
        self._need(2)
        if self.buf[:2] == b"\xff\xd8":
            while (end := self.buf.find(b"\xff\xd9")) < 0:
                self._fill()
            end += 2
        else:
            self._need(16)
            end = struct.unpack(">I", self.buf[:4])[0] - 16
            self.buf = self.buf[16:]
            if not 0 < end < 16_000_000:
                raise ConnectionError("MakerBot: unbekanntes Kameraformat.")
            self._need(end)
        frame, self.buf = self.buf[:end], self.buf[end:]
        return frame

    def send(self, method, params=None):
        request_id = str(next(self.ids))
        message = {"id": request_id, "jsonrpc": "2.0", "method": method, "params": params or {}}
        self.sock.sendall(json.dumps(message).encode())
        return request_id

    def call(self, method, params=None):
        request_id = self.send(method, params)
        while True:
            kind, msg = self.read()
            if kind == "json" and str(msg.get("id")) == request_id:
                if msg.get("error"):
                    raise RuntimeError(f"MakerBot: {msg['error'].get('message') or msg['error']}")
                return msg.get("result")


class MakerBotConnection(PollingConnection):
    LABEL = "MakerBot"

    def __init__(self, printer_cfg, save_secret=None):
        super().__init__(printer_cfg, save_secret)
        self._answer_code = None

    def _auth_get(self, **params):
        url = f"http://{self.cfg['ip']}/auth?" + urllib.parse.urlencode(dict(CLIENT, **params))
        return request_json(url)[1]

    def _access_token(self):
        if not self.cfg.get("auth_code"):
            if not self._answer_code:
                self._answer_code = self._auth_get(response_type="code").get("answer_code")
            reply = self._auth_get(response_type="answer", answer_code=self._answer_code)
            if reply.get("answer") != "accepted":
                if reply.get("answer") not in (None, "pending"):
                    self._answer_code = None
                raise RuntimeError("Bitte die Kopplung am MakerBot bestaetigen (Drehknopf/Display).")
            self.remember("auth_code", reply.get("code"))
            self._answer_code = None
        reply = self._auth_get(response_type="token", context="jsonrpc", auth_code=self.cfg["auth_code"])
        if not reply.get("access_token"):
            self.cfg.pop("auth_code", None)
            raise RuntimeError("MakerBot: Anmeldung abgelaufen, bitte erneut am Drucker bestaetigen.")
        return reply["access_token"]

    def _open(self):
        token = self._access_token()
        rpc = Rpc(self.cfg["ip"], int(self.cfg.get("port") or 9999))
        try:
            rpc.hello = rpc.call("handshake") or {}
            rpc.call("authenticate", {"access_token": token})
        except Exception:
            rpc.close()
            raise
        return rpc

    def _refresh(self):
        rpc = self._open()
        try:
            rpc.sock.settimeout(5)
            last_ping = time.monotonic()
            while not self._stop:
                try:
                    rpc.read()
                except socket.timeout:  # noqa: UP041  (Python 3.9: kein TimeoutError)
                    pass
                if rpc.got_info:
                    self._apply(rpc.info)
                if time.monotonic() - last_ping > 10:
                    rpc.send("ping")
                    last_ping = time.monotonic()
        finally:
            rpc.close()

    def _apply(self, info):
        s = self.status
        heads = info.get("toolheads") or {}
        extruder = (heads.get("extruder") or [{}])[0]
        chamber = (heads.get("chamber") or [{}])[0]
        s["nozzle_temp"] = rounded(extruder.get("current_temperature"))
        s["nozzle_target_temp"] = rounded(extruder.get("target_temperature"))
        s["chamber_temp"] = rounded(chamber.get("current_temperature"))
        s["chamber_target_temp"] = rounded(chamber.get("target_temperature"))
        job = info.get("current_process")
        if not job:
            s.update(gcode_state="IDLE", progress=0, file_name="-", remaining_min=None)
        else:
            step = str(job.get("step") or "").lower()
            if job.get("cancelled"):
                state = "ABORTED"
            elif job.get("error") or step == "failed":
                state = "FAILED"
            elif job.get("complete"):
                state = "FINISH"
            elif step in ("suspended", "suspending"):
                state = "PAUSED"
            else:
                state = "PRINTING"
            s["gcode_state"] = state
            s["progress"] = job.get("progress") or 0
            if job.get("filename"):
                s["file_name"] = str(job["filename"]).rsplit("/", 1)[-1]
            remaining = job.get("time_remaining")
            active = state in ("PRINTING", "PAUSED")
            s["remaining_min"] = round(remaining / 60) if active and remaining else None
        self._ok()

    def _command(self, method, params=None):
        rpc = self._open()
        try:
            rpc.call(method, params)
        finally:
            rpc.close()

    def cancel_print(self):
        self._command("cancel")

    def camera_frame(self):
        rpc = self._open()
        try:
            rpc.send("request_camera_stream")
            end = time.monotonic() + 10
            while time.monotonic() < end:
                kind, data = rpc.read()
                if kind == "jpeg" and data[:2] == b"\xff\xd8":
                    return data
            raise RuntimeError("MakerBot liefert kein Kamerabild.")
        finally:
            rpc.close()

    def mjpeg_generator(self):
        """Laufendes Kamerabild als multipart/x-mixed-replace; Fehler beim Verbinden sofort melden."""
        rpc = self._open()

        def next_frame():
            while True:
                kind, data = rpc.read()
                if kind == "json" and msg_error(data):
                    raise RuntimeError(f"MakerBot: {msg_error(data)}")
                if kind == "jpeg" and data[:2] == b"\xff\xd8":
                    return data

        def msg_error(msg):
            error = msg.get("error")
            return (error.get("message") or str(error)) if isinstance(error, dict) else error

        try:
            rpc.sock.settimeout(5)
            rpc.send("request_camera_stream")
            try:
                first, single = next_frame(), False
            except socket.timeout:  # noqa: UP041  (Python 3.9: kein TimeoutError)
                # Kein Dauerstrom: Einzelbilder anfordern
                rpc.send("request_camera_frame")
                first, single = next_frame(), True
        except Exception:
            rpc.close()
            raise

        def frames():
            data = first
            try:
                while True:
                    head = f"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(data)}\r\n\r\n"
                    yield head.encode() + data + b"\r\n"
                    if single:
                        time.sleep(0.5)
                        rpc.send("request_camera_frame")
                    data = next_frame()
            except (OSError, RuntimeError):
                return
            finally:
                rpc.close()

        return frames()

    def send_print(self, local_path, filename, on_progress=None):
        with open(local_path, "rb") as f:
            content = f.read()
        file_id = str(uuid.uuid4())
        rpc = self._open()
        try:
            rpc.sock.settimeout(60)
            rpc.call("print", {"filepath": filename, "transfer_wait": True})
            rpc.call("process_method", {"method": "build_plate_cleared"})
            rpc.call(
                "put_init",
                {
                    "block_size": BLOCK,
                    "file_id": file_id,
                    "file_path": f"/current_thing/{filename}",
                    "length": len(content),
                },
            )
            for offset in range(0, len(content), BLOCK):
                part = content[offset : offset + BLOCK]
                # Die Rohdaten folgen unmittelbar auf put_raw, die Antwort kommt danach
                request_id = rpc.send("put_raw", {"file_id": file_id, "length": len(part)})
                rpc.sock.sendall(part)
                while True:
                    kind, msg = rpc.read()
                    if kind == "json" and str(msg.get("id")) == request_id:
                        break
                if msg.get("error"):
                    raise RuntimeError(f"MakerBot: {msg['error'].get('message') or msg['error']}")
                if on_progress:
                    on_progress(offset + len(part), len(content))
            rpc.call("put_term", {"crc": zlib.crc32(content), "file_id": file_id, "length": len(content)})
        finally:
            rpc.close()
