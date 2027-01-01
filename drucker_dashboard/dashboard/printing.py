"""DashboardApp, Teil: printing."""

import os
import shutil
import tempfile
import threading
import time
import uuid

from drucker_dashboard.config import save_config
from drucker_dashboard.constants import (
    BAMBU_READY_FOR_NEXT_STATES,
    CREALITY_TYPES,
    LAN_TYPES,
    PRINTER_BUSY_STATES,
    PRUSA_TYPES,
)
from drucker_dashboard.gcode.targets import GCODE_TYPES


class DashboardAppPrintingMixin:
    def send_print_job(self, printer_id, local_path, remote_name):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        if p.get("type", "bambu") != "bambu":
            return False, "Druckauftrag per Drag & Drop wird aktuell nur fuer Bambu Lab Drucker unterstuetzt.", None
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine Verbindung zu diesem Drucker.", None
        try:
            ams_summary = conn.send_print(local_path, remote_name, None)
            return True, None, ams_summary
        except Exception as e:
            return False, str(e), None

    # ------------------------------------------------------------------
    # Zweistufiger Ablauf fuer die AMS-Zuordnungspruefung im Browser
    # (wie in Bambu Studio): erst "prepare" (Datei parsen, Vorschlag
    # anzeigen), dann "confirm" (mit ggf. vom Nutzer korrigierter
    # Zuordnung tatsaechlich hochladen + drucken), oder "cancel".
    # ------------------------------------------------------------------
    def _purge_stale_print_jobs(self):
        cutoff = time.time() - self.PRINT_JOB_MAX_AGE_SEC
        stale = [jid for jid, j in self._print_jobs.items() if j["created"] < cutoff]
        for jid in stale:
            job = self._print_jobs.pop(jid, None)
            if job:
                self._cleanup_job_file(job)
            with self._print_progress_lock:
                self._print_progress.pop(jid, None)

    def prepare_print_job(
        self, printer_id, local_path, remote_name, history_ref=None, queue_ref=None, farmbot_ref=None
    ):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None, None
        if p.get("type", "bambu") != "bambu":
            return (
                False,
                "Druckauftrag per Drag & Drop wird aktuell nur fuer Bambu Lab Drucker unterstuetzt.",
                None,
                None,
            )
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine Verbindung zu diesem Drucker.", None, None

        preview = conn.preview_print(local_path)

        with self._print_jobs_lock:
            self._purge_stale_print_jobs()
            job_id = uuid.uuid4().hex
            self._print_jobs[job_id] = {
                "local_path": local_path,
                "remote_name": remote_name,
                "printer_id": printer_id,
                "created": time.time(),
                # Siehe _record_history_after_send() - history_ref
                # verhindert einen doppelten Verlaufseintrag bei Reprint/
                # Warteschlange, queue_ref entfernt den urspruenglichen
                # Warteschlangen-Eintrag erst NACH bestaetigtem Erfolg.
                "history_ref": history_ref,
                "queue_ref": queue_ref,
                # Siehe _record_history_after_send() - raeumt den
                # FarmBot-Warteschlangen-Eintrag ebenfalls erst NACH
                # bestaetigtem Erfolg auf (AMS-Zuordnung erfolgt bei Bambu
                # erst NACH diesem Aufruf, ueber den normalen Bestaetigungs-
                # Dialog/-Endpunkt - siehe assign_farmbot_job()).
                "farmbot_ref": farmbot_ref,
            }
        return True, None, job_id, preview

    def _set_progress(self, job_id, **kwargs):
        with self._print_progress_lock:
            p = self._print_progress.setdefault(
                job_id,
                {
                    "phase": "idle",
                    "sent": 0,
                    "total": 0,
                    "percent": 0,
                    "error": None,
                    "ams": None,
                },
            )
            p.update(kwargs)

    def get_print_progress(self, job_id):
        with self._print_progress_lock:
            p = self._print_progress.get(job_id)
            return dict(p) if p else None

    def start_confirm_print_job(
        self,
        job_id,
        mapping,
        timelapse=False,
        bed_leveling=True,
        flow_cali=True,
        used_indices=None,
        nozzle_offset_cali=True,
    ):
        """Startet FTPS-Upload + Druckstart in einem Hintergrund-Thread
        und kehrt SOFORT zurueck - der Fortschritt wird ueber
        get_print_progress(job_id) abgefragt (Polling vom Browser).
        Bei einem Fehler bleiben Job und Temp-Datei bewusst erhalten
        (kein Cleanup), damit der Nutzer erneut "Drucken starten"
        klicken kann, ohne die Datei nochmal hochladen und die
        AMS-Zuordnung neu waehlen zu muessen. Nur bei Erfolg oder durch
        cancel_print_job()/die 20-Minuten-Aufraeumroutine wird die
        Temp-Datei geloescht. timelapse: vom Nutzer im
        Browser gewaehlter Wert fuer die Zeitraffer-Aufnahme dieses
        Drucks, wird unveraendert an conn.send_print() durchgereicht.
        bed_leveling (seit v2.12.0, Standard True): analog dazu fuer die
        automatische Bettnivelierung dieses Drucks. flow_cali (seit
        v2.13.0, Standard True): analog dazu fuer die Fluss-
        Kalibrierung dieses Drucks."""
        with self._print_jobs_lock:
            job = self._print_jobs.get(job_id)
        if not job:
            return False, "Druckauftrag nicht gefunden oder abgelaufen - bitte Datei erneut hochladen."
        conn = self.connections.get(job["printer_id"])
        if not conn:
            return False, "Keine Verbindung mehr zu diesem Drucker."

        try:
            total_size = os.path.getsize(job["local_path"])
        except OSError:
            with self._print_jobs_lock:
                self._print_jobs.pop(job_id, None)
            return False, "Zwischengespeicherte Datei nicht mehr vorhanden - bitte erneut hochladen."

        self._set_progress(job_id, phase="uploading", sent=0, total=total_size, percent=0, error=None, ams=None)

        def worker():
            def on_progress(sent, total):
                percent = int(sent * 100 / total) if total else 0
                self._set_progress(job_id, phase="uploading", sent=sent, total=total, percent=percent)

            try:
                ams_summary = conn.send_print(
                    job["local_path"],
                    job["remote_name"],
                    mapping,
                    on_progress=on_progress,
                    timelapse=timelapse,
                    bed_leveling=bed_leveling,
                    flow_cali=flow_cali,
                    used_indices=used_indices,
                    nozzle_offset_cali=nozzle_offset_cali,
                )
                self._set_progress(
                    job_id, phase="done", sent=total_size, total=total_size, percent=100, ams=ams_summary
                )
                # MK6: erfolgreich gesendeten Auftrag in den Verlauf des
                # Druckers uebernehmen (bzw. bei Reprint/Warteschlange nur
                # den bestehenden Eintrag aktualisieren - siehe
                # _record_history_after_send()), BEVOR die temporaere Datei
                # unten per _cleanup_job_file() geloescht wird.
                self._record_history_after_send(job)
                with self._print_jobs_lock:
                    self._print_jobs.pop(job_id, None)
                self._cleanup_job_file(job)
            except Exception as e:
                self._set_progress(job_id, phase="error", error=str(e))

        threading.Thread(target=worker, daemon=True).start()
        return True, None

    def cancel_print_job(self, job_id):
        with self._print_jobs_lock:
            job = self._print_jobs.pop(job_id, None)
        if job:
            self._cleanup_job_file(job)
        with self._print_progress_lock:
            self._print_progress.pop(job_id, None)
        return True

    @staticmethod
    def _cleanup_job_file(job):
        try:
            os.remove(job["local_path"])
            os.rmdir(os.path.dirname(job["local_path"]))
        except Exception:
            pass

    def _record_history_after_send(self, job):
        """Gemeinsame Verlaufs-/Warteschlangen-Buchfuehrung
        NACH erfolgreichem Senden, verwendet von start_confirm_print_job()
        (Bambu) und send_file_print_now() (Ultimaker).

        - Traegt den Auftrag normalerweise als NEUEN Eintrag in den
          Verlauf des Zieldruckers ein (history.add_entry()).
        - AUSSER `job["history_ref"]` verweist auf einen Verlaufseintrag
          DESSELBEN Druckers (job["history_ref"]["printer_id"] ==
          job["printer_id"]) - dann wird stattdessen NUR dieser bestehende
          Eintrag aktualisiert (history.touch_entry()), damit ein erneut
          gedruckter Verlaufseintrag nicht ein zweites Mal in der Liste
          auftaucht. Wurde der Auftrag hingegen einem ANDEREN Drucker
          zugewiesen, ist ein neuer Eintrag in DESSEN Verlauf korrekt (er
          wurde dort schliesslich tatsaechlich gedruckt).
        - War der Auftrag Teil einer Warteschlange (`job["queue_ref"]`
          gesetzt), wird der Warteschlangen-Eintrag jetzt entfernt - ERST
          NACH bestaetigtem Erfolg, damit ein fehlgeschlagener/
          abgebrochener Versuch ihn nicht verliert (siehe start_
          next_queued_print()-Kommentar: "Druckraum leer" kann dann
          einfach erneut geklickt werden)."""
        printer_id = job["printer_id"]
        history_ref = job.get("history_ref")
        if history_ref and history_ref.get("printer_id") == printer_id:
            self.history.touch_entry(history_ref["printer_id"], history_ref["job_id"])
        else:
            self.history.add_entry(printer_id, job["local_path"], job["remote_name"])
        queue_ref = job.get("queue_ref")
        if queue_ref:
            self.queue.delete_entry(queue_ref["printer_id"], queue_ref["job_id"])
        # Analoges Aufraeumen fuer einen FarmBot-Auftrag - siehe
        # assign_farmbot_job()/prepare_print_job()/send_file_print_now().
        # Erst HIER (nach bestaetigtem Senden) wird der Warteschlangen-
        # Eintrag entfernt und die Lastverteilungs-Zaehlung sowie ein noch
        # offenes "Druckraum frei"-Flag fuer den Zieldrucker aktualisiert -
        # ein fehlgeschlagener Versuch darf den Auftrag nicht aus der
        # FarmBot-Warteschlange verlieren.
        farmbot_ref = job.get("farmbot_ref")
        if farmbot_ref:
            self.farmbot_queue.delete_entry(farmbot_ref["farmbot_id"], farmbot_ref["job_id"])
            self._farmbot_print_counts[printer_id] = self._farmbot_print_counts.get(printer_id, 0) + 1
            self._farmbot_bed_confirm_pending.pop(printer_id, None)

    def is_printer_busy(self, printer_id) -> bool:
        """True, wenn der Druckraum dieses Druckers gerade
        belegt ist (siehe PRINTER_BUSY_STATES) - entscheidet, ob ein neu
        hochgeladener/erneut gestarteter Druckauftrag sofort gesendet
        oder stattdessen in die Warteschlange gelegt wird. Unbekannte/
        nicht verbundene Drucker gelten bewusst als NICHT beschaeftigt
        (liefert sonst widerspruechlich immer "beschaeftigt", solange der
        Status noch nicht einmal einmal empfangen wurde) - ein
        tatsaechliches Verbindungsproblem wird ohnehin an anderer Stelle
        (send_print()) gemeldet."""
        conn = self.connections.get(printer_id)
        if not conn:
            return False
        state = str(conn.status.get("gcode_state") or "").upper()
        ptype = (self.get_printer_cfg(printer_id) or {}).get("type", "bambu")
        if ptype in GCODE_TYPES and time.monotonic() - self._just_started.get(printer_id, -1e9) < 15:
            return True
        if conn.status.get("awaiting_cleanup"):  # UltiMaker: Teil liegt noch im Drucker
            return True
        if ptype == "octoprint":  # "Operational" ist bei OctoPrint der Leerlauf
            return state.startswith(("PRINTING", "PAUS", "RESUMING", "CANCELLING", "FINISHING"))
        if ptype in PRUSA_TYPES and state == "ATTENTION":
            return True
        return state in PRINTER_BUSY_STATES

    def is_printer_offline(self, printer_id) -> bool:
        """True, wenn der Drucker aktuell NICHT verbunden ist
        (status["connected"] ist False, z. B. ausgeschaltet/nicht im
        Netz). Ein per Drag & Drop zugewiesener Druck wird dann - wie bei
        einem beschaeftigten Drucker - automatisch in dessen Warteschlange
        gelegt, statt mit einer Fehlermeldung abzubrechen (siehe
        queue_reason()). Unbekannte Drucker (keine Verbindung registriert)
        gelten NICHT als offline - dort greift weiterhin die bisherige
        Fehlermeldung."""
        conn = self.connections.get(printer_id)
        if not conn:
            return False
        return not bool(conn.status.get("connected"))

    def queue_reason(self, printer_id):
        """Grund, warum ein neuer Druckauftrag statt sofort zu
        senden in die Warteschlange gelegt wird: "busy" (Druckraum belegt,
        siehe is_printer_busy()), "offline" (Drucker nicht erreichbar, siehe
        is_printer_offline()) oder None (sofort senden)."""
        if self.is_printer_busy(printer_id):
            return "busy"
        if self.is_printer_offline(printer_id):
            return "offline"
        return None

    def is_ready_for_next_print(self, printer_id) -> bool:
        """Gibt an, ob die Warteschlange dieses Druckers jetzt
        fortgesetzt werden darf ("Druckraum leer"-Knopf). Bei Bambu Lab
        strenger als is_printer_busy(): reicht "nicht beschaeftigt" allein
        NICHT - verlangt EXPLIZIT einen der BAMBU_READY_FOR_NEXT_STATES
        ("FINISH", "IDLE" oder seit v2.1.1 auch "FAILED"), siehe Kommentar
        dort. Uebergangszustaende wie "PREPARE"/"SLICING" gelten damit
        bewusst NICHT als bereit, obwohl sie nicht in PRINTER_BUSY_STATES
        stehen. Fuer alle anderen
        Druckertypen (aktuell nur Ultimaker relevant, da nur diese Typen
        eine Warteschlange haben) bleibt es bei der bisherigen, einfachen
        Regel "nicht beschaeftigt" - dafuer wurde keine Verschaerfung
        angefragt."""
        p = self.get_printer_cfg(printer_id)
        ptype = p.get("type", "bambu") if p else "bambu"
        if ptype == "bambu":
            conn = self.connections.get(printer_id)
            if not conn:
                return False
            state = str(conn.status.get("gcode_state") or "").upper()
            return state in BAMBU_READY_FOR_NEXT_STATES
        return not self.is_printer_busy(printer_id)

    # Laufenden Druck abbrechen - auf ausdruecklichen Nutzerwunsch
    # ("Passe das Dashboard so an das ein laufender Druck abgebrochen
    # werden kann"). Reiner Dispatch nach Druckertyp auf die jeweils neu
    # ergaenzte Abbrechen-Methode der Connection-Klasse (siehe
    # PrinterConnection.request_stop_print()/OctoPrintConnection.
    # cancel_print()/CrealityConnection.cancel_print()/
    # UltimakerConnection.abort_print()) - jede davon nutzt ausschliesslich
    # offiziell dokumentierte Endpunkte/Befehle (siehe jeweilige
    # Methodendoku), keine geratenen Protokolldetails.
    #
    # Formlabs (Drucker/Wash/Cure) bleibt bewusst aussen vor: Druckauftraege
    # werden bei diesem Typ nicht ueber das Dashboard gestartet (siehe
    # README-Tabelle, Spalte "Druck per Drag & Drop" - "-"), sondern lokal
    # per PreForm - es gibt dafuer keinen vom Formlabs Local API offiziell
    # dokumentierten Fernabbruch-Endpunkt, ein geratener Endpunkt waere ein
    # Verstoss gegen die Projekt-Konvention "keine undokumentierten
    # Protokolldetails erfinden".
    def abort_print(self, printer_id):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Unbekannter Drucker."
        ptype = p.get("type", "bambu")
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine aktive Verbindung zu diesem Drucker."
        try:
            if ptype == "bambu":
                conn.request_stop_print()
            elif ptype == "octoprint":
                conn.cancel_print()
            elif ptype in CREALITY_TYPES:
                conn.cancel_print()
            elif ptype == "ultimaker":
                conn.abort_print()
            elif ptype in PRUSA_TYPES or ptype in LAN_TYPES:
                conn.cancel_print()
            else:
                return False, (
                    "Fuer diesen Druckertyp ist das Abbrechen eines laufenden "
                    "Drucks ueber das Dashboard nicht unterstuetzt."
                )
        except Exception as e:
            return False, str(e)
        return True, None

    @staticmethod
    def _copy_to_temp_job_dir(stored_path, filename):
        """Kopiert eine dauerhaft gespeicherte Datei (Verlauf oder
        Warteschlange) in einen frischen temporaeren Job-Ordner, wie ihn
        prepare_print_job()/send_file_print_now() fuer jeden Upload
        erwarten. Wirft bei einem Fehler weiter (Aufrufer entscheidet
        ueber die Fehlermeldung) - raeumt den halb angelegten Ordner dabei
        aber auf."""
        tmp_dir = tempfile.mkdtemp(prefix="dashboard-print-")
        tmp_path = os.path.join(tmp_dir, filename)
        try:
            shutil.copyfile(stored_path, tmp_path)
        except Exception:
            try:
                os.rmdir(tmp_dir)
            except Exception:
                pass
            raise
        return tmp_path

    # ------------------------------------------------------------------
    # Ultimaker: Kopplung ("Pairing") und Druckauftrag per Drag & Drop
    # - siehe UltimakerConnection.start_pairing()/
    # check_pairing()/send_print() fuer den technischen Hintergrund.
    # ------------------------------------------------------------------
    def start_ultimaker_pairing(self, printer_id):
        p = self.get_printer_cfg(printer_id)
        if not p or p.get("type") != "ultimaker":
            return False, "Kein Ultimaker-Drucker mit dieser ID gefunden."
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine Verbindung zu diesem Drucker."
        try:
            auth_id, auth_key = conn.start_pairing()
        except Exception as e:
            return False, f"Kopplungsanfrage fehlgeschlagen: {e}"
        self._ultimaker_pending_auth[printer_id] = (auth_id, auth_key, time.time())
        return True, None

    def check_ultimaker_pairing(self, printer_id):
        """Wird vom Frontend wiederholt abgefragt (Polling), waehrend
        auf die Bestaetigung am Drucker-Display gewartet wird. Liefert
        "pending" (weiter warten), "authorized" (Kopplung erfolgreich -
        id/key wurden bereits dauerhaft in config.json gespeichert) oder
        "unauthorized" (am Display abgelehnt)."""
        pending = self._ultimaker_pending_auth.get(printer_id)
        if not pending:
            return False, "Keine laufende Kopplungsanfrage fuer diesen Drucker.", None
        auth_id, auth_key, started_at = pending
        if time.time() - started_at > 120:
            self._ultimaker_pending_auth.pop(printer_id, None)
            return (
                False,
                (
                    "Kopplungsanfrage abgelaufen (keine Bestaetigung am Display "
                    "innerhalb von 2 Minuten) - bitte erneut versuchen."
                ),
                None,
            )
        conn = self.connections.get(printer_id)
        if not conn:
            self._ultimaker_pending_auth.pop(printer_id, None)
            return False, "Keine Verbindung mehr zu diesem Drucker.", None
        try:
            status = conn.check_pairing(auth_id)
        except Exception as e:
            return False, f"Fehler beim Pruefen der Kopplung: {e}", None

        if status == "authorized":
            self._ultimaker_pending_auth.pop(printer_id, None)
            p = self.get_printer_cfg(printer_id)
            if p is not None:
                p["ultimaker_auth_id"] = auth_id
                p["ultimaker_auth_key"] = auth_key
                save_config(self.cfg)
            return True, None, "authorized"
        if status == "unauthorized":
            self._ultimaker_pending_auth.pop(printer_id, None)
            return True, None, "unauthorized"
        return True, None, "pending"

    def upload_active(self, printer_id) -> bool:
        """True auch kurz nach einem Start, solange der Drucker noch den alten Status meldet."""
        if time.monotonic() - self._just_started.get(printer_id, -1e9) < 15:
            return True
        with self._print_jobs_lock:
            ids = [j for j, v in self._print_jobs.items() if v.get("printer_id") == printer_id]
        return any((self._print_progress.get(j) or {}).get("phase") == "uploading" for j in ids)

    def _queue_ids_in_flight(self) -> set:
        with self._print_jobs_lock:
            refs = [(j, v["queue_ref"]) for j, v in self._print_jobs.items() if v.get("queue_ref")]
        return {r["job_id"] for j, r in refs if (self._print_progress.get(j) or {}).get("phase") == "uploading"}

    def send_file_print_now(self, printer_id, local_path, filename, history_ref=None, queue_ref=None, farmbot_ref=None):
        """Anders als bei Bambu (siehe prepare_print_job()/
        start_confirm_print_job()) gibt es bei Ultimaker keine AMS-
        Zuordnung zu bestaetigen - der Druck wird deshalb SOFORT nach
        dem Hochladen der Datei ins Dashboard gestartet, ohne
        Zwischenschritt. Nutzt dieselben _print_jobs/_print_progress-
        Strukturen wie Bambu weiter, damit das Frontend denselben
        generischen Polling-Endpunkt (/print/progress/<job_id>)
        verwenden kann."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        if p.get("type") not in GCODE_TYPES:
            return False, "Dieser Druckertyp nimmt keine G-Code-Dateien an.", None
        if self.upload_active(printer_id):
            return False, "An diesen Drucker wird gerade schon eine Datei gesendet.", None
        if p.get("type") == "ultimaker" and not (p.get("ultimaker_auth_id") and p.get("ultimaker_auth_key")):
            return False, ("Dieser Ultimaker ist noch nicht mit dem Dashboard gekoppelt - bitte zuerst koppeln."), None
        conn = self.connections.get(printer_id)
        if not conn:
            return False, "Keine Verbindung zu diesem Drucker.", None

        try:
            total_size = os.path.getsize(local_path)
        except OSError:
            return False, "Hochgeladene Datei nicht gefunden.", None

        with self._print_jobs_lock:
            self._purge_stale_print_jobs()
            job_id = uuid.uuid4().hex
            self._print_jobs[job_id] = {
                "local_path": local_path,
                "remote_name": filename,
                "printer_id": printer_id,
                "created": time.time(),
                "history_ref": history_ref,  # Siehe _record_history_after_send()
                "queue_ref": queue_ref,
                "farmbot_ref": farmbot_ref,  # Siehe _record_history_after_send()
            }

        self._set_progress(job_id, phase="uploading", sent=0, total=total_size, percent=0, error=None)

        def worker():
            def on_progress(sent, total):
                percent = int(sent * 100 / total) if total else 0
                self._set_progress(job_id, phase="uploading", sent=sent, total=total, percent=percent)

            try:
                conn.send_print(local_path, filename, on_progress=on_progress)
                self._just_started[printer_id] = time.monotonic()  # nichts doppelt starten
                self._set_progress(job_id, phase="done", sent=total_size, total=total_size, percent=100)
                # MK6: siehe identischer Kommentar in start_confirm_print_job() oben.
                self._record_history_after_send(
                    {
                        "printer_id": printer_id,
                        "local_path": local_path,
                        "remote_name": filename,
                        "history_ref": history_ref,
                        "queue_ref": queue_ref,
                        "farmbot_ref": farmbot_ref,
                    }
                )
                with self._print_jobs_lock:
                    job = self._print_jobs.pop(job_id, None)
                if job:
                    self._cleanup_job_file(job)
            except Exception as e:
                self._set_progress(job_id, phase="error", error=str(e))

        threading.Thread(target=worker, daemon=True).start()
        return True, None, job_id
