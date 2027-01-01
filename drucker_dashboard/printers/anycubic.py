"""Anbindung: Anycubic Kobra 3 / S1 / 4 / X im LAN-Modus (HTTP :18910, MQTT ueber TLS :9883).

Vom Hersteller nicht dokumentiert; Ablauf nach den Community-Projekten
github.com/chrisfore/anycubic_ha_local, github.com/rvanderp3/kobra-connect und
github.com/xtoro024/anycubic-lan-agent-cli. Der Drucker laesst nur eine LAN-Verbindung gleichzeitig zu.
"""

import base64
import hashlib
import json
import os
import random
import re
import secrets
import ssl
import string
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid

import paho.mqtt.client as mqtt

from drucker_dashboard.printers import aes, slots
from drucker_dashboard.printers.ffmpeg_mjpeg import mjpeg_frames
from drucker_dashboard.printers.http import _build_multipart_body
from drucker_dashboard.printers.lan import PollingConnection, request_json, rounded

PREFIX = "anycubic/anycubicCloud/v1"

# project.state laut Drucker -> Status des Dashboards
STATES = {
    "preheating": "PRINTING",
    "auto_leveling": "PRINTING",
    "vibrating": "PRINTING",
    "flow_calibrating": "PRINTING",
    "printing": "PRINTING",
    "resuming": "PRINTING",
    "resumed": "PRINTING",
    "updated": "PRINTING",
    "pausing": "PAUSED",
    "paused": "PAUSED",
    "finished": "FINISH",
    "failed": "FAILED",
    "stopped": "ABORTED",
    "stopping": "ABORTED",
    "stoped": "ABORTED",  # Schreibweise des Druckers
}


def sign(token: str, ts: int, nonce: str) -> str:
    first = hashlib.md5(token[:16].encode()).hexdigest()
    return hashlib.md5((first + str(ts) + nonce).encode()).hexdigest()


def decrypt_login(blob_b64: str, token: str, local_token: str) -> dict:
    iv = local_token.encode()[:16].ljust(16, b"\0")
    return json.loads(aes.decrypt_cbc(base64.b64decode(blob_b64), token[16:32].encode(), iv))


def handshake(host: str, port: int) -> dict:
    """Holt die MQTT-Anmeldedaten. Sie werden nur im Arbeitsspeicher gehalten."""
    _, info = request_json(f"http://{host}:{port}/info")
    if info.get("ctrlType") == "cloud":
        raise RuntimeError("Anycubic: Bitte am Drucker den LAN-Modus einschalten.")
    token, ctrl = info.get("token"), info.get("ctrlInfoUrl")
    if not token or not ctrl or not info.get("modelId"):
        raise RuntimeError("Anycubic: Dieses Modell unterstuetzt den LAN-Modus (Kobra 3/S1/4/X) nicht.")
    ts = int(time.time() * 1000)
    nonce = "".join(random.choices(string.ascii_letters + string.digits, k=6))
    query = urllib.parse.urlencode(
        {"ts": ts, "nonce": nonce, "sign": sign(token, ts, nonce), "did": secrets.token_hex(16).upper()}
    )
    # Immer die eingetragene Adresse verwenden, nicht die vom Geraet genannte
    path = urllib.parse.urlsplit(ctrl).path
    _, reply = request_json(f"http://{host}:{port}{path}?{query}", b"")
    if reply.get("code") != 200:
        raise RuntimeError(f"Anycubic: Anmeldung abgelehnt ({reply.get('message') or reply.get('code')}).")
    login = decrypt_login(reply["data"]["info"], token, reply["data"]["token"])
    broker = re.match(r"mqtts?://[^:]+:(\d+)", login.get("broker", ""))
    return dict(login, model_id=str(info["modelId"]), port=int(broker.group(1)) if broker else 9883)


END_STATES = ("finished", "failed", "stoped", "stopped")


