"""Netzschalter je Drucker: Einstellungen pruefen und Zustand auswerten.

Geschaltet wird ausschliesslich ueber eine MQTT-Nachricht an ein externes Geraet
(Steckdose, Relais) - und nur, wenn der Nutzer den Knopf drueckt.
"""

_MAX_LENGTH = 300
MAX_REPEAT = 20
MAX_LINKS = 10
DEFAULT_INTERVAL_MS = 500


def _clamp(value, low, high, default):
    try:
        return max(low, min(high, int(str(value).strip())))
    except ValueError:
        return default


def repeat_settings(data) -> dict:
    """Wie oft eine Schalt-Nachricht gesendet wird. Leer bei einmaligem Senden."""
    repeat = _clamp(data.get("repeat"), 1, MAX_REPEAT, 1)
    if repeat == 1:
        return {}
    return {"repeat": repeat, "interval_ms": _clamp(data.get("interval_ms"), 100, 10000, DEFAULT_INTERVAL_MS)}


def _clean_links(rows):
    """Weitere Nachrichten, die beim Schalten mitgesendet werden. Gibt (liste, fehlertext | None) zurueck."""
    links = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            return [], "Ungueltige Schalter-Einstellungen."
        link = {k: str(row.get(k) or "").strip()[:_MAX_LENGTH] for k in ("topic", "payload_on", "payload_off")}
        if not any(link.values()):
            continue
        if not link["topic"] or not (link["payload_on"] or link["payload_off"]):
            return [], "Netzschalter: Weitere Nachrichten brauchen ein Topic und eine Nachricht fuer Ein oder Aus."
        if "#" in link["topic"] or "+" in link["topic"]:
            return [], "Netzschalter: Topics duerfen keine Platzhalter (+ oder #) enthalten."
        links.append(link)
    if len(links) > MAX_LINKS:
        return [], f"Netzschalter: Hoechstens {MAX_LINKS} weitere Nachrichten."
    return links, None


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
    links, link_error = _clean_links(data.get("links"))
    if link_error:
        return None, link_error
    if not cfg["command_topic"]:
        if links:
            return None, "Netzschalter: Bitte auch das Topic zum Schalten angeben."
        return None, None
    if not cfg["payload_on"] or not cfg["payload_off"]:
        return None, "Netzschalter: Bitte die Nachricht fuer Ein und fuer Aus angeben."
    for key in ("command_topic", "state_topic"):
        if "#" in cfg[key] or "+" in cfg[key]:
            return None, "Netzschalter: Topics duerfen keine Platzhalter (+ oder #) enthalten."
    cfg.update(repeat_settings(data))
    if links:
        cfg["links"] = links
    return cfg, None


def state_topic(cfg):
    """Topic, aus dem der Zustand gelesen wird: das Status-Topic, sonst das Topic zum Schalten."""
    return cfg.get("state_topic") or cfg.get("command_topic")


def power_state(cfg, value):
    """ "on", "off" oder None (unbekannt) aus dem letzten Wert von ``state_topic(cfg)``."""
    if value is None:
        return None
    # Die Status-Werte gelten nur fuer ein eigenes Status-Topic
    own = bool(cfg.get("state_topic"))
    received = str(value).strip().casefold()
    if received == ((own and cfg.get("state_on")) or cfg["payload_on"]).casefold():
        return "on"
    if received == ((own and cfg.get("state_off")) or cfg["payload_off"]).casefold():
        return "off"
    return None
