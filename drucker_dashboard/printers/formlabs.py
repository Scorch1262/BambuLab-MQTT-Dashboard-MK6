"""Anbindung: formlabs."""

from datetime import datetime
import json
import threading
import time
import urllib.parse

from drucker_dashboard.constants import DEFAULT_CONFIG, FORMLABS_PRINTER_TYPES


# ----------------------------------------------------------------------
# Formlabs (Drucker, Wash L, Cure L) ueber die offizielle Local API
# ----------------------------------------------------------------------
def _walk_json(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, v
            yield from _walk_json(v)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk_json(item)


def _find_first(obj, candidate_keys):
    lowered = {c.lower() for c in candidate_keys}
    for k, v in _walk_json(obj):
        if isinstance(k, str) and k.lower() in lowered and v not in (None, ""):
            return v
    return None


FL_PROGRESS_KEYS = [
    "progress_percentage",
    "percent_complete",
    "progress",
    "print_progress",
    "completion_percentage",
    "percentage",
]


FL_FILE_KEYS = ["job_name", "print_file_name", "current_job_name", "file_name", "job", "print_name", "current_job"]


FL_MATERIAL_KEYS = ["material_name", "material", "cartridge_material", "resin_type", "material_code", "tank_material"]


FL_STATE_KEYS = ["status", "state", "print_status", "device_status", "machine_state"]


class FormlabsLocalApiConnection:
    """Fragt den Status eines Formlabs-Geraets (Drucker, Form Wash L oder
    Form Cure L) ueber die offizielle "Formlabs Local API" ab.

    WICHTIG - Voraussetzung: Formlabs bietet KEINE direkt auf dem Geraet
    unter seiner eigenen IP erreichbare Status-API an. Die einzige von
    Formlabs offiziell dokumentierte Moeglichkeit, lokal per IP an
    Geraetestatus zu kommen, ist die "Formlabs Local API": dafuer muss
    zusaetzlich auf einem PC im selben Netzwerk (typischerweise dem PC,
    auf dem auch dieses Dashboard laeuft) das kostenlose Programm
    "PreFormServer" (Teil der normalen PreForm-Installation) im
    Hintergrund laufen, z. B. gestartet mit:

        PreFormServer.exe --port 44388

    Dieses Dashboard verbindet sich dann zu http://localhost:44388
    (konfigurierbar ueber "preform_server" in config.json) und fragt dort
    den Status des Geraets mit der hinterlegten IP-Adresse ab. Laeuft kein
    PreFormServer, bleibt die Karte zwangslaeufig ohne Daten - das ist eine
    Einschraenkung von Formlabs selbst, nicht dieses Programms.

    Die Original-Geraete "Form Wash" und "Form Cure" (ohne "L") haben laut
    Formlabs KEINE Netzwerkfunktion und koennen technisch nicht
    eingebunden werden - nur die "L"-Varianten (Form Wash L / Form Cure L).

    Das genaue JSON-Format der Geraeteantwort kann sich je nach
    Geraetetyp/Firmware unterscheiden. Diese Klasse durchsucht die Antwort
    daher defensiv nach den wichtigsten Feldern (siehe FL_*_KEYS oben),
    statt starre Schluessel vorauszusetzen.
    """

    POLL_INTERVAL_SEC = 5

    def __init__(self, printer_cfg: dict, preform_server_url: str):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.preform_url = (preform_server_url or DEFAULT_CONFIG["preform_server"]).rstrip("/")
        self.status = {
            "connected": False,
            "last_update": None,
            "progress": 0,
            "file_name": "-",
            "material": "-",
            "device_status": "UNKNOWN",
            "error": None,
        }
        self._stop = False
        self._device_id = None

    def start(self):
        self._stop = False
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop(self):
        self._stop = True

    def _poll_loop(self):
        self._discover()
        self._last_discover = time.time()
        while not self._stop:
            try:
                # Drucker, der beim Start noch aus war, wird nachtraeglich
                # gefunden (erneute Suche alle 20 s, solange nicht gefunden).
                if (not self.status.get("connected")) and time.time() - getattr(self, "_last_discover", 0) > 20:
                    self._discover()
                    self._last_discover = time.time()
                self._refresh()
            except urllib.error.URLError:
                self.status["connected"] = False
                self.status["error"] = (
                    f"PreFormServer unter {self.preform_url} nicht erreichbar. "
                    f"Laeuft PreFormServer im Hintergrund (z. B. PreFormServer.exe --port 44388)? "
                    f"Es wird kein Internet und kein Formlabs-Login benoetigt."
                )
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _http_json(self, method, path, payload=None, timeout=6):
        url = f"{self.preform_url}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8", errors="ignore")) if raw else {}

    # Die aktuelle Formlabs Local API (PreForm API v1,
    # developer.formlabs.com) nutzt andere Pfade als die aeltere Version:
    #   neu:  GET  /v1/device/list/      POST /v1/device/discover/
    #         (Body: {"timeout_seconds": n, "printer": "<IP|Seriennummer>"})
    #   alt:  GET  /devices/             POST /discover-devices/
    #         (Body: {"ip_address": ..., "timeout_seconds": n})
    # Zuerst wird v1 versucht; bei 404/405 faellt die Klasse auf die alten
    # Pfade zurueck (die zuletzt erfolgreiche Variante wird gemerkt). Beides
    # laeuft ohne Internet/Formlabs-Login im lokalen Netz (Dashboard-
    # registrierte Drucker bzw. Fleet Control braeuchten dagegen ein Login).
    def _discover(self):
        ip = self.cfg["ip"]
        variants = [
            ("/v1/device/discover/", {"timeout_seconds": 5, "printer": ip}),
            ("/discover-devices/", {"ip_address": ip, "timeout_seconds": 8}),
        ]
        if getattr(self, "_api", None) == "legacy":
            variants.reverse()
        for path, body in variants:
            try:
                self._http_json("POST", path, body, timeout=25)
                return
            except urllib.error.HTTPError as e:
                if e.code in (404, 405):
                    continue
                return
            except Exception:
                return

    def _list_devices(self):
        order = ["/v1/device/list/", "/devices/"]
        if getattr(self, "_api", None) == "legacy":
            order.reverse()
        last = None
        for path in order:
            try:
                data = self._http_json("GET", path)
                self._api = "v1" if path.startswith("/v1/") else "legacy"
                return data
            except urllib.error.HTTPError as e:
                last = e
                if e.code in (404, 405):
                    continue
                raise
        raise last

    def _refresh(self):
        data = self._list_devices()
        if isinstance(data, list):
            devices = data
        else:
            devices = data.get("devices", [])
        match = next((d for d in devices if d.get("ip_address") == self.cfg["ip"]), None)

        if not match:
            self.status["connected"] = False
            self.status["error"] = (
                "Geraet mit dieser IP wurde vom PreFormServer (noch) nicht gefunden. "
                "Pruefen: PreFormServer laeuft, Geraet ist eingeschaltet und im "
                "gleichen Netzwerk erreichbar."
            )
            if self.cfg.get("type") == "formlabs_studio_wc":
                self.status["error"] += (
                    " Hinweis: Fuer die Form Studio Wash+Cure nennt Formlabs "
                    "keine Netzwerkschnittstelle - sie taucht ggf. nie in der Geraeteliste auf."
                )
            elif self.cfg.get("type") == "formlabs_studio1":
                self.status["error"] += (
                    " Hinweis: Ob die Form Studio 1 vom PreFormServer gelistet wird, "
                    "ist von Formlabs (noch) nicht dokumentiert."
                )
            return

        self.status["error"] = None
        self._device_id = match.get("id")
        detail = match
        if self._device_id and getattr(self, "_api", None) == "legacy":
            try:
                detail = self._http_json("GET", f"/devices/{self._device_id}/")
            except Exception:
                pass

        self.status["connected"] = bool(match.get("is_connected", True))

        state = _find_first(detail, FL_STATE_KEYS)
        if state:
            self.status["device_status"] = str(state).upper()

        progress_raw = _find_first(detail, FL_PROGRESS_KEYS)
        if progress_raw is not None:
            try:
                pct = float(progress_raw)
                if pct <= 1:
                    pct *= 100
                self.status["progress"] = round(pct, 1)
            except (TypeError, ValueError):
                pass

        file_name = _find_first(detail, FL_FILE_KEYS)
        if file_name:
            self.status["file_name"] = str(file_name)

        if self.cfg.get("type") in FORMLABS_PRINTER_TYPES:
            material = _find_first(detail, FL_MATERIAL_KEYS)
            if material:
                self.status["material"] = str(material)

        # Felder der PreForm API v1 (Devices-Referenz): Restzeit,
        # Tank-/Kartuschen-/Pulvermaterial. Fortschritt in Prozent und Jobname
        # liefert die Geraeteliste NICHT (Fuse: nur "printing_layer"), daher
        # wird hier nichts erfunden.
        try:
            rem_ms = detail.get("estimated_print_time_remaining_ms")
            self.status["remaining_min"] = round(float(rem_ms) / 60000.0) if rem_ms is not None else None
        except (TypeError, ValueError):
            self.status["remaining_min"] = None
        if self.cfg.get("type") in FORMLABS_PRINTER_TYPES and self.status.get("material") in (None, "", "-"):
            mat = detail.get("tank_material_code") or ""
            if not mat:
                for cd in detail.get("cartridge_data") or []:
                    if isinstance(cd, dict) and cd.get("cartridgeMaterialCode"):
                        mat = cd["cartridgeMaterialCode"]
                        break
            mat = mat or detail.get("printer_material_code") or detail.get("cylinder_material_code") or ""
            if mat:
                self.status["material"] = str(mat)
        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")


