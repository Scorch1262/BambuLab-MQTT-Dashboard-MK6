"""DashboardApp, Teil: farmbot."""

from datetime import datetime
import uuid

from drucker_dashboard.config import save_config
from drucker_dashboard.constants import FARMBOT_MANUFACTURERS, PRINTER_BUSY_STATES
from drucker_dashboard.printers.bambu.ftps import BAMBU_FAMILY_TO_FTPS_PROFILE


class DashboardAppFarmbotMixin:
    def get_farmbots(self):
        return sorted(self.cfg.get("farmbots", []), key=lambda f: f.get("order", 0))

    def get_farmbot_cfg(self, farmbot_id):
        return next((f for f in self.cfg.get("farmbots", []) if f.get("id") == farmbot_id), None)

    def _apply_farmbot_fields(self, entry: dict, data: dict):
        """Gemeinsame Validierung/Uebernahme fuer add_farmbot()/
        update_farmbot() - mutiert `entry` nur, wenn ALLE Felder gueltig
        sind, und gibt sonst (False, Fehlermeldung) zurueck, OHNE `entry`
        schon teilweise zu veraendern."""
        manufacturer = (data.get("manufacturer") or "bambu").strip().lower()
        if manufacturer not in FARMBOT_MANUFACTURERS:
            return False, "Hersteller muss 'Bambu Lab' oder 'Ultimaker' sein."
        work_start = (data.get("work_start") or "08:00").strip()
        work_end = (data.get("work_end") or "18:00").strip()
        ok, err = self._validate_farmbot_work_window(work_start, work_end)
        if not ok:
            return False, err
        try:
            max_days = int(data.get("max_queue_days", 3))
            if max_days < 1:
                raise ValueError
        except Exception:
            return False, "Maximale Wartezeit in der Warteschlange muss eine positive ganze Zahl (Tage) sein."
        bambu_family = None
        if manufacturer == "bambu":
            bambu_family = (data.get("bambu_family") or "x1").strip().lower()
            if bambu_family not in BAMBU_FAMILY_TO_FTPS_PROFILE:
                bambu_family = "x1"

        entry["name_suffix"] = (data.get("name_suffix") or "").strip()
        entry["enabled"] = bool(data.get("enabled", True))
        entry["manufacturer"] = manufacturer
        entry["work_start"] = work_start
        entry["work_end"] = work_end
        entry["max_queue_days"] = max_days
        if manufacturer == "bambu":
            entry["bambu_family"] = bambu_family
        else:
            entry.pop("bambu_family", None)
        return True, None

    def add_farmbot(self, data: dict):
        entry = {"id": uuid.uuid4().hex[:10], "order": len(self.cfg.get("farmbots", []))}
        ok, err = self._apply_farmbot_fields(entry, data)
        if not ok:
            return False, err, None
        self.cfg.setdefault("farmbots", []).append(entry)
        save_config(self.cfg)
        self.farmbot_queue.ensure_dir(entry["id"])
        return True, None, entry

    def update_farmbot(self, farmbot_id, data: dict):
        entry = self.get_farmbot_cfg(farmbot_id)
        if not entry:
            return False, "FarmBot nicht gefunden.", None
        candidate = dict(entry)
        ok, err = self._apply_farmbot_fields(candidate, data)
        if not ok:
            return False, err, None
        entry.clear()
        entry.update(candidate)
        save_config(self.cfg)
        return True, None, entry

    def delete_farmbot(self, farmbot_id):
        before = len(self.cfg.get("farmbots", []))
        self.cfg["farmbots"] = [f for f in self.cfg.get("farmbots", []) if f.get("id") != farmbot_id]
        changed = len(self.cfg["farmbots"]) != before
        if changed:
            save_config(self.cfg)
            # Warteschlangen-Dateien dieses FarmBot bewusst NICHT geloescht
            # (analog zu Druckern: auch deren print_queue/print_history-
            # Ordner bleiben beim Entfernen unangetastet) - vermeidet
            # versehentlichen Datenverlust bei einem Tippfehler/Testlauf.
            self._farmbot_bed_confirm_pending = {pid: v for pid, v in self._farmbot_bed_confirm_pending.items()}
        return changed

    @staticmethod
    def _farmbot_display_name(fb: dict) -> str:
        suffix = (fb.get("name_suffix") or "").strip()
        return f"FarmBot {suffix}" if suffix else "FarmBot"

    def _work_window_budget_minutes(self, fb: dict) -> int:
        """Minuten bis zum Ende des Arbeitstag-Fensters - AUSSERHALB des
        Fensters (vor Beginn oder nach Ende) wird vereinfachend die volle
        Fensterlaenge angenommen (siehe docs/historie.md kein echter
        Mehrtage-Terminplaner, nur eine Orientierungsgroesse fuer die
        Anzeige "passt heute noch X mal" und fuer die Sortierung - die
        Sortierung selbst (kuerzeste Druckzeit zuerst) ist unabhaengig
        von der konkreten Budget-Zahl immer optimal fuer "moeglichst viele
        Auftraege heute noch STARTEN", siehe _reorder_farmbot_queue()/
        _farmbot_status_extra() - der Arbeitstag begrenzt nur das
        Starten neuer Auftraege, nicht deren Fertigstellung; ein bereits
        gestarteter Druck darf unbeaufsichtigt ueber das Fensterende hinaus
        weiterlaufen)."""
        try:
            sh, sm = map(int, fb["work_start"].split(":"))
            eh, em = map(int, fb["work_end"].split(":"))
        except Exception:
            return 0
        now = datetime.now()
        start_dt = now.replace(hour=sh, minute=sm, second=0, microsecond=0)
        end_dt = now.replace(hour=eh, minute=em, second=0, microsecond=0)
        if end_dt <= start_dt:
            return 0
        if start_dt <= now <= end_dt:
            return max(0, int((end_dt - now).total_seconds() // 60))
        return int((end_dt - start_dt).total_seconds() // 60)

    def _farmbot_status_extra(self, fb: dict) -> dict:
        """v2.6.1 - BUGFIX/Klarstellung auf ausdruecklichen Nutzerwunsch:
        "Der Arbeitstag soll auch nur für den Start des letzten Druckes
        relevant sein, da der Drucker auch außerhalb des Arbeitstages ohne
        menschlichen Bediener weiterarbeiten kann aber halt keine neuen
        Drucke starten kann." Der Arbeitstag begrenzt also NUR, wie viele
        Auftraege heute noch GESTARTET werden koennen - nicht, wie viele
        davon noch VOR Feierabend FERTIG werden. Ein Auftrag zaehlt daher
        schon als "passt noch rein", wenn vor seinem Start noch Restzeit
        im Fenster uebrig ist (`remaining > 0`); seine eigene Druckdauer
        darf diese Restzeit ueberschreiten (der Drucker laeuft dann
        unbeaufsichtigt ueber Feierabend hinaus weiter) - danach ist die
        Restzeit fuer den naechsten Auftrag dann aber verbraucht, da der
        Drucker erst nach Feierabend wieder frei wird. Vorherige Version
        brach bereits ab, wenn die Druckdauer DIESES Auftrags allein schon
        die Restzeit ueberschritt - das zaehlte faelschlich auch den
        letzten, gerade noch rechtzeitig gestarteten Auftrag nicht mit."""
        entries = self.farmbot_queue.list_entries(fb["id"])
        remaining = self._work_window_budget_minutes(fb) * 60
        fits = 0
        for e in entries:
            if remaining <= 0:
                break
            dur = e.get("duration_sec")
            if dur is None:
                break  # ab hier unbekannte Dauer - Abschaetzung endet hier bewusst (siehe Kommentar unten)
            fits += 1
            remaining -= dur
        return {
            "display_name": self._farmbot_display_name(fb),
            "queue_count": len(entries),
            "fits_in_workday": fits,
        }

    def get_farmbots_status(self):
        return [dict(fb, **self._farmbot_status_extra(fb)) for fb in self.get_farmbots()]

    def get_farmbot_jobs(self, farmbot_id):
        return self.farmbot_queue.list_entries(farmbot_id)

    def get_farmbot_job_thumbnail_path(self, farmbot_id, job_id):
        return self.farmbot_queue.get_thumbnail_path(farmbot_id, job_id)

    def _reorder_farmbot_queue(self, farmbot_id):
        """Wird nach JEDEM Hinzufuegen eines neuen Auftrags automatisch
        aufgerufen (siehe add_farmbot_job(), auf ausdruecklichen
        Nutzerwunsch). Zwei Kriterien, in dieser Prioritaet:
          1. Auftraege, die die eingestellte maximale Wartezeit
             ("max_queue_days") bereits erreicht/ueberschritten haben,
             werden ganz nach vorne gestellt (laengste Wartezeit zuerst) -
             sie muessen unabhaengig von ihrer Druckdauer vorrangig
             abgearbeitet werden.
          2. Alle uebrigen Auftraege: aufsteigend nach geschaetzter
             Druckdauer ("duration_sec") sortiert - das ist die klassische
             "Shortest Job First"-Heuristik, die (unabhaengig vom exakten
             Restzeit-Budget) nachweislich die ANZAHL der innerhalb eines
             Zeitbudgets noch STARTBAREN Auftraege maximiert (der
             Arbeitstag begrenzt nur das Starten, nicht die Fertigstellung
             - ein gestarteter Druck darf unbeaufsichtigt ueber Feierabend
             hinaus weiterlaufen, siehe _farmbot_status_extra()).
             Auftraege OHNE bekannte Dauer (Datei ohne auslesbare
             Zeitschaetzung, siehe _extract_print_duration_seconds())
             werden bewusst ans Ende gestellt, statt eine Dauer zu raten -
             auf ausdruecklichen Nutzerwunsch ("nur automatisch, kein
             Eingriff")."""
        fb = self.get_farmbot_cfg(farmbot_id)
        if not fb:
            return
        entries = self.farmbot_queue.list_entries(farmbot_id)
        if len(entries) < 2:
            return
        max_days = fb.get("max_queue_days") or 3
        now = datetime.now()

        def age_days(e):
            try:
                added = datetime.strptime(e["added_at"], "%Y-%m-%d %H:%M:%S")
            except Exception:
                return 0.0
            return (now - added).total_seconds() / 86400.0

        urgent = sorted((e for e in entries if age_days(e) >= max_days), key=age_days, reverse=True)
        rest = sorted(
            (e for e in entries if age_days(e) < max_days),
            key=lambda e: (e.get("duration_sec") is None, e.get("duration_sec") or 0),
        )
        self.farmbot_queue.reorder(farmbot_id, [e["job_id"] for e in urgent + rest])

    def add_farmbot_job(self, farmbot_id, local_path, filename):
        fb = self.get_farmbot_cfg(farmbot_id)
        if not fb:
            return False, "FarmBot nicht gefunden.", None
        entry = self.farmbot_queue.add_entry(farmbot_id, local_path, filename)
        self._cleanup_job_file({"local_path": local_path})
        if not entry:
            return False, "Datei konnte nicht zur Warteschlange hinzugefuegt werden.", None
        self._reorder_farmbot_queue(farmbot_id)
        return True, None, entry

    def delete_farmbot_job(self, farmbot_id, job_id):
        return self.farmbot_queue.delete_entry(farmbot_id, job_id)

    def reorder_farmbot_queue(self, farmbot_id, ordered_job_ids):
        """v2.7.0 - auf ausdruecklichen Nutzerwunsch: die automatisch
        berechnete Reihenfolge (siehe _reorder_farmbot_queue()) soll sich
        haendisch uebersteuern lassen, genau wie bei der Warteschlange
        eines einzelnen Druckers (siehe reorder_print_queue()). Diese
        manuelle Reihenfolge bleibt bestehen, bis der naechste Auftrag
        hinzugefuegt wird - add_farmbot_job() ruft danach weiterhin
        IMMER automatisch _reorder_farmbot_queue() auf, das uebersteuert
        eine manuelle Umsortierung also bewusst wieder (identisches
        Verhalten zu vorher, nur dass es jetzt explizit eine manuelle
        Zwischenstufe gibt)."""
        return self.farmbot_queue.reorder(farmbot_id, ordered_job_ids)

    def _update_bed_confirm_flags(self):
        """Erkennt je Drucker den Uebergang "beschaeftigt" -> "nicht mehr
        beschaeftigt" (unabhaengig vom genauen Status-Wert, siehe
        PRINTER_BUSY_STATES - funktioniert damit druckertyp-uebergreifend
        fuer Bambu UND Ultimaker, ohne druckerspezifische Status-Werte zu
        erraten) und merkt sich das als "Druckraum vermutlich noch belegt
        von einem vorherigen Druck", bis entweder FarmBot per Kamera-
        Bestaetigung ("Druckraum frei") fortfaehrt oder irgendein neuer
        Druck auf diesem Drucker erfolgreich gestartet wurde (dann ist die
        Frage ohnehin hinfaellig). Guenstig genug, um bei jedem
        /api/status-Abruf mitzulaufen - kein eigener Hintergrund-Thread
        noetig, siehe all_status()."""
        for pid, conn in self.connections.items():
            state = str(conn.status.get("gcode_state") or "").upper()
            busy = state in PRINTER_BUSY_STATES
            was_busy = self._printer_was_busy.get(pid, False)
            if was_busy and not busy:
                self._farmbot_bed_confirm_pending[pid] = True
            self._printer_was_busy[pid] = busy

    def _farmbot_matching_printers(self, fb: dict):
        """Alle Drucker im Dashboard, die zur Hersteller-/Familienauswahl
        dieses FarmBot passen UND fuer einen automatisierten Druckstart
        grundsaetzlich nutzbar sind (bei Ultimaker: bereits gekoppelt,
        siehe start_ultimaker_pairing())."""
        out = []
        for p in self.cfg.get("printers", []):
            if p.get("type", "bambu") != fb["manufacturer"]:
                continue
            if fb["manufacturer"] == "bambu" and p.get("bambu_family", "x1") != fb.get("bambu_family", "x1"):
                continue
            if fb["manufacturer"] == "ultimaker" and not (p.get("ultimaker_auth_id") and p.get("ultimaker_auth_key")):
                continue
            out.append(p)
        return out

    def pick_farmbot_job(self, farmbot_id, exclude_printer_ids=None):
        """Ermittelt OHNE Seiteneffekt (keine Datei wird verschoben, kein
        Druck gestartet) den naechsten Auftrag dieses FarmBot sowie einen
        passenden, gerade freien Zieldrucker - fuer den "Naechsten Druck
        starten"-Knopf, VOR der eigentlichen Kamera-Bestaetigung/Zuweisung
        (siehe assign_farmbot_job()). `exclude_printer_ids` wird genutzt,
        wenn der Nutzer im Kamera-Dialog "anderer Drucker" waehlt - dann
        wird derselbe Auftrag erneut, aber ohne die bereits abgelehnten
        Drucker, zugeordnet.

        Lastverteilung: unter den aktuell freien, passenden Druckern wird
        der mit den WENIGSTEN bisher ueber FarmBot gestarteten Auftraegen
        gewaehlt (self._farmbot_print_counts, rein in-memory seit dem
        letzten Programmstart) - bei Gleichstand entscheidet die Anzeige-
        Reihenfolge/ID (deterministisch, kein Zufall)."""
        fb = self.get_farmbot_cfg(farmbot_id)
        if not fb:
            return False, "FarmBot nicht gefunden.", None
        if not fb.get("enabled", True):
            return False, "Dieser FarmBot ist deaktiviert.", None
        entries = self.farmbot_queue.list_entries(farmbot_id)
        if not entries:
            return False, "Die Warteschlange ist leer.", None
        next_job = entries[0]

        exclude = set(exclude_printer_ids or [])
        candidates = [
            p
            for p in self._farmbot_matching_printers(fb)
            if p["id"] not in exclude and self.is_ready_for_next_print(p["id"])
        ]
        if not candidates:
            return False, ("Kein freier Drucker der gewaehlten Hersteller-/Familienauswahl verfuegbar."), None
        candidates.sort(key=lambda p: (self._farmbot_print_counts.get(p["id"], 0), p.get("order", 0), p["id"]))
        target = candidates[0]
        needs_confirm = bool(self._farmbot_bed_confirm_pending.get(target["id"], False))
        return (
            True,
            None,
            {
                "job_id": next_job["job_id"],
                "filename": next_job["filename"],
                "printer_id": target["id"],
                "printer_name": target["name"],
                "needs_bed_confirm": needs_confirm,
            },
        )

    def assign_farmbot_job(self, farmbot_id, job_id, printer_id):
        """Fuehrt das Ergebnis von pick_farmbot_job() tatsaechlich aus -
        erst HIER wird die Datei in einen temporaeren Job-Ordner kopiert
        und der eigentliche Druckvorgang angestossen (fruehestens, nachdem
        der Nutzer eine ggf. noetige Kamera-Bestaetigung gegeben hat,
        siehe pick_farmbot_job()).

        WICHTIG (Unabhaengigkeit von der druckereigenen Warteschlange,
        auf ausdruecklichen Nutzerwunsch): dies laeuft NICHT ueber
        enqueue_upload()/self.queue/start_next_queued_print() (das koennte
        mit dort bereits manuell liegenden Auftraegen desselben Druckers
        kollidieren bzw. deren Reihenfolge durcheinanderbringen), sondern
        direkt wie ein frischer manueller Drag&Drop-Upload auf die
        Drucker-Kachel selbst, ueber dieselben Basisfunktionen
        (prepare_print_job() fuer Bambu, send_file_print_now() fuer
        Ultimaker) - der Drucker merkt also keinen Unterschied, ob der
        Auftrag manuell oder ueber FarmBot kam, und eine bereits laufende
        eigene Warteschlange dieses Druckers bleibt unberuehrt.

        Bei Bambu ist dies bewusst NUR der erste (Vorschau-)Schritt, genau
        wie bei einem manuellen Upload: der Rueckgabewert enthaelt die
        AMS-Zuordnungsvorschau; das Frontend oeffnet darauf denselben
        bestehenden AMS-Dialog und bestaetigt ueber den bestehenden
        Endpunkt /api/printers/<id>/print/confirm (start_confirm_print_job())
        - dort erfolgt dann auch die vom Nutzer gewuenschte AMS-Zuordnung
        "direkt beim Start, nach Auswahl des Druckers und Bestaetigung der
        Verfuegbarkeit". Sowohl der Bambu- als auch der Ultimaker-Pfad
        laufen anschliessend asynchron in einem Hintergrund-Thread (Upload
        kann dauern) - der eigentliche Erfolg (und damit das Entfernen aus
        der FarmBot-Warteschlange, die Lastverteilungs-Zaehlung und das
        Zuruecksetzen des "Druckraum frei"-Flags) wird deshalb NICHT hier,
        sondern zentral in _record_history_after_send() behandelt, siehe
        dort ("farmbot_ref") - identisch zum bestehenden Muster fuer
        history_ref/queue_ref."""
        fb = self.get_farmbot_cfg(farmbot_id)
        if not fb:
            return False, "FarmBot nicht gefunden.", None
        target_cfg = self.get_printer_cfg(printer_id)
        if not target_cfg:
            return False, "Ziel-Drucker nicht gefunden.", None
        if target_cfg.get("type", "bambu") != fb["manufacturer"] or (
            fb["manufacturer"] == "bambu" and target_cfg.get("bambu_family", "x1") != fb.get("bambu_family", "x1")
        ):
            return False, "Ziel-Drucker passt nicht zur Hersteller-/Familienauswahl dieses FarmBot.", None
        if not self.is_ready_for_next_print(printer_id):
            return False, "Ziel-Drucker ist inzwischen nicht mehr frei - bitte erneut versuchen.", None

        stored_path, filename = self.farmbot_queue.get_job_file_path(farmbot_id, job_id)
        if not stored_path:
            return False, "Dieser Auftrag ist nicht mehr vorhanden.", None
        try:
            tmp_path = self._copy_to_temp_job_dir(stored_path, filename)
        except Exception as e:
            return False, f"Datei konnte nicht kopiert werden: {e}", None

        farmbot_ref = {"farmbot_id": farmbot_id, "job_id": job_id}
        if target_cfg.get("type") == "ultimaker":
            ok, err, new_job_id = self.send_file_print_now(printer_id, tmp_path, filename, farmbot_ref=farmbot_ref)
            if not ok:
                self._cleanup_job_file({"local_path": tmp_path})
                return False, err, None
            result = {"mode": "ultimaker", "job_id": new_job_id}
        else:
            ok, err, new_job_id, preview = self.prepare_print_job(
                printer_id, tmp_path, filename, farmbot_ref=farmbot_ref
            )
            if not ok:
                self._cleanup_job_file({"local_path": tmp_path})
                return False, err, None
            result = {
                "mode": "bambu",
                "job_id": new_job_id,
                "filename": filename,
                "filaments": preview["filaments"],
                "ams_trays": preview["ams_trays"],
                "multi_nozzle": bool(preview.get("multi_nozzle", False)),
                "total_filaments": preview.get("total_filaments", len(preview["filaments"])),
            }

        return True, None, result
