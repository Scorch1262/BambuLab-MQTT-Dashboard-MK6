"""Gemeinsame Basis fuer Drucker mit eigenem LAN-Protokoll (Elegoo, Flashforge, Snapmaker 2.0, MakerBot)."""

from datetime import datetime
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


def empty_status() -> dict:
    return {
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


def rounded(value):
    return round(float(value), 1) if isinstance(value, (int, float)) else None


def request_json(url, data=None, headers=None, timeout=8):
    """Sendet GET (data=None) oder POST und liefert (HTTP-Status, JSON oder {})."""
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="GET" if data is None else "POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        code = resp.status
    try:
        reply = json.loads(raw.decode("utf-8", errors="ignore")) if raw else {}
    except ValueError:
        reply = {}
    return code, reply


class PollingConnection:
    """Fragt den Drucker in einem eigenen Thread ab. Unterklassen implementieren _refresh()."""

    POLL_INTERVAL_SEC = 3
    LABEL = "Drucker"

    def __init__(self, printer_cfg: dict, save_secret=None):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.status = empty_status()
        self._stop = False
        self._save_secret = save_secret  # speichert ein vom Drucker vergebenes Zugangsgeheimnis

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _poll_loop(self):
        while not self._stop:
            try:
                self._refresh()
            except urllib.error.HTTPError as e:
                self._fail(f"{self.LABEL}: HTTP-Fehler {e.code}.")
            except OSError:
                self._fail(f"{self.LABEL} nicht erreichbar (IP pruefen, Drucker im LAN?).")
            except Exception as e:
                self._fail(str(e))
            time.sleep(self.POLL_INTERVAL_SEC)

    def _fail(self, message):
        self.status["connected"] = False
        self.status["error"] = message

    def _ok(self):
        self.status["connected"] = True
        self.status["error"] = None
        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")

    def _refresh(self):
        raise NotImplementedError

    def remember(self, key, value):
        self.cfg[key] = value
        if self._save_secret:
            self._save_secret()
