"""Sendet den Druckfortschritt (ganze Prozent) je Drucker an den Broker der MQTT-Geraete.

Gesendet wird an das beim Drucker eingetragene Topic, nur bei einer Aenderung (sowie nach jedem neuen
Verbindungsaufbau zum Broker). "retained" ist je Drucker waehlbar. Ist der Drucker nicht erreichbar, wird die
eingetragene Offline-Nachricht gesendet.
"""

import threading
import time

INTERVAL_SEC = 1.0
OFFLINE_DELAY_SEC = 10  # kurze Aussetzer und der Programmstart zaehlen nicht


def clean_progress_config(data):
    """Gibt (angegebene einstellungen, fehlertext | None) zurueck. Leer, wenn "progress_topic" fehlt."""
    if "progress_topic" not in data:
        return {}, None
    topic = str(data.get("progress_topic") or "").strip()[:300]
    if "#" in topic or "+" in topic:
        return {}, "Druckfortschritt: Das Topic darf keine Platzhalter (+ oder #) enthalten."
    cfg = {"progress_topic": topic}
    if "progress_retain" in data:
        cfg["progress_retain"] = bool(data["progress_retain"])
    if "progress_offline" in data:
        cfg["progress_offline"] = str(data["progress_offline"] or "").strip()[:300]
    return cfg, None


def progress_percent(status):
    """Fortschritt als ganze Zahl 0..100 oder ``None``, solange der Drucker nichts Verlaessliches meldet."""
    if not status.get("connected") or status.get("gcode_state") == "UNKNOWN":
        return None
    try:
        return max(0, min(100, int(float(status.get("progress")))))
    except (TypeError, ValueError, OverflowError):
        return None


class ProgressPublisher:
    def __init__(self, app):
        self.app = app
        self._sent = {}  # printer_id -> zuletzt gesendeter Stand
        self._lost = {}  # printer_id -> Zeitpunkt, seit dem der Drucker nicht erreichbar ist

    def start(self):
        threading.Thread(target=self._loop, daemon=True, name="progress-mqtt").start()

    def _loop(self):
        while True:
            try:
                self.publish_changes()
            except Exception as e:
                print(f"[MK6] Druckfortschritt konnte nicht gesendet werden: {e}")
            time.sleep(INTERVAL_SEC)

    def publish_changes(self):
        broker = self.app.extras  # wird beim Speichern der Broker-Einstellungen ersetzt
        if not broker.is_connected():
            return
        for printer in list(self.app.cfg["printers"]):
            topic = printer.get("progress_topic")
            conn = self.app.connections.get(printer["id"])
            if not topic or conn is None:
                continue
            message = self._message(printer, conn.status)
            if message is None:
                continue
            retain = printer.get("progress_retain", True)
            state = (broker, broker.connects, topic, message, retain)
            if self._sent.get(printer["id"]) != state and broker.publish(topic, message, qos=1, retain=retain):
                self._sent[printer["id"]] = state

    def _message(self, printer, status):
        """Die aktuell zu sendende Nachricht oder ``None``."""
        if status.get("connected"):
            self._lost.pop(printer["id"], None)
            percent = progress_percent(status)
            return None if percent is None else str(percent)
        since = self._lost.setdefault(printer["id"], time.monotonic())
        if time.monotonic() - since < OFFLINE_DELAY_SEC:
            return None
        return printer.get("progress_offline") or None
