"""Anbindung: creality."""

from datetime import datetime
import json
import threading
import time
import urllib.parse
import urllib.request

from drucker_dashboard.printers import slots
from drucker_dashboard.printers.http import _post_gcode
from drucker_dashboard.printers.websocket import WebSocket


# ----------------------------------------------------------------------
# Klipper/Moonraker: auch QIDI, Snapmaker U1 und Elegoo Neptune/OrangeStorm
#
# Creality (Klipper-basierte Modelle: K1 / K1C / K1 Max / K1 SE sowie
# jeder andere Klipper-faehige Creality-Drucker), ueber die offizielle
# Moonraker-API (https://moonraker.readthedocs.io)
# ----------------------------------------------------------------------
class CrealityConnection:
    """Bindet einen Creality-Drucker mit Klipper-Firmware ueber die
    offizielle Moonraker-API ein (das Backend hinter Fluidd/Mainsail).

    Die Moonraker-API selbst ist bei allen Klipper-faehigen Creality-
    Druckern identisch (K1, K1C, K1 Max, K1 SE, oder ein Ender/CR-Drucker
    mit Klipper-Umbau z. B. per Sonic Pad) - das in config.json hinterlegte
    "type"-Feld (creality_k1 / creality_k1c / creality_k1max /
    creality_k1se / creality_other) dient daher NUR der Beschriftung auf
    der Karte, nicht einer unterschiedlichen technischen Anbindung.

    WICHTIGE Voraussetzung: Auf den werkseitigen K1/K1C/K1 Max/K1 SE ist
    Moonraker NICHT vorinstalliert. Der Drucker muss zuerst per SSH
    "gerootet" und Moonraker manuell nachinstalliert werden (z. B. ueber
    das verbreitete Creality-Helper-Script) - siehe README fuer Details.
    Ist Moonraker nicht erreichbar, bleibt die Karte ohne Daten und zeigt
    einen entsprechenden Hinweis an.

    Neuere Modelle mit reinem "Creality OS" ohne Klipper (z. B. Ender-3 V3
    SE) werden bewusst NICHT unterstuetzt, da es dafuer keine offiziell
    dokumentierte lokale Status-API gibt - eine Anbindung waere reines
    Rätselraten wie zuvor beim ersten (fehlgeschlagenen) Formlabs-Versuch.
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
        self._chamber_object_name = None  # per Discovery ermittelt, falls vorhanden
        self._slot_objects = []  # Klipper-Objekte zu Materialfaechern (CFS, U1, QIDI Box)
        self._discovered = False
        self._qidi_catalog = None
        self._cfs_at = 0.0

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _poll_loop(self):
        while not self._stop:
            try:
                if not self._discovered:
                    self._discover_objects()
                self._refresh()
            except urllib.error.URLError:
                self.status["connected"] = False
                self.status["error"] = (
                    "Moonraker nicht erreichbar (IP/Port pruefen, laeuft Moonraker auf dem Drucker?)."
                )
            except urllib.error.HTTPError as e:
                self.status["connected"] = False
                self.status["error"] = f"Moonraker HTTP-Fehler {e.code}."
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _base_url(self):
        return f"http://{self.cfg['ip']}:{int(self.cfg.get('port', 7125))}"

    def _get(self, path):
        url = self._base_url() + path
        headers = {}
        if self.cfg.get("api_key"):
            headers["X-Api-Key"] = self.cfg["api_key"]
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8", errors="ignore")) if raw else {}

    def _start_monitor(self):
        """Snapmaker U1: die eigene Kamera schreibt nur Bilder, solange jemand darum bittet
        (camera.start_monitor, nimmt Moonraker nur ueber WebSocket an)."""
        parts = urllib.parse.urlsplit(self._base_url())
        ws = WebSocket(parts.hostname, parts.port or 80, "/websocket", timeout=5)
        try:
            params = {"domain": "lan", "interval": 0}
            ws.send(json.dumps({"jsonrpc": "2.0", "id": 4711, "method": "camera.start_monitor", "params": params}))
            for _ in range(50):
                reply = json.loads(ws.recv())
                if reply.get("id") == 4711:
                    if reply.get("error"):
                        raise RuntimeError(f"Kamera-Start abgelehnt: {reply['error']}")
                    return
            raise RuntimeError("Kamera-Start wurde nicht beantwortet.")
        finally:
            ws.close()

    def _monitor_image(self):
        url = self._base_url() + "/server/files/camera/monitor.jpg"
        headers = {"X-Api-Key": self.cfg["api_key"]} if self.cfg.get("api_key") else {}
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=5) as resp:
            image = resp.read()
        if image[:2] != b"\xff\xd8":
            raise RuntimeError("Kein Kamerabild.")
        return image

    def monitor_generator(self):
        """Einzelbilder der U1-Kamera als laufendes Bild; Fehler beim ersten Bild sofort melden."""
        self._start_monitor()
        time.sleep(0.5)
        first = self._monitor_image()

        def frames():
            image, woken = first, time.monotonic()
            try:
                while True:
                    head = f"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(image)}\r\n\r\n"
                    yield head.encode() + image + b"\r\n"
                    time.sleep(1)
                    if time.monotonic() - woken > 10:
                        self._start_monitor()
                        woken = time.monotonic()
                    image = self._monitor_image()
            except (OSError, ValueError, RuntimeError):
                return

        return frames()

    # Laufenden Druck abbrechen - POST /printer/print/cancel,
    # offiziell dokumentierter Moonraker-Endpunkt (moonraker.readthedocs.io,
    # Abschnitt "Printer Administration").
    def cancel_print(self):
        url = self._base_url() + "/printer/print/cancel"
        headers = {}
        if self.cfg.get("api_key"):
            headers["X-Api-Key"] = self.cfg["api_key"]
        req = urllib.request.Request(url, data=b"", method="POST", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Moonraker lehnte den Abbruch-Befehl ab (HTTP {e.code}).") from e

    def send_print(self, local_path, filename, on_progress=None):
        """POST /server/files/upload mit print=true (Moonraker-API)."""
        headers = {"X-Api-Key": self.cfg["api_key"]} if self.cfg.get("api_key") else {}
        reply = _post_gcode(
            self._base_url() + "/server/files/upload",
            [("root", "gcodes"), ("print", "true")],
            local_path,
            filename,
            headers,
            "Moonraker",
            on_progress,
        )
        reply = reply.get("result", reply)
        if reply.get("print_started") is False and not reply.get("print_queued"):
            raise RuntimeError("Datei wurde hochgeladen, Moonraker hat den Druck aber nicht gestartet.")

    def _discover_objects(self):
        """Fragt einmalig ab, welche Klipper-Objekte auf diesem Drucker
        ueberhaupt existieren, um z. B. einen optionalen Kammer-
        Temperatursensor (falls per Klipper-Config vorhanden, z. B. beim
        K1 Max) nur dann mit abzufragen, wenn er wirklich da ist - fehlt
        er und wird trotzdem abgefragt, lehnt Moonraker die ganze Anfrage ab."""
        try:
            data = self._get("/printer/objects/list")
            objects = data.get("result", {}).get("objects", [])
            # Sensor (Creality) oder beheizte Kammer (z. B. QIDI, Snapmaker)
            prefixes = ("heater_generic", "temperature_sensor")
            chamber = next(
                (o for p in prefixes for o in objects if o.lower().startswith(p) and "chamber" in o.lower()), None
            )
            if not chamber:
                # Abweichende Namen: Snapmaker U1 "cavity", QIDI-3er-Reihe "hot"
                other = {"snapmaker_u1": "temperature_sensor cavity", "qidi": "heater_generic hot"}
                name = other.get(self.cfg.get("type"))
                chamber = name if name in objects else None
            self._chamber_object_name = chamber
            self._slot_objects = self._find_slot_objects(objects)
            self._discovered = True
        except Exception:
            self._chamber_object_name = None

    def _find_slot_objects(self, objects):
        kind = str(self.cfg.get("type") or "")
        if kind == "snapmaker_u1":
            wanted = ["print_task_config", "toolhead"]
        elif kind == "qidi":
            wanted = ["save_variables"] + [f"aht20_f heater_box{n}" for n in range(1, 5)]
        elif kind.startswith("creality"):
            wanted = ["box"]
        else:
            return []
        return [o for o in wanted if o in objects]

    def _apply_slots(self, status):
        kind = str(self.cfg.get("type") or "")
        if kind == "snapmaker_u1" and status.get("print_task_config"):
            active = (status.get("toolhead") or {}).get("extruder")
            result = slots.snapmaker(status["print_task_config"], active)
        elif kind == "qidi" and status.get("save_variables"):
            variables = status["save_variables"].get("variables") or {}
            if not variables.get("box_count"):
                result = [], []
            else:
                environment = {n: status.get(f"aht20_f heater_box{n}") for n in range(1, 5)}
                result = slots.qidi(variables, self._load_qidi_catalog(), environment)
        elif kind.startswith("creality") and status.get("box"):
            result = slots.cfs_klipper(status["box"])
        elif kind.startswith("creality") and time.time() - self._cfs_at > 15:
            self._cfs_at = time.time()
            result = self._query_cfs()
            if result is None:
                return
        else:
            return
        self.status["ams"], self.status["ams_units"] = result

    def _load_qidi_catalog(self):
        """Namen und Farben zu den Nummern stehen in einer Datei auf dem Drucker."""
        if not self._qidi_catalog or not self._qidi_catalog[0]:
            url = self._base_url() + "/server/files/config/officiall_filas_list.cfg"
            headers = {"X-Api-Key": self.cfg["api_key"]} if self.cfg.get("api_key") else {}
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=5) as resp:
                    self._qidi_catalog = slots.qidi_catalog(resp.read().decode("utf-8", errors="ignore"))
            except OSError:
                return {}, {}
        return self._qidi_catalog

    def _query_cfs(self):
        """CFS ueber den Creality-WebSocket (Port 9999), falls Moonraker kein "box" kennt.
        None = Drucker hat den Dienst nicht oder nicht geantwortet."""
        try:
            ws = WebSocket(self.cfg["ip"], 9999, "/", timeout=2)
        except (OSError, RuntimeError):
            self._cfs_at = time.time() + 300  # ohne CFS-Dienst nur selten erneut versuchen
            return None
        try:
            ws.send(json.dumps({"method": "get", "params": {"boxsInfo": 1}}))
            for _ in range(20):
                message = json.loads(ws.recv())
                if isinstance(message, dict) and isinstance(message.get("boxsInfo"), dict):
                    return slots.cfs_websocket(message["boxsInfo"])
        except (OSError, ValueError, RuntimeError):
            pass
        finally:
            ws.close()
        return None

    def _refresh(self):
        objs = ["print_stats", "display_status", "extruder", "heater_bed", *self._slot_objects]
        if self._chamber_object_name:
            objs.append(self._chamber_object_name)
        query = "&".join(urllib.parse.quote(o) for o in objs)

        data = self._get(f"/printer/objects/query?{query}")
        status = (data.get("result") or {}).get("status", {})

        self.status["connected"] = True
        self.status["error"] = None

        ps = status.get("print_stats") or {}
        if ps.get("state"):
            self.status["gcode_state"] = str(ps["state"]).upper()
        if ps.get("filename"):
            self.status["file_name"] = ps["filename"]

        ds = status.get("display_status") or {}
        progress = ds.get("progress")
        if progress is not None:
            self.status["progress"] = round(float(progress) * 100, 1)

        # Moonraker meldet keine Restzeit: aus Druckdauer und Fortschritt hochrechnen
        duration = ps.get("print_duration")
        if str(ps.get("state")).lower() in ("printing", "paused") and duration and progress and 0 < progress < 1:
            self.status["remaining_min"] = round(duration * (1 - progress) / progress / 60)
        else:
            self.status["remaining_min"] = None

        extruder = status.get("extruder") or {}
        if extruder.get("temperature") is not None:
            self.status["nozzle_temp"] = round(extruder["temperature"], 1)
        # Soll-/Zieltemperatur - offiziell dokumentiertes Feld
        # "target" im selben Objekt wie "temperature"
        # (moonraker.readthedocs.io, "Printer Objects" - extruder/
        # heater_bed), wird bereits mitgeliefert, da das ganze Objekt
        # ohne Feldauswahl abgefragt wird (siehe _refresh() oben).
        if extruder.get("target") is not None:
            self.status["nozzle_target_temp"] = round(extruder["target"], 1)

        bed = status.get("heater_bed") or {}
        if bed.get("temperature") is not None:
            self.status["bed_temp"] = round(bed["temperature"], 1)
        if bed.get("target") is not None:
            self.status["bed_target_temp"] = round(bed["target"], 1)

        if self._chamber_object_name and self._chamber_object_name in status:
            chamber_obj = status[self._chamber_object_name] or {}
            if chamber_obj.get("temperature") is not None:
                self.status["chamber_temp"] = round(chamber_obj["temperature"], 1)
            if chamber_obj.get("target") is not None:
                self.status["chamber_target_temp"] = round(chamber_obj["target"], 1)

        self._apply_slots(status)

        # Gesamtdruckzeit vom Drucker (Moonraker GET /server/history/totals), alle 5 Minuten
        if time.time() - getattr(self, "_totals_at", 0) > 300:
            self._totals_at = time.time()
            try:
                tot = (self._get("/server/history/totals").get("result") or {}).get("job_totals") or {}
                if isinstance(tot.get("total_print_time"), (int, float)):
                    self.status["total_print_s"] = float(tot["total_print_time"])
            except Exception:
                pass  # History-Modul in moonraker.conf nicht aktiv
        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")