# ----------------------------------------------------------------------
# Formlabs Web API ("Dashboard Developer API", Cloud)
#
# Quelle (offizielle Formlabs-Doku, formlabs-web-api-latest.html):
#   - Basis: https://api.formlabs.com/developer/v1
#   - Token: POST /o/token/ (application/x-www-form-urlencoded) mit
#     grant_type=client_credentials, client_id, client_secret
#     -> {access_token, token_type, expires_in (86400), scope}
#   - Aufruf: Header "Authorization: bearer <access_token>"
#   - GET /printers/ -> JSON-Array; je Drucker u. a. serial, alias,
#     machine_type_id, firmware_version, printer_status{status,
#     last_pinged_at, current_print_run{name,status,layer_count,
#     currently_printing_layer,estimated_time_remaining_ms,
#     elapsed_duration_ms,material_name,...}}, cartridge_status[],
#     tank_status{}
#   - Limits: 100 Anfragen/s je IP, 1500 Anfragen/Stunde je Nutzer
#     (HTTP 429 + Retry-After) -> hier max. 1 Abruf je 30 s fuer ALLE
#     Formlabs-Karten zusammen (120/h).
# Anregung: das Repo Barytonsax/ha-formlabs (Home-Assistant-Integration auf
# derselben Cloud-API). Voraussetzung: Drucker online und im Formlabs-
# Dashboard registriert; Client-ID/-Secret aus dem Developer-Bereich.
# Es gibt KEINEN Prozentwert - Fortschritt wird aus Schicht bzw. Zeit
# abgeleitet. Die Statuswerte von printer_status.status sind nicht
# vollstaendig dokumentiert und werden daher nur durchgereicht.
# ----------------------------------------------------------------------
FL_CLOUD_BASE = "https://api.formlabs.com/developer/v1"


