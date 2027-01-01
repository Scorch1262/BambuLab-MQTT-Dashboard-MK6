"""Anbindung: Snapmaker 2.0 A150 / A250 / A350 (HTTP-API, Port 8080).

Endpunkte wie in Snapmaker Luban und im SnapmakerCuraPlugin. Beim ersten
Verbinden muss die Anfrage am Touchscreen bestaetigt werden. J1/Artisan sprechen
ein anderes Protokoll (SACP) und werden nicht unterstuetzt; der U1 laeuft ueber
Moonraker (siehe creality.py).
"""

import time
import urllib.parse
import uuid

from drucker_dashboard.printers.http import _build_multipart_body
from drucker_dashboard.printers.lan import PollingConnection, request_json, rounded

STATES = {"IDLE": "IDLE", "RUNNING": "PRINTING", "PAUSED": "PAUSED", "STOPPED": "ABORTED"}
FORM = {"Content-Type": "application/x-www-form-urlencoded"}


class SnapmakerConnection(PollingConnection):
    LABEL = "Snapmaker"
    POLL_INTERVAL_SEC = 2

    def _url(self, path):
        return f"http://{self.cfg['ip']}:{int(self.cfg.get('port') or 8080)}/api/v1{path}"

    def _form(self):
        return urllib.parse.urlencode({"token": self.cfg.get("token", "")}).encode()

    def _refresh(self):
        if not self.cfg.get("token"):
            _, reply = request_json(self._url("/connect"), self._form(), FORM)
            if not reply.get("token"):
                raise RuntimeError("Snapmaker hat kein Token vergeben.")
            self.remember("token", reply["token"])
        query = urllib.parse.urlencode({"token": self.cfg["token"], "_": int(time.time() * 1000)})
        try:
            code, d = request_json(self._url("/status?" + query))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):  # Token ungueltig: beim naechsten Durchlauf neu anfragen
                self.cfg.pop("token", None)
            raise
        if code == 204 or not d:
            self._fail("Bitte die Verbindung am Touchscreen des Snapmaker bestaetigen.")
            return
        s = self.status
        state = str(d.get("status") or "").upper()
        s["gcode_state"] = STATES.get(state, state or "UNKNOWN")
        busy = state in ("RUNNING", "PAUSED")
        s["progress"] = round(float(d.get("progress") or 0) * 100, 1)
        s["file_name"] = d.get("fileName") or "-"
        s["nozzle_temp"] = rounded(d.get("nozzleTemperature", d.get("nozzleTemperature1")))
        s["nozzle_target_temp"] = rounded(d.get("nozzleTargetTemperature", d.get("nozzleTargetTemperature1")))
        s["bed_temp"] = rounded(d.get("heatedBedTemperature"))
        s["bed_target_temp"] = rounded(d.get("heatedBedTargetTemperature"))
        remaining = d.get("remainingTime")
        s["remaining_min"] = round(remaining / 60) if busy and remaining else None
        self._ok()

    def cancel_print(self):
        request_json(self._url("/stop_print"), self._form(), FORM)

    def send_print(self, local_path, filename, on_progress=None):
        with open(local_path, "rb") as f:
            content = f.read()
        boundary = uuid.uuid4().hex
        body = _build_multipart_body(
            boundary,
            fields=[("token", self.cfg.get("token", "")), ("type", "3DP")],
            files=[("file", filename, content)],
        )
        headers = {"Content-Type": "multipart/form-data; boundary=" + boundary}
        request_json(self._url("/prepare_print"), body, headers, timeout=300)
        request_json(self._url("/start_print"), self._form(), FORM, timeout=120)
        if on_progress:
            on_progress(len(content), len(content))
