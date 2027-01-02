"""DashboardApp, Teil: Netzschalter."""

from drucker_dashboard.config import save_config
from drucker_dashboard.power import power_state


class DashboardAppPowerMixin:
    def set_power_config(self, printer_id, power):
        """Speichert (oder entfernt bei ``None``) den Netzschalter eines Druckers."""
        cfg = self.get_printer_cfg(printer_id)
        if cfg is None:
            return
        if power:
            cfg["power"] = power
        else:
            cfg.pop("power", None)
        save_config(self.cfg)

    def power_status(self, printer_cfg):
        """Angaben fuer die Kachel oder ``None``, wenn kein Schalter konfiguriert ist."""
        power = printer_cfg.get("power")
        if not power or not power.get("command_topic"):
            return None
        return {"state": power_state(power, self.extras.get_value(power.get("state_topic")))}

    def send_power_command(self, printer_id, action, confirmed=False):
        """Gibt (ok, fehlercode, fehlertext) zurueck."""
        cfg = self.get_printer_cfg(printer_id)
        power = (cfg or {}).get("power")
        if not power:
            return False, "not_configured", "Fuer diesen Drucker ist kein Netzschalter eingerichtet."
        if action == "off" and not confirmed and self.is_printer_busy(printer_id):
            return False, "printing", "Der Drucker arbeitet gerade."
        payload = power["payload_on"] if action == "on" else power["payload_off"]
        if not self.extras.is_connected() or not self.extras.send_command(
            ("power", printer_id), power["command_topic"], payload, power, qos=1
        ):
            return (
                False,
                "mqtt",
                ("Keine Verbindung zum MQTT-Broker - bitte unter Einstellungen > MQTT-Geraete pruefen."),
            )
        return True, None, None
