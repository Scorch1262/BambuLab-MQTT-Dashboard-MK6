"""Kamera-Streams (Bambu, RTSP/RTSPS) als MJPEG."""

import socket
import ssl
import struct
import subprocess
import threading
import urllib.parse


def _argb_to_css(hexval):
    if not hexval or len(hexval) < 6:
        return "#666666"
    return "#" + hexval[0:6]


# ----------------------------------------------------------------------
# Kamera-Stream (Bambu Lab lokaler Kamera-Feed, Port 6000)
# ----------------------------------------------------------------------
def bambu_mjpeg_generator(ip: str, access_code: str, port: int = 6000):
    ctx = ssl._create_unverified_context()
    raw_sock = socket.create_connection((ip, port), timeout=5)
    sock = ctx.wrap_socket(raw_sock)

    auth = bytearray()
    auth += struct.pack("<I", 0x40)
    auth += struct.pack("<I", 0x3000)
    auth += struct.pack("<I", 0)
    auth += struct.pack("<I", 0)
    user_bytes = b"bblp".ljust(32, b"\x00")
    code_bytes = access_code.encode("ascii").ljust(32, b"\x00")
    auth += user_bytes
    auth += code_bytes
    sock.write(auth)

    boundary = b"--frame"
    try:
        while True:
            header = _recv_exact(sock, 16)
            if header is None:
                break
            img_len = struct.unpack("<I", header[0:4])[0]
            payload_len = struct.unpack("<I", header[4:8])[0]
            if img_len == 0 or img_len > 5_000_000:
                break
            jpeg = _recv_exact(sock, img_len)
            if jpeg is None:
                break
            if payload_len > img_len:
                _recv_exact(sock, payload_len - img_len)
            yield (
                boundary + b"\r\n"
                b"Content-Type: image/jpeg\r\n"
                b"Content-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n"
            )
    finally:
        try:
            sock.close()
        except Exception:
            pass


def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        try:
            chunk = sock.recv(n - len(buf))
        except Exception:
            return None
        if not chunk:
            return None
        buf += chunk
    return buf


