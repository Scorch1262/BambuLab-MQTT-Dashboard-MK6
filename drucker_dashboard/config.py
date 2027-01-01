"""Laden, Speichern und Pruefen der config.json."""

from typing import Optional
import json
import os
import re

from drucker_dashboard.constants import DEFAULT_CONFIG, PRINT_HISTORY_MAX_JOBS, SUPPORTED_LANGUAGES
from drucker_dashboard.paths import CONFIG_PATH, LOCK


CONFIG_WAS_FRESH = False  # True, wenn beim Start noch keine config.json existierte


def load_config() -> dict:
    global CONFIG_WAS_FRESH
    if not os.path.exists(CONFIG_PATH):
        # merken, dass config.json beim Start dieses Prozesses
        # noch nicht existierte - siehe CONFIG_WAS_FRESH/get_settings().
        CONFIG_WAS_FRESH = True
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    cfg.setdefault("server", DEFAULT_CONFIG["server"])
    cfg.setdefault("preform_server", DEFAULT_CONFIG["preform_server"])
    # ungueltiger/fehlender Sprachcode faellt defensiv auf Deutsch
    # zurueck (unveraendertes Verhalten fuer bestehende config.json-Dateien
    # ohne dieses Feld).
    if cfg.get("language") not in SUPPORTED_LANGUAGES:
        cfg["language"] = DEFAULT_CONFIG["language"]
    cfg.setdefault("history_max_jobs", DEFAULT_CONFIG["history_max_jobs"])
    cfg.setdefault("storage_dir", "")  # v2.32.0
    # Optionale Formlabs-Cloud-Zugangsdaten (Web API / Dashboard
    # Developer API, OAuth2 Client Credentials), siehe FormlabsCloudClient.
    fc = cfg.get("formlabs_cloud")
    if not isinstance(fc, dict):
        fc = {}
    fc.setdefault("client_id", "")
    fc.setdefault("client_secret", "")
    cfg["formlabs_cloud"] = fc
    pa = cfg.get("preform_autostart")  # v2.37.0
    if not isinstance(pa, dict):
        pa = {}
    pa.setdefault("enabled", False)
    pa.setdefault("exe", "")
    cfg["preform_autostart"] = pa
    cfg.setdefault("extras_mqtt", json.loads(json.dumps(DEFAULT_CONFIG["extras_mqtt"])))
    cfg.setdefault("groups", [])
    cfg.setdefault("rtsp_cameras", [])
    cfg.setdefault("standalone_extras", [])
    cfg.setdefault("printers", [])
    cfg.setdefault("farmbots", [])  # v2.6.0, siehe DashboardApp-Abschnitt "FarmBot"
    # Bestehende config.json-Dateien (vor Einfuehrung von Raeumen/
    # Reihenfolge) haben weder "group_id" noch "order" je Drucker/Gruppe/
    # Kamera - hier defensiv ergaenzt, damit aeltere Konfigurationen ohne
    # manuellen Eingriff weiterlaufen (additiv, wie im ganzen Projekt
    # ueblich). "order" wird anhand der bisherigen Listenreihenfolge in
    # config.json vergeben, damit sich an der bisher gezeigten Reihenfolge
    # durch das Update selbst nichts aendert.
    for idx, p in enumerate(cfg["printers"]):
        p.setdefault("extras", [])
        if p.get("type") == "bambu":
            p.setdefault("bambu_family", "x1")
        p.setdefault("group_id", None)
        p.setdefault("order", idx)
    for idx, g in enumerate(cfg["groups"]):
        g.setdefault("order", idx)
    for idx, c in enumerate(cfg["rtsp_cameras"]):
        c.setdefault("order", idx)
        # Anmeldedaten und Raum-Zuordnung - siehe add_rtsp_camera().
        c.setdefault("username", "")
        c.setdefault("password", "")
        c.setdefault("group_id", None)
    for idx, e in enumerate(cfg["standalone_extras"]):
        e.setdefault("order", idx)
        e.setdefault("group_id", None)
    # Siehe add_farmbot() fuer die Bedeutung der einzelnen Felder.
    for idx, fb in enumerate(cfg["farmbots"]):
        fb.setdefault("order", idx)
        fb.setdefault("enabled", True)
        fb.setdefault("name_suffix", "")
        fb.setdefault("manufacturer", "bambu")
        if fb["manufacturer"] == "bambu":
            fb.setdefault("bambu_family", "x1")
        fb.setdefault("work_start", "08:00")
        fb.setdefault("work_end", "18:00")
        fb.setdefault("max_queue_days", 3)
    return cfg


