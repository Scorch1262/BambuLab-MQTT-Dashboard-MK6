"""DashboardApp, Teil: extras."""

import uuid

from drucker_dashboard.config import save_config
from drucker_dashboard.integrations.extras_mqtt import ExtrasMqttManager
from drucker_dashboard.power import repeat_settings


class DashboardAppExtrasMixin:
    def _resolve_extras(self, printer_cfg):
        out = []
        for ex in printer_cfg.get("extras", []):
            item = dict(ex)
            if ex.get("kind") == "sensor":
                item["value"] = self.extras.get_value(ex.get("topic"))
            out.append(item)
        return out

    # ------------------------------------------------------------------
    # Verwaltung des zweiten MQTT-Brokers ("extras_mqtt") und der
    # daran haengenden Sensoren/Schalter je Drucker ueber die Web-
    # Oberflaeche - vorher nur per manueller config.json-Bearbeitung
    # moeglich (siehe README Abschnitt 2 vor v2.2.15). Ergaenzt bewusst
    # nur die Verwaltung, das Laufzeitverhalten von ExtrasMqttManager
    # (Sensor-Anzeige, Schalter-Befehle) bleibt unveraendert.
    # ------------------------------------------------------------------
    def get_extras_mqtt_settings(self):
        return dict(self.cfg.get("extras_mqtt") or {})

    def update_extras_mqtt_settings(self, data):
        """Speichert die Broker-Einstellungen und baut die Verbindung
        SOFORT mit den neuen Werten neu auf (alte ExtrasMqttManager-
        Instanz wird gestoppt, eine neue erstellt/gestartet) - vorher war
        dafuer ein kompletter Neustart des Dashboards/der exe noetig, was
        vermutlich mit ein Grund war, warum eine Aenderung an config.json
        von Hand "nicht funktioniert hat" (siehe Chat-Verlauf): ohne
        Neustart blieben alte, ggf. falsche Einstellungen bis zum
        naechsten Programmstart aktiv."""
        enabled = bool(data.get("enabled"))
        host = (data.get("host") or "").strip()
        try:
            port = int(data.get("port") or 1883)
        except (TypeError, ValueError):
            return False, "Ungueltiger Port.", None
        if enabled and not host:
            return False, "Broker-Adresse ist bei aktiviertem Broker ein Pflichtfeld.", None
        username = (data.get("username") or "").strip()
        # Passwort bleibt unveraendert, wenn das Feld im Formular leer
        # gelassen wurde (z. B. weil der Nutzer nur den Host aendern
        # wollte) - ein "password": "" im Request loescht es dagegen
        # bewusst (leerer String ist ein gueltiger, expliziter Wert).
        if "password" in data and data.get("password") is not None:
            password = data.get("password")
        else:
            password = (self.cfg.get("extras_mqtt") or {}).get("password", "")
        tls = bool(data.get("tls"))

        self.cfg["extras_mqtt"] = {
            "enabled": enabled,
            "host": host,
            "port": port,
            "username": username,
            "password": password,
            "tls": tls,
        }
        save_config(self.cfg)

        old_extras = self.extras
        self.extras = ExtrasMqttManager(self.cfg)
        self.extras.start()
        try:
            old_extras.stop()
        except Exception:
            pass
        return True, None, self.get_extras_mqtt_settings()

    def get_discovered_mqtt_topics(self):
        return self.extras.list_topics()

    def _get_extras_list(self, printer_id):
        """Liefert (printer_cfg, extras_liste) oder (None, None), wenn der
        Drucker nicht existiert. Die Liste ist eine Referenz auf
        printer_cfg["extras"] - Aenderungen daran wirken sich direkt auf
        self.cfg aus, muessen aber trotzdem explizit mit save_config()
        persistiert werden (wie ueberall sonst in dieser Klasse)."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return None, None
        return p, p.setdefault("extras", [])

    @staticmethod
    def _validate_extra_fields(data, existing_kind=None):
        """Prueft/normalisiert die Felder eines Sensor-/Schalter-Eintrags.
        `existing_kind` wird beim Bearbeiten uebergeben - die Art
        (Sensor/Schalter) laesst sich nachtraeglich bewusst NICHT mehr
        aendern (ein Schalter hat strukturell andere Pflichtfelder als
        ein Sensor), nur ihre Werte. Gibt (None, error) oder
        (entry_dict_ohne_id, None) zurueck."""
        kind = existing_kind or (data.get("kind") or "").strip().lower()
        if kind not in ("sensor", "switch"):
            return None, "'kind' muss 'sensor' oder 'switch' sein."
        label = (data.get("label") or "").strip()
        if not label:
            return None, "Bezeichnung ist ein Pflichtfeld."
        entry = {"label": label, "kind": kind}
        if kind == "sensor":
            topic = (data.get("topic") or "").strip()
            if not topic:
                return None, "MQTT-Topic ist bei einem Sensor ein Pflichtfeld."
            entry["topic"] = topic
            unit = (data.get("unit") or "").strip()
            if unit:
                entry["unit"] = unit
            # Legt fest, WO der Sensor auf der Drucker-Karte
            # erscheint - "generic" (Standard) im bisherigen "Sensoren &
            # Schalter"-Bereich unten, "temperature"/"humidity" dagegen
            # direkt in der Temperaturen-Zeile, GENAUSO wie die vom
            # Drucker selbst gelieferten Werte (Duese/Bett/Kammer bzw.
            # AMS-Feuchte) - inklusive derselben Sparkline-Infrastruktur
            # (siehe extraChip() im Frontend). Ein unbekannter/leerer Wert
            # faellt defensiv auf "generic" zurueck statt einen Fehler zu
            # werfen - so bleiben auch vor v2.2.16 angelegte Eintraege
            # (ohne dieses Feld) unveraendert im gewohnten Bereich.
            display = (data.get("display") or "generic").strip().lower()
            if display not in ("generic", "temperature", "humidity"):
                display = "generic"
            entry["display"] = display
        else:
            command_topic = (data.get("command_topic") or "").strip()
            payload_on = data.get("payload_on")
            payload_off = data.get("payload_off")
            if not command_topic:
                return None, "Befehls-Topic ist bei einem Schalter ein Pflichtfeld."
            if payload_on is None or payload_on == "" or payload_off is None or payload_off == "":
                return None, "Payload fuer 'Ein' und 'Aus' sind bei einem Schalter Pflichtfelder."
            entry["command_topic"] = command_topic
            entry["payload_on"] = payload_on
            entry["payload_off"] = payload_off
            entry.update(repeat_settings(data))
        return entry, None

    def add_extra(self, printer_id, data):
        p, extras = self._get_extras_list(printer_id)
        if p is None:
            return False, "Drucker nicht gefunden.", None
        entry, err = self._validate_extra_fields(data)
        if err:
            return False, err, None
        entry["id"] = uuid.uuid4().hex[:10]
        extras.append(entry)
        save_config(self.cfg)
        return True, None, entry

    def update_extra(self, printer_id, extra_id, data):
        p, extras = self._get_extras_list(printer_id)
        if p is None:
            return False, "Drucker nicht gefunden.", None
        existing = next((e for e in extras if e.get("id") == extra_id), None)
        if not existing:
            return False, "Eintrag nicht gefunden.", None
        entry, err = self._validate_extra_fields(data, existing_kind=existing.get("kind"))
        if err:
            return False, err, None
        entry["id"] = extra_id
        extras[extras.index(existing)] = entry
        save_config(self.cfg)
        return True, None, entry

    def delete_extra(self, printer_id, extra_id):
        p, extras = self._get_extras_list(printer_id)
        if p is None:
            return False
        before = len(extras)
        p["extras"] = [e for e in extras if e.get("id") != extra_id]
        save_config(self.cfg)
        return len(p["extras"]) != before

    # ------------------------------------------------------------------
    # Eigenstaendige (vom Drucker UNABHAENGIGE) MQTT-Sensoren und
    # -Schalter - z. B. ein Raumthermometer, das an keinem bestimmten
    # Drucker haengt. Vorher musste JEDER Sensor/Schalter zwingend einem
    # bestehenden Drucker zugeordnet werden (siehe _get_extras_list()
    # oben), wodurch sich ohne mindestens einen angelegten Drucker gar
    # keine Sensoren/Schalter anlegen liessen - das Hinzufuegen-Formular
    # im Frontend brach in diesem Fall wortlos ab (siehe submitMqttExtra()
    # im <script>-Block). Diese Liste ist bewusst parallel zu, NICHT
    # innerhalb von, "extras" je Drucker aufgebaut, um die bestehende
    # Druckerzuordnung unveraendert zu lassen (additiv). Validierung
    # (Pflichtfelder je nach "kind") nutzt dieselbe _validate_extra_fields()
    # wie die druckergebundenen Extras. Analog zu Druckern/Kameras seit
    # v2.3.0/v2.4.0 koennen auch eigenstaendige Sensoren/Schalter einem
    # Raum zugewiesen werden (siehe assign_standalone_extra_group()),
    # damit sie sich im Bedien-Modus sinnvoll einsortieren lassen.
    # ------------------------------------------------------------------
    def get_standalone_extras(self):
        out = []
        for ex in sorted(self.cfg.get("standalone_extras", []), key=lambda e: e.get("order", 0)):
            item = dict(ex)
            if ex.get("kind") == "sensor":
                item["value"] = self.extras.get_value(ex.get("topic"))
            out.append(item)
        return out

    def add_standalone_extra(self, data):
        entry, err = self._validate_extra_fields(data)
        if err:
            return False, err, None
        entry["id"] = uuid.uuid4().hex[:10]
        entry["group_id"] = None
        entry["order"] = len(self.cfg.get("standalone_extras", []))
        self.cfg.setdefault("standalone_extras", []).append(entry)
        save_config(self.cfg)
        return True, None, entry

    def update_standalone_extra(self, extra_id, data):
        extras = self.cfg.get("standalone_extras", [])
        existing = next((e for e in extras if e.get("id") == extra_id), None)
        if not existing:
            return False, "Eintrag nicht gefunden.", None
        entry, err = self._validate_extra_fields(data, existing_kind=existing.get("kind"))
        if err:
            return False, err, None
        entry["id"] = extra_id
        entry["group_id"] = existing.get("group_id")
        entry["order"] = existing.get("order", 0)
        extras[extras.index(existing)] = entry
        save_config(self.cfg)
        return True, None, entry

    def delete_standalone_extra(self, extra_id):
        extras = self.cfg.get("standalone_extras", [])
        before = len(extras)
        self.cfg["standalone_extras"] = [e for e in extras if e.get("id") != extra_id]
        save_config(self.cfg)
        return len(self.cfg["standalone_extras"]) != before

    def assign_standalone_extra_group(self, extra_id, group_id):
        extra = next((e for e in self.cfg.get("standalone_extras", []) if e.get("id") == extra_id), None)
        if not extra:
            return False
        if group_id is not None and not any(g["id"] == group_id for g in self.cfg.get("groups", [])):
            return False
        extra["group_id"] = group_id
        save_config(self.cfg)
        return True

    def send_standalone_extra_command(self, extra_id, action):
        extra = next((e for e in self.cfg.get("standalone_extras", []) if e.get("id") == extra_id), None)
        if not extra or extra.get("kind") != "switch":
            return False, "Schalter nicht gefunden."
        topic = extra.get("command_topic")
        payload = extra.get("payload_on") if action == "on" else extra.get("payload_off")
        if not topic or payload is None:
            return False, "Schalter ist in config.json nicht vollstaendig konfiguriert."
        ok = self.extras.send_command(("extra", extra_id), topic, payload, extra)
        return ok, (None if ok else "MQTT-Verbindung fuer Sensoren/Schalter nicht verfuegbar.")

    # ------------------------------------------------------------------
    # FarmBot - eigenstaendige, vom Drucker UNABHAENGIGE Warte-
    # schlange je FarmBot-Instanz, die automatisch einem freien Drucker
    # einer gewaehlten Hersteller-/Familien-Kombination zugewiesen wird.
    # Auf ausdruecklichen Nutzerwunsch, siehe docs/historie.md v2.6.0 fuer die
    # vollstaendige Beschreibung (Entstehung, Entscheidungen, bewusste
    # Vereinfachungen). Kurzueberblick:
    #   - Mehrere unabhaengige FarmBot-Instanzen moeglich (eigener Name-
    #     Zusatz, eigene Warteschlange, eigene Einstellungen) - siehe
    #     add_farmbot()/update_farmbot()/delete_farmbot().
    #   - Dateien werden per Drag&Drop in die FarmBot-eigene Warteschlange
    #     gelegt (self.farmbot_queue, siehe add_farmbot_job()); die
    #     Reihenfolge wird danach IMMER automatisch neu berechnet, siehe
    #     _reorder_farmbot_queue().
    #   - "Naechsten Druck starten" laeuft zweistufig: pick_farmbot_job()
    #     ermittelt (OHNE Seiteneffekt) den naechsten Auftrag + einen
    #     freien Zieldrucker (inkl. Lastverteilung) und meldet, ob eine
    #     Kamera-Bestaetigung ("Druckraum frei"/"anderer Drucker") noetig
    #     ist; erst assign_farmbot_job() verschiebt die Datei tatsaechlich
    #     und startet den Druck (AMS-Dialog bei Bambu, sofortiger Start
    #     bei Ultimaker - identischer Ablauf wie ein manueller Drag&Drop-
    #     Upload auf die Drucker-Kachel selbst).
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_farmbot_work_window(work_start: str, work_end: str):
        try:
            sh, sm = map(int, work_start.split(":"))
            eh, em = map(int, work_end.split(":"))
            if not (0 <= sh <= 23 and 0 <= sm <= 59 and 0 <= eh <= 23 and 0 <= em <= 59):
                raise ValueError
        except Exception:
            return False, "Arbeitstag-Fenster muss im Format HH:MM angegeben werden."
        if (eh, em) <= (sh, sm):
            return False, (
                "Arbeitstag-Ende muss nach dem Arbeitstag-Beginn liegen (ueber Mitternacht "
                "hinausgehende Arbeitstage werden aktuell nicht unterstuetzt)."
            )
        return True, None