# ----------------------------------------------------------------------
# Kamera-Stream der X1/P1/P2/H2/X2-Serie (RTSPS, Port 322) - v2.2.22
#
# Anders als die A1-Familie (rohes MJPEG-ueber-TLS, Port 6000, siehe
# bambu_mjpeg_generator() oben) liefern alle anderen bekannten Bambu-
# Familien ihren Live-Kamera-Feed stattdessen als RTSPS-Stream (RTSP
# ueber TLS) auf Port 322 - siehe BAMBU_RTSPS_CAMERA_FAMILIES oben fuer
# die Quellenlage. Belege (mehrere unabhaengige Quellen, keine geratenen
# Werte):
#   - URL-Format "rtsps://bblp:<access_code>@<ip>:322/streaming/live/1"
#     (Benutzername "bblp" + Access Code als Passwort, wie beim
#     bestehenden MJPEG-Port-6000-Protokoll und beim FTPS-Upload) -
#     u. a. im Bambu-Forum-Thread "How to access camera on LAN ?
#     (firmware 01.06+)" von einem Nutzer per ffplay bestaetigt, sowie
#     identisch in der Referenzimplementierung "bambustudio_mcp"
#     (camera/stream.py, "rtsps://bblp:{access_code}@{host}:{port}/
#     streaming/live/1", Standardport 322).
#   - Vor dem eigentlichen Stream-Zugriff muss am Drucker ZUSAETZLICH
#     zum "Developer Mode" eine SEPARATE Einstellung aktiviert werden
#     ("LAN Only Liveview" bzw. "LAN Mode Liveview" je nach Firmware-
#     Uebersetzung, am Drucker-Display zu finden, NICHT identisch mit
#     dem vollen LAN-Only-Modus) - ohne diese Einstellung liefert der
#     MQTT-Report das Feld "ipcam.rtsp_url" als woertlichen String
#     "disable" statt einer echten URL. Dieses Verhalten ist in der
#     aktiv gepflegten Home-Assistant-Bambu-Lab-Integration
#     (greghesp/ha-bambulab, pybambu/models.py) exakt so implementiert
#     ("if self.rtsp_url == 'disable': ...") und wird hier genauso
#     ausgewertet (siehe _apply_print_report() und /camera/<printer_id>)
#     statt den rohen Verbindungsfehler von FFmpeg unkommentiert
#     durchzureichen.
#   - KORREKTUR einer frueheren, zu kurz gegriffenen Annahme dieses
#     Projekts: die H2-Serie braucht KEIN eigenes, undokumentiertes
#     Protokoll fuer die Kamera - sie nutzt denselben RTSPS-Mechanismus
#     wie X1/P1/P2 (siehe Kommentar bei BAMBU_RTSPS_CAMERA_FAMILIES).
#
# Technisch wird dafuer (anders als beim handgestrickten Parsing bei
# bambu_mjpeg_generator()) eine separate, extern mitgelieferte FFmpeg-
# Programmdatei als Subprozess gestartet (siehe _find_ffmpeg_binary()):
# FFmpeg uebernimmt Verbindungsaufbau, TLS-Handshake, RTSP-Signalisierung
# und - unabhaengig davon, ob der Drucker intern H.264, H.265 oder
# bereits MJPEG ueber RTSP sendet (nicht oeffentlich dokumentiert und
# fuer diese Implementierung auch nicht relevant, da FFmpeg jeden
# Eingabe-Codec automatisch erkennt/dekodiert) - die Neukodierung nach
# MJPEG fuer die Ausgabe. Ausgabeformat ist FFmpegs eingebauter
# "mpjpeg"-Muxer: er erzeugt direkt einen fertigen
# "multipart/x-mixed-replace"-Bytestrom (fester, im FFmpeg-Quellcode
# hart codierter Boundary-String "ffserver", siehe libavformat/mpjpeg.c)
# - die rohen Ausgabe-Bytes von FFmpeg koennen deshalb 1:1 als Flask-
# Response-Body durchgereicht werden, ganz ohne eigenes Frame-Parsing
# wie bei bambu_mjpeg_generator().
#
# "-rtsp_transport tcp": erzwingt TCP statt des RTSP-Standards UDP fuer
# die eigentliche Mediendaten-Uebertragung - in mehreren der oben
# genannten Quellen (u. a. "H2C RTSP for Camera?"-Thread: "ffplay with
# TCP transport successfully connected") ausdruecklich als notwendig
# fuer eine zuverlaessige Verbindung zu Bambu-Druckern genannt (UDP
# scheitert haeufig an lokalen Firewalls/NAT-internen Eigenheiten).
def _drain_ffmpeg_stderr(proc, log_label: str):
    """Liest die Standardfehlerausgabe des FFmpeg-Subprozesses fortlaufend
    in einem eigenen Thread mit und gibt jede Zeile ueber die Server-
    Konsole aus (Praefix "[MK6-FFMPEG]").

    ZWEI Gruende, warum das noetig ist (v2.2.23, nach einem Nutzerbericht
    "Kamera-Fenster laedt dauerhaft, weder Bild noch Fehlermeldung" fuer
    X1E/H2D Pro trotz aktivierter "LAN Only Liveview"):
      1. Diagnose: FFmpeg schreibt Verbindungs-/Protokollfehler nach
         stderr - ohne das mitzulesen, war bisher nicht erkennbar, WARUM
         FFmpeg haengt oder scheitert (reine Vermutung waere hier gegen
         die Projekt-Konvention).
      2. Ein bekanntes, von der Ursache unabhaengiges Python-
         subprocess-Problem: wird stderr=PIPE gesetzt, aber NIE gelesen
         (wie bisher), kann der interne Betriebssystem-Puffer dieser
         Pipe volllaufen (typischerweise bereits bei wenigen zehn KB) -
         FFmpeg blockiert dann beim naechsten Schreibversuch nach stderr
         UNBEGRENZT, komplett unabhaengig vom eigentlichen RTSPS-Problem.
         Das allein kann bereits ein "haengt fuer immer, ohne Fehler"-
         Bild erzeugen, wie vom Nutzer beschrieben."""
    try:
        for raw_line in iter(proc.stderr.readline, b""):
            line = raw_line.decode("utf-8", errors="ignore").rstrip()
            if line:
                print(f"[MK6-FFMPEG] ({log_label}): {line}")
    except Exception:
        pass


