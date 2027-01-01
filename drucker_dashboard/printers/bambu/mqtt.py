"""Bambu-Lab-Anbindung, Teil: mqtt."""

import json
import paho.mqtt.client as mqtt
import time

from drucker_dashboard.gcode.targets import BAMBU_OPEN_FRAME_FAMILIES


class PrinterConnectionMqttMixin:
    def _on_connect(self, client, userdata, flags, rc):
        # Verbindungsergebnis (Erfolg UND Ablehnung) jetzt in der
        # Konsole protokolliert - vorher wurde ein rc != 0 (z. B. falscher
        # Access Code/Seriennummer -> vom Drucker abgelehnte Anmeldung)
        # kommentarlos nur auf "connected": False gesetzt, ohne jeden
        # Hinweis in der Konsole auf den Grund. `mqtt.connack_string(rc)`
        # liefert dafuer die vom MQTT-Protokoll vorgegebene Klartext-
        # Bedeutung (z. B. "Connection Refused: not authorised").
        label = f"{self.cfg.get('name', '?')} / {self.cfg.get('ip', '?')}"
        try:
            reason = mqtt.connack_string(rc)
        except Exception:
            reason = str(rc)
        print(f"[MK6-MQTT] ({label}): Verbindung {'erfolgreich' if rc == 0 else 'ABGELEHNT'} (rc={rc}: {reason})")
        if rc == 0:
            # Zeitpunkt der erfolgreichen Verbindung merken, um in
            # _on_disconnect() die Standzeit bis zu einem (unerwarteten)
            # Abbruch protokollieren zu koennen - gemeldeter Fall (A1 mini):
            # Verbindung wird angenommen (rc=0), bricht aber kurz danach mit
            # rc=7 (MQTT_ERR_CONN_LOST, Client-Bibliothek - keine vom
            # Drucker gesendete Abmelde-Nachricht, sondern ein unerwartet
            # geschlossener Socket) wieder ab. Ohne Zeitangabe laesst sich
            # nicht unterscheiden, ob das SOFORT nach einer bestimmten
            # Aktion (Subscribe/Publish, s. u.) oder erst nach Ablauf des
            # Keepalive-Intervalls (30s) passiert - beides deutet auf eine
            # Andere Ursache hin. Siehe docs/historie.md v2.5.3.
            self._connected_at = time.time()
            self.status["connected"] = True
            topic = f"device/{self.cfg['serial']}/report"
            client.subscribe(topic)
            print(f"[MK6-MQTT] ({label}): Topic '{topic}' abonniert.")
            # Zusaetzlich das eigene "request"-Topic abonnieren -
            # NICHT um eigene Befehle zu verarbeiten (siehe _on_message:
            # Nachrichten auf diesem Topic werden dort explizit NICHT an
            # _apply_print_report() weitergereicht), sondern rein zu
            # Diagnosezwecken: der lokale MQTT-Broker eines Bambu-
            # Druckers liefert laut MQTT-Spezifikation JEDEM auf ein
            # Topic abonnierten Client ALLE darauf veroeffentlichten
            # Nachrichten - unabhaengig davon, WER sie gesendet hat. Ist
            # also gleichzeitig Bambu Studio mit demselben Drucker
            # verbunden und sendet von dort aus einen Druck mit
            # project_file, sieht auch dieses Dashboard diesen Befehl
            # mit. Hintergrund: siehe _log_foreign_project_file_command()
            # unten - damit laesst sich das tatsaechliche, nicht
            # dokumentierte "ams_mapping"-Format fuer AMS-HT-Faecher OHNE
            # Wireshark/Mitmproxy erfassen (Nutzer hat keine Moeglichkeit
            # Fuer eine solche Analyse, siehe docs/historie.md v2.2.20).
            #
            # Fuer bambu_family=="a1" bewusst ausgesetzt.
            # Beim A1 mini fuehrte dieses Subscribe reproduzierbar (Standzeit
            # 0,0s, siehe v2.5.3) zu einer sofortigen, unerwarteten Trennung
            # (rc=7/CONN_LOST) - X1/H2 sind davon nicht betroffen. Der v2.5.4-
            # Test (dieses eine Subscribe probeweise ausgesetzt, da als
            # einziges der drei Schritte rein diagnostisch und ohne
            # Funktionsverlust entbehrlich) wurde vom Nutzer bestaetigt: mit
            # ausgesetztem Subscribe haelt die Verbindung zum A1 mini seitdem
            # dauerhaft, sowohl im Test als auch im Produktivbetrieb; ein
            # Vergleichstest mit v2.2.19 (vor Einfuehrung dieses Subscribes
            # in v2.2.20) bestaetigte zusaetzlich, dass die Drucker-Firmware
            # selbst in Ordnung ist. Das "report"-Topic-Abo und die
            # "pushall"-Anfrage (fuer den Status) bleiben unveraendert
            # bestehen. Fuer A1-Drucker bleibt dadurch lediglich die
            # Mitprotokollierung fremder project_file-Kommandos (siehe
            # _log_foreign_project_file_command(), nur fuer die AMS-HT-
            # Mapping-Analyse relevant) ungenutzt - alle anderen Funktionen
            # Sind unberuehrt. Siehe docs/historie.md v2.5.4/v2.5.5.
            if self.cfg.get("bambu_family", "x1") not in BAMBU_OPEN_FRAME_FAMILIES:
                self._request_topic = f"device/{self.cfg['serial']}/request"
                client.subscribe(self._request_topic)
                print(f"[MK6-MQTT] ({label}): Topic '{self._request_topic}' abonniert.")
            else:
                print(
                    f"[MK6-MQTT] ({label}): Abo des 'request'-Topics uebersprungen "
                    f"(bambu_family=a1, behebt sofortigen Verbindungsabbruch - "
                    f"siehe docs/historie.md v2.5.4/v2.5.5)."
                )
            self._request_pushall(client)
            print(f"[MK6-MQTT] ({label}): 'pushall'-Anfrage gesendet.")
        else:
            self.status["connected"] = False

    def _request_pushall(self, client):
        req_topic = f"device/{self.cfg['serial']}/request"
        payload = {"pushing": {"sequence_id": "0", "command": "pushall", "version": 1, "push_target": 1}}
        try:
            client.publish(req_topic, json.dumps(payload))
            self._last_pushall = time.time()
        except Exception:
            pass

    def _on_disconnect(self, client, userdata, rc):
        # Siehe Kommentar in _on_connect() - dieselbe bisher
        # fehlende Konsolen-Ausgabe, hier fuer den Fall einer (zunaechst
        # erfolgreichen) Verbindung, die anschliessend wieder abbricht
        # (rc != 0 = unerwarteter Abbruch, rc == 0 = regulaeres disconnect()).
        if rc != 0:
            # Standzeit seit erfolgreichem Connect mitloggen (siehe
            # Kommentar in _on_connect()), damit sich ein sofortiger Abbruch
            # (z. B. ausgeloest durch Subscribe/Publish) von einem erst nach
            # Ablauf des Keepalive-Intervalls auftretenden Abbruch
            # unterscheiden laesst.
            connected_at = getattr(self, "_connected_at", None)
            standzeit = f"{time.time() - connected_at:.1f}s" if connected_at else "unbekannt"
            print(
                f"[MK6-MQTT] ({self.cfg.get('name', '?')} / {self.cfg.get('ip', '?')}): "
                f"Verbindung unerwartet getrennt (rc={rc}), Standzeit seit Connect: {standzeit}."
            )
        self.status["connected"] = False

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8", errors="ignore"))
        except Exception:
            return
        # Nachrichten auf dem (seit v2.2.20 zusaetzlich
        # abonnierten) "request"-Topic sind Befehle (von diesem
        # Dashboard selbst ODER von einem anderen Client wie Bambu
        # Studio), KEINE Status-Reports - duerfen also nicht an
        # _apply_print_report() gehen (andere Feldbedeutungen,
        # wuerde den Status verfaelschen). Stattdessen rein diagnostisch
        # behandelt, siehe _log_foreign_project_file_command().
        if msg.topic == getattr(self, "_request_topic", None):
            self._log_foreign_project_file_command(payload)
            return
        p = payload.get("print")
        if p:
            self._apply_print_report(p)
        if time.time() - self._last_pushall > self.PUSHALL_INTERVAL_SEC:
            self._request_pushall(client)

    def _log_foreign_project_file_command(self, payload: dict):
        """v2.2.20, rein diagnostisch: protokolliert JEDES
        project_file-Druckstart-Kommando, das auf dem lokalen MQTT-
        Broker dieses Druckers beobachtet wird - ob von diesem
        Dashboard selbst (send_print()) oder von einem ANDEREN im
        selben Netz verbundenen Client (z. B. Bambu Studio, Bambu Handy
        App) gesendet. Hintergrund (siehe docs/historie.md, v2.2.20):
        unklar ist, welchen "ams_mapping"/"ams_mapping2"-Wert Bambu
        Studio fuer Faecher einer AMS HT verwendet - ohne Wireshark/
        Mitmproxy-Zugriff (beim Nutzer nicht moeglich) ist das Mitlesen
        auf dem lokalen Broker der einzige Weg, echte Beweisdaten statt
        einer Vermutung zu bekommen, da ein MQTT-Broker jedem
        abonnierten Client alle Nachrichten eines Topics zustellt,
        unabhaengig vom urspruenglichen Absender.

        Filtert bewusst auf command=="project_file" (blendet den sehr
        viel haeufigeren "pushall"-Verkehr aus). Das geloggte Kommando
        ENTHAELT KEINE Zugangsdaten (der Access Code wird nur beim TLS-
        Handshake verwendet, taucht in diesem Kommando nicht auf) und
        kann daher gefahrlos aus der Server-Konsole kopiert und geteilt
        werden."""
        p = payload.get("print")
        if not isinstance(p, dict) or p.get("command") != "project_file":
            return
        print(
            f"[MK6-DIAG] project_file-Kommando auf dem lokalen Broker von "
            f"'{self.cfg.get('name', self.id)}' beobachtet (von diesem "
            f"Dashboard ODER einem anderen Client wie Bambu Studio "
            f"gesendet). Vollstaendiges Kommando (keine Zugangsdaten "
            f"enthalten):\n"
            f"{json.dumps(payload, indent=2, ensure_ascii=False)}"
        )
