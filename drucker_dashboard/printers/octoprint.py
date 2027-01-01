"""Anbindung: octoprint."""

from datetime import datetime
import json
import threading
import time
import urllib.parse

from drucker_dashboard.printers.http import _post_gcode


# ----------------------------------------------------------------------
# OctoPrint (offiziell dokumentierte REST-API, https://docs.octoprint.org)
# ----------------------------------------------------------------------
class OctoPrintConnection:
    """Bindet einen 3D-Drucker mit angeschlossenem OctoPrint (z. B. an
    einem Raspberry Pi) genauso ein wie einen Bambu Lab Drucker: gleiche
    Kartenansicht mit Fortschritt, Dateiname, Temperaturen und Kamera.

    Benoetigt einen OctoPrint API-Key (OctoPrint -> Einstellungen ->
    API -> "API Key").

    Hinweis: OctoPrint liefert i. d. R. keine Kammertemperatur (nur
    Duesen- und Betttemperatur) und kein AMS-Aequivalent - diese Felder
    bleiben daher bei OctoPrint-Druckern leer, das ist kein Fehler.
    """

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
        }
        self._stop = False

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _poll_loop(self):
        while not self._stop:
            try:
                self._refresh()
            except urllib.error.URLError:
                self.status["connected"] = False
                self.status["error"] = "OctoPrint nicht erreichbar (IP/Port pruefen)."
            except urllib.error.HTTPError as e:
                self.status["connected"] = False
                if e.code == 403:
                    self.status["error"] = "OctoPrint hat den API-Key abgelehnt (403)."
                else:
                    self.status["error"] = f"OctoPrint HTTP-Fehler {e.code}."
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _base_url(self):
        scheme = "https" if self.cfg.get("https") else "http"
        port = int(self.cfg.get("port", 80))
        return f"{scheme}://{self.cfg['ip']}:{port}"

    def _get(self, path):
        url = self._base_url() + path
        req = urllib.request.Request(url, headers={"X-Api-Key": self.cfg.get("api_key", "")})
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8", errors="ignore")) if raw else {}

    # Laufenden Druck abbrechen - POST /api/job mit
    # {"command": "cancel"}, offiziell dokumentierter OctoPrint-Endpunkt
    # ("Issue a job command", docs.octoprint.org/en/master/api/job.html).
    def cancel_print(self):
        url = self._base_url() + "/api/job"
        body = json.dumps({"command": "cancel"}).encode()
        req = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={"X-Api-Key": self.cfg.get("api_key", ""), "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 409:
                raise RuntimeError(
                    "OctoPrint meldet: aktuell kein Druckauftrag aktiv, der abgebrochen werden koennte (HTTP 409)."
                ) from e
            if e.code == 403:
                raise RuntimeError("OctoPrint hat den API-Key abgelehnt (403).") from e
            raise RuntimeError(f"OctoPrint lehnte den Abbruch-Befehl ab (HTTP {e.code}).") from e

    def send_print(self, local_path, filename, on_progress=None):
        """POST /api/files/local mit select/print (OctoPrint-REST-API)."""
        headers = {"X-Api-Key": self.cfg.get("api_key", "")}
        reply = _post_gcode(
            self._base_url() + "/api/files/local",
            [("select", "true"), ("print", "true")],
            local_path,
            filename,
            headers,
            "OctoPrint",
            on_progress,
        )
        if reply.get("effectivePrint") is False:
            raise RuntimeError(
                "OctoPrint hat die Datei angenommen, den Druck aber nicht gestartet "
                "(ist der Drucker in OctoPrint verbunden?)."
            )

    def _refresh(self):
        printer = self._get("/api/printer")
        job = self._get("/api/job")

        self.status["connected"] = True
        self.status["error"] = None

        state_text = (printer.get("state") or {}).get("text", "UNKNOWN")
        self.status["gcode_state"] = str(state_text).upper()

        temps = printer.get("temperature") or {}
        tool0 = temps.get("tool0") or {}
        bed = temps.get("bed") or {}
        if tool0.get("actual") is not None:
            self.status["nozzle_temp"] = tool0["actual"]
        if bed.get("actual") is not None:
            self.status["bed_temp"] = bed["actual"]
        # Soll-/Zieltemperatur - offiziell dokumentiertes Feld
        # "target" im selben Temperatur-Objekt wie "actual"
        # (docs.octoprint.org, "PrinterState"-Schema).
        if tool0.get("target") is not None:
            self.status["nozzle_target_temp"] = tool0["target"]
        if bed.get("target") is not None:
            self.status["bed_target_temp"] = bed["target"]

        job_info = job.get("job") or {}
        file_info = job_info.get("file") or {}
        if file_info.get("name"):
            self.status["file_name"] = file_info["name"]

        progress = job.get("progress") or {}
        completion = progress.get("completion")
        if completion is not None:
            self.status["progress"] = round(completion, 1)

        remaining = progress.get("printTimeLeft")
        if remaining is not None:
            self.status["remaining_min"] = round(remaining / 60)

        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")
