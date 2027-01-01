"""Ablage der Standardteile."""

import json
import os

from drucker_dashboard.stores.queue import PrintQueueStore


# ----------------------------------------------------------------------
# Standardteile - dauerhaft markierte Druckdateien (ohne
# Maximalanzahl) in eigener Ablage "standard_parts/", optional zu
# Projekten gruppiert. Technisch eine PrintQueueStore-Instanz mit festem
# Schluessel (gleiche Datei-/Vorschaubild-/Dauer-Logik) plus
# Zusatzfeldern pro Eintrag und einer groups.json.
# ----------------------------------------------------------------------
PARTS_KEY = "all"


PARTS_GROUP_COLORS = ["#ff9442", "#4fa8ff", "#5ad17a", "#d46bff", "#ffd24a", "#ff6b81", "#3fd9c8", "#a3b1ff"]


class StandardPartsStore(PrintQueueStore):
    def __init__(self):
        super().__init__(root="standard_parts")

    def _groups_path(self):
        return os.path.join(self.dir_for(PARTS_KEY), "groups.json")

    def load_groups(self):
        try:
            with open(self._groups_path(), "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def save_groups(self, groups):
        path = self._groups_path()
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(groups, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)

    def patch_entry(self, job_id, **fields):
        with self._lock:
            entries = self._load_index(PARTS_KEY)
            hit = None
            for e in entries:
                if e.get("job_id") == job_id:
                    e.update(fields)
                    hit = e
                    break
            if hit is None:
                return None
            self._save_index(PARTS_KEY, entries)
            return hit