def bambu_rtsp_mjpeg_generator(ip: str, access_code: str, ffmpeg_path: str):
    rtsp_url = f"rtsps://bblp:{access_code}@{ip}:322/streaming/live/1"
    cmd = [
        ffmpeg_path,
        "-loglevel",
        "error",
        "-rtsp_transport",
        "tcp",
        # Socket-I/O-Timeout (Verbindungsaufbau UND Lesen) in
        # Mikrosekunden - OHNE dieses Limit kann FFmpeg bei einer nicht
        # zustande kommenden RTSPS-Verbindung unbegrenzt haengen bleiben
        # (vom Nutzer genau so beobachtet: "Kamera-Fenster laedt
        # dauerhaft, weder Bild noch Fehlermeldung"). Der Optionsname
        # "timeout" ist die seit FFmpeg 4.4 (2021) aktuelle Bezeichnung
        # fuer den RTSP-Demuxer (siehe ffmpeg-protocols(1)); die aeltere
        # Bezeichnung "stimeout" wurde seitdem entfernt, nicht nur
        # umbenannt - ein FFmpeg-Build aus GyanD/codexffmpeg (siehe
        # build-exe.yml) ist aktuell genug, um nur den neuen Namen zu
        # kennen. 15 Sekunden als grosszuegiger, aber endlicher Wert.
        "-timeout",
        "15000000",
        # Nutzer lieferte per [MK6-FFMPEG]-Mitschnitt (siehe
        # _drain_ffmpeg_stderr(), v2.2.23) den tatsaechlichen Fehler auf
        # echter X1E- UND H2D-Pro-Hardware: "[tls] Peer certificate
        # failed verification" -> "Error opening input: I/O error". Das
        # ist die eigentliche Ursache des in v2.2.22/23 beobachteten
        # Haengenbleibens, nicht (nur) das in v2.2.23 behobene stderr-
        # Deadlock-Risiko. Root Cause identifiziert (keine Vermutung,
        # klar belegt): FFmpeg 9.0 (das ueber GyanD/codexffmpeg bezogene,
        # zum Implementierungszeitpunkt aktuelle Release, siehe
        # build-exe.yml) hat den Standardwert der TLS-Zertifikatspruefung
        # ("tls_verify") von 0 (nicht pruefen) auf 1 (pruefen) umgestellt
        # - fuer die allermeisten TLS-Verbindungen (echte, von einer
        # oeffentlichen Zertifizierungsstelle signierte Zertifikate) eine
        # sinnvolle Verschaerfung, bricht hier aber die Verbindung zum
        # Drucker, der (wie bei der bestehenden FTPS-Datei-Uebertragung
        # und dem MJPEG-Port-6000-Protokoll auch) ein SELBSTSIGNIERTES
        # Zertifikat verwendet. Die aeltere FFmpeg-Generation, auf die
        # sich mehrere Forum-Berichte zur erfolgreichen RTSPS-Verbindung
        # Noch stuetzten (siehe docs/historie.md v2.2.22), hatte diesen
        # strengen Standardwert noch nicht - daher dort kein Problem.
        # "-tls_verify 0" deaktiviert die Pruefung wieder explizit, genau
        # wie es das bereits bestehende `ssl._create_unverified_context()`
        # fuer den A1-MJPEG-Port-6000- und den FTPS-Upload-Pfad in diesem
        # Projekt ebenfalls tut (gleiche Begruendung: Drucker im eigenen
        # LAN, kein oeffentliches Zertifikat zu erwarten).
        "-tls_verify",
        "0",
        "-i",
        rtsp_url,
        "-an",
        "-c:v",
        "mjpeg",
        "-q:v",
        "5",
        "-r",
        "10",
        # Siehe ausfuehrliche Begruendung weiter unten (direkt vor
        # dem JPEG-Marker-Parsing) - "image2pipe" statt des zuvor
        # verwendeten "mpjpeg"-Muxers, weil Letzterer kein browserkompat-
        # ibles Multipart-Format erzeugt (recherchiert, nicht vermutet:
        # siehe libavformat/mpjpeg.c).
        "-f",
        "image2pipe",
        "-",
    ]
    # Nutzer meldete nach v2.2.24 weiterhin keine Anzeige - diesmal
    # aber OHNE JEDE [MK6-FFMPEG]-Zeile in der Konsole (nur die normalen
    # Zugriffsprotokoll-Zeilen von Flask/Werkzeug). Das ist diagnostisch
    # wichtig: entweder haengt bereits der Start des FFmpeg-Subprozesses
    # selbst (Popen() kehrt nie zurueck - denkbar z. B. durch Antivirus-/
    # Windows-Defender-Pruefung einer frisch heruntergeladenen, unsignierten
    # ffmpeg.exe beim allerersten Ausfuehren, siehe dieselbe Problematik
    # bei FtpsUploadHelper.exe weiter oben in dieser Datei), oder FFmpeg
    # laeuft, haengt aber in einer Phase, die weder "-loglevel error"
    # noch die bisherige "-timeout"-Option abdecken. Ohne weitere, hier
    # bewusst NICHT geratene Protokolldetails sind explizite Logzeilen VOR
    # und NACH dem Start der einzige Weg, diese beiden Faelle sauber
    # auseinanderzuhalten - gleichzeitig wird ein evtl. Fehler beim Start
    # selbst (z. B. "nicht ausfuehrbar") jetzt abgefangen und sichtbar
    # gemacht statt (wie zuvor) unbemerkt im Generator unterzugehen: ein
    # Python-Generator fuehrt seinen Code erst bei der ERSTEN Iteration
    # aus, die bei einer Flask-Streaming-Response ERST beim Senden des
    # Response-Bodys erfolgt - zu diesem Zeitpunkt sind Status/Header
    # (200) laengst verschickt, das umgebende try/except in
    # /camera/<printer_id> kann einen hier auftretenden Fehler also gar
    # nicht mehr abfangen (greift nur fuer Fehler VOR dem ersten Yield-
    # Aufruf, siehe bereits bestehende, identische Einschraenkung bei
    # bambu_mjpeg_generator()).
    print(f"[MK6-FFMPEG] (Drucker-IP {ip}): Starte FFmpeg-Prozess fuer RTSPS-Kamera-Stream...")
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception as e:
        print(f"[MK6-FFMPEG] (Drucker-IP {ip}): FEHLER beim Start von FFmpeg: {e!r} (Pfad: {ffmpeg_path!r})")
        return
    print(f"[MK6-FFMPEG] (Drucker-IP {ip}): FFmpeg-Prozess gestartet (PID {proc.pid}).")
    stderr_thread = threading.Thread(target=_drain_ffmpeg_stderr, args=(proc, f"Drucker-IP {ip}"), daemon=True)
    stderr_thread.start()
    # Nutzer berichtete nach v2.2.25 (mit umfangreicher Diagnose-
    # Protokollierung) folgenden, schrittweise eingegrenzten Befund: FFmpeg
    # startet erfolgreich (PID bestaetigt), verbindet sich zum Drucker
    # (TLS/RTSP erfolgreich, keine Fehler), decodiert und re-encodiert den
    # H.264-Stream fehlerfrei zu MJPEG - ALLE folgenden, vom Nutzer auf
    # unsere Bitte hin durchgefuehrten Tests ergaben einwandfreie Bilder:
    #   1. Einzelbild per "-frames:v 1" direkt als JPG gespeichert: gut.
    #   2. Fortlaufende Aufnahme als einzelne JPG-Dateien (kein mpjpeg-
    #      Container): alle 104 Bilder gut.
    #   3. Fortlaufende Aufnahme MIT "-f mpjpeg" in eine Datei geschrieben,
    #      anschliessend mit FFmpeg selbst wieder in Einzelbilder zerlegt:
    #      alle Bilder gut (Dateigroesse ca. 90 MB fuer 10-15s, unauffaellig).
    #   4. Der tatsaechliche HTTP-Response des LAUFENDEN Flask-Servers
    #      wurde per "curl" (am Browser vorbei) 10 Sekunden lang in eine
    #      Datei aufgezeichnet (27,9 MB) und ebenfalls wieder in Einzel-
    #      bilder zerlegt: ebenfalls alle gut.
    #   Nur die Anzeige im Browser selbst (Chrome UND Firefox, sowohl ueber
    #   das Dashboard als auch per direktem URL-Aufruf) blieb durchgehend
    #   schwarz, ohne jede Fehlermeldung.
    # Das grenzt die Ursache zweifelsfrei auf das Byte-Format des von
    # FFmpeg per "-f mpjpeg" erzeugten Multipart-Streams selbst ein - nicht
    # auf Verbindung, Decoding, Flask-Uebertragung oder Pufferung. Recherche
    # im FFmpeg-Quellcode (libavformat/mpjpeg.c) bestaetigt den Grund: Der
    # mpjpeg-Muxer schreibt pro Bild exakt
    #     --ffserver\n Content-type: image/jpeg\n\n <JPEG-Daten> \n--ffserver\n
    # - also OHNE "Content-Length"-Header und nur mit "\n" (LF) statt dem
    # fuer HTTP-/MIME-Multipart (RFC 2046) eigentlich vorgeschriebenen
    # "\r\n" (CRLF) als Zeilenende. FFmpeg selbst kann diese Daten beim
    # erneuten Einlesen trotzdem korrekt interpretieren, weil sein eigener
    # Demuxer die JPEG-Bilder anhand ihrer binaeren Start-/Endmarker (siehe
    # unten) erkennt, unabhaengig von der Boundary-Textformatierung - genau
    # deshalb waren alle vier oben genannten FFmpeg-eigenen Tests
    # erfolgreich. Der strikte "multipart/x-mixed-replace"-Parser der
    # Browser fuer <img>-Tags verlangt dagegen eine korrekt begrenzte
    # Boundary/Header-Struktur und kann die Bildgrenzen in diesem Format
    # offenbar nicht zuverlaessig erkennen, was zu einem dauerhaft leeren/
    # schwarzen Bild ohne jede Fehlermeldung fuehrt - exakt das beobachtete
    # Verhalten.
    #
    # Die bereits bestehende, nachweislich funktionierende A1-Kamera
    # (bambu_mjpeg_generator() weiter oben) umgeht dieses Problem, indem
    # sie das Multipart-Format selbst erzeugt: boundary "--frame", CRLF-
    # Zeilenenden und ein expliziter "Content-Length"-Header pro Bild.
    # Fuer den RTSPS-Pfad bauen wir jetzt denselben, bereits bewaehrten
    # Mechanismus nach: FFmpeg liefert ueber den Standard-Muxer
    # "image2pipe" (siehe Kommandozeile oben) nur noch die rohen JPEG-
    # Bilddaten hintereinander, ohne jegliches Text-Wrapping. Wir trennen
    # diese Bilder anhand der im JPEG-Format fest definierten (nicht
    # geratenen) binaeren Marker auf: jedes JPEG beginnt mit dem SOI-Marker
    # 0xFFD8 ("Start of Image") und endet mit dem EOI-Marker 0xFFD9 ("End
    # of Image"). Mit diesen eindeutigen Grenzen verpacken wir jedes Bild
    # exakt wie bei der A1-Kamera erneut in ein korrektes Multipart-Format.
    SOI_MARKER = b"\xff\xd8"
    EOI_MARKER = b"\xff\xd9"
    MAX_FRAME_BUFFER_BYTES = (
        10_000_000  # Sicherheitsgrenze gegen unbegrenztes Wachstum bei kaputten/fehlenden Endmarkern
    )
    buf = bytearray()
    try:
        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                exit_code = proc.poll()
                print(f"[MK6-FFMPEG] (Drucker-IP {ip}): Stream beendet (FFmpeg-Exitcode: {exit_code!r}).")
                break
            buf += chunk
            while True:
                start = buf.find(SOI_MARKER)
                if start == -1:
                    # Kein Bildanfang im Puffer - bis auf das letzte Byte
                    # verwerfen (falls der Marker genau an der Grenze
                    # zweier FFmpeg-Lesevorgaenge zerschnitten wurde).
                    if len(buf) > 1:
                        del buf[:-1]
                    break
                if start > 0:
                    del buf[:start]
                end = buf.find(EOI_MARKER, 2)
                if end == -1:
                    if len(buf) > MAX_FRAME_BUFFER_BYTES:
                        print(
                            f"[MK6-FFMPEG] (Drucker-IP {ip}): Puffer ohne "
                            f"JPEG-Endmarker ueber {MAX_FRAME_BUFFER_BYTES} "
                            f"Bytes gewachsen - verwerfe Puffer."
                        )
                        del buf[:]
                    break
                frame = bytes(buf[: end + 2])
                del buf[: end + 2]
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Content-Length: " + str(len(frame)).encode() + b"\r\n\r\n" + frame + b"\r\n"
                )
    except Exception as e:
        print(f"[MK6-FFMPEG] (Drucker-IP {ip}): FEHLER waehrend des Streamens: {e!r}")
    finally:
        # Verhindert, dass bei einem Browser-Tab-Wechsel/Schliessen des
        # Kamera-Fensters der FFmpeg-Subprozess (und damit die
        # RTSPS-Verbindung zum Drucker) unbemerkt weiterlaeuft - Flask
        # ruft den finally-Block eines Response-Generators zuverlaessig
        # auf, sobald die Verbindung zum Browser endet (auch bei
        # abgebrochener Uebertragung).
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.stdout.close()
        except Exception:
            pass
        try:
            proc.stderr.close()
        except Exception:
            pass