FL_RUN_ACTIVE = (
    "QUEUED",
    "PREPRINT",
    "PRINTING",
    "PAUSING",
    "PAUSED",
    "ABORTING",
    "WAITING_FOR_RESOLUTION",
    "PREHEAT",
    "PRECOAT",
    "POSTCOAT",
)


class FormlabsCloudClient:
    """Gemeinsamer Zugriff auf die Formlabs Web API (Token-Cache, Abruf-Cache)."""

    def __init__(self):
        self._lock = threading.Lock()
        self.client_id = ""
        self.client_secret = ""
        self._token = None
        self._token_exp = 0.0
        self._cache = None
        self._cache_t = 0.0
        self.last_error = None

    def configure(self, client_id, client_secret):
        with self._lock:
            self.client_id = (client_id or "").strip()
            self.client_secret = (client_secret or "").strip()
            self._token = None
            self._token_exp = 0.0
            self._cache = None
            self._cache_t = 0.0
            self.last_error = None

    def configured(self):
        return bool(self.client_id and self.client_secret)

    def _get_token(self):
        if self._token and time.time() < self._token_exp - 300:
            return self._token
        body = urllib.parse.urlencode(
            {
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            FL_CLOUD_BASE + "/o/token/",
            data=body,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore") or "{}")
        except urllib.error.HTTPError as e:
            if e.code in (400, 401):
                raise RuntimeError("Formlabs-Cloud: Client-ID/-Secret wurden abgelehnt (HTTP %d)." % e.code)
            raise RuntimeError("Formlabs-Cloud: Token-Abruf fehlgeschlagen (HTTP %d)." % e.code)
        tok = data.get("access_token")
        if not tok:
            raise RuntimeError("Formlabs-Cloud: Antwort ohne access_token.")
        try:
            ttl = float(data.get("expires_in") or 86400)
        except (TypeError, ValueError):
            ttl = 86400.0
        self._token = tok
        self._token_exp = time.time() + ttl
        return tok

    def printers(self, max_age=30.0, force=False):
        """Liste aller Drucker des Kontos (gecacht, thread-sicher)."""
        with self._lock:
            if not self.configured():
                raise RuntimeError("Formlabs-Cloud nicht konfiguriert.")
            if (not force) and self._cache is not None and time.time() - self._cache_t < max_age:
                return self._cache
            last_exc = None
            for attempt in (1, 2):
                try:
                    tok = self._get_token()
                    req = urllib.request.Request(
                        FL_CLOUD_BASE + "/printers/",
                        headers={"Authorization": "bearer " + tok, "Accept": "application/json"},
                    )
                    with urllib.request.urlopen(req, timeout=20) as resp:
                        data = json.loads(resp.read().decode("utf-8", errors="ignore") or "[]")
                    if isinstance(data, dict):  # defensiv: falls je Huelle mit "results"
                        data = data.get("results") or data.get("printers") or []
                    if not isinstance(data, list):
                        data = []
                    self._cache, self._cache_t, self.last_error = data, time.time(), None
                    return data
                except urllib.error.HTTPError as e:
                    if e.code == 401 and attempt == 1:
                        self._token = None  # Token abgelaufen/ungueltig -> neu holen
                        last_exc = RuntimeError("Formlabs-Cloud: Token abgelehnt (401).")
                        continue
                    if e.code == 429:
                        ra = e.headers.get("Retry-After") if e.headers else None
                        last_exc = RuntimeError(
                            "Formlabs-Cloud: Abruf-Limit erreicht (429)" + (", erneut in %s s." % ra if ra else ".")
                        )
                    else:
                        last_exc = RuntimeError("Formlabs-Cloud: HTTP-Fehler %d." % e.code)
                    break
                except urllib.error.URLError:
                    last_exc = RuntimeError("Formlabs-Cloud (api.formlabs.com) nicht erreichbar.")
                    break
                except RuntimeError as e:
                    last_exc = e
                    break
            self.last_error = str(last_exc)
            raise last_exc


FL_CLOUD = FormlabsCloudClient()


def _fl_cloud_select(printers, cfg):
    """Ordnet eine Dashboard-Karte einem Cloud-Drucker zu: 1) cfg["fl_serial"],
    2) Alias = Kartenname, 3) Seriennummer = Kartenname, 4) einziger Drucker."""

    def norm(x):
        return str(x or "").strip().lower()

    ser = norm(cfg.get("fl_serial"))
    if ser:
        for p in printers:
            if norm(p.get("serial")) == ser:
                return p
    name = norm(cfg.get("name"))
    for p in printers:
        if name and norm(p.get("alias")) == name:
            return p
    for p in printers:
        if name and norm(p.get("serial")) == name:
            return p
    if len(printers) == 1:
        return printers[0]
    return None


def _fl_parse_ts(txt):
    try:
        return datetime.fromisoformat(str(txt).replace("Z", "+00:00"))
    except Exception:
        return None


class FormlabsCloudConnection:
    """Status eines Formlabs-Druckers ueber die Formlabs Web API (Cloud)."""

    POLL_INTERVAL_SEC = 30

    def __init__(self, printer_cfg: dict, client: "FormlabsCloudClient"):
        self.cfg = printer_cfg
        self.id = printer_cfg["id"]
        self.client = client
        self.status = {
            "connected": False,
            "last_update": None,
            "progress": 0,
            "file_name": "-",
            "material": "-",
            "device_status": "UNKNOWN",
            "error": None,
            "fl_cloud": True,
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
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            for _ in range(self.POLL_INTERVAL_SEC):
                if self._stop:
                    return
                time.sleep(1)

    def _refresh(self):
        printers = self.client.printers(max_age=self.POLL_INTERVAL_SEC - 1)
        pr = _fl_cloud_select(printers, self.cfg)
        if pr is None:
            self.status["connected"] = False
            self.status["error"] = (
                "Kein passender Drucker im Formlabs-Konto gefunden. Kartenname = Alias "
                "des Druckers im Formlabs-Dashboard (oder 'fl_serial' in config.json). "
                "Gefunden: " + (", ".join(str(p.get("alias") or p.get("serial")) for p in printers) or "keine")
            )
            return
        self._apply(pr)

    def _apply(self, pr):
        ps = pr.get("printer_status") or {}
        run = ps.get("current_print_run") or {}
        st = str(ps.get("status") or "").upper()
        run_st = str(run.get("status") or "").upper()
        active = bool(run) and run_st in FL_RUN_ACTIVE
        self.status["error"] = None
        self.status["device_status"] = (run_st if active else st) or "UNKNOWN"
        ping = _fl_parse_ts(ps.get("last_pinged_at"))
        if ping is not None:
            try:
                age = (datetime.now(ping.tzinfo) - ping).total_seconds() if ping.tzinfo else 0
            except Exception:
                age = 0
            self.status["connected"] = age < 900 and st != "OFFLINE"
        else:
            self.status["connected"] = bool(st) and st != "OFFLINE"

        pct = 0.0
        layers, cur = run.get("layer_count"), run.get("currently_printing_layer")
        try:
            if active and layers and cur is not None and float(layers) > 0:
                pct = float(cur) / float(layers) * 100.0
            elif active:
                el = float(run.get("elapsed_duration_ms") or 0)
                rem = float(run.get("estimated_time_remaining_ms") or 0)
                if el + rem > 0:
                    pct = el / (el + rem) * 100.0
        except (TypeError, ValueError):
            pct = 0.0
        self.status["progress"] = round(max(0.0, min(100.0, pct)), 1)
        self.status["file_name"] = str(run.get("name") or "-") if active else "-"

        material = ""
        if active:
            material = run.get("material_name") or run.get("material") or ""
        if not material:
            for cs in pr.get("cartridge_status") or []:
                c = (cs or {}).get("cartridge") or {}
                if c.get("inside_printer") and not c.get("is_empty"):
                    material = c.get("display_name") or c.get("material") or ""
                    break
        if not material:
            tank = (pr.get("tank_status") or {}).get("tank") or {}
            material = tank.get("material") or ""
        self.status["material"] = str(material) if material else "-"

        try:
            rem_ms = run.get("estimated_time_remaining_ms")
            self.status["remaining_min"] = round(float(rem_ms) / 60000.0) if (active and rem_ms is not None) else None
        except (TypeError, ValueError):
            self.status["remaining_min"] = None
        self.status["fl_serial"] = pr.get("serial")
        self.status["fl_firmware"] = pr.get("firmware_version")
        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")
