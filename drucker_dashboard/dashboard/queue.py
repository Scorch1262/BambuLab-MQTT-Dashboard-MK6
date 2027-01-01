"""DashboardApp, Teil: queue."""

from drucker_dashboard.gcode.targets import GCODE_TYPES


class DashboardAppQueueMixin:
    def get_print_queue(self, printer_id):
        return self.queue.list_entries(self._qk(printer_id))

    def delete_print_queue_entry(self, printer_id, job_id):
        return self.queue.delete_entry(self._qk(printer_id), job_id)

    def get_print_queue_thumbnail_path(self, printer_id, job_id):
        return self.queue.get_thumbnail_path(self._qk(printer_id), job_id)

    def reorder_print_queue(self, printer_id, ordered_job_ids):
        return self.queue.reorder(self._qk(printer_id), ordered_job_ids)

    def enqueue_upload(self, printer_id, local_path, filename):
        """Legt eine frisch hochgeladene Datei in die Warteschlange - sei
        es automatisch, weil der Drucker beim Hochladen beschaeftigt war
        (api_print_prepare()/api_ultimaker_print()), oder weil der Nutzer
        bewusst manuell vorab einreiht (api_print_queue_add()). `local_path`
        ist eine EINMALIGE Temp-Datei dieses Uploads (wie sonst auch beim
        direkten Druckstart) - queue.add_entry() kopiert sie in den
        Warteschlangen-Ordner, das Original wird danach hier geloescht
        (identisch zum Muster von _cleanup_job_file())."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        entry = self.queue.add_entry(self._qk(printer_id), local_path, filename)
        self._cleanup_job_file({"local_path": local_path})
        if not entry:
            return False, "Datei konnte nicht in die Warteschlange gelegt werden.", None
        return True, None, entry

    def _validate_assign_target(self, source_cfg, target_cfg):
        """prueft, ob ein Druckauftrag von source_cfg auf
        target_cfg zugewiesen werden darf. Beide Drucker muessen vom
        selben Typ sein; bei Bambu Lab zusaetzlich derselben Druckerfamilie
        angehoeren (z.B. nur A1 untereinander, nur X1 untereinander) - ein
        auf A1 vorbereiteter Druckauftrag (Slicing/AMS-Zuordnung) ist auf
        einem X1 nicht ohne Weiteres gueltig. Gibt (True, None) oder
        (False, Fehlermeldung) zurueck."""
        source_type = source_cfg.get("type", "bambu")
        target_type = target_cfg.get("type", "bambu")
        if source_type != target_type:
            return False, "Ein Druckauftrag kann nur einem Drucker desselben Typs zugewiesen werden."
        if source_type == "bambu":
            source_family = source_cfg.get("bambu_family", "x1")
            target_family = target_cfg.get("bambu_family", "x1")
            if source_family != target_family:
                return False, (
                    "Ein Druckauftrag kann bei Bambu Lab nur einem Drucker derselben "
                    "Druckerfamilie zugewiesen werden (z.B. nur A1 untereinander, "
                    "nur X1 untereinander)."
                )
        if source_type in GCODE_TYPES:
            a, b = self._model_key_of(source_cfg), self._model_key_of(target_cfg)
            if a and b and a != b:
                return False, "Ein Druckauftrag kann nur einem Drucker desselben Modells zugewiesen werden."
        return True, None

    def add_history_entry_to_queue(self, printer_id, job_id, target_printer_id=None):
        """Legt einen VORHANDENEN Verlaufseintrag in eine Warteschlange -
        standardmaessig die EIGENE des Druckers ("In Warteschlange legen"),
        oder per target_printer_id die eines ANDEREN Druckers im Dashboard
        ("Zuweisen"). Der Verlaufseintrag selbst bleibt in jedem Fall
        unangetastet bestehen (stored_path wird nur KOPIERT)."""
        target_printer_id = target_printer_id or printer_id
        target_cfg = self.get_printer_cfg(target_printer_id)
        if not target_cfg:
            return False, "Ziel-Drucker nicht gefunden.", None
        if target_printer_id != printer_id:
            source_cfg = self.get_printer_cfg(printer_id)
            if not source_cfg:
                return False, "Quell-Drucker nicht gefunden.", None
            ok, err = self._validate_assign_target(source_cfg, target_cfg)
            if not ok:
                return False, err, None
        stored_path, filename = self.history.get_job_file_path(printer_id, job_id)
        if not stored_path:
            return False, "Dieser Verlaufseintrag ist nicht mehr vorhanden.", None
        if target_printer_id != printer_id:
            err = self._gcode_file_error(target_cfg, stored_path)
            if err:
                return False, err, None
        entry = self.queue.add_entry(
            self._qk(target_printer_id), stored_path, filename, history_ref={"printer_id": printer_id, "job_id": job_id}
        )
        if not entry:
            return False, "Auftrag konnte nicht in die Warteschlange gelegt werden.", None
        return True, None, entry

    def move_queue_entry(self, printer_id, job_id, target_printer_id):
        """Weist einen Warteschlangen-Eintrag einem ANDEREN Drucker im
        Dashboard zu: kopiert ihn (samt ggf. vorhandenem history_ref) in
        dessen Warteschlange und entfernt ihn danach aus der urspruenglichen
        - er wird also VERSCHOBEN, nicht dupliziert."""
        if self.global_queue_active():
            return (
                False,
                "Bei aktiver globaler Warteschlange ist kein Verschieben zwischen Druckern noetig - jeder freie Drucker nimmt den naechsten Auftrag.",
                None,
            )
        if not target_printer_id or target_printer_id == printer_id:
            return False, "Ziel-Drucker muss sich vom aktuellen Drucker unterscheiden.", None
        target_cfg = self.get_printer_cfg(target_printer_id)
        if not target_cfg:
            return False, "Ziel-Drucker nicht gefunden.", None
        source_cfg = self.get_printer_cfg(printer_id)
        if not source_cfg:
            return False, "Quell-Drucker nicht gefunden.", None
        ok, err = self._validate_assign_target(source_cfg, target_cfg)
        if not ok:
            return False, err, None
        src_entry = self.queue.get_entry(printer_id, job_id)
        stored_path, filename = self.queue.get_job_file_path(printer_id, job_id)
        if not stored_path:
            return False, "Dieser Warteschlangen-Eintrag ist nicht mehr vorhanden.", None
        err = self._gcode_file_error(target_cfg, stored_path)
        if err:
            return False, err, None
        history_ref = (src_entry or {}).get("history_ref")
        new_entry = self.queue.add_entry(target_printer_id, stored_path, filename, history_ref=history_ref)
        if not new_entry:
            return False, "Auftrag konnte nicht dem Ziel-Drucker zugewiesen werden.", None
        self.queue.delete_entry(printer_id, job_id)
        return True, None, new_entry

    def start_next_queued_print(self, printer_id):
        """'Druckraum leer' - startet den AELTESTEN (=naechsten) Auftrag
        der Warteschlange dieses Druckers, ueber denselben Ablauf wie
        reprint_from_history() (AMS-Dialog bei Bambu, sofortiger Druck bei
        Ultimaker). Der Warteschlangen-Eintrag wird erst NACH bestaetigtem
        Erfolg entfernt (siehe _record_history_after_send()), nicht schon
        hier - ein Abbruch im AMS-Dialog oder ein Sendefehler verliert den
        Auftrag also nicht aus der Warteschlange.

        Prueft sicherheitshalber ERNEUT is_ready_for_next_print() -
        verhindert, dass ein versehentlicher zweiter Klick waehrend eines
        noch laufenden Drucks (oder, bei Bambu, waehrend eines
        Uebergangszustands wie "PREPARE"/"SLICING") einen weiteren
        Auftrag ueber dieselbe Verbindung lostreten will (bei
        Bambu Lab strenger als reines "nicht beschaeftigt" - siehe
        is_ready_for_next_print())."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        if not self.is_ready_for_next_print(printer_id):
            if p.get("type", "bambu") == "bambu":
                return (
                    False,
                    (
                        "Dieser Bambu-Lab-Drucker ist noch nicht fertig (Status muss FINISH, "
                        "IDLE oder FAILED sein) - die Warteschlange kann erst fortgesetzt "
                        "werden, wenn der aktuelle Druck abgeschlossen oder abgebrochen "
                        "ist."
                    ),
                    None,
                )
            return (
                False,
                (
                    "Dieser Drucker druckt (oder pausiert) noch - die Warteschlange kann "
                    "erst fortgesetzt werden, wenn der aktuelle Druck abgeschlossen ist."
                ),
                None,
            )
        qk = self._qk(printer_id)  # Eigene oder globale Warteschlange
        entries = self.queue.list_entries(qk)
        if not entries:
            return False, "Die Warteschlange dieses Druckers ist leer.", None
        busy_ids = self._queue_ids_in_flight()  # globale Warteschlange: nichts doppelt vergeben
        entries = [e for e in entries if e["job_id"] not in busy_ids]
        if not entries:
            return False, "Die Auftraege werden gerade schon gesendet.", None
        next_entry = entries[0]
        job_id = next_entry["job_id"]
        stored_path, filename = self.queue.get_job_file_path(qk, job_id)
        if not stored_path:
            self.queue.delete_entry(qk, job_id)
            return False, "Datei zu diesem Warteschlangen-Eintrag fehlt - Eintrag wurde entfernt.", None

        try:
            tmp_path = self._copy_to_temp_job_dir(stored_path, filename)
        except Exception as e:
            return False, f"Datei konnte nicht aus der Warteschlange kopiert werden: {e}", None

        queue_ref = {"printer_id": qk, "job_id": job_id}  # qk: Warteschluessel (Drucker-ID oder global)
        history_ref = next_entry.get("history_ref")

        if p.get("type") in GCODE_TYPES:
            ok, err, new_job_id = self.send_file_print_now(
                printer_id, tmp_path, filename, history_ref=history_ref, queue_ref=queue_ref
            )
            if not ok:
                self._cleanup_job_file({"local_path": tmp_path})
                return False, err, None
            return True, None, {"mode": "ultimaker", "job_id": new_job_id}

        ok, err, new_job_id, preview = self.prepare_print_job(
            printer_id, tmp_path, filename, history_ref=history_ref, queue_ref=queue_ref
        )
        if not ok:
            self._cleanup_job_file({"local_path": tmp_path})
            return False, err, None
        return (
            True,
            None,
            {
                "mode": "bambu",
                "job_id": new_job_id,
                "filename": filename,
                "filaments": preview["filaments"],
                "ams_trays": preview["ams_trays"],
                "multi_nozzle": bool(preview.get("multi_nozzle", False)),
                "total_filaments": preview.get("total_filaments", len(preview["filaments"])),
            },
        )