# Siehe README Abschnitt 3 und Kommentar bei PRINT_HISTORY_MAX_JOBS.
# "history_max_jobs" in config.json darf sein:
#   - eine positive ganze Zahl  -> genau dieses Limit je Drucker
#   - 0, null ODER der String "unendlich" (Gross-/Kleinschreibung egal)
#     -> KEIN Limit, der Verlauf waechst unbegrenzt (Nutzer ist dafuer
#     selbst verantwortlich, den Ordner "print_history/" im Auge zu
#     behalten - siehe README)
# Jeder andere Wert (negative Zahl, Text, der nicht "unendlich" ist, ...)
# gilt als ungueltig: faellt defensiv auf PRINT_HISTORY_MAX_JOBS zurueck,
# statt entweder zu raten oder den Verlauf kaputtzumachen - wird EINMALIG
# beim Start geloggt, damit ein Tippfehler in config.json auffaellt statt
# still ignoriert zu werden.
_history_max_jobs_warned = False


def _resolve_history_max_jobs(raw_value) -> Optional[int]:
    """Wandelt den rohen "history_max_jobs"-Wert aus config.json in ein
    fuer PrintHistoryStore nutzbares Ergebnis um: None bedeutet "kein
    Limit", eine positive Zahl das tatsaechliche Limit. Siehe
    Kommentarblock oberhalb dieser Funktion fuer die akzeptierten
    Werte."""
    global _history_max_jobs_warned
    if raw_value is None:
        return None
    if isinstance(raw_value, str) and raw_value.strip().lower() == "unendlich":
        return None
    if isinstance(raw_value, bool):
        pass  # bool ist in Python eine int-Unterklasse - bewusst wie unten als ungueltig behandeln
    elif isinstance(raw_value, int):
        if raw_value == 0:
            return None
        if raw_value > 0:
            return raw_value
    if not _history_max_jobs_warned:
        _history_max_jobs_warned = True
        print(
            f"[MK6] Warnung: 'history_max_jobs' in config.json hat einen "
            f"ungueltigen Wert ({raw_value!r}) - erwartet wird eine "
            f"positive ganze Zahl, 0, null oder der Text 'unendlich'. "
            f"Verwende stattdessen den Standardwert ({PRINT_HISTORY_MAX_JOBS})."
        )
    return PRINT_HISTORY_MAX_JOBS


def _valid_webcam_url(url: str) -> bool:
    """Leer oder http(s)/rtsp(s) - verhindert z. B. javascript:/file:-Ziele beim Weiterleiten."""
    u = (url or "").strip().lower()
    return not u or u.startswith(("http://", "https://", "rtsp://", "rtsps://"))


def _safe_seg(value) -> str:
    """Macht aus einer ID einen sicheren einzelnen Verzeichnisnamen (verhindert Pfad-Ausbruch
    wie "..", Schraegstriche oder Laufwerksangaben). Normale IDs (Hex/UUID) bleiben unveraendert."""
    s = re.sub(r"[^A-Za-z0-9_.-]", "_", str(value))[:80]
    return "_" if s in ("", ".", "..") or set(s) <= {"."} else s


def save_config(cfg: dict) -> None:
    # Atomar (Temp-Datei + os.replace) - ein Absturz/Stromausfall waehrend des Schreibens
    # hinterlaesst nie eine halbe config.json; Zugangsdaten nur fuer den Besitzer lesbar (best effort).
    with LOCK:
        tmp = CONFIG_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=4, ensure_ascii=False)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, CONFIG_PATH)
