"""Anbindung: ultimaker."""

from datetime import datetime
import json
import os
import threading
import time
import urllib.parse
import uuid

from drucker_dashboard.printers.http import _build_digest_authorization, _build_multipart_body, _parse_digest_challenge


class UltimakerConnection:
    """Bindet einen netzwerkfaehigen Ultimaker-Drucker (UM3, S3, S5, S7,
    Factor 4, ...) ueber dessen offizielle, direkt auf dem Drucker
    laufende lokale REST-API ein: http://<Drucker-IP>/api/v1/ (Swagger-
    Dokumentation dazu ist direkt am Drucker unter
    http://<Drucker-IP>/docs/api/ abrufbar).

    Diese API ist fuer reine Status-Abfragen OHNE Authentifizierung
    nutzbar - ein Login/API-Key wird laut Ultimaker-Dokumentation nur
    fuer schreibende Aktionen (z. B. Druckauftrag starten) benoetigt.
    Dieses Dashboard fragt ausschliesslich lesend ab, es ist daher kein
    API-Key noetig.

    Verwendete Endpunkte:
      GET /api/v1/printer/status                                -> Status-Text (z. B. "printing", "idle")
      GET /api/v1/print_job                                     -> aktueller Druckauftrag (404 wenn keiner laeuft)
      GET /api/v1/printer/bed/temperature                       -> {"current":.., "target":..}
      GET /api/v1/printer/heads/0/extruders/0/hotend/temperature -> {"current":.., "target":..}

    Hinweis: Ultimaker-Desktopdrucker (UM3/S-Serie) haben keinen
    Kammertemperatursensor - dieses Feld bleibt daher immer leer, das
    ist normal und kein Fehler.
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
                self.status["error"] = "Drucker nicht erreichbar (IP/Port pruefen)."
            except Exception as e:
                self.status["connected"] = False
                self.status["error"] = str(e)
            time.sleep(self.POLL_INTERVAL_SEC)

    def _base_url(self):
        return f"http://{self.cfg['ip']}:{int(self.cfg.get('port', 80))}"

    def _get(self, path):
        url = self._base_url() + path
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
        return json.loads(raw.decode("utf-8", errors="ignore")) if raw else None

    def _refresh(self):
        state = self._get("/api/v1/printer/status")
        if not self.status.get("model"):  # Fuer die Dateipruefung
            try:
                variant = self._get("/api/v1/system/variant")
                if isinstance(variant, str):
                    self.status["model"] = variant
            except Exception:
                pass
        self.status["connected"] = True
        self.status["error"] = None
        if isinstance(state, str) and state:
            self.status["gcode_state"] = state.upper()

        # Kein aktiver Druckauftrag -> Ultimaker antwortet hier mit 404,
        # das ist der Normalfall im Leerlauf, keine Fehlermeldung wert.
        try:
            job = self._get("/api/v1/print_job")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                job = None
            else:
                raise

        if job:
            if job.get("name"):
                self.status["file_name"] = job["name"]
            progress = job.get("progress")
            if progress is not None:
                self.status["progress"] = round(float(progress) * 100, 1)
            elapsed = job.get("time_elapsed")
            total = job.get("time_total")
            if elapsed is not None and total is not None and total > elapsed:
                self.status["remaining_min"] = round((total - elapsed) / 60)
        else:
            self.status["file_name"] = "-"
            self.status["progress"] = 0
            self.status["remaining_min"] = None
        self._apply_job_state(state, job)

        try:
            bed = self._get("/api/v1/printer/bed/temperature")
            if bed and bed.get("current") is not None:
                self.status["bed_temp"] = round(bed["current"], 1)
            # Soll-/Zieltemperatur - offiziell dokumentiertes
            # Feld "target" in derselben Antwort wie "current" (am
            # Drucker selbst abrufbare Swagger-Doku, "/docs/api/").
            if bed and bed.get("target") is not None:
                self.status["bed_target_temp"] = round(bed["target"], 1)
        except Exception:
            pass

        try:
            hotend = self._get("/api/v1/printer/heads/0/extruders/0/hotend/temperature")
            if hotend and hotend.get("current") is not None:
                self.status["nozzle_temp"] = round(hotend["current"], 1)
            if hotend and hotend.get("target") is not None:
                self.status["nozzle_target_temp"] = round(hotend["target"], 1)
        except Exception:
            pass

        self.status["last_update"] = datetime.now().strftime("%H:%M:%S")

    def _apply_job_state(self, printer_state, job):
        """Pause, Ende und Abbruch stehen nur in /api/v1/print_job (state/result);
        /api/v1/printer/status bleibt dabei auf "printing"."""
        job_state = str((job or {}).get("state") or "").lower()
        result = str((job or {}).get("result") or "").lower()
        ended = None
        if job_state.startswith("aborted") or (job_state in ("wait_cleanup", "post_print") and result == "aborted"):
            ended = "ABORTED"
        elif job_state.startswith("failed") or (job_state in ("wait_cleanup", "post_print") and result == "failed"):
            ended = "FAILED"
        elif job_state in ("wait_cleanup", "post_print", "finished"):
            ended = "FINISH"
        # Solange der Drucker selbst noch "printing" meldet, ist der Bauraum nicht frei
        self.status["awaiting_cleanup"] = bool(ended) and str(printer_state).lower() == "printing"
        if str(printer_state).lower() in ("error", "maintenance", "booting"):
            return
        if ended:
            self.status["gcode_state"] = ended
            self.status["remaining_min"] = None
        elif job_state in ("pausing", "paused", "wait_user_action"):
            self.status["gcode_state"] = "PAUSED"
        elif job_state in ("printing", "resuming", "pre_print"):
            self.status["gcode_state"] = "PRINTING"

    # ------------------------------------------------------------------
    # Druckauftrag per Drag & Drop
    #
    # Anders als die reinen Status-Abfragen oben verlangt die Ultimaker-
    # API fuer schreibende Aktionen (Datei hochladen + Druck starten)
    # eine Authentifizierung per HTTP Digest Auth mit einem id/key-Paar,
    # das der Drucker erst nach BESTAETIGUNG AM EIGENEN DISPLAY ausgibt
    # ("Kopplung", vergleichbar mit Bluetooth-Pairing) - siehe
    # start_pairing()/check_pairing(). Quelle: offizielle Ultimaker-
    # Swagger-Dokumentation (direkt am Drucker unter /docs/api/
    # abrufbar) sowie mehrere unabhaengige Community-Threads im
    # UltiMaker-Forum, die den Ablauf uebereinstimmend beschreiben -
    # keine geratenen Endpunkte.
    # ------------------------------------------------------------------
    def start_pairing(self):
        """Schritt 1 von 2 der Kopplung: fragt beim Drucker eine neue
        id/key-Kombination an. Der Drucker zeigt danach am eigenen
        Display eine Bestaetigungs-Abfrage - die Kombination ist erst
        gueltig, nachdem der Nutzer dort zugestimmt hat (siehe
        check_pairing()). "application"/"user" sind Pflichtfelder laut
        Ultimaker-API (ohne sie: Fehler "application or user not
        supplied") und werden nur am Drucker-Display angezeigt, damit
        erkennbar ist, welche Anwendung um Zugriff bittet."""
        body = urllib.parse.urlencode(
            {
                "application": "DruckerDashboard",
                "user": "dashboard",
            }
        ).encode()
        req = urllib.request.Request(
            self._base_url() + "/api/v1/auth/request",
            data=body,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["id"], data["key"]

    def check_pairing(self, auth_id: str) -> str:
        """Schritt 2: fragt ab, ob der Nutzer die Kopplungsanfrage am
        Drucker-Display bereits bestaetigt (oder abgelehnt) hat. Liefert
        den vom Drucker gemeldeten Status als String, typischerweise
        "authorized", "unauthorized" oder ein Zwischenzustand, waehrend
        noch niemand am Display reagiert hat."""
        req = urllib.request.Request(
            self._base_url() + f"/api/v1/auth/check/{auth_id}",
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data.get("message", "unknown")

    def _digest_challenge_or_none(self, timeout: float = 5.0):
        """Versucht, ueber eine leere Anfrage (POST OHNE Datei) an das
        eigentliche Ziel-Endpunkt (/api/v1/print_job) eine 401-Antwort
        mit "WWW-Authenticate: Digest ..." zu erhalten. Liefert die
        geparste Challenge (dict), oder **None**, falls der Drucker gar
        keine Digest-Authentifizierung fuer Druckauftraege verlangt -
        in dem Fall sendet send_print() den Upload ganz ohne
        Authorization-Header.

        Dadurch muss der eigentliche Datei-Upload nur EINMAL gesendet
        werden (kein zweimaliges Senden wie bei generischen Digest-
        Auth-Bibliotheken ueblich), UND die Implementierung funktioniert
        sowohl mit echter Ultimaker-Hardware (verlangt zwingend Digest-
        Auth) als auch mit vereinfachten Nachbauten der Ultimaker-API
        (z. B. eigenen Heimprojekten), die den Druckstart bewusst OHNE
        Authentifizierung implementieren - siehe docs/historie.md fuer den
        konkreten Fall, der zu dieser Anpassung gefuehrt hat: dort
        prueft der `/print_job`-Endpunkt lediglich, ob ein Datei-Feld
        mitgeschickt wurde, aber keinerlei Anmeldedaten.

        WICHTIG (v1.6.5 - Korrektur): Vorherige Versionen warfen bei
        JEDER Antwort ausser 401 eine Exception, in der Annahme, jeder
        Ultimaker-kompatible Drucker wuerde zwingend Digest-Auth
        verlangen. Das war zu strikt - eine 400-Antwort (wie beim oben
        beschriebenen Nachbau, dessen /print_job-Handler die leere
        Probe-Anfrage schlicht als "keine Datei mitgeschickt" ablehnt,
        OHNE ueberhaupt eine Authentifizierungspruefung zu erreichen)
        bedeutet nicht zwangslaeufig einen Fehler - es kann schlicht
        heissen, dass keine Authentifizierung noetig ist."""
        req = urllib.request.Request(
            self._base_url() + "/api/v1/print_job",
            data=b"",
            method="POST",
            headers={"Accept": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=timeout)
            # Akzeptierte sogar die leere Anfrage klaglos -> definitiv
            # keine Authentifizierung noetig.
            return None
        except urllib.error.HTTPError as e:
            if e.code == 401:
                www_auth = e.headers.get("WWW-Authenticate", "")
                if www_auth.lower().startswith("digest"):
                    return _parse_digest_challenge(www_auth)
                raise RuntimeError(f"Unerwartetes Authentifizierungsschema vom Drucker: {www_auth!r}") from e
            # Jede andere Fehlerantwort (z. B. 400 "kein Datei-Feld
            # gefunden") deutet darauf hin, dass der Endpunkt ueberhaupt
            # keine Authentifizierung prueft - der Fehler kommt allein
            # daher, dass die Probe-Anfrage absichtlich keine Datei
            # mitschickt. In dem Fall wird ohne Anmeldedaten gesendet;
            # sollte das tatsaechlich falsch sein, meldet der spaetere
            # echte Upload-Versuch das ueber einen klaren 401-Fehler
            # (siehe send_print()).
            return None

    def send_print(self, local_path: str, job_name: str, on_progress=None):
        """Laedt local_path (eine fertig gesclicte .gcode-Datei, z. B.
        aus Cura exportiert) per POST an /api/v1/print_job hoch und
        startet den Druck - mit Digest-Authentifizierung, falls der
        Drucker das verlangt (siehe _digest_challenge_or_none()), sonst
        ohne. Setzt eine vorherige erfolgreiche Kopplung voraus
        (self.cfg["ultimaker_auth_id"]/["ultimaker_auth_key"], siehe
        start_pairing()/check_pairing()) - die Zugangsdaten werden nur
        dann tatsaechlich mitgesendet, wenn der Drucker ueberhaupt
        Digest-Auth verlangt. on_progress(sent, total) wird nur einmal
        am Ende aufgerufen (kein granulares Fortschritts-Feedback
        waehrend des Uploads - die Ultimaker-API bietet dafuer keinen
        Hook, und gcode-Dateien sind i. d. R. deutlich kleiner als
        Bambu-3mf-Pakete, sodass der Upload meist ohnehin schnell
        abgeschlossen ist)."""
        auth_id = self.cfg.get("ultimaker_auth_id")
        auth_key = self.cfg.get("ultimaker_auth_key")
        if not auth_id or not auth_key:
            raise RuntimeError(
                "Dieser Ultimaker ist noch nicht mit dem Dashboard gekoppelt - "
                'bitte zuerst ueber den Button "Jetzt koppeln" koppeln und '
                "die Anfrage am Drucker-Display bestaetigen."
            )

        total_size = os.path.getsize(local_path)
        challenge = self._digest_challenge_or_none()
        uri = "/api/v1/print_job"

        boundary = uuid.uuid4().hex
        with open(local_path, "rb") as f:
            file_bytes = f.read()
        body = _build_multipart_body(
            boundary,
            fields=[("jobname", job_name)],
            files=[("file", os.path.basename(local_path), file_bytes)],
        )

        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        }
        if challenge is not None:
            headers["Authorization"] = _build_digest_authorization(challenge, auth_id, auth_key, "POST", uri)

        req = urllib.request.Request(
            self._base_url() + uri,
            data=body,
            method="POST",
            headers=headers,
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            if e.code == 401:
                raise RuntimeError(
                    "Der Drucker hat die gespeicherten Zugangsdaten abgelehnt "
                    "(HTTP 401) - die Kopplung wurde vermutlich am Drucker "
                    "zurueckgesetzt. Bitte erneut koppeln."
                ) from e
            raise RuntimeError(
                f"Drucker lehnte den Druckauftrag ab (HTTP {e.code}){': ' + detail if detail else ''}."
            ) from e

        if on_progress:
            on_progress(total_size, total_size)

    # Laufenden Druck abbrechen - PUT /api/v1/print_job/state mit
    # {"target": "abort"}, offiziell dokumentierter Endpunkt laut
    # Ultimaker-Swagger-Doku (siehe Klassendoku oben, /docs/api/ direkt
    # am Drucker). Verlangt dieselbe Digest-Authentifizierung wie
    # send_print() - die Challenge wird bewusst ueber die bereits
    # bestehende Probe gegen /api/v1/print_job geholt (_digest_challenge_
    # or_none()) statt eine zweite, identische Probe gegen /print_job/
    # state zu bauen: laut RFC 2617 gilt eine Digest-Challenge fuer den
    # gesamten "Protection Space" (hier: alle schreibenden Endpunkte
    # desselben Druckers), nicht nur fuer den einen Pfad, ueber den sie
    # angefragt wurde.
    def abort_print(self):
        auth_id = self.cfg.get("ultimaker_auth_id")
        auth_key = self.cfg.get("ultimaker_auth_key")
        if not auth_id or not auth_key:
            raise RuntimeError(
                "Dieser Ultimaker ist noch nicht mit dem Dashboard gekoppelt - "
                "Abbrechen ueber das Dashboard ist daher nicht moeglich."
            )
        uri = "/api/v1/print_job/state"
        challenge = self._digest_challenge_or_none()
        body = json.dumps({"target": "abort"}).encode()
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if challenge is not None:
            headers["Authorization"] = _build_digest_authorization(challenge, auth_id, auth_key, "PUT", uri)
        req = urllib.request.Request(self._base_url() + uri, data=body, method="PUT", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            if e.code == 401:
                raise RuntimeError(
                    "Der Drucker hat die gespeicherten Zugangsdaten abgelehnt "
                    "(HTTP 401) - die Kopplung wurde vermutlich am Drucker "
                    "zurueckgesetzt. Bitte erneut koppeln."
                ) from e
            raise RuntimeError(
                f"Drucker lehnte den Abbruch-Befehl ab (HTTP {e.code}){': ' + detail if detail else ''}."
            ) from e
