"""FTPS-Upload zu Bambu-Lab-Druckern (implizites TLS, Sitzungs-Wiederverwendung)."""

import ftplib
import json
import os
import ssl


def _run_ftps_upload_worker(argv):
    """Wird ausgefuehrt, wenn die exe/das Skript mit dem Sentinel-
    Argument "--ftps-upload-worker" gestartet wird (siehe Abzweig ganz
    oben im Programm, VOR jeglicher Flask-/MQTT-/DashboardApp-
    Initialisierung). Fuehrt AUSSCHLIESSLICH den FTPS-Upload durch -
    keine Drucker-Verbindungen, kein Flask, kein MQTT - und meldet
    Fortschritt/Ergebnis als einzelne JSON-Zeilen auf stdout, dann
    beendet sich der Prozess. Aufgerufen von
    PrinterConnection._ftps_upload_once() im Hauptprozess ueber
    subprocess.Popen() - siehe dortiger Kommentar fuer die Begruendung
    (Ressourcen-/Scheduling-Konkurrenz mit dem MQTT-Thread im
    Hauptprozess, wenn der Upload dort als Thread liefe). Nur der
    Fallback-Pfad, falls die separate FtpsUploadHelper-exe nicht
    gefunden wird - siehe _find_ftps_upload_helper()."""
    if len(argv) not in (4, 5):
        print(json.dumps({"type": "error", "message": "Falsche Anzahl Argumente fuer --ftps-upload-worker"}))
        return
    ip, access_code, local_path, remote_name = argv[:4]
    profile_name = argv[4] if len(argv) >= 5 and argv[4] in FTPS_PROFILES else "x1"
    profile = FTPS_PROFILES[profile_name]

    ctx = _build_ftps_context(profile)

    try:
        total_size = os.path.getsize(local_path)
    except OSError as e:
        print(json.dumps({"type": "error", "message": f"Datei nicht lesbar: {e}", "sent": 0, "total": 0}), flush=True)
        return

    sent = 0
    last_pct = -1

    def _progress_cb(block):
        nonlocal sent, last_pct
        sent += len(block)
        pct = int(sent * 100 / total_size) if total_size else 100
        if pct != last_pct:
            last_pct = pct
            print(json.dumps({"type": "progress", "sent": sent, "total": total_size}), flush=True)

    try:
        ftp = ImplicitFtpTls(context=ctx, reuse_session=profile["reuse_session"])
        # WICHTIG: Timeout erhoeht (25s -> 120s) - siehe
        # ausfuehrliche Begruendung im identischen Kommentar in
        # ftps_upload_helper.py (dort die primaer verwendete
        # Implementierung; dieser Pfad ist nur der Fallback).
        ftp.connect(ip, 990, timeout=120)
        ftp.login("bblp", access_code)
        ftp.prot_p()
        ftp.set_pasv(True)
        # Identische Diagnose wie in ftps_upload_helper.py (dort
        # die primaer verwendete Implementierung) - siehe Kommentar dort
        # fuer die Begruendung. Dieser Pfad ist nur der Selbstaufruf-
        # Fallback, falls die Helfer-exe nicht gefunden wird.
        try:
            listing = ftp.nlst()
            print(
                json.dumps(
                    {
                        "type": "diag",
                        "message": f"FTPS-Verzeichnis vor Upload (NLST): {listing}",
                    }
                ),
                flush=True,
            )
        except Exception as e:
            print(
                json.dumps(
                    {
                        "type": "diag",
                        "message": f"FTPS-Verzeichnislisting nicht moeglich: {e}",
                    }
                ),
                flush=True,
            )
        with open(local_path, "rb") as f:
            if profile["skip_unwrap"]:
                _storbinary_no_unwrap(ftp, f"STOR {remote_name}", f, blocksize=8192, callback=_progress_cb)
            else:
                ftp.storbinary(f"STOR {remote_name}", f, blocksize=8192, callback=_progress_cb)
        try:
            ftp.quit()
        except Exception:
            try:
                ftp.close()
            except Exception:
                pass
        print(json.dumps({"type": "done", "sent": sent, "total": total_size}), flush=True)
    except Exception as e:
        print(json.dumps({"type": "error", "message": str(e), "sent": sent, "total": total_size}), flush=True)


