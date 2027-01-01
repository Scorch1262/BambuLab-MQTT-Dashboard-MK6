"""Anbindung: Flashforge Adventurer 5M / 5M Pro / AD5X / Creator 5 (lokale HTTP-API, Port 8898).

Protokoll nach github.com/Parallel-7/flashforge-api-docs (vom Hersteller nicht dokumentiert).
Braucht Seriennummer und "Check Code" (am Drucker bei aktiviertem LAN-Modus angezeigt).
"""

import json
import urllib.request
import uuid

from drucker_dashboard.printers import slots
from drucker_dashboard.printers.http import _build_multipart_body
from drucker_dashboard.printers.lan import PollingConnection, request_json, rounded

STATES = {
    "ready": "IDLE",
    "printing": "PRINTING",
    "heating": "PRINTING",
    "pausing": "PAUSED",
    "pause": "PAUSED",
    "paused": "PAUSED",
    "completed": "FINISH",
    "canceling": "ABORTED",
    "cancel": "ABORTED",
    "error": "FAILED",
    "busy": "BUSY",
    "calibrate_doing": "BUSY",
}


class FlashforgeConnection(PollingConnection):
    LABEL = "Flashforge-Drucker"

    def _url(self, path):
        return f"http://{self.cfg['ip']}:{int(self.cfg.get('port') or 8898)}{path}"

    def _auth(self):
        return {"serialNumber": self.cfg.get("serial", ""), "checkCode": self.cfg.get("access_code", "")}

    def _post(self, path, extra=None):
        body = json.dumps(dict(self._auth(), **(extra or {}))).encode()
        _, reply = request_json(self._url(path), body, {"Content-Type": "application/json"})
        if reply.get("code") != 0:
            raise RuntimeError(f"Flashforge: {reply.get('message') or 'Anfrage abgelehnt'}")
        return reply

    def _refresh(self):
        d = self._post("/detail").get("detail") or {}
        s = self.status
        state = str(d.get("status") or "").lower()
        s["gcode_state"] = STATES.get(state, state.upper() or "UNKNOWN")
        s["progress"] = round(float(d.get("printProgress") or 0) * 100, 1)
        s["file_name"] = d.get("printFileName") or "-"
        s["nozzle_temp"] = rounded(d.get("rightTemp"))
        s["nozzle_target_temp"] = rounded(d.get("rightTargetTemp"))
        s["bed_temp"] = rounded(d.get("platTemp"))
        s["bed_target_temp"] = rounded(d.get("platTargetTemp"))
        # Die 5M-Serie meldet fest 0 (kein Sensor)
        s["chamber_temp"] = rounded(d.get("chamberTemp")) or None
        remaining = d.get("estimatedTime")
        s["remaining_min"] = round(remaining / 60) if remaining else None
        self.camera_url = d.get("cameraStreamUrl") or ""
        s["ams"], s["ams_units"] = slots.flashforge(d)
        self._ok()

    def cancel_print(self):
        self._post("/control", {"payload": {"cmd": "jobCtl_cmd", "args": {"jobID": "", "action": "cancel"}}})

    def send_print(self, local_path, filename, on_progress=None):
        with open(local_path, "rb") as f:
            content = f.read()
        boundary = uuid.uuid4().hex
        body = _build_multipart_body(boundary, fields=[], files=[("gcodeFile", filename, content)])
        headers = dict(
            self._auth(),
            fileSize=str(len(content)),
            printNow="true",
            levelingBeforePrint="true",
            flowCalibration="false",
            useMatlStation="false",
            gcodeToolCnt="0",
            materialMappings="W10=",  # leere Liste, Base64
        )
        headers["Content-Type"] = "multipart/form-data; boundary=" + boundary
        req = urllib.request.Request(self._url("/uploadGcode"), data=body, method="POST", headers=headers)
        with urllib.request.urlopen(req, timeout=300) as resp:
            reply = json.loads(resp.read().decode("utf-8", errors="ignore") or "{}")
        if reply.get("code") != 0:
            raise RuntimeError(f"Flashforge lehnte den Upload ab: {reply.get('message') or reply}")
        if on_progress:
            on_progress(len(content), len(content))
