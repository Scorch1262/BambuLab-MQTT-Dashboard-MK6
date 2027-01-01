"""Kosten an Verlauf, Warteschlange und Standardteile anhaengen; Kosteneinstellungen."""

import math

from drucker_dashboard import costs
from drucker_dashboard.config import save_config
from drucker_dashboard.inventory.materials import MATERIAL_DB, _load_material_stock, _material_lock
from drucker_dashboard.stores.standard_parts import PARTS_KEY


def _positive(value, upper):
    """Zahl zwischen 0 und upper, None fuer leer; sonst ValueError."""
    if value is None or str(value).strip() == "":
        return None
    number = float(str(value).replace(",", "."))
    if not math.isfinite(number) or not 0 <= number <= upper:
        raise ValueError(value)
    return number


class CostsMixin:
    def _cost_of(self, store, key, entry, printer, stock):
        path, filename = store.get_job_file_path(key, entry.get("job_id"))
        return costs.job_cost(path, filename or "", printer, self.cfg, entry.get("duration_sec"), stock)

    def with_costs(self, store, key, entries, printer_id=None):
        with _material_lock:
            stock = costs.stock_prices(_load_material_stock(), MATERIAL_DB["lines"])
        out = []
        for entry in entries:
            source = printer_id or entry.get("source_printer_id")
            printer = self.get_printer_cfg(source) or {
                "type": entry.get("printer_type"),
                "bambu_family": entry.get("bambu_family"),
            }
            out.append(dict(entry, cost=self._cost_of(store, key, entry, printer, stock)))
        return out

    def parts_costs(self, parts):
        return self.with_costs(self.parts, PARTS_KEY, parts)

    def cost_settings(self):
        overrides = self.cfg.get("material_prices") or {}
        watts = self.cfg.get("power_watts") or {}
        materials = []
        for vendor, table in costs.PRICES["prices"].items():
            for material, row in table.items():
                materials.append(
                    {
                        "key": f"{vendor}/{material}",
                        "vendor": costs.VENDOR_LABELS.get(vendor, vendor),
                        "material": material,
                        "default": row["price"],
                        "note": row.get("note", ""),
                        "source": row.get("source", ""),
                        "price": overrides.get(f"{vendor}/{material}"),
                    }
                )
        printers = [
            {"id": p["id"], "name": p.get("name"), "default": costs.default_watts(p), "watts": watts.get(p["id"])}
            for p in self.cfg.get("printers", [])
        ]
        return {
            "energy_price_kwh": self.cfg.get("energy_price_kwh"),
            "stand": costs.PRICES.get("stand"),
            "materials": materials,
            "printers": printers,
        }

    def update_cost_settings(self, data):
        try:
            energy = _positive(data.get("energy_price_kwh"), 10)
            watts = {k: _positive(v, 5000) for k, v in dict(data.get("power_watts") or {}).items()}
            prices = {k: _positive(v, 10000) for k, v in dict(data.get("material_prices") or {}).items()}
        except (TypeError, ValueError):
            return False, "Bitte nur gueltige, nicht negative Zahlen eintragen."
        known = {f"{v}/{m}" for v, table in costs.PRICES["prices"].items() for m in table}
        ids = {p["id"] for p in self.cfg.get("printers", [])}
        self.cfg["energy_price_kwh"] = energy
        self.cfg["power_watts"] = {k: v for k, v in watts.items() if v and k in ids}
        self.cfg["material_prices"] = {k: v for k, v in prices.items() if v is not None and k in known}
        save_config(self.cfg)
        return True, None