class ImplicitFtpTls(ftplib.FTP_TLS):
    """ftplib.FTP_TLS kann von Haus aus nur explizites TLS (AUTH TLS).
    Bambu-Drucker verlangen auf Port 990 IMPLIZITES TLS (die Verbindung
    ist von Anfang an TLS-verschluesselt, kein AUTH-Kommando). Diese
    Subklasse wrappt den Socket direkt beim Verbindungsaufbau - dafuer
    zwingend noetig.

    WICHTIG (v1.5.8 - Profile statt Einzelschalter): Die X1-Serie
    (X1C/X1E, bestaetigt funktionsfaehig) und der A1 Mini (bestaetigt
    NICHT funktionsfaehig mit den bisherigen Einstellungen) brauchen
    unterschiedliche TLS-Konfigurationen. Ein isolierter Test von nur
    `reuse_session` hat gezeigt: Der A1-Mini-Timeout nach 100%
    uebertragener Bytes tritt UNABHAENGIG von `reuse_session` auf (mit
    UND ohne identisch) - die eigentliche Ursache lag also woanders.
    Beim Vergleich mit der zuletzt beim Nutzer bestaetigt funktionierenden
    Version fiel auf: dort war KEIN TLS-Versions-Deckel aktiv
    (`ctx.maximum_version` wurde erst spaeter, in v1.5.0 fuer die
    X1-Serie, wieder eingefuehrt) - TLS durfte sich frei aushandeln
    (typischerweise TLS 1.3). Deshalb jetzt zwei vollstaendige,
    benannte Profile statt einzelner Schalter (siehe `PROFILES` und
    `_ftps_upload()` fuer die Alternierung ueber die 3 Upload-Versuche):
      - "x1": TLS gedeckelt auf Version 1.2 + Sitzungs-Wiederverwendung
        fuer die Datenverbindung (X1-Serie/vsftpd braucht beides)
      - "a1": KEIN TLS-Versions-Deckel (freie Aushandlung) + KEINE
        Sitzungs-Wiederverwendung (entspricht dem zuletzt beim A1 Mini
        bestaetigt funktionierenden Verhalten aus v1.4.5)"""

    def __init__(self, *args, reuse_session: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        self._sock = None
        self._reuse_session = reuse_session

    @property
    def sock(self):
        return self._sock

    @sock.setter
    def sock(self, value):
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value)
        self._sock = value

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            if self._reuse_session:
                conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
            else:
                conn = self.context.wrap_socket(conn, server_hostname=self.host)
        return conn, size


# Vollstaendige, benannte Verbindungsprofile fuer den FTPS-Upload -
# siehe Klassen-Docstring von ImplicitFtpTls oben fuer die Begruendung.
# Werden sowohl vom Sentinel-Fallback (_run_ftps_upload_worker()) als
# auch als Referenz fuer die an die separate Helfer-exe uebergebenen
# Profilnamen genutzt (siehe _ftps_upload()/_ftps_upload_once()).
# WICHTIG: "a1" bekommt zusaetzlich "skip_unwrap": True - siehe
# ausfuehrliche Begruendung im identischen Kommentar in
# ftps_upload_helper.py (dort die primaer verwendete Implementierung).
FTPS_PROFILES = {
    "x1": {"cap_tls12": True, "reuse_session": True, "skip_unwrap": False},
    "a1": {"cap_tls12": False, "reuse_session": False, "skip_unwrap": True},
}


# WICHTIG: Bildet die beim Anlegen eines Druckers gewaehlte
# Druckerfamilie ("x1"/"a1"/"h2"/"p1"/"p2"/"x2", siehe DashboardApp.
# add_printer()) auf ein tatsaechliches FTPS-Verbindungsprofil aus
# FTPS_PROFILES ab. Fuer H2 (H2S/H2D/H2D Pro/H2C, ergaenzt in v1.6.7)
# sowie P1 (P1P/P1S), P2 (P2S) und X2 (X2D, ergaenzt in v1.6.8) liegen
# noch KEINE eigenen Erkenntnisse zum FTPS-Verhalten vor - sie nutzen
# deshalb vorerst mangels anderer Informationen dasselbe Profil wie die
# X1-Serie:
#   - P1-Serie: laut Bambu-eigener Ankündigung technisch direkt vom X1
#     abgeleitet ("retained the core technology" der X1, nur guenstigere
#     Hardware/weniger Sensorik) - von den hier ergaenzten Familien am
#     ehesten tatsaechlich mit dem X1-Profil identisch.
#   - X2-Serie (X2D): offizieller Nachfolger der (im Maerz 2026
#     eingestellten) X1C/X1E-Modelle - ebenfalls vollwertige Linux-
#     Basis zu erwarten.
#   - P2-Serie (P2S): Nachfolger der P1-Serie, "combines the ...
#     P1-Series with next-generation technologies from the H2D/H2S" -
#     technische Abstammung nicht ganz eindeutig, aber ebenfalls eher
#     mit der X1-Serie als mit der leichtgewichtigeren A1-Serie
#     vergleichbar.
# Stellt sich das fuer eine dieser Familien als falsch heraus, genuegt
# es, hier den jeweiligen Eintrag zu aendern (ggf. mit einem eigenen,
# neuen Profil in FTPS_PROFILES, falls weder "x1" noch "a1" passen).
BAMBU_FAMILY_TO_FTPS_PROFILE = {
    "x1": "x1",
    "a1": "a1",
    "h2": "x1",  # vorlaeufig, siehe Kommentar oben
    "p1": "x1",  # vorlaeufig, siehe Kommentar oben
    "p2": "x1",  # vorlaeufig, siehe Kommentar oben
    "x2": "x1",  # vorlaeufig, siehe Kommentar oben
    # A2L (offener A-Serien-Drucker, Nachfolger-Generation des A1). Keine eigenen
    # FTPS-Erkenntnisse: startet mit dem A1-Profil, Versuch 2 nutzt automatisch das X1-Profil.
    "a2": "a1",
    # H3C/P3C (Swaptek-Werkzeugwechsler, Nov. 2026) - keine eigenen FTPS-Erkenntnisse:
    # Start mit dem X1-Profil, Versuch 2 wechselt automatisch auf das A1-Profil.
    "h3": "x1",
    "p3": "x1",
}


