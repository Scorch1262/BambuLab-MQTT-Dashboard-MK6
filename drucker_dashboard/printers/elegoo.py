"""Anbindung: Elegoo Centauri Carbon (SDCP ueber WebSocket, Port 3030).

Protokoll nach cbd-tech/SDCP und github.com/ChestnutLabs/printer-protocol-orchard.
Der Centauri Carbon 2 nutzt ein anderes (MQTT-)Protokoll und wird nicht unterstuetzt.
Neptune/OrangeStorm laufen ueber Moonraker (siehe creality.py).
"""

import hashlib
import json
import secrets
import socket
import threading
import time
import urllib.request
import uuid

from drucker_dashboard.printers.http import _build_multipart_body
from drucker_dashboard.printers.lan import PollingConnection, rounded
from drucker_dashboard.printers.websocket import WebSocket

CMD_STATUS, CMD_START, CMD_STOP, CMD_VIDEO = 0, 128, 130, 386
CHUNK = 1024 * 1024
START_ERRORS = {
    1: "Drucker beschaeftigt",
    2: "Datei nicht gefunden",
    3: "Pruefsumme falsch",
    4: "Datei nicht lesbar",
    5: "ungueltiges Format",
    6: "Datei fuer ein anderes Modell",
}


def job_state(machine: list, job: int) -> str:
    """CurrentStatus (Geraet) und PrintInfo.Status (Auftrag) auf die Dashboard-Zustaende abbilden."""
    if job in (5, 6):
        return "PAUSED"
    if job == 8:
        return "ABORTED"
    if job == 9:
        return "FINISH"
    if job == 14:
        return "FAILED"
    if job:
        return "PRINTING"
    return "IDLE" if not machine or 0 in machine else "BUSY"


