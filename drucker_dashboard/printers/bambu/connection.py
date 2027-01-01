"""Bambu-Lab-Anbindung, Teil: connection."""

import paho.mqtt.client as mqtt
import ssl
import threading
import time
import uuid


class PrinterConnectionConnectionMixin:
    """Haelt die MQTT-Verbindung zu einem Bambu Lab Drucker und den
    zuletzt empfangenen, aufbereiteten Status."""

    PUSHALL_INTERVAL_SEC = 300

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
            # Soll-/Zieltemperaturen fuer Duese/Bett, zusaetzlich
            # zu den bereits vorhandenen Ist-Werten - siehe
            # _apply_print_report() fuer die Feldnamen im MQTT-Report.
            "nozzle_target_temp": None,
            "chamber_target_temp": None,
            "fans": {},
            "bed_target_temp": None,
            "remaining_min": None,
            "ams": [],
            "ams_units": [],  # Luftfeuchtigkeit je AMS-Einheit, siehe _apply_print_report()
            # Letzter bekannter Wert von "ipcam.rtsp_url" aus dem
            # MQTT-Report - None, solange noch kein Report mit diesem Feld
            # empfangen wurde; der woertliche String "disable", solange am
            # Drucker die Einstellung "LAN Only Liveview" nicht aktiviert
            # ist; sonst die tatsaechliche RTSPS-Stream-URL. Siehe
            # bambu_rtsp_mjpeg_generator() und /camera/<printer_id>.
            "ipcam_rtsp_url": None,
        }
        self._client = None
        self._stop = False
        self._paused = False
        self._last_pushall = 0.0
        self._connected_at = None  # v2.5.3, siehe _on_connect()/_on_disconnect()

    def start(self):
        self._stop = False
        client_id = f"dashboard-{self.id}-{uuid.uuid4().hex[:6]}"
        self._client = mqtt.Client(client_id=client_id, protocol=mqtt.MQTTv311)
        self._client.username_pw_set("bblp", self.cfg["access_code"])
        self._client.tls_set_context(ssl._create_unverified_context())
        self._client.tls_insecure_set(True)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._client.on_disconnect = self._on_disconnect
        self._client.reconnect_delay_set(min_delay=1, max_delay=15)
        threading.Thread(target=self._connect_loop, daemon=True).start()

    def _connect_loop(self):
        while not self._stop:
            if self._paused:
                # Waehrend eines FTPS-Uploads bewusst pausiert (siehe
                # pause_mqtt()/resume_mqtt()) - kein Reconnect-Versuch,
                # bis explizit fortgesetzt wird.
                time.sleep(0.5)
                continue
            try:
                self._client.connect(self.cfg["ip"], int(self.cfg.get("mqtt_port", 8883)), keepalive=30)
                self._client.loop_forever(retry_first_connection=True)
            except Exception as e:
                # Vorher wurde ein Verbindungsfehler (z. B. falsche
                # IP/Port, Netzwerk nicht erreichbar, TLS-Handshake
                # schlaegt fehl) komplett verschluckt - der Status-Punkt
                # wurde zwar korrekt rot, aber es gab in der Konsole
                # KEINERLEI Hinweis darauf, WARUM die Verbindung nicht
                # zustande kommt (im Unterschied zu einer abgelehnten
                # Anmeldung, die stattdessen ueber _on_connect() mit einem
                # rc != 0 laeuft, siehe dort). Gemeldeter Fall: A1 mini
                # zeigt dauerhaft rot, obwohl die Kamera - die OHNE MQTT
                # und ohne Anmeldedaten auskommt, siehe
                # bambu_rtsp_mjpeg_generator()/Port 6000 - ein bewegtes
                # Bild liefert; das MQTT-Problem war damit von
                # Netzwerkproblemen NICHT zu unterscheiden, ohne diese
                # Ausgabe. Gleiches Praefix-Schema wie bei [MK6-FFMPEG].
                print(f"[MK6-MQTT] ({self.cfg.get('name', '?')} / {self.cfg.get('ip', '?')}): Verbindungsfehler: {e!r}")
                self.status["connected"] = False
                time.sleep(5)
            if self._stop:
                break
            time.sleep(3)

    def stop(self):
        self._stop = True
        try:
            if self._client:
                self._client.disconnect()
        except Exception:
            pass

    def pause_mqtt(self):
        """Trennt die MQTT-Verbindung voruebergehend und unterdrueckt
        automatisches Reconnect, bis resume_mqtt() aufgerufen wird.

        Hintergrund: Selbst mit vollstaendiger Prozess-Isolation
        des FTPS-Uploads (siehe _run_ftps_upload_worker()) trat der
        Verbindungsabbruch auf der X1-Serie weiterhin identisch auf -
        das schliesst Python-Thread-/GIL-Konkurrenz als Ursache aus.
        Was in beiden Faellen unveraendert blieb: die dauerhaft aktive
        MQTT-Verbindung im Hauptprozess laeuft parallel zur FTPS-
        Datenverbindung weiter. Vermutung: der eingebettete Netzwerk-
        Stack des Druckers kommt mit einer gleichzeitig aktiven MQTT-
        Verbindung UND einer neuen, datenintensiven FTPS-Verbindung
        nicht zuverlaessig zurecht. Deshalb wird die MQTT-Verbindung
        jetzt waehrend des Uploads bewusst kurz getrennt."""
        self._paused = True
        try:
            if self._client:
                self._client.disconnect()
        except Exception:
            pass

    def resume_mqtt(self):
        """Hebt eine mit pause_mqtt() gesetzte Pause wieder auf - der
        Hintergrund-Thread (_connect_loop) verbindet sich danach
        automatisch neu."""
        self._paused = False

    def wait_for_mqtt_reconnect(self, timeout: float = 15.0) -> bool:
        """Wartet bis zu `timeout` Sekunden darauf, dass die MQTT-
        Verbindung nach resume_mqtt() wiederhergestellt ist (fuer
        _request_print(), das eine aktive Verbindung braucht)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.status.get("connected"):
                return True
            time.sleep(0.3)
        return self.status.get("connected", False)
