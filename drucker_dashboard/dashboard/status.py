"""DashboardApp, Teil: status."""

from drucker_dashboard.gcode.targets import GCODE_TYPES


class DashboardAppStatusMixin:
    def all_status(self):
        # Bei jedem Status-Abruf mitlaufen lassen (siehe
        # _update_bed_confirm_flags()) - guenstig genug, kein eigener
        # Hintergrund-Thread noetig, und so garantiert immer aktuell, wenn
        # das FarmBot-Feld im Dashboard als naechstes "Druckraum frei?"
        # abfragen muesste.
        self._update_bed_confirm_flags()
        out = []
        for p in self.cfg["printers"]:
            conn = self.connections.get(p["id"])
            item = {
                "id": p["id"],
                "name": p["name"],
                "ip": p["ip"],
                "type": p.get("type", "bambu"),
                # Raum-Zuordnung und Anzeige-Reihenfolge - siehe
                # assign_printer_group()/reorder_printers() sowie die
                # gruppierte Darstellung in refresh() im <script>-Block.
                "group_id": p.get("group_id"),
                "order": p.get("order", 0),
            }
            item.update(conn.status if conn else {})
            item["extras"] = self._resolve_extras(p)
            power = self.power_status(p)
            if power:
                item["power"] = power
            item["light_supported"] = bool(conn is not None and hasattr(conn, "set_light"))  # v2.36.0
            if p.get("type") == "ultimaker":
                item["ultimaker_paired"] = bool(p.get("ultimaker_auth_id") and p.get("ultimaker_auth_key"))
            # Druckerfamilie (x1/a1/h2/...) fuer Bambu-Lab-Drucker
            # mitliefern, damit das Frontend beim Zuweisen (openAssignModal)
            # nur Drucker derselben Familie als Ziel anbietet.
            if p.get("type", "bambu") == "bambu":
                item["bambu_family"] = p.get("bambu_family", "x1")
            # Anzahl wartender Auftraege, fuer das Badge am
            # Warteschlangen-Symbol der Kachel - wird ueber denselben
            # 2,5-Sekunden-Status-Poll mitgeliefert, kein eigener Endpunkt
            # noetig. Guenstig genug (kleine JSON-Datei einlesen), um bei
            # jedem Status-Abruf frisch berechnet zu werden.
            item["queue_count"] = len(self.queue.list_entries(self._qk(p["id"])))
            if p.get("type") in GCODE_TYPES:
                item["queue_ready"] = bool(item.get("connected")) and self.is_ready_for_next_print(p["id"])
            # Vorschaubild des aktuellen/zuletzt gestarteten
            # Druckauftrags fuer die Anzeige neben dem Fortschrittsbalken.
            # Quelle: der NEUESTE Verlaufseintrag dieses Druckers (Verlauf
            # wird bereits bei jedem erfolgreich ueber das Dashboard
            # gesendeten Auftrag befuellt, siehe PrintHistoryStore/
            # _record_history_after_send() - kein neuer Speicherort noetig,
            # kein zusaetzlicher Aufruf an den Drucker selbst). Ist bewusst
            # NICHT auf "druckt gerade" beschraenkt - bei OctoPrint/
            # Creality/Formlabs (kein Versand ueber das Dashboard moeglich)
            # bleibt der Verlauf ohnehin leer, das Bild erscheint dort also
            # gar nicht erst.
            latest_history = self.history.list_entries(p["id"])
            if latest_history:
                item["current_thumb_job_id"] = latest_history[0]["job_id"]
                item["current_thumb_has_image"] = bool(latest_history[0].get("has_image"))
            else:
                item["current_thumb_job_id"] = None
                item["current_thumb_has_image"] = False
            out.append(item)
        return out

    def send_extra_command(self, printer_id, extra_id, action):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden."
        extra = next((e for e in p.get("extras", []) if e.get("id") == extra_id), None)
        if not extra or extra.get("kind") != "switch":
            return False, "Schalter nicht gefunden."
        topic = extra.get("command_topic")
        payload = extra.get("payload_on") if action == "on" else extra.get("payload_off")
        if not topic or payload is None:
            return False, "Schalter ist in config.json nicht vollstaendig konfiguriert."
        ok = self.extras.send_command(("extra", extra_id), topic, payload, extra)
        return ok, (None if ok else "MQTT-Verbindung fuer Sensoren/Schalter nicht verfuegbar.")