class ElegooConnection(PollingConnection):
    LABEL = "Elegoo-Drucker"

    def __init__(self, printer_cfg, save_secret=None):
        super().__init__(printer_cfg, save_secret)
        self._ws = None
        self._lock = threading.Lock()
        self._mainboard = ""
        self._device_id = ""
        self._acks = {}
        self.camera_url = ""

    def _discover(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(2)
            try:
                s.sendto(b"M99999", (self.cfg["ip"], 3000))
                reply = json.loads(s.recv(4096).decode("utf-8", errors="ignore"))
            except (OSError, ValueError):
                return
        self._device_id = reply.get("Id") or ""
        self._mainboard = (reply.get("Data") or {}).get("MainboardID") or ""

    def _send(self, cmd, data=None):
        request_id = secrets.token_hex(8)
        message = {
            "Id": self._device_id,
            "Data": {
                "Cmd": cmd,
                "Data": data or {},
                "RequestID": request_id,
                "MainboardID": self._mainboard,
                "TimeStamp": int(time.time()),
                "From": 0,
            },
            "Topic": f"sdcp/request/{self._mainboard}",
        }
        with self._lock:
            if not self._ws:
                raise RuntimeError("Elegoo-Drucker ist nicht verbunden.")
            self._ws.send(json.dumps(message))
        return request_id

    def _refresh(self):
        self._discover()
        port = int(self.cfg.get("port") or 3030)
        ws = WebSocket(self.cfg["ip"], port, "/websocket", timeout=8)
        self._ws = ws
        try:
            last = 0.0
            ws.sock.settimeout(15)
            while not self._stop:
                if time.monotonic() - last >= self.POLL_INTERVAL_SEC:
                    self._send(CMD_STATUS)
                    last = time.monotonic()
                self._handle(ws.recv())
        finally:
            self._ws = None
            ws.close()

    def _handle(self, text):
        try:
            msg = json.loads(text)
        except ValueError:
            return  # z. B. "pong"
        if not isinstance(msg, dict):
            return
        self._mainboard = msg.get("MainboardID") or (msg.get("Data") or {}).get("MainboardID") or self._mainboard
        data = msg.get("Data") if isinstance(msg.get("Data"), dict) else {}
        if "/response/" in str(msg.get("Topic")) and data.get("RequestID"):
            self._acks[data["RequestID"]] = data.get("Data") or {}
        status = msg.get("Status")
        if isinstance(status, dict):
            self._apply(status)

    def _apply(self, st):
        s = self.status
        info = st.get("PrintInfo") or {}
        machine = st.get("CurrentStatus")
        machine = machine if isinstance(machine, list) else [machine]
        s["gcode_state"] = job_state(machine, int(info.get("Status") or 0))
        s["file_name"] = info.get("Filename") or "-"
        # Resin-Drucker (ohne Duese) zaehlen die Zeit in Millisekunden und melden keinen Fortschritt
        resin = "TempOfNozzle" not in st
        progress = info.get("Progress")
        if progress is None and info.get("TotalLayer"):
            progress = 100 * (info.get("CurrentLayer") or 0) / info["TotalLayer"]
        s["progress"] = round(float(progress or 0), 1)
        total, current = info.get("TotalTicks"), info.get("CurrentTicks")
        active = s["gcode_state"] in ("PRINTING", "PAUSED")
        per_minute = 60_000 if resin else 60
        s["remaining_min"] = (
            round(max(total - current, 0) / per_minute) if active and total and current is not None else None
        )
        s["nozzle_temp"] = rounded(st.get("TempOfNozzle"))
        s["nozzle_target_temp"] = rounded(st.get("TempTargetNozzle"))
        s["bed_temp"] = rounded(st.get("TempOfHotbed"))
        s["bed_target_temp"] = rounded(st.get("TempTargetHotbed"))
        s["chamber_temp"] = rounded(st.get("TempOfBox"))
        s["chamber_target_temp"] = rounded(st.get("TempTargetBox"))
        self._ok()

    def _wait_ack(self, request_id, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if request_id in self._acks:
                return self._acks.pop(request_id)
            time.sleep(0.1)
        raise RuntimeError("Elegoo-Drucker hat den Befehl nicht bestaetigt.")

    def video_url(self):
        """Kamerastream einschalten und dessen Adresse liefern (FDM: MJPEG, Port 3031; Resin: RTSP)."""
        url = ""
        try:
            url = self._wait_ack(self._send(CMD_VIDEO, {"Enable": 1}), 5).get("VideoUrl") or ""
        except RuntimeError:
            pass
        url = url or f"http://{self.cfg['ip']}:3031/video"
        return url if "://" in url else "http://" + url

    def cancel_print(self):
        self._send(CMD_STOP)

    def send_print(self, local_path, filename, on_progress=None):
        with open(local_path, "rb") as f:
            content = f.read()
        md5 = hashlib.md5(content).hexdigest()  # vom Protokoll vorgegeben
        transfer = uuid.uuid4().hex
        url = f"http://{self.cfg['ip']}:{int(self.cfg.get('port') or 3030)}/uploadFile/upload"
        for offset in range(0, len(content), CHUNK):
            boundary = uuid.uuid4().hex
            fields = [
                ("S-File-MD5", md5),
                ("Check", "1"),
                ("Offset", str(offset)),
                ("Uuid", transfer),
                ("TotalSize", str(len(content))),
            ]
            body = _build_multipart_body(boundary, fields, [("File", filename, content[offset : offset + CHUNK])])
            headers = {"Content-Type": "multipart/form-data; boundary=" + boundary}
            req = urllib.request.Request(url, data=body, method="POST", headers=headers)
            with urllib.request.urlopen(req, timeout=60) as resp:
                reply = json.loads(resp.read().decode("utf-8", errors="ignore") or "{}")
            if reply.get("code") != "000000":
                raise RuntimeError(f"Elegoo lehnte den Upload ab: {reply.get('messages') or reply.get('code')}")
            if on_progress:
                on_progress(min(offset + CHUNK, len(content)), len(content))
        time.sleep(1)  # Firmware braucht Zeit, um die Datei zu schliessen
        start = {
            "Filename": filename,
            "StartLayer": 0,
            "Calibration_switch": 0,
            "PrintPlatformType": 0,
            "Tlp_Switch": 0,
            "slot_map": [],
        }
        ack = self._wait_ack(self._send(CMD_START, start)).get("Ack")
        if ack:
            raise RuntimeError(f"Elegoo startet den Druck nicht: {START_ERRORS.get(ack, ack)}")