class AnycubicConnection(PollingConnection):
    LABEL = "Anycubic-Drucker"
    SILENCE_SEC = 60  # so lange ohne Antwort: neu anmelden

    def __init__(self, printer_cfg, save_secret=None):
        super().__init__(printer_cfg, save_secret)
        self._client = None
        self._login = None
        self._last_report = 0.0
        self._upload_url = ""
        self.stream_url = ""
        self._video_url = ""
        self._video_report = threading.Event()
        self._boxes = {}

    def stop(self):
        super().stop()
        self._close()

    def _close(self):
        client, self._client = self._client, None
        if client:
            try:
                client.disconnect()
                client.loop_stop()
            except Exception:
                pass

    def _connect(self):
        login = handshake(self.cfg["ip"], int(self.cfg.get("port") or 18910))
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE  # selbst ausgestelltes Zertifikat des Druckers
        if login.get("devicecrt") and login.get("devicepk"):
            # ssl liest Zertifikate nur aus Dateien: kurz anlegen und sofort wieder loeschen
            with tempfile.TemporaryDirectory() as folder:
                cert, key = os.path.join(folder, "c.pem"), os.path.join(folder, "k.pem")
                for path, text in ((cert, login["devicecrt"]), (key, login["devicepk"])):
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(text)
                context.load_cert_chain(cert, key)
        client = mqtt.Client(client_id=f"dashboard-{uuid.uuid4().hex[:8]}", protocol=mqtt.MQTTv311)
        client.username_pw_set(login["username"], login["password"])
        client.tls_set_context(context)
        topic = f"{PREFIX}/printer/public/{login['model_id']}/{login['deviceId']}/#"
        client.on_connect = lambda c, *_: c.subscribe(topic)
        client.on_message = self._on_message
        self._login = login
        client.connect(self.cfg["ip"], login["port"], keepalive=30)
        client.loop_start()
        self._client = client
        self._last_report = time.time()

    def publish(self, kind, action, data=None):
        if not self._client or not self._client.is_connected():
            raise RuntimeError("Anycubic: keine Verbindung zum Drucker.")
        topic = f"{PREFIX}/web/printer/{self._login['model_id']}/{self._login['deviceId']}/{kind}"
        body = {
            "type": kind,
            "action": action,
            "timestamp": int(time.time() * 1000),
            "msgid": str(uuid.uuid4()),
            "data": data,
        }
        self._client.publish(topic, json.dumps(body))

    def _refresh(self):
        if self._client is None or time.time() - self._last_report > self.SILENCE_SEC:
            self._close()
            self._connect()
        elif self._client.is_connected():
            self.publish("info", "query")
            self.publish("tempature", "query")  # Schreibweise des Druckers
            self.publish("multiColorBox", "getInfo")  # ACE; meldet sich sonst nur bei Wechseln
        if time.time() - self._last_report > 15:
            self._fail("Anycubic-Drucker antwortet nicht (nur eine LAN-Verbindung gleichzeitig moeglich).")

    def _on_message(self, _client, _userdata, message):
        try:
            report = json.loads(message.payload.decode("utf-8"))
            kind = message.topic.split("/")[-2]
            data = report.get("data")
            if not isinstance(data, dict):
                return
            self.apply_report(kind, data)
        except (ValueError, TypeError, IndexError, AttributeError):
            return

    def apply_report(self, kind, data):
        if kind == "info":
            self._apply_temps(data.get("temp") or {})
            urls = data.get("urls") or {}
            self._upload_url = urls.get("fileUploadurl") or self._upload_url
            self.stream_url = urls.get("rtspUrl") or self.stream_url
            self._apply_info_job(data)
        elif kind == "tempature":
            self._apply_temps(data)
        elif kind == "print" and "progress" in data:
            self._apply_job(data)
        elif kind == "multiColorBox":
            slots.merge_anycubic(self._boxes, data)
            self.status["ams"], self.status["ams_units"] = slots.anycubic(self._boxes)
        elif kind == "video":
            self._video_url = (data.get("urls") or {}).get("rtspUrl") or self._video_url
            self._video_report.set()
        else:
            return
        self._last_report = time.time()
        self._ok()

    def _apply_info_job(self, data):
        """Zustand aus dem "info"-Bericht. Nach Druckende ist der Drucker "free" und nennt den
        Ausgang (finished, failed, stoped) nur noch unter "last_project"."""
        s = self.status
        busy = data.get("state") == "busy"
        project = data.get("project") or {}
        state = str(project.get("state") or "").lower()
        if not project and not busy:
            last = data.get("last_project") or {}
            if str(last.get("state") or "").lower() in END_STATES:
                project, state = last, str(last["state"]).lower()
        if project.get("pause") in (1, 2) and data.get("state") != "free":
            s["gcode_state"] = "PAUSED"
        elif state:
            s["gcode_state"] = STATES.get(state, state.upper())
        else:
            s["gcode_state"] = "BUSY" if busy else "IDLE"
        if project:
            self._apply_job(project)
        else:
            s.update(progress=0, file_name="-", remaining_min=None)
        if state in END_STATES:
            s["remaining_min"] = None

    def _apply_temps(self, temp):
        for key, source in (
            ("nozzle_temp", "curr_nozzle_temp"),
            ("nozzle_target_temp", "target_nozzle_temp"),
            ("bed_temp", "curr_hotbed_temp"),
            ("bed_target_temp", "target_hotbed_temp"),
            ("chamber_temp", "curr_chamber_temp"),
        ):
            if source in temp:
                self.status[key] = rounded(temp[source])

    def _apply_job(self, job):
        if job.get("progress") is not None:
            self.status["progress"] = rounded(job["progress"])
        if job.get("filename"):
            self.status["file_name"] = str(job["filename"]).rsplit("/", 1)[-1]
        if job.get("remain_time") is not None:
            self.status["remaining_min"] = int(job["remain_time"])

    def cancel_print(self):
        self.publish("print", "stop", {"taskid": "-1"})

    def send_print(self, local_path, filename, on_progress=None):
        if not self._upload_url:
            raise RuntimeError("Anycubic: Der Drucker hat noch keine Upload-Adresse gemeldet.")
        with open(local_path, "rb") as f:
            content = f.read()
        name = re.sub(r'[\\/"\r\n]', "_", filename)
        boundary = uuid.uuid4().hex
        body = _build_multipart_body(boundary, fields=[("filename", name)], files=[("gcode", name, content)])
        parts = urllib.parse.urlsplit(self._upload_url)
        url = f"http://{self.cfg['ip']}:{int(self.cfg.get('port') or 18910)}{parts.path}?{parts.query}"
        headers = {"Content-Type": "multipart/form-data; boundary=" + boundary, "X-File-Length": str(len(content))}
        req = urllib.request.Request(url, data=body, method="POST", headers=headers)
        with urllib.request.urlopen(req, timeout=300) as resp:
            reply = json.loads(resp.read().decode("utf-8", errors="ignore") or "{}")
        if reply.get("code") not in (None, 0, 200):
            raise RuntimeError(f"Anycubic lehnte den Upload ab: {reply.get('message') or reply.get('code')}")
        if on_progress:
            on_progress(len(content), len(content))
        self.publish(
            "print",
            "start",
            {
                "taskid": str(random.randint(100_000_000, 999_999_999)),
                "filename": (reply.get("data") or {}).get("gcode") or name,
                "filepath": "/",
                "filetype": 1,
                "filesize": len(content),
                "md5": hashlib.md5(content).hexdigest(),
                # Ohne ACE-Zuordnung: gedruckt wird von der externen Spule
                "ams_settings": {"use_ams": False, "ams_box_mapping": []},
                "task_settings": {"auto_leveling": 0, "vibration_compensation": 0, "flow_calibration": 0},
            },
        )

    def _camera_url(self, reported):
        """Gemeldete Stromadresse, aber immer auf die eingetragene Drucker-Adresse."""
        parts = urllib.parse.urlsplit(reported or "")
        if parts.scheme not in ("http", "https", "rtsp"):
            return f"http://{self.cfg['ip']}:18088/flv"
        netloc = f"{self.cfg['ip']}:{parts.port}" if parts.port else self.cfg["ip"]
        return urllib.parse.urlunsplit((parts.scheme, netloc, parts.path, parts.query, ""))

    def start_capture(self):
        """Kamera wie der Slicer starten: erst stoppen, dann starten (Kobra 4 / X liefern sonst nichts).
        Diese Modelle nennen in der Antwort eine eigene Adresse je Sitzung."""
        self._video_url = ""
        self._video_report.clear()
        self.publish("video", "stopCapture")
        time.sleep(1)
        self._video_report.clear()
        self.publish("video", "startCapture")
        self._video_report.wait(5)
        return self._camera_url(self._video_url or self.stream_url)

    def mjpeg_generator(self, ffmpeg_path):
        """Die Kamera liefert FLV/H.264 - FFmpeg wandelt fuer den Browser in Einzelbilder um."""
        return mjpeg_frames(ffmpeg_path, self.start_capture())
