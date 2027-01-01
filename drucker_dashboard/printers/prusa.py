"""Anbindung: prusa."""

from datetime import datetime
import http.client
import json
import os
import threading
import time
import urllib.parse

from drucker_dashboard.printers.http import _build_digest_authorization, _parse_digest_challenge


# ----------------------------------------------------------------------
# Prusa (MK4/S, MK3.9, MK3.5, MINI+, XL, CORE One) ueber PrusaLink
# ----------------------------------------------------------------------
class PrusaLinkConnection:
    """Lokale PrusaLink-API, umgesetzt nach prusa3d/Prusa-Link-Web spec/openapi.yaml.

    Anmeldung per HTTP Digest (Benutzer meist "maker", Passwort = PrusaLink-Passwort vom
    Drucker-Display). Genutzt: GET /api/v1/status, GET /api/v1/job, DELETE /api/v1/job/{id},
    GET /api/v1/storage, PUT /api/v1/files/{storage}/{datei}, GET /api/v1/cameras/snap.
    Nicht an echter Prusa-Hardware erprobt."""

    POLL_INTERVAL_SEC = 3

    def __init__(self, printer_cfg: dict):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.status = {
            "connected": False,
            "last_update": None,
            "gcode_state": "UNKNOWN",
            "progress": 0,
            "file_name": "-",
            "chamber_temp": None,
            "nozzle_temp": None,
            "bed_temp": None,
            "nozzle_target_temp": None,
            "bed_target_temp": None,
            "remaining_min": None,
            "ams": [],
            "error": None,
            "job_id": None,
        }
        self._stop = False
        self._challenge = None
        self._named_job = None

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _host(self):
        return self.cfg["ip"], int(self.cfg.get("port", 80))

    def _request(self, method, uri, body_factory=None, headers=None, timeout=8):
        """Eine Anfrage mit Digest-Anmeldung. Gibt (Status, Rohdaten) zurueck. body_factory liefert bei jedem
        Versuch einen frischen Koerper (bytes oder Datei), damit nach einem 401 neu gesendet werden kann."""
        host, port = self._host()
        for attempt in (1, 2):
            hdr = dict(headers or {})
            if self._challenge:
                hdr["Authorization"] = _build_digest_authorization(
                    self._challenge, self.cfg.get("username") or "maker", self.cfg.get("password") or "", method, uri
                )
            con = http.client.HTTPConnection(host, port, timeout=timeout)
            body = body_factory() if body_factory else None
            try:
                con.request(method, uri, body=body, headers=hdr)
                resp = con.getresponse()
                data = resp.read(8 * 1024 * 1024)
                auth = resp.getheader("WWW-Authenticate") or ""
                if resp.status == 401 and attempt == 1 and auth.lower().startswith("digest"):
                    self._challenge = _parse_digest_challenge(auth)
                    continue
                return resp.status, data
            finally:
                con.close()
                if hasattr(body, "close"):
                    body.close()
        return 401, b""

    def _get_json(self, uri):
        code, data = self._request("GET", uri, headers={"Accept": "application/json"})
        if code == 401:
            raise RuntimeError("PrusaLink hat die Anmeldung abgelehnt (Benutzer/Passwort pruefen).")
        if code == 204:
            return {}
        if code >= 400:
            raise RuntimeError(f"PrusaLink HTTP-Fehler {code}.")
        return json.loads(data.decode("utf-8", errors="replace") or "{}")

    def _poll_loop(self):
        while not self._stop:
            try:
                self._refresh()
            except (OSError, http.client.HTTPException):
                self.status["connected"] = False
                self.status["error"] = "PrusaLink nicht erreichbar (IP/Port pruefen, ist PrusaLink aktiviert?)."
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _refresh(self):
        d = self._get_json("/api/v1/status")
        pr = d.get("printer") or {}
        job = d.get("job") or {}
        st = self.status
        st["connected"] = True
        st["error"] = None
        st["gcode_state"] = str(pr.get("state") or "UNKNOWN").upper()
        for src, dst in (
            ("temp_nozzle", "nozzle_temp"),
            ("target_nozzle", "nozzle_target_temp"),
            ("temp_bed", "bed_temp"),
            ("target_bed", "bed_target_temp"),
        ):
            if isinstance(pr.get(src), (int, float)):
                st[dst] = round(pr[src], 1)
        info = pr.get("status_printer") or {}
        if info and info.get("ok") is False and info.get("message"):
            st["error"] = str(info["message"])[:200]
        jid = job.get("id")
        st["job_id"] = jid
        if jid is None:
            st["progress"], st["remaining_min"], st["file_name"] = 0, None, "-"
            self._named_job = None
        else:
            st["progress"] = round(float(job.get("progress") or 0), 1)
            rem = job.get("time_remaining")
            st["remaining_min"] = round(rem / 60) if isinstance(rem, (int, float)) else None
            if jid != self._named_job:
                full = self._get_json("/api/v1/job")
                f = full.get("file") or {}
                st["file_name"] = str(f.get("display_name") or f.get("name") or "-")
                self._named_job = jid
        st["last_update"] = datetime.now().strftime("%H:%M:%S")

    def cancel_print(self):
        jid = self.status.get("job_id")
        if jid is None:
            raise RuntimeError("Kein Druckauftrag aktiv.")
        code, _ = self._request("DELETE", f"/api/v1/job/{int(jid)}")
        if code >= 300:
            raise RuntimeError(f"PrusaLink lehnte den Abbruch ab (HTTP {code}).")

    def _storage_path(self):
        data = self._get_json("/api/v1/storage")  # legt nebenbei die Digest-Challenge fuer den Upload an
        usable = [
            x
            for x in (data.get("storage_list") or [])
            if x.get("path") and not x.get("read_only") and x.get("available", True)
        ]
        usable.sort(key=lambda x: 0 if str(x.get("type")).upper() == "USB" else 1)
        if not usable:
            raise RuntimeError("Kein beschreibbarer Speicher am Drucker gefunden (USB-Stick eingesteckt?).")
        return "/" + str(usable[0]["path"]).strip("/")

    def send_print(self, local_path, filename, on_progress=None):
        """Laedt die Datei hoch und startet den Druck (Header Print-After-Upload laut OpenAPI)."""
        total = os.path.getsize(local_path)
        uri = "/api/v1/files" + urllib.parse.quote(self._storage_path()) + "/" + urllib.parse.quote(filename)

        class _Reader:
            def __init__(self):
                self.f, self.sent = open(local_path, "rb"), 0

            def read(self, n=65536):
                chunk = self.f.read(n)
                self.sent += len(chunk)
                if on_progress:
                    on_progress(self.sent, total)
                return chunk

            def close(self):
                self.f.close()

        headers = {
            "Content-Length": str(total),
            "Content-Type": "application/octet-stream",
            "Print-After-Upload": "?1",
            "Overwrite": "?1",
        }
        code, _ = self._request("PUT", uri, body_factory=_Reader, headers=headers, timeout=120)
        if code == 401:
            raise RuntimeError("PrusaLink hat die Anmeldung abgelehnt.")
        if code == 409:
            raise RuntimeError("Drucker ist beschaeftigt oder die Datei kann nicht ueberschrieben werden (409).")
        if code >= 300:
            raise RuntimeError(f"Upload fehlgeschlagen (HTTP {code}).")

    def snapshot(self):
        code, data = self._request("GET", "/api/v1/cameras/snap")
        return data if code == 200 and data else None

    def mjpeg_generator(self):
        first = self.snapshot()
        if not first:
            raise RuntimeError("Der Drucker liefert kein Kamerabild (Webcam-URL eintragen).")

        def gen():
            img = first
            while img and not self._stop:
                kind = b"image/png" if img[:4] == b"\x89PNG" else b"image/jpeg"
                yield b"--frame\r\nContent-Type: " + kind + b"\r\n\r\n" + img + b"\r\n"
                time.sleep(2)
                img = self.snapshot()

        return gen()
