"""DashboardApp, Teil: history."""

import hashlib
import re
import uuid

from drucker_dashboard.gcode.targets import (
    BAMBU_FAMILY_LABELS,
    GCODE_TYPES,
    _detect_bambu_target,
    _detect_gcode_model,
    _gcode_exts,
    _gcode_model_key,
    _printer_model_key,
)
from drucker_dashboard.stores.standard_parts import PARTS_GROUP_COLORS, PARTS_KEY


class DashboardAppHistoryMixin:
    # ------------------------------------------------------------------
    # MK6: Druckauftrags-Verlauf - Abfragen, Loeschen, Erneut drucken
    # (siehe PrintHistoryStore-Kommentar fuer die Ablage). Diese drei
    # Methoden sind duenne Wrapper um PrintHistoryStore, mit Ausnahme
    # von reprint_from_history(), das den bestehenden Sende-Ablauf
    # (prepare_print_job()/send_file_print_now()) wiederverwendet,
    # statt eine eigene, parallele Druckstart-Logik einzufuehren.
    # ------------------------------------------------------------------
    def get_print_history(self, printer_id):
        return self.history.list_entries(printer_id)

    def delete_print_history_entry(self, printer_id, job_id):
        return self.history.delete_entry(printer_id, job_id)

    def get_print_history_thumbnail_path(self, printer_id, job_id):
        return self.history.get_thumbnail_path(printer_id, job_id)

    def reprint_from_history(self, printer_id, job_id):
        """Startet einen im Verlauf gespeicherten Druckauftrag erneut -
        ueber genau denselben Ablauf wie ein frischer Drag&Drop-Upload,
        mit der gespeicherten Datei als Quelle. Die Verlaufsdatei selbst
        bleibt dabei unangetastet (es wird zuerst eine Kopie in einem
        neuen temporaeren Job-Ordner angelegt, wie es prepare_print_job()/
        send_file_print_now() ohnehin fuer jeden Upload erwarten -
        deren Cleanup-Pfade loeschen also nur die Kopie, nie das
        Original im Verlauf).

        Fuer Bambu-Drucker durchlaeuft das erneut den AMS-Zuordnungs-
        dialog (preview_print()) statt die frueher gesendete Zuordnung
        blind zu wiederholen - die AMS-Bestueckung kann sich seit dem
        letzten Druck geaendert haben. Fuer Ultimaker (keine AMS-
        Zuordnung noetig) wird der Druck dagegen sofort gestartet,
        identisch zu send_file_print_now().

        Ist der Drucker gerade beschaeftigt (is_printer_busy()),
        wird NICHT sofort erneut gedruckt, sondern der Auftrag landet in
        dessen Warteschlange (mode "queued") - mit history_ref auf den
        urspruenglichen Verlaufseintrag, damit ein spaeteres tatsaechliches
        Senden ueber die Warteschlange KEINEN zweiten Verlaufseintrag
        erzeugt (siehe _record_history_after_send()). Auch im NICHT
        beschaeftigten Fall wird history_ref mitgegeben, aus demselben
        Grund - ein direktes "Erneut drucken" soll den Verlaufseintrag nur
        aktualisieren, nicht verdoppeln."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        stored_path, filename = self.history.get_job_file_path(printer_id, job_id)
        if not stored_path:
            return False, "Dieser Verlaufseintrag ist nicht mehr vorhanden.", None

        history_ref = {"printer_id": printer_id, "job_id": job_id}

        reason = self.queue_reason(printer_id)  # Busy ODER offline
        if reason:
            entry = self.queue.add_entry(self._qk(printer_id), stored_path, filename, history_ref=history_ref)
            if not entry:
                return False, "Auftrag konnte nicht in die Warteschlange gelegt werden.", None
            return True, None, {"mode": "queued", "queue_entry": entry, "reason": reason}

        try:
            tmp_path = self._copy_to_temp_job_dir(stored_path, filename)
        except Exception as e:
            return False, f"Datei konnte nicht aus dem Verlauf kopiert werden: {e}", None

        if p.get("type") in GCODE_TYPES:
            ok, err, new_job_id = self.send_file_print_now(printer_id, tmp_path, filename, history_ref=history_ref)
            if not ok:
                self._cleanup_job_file({"local_path": tmp_path})
                return False, err, None
            return True, None, {"mode": "ultimaker", "job_id": new_job_id}

        ok, err, new_job_id, preview = self.prepare_print_job(printer_id, tmp_path, filename, history_ref=history_ref)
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

    # ------------------------------------------------------------------
    # MK6 v1.2.0 NEUES FEATURE: Warteschlange je Drucker (siehe
    # PrintQueueStore-Kommentar). Analog zu reprint_from_history() oben
    # nutzt start_next_queued_print() denselben Sende-Ablauf wieder
    # (prepare_print_job()/send_file_print_now()), statt eine eigene
    # parallele Druckstart-Logik einzufuehren.
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Pruefung Ziel-Drucker beim Upload + Standardteile
    # ------------------------------------------------------------------
    def check_upload_target(self, printer_id, local_path):
        """Prueft eine hochgeladene Bambu-Datei gegen den gewaehlten
        Drucker. Rueckgabe None (kein Problem / nicht erkennbar) oder ein
        Dict mit Meldungsdaten und Alternativdruckern derselben Familie."""
        cfg = self.get_printer_cfg(printer_id)
        if not cfg:
            return None
        if cfg.get("type", "bambu") in GCODE_TYPES:
            return self._check_gcode_target(cfg, local_path)
        if cfg.get("type", "bambu") != "bambu":
            return None
        det = _detect_bambu_target(local_path)
        if not det:
            return None
        printer_family = cfg.get("bambu_family", "x1")
        if det["family"] == printer_family:
            return None
        alternatives = []
        for p in self.cfg.get("printers", []):
            if p.get("id") == printer_id or p.get("type", "bambu") != "bambu":
                continue
            if p.get("bambu_family", "x1") == det["family"]:
                alternatives.append({"id": p.get("id"), "name": p.get("name") or p.get("id")})
        return {
            "code": "printer_mismatch",
            "detected_family": det["family"],
            "detected_family_label": BAMBU_FAMILY_LABELS.get(det["family"], det["family"]),
            "detected_model": det.get("model"),
            "printer_id": printer_id,
            "printer_name": cfg.get("name") or printer_id,
            "printer_family": printer_family,
            "printer_family_label": BAMBU_FAMILY_LABELS.get(printer_family, printer_family),
            "alternatives": alternatives,
        }

    def _model_key_of(self, cfg):
        conn = self.connections.get(cfg.get("id"))
        return _printer_model_key(cfg, conn.status if conn else None)

    def _check_gcode_target(self, cfg, local_path):
        """Wie bei Bambu - None, wenn passend oder nicht erkennbar."""
        model = _detect_gcode_model(local_path)
        found, own = _gcode_model_key(model), self._model_key_of(cfg)
        if not found or not own or found == own:
            return None
        labels = {
            "prusa_core_one": "Prusa CORE One",
            "prusa_core_one_l": "Prusa CORE One L",
            "prusa_mk4": "Prusa MK4/S",
            "prusa_mk39": "Prusa MK3.9/S",
            "prusa_mk35": "Prusa MK3.5/S",
            "prusa_mk3": "Prusa MK3/S",
            "prusa_mini": "Prusa MINI/+",
            "prusa_xl": "Prusa XL",
            "prusa_sl1": "Prusa SL1/SL1S",
            "prusa_other": "Prusa",
        }
        labels.update(
            {
                "creality_k1": "Creality K1",
                "creality_k1c": "Creality K1C",
                "creality_k1max": "Creality K1 Max",
                "creality_k1se": "Creality K1 SE",
            }
        )
        conn = self.connections.get(cfg.get("id"))
        own_label = (
            cfg.get("gcode_model") or labels.get(cfg.get("type")) or (conn.status.get("model") if conn else None) or own
        )
        alternatives = [
            {"id": p.get("id"), "name": p.get("name") or p.get("id")}
            for p in self.cfg.get("printers", [])
            if p.get("id") != cfg.get("id")
            and p.get("type") in GCODE_TYPES
            and self._model_key_of(p) == found
            and local_path.lower().endswith(_gcode_exts(p.get("type")))
        ]
        return {
            "code": "printer_mismatch",
            "detected_family": found,
            "detected_family_label": model,
            "detected_model": None,
            "printer_id": cfg.get("id"),
            "printer_name": cfg.get("name") or cfg.get("id"),
            "printer_family": own,
            "printer_family_label": own_label,
            "alternatives": alternatives,
        }

    def _gcode_file_error(self, target_cfg, stored_path):
        """Fehlermeldung, wenn eine gespeicherte G-Code-Datei nicht zum Ziel passt, sonst None."""
        if target_cfg.get("type") not in GCODE_TYPES:
            return None
        hit = self._check_gcode_target(target_cfg, stored_path)
        if not hit:
            return None
        return "Die Datei wurde fuer %s erzeugt, nicht fuer %s." % (hit["detected_family_label"], hit["printer_name"])

    def _parts_extra_from_source(self, entry_path, filename, source_printer_id):
        cfg = self.get_printer_cfg(source_printer_id) or {}
        ptype = cfg.get("type", "bambu")
        fam = None
        if ptype == "bambu":
            det = _detect_bambu_target(entry_path) if filename.lower().endswith(".gcode.3mf") else None
            fam = det["family"] if det else cfg.get("bambu_family")
        return {
            "printer_type": ptype,
            "bambu_family": fam,
            "source_printer_id": source_printer_id,
            "source_printer_name": cfg.get("name") or "",
        }

    def parts_mark(self, kind, printer_id, job_id):
        """Markiert einen Warteschlangen- (kind 'queue') oder Verlaufs-
        Eintrag (kind 'history') als Standardteil. Rueckgabe (ok, err,
        entry, already)."""
        if kind == "queue":
            path, filename = self.queue.get_job_file_path(self._qk(printer_id), job_id)
            ref = {"kind": "queue", "printer_id": printer_id, "job_id": job_id}
        elif kind == "history":
            path, filename = self.history.get_job_file_path(printer_id, job_id)
            ref = {"kind": "history", "printer_id": printer_id, "job_id": job_id}
        else:
            return False, "Unbekannte Quelle.", None, False
        if not path:
            return False, "Der Auftrag ist nicht mehr vorhanden.", None, False
        with self._parts_lock:
            try:
                h = hashlib.sha1()
                with open(path, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        h.update(chunk)
                size = h.hexdigest()
            except OSError:
                size = None
            # Doppelte (gleicher Inhalt) werden nicht erneut angelegt
            for e in self.parts.list_entries(PARTS_KEY):
                if size is not None and e.get("sha1") == size:
                    return True, None, e, True
            entry = self.parts.add_entry(PARTS_KEY, path, filename)
            if not entry:
                return False, "Standardteil konnte nicht gespeichert werden.", None, False
            extra = self._parts_extra_from_source(path, filename, printer_id)
            extra.update({"sha1": size, "group_id": None, "source_ref": ref})
            entry = self.parts.patch_entry(entry["job_id"], **extra) or entry
            return True, None, entry, False

    def parts_list(self):
        parts = self.parts_costs(self.parts.list_entries(PARTS_KEY))
        return {"parts": parts, "groups": self.parts.load_groups()}

    def parts_delete(self, part_id):
        return self.parts.delete_entry(PARTS_KEY, part_id)

    def parts_group_create(self, name, part_ids):
        name = str(name or "").strip()[:80]
        if not name:
            return False, "Bitte einen Projektnamen angeben.", None
        with self._parts_lock:
            groups = self.parts.load_groups()
            used = {g.get("color") for g in groups}
            color = next(
                (c for c in PARTS_GROUP_COLORS if c not in used),
                PARTS_GROUP_COLORS[len(groups) % len(PARTS_GROUP_COLORS)],
            )
            g = {"group_id": uuid.uuid4().hex, "name": name, "color": color}
            groups.append(g)
            self.parts.save_groups(groups)
            for pid in part_ids or []:
                self.parts.patch_entry(pid, group_id=g["group_id"])
            return True, None, g

    def parts_group_update(self, group_id, name=None, color=None):
        with self._parts_lock:
            groups = self.parts.load_groups()
            g = next((x for x in groups if x.get("group_id") == group_id), None)
            if not g:
                return False, "Projekt nicht gefunden.", None
            if name is not None:
                nm = str(name).strip()[:80]
                if not nm:
                    return False, "Bitte einen Projektnamen angeben.", None
                g["name"] = nm
            if color and re.fullmatch(r"#[0-9a-fA-F]{6}", str(color)):
                g["color"] = str(color)
            self.parts.save_groups(groups)
            return True, None, g

    def parts_group_delete(self, group_id):
        """Loest das Projekt auf; die Teile bleiben als Einzelteile erhalten."""
        with self._parts_lock:
            groups = self.parts.load_groups()
            if not any(x.get("group_id") == group_id for x in groups):
                return False
            self.parts.save_groups([x for x in groups if x.get("group_id") != group_id])
            for e in self.parts.list_entries(PARTS_KEY):
                if e.get("group_id") == group_id:
                    self.parts.patch_entry(e["job_id"], group_id=None)
            return True

    def parts_set_group(self, part_id, group_id):
        with self._parts_lock:
            if group_id and not any(x.get("group_id") == group_id for x in self.parts.load_groups()):
                return False
            return self.parts.patch_entry(part_id, group_id=group_id or None) is not None

    def parts_to_queue(self, part_id, target_printer_id):
        e = self.parts.get_entry(PARTS_KEY, part_id)
        if not e:
            return False, "Standardteil nicht gefunden.", None
        target_cfg = self.get_printer_cfg(target_printer_id)
        if not target_cfg:
            return False, "Ziel-Drucker nicht gefunden.", None
        ok, err = self._validate_assign_target(
            {
                "type": e.get("printer_type", "bambu"),
                "bambu_family": e.get("bambu_family") or target_cfg.get("bambu_family", "x1"),
            },
            target_cfg,
        )
        if not ok:
            return False, err, None
        path, filename = self.parts.get_job_file_path(PARTS_KEY, part_id)
        if not path:
            return False, "Die Datei des Standardteils fehlt.", None
        err = self._gcode_file_error(target_cfg, path)
        if err:
            return False, err, None
        entry = self.queue.add_entry(self._qk(target_printer_id), path, filename)
        if not entry:
            return False, "Auftrag konnte nicht in die Warteschlange gelegt werden.", None
        return True, None, entry