# Welche Bambu-Familien ihren Kamera-Stream ueber RTSPS (Port
# 322, statt des rohen MJPEG-ueber-TLS-Protokolls auf Port 6000) liefern -
# siehe bambu_rtsp_mjpeg_generator() und /camera/<printer_id> unten fuer
# die vollstaendige Quellenlage. NUR "a1" bleibt aussen vor (nutzt
# weiterhin bambu_mjpeg_generator() auf Port 6000, seit MK5 bestaetigt
# funktionierend). Alle anderen bekannten Familien - X1/P1/P2 UND,
# entgegen einer frueheren, ZU KURZ GEGRIFFENEN Einschaetzung in dieser
# Codebasis, auch die H2-Serie (und vermutlich X2D) - verwenden laut
# mehreren unabhaengigen Quellen (Bambu-Forum-Thread "H2C RTSP for
# Camera?": ein Nutzer bestaetigt RTSPS-Verbindung auf einem H2C nach
# Aktivieren der separaten Druckereinstellung "LAN Only Liveview"/"LAN
# Mode Liveview"; ebenso Bambu-Forum "P2S: Lan Only Liveview while in
# Cloud Mode?") DIESELBE RTSPS-Methode wie X1/P1. Die in einer frueheren
# Recherche dieses Projekts vermutete eigene, undokumentierte
# "BRTC"-Kameraprotokoll fuer die H2-Serie beruhte auf einer Verwechslung:
# das beobachtete "brtc://emmc/..." aus dem project_file-Kommando (siehe
# docs/historie.md v2.2.20/21) ist ein DATEISPEICHER-Schema fuer den
# Druckstart, hat mit dem Kamera-Stream nichts zu tun - fuer Kamera
# nutzt auch die H2-Serie denselben "ipcam"-Mechanismus.
BAMBU_RTSPS_CAMERA_FAMILIES = {"x1", "p2", "h2", "x2"}


# Familien, deren Kameraprotokoll nicht belegt ist: RTSPS, falls der Drucker eine rtsp(s)-URL
# meldet, sonst MJPEG (Port 6000). P1P/P1S haben keinen RTSPS-Dienst und melden keine URL.
BAMBU_ADAPTIVE_CAMERA_FAMILIES = {"a2", "h3", "p3", "p1"}


def _build_ftps_context(profile: dict):
    ctx = ssl._create_unverified_context()
    ctx.options |= getattr(ssl, "OP_IGNORE_UNEXPECTED_EOF", 0)
    if profile["cap_tls12"]:
        try:
            ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        except (AttributeError, ValueError):
            pass
    return ctx


def _storbinary_no_unwrap(ftp, cmd, fp, blocksize=8192, callback=None):
    """Wie ftplib.FTP.storbinary(), aber bewusst OHNE den abschliessenden
    Aufruf von conn.unwrap() bei TLS-Datenverbindungen - siehe
    ausfuehrliche Begruendung beim FTPS_PROFILES-Dict oben."""
    ftp.voidcmd("TYPE I")
    with ftp.transfercmd(cmd) as conn:
        while True:
            buf = fp.read(blocksize)
            if not buf:
                break
            conn.sendall(buf)
            if callback:
                callback(buf)
        # WICHTIG: bewusst KEIN conn.unwrap() hier.
    return ftp.voidresp()