# Baut Benutzername/Passwort (getrennt in config.json gespeichert,
# siehe DashboardApp.add_rtsp_camera()) in die vom Nutzer hinterlegte
# RTSP(S)-URL ein, statt den Nutzer zu zwingen, sie selbst als
# "rtsp://user:pass@host:port/pfad" von Hand zusammenzusetzen - das
# scheitert bei Sonderzeichen im Passwort (z. B. "@", ":" oder "/"), die
# in dieser Position per RFC 3986 prozentkodiert werden muessten.
# urllib.parse.quote() uebernimmt genau das. Ist weder Benutzername noch
# Passwort gesetzt, bleibt die URL unveraendert (deckt weiterhin den
# Fall ab, dass der Nutzer die Zugangsdaten - wie vor v2.4.0 einzig
# moeglich - bereits selbst in die URL eingebaut hat). Sind sie gesetzt,
# ersetzen sie etwaige bereits in der URL enthaltene Zugangsdaten
# vollstaendig (eindeutiger Vorrang, keine Vermischung zweier Quellen).
def build_rtsp_url_with_auth(url: str, username: str, password: str) -> str:
    if not username and not password:
        return url
    parsed = urllib.parse.urlsplit(url)
    user_enc = urllib.parse.quote(username or "", safe="")
    pass_enc = urllib.parse.quote(password or "", safe="")
    credentials = user_enc + (":" + pass_enc if pass_enc else "")
    host = parsed.hostname or ""
    # IPv6-Hosts muessen in der Netloc wieder in eckige Klammern
    # gefasst werden (urlsplit().hostname liefert sie OHNE Klammern
    # zurueck) - siehe RFC 3986 Abschnitt 3.2.2. Bambu/IP-Kameras im LAN
    # nutzen praktisch immer IPv4, das wird hier defensiv trotzdem korrekt
    # behandelt statt nur fuer IPv4 anzunehmen.
    if host and ":" in host:
        host = f"[{host}]"
    netloc = host + (f":{parsed.port}" if parsed.port else "")
    new_netloc = f"{credentials}@{netloc}" if credentials else netloc
    return urllib.parse.urlunsplit((parsed.scheme, new_netloc, parsed.path, parsed.query, parsed.fragment))


