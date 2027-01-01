"""Netzschalter je Drucker: Einstellungen pruefen und Zustand auswerten.

Geschaltet wird ausschliesslich ueber eine MQTT-Nachricht an ein externes Geraet
(Steckdose, Relais) - und nur, wenn der Nutzer den Knopf drueckt.
"""

_MAX_LENGTH = 300


def clean_power_config(data):
    """Prueft die Formulardaten. Gibt (einstellungen | None, fehlertext | None) zurueck;
    ``None`` als Einstellungen heisst: kein Schalter konfiguriert."""
    if data is None:
        return None, None
    if not isinstance(data, dict):
        return None, "Ungueltige Schalter-Einstellungen."
    cfg = {
        key: str(data.get(key) or "").strip()[:_MAX_LENGTH]
        for key in ("command_topic", "payload_on", "payload_off", "state_topic", "state_on", "state_off")
    }
    if not cfg["command_topic"]:
        return None, None
    if not cfg["payload_on"] or not cfg["payload_off"]:
        return None, "Netzschalter: Bitte die Nachricht fuer Ein und fuer Aus angeben."
    for key in ("command_topic", "state_topic"):
        if "#" in cfg[key] or "+" in cfg[key]:
            return None, "Netzschalter: Topics duerfen keine Platzhalter (+ oder #) enthalten."
    return cfg, None


def power_state(cfg, value):
    """ "on", "off" oder None (unbekannt) aus dem letzten Wert des Status-Topics."""
    if not cfg.get("state_topic") or value is None:
        return None
    received = str(value).strip().casefold()
    if received == (cfg.get("state_on") or cfg["payload_on"]).casefold():
        return "on"
    if received == (cfg.get("state_off") or cfg["payload_off"]).casefold():
        return "off"
    return None
