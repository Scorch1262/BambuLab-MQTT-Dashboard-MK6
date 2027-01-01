"""DashboardApp, Teil: organisation."""

import uuid

from drucker_dashboard.config import save_config


class DashboardAppOrganisationMixin:
    # ------------------------------------------------------------------
    # Raeume/Gruppen - rein organisatorisch (Anzeige gruppiert
    # nach Raum im Bedien-Modus), ohne jede technische Wirkung auf die
    # Drucker-Verbindungen selbst. Die Zuordnung eines Druckers zu einer
    # Gruppe steht beim Drucker ("group_id", siehe assign_printer_group()),
    # das Loeschen einer Gruppe setzt diese Zuordnung defensiv auf None
    # zurueck statt die betroffenen Drucker versehentlich mitzuloeschen.
    # ------------------------------------------------------------------
    def get_groups(self):
        return sorted(self.cfg.get("groups", []), key=lambda g: g.get("order", 0))

    def add_group(self, name):
        new_group = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "order": len(self.cfg.get("groups", [])),
        }
        self.cfg.setdefault("groups", []).append(new_group)
        save_config(self.cfg)
        return new_group

    def rename_group(self, group_id, name):
        for g in self.cfg.get("groups", []):
            if g["id"] == group_id:
                g["name"] = name
                save_config(self.cfg)
                return True
        return False

    def remove_group(self, group_id):
        groups = self.cfg.get("groups", [])
        if not any(g["id"] == group_id for g in groups):
            return False
        self.cfg["groups"] = [g for g in groups if g["id"] != group_id]
        # Drucker UND externe Kameras (seit v2.4.0 ebenfalls raum-
        # zuweisbar) dieser Gruppe werden NICHT geloescht, nur die
        # Zuordnung entfernt (erscheinen danach im Bedien-Modus unter
        # "Ohne Raum").
        for p in self.cfg["printers"]:
            if p.get("group_id") == group_id:
                p["group_id"] = None
        for c in self.cfg.get("rtsp_cameras", []):
            if c.get("group_id") == group_id:
                c["group_id"] = None
        # Eigenstaendige (nicht an einen Drucker gebundene) MQTT-
        # Sensoren/Schalter sind seitdem ebenfalls raum-zuweisbar (siehe
        # add_standalone_extra()) - analog zu Druckern/Kameras oben wird
        # beim Loeschen der Gruppe nur die Zuordnung entfernt.
        for e in self.cfg.get("standalone_extras", []):
            if e.get("group_id") == group_id:
                e["group_id"] = None
        save_config(self.cfg)
        return True

    def reorder_groups(self, ordered_ids):
        groups = self.cfg.get("groups", [])
        if sorted(ordered_ids) != sorted(g["id"] for g in groups):
            return False
        order_map = {gid: idx for idx, gid in enumerate(ordered_ids)}
        for g in groups:
            g["order"] = order_map[g["id"]]
        save_config(self.cfg)
        return True

    def assign_printer_group(self, printer_id, group_id):
        p = self.get_printer_cfg(printer_id)
        if not p:
            return False
        if group_id is not None and not any(g["id"] == group_id for g in self.cfg.get("groups", [])):
            return False
        p["group_id"] = group_id
        save_config(self.cfg)
        return True

    def reorder_printers(self, ordered_ids):
        printers = self.cfg["printers"]
        if sorted(ordered_ids) != sorted(p["id"] for p in printers):
            return False
        order_map = {pid: idx for idx, pid in enumerate(ordered_ids)}
        for p in printers:
            p["order"] = order_map[p["id"]]
        save_config(self.cfg)
        return True

    # ------------------------------------------------------------------
    # Frei konfigurierbare, vom Drucker unabhaengige RTSP(S)-
    # Kameras (z. B. eine Raumuebersichtskamera) - Streaming laeuft ueber
    # denselben FFmpeg-basierten Mechanismus wie die RTSPS-Kamera der
    # X1/P1/P2/H2/X2-Serie (siehe generic_rtsp_mjpeg_generator()), hier
    # nur die Verwaltung der Eintraege in config.json.
    # ------------------------------------------------------------------
    def get_rtsp_cameras(self):
        return sorted(self.cfg.get("rtsp_cameras", []), key=lambda c: c.get("order", 0))

    def get_rtsp_camera(self, camera_id):
        for c in self.cfg.get("rtsp_cameras", []):
            if c["id"] == camera_id:
                return c
        return None

    def add_rtsp_camera(self, name, url, username="", password="", group_id=None):
        new_cam = {
            "id": uuid.uuid4().hex[:10],
            "name": name,
            "url": url,
            # Anmeldedaten bewusst GETRENNT von der URL gespeichert
            # (nicht vom Nutzer selbst als "user:pass@" in die URL
            # eingebaut) - siehe build_rtsp_url_with_auth() fuer den Grund
            # (Sonderzeichen in Passwoertern wuerden eine manuell
            # eingebaute URL sonst unbrauchbar machen) sowie group_id fuer
            # die Raum-Zuordnung, analog zu Druckern.
            "username": username or "",
            "password": password or "",
            "group_id": group_id,
            "order": len(self.cfg.get("rtsp_cameras", [])),
        }
        self.cfg.setdefault("rtsp_cameras", []).append(new_cam)
        save_config(self.cfg)
        return new_cam

    def update_rtsp_camera(self, camera_id, name, url, username="", password=""):
        cam = self.get_rtsp_camera(camera_id)
        if not cam:
            return False
        cam["name"] = name
        cam["url"] = url
        cam["username"] = username or ""
        cam["password"] = password or ""
        save_config(self.cfg)
        return True

    def remove_rtsp_camera(self, camera_id):
        cams = self.cfg.get("rtsp_cameras", [])
        if not any(c["id"] == camera_id for c in cams):
            return False
        self.cfg["rtsp_cameras"] = [c for c in cams if c["id"] != camera_id]
        save_config(self.cfg)
        return True

    def assign_rtsp_camera_group(self, camera_id, group_id):
        cam = self.get_rtsp_camera(camera_id)
        if not cam:
            return False
        if group_id is not None and not any(g["id"] == group_id for g in self.cfg.get("groups", [])):
            return False
        cam["group_id"] = group_id
        save_config(self.cfg)
        return True