# Frei konfigurierbare, vom Drucker UNABHAENGIGE RTSP(S)-Kamera
# (z. B. eine Raumuebersichtskamera, siehe DashboardApp.add_rtsp_camera()).
# Bewusst eine EIGENSTAENDIGE Funktion statt einer Umbau/Parametrisierung
# von bambu_rtsp_mjpeg_generator() oben: Letztere ist auf echter X1E-/H2D-
# Pro-Hardware ausfuehrlich diagnostiziert und bestaetigt funktionsfaehig
# (siehe deren Kommentarblock) - additiv bleiben heisst hier, den bereits
# bewiesenen Pfad nicht anzufassen, auch wenn das etwas Code verdoppelt.
# Die FFmpeg-Kommandozeile und das JPEG-Marker-basierte Neuverpacken ins
# bewaehrte "--frame"-Multipart-Format (siehe ausfuehrliche Begruendung
# oben bei bambu_rtsp_mjpeg_generator()) sind identisch; einziger
# fachlicher Unterschied: die URL kommt hier bereits vollstaendig vom
# Nutzer (kein fest zusammengebautes "rtsps://bblp:<code>@<ip>:322/...")
# und "-tls_verify 0" wird nur bei "rtsps://"-URLs gesetzt (die Option
# existiert fuer reines "rtsp://" nicht/ist dort bedeutungslos, siehe
# ffmpeg-protocols(1): "tls_verify" gehoert zum TLS-Transport).
def generic_rtsp_mjpeg_generator(rtsp_url: str, ffmpeg_path: str, label: str):
    cmd = [
        ffmpeg_path,
        "-loglevel",
        "error",
        "-rtsp_transport",
        "tcp",
        "-timeout",
        "15000000",
    ]
    if rtsp_url.strip().lower().startswith("rtsps://"):
        cmd += ["-tls_verify", "0"]
    cmd += [
        "-i",
        rtsp_url,
        "-an",
        "-c:v",
        "mjpeg",
        "-q:v",
        "5",
        "-r",
        "10",
        "-f",
        "image2pipe",
        "-",
    ]
    print(f"[MK6-FFMPEG] (Kamera '{label}'): Starte FFmpeg-Prozess fuer RTSP-Kamera-Stream...")
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception as e:
        print(f"[MK6-FFMPEG] (Kamera '{label}'): FEHLER beim Start von FFmpeg: {e!r} (Pfad: {ffmpeg_path!r})")
        return
    print(f"[MK6-FFMPEG] (Kamera '{label}'): FFmpeg-Prozess gestartet (PID {proc.pid}).")
    stderr_thread = threading.Thread(target=_drain_ffmpeg_stderr, args=(proc, f"Kamera '{label}'"), daemon=True)
    stderr_thread.start()
    SOI_MARKER = b"\xff\xd8"
    EOI_MARKER = b"\xff\xd9"
    MAX_FRAME_BUFFER_BYTES = 10_000_000
    buf = bytearray()
    try:
        while True:
            chunk = proc.stdout.read(4096)
            if not chunk:
                exit_code = proc.poll()
                print(f"[MK6-FFMPEG] (Kamera '{label}'): Stream beendet (FFmpeg-Exitcode: {exit_code!r}).")
                break
            buf += chunk
            while True:
                start = buf.find(SOI_MARKER)
                if start == -1:
                    if len(buf) > 1:
                        del buf[:-1]
                    break
                if start > 0:
                    del buf[:start]
                end = buf.find(EOI_MARKER, 2)
                if end == -1:
                    if len(buf) > MAX_FRAME_BUFFER_BYTES:
                        print(
                            f"[MK6-FFMPEG] (Kamera '{label}'): Puffer ohne "
                            f"JPEG-Endmarker ueber {MAX_FRAME_BUFFER_BYTES} "
                            f"Bytes gewachsen - verwerfe Puffer."
                        )
                        del buf[:]
                    break
                frame = bytes(buf[: end + 2])
                del buf[: end + 2]
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Content-Length: " + str(len(frame)).encode() + b"\r\n\r\n" + frame + b"\r\n"
                )
    except Exception as e:
        print(f"[MK6-FFMPEG] (Kamera '{label}'): FEHLER waehrend des Streamens: {e!r}")
    finally:
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.stdout.close()
        except Exception:
            pass
        try:
            proc.stderr.close()
        except Exception:
            pass
