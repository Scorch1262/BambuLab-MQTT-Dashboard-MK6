"""DashboardApp, Teil: printers."""

import ipaddress
import uuid

from drucker_dashboard.config import _valid_webcam_url, save_config
from drucker_dashboard.constants import (
    CREALITY_TYPES,
    FORMLABS_TYPES,
    GLOBAL_QUEUE_KEY,
    LAN_DEFAULT_PORTS,
    LAN_TYPES,
    PRUSA_TYPES,
)
from drucker_dashboard.gcode.targets import GCODE_TYPES, _printer_model_key
from drucker_dashboard.inventory.maintenance_log import maint_sync
from drucker_dashboard.printers.bambu.ftps import BAMBU_FAMILY_TO_FTPS_PROFILE


class DashboardAppPrintersMixin:
    def add_printer(
        self,
        name,
        ip,
        ptype="bambu",
        access_code=None,
        serial=None,
        camera_port=6000,
        mqtt_port=8883,
        api_key=None,
        port=None,
        https=False,
        webcam_url=None,
        bambu_family="x1",
        username=None,
        password=None,
        gcode_model=None,
    ):
        new_printer = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "type": ptype,
            "ip": ip,
            "extras": [],
            # Neue Drucker gehoeren zunaechst keinem Raum an und
            # werden ans Ende der Anzeigereihenfolge gehaengt (siehe
            # reorder_printers()/all_status() fuer die Verwendung).
            "group_id": None,
            "order": len(self.cfg["printers"]),
        }
        if ptype in GCODE_TYPES and gcode_model:
            new_printer["gcode_model"] = str(gcode_model).strip()[:40]
        if ptype in FORMLABS_TYPES:
            pass
        elif ptype == "octoprint":
            new_printer.update(
                {"api_key": api_key or "", "port": port or 80, "https": https, "webcam_url": webcam_url or ""}
            )
        elif ptype in CREALITY_TYPES:
            new_printer.update(
                {
                    "api_key": api_key or "",
                    "port": port or 7125,  # Moonraker-Standardport
                    "webcam_url": webcam_url or "",
                }
            )
        elif ptype in PRUSA_TYPES:
            new_printer.update(
                {
                    "username": username or "maker",
                    "password": password or "",
                    "port": port or 80,
                    "webcam_url": webcam_url or "",
                }
            )
        elif ptype == "ultimaker":
            new_printer.update({"port": port or 80, "webcam_url": webcam_url or ""})
        elif ptype in LAN_TYPES:
            new_printer.update(
                {
                    "port": port or LAN_DEFAULT_PORTS[ptype],
                    "serial": serial or "",
                    "access_code": access_code or "",
                    "webcam_url": webcam_url or "",
                }
            )
        else:
            new_printer.update(
                {
                    "access_code": access_code,
                    "serial": serial,
                    "mqtt_port": mqtt_port,
                    "camera_port": camera_port,
                    # "x1" (X1C/X1E), "a1" (A1/A1 Mini), "h2" (H2S/H2D/H2D
                    # Pro/H2C), "p1" (P1P/P1S), "p2" (P2S) oder "x2" (X2D) -
                    # steuert, welches FTPS-Verbindungsprofil beim ersten
                    # Upload-Versuch genutzt wird (siehe FTPS_PROFILES/
                    # BAMBU_FAMILY_TO_FTPS_PROFILE/_ftps_upload()).
                    "bambu_family": bambu_family if bambu_family in BAMBU_FAMILY_TO_FTPS_PROFILE else "x1",
                }
            )

        self.cfg["printers"].append(new_printer)
        save_config(self.cfg)
        if ptype in FORMLABS_TYPES:
            self.preform.maybe_autostart()  # Mitgelieferter PreFormServer startet bei Bedarf
        self._start_printer(new_printer)
        self._reconcile_global_queue()  # Neuer Drucker anderer Familie schaltet ab
        return new_printer

    # ------------------------------------------------------------------
    # Globale Warteschlange. Ist sie aktiv (config "global_queue"
    # UND die Voraussetzungen erfuellt), teilen sich ALLE Drucker EINE
    # Warteschlange (Schluessel GLOBAL_QUEUE_KEY im selben PrintQueueStore);
    # sonst bleibt alles wie bisher pro Drucker. Voraussetzung (Nutzerwunsch:
    # "wenn nicht alle Drucker der selben Familie angehoeren, ausgegraut"):
    # mindestens 2 Drucker, alle vom SELBEN Typ (bambu oder ultimaker) und
    # bei Bambu Lab alle derselben bambu_family - dieselbe Regel wie
    # _validate_assign_target() (ein auf Familie A gesliceter Auftrag ist
    # auf Familie B nicht ohne Weiteres gueltig). Wird die Voraussetzung
    # spaeter verletzt (Drucker hinzugefuegt/geaendert/entfernt), schaltet
    # _reconcile_global_queue() die globale Warteschlange automatisch ab und
    # verschiebt deren Eintraege in die Warteschlange des ersten Druckers.
    # ------------------------------------------------------------------
    def global_queue_eligibility(self):
        """(eligible, reason) - reason ist ein kurzer Code fuer die UI:
        None / "too_few" / "mixed_type" / "unsupported_type" / "mixed_family"."""
        printers = self.cfg.get("printers", [])
        if len(printers) < 2:
            return False, "too_few"
        types = {p.get("type", "bambu") for p in printers}
        if len(types) != 1:
            return False, "mixed_type"
        ptype = next(iter(types))
        if ptype != "bambu" and ptype not in GCODE_TYPES:
            return False, "unsupported_type"
        if ptype == "bambu" and len({p.get("bambu_family", "x1") for p in printers}) != 1:
            return False, "mixed_family"
        if ptype != "bambu" and len({_printer_model_key(p) for p in printers}) != 1:
            return False, "mixed_family"
        return True, None

    def global_queue_active(self):
        return bool(self.cfg.get("global_queue")) and self.global_queue_eligibility()[0]

    def _qk(self, printer_id):
        """Schluessel der Warteschlange, die fuer diesen Drucker gilt."""
        return GLOBAL_QUEUE_KEY if self.global_queue_active() else printer_id

    def _migrate_queues(self, src_keys, dst_key):
        """Verschiebt alle Eintraege der Warteschlangen src_keys nach dst_key
        (nach added_at sortiert, history_ref bleibt erhalten)."""
        items = []
        for k in src_keys:
            for e in self.queue.list_entries(k):
                items.append((e.get("added_at") or "", k, e))
        items.sort(key=lambda x: x[0])
        moved = 0
        for _, k, e in items:
            path, fname = self.queue.get_job_file_path(k, e["job_id"])
            if not path:
                self.queue.delete_entry(k, e["job_id"])
                continue
            new = self.queue.add_entry(dst_key, path, fname, history_ref=e.get("history_ref"))
            if new:
                self.queue.delete_entry(k, e["job_id"])
                moved += 1
        return moved

    def set_global_queue(self, enabled):
        """Schaltet die globale Warteschlange ein/aus. Gibt (ok, fehler) zurueck."""
        enabled = bool(enabled)
        ids = [p["id"] for p in sorted(self.cfg.get("printers", []), key=lambda x: x.get("order", 0))]
        if enabled:
            ok, reason = self.global_queue_eligibility()
            if not ok:
                return (
                    False,
                    "Die globale Warteschlange ist nur moeglich, wenn mindestens 2 Drucker vorhanden und alle derselben Familie angehoeren.",
                )
            if not self.cfg.get("global_queue"):
                self._migrate_queues(ids, GLOBAL_QUEUE_KEY)
        else:
            if self.cfg.get("global_queue") and ids:
                self._migrate_queues([GLOBAL_QUEUE_KEY], ids[0])
        self.cfg["global_queue"] = enabled
        save_config(self.cfg)
        return True, None

    def _reconcile_global_queue(self):
        """Nach Aenderungen am Druckerbestand: faellt die Voraussetzung
        weg, wird die globale Warteschlange abgeschaltet (Eintraege gehen in
        die Warteschlange des ersten Druckers, nichts geht verloren)."""
        if self.cfg.get("global_queue") and not self.global_queue_eligibility()[0]:
            self.set_global_queue(False)

    def update_printer(self, printer_id, data):
        """Bestehenden Drucker bearbeiten (Name, IP und die
        typabhaengigen Felder; der TYP selbst bleibt unveraenderlich).
        Leere Geheimnisse (Access Code / API-Key) = unveraendert lassen.
        Gibt (ok, fehler, cfg) zurueck; die Verbindung wird neu aufgebaut."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False, "Drucker nicht gefunden.", None
        name = (data.get("name") if data.get("name") is not None else p.get("name", "")).strip()
        ip = (data.get("ip") if data.get("ip") is not None else p.get("ip", "")).strip()
        if not name or not ip:
            return False, "Name und IP sind Pflichtfelder.", None
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            return False, "Ungueltige IP-Adresse.", None
        ptype = p.get("type", "bambu")
        upd = {"name": name, "ip": ip}

        def _port(key, default):
            raw = data.get(key)
            if raw in (None, ""):
                return p.get(key, default) or default
            port = int(raw)
            if not (1 <= port <= 65535):
                raise ValueError
            return port

        try:
            if ptype in FORMLABS_TYPES:
                pass
            elif ptype == "octoprint":
                upd["port"] = _port("port", 80)
                upd["https"] = bool(data.get("https", p.get("https", False)))
                if data.get("webcam_url") is not None:
                    upd["webcam_url"] = str(data.get("webcam_url")).strip()
                    if not _valid_webcam_url(upd["webcam_url"]):
                        return False, "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen.", None
                if (data.get("api_key") or "").strip():
                    upd["api_key"] = data["api_key"].strip()
            elif ptype in CREALITY_TYPES:
                upd["port"] = _port("port", 7125)
                if data.get("webcam_url") is not None:
                    upd["webcam_url"] = str(data.get("webcam_url")).strip()
                    if not _valid_webcam_url(upd["webcam_url"]):
                        return False, "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen.", None
                if (data.get("api_key") or "").strip():
                    upd["api_key"] = data["api_key"].strip()
            elif ptype in PRUSA_TYPES:
                upd["port"] = _port("port", 80)
                if data.get("webcam_url") is not None:
                    upd["webcam_url"] = str(data.get("webcam_url")).strip()
                    if not _valid_webcam_url(upd["webcam_url"]):
                        return False, "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen.", None
                if (data.get("username") or "").strip():
                    upd["username"] = data["username"].strip()
                if (data.get("password") or "").strip():
                    upd["password"] = data["password"].strip()
            elif ptype in LAN_TYPES:
                upd["port"] = _port("port", LAN_DEFAULT_PORTS[ptype])
                if data.get("webcam_url") is not None:
                    upd["webcam_url"] = str(data.get("webcam_url")).strip()
                    if not _valid_webcam_url(upd["webcam_url"]):
                        return False, "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen.", None
                if data.get("serial") is not None:
                    upd["serial"] = str(data.get("serial")).strip()
                if (data.get("access_code") or "").strip():
                    upd["access_code"] = data["access_code"].strip()
            elif ptype == "ultimaker":
                upd["port"] = _port("port", 80)
                if data.get("webcam_url") is not None:
                    upd["webcam_url"] = str(data.get("webcam_url")).strip()
                    if not _valid_webcam_url(upd["webcam_url"]):
                        return False, "Die Webcam-URL muss mit http://, https://, rtsp:// oder rtsps:// beginnen.", None
            else:
                if (data.get("access_code") or "").strip():
                    upd["access_code"] = data["access_code"].strip()
                if data.get("serial") is not None:
                    serial = str(data.get("serial")).strip()
                    if not serial:
                        return False, "Seriennummer darf nicht leer sein.", None
                    upd["serial"] = serial
                fam = (data.get("bambu_family") or p.get("bambu_family", "x1")).strip().lower()
                upd["bambu_family"] = fam if fam in BAMBU_FAMILY_TO_FTPS_PROFILE else "x1"
        except (ValueError, TypeError):
            return False, "Ungueltiger Port.", None
        if ptype in GCODE_TYPES and data.get("gcode_model") is not None:
            upd["gcode_model"] = str(data.get("gcode_model")).strip()[:40]

        p.update(upd)
        save_config(self.cfg)
        old = self.connections.pop(printer_id, None)
        if old:
            try:
                old.stop()
            except Exception as e:
                print(f"[MK6] Alte Verbindung konnte nicht sauber beendet werden: {e}")
        self._start_printer(p)
        self._reconcile_global_queue()
        return True, None, p

    def get_printer_edit_fields(self, printer_id):
        """Felder fuer das Bearbeiten-Formular. Geheimnisse (Access Code,
        API-Key) werden NICHT zurueckgegeben, nur ob sie gesetzt sind."""
        p = self.get_printer_cfg(printer_id)
        if not p:
            return None
        out = {
            k: p.get(k)
            for k in (
                "id",
                "name",
                "type",
                "ip",
                "port",
                "https",
                "webcam_url",
                "serial",
                "bambu_family",
                "username",
                "gcode_model",
            )
        }
        out["power"] = p.get("power")
        out["progress_topic"] = p.get("progress_topic", "")
        out["progress_retain"] = p.get("progress_retain", True)
        out["progress_offline"] = p.get("progress_offline", "")
        out["has_password"] = bool(p.get("password"))
        out["has_access_code"] = bool(p.get("access_code"))
        out["has_api_key"] = bool(p.get("api_key"))
        return out

    def set_progress_config(self, printer_id, progress):
        """Speichert die Angaben zum Druckfortschritt; ohne Topic werden sie entfernt."""
        cfg = self.get_printer_cfg(printer_id)
        if cfg is None or not progress:
            return
        cfg.update(progress)
        if not cfg.get("progress_topic"):
            for key in ("progress_topic", "progress_retain", "progress_offline"):
                cfg.pop(key, None)
        save_config(self.cfg)

    def remove_printer(self, printer_id):
        try:  # Drucker fuer das Wartungsbuch merken, bevor er entfernt wird
            maint_sync(self.cfg["printers"])
        except Exception as e:
            print(f"[MK6-WARTUNG] Snapshot vor dem Loeschen fehlgeschlagen: {e}")
        self.cfg["printers"] = [p for p in self.cfg["printers"] if p["id"] != printer_id]
        save_config(self.cfg)
        conn = self.connections.pop(printer_id, None)
        if conn:
            conn.stop()
        self._reconcile_global_queue()  # v2.16.0

    def set_printer_light(self, printer_id, on):
        """Beleuchtung eines Bambu-Druckers schalten."""
        conn = self.connections.get(printer_id)
        if conn is None or not hasattr(conn, "set_light"):
            return False, "Dieser Druckertyp unterstuetzt das Schalten der Beleuchtung nicht."
        try:
            conn.set_light(bool(on))
        except Exception as e:
            return False, str(e)
        return True, None

    def get_printer_cfg(self, printer_id):
        for p in self.cfg["printers"]:
            if p["id"] == printer_id:
                return p
        return None
