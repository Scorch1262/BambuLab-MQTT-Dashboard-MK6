"""DashboardApp, Teil: Netzschalter."""

from drucker_dashboard.config import save_config
from drucker_dashboard.power import MAX_LINKS, power_state, state_topic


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
        return {"state": power_state(power, self.extras.get_value(state_topic(power)))}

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
        links = power.get("links") or []
        for index in range(MAX_LINKS):
            key = ("power", printer_id, index)
            link = links[index] if index < len(links) else {}
            message = link.get("payload_on" if action == "on" else "payload_off")
            if message:
                self.extras.send_command(key, link["topic"], message, power, qos=1)
            else:
                self.extras.cancel(key)  # keine alten Wiederholungen weiterlaufen lassen
        return True, None, None
