"""Anbindung externer Dienste: extras_mqtt."""

import paho.mqtt.client as mqtt
import ssl
import threading
import time
import uuid


# ----------------------------------------------------------------------
# Zweiter, unabhaengiger MQTT-Broker fuer frei definierbare Sensoren
# und Schaltflaechen, die einer Drucker-Karte angehaengt werden
# ----------------------------------------------------------------------
class ExtrasMqttManager:
    """Verbindet sich (falls in config.json unter "extras_mqtt" aktiviert)
    zu einem ZWEITEN, von den Druckern unabhaengigen MQTT-Broker (z. B.
    einem Heimautomatisierungs-Broker wie Mosquitto/Home Assistant) und
    haelt die zuletzt empfangenen Werte aller relevanten Topics vor.

    Sensoren: ein an einem Drucker hinterlegter "extras"-Eintrag mit
    kind="sensor" abonniert "topic" und zeigt den zuletzt empfangenen
    Rohwert (als Text) auf der Drucker-Karte an.

    Schalter: ein Eintrag mit kind="switch" zeigt zwei Buttons ("Ein"/
    "Aus") auf der Karte. Ein Klick veroeffentlicht den konfigurierten
    payload_on/payload_off auf "command_topic" - es wird kein Zustand
    vom Broker zurueckgelesen (einfache "Fire-and-forget"-Schaltflaeche,
    wie angefragt).
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg.get("extras_mqtt") or {}
        self.values = {}
        self._values_lock = threading.Lock()
        self._client = None
        self._stop = False
        self.connects = 0  # Anzahl erfolgreicher Verbindungsaufbauten
        self._sequences = {}  # Schalter -> laufende Nummer des letzten Befehls
        self._send_lock = threading.Lock()

    def start(self):
        if not self.cfg.get("enabled") or not self.cfg.get("host"):
            return
        self._stop = False
        threading.Thread(target=self._connect_loop, daemon=True).start()

    def stop(self):
        self._stop = True
        try:
            if self._client:
                self._client.disconnect()
        except Exception:
            pass

    def _connect_loop(self):
        client_id = f"dashboard-extras-{uuid.uuid4().hex[:6]}"
        self._client = mqtt.Client(client_id=client_id, protocol=mqtt.MQTTv311)
        if self.cfg.get("username"):
            self._client.username_pw_set(self.cfg.get("username"), self.cfg.get("password", ""))
        if self.cfg.get("tls"):
            self._client.tls_set_context(ssl._create_unverified_context())
            self._client.tls_insecure_set(True)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._client.reconnect_delay_set(min_delay=1, max_delay=15)

        while not self._stop:
            try:
                self._client.connect(self.cfg["host"], int(self.cfg.get("port", 1883)), keepalive=30)
                self._client.loop_forever(retry_first_connection=True)
            except Exception:
                time.sleep(5)
            if self._stop:
                break
            time.sleep(3)

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            client.subscribe("#")
            self.connects += 1

    def _on_message(self, client, userdata, msg):
        # "#"-Abo - Wertespeicher begrenzen (Topics + Nutzlast-Laenge), sonst waechst er bei einem
        # geschwaetzigen Broker unbegrenzt. Aktualisierte Topics rutschen ans Ende (LRU), aelteste fallen raus.
        try:
            val = msg.payload[:2000].decode("utf-8", errors="ignore")
            with self._values_lock:
                self.values.pop(msg.topic, None)
                self.values[msg.topic] = val
                while len(self.values) > 4000:
                    self.values.pop(next(iter(self.values)), None)
        except Exception:
            pass

    def get_value(self, topic):
        if not topic:
            return None
        return self.values.get(topic)

    def list_topics(self, limit=300):
        """Liefert die zuletzt empfangenen Topic/Wert-Paare (durch
        das breite "#"-Abo in _on_connect() bereits ALLE Topics dieses
        Brokers, nicht nur konfigurierte Sensoren) - dient dem
        "MQTT-Sensoren"-Dialog im Frontend als Hilfe beim Einrichten: der
        Nutzer sieht die tatsaechlich ankommenden Topics/Werte, statt das
        Topic blind abtippen zu muessen (haeufigste Fehlerquelle bei der
        bisherigen reinen config.json-Konfiguration, siehe docs/historie.md).
        Alphabetisch sortiert, auf `limit` Eintraege begrenzt (rein zum
        Schutz vor einer sehr "geschwaetzigen" Broker-Installation mit
        tausenden Topics - eine Momentaufnahme, kein Anspruch auf
        Vollstaendigkeit)."""
        with self._values_lock:
            snapshot = list(self.values.items())
        items = sorted(snapshot)[:limit]
        return [{"topic": t, "value": v} for t, v in items]

    def is_connected(self):
        return bool(self._client and self._client.is_connected())

    def publish(self, topic, payload, qos=0, retain=False):
        if not self._client:
            return False
        try:
            self._client.publish(topic, payload, qos=qos, retain=retain)
            return True
        except Exception:
            return False

    def cancel(self, key):
        """Beendet ausstehende Wiederholungen eines Schalters."""
        with self._send_lock:
            self._sequences[key] = self._sequences.get(key, 0) + 1

    def send_command(self, key, topic, payload, settings, qos=0):
        """Sendet einen Schaltbefehl, auf Wunsch mehrfach hintereinander ("repeat", "interval_ms" in `settings`).
        Die erste Nachricht geht sofort raus, der Rest im Hintergrund. Ein neuer Befehl desselben Schalters (`key`)
        beendet die ausstehenden Wiederholungen, damit sich "Ein" und "Aus" nicht mischen.
        """
        with self._send_lock:
            sequence = self._sequences[key] = self._sequences.get(key, 0) + 1
            if not self.publish(topic, payload, qos):
                return False
        repeat = int(settings.get("repeat") or 1)
        if repeat > 1:
            pause = int(settings.get("interval_ms") or 500) / 1000
            threading.Thread(
                target=self._repeat, args=(key, sequence, repeat - 1, pause, topic, payload, qos), daemon=True
            ).start()
        return True

    def _repeat(self, key, sequence, times, pause, topic, payload, qos):
        for _ in range(times):
            time.sleep(pause)
            with self._send_lock:
                if self._stop or self._sequences.get(key) != sequence:
                    return
                self.publish(topic, payload, qos)
