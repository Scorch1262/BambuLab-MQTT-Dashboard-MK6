"""Bambu-Lab-Anbindung, Teil: printing."""

import json
import re
import os
import paho.mqtt.client as mqtt
import subprocess
import sys
import time

from drucker_dashboard.gcode.targets import BAMBU_OPEN_FRAME_FAMILIES
from drucker_dashboard.paths import _find_ftps_upload_helper, program_dir
from drucker_dashboard.printers.bambu.filament import (
    _bambu_plate_number,
    _find_matching_tray,
    _flat_index_to_ams_pair,
    _normalize_hex,
    _parse_3mf_filaments,
    _slot_to_flat_index,
)
from drucker_dashboard.printers.bambu.ftps import BAMBU_FAMILY_TO_FTPS_PROFILE


class PrinterConnectionPrintingMixin:
    # ------------------------------------------------------------------
    # Druckauftrag per Drag & Drop senden
    #
    # Bambu-Drucker haben keine REST-Upload-API. Der Ablauf ist:
    #   1. Datei per FTPS (Port 990, IMPLIZITES TLS - nicht das normale
    #      "AUTH TLS", siehe ImplicitFtpTls unten) auf den Drucker
    #      hochladen. Login: Benutzer "bblp", Passwort = Access Code.
    #   2. Ueber den bereits bestehenden MQTT-Kanal ein "project_file"-
    #      Kommando senden, das auf die hochgeladene Datei zeigt.
    #
    # Quelle/Recherche (siehe docs/historie.md Abschnitt 6, Punkt 1 - keine
    # geratenen Endpunkte): community-dokumentiertes MQTT-Kommando
    # "project_file" (Bambu-Forum "MQTT for A1"), FTPS Port 990 mit
    # implizitem TLS (OpenBambuAPI-Projekt, diverse Community-Tools).
    #
    # WICHTIGE EINSCHRAENKUNG: Es werden bewusst nur bereits fertig
    # gesclicte .gcode.3mf-Dateien (Export aus Bambu Studio/OrcaSlicer)
    # unterstuetzt. Rohe .gcode-Dateien lassen sich laut mehreren
    # Community-Quellen nicht zuverlaessig per MQTT starten.
    #
    # WICHTIGE VORAUSSETZUNG: Auf dem Drucker muss "Developer Mode" /
    # LAN-Modus aktiviert sein (v2.2.18-Korrektur: LOKAL am Drucker
    # ueber dessen eigene Einstellungen, NICHT in der Bambu Handy App -
    # im reinen LAN-Modus ist die Verbindung zur App gekappt). Ohne das
    # lehnt neuere Firmware den project_file-Befehl ab. Siehe README,
    # Abschnitt "Bambu Lab: Druckauftrag per Drag & Drop senden".
    #
    # AUTOMATISCHE AMS-ZUORDNUNG (siehe docs/historie.md Abschnitt 7 fuer
    # Quellenlage): Die .gcode.3mf-Datei enthaelt in
    # "Metadata/project_settings.config" (JSON) die Arrays
    # "filament_colour" und "filament_type" (0-basiert, ein Eintrag pro
    # im Slicer verwendetem Filament). Diese werden gegen die *aktuell*
    # vom Drucker gemeldeten AMS-Faecher (self.status["ams"], live per
    # MQTT-Report) nach Farbe+Typ gematcht und dem Nutzer als Vorschlag
    # angezeigt (siehe preview_print), BEVOR tatsaechlich gedruckt wird -
    # der Nutzer kann jede Zuordnung im Browser wie in Bambu Studio von
    # Hand korrigieren, bevor send_print() sie final an den Drucker
    # sendet. Es wird also nirgends mehr "blind" gedruckt.
    # ------------------------------------------------------------------
    def preview_print(self, local_path: str):
        """Liest Filament-Infos aus der .gcode.3mf und schlaegt eine
        AMS-Zuordnung anhand der aktuell bekannten AMS-Faecher vor. Wirft
        keine Exception bei nicht auswertbarer Datei - liefert dann leere
        Listen, das Frontend zeigt dann "keine AMS-Zuordnung moeglich".

        WICHTIG (v1.6.2 - Bugfix "Zuordnungstabelle des AMS konnte nicht
        abgerufen werden" bei Mehrfarb-Drucken): Jedes zurueckgegebene
        Filament behaelt sein ORIGINALES 0-basiertes "index"-Feld aus
        der .3mf (siehe _parse_3mf_filaments()), NICHT die Position in
        dieser (ggf. gefilterten) Liste - das Frontend MUSS dieses Feld
        beim Zusammenbauen des finalen "ams_mapping"-Arrays als Position
        verwenden. "total_filaments" wird zusaetzlich zurueckgegeben,
        damit das Frontend ein VOLLSTAENDIG GROSSES Array bauen kann
        (mit -1 an allen nicht benoetigten Positionen) - der Drucker
        erwartet offenbar ein Array, dessen Positionen den originalen
        Projekt-Filament-IDs entsprechen, nicht ein kompaktes Array nur
        der auf dieser Platte benoetigten Filamente. Wurde das kompakte
        Array (Position = Index in der gefilterten Liste) gesendet,
        quittierte der Drucker das bei Mehrfarb-Drucken mit "Failed to
        get AMS mapping table" - siehe docs/historie.md fuer Details.

        WICHTIG (AMS HT zunaechst bewusst ausgeschlossen,
        Ausschluss wieder aufgehoben): v2.2.20 hatte Faecher einer AMS HT
        hier bewusst von der automatischen Zuordnung ausgenommen, weil
        _slot_to_flat_index() faelschlich einen sinnlosen Wert (128*4=512)
        berechnete. Ein vom Nutzer per Diagnose-Log (siehe
        _log_foreign_project_file_command()) eingefangener ECHTER
        project_file-Befehl von Bambu Studio hat inzwischen den
        tatsaechlich erwarteten Wert bestaetigt (siehe korrigierte
        _slot_to_flat_index() sowie docs/historie.md, v2.2.21) - AMS-HT-
        Faecher werden deshalb wieder ganz normal wie jedes andere Fach
        behandelt."""
        filaments, total_filaments = _parse_3mf_filaments(local_path)
        ams_trays_raw = list(self.status.get("ams") or [])
        ams_trays = [
            {
                "flat_index": _slot_to_flat_index(t.get("slot")),
                "slot": t.get("slot"),
                "type": t.get("type"),
                "sub_brand": t.get("sub_brand") or "",
                "empty": bool(t.get("empty")),
                "color": _normalize_hex(t.get("color")) or "666666",
                "remain": t.get("remain"),
            }
            for t in ams_trays_raw
        ]

        used_slots = set()
        suggestion = []
        for fil in filaments:
            best = _find_matching_tray(fil, ams_trays_raw, used_slots)
            if best is None:
                suggestion.append(-1)
            else:
                used_slots.add(best["slot"])
                suggestion.append(_slot_to_flat_index(best["slot"]))

        return {
            "filaments": [
                {
                    "index": f["index"],
                    "color": f["color"] or "666666",
                    "type": f["type"],
                    "suggested_tray": suggestion[i],
                }
                for i, f in enumerate(filaments)
            ],
            "ams_trays": ams_trays,
            "total_filaments": total_filaments,
            # True, wenn der Drucker (laut device.extruder.info)
            # mehrere Duesen meldet - dann zeigt der Druckdialog die Option
            # "Duesenversatz-Kalibrierung".
            "multi_nozzle": int(self.status.get("nozzle_count") or 1) >= 2,
        }

    def send_print(
        self,
        local_path: str,
        remote_name: str,
        mapping,
        on_progress=None,
        timelapse: bool = False,
        bed_leveling: bool = True,
        flow_cali: bool = True,
        used_indices=None,
        nozzle_offset_cali: bool = True,
    ):
        """Laedt local_path per FTPS auf den Drucker hoch und startet den
        Druck mit der vom Nutzer (im Browser) bestaetigten/korrigierten
        AMS-Zuordnung. mapping ist eine Liste von AMS-Fach-Indizes (-1 =
        kein AMS / externe Spule fuer dieses Filament) oder None/leer,
        wenn ganz ohne AMS gedruckt werden soll. on_progress(sent, total)
        wird waehrend des Uploads wiederholt aufgerufen (fuer die
        Fortschrittsanzeige im Browser). timelapse steuert
        das gleichnamige Feld im project_file-Befehl (siehe
        _request_print()) - vom Nutzer im AMS-Zuweisungs-Dialog gewaehlt.
        bed_leveling (seit v2.12.0, Standard True) steuert analog dazu
        das Feld "bed_leveling" im project_file-Befehl. flow_cali (seit
        v2.13.0, Standard True) steuert analog dazu das Feld "flow_cali".
        Wirft eine Exception mit Klartext-Fehlermeldung bei Problemen."""
        use_ams = bool(mapping) and any(m is not None and int(m) >= 0 for m in mapping)
        ams_summary = {
            "use_ams": use_ams,
            "mapping": [int(m) for m in mapping] if mapping else None,
            "total": len(mapping) if mapping else 0,
            "matched": sum(1 for m in (mapping or []) if m is not None and int(m) >= 0),
            "timelapse": bool(timelapse),
            "bed_leveling": bool(bed_leveling),
            "flow_cali": bool(flow_cali),
            # False = Duesenversatz-Kalibrierung (nur Mehr-Duesen-
            # Drucker) ueberspringen, siehe _request_print().
            "nozzle_offset_cali": bool(nozzle_offset_cali),
            # Positionen (0-basierte Projekt-Filament-IDs), die auf
            # dieser Platte tatsaechlich benutzt werden - siehe
            # _request_print() (ams_mapping2 fuer externe Spule).
            "used": [int(u) for u in used_indices] if used_indices is not None else None,
            # Plattennummer in der Datei (Platte 2+ einzeln exportiert), siehe _bambu_plate_number()
            "plate": _bambu_plate_number(local_path),
        }
        # WICHTIG: MQTT-Verbindung waehrend des Uploads bewusst
        # kurz trennen - siehe ausfuehrliche Begruendung bei
        # pause_mqtt(). Bei einem Fehlschlag wird die Verbindung zwar
        # ebenfalls wieder freigegeben, aber NICHT blockierend auf den
        # Reconnect gewartet (der Fehler soll dem Nutzer sofort
        # angezeigt werden, nicht erst nach bis zu 15s Wartezeit) - das
        # Reconnect passiert dann einfach im Hintergrund. Nur bei Erfolg
        # wird gewartet, weil der nachfolgende MQTT-Druckbefehl
        # (_request_print) eine aktive Verbindung braucht.
        self.pause_mqtt()
        try:
            self._ftps_upload(local_path, remote_name, on_progress=on_progress)
        except Exception:
            self.resume_mqtt()
            raise
        self.resume_mqtt()
        self.wait_for_mqtt_reconnect(timeout=15)
        self._request_print(remote_name, ams_summary)
        return ams_summary

    def _ftps_upload(self, local_path: str, remote_name: str, on_progress=None):
        # Bis zu 3 Versuche mit jeweils komplett neuer Verbindung, statt
        # beim ersten TLS-Ausrutscher aufzugeben - defensive Robustheit
        # (analog zu Punkt 2 in docs/historie.md, "defensives Parsen als
        # Fallback"). Alle 3 Versuche werden gesammelt und am Ende
        # gemeinsam gezeigt, nicht nur der letzte - das war entscheidend
        # Fuer die Diagnose in v1.4.1-v1.4.3 (siehe docs/historie.md,
        # Chronologie) und bleibt aus Diagnosegruenden bestehen.
        #
        # WICHTIG: Ein isolierter Test von nur `reuse_session`
        # Hat gezeigt, dass der A1-Mini-Timeout nach 100%
        # uebertragener Bytes UNABHAENGIG davon auftritt (mit UND ohne
        # Sitzungs-Wiederverwendung identisch) - die Ursache lag also
        # nicht (nur) dort. Vergleich mit der zuletzt beim A1 Mini
        # Bestaetigt funktionierenden Version zeigte: dort war
        # zusaetzlich KEIN TLS-Versions-Deckel aktiv. Deshalb jetzt zwei
        # vollstaendige Profile ("x1"/"a1", siehe FTPS_PROFILES) statt
        # eines einzelnen Schalters - werden zwischen den 3 Versuchen
        # alterniert, damit innerhalb der 3 Versuche garantiert die
        # fuer das jeweilige Druckermodell passende Kombination
        # gefunden wird, unabhaengig davon, welches Modell tatsaechlich
        # am anderen Ende haengt.
        # WICHTIG: Die Reihenfolge richtet sich jetzt nach der
        # beim Anlegen des Druckers gewaehlten Druckerfamilie
        # (`self.cfg["bambu_family"]`, "x1" oder "a1") - das bekannte
        # Modell wird beim ERSTEN Versuch probiert (kein unnoetiger
        # Fehlversuch mehr, wenn das Modell bereits bekannt ist), das
        # jeweils andere Profil bleibt als automatischer Fallback fuer
        # Versuch 2 erhalten (z. B. falls die Familie falsch gewaehlt
        # wurde oder sich das Druckermodell geaendert hat), Versuch 3
        # wiederholt das urspruenglich bekannte Profil sicherheitshalber.
        # WICHTIG: "bambu_family" (x1/a1/h2, vom Nutzer beim
        # Anlegen gewaehlt) wird ueber BAMBU_FAMILY_TO_FTPS_PROFILE auf
        # ein TATSAECHLICHES Verbindungsprofil abgebildet - fuer "h2"
        # aktuell identisch zu "x1" (siehe dortiger Kommentar). Die
        # Alternierung selbst bleibt unveraendert: das ermittelte Profil
        # steht an erster UND dritter Stelle, das jeweils andere Profil
        # (meist "a1") bleibt als automatischer Fallback fuer Versuch 2
        # erhalten.
        known_family = self.cfg.get("bambu_family", "x1")
        known_profile = BAMBU_FAMILY_TO_FTPS_PROFILE.get(known_family, "x1")
        other_profile = "a1" if known_profile == "x1" else "x1"
        profile_pattern = [known_profile, other_profile, known_profile]
        attempts = []
        for attempt in range(1, 4):
            profile_name = profile_pattern[attempt - 1]
            label = f"Profil {profile_name}"
            try:
                self._ftps_upload_once(local_path, remote_name, on_progress=on_progress, profile_name=profile_name)
                return
            except (OSError, RuntimeError, subprocess.SubprocessError) as e:
                attempts.append(f"Versuch {attempt} ({label}): {e}")
                # "553 Could not create file" ist KEIN Verbindungs-/
                # TLS-Problem, sondern eine inhaltliche Ablehnung durch den
                # FTP-Server des Druckers (Anmeldung und TLS haben also
                # funktioniert) - weitere Versuche mit anderem TLS-Profil
                # sind sinnlos. Typische Ursache: am Drucker ist kein
                # beschreibbarer Speicher eingebunden. Bei der H2-Serie
                # (H2D/H2S, ebenso P2S) erreicht FTPS AUSSCHLIESSLICH den
                # USB-Stick, NICHT den internen Speicher (Bambu Studio
                # nutzt fuer den internen Speicher einen eigenen,
                # undokumentierten Weg) - ohne eingesteckten USB-Stick
                # scheitert jeder FTPS-Upload genau so. Quellen:
                # synman/bambu-printer-manager Issue #64 ("FTPS reaches the
                # USB stick and nothing else"), Bambu-Wiki "Failed to send
                # print files" (Speichermedium fehlt/voll/zu langsam).
                if re.search(r"\b553\b", str(e)):
                    raise RuntimeError(
                        f"Der Drucker hat das Anlegen der Datei abgelehnt "
                        f'(FTP 553 "Could not create file") - die Verbindung '
                        f"selbst funktioniert, aber am Drucker ist kein "
                        f"beschreibbarer Speicher verfuegbar.\n"
                        f"Bei H2D/H2S (und P2S): Uploads per LAN/FTPS landen "
                        f"AUSSCHLIESSLICH auf einem eingesteckten USB-Stick, "
                        f"nicht im internen Speicher - bitte einen USB-Stick "
                        f"(FAT32 oder exFAT, mind. USB 2.0) einstecken und am "
                        f"Druckerdisplay pruefen, dass er erkannt wird.\n"
                        f"Bei X1/P1/A1: pruefen, ob eine microSD-Karte "
                        f"eingesteckt, erkannt und nicht voll/schreibgeschuetzt "
                        f"ist.\n"
                        f"Details: Versuch {attempt} ({label}): {e}"
                    )
                if attempt < 3:
                    time.sleep(1.5 * attempt)
        attempts_text = "\n".join(attempts)
        raise RuntimeError(
            f"FTPS-Upload nach 3 Versuchen fehlgeschlagen:\n{attempts_text}\n"
            f"Falls das auf eine PASV-Datenverbindung hinweist: bitte pruefen, "
            f"ob Dashboard-Rechner und Drucker im selben Netzwerksegment ohne "
            f"Client-/AP-Isolation und ohne dazwischenliegende Firewall/VPN/"
            f"Docker-NAT sind. Ansonsten: Developer Mode am Drucker pruefen "
            f"und ob am Display selbst ein Fehler angezeigt wird."
        )

    def _ftps_upload_once(self, local_path: str, remote_name: str, on_progress=None, profile_name: str = "x1"):
        # ------------------------------------------------------------
        # WICHTIG - Der Upload laeuft ueber eine SEPARATE,
        # eigenstaendig mitgelieferte Helfer-exe (FtpsUploadHelper),
        # NICHT mehr per Selbstaufruf der Haupt-exe mit einem
        # versteckten Sentinel-Flag (wie in v1.5.1/v1.5.2).
        #
        # Vorgeschichte: Trotz Prozess-Isolation und MQTT-Pause
        # Waehrend des Uploads scheiterte der Upload im
        # Dashboard weiterhin reproduzierbar - selbst auf einem
        # komplett isolierten Testnetzwerk mit nur Windows Defender,
        # mit identischer Datei, bei der ein eigenstaendiges Diagnose-
        # Tool (ftps_test_minimal.py, praktisch identische FTPS-Logik)
        # im direkten Vergleich zuverlaessig funktionierte. Der einzige
        # verbleibende strukturelle Unterschied: das Dashboard rief
        # sich SELBST mit einem versteckten Kommandozeilen-Argument neu
        # auf ("--ftps-upload-worker"). Ein Programm, das eine Kopie
        # von sich selbst mit einem versteckten Flag startet, ist ein
        # Verhaltensmuster, das Sicherheitssoftware (u. a. Windows
        # Defender) aehnlich wie manche Schadsoftware-Lademechanismen
        # behandeln kann - mit moeglichen Auswirkungen auf dessen
        # Netzwerkverkehr, auch ohne dass etwas sichtbar blockiert wird.
        #
        # Loesung: eine separate, eindeutig benannte Helfer-exe
        # (FtpsUploadHelper.exe, aus ftps_upload_helper.py gebaut, liegt
        # neben der Haupt-exe) wird stattdessen aufgerufen. "Programm A
        # startet Programm B" ist ein voellig normaler, unauffaelliger
        # Vorgang fuer Sicherheitssoftware. Der Selbstaufruf-Mechanismus
        # (_run_ftps_upload_worker() weiter unten) bleibt als Fallback
        # bestehen, falls die Helfer-exe (noch) nicht gefunden wird
        # (z. B. im Entwicklungsbetrieb ohne vorherigen Build).
        #
        # WICHTIG: `profile_name` ("x1"/"a1", siehe
        # FTPS_PROFILES) wird als 5. Kommandozeilen-Argument an die
        # Helfer-exe bzw. den Selbstaufruf-Fallback durchgereicht -
        # siehe _ftps_upload() fuer die Begruendung (X1-Serie braucht
        # TLS-1.2-Deckel + Sitzungs-Wiederverwendung, A1 Mini braucht
        # freie TLS-Aushandlung ohne Sitzungs-Wiederverwendung).
        # ------------------------------------------------------------
        helper_path = _find_ftps_upload_helper()
        if helper_path:
            cmd = [helper_path, self.cfg["ip"], self.cfg["access_code"], local_path, remote_name, profile_name]
        else:
            exe = sys.executable
            if getattr(sys, "frozen", False):
                cmd = [
                    exe,
                    "--ftps-upload-worker",
                    self.cfg["ip"],
                    self.cfg["access_code"],
                    local_path,
                    remote_name,
                    profile_name,
                ]
            else:
                cmd = [
                    exe,
                    os.path.join(program_dir(), "app.py"),
                    "--ftps-upload-worker",
                    self.cfg["ip"],
                    self.cfg["access_code"],
                    local_path,
                    remote_name,
                    profile_name,
                ]

        total_size = os.path.getsize(local_path)
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

        result = None
        try:
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except Exception:
                    continue  # unerwartete Ausgabe ignorieren, kein Grund zum Abbruch
                if msg.get("type") == "progress":
                    if on_progress:
                        try:
                            on_progress(msg.get("sent", 0), msg.get("total", total_size))
                        except Exception:
                            pass
                elif msg.get("type") == "diag":
                    # FTPS-Verzeichnislisting aus dem Upload-
                    # Subprozess (Helfer-exe oder Selbstaufruf-Fallback,
                    # siehe dortiger Kommentar) - dient ausschliesslich der
                    # Fehlersuche zum offenen H2S-Druckstart-Problem
                    # ("Nicht unterstuetzter Pfad oder Name der
                    # Druckdatei", siehe docs/historie.md v2.2.6/v2.2.7) und
                    # aendert am Upload-Ablauf selbst nichts.
                    print(
                        f"[MK6] FTPS-Diagnose (Drucker='{self.cfg.get('name', self.id)}', "
                        f"Profil={profile_name}): {msg.get('message')}"
                    )
                elif msg.get("type") in ("done", "error"):
                    result = msg
        finally:
            try:
                proc.wait(timeout=30)
            except Exception:
                proc.kill()
                proc.wait()

        if result is None:
            stderr_text = ""
            try:
                stderr_text = (proc.stderr.read() or "").strip()
            except Exception:
                pass
            raise RuntimeError(
                f"Upload-Prozess wurde beendet, ohne ein Ergebnis zu melden "
                f"(Exit-Code {proc.returncode}).{(' ' + stderr_text) if stderr_text else ''}"
            )

        if result.get("type") == "error":
            sent = result.get("sent", 0)
            total = result.get("total", total_size)
            percent = int(sent * 100 / total) if total else 0
            raise RuntimeError(
                f"Verbindung ist waehrend der Dateiuebertragung abgebrochen "
                f"(bei {sent}/{total} Bytes, {percent}%): {result.get('message')}. "
                f"Die Datei ist damit unvollstaendig auf dem Drucker "
                f"gelandet (falls ueberhaupt)."
            )

        if on_progress:
            on_progress(total_size, total_size)

    def _set_ipcam_timelapse(self, enabled: bool):
        """Schaltet die GERAETESEITIGE (persistente) Zeitraffer-
        Einstellung der Kamera um - zusaetzlich zum (nur job-bezogenen)
        Feld "timelapse" im project_file-Druckstart-Befehl (siehe
        _request_print()).

        Hintergrund (Nutzermeldung v2.13.0): "es wird auch ein
        Zeitraffer-Video aufgenommen, wenn es beim Uebertragen durch das
        Dashboard abgewaehlt war". Recherche in der bereits im Projekt
        als vertrauenswuerdig genutzten Quelle Doridian/OpenBambuAPI
        (GitHub, `mqtt.md`) zeigt: das "timelapse"-Feld im
        project_file-Befehl ist offenbar nur ein Hinweis fuer den
        jeweiligen Druckauftrag, waehrend die TATSAECHLICHE Aufnahme von
        einer DAVON GETRENNTEN, am Geraet persistenten Einstellung
        gesteuert wird (im Status-Report als `ipcam.timelapse`
        sichtbar, "enable"/"disable"; umschaltbar per eigenem
        `camera`/`ipcam_timelapse`-Befehl). Steht diese - z. B. noch von
        Bambu Studio oder der Bambu-Handy-App - auf "enable", nimmt der
        Drucker weiterhin ein Zeitraffer-Video auf, UNABHAENGIG davon,
        was im project_file-Befehl steht. Diese Methode wird deshalb
        zusaetzlich (nicht ersatzweise) unmittelbar VOR dem eigentlichen
        Druckstart-Befehl aufgerufen, damit beide Werte uebereinstimmen.
        Ein Fehlschlag hierbei blockiert den Druckstart selbst NICHT
        (best effort, da unkritisch fuer den Druck an sich) - wird nur
        protokolliert."""
        if not self._client or not self.status.get("connected"):
            return
        payload = {
            "camera": {
                "sequence_id": "0",
                "command": "ipcam_timelapse",
                "control": "enable" if enabled else "disable",
            }
        }
        req_topic = f"device/{self.cfg['serial']}/request"
        try:
            result = self._client.publish(req_topic, json.dumps(payload))
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                print(
                    f"[MK6] Warnung: Zeitraffer-Geraeteeinstellung (ipcam_timelapse) "
                    f"konnte nicht an Drucker='{self.cfg.get('name', self.id)}' gesendet werden."
                )
        except Exception as e:
            print(
                f"[MK6] Warnung: Fehler beim Senden der Zeitraffer-Geraeteeinstellung "
                f"an Drucker='{self.cfg.get('name', self.id)}': {e}"
            )

    def _request_print(self, remote_name: str, ams_summary: dict = None):
        if not self._client or not self.status.get("connected"):
            raise RuntimeError("Keine aktive MQTT-Verbindung zum Drucker - Druckauftrag kann nicht gestartet werden.")
        ams_summary = ams_summary or {}
        # VOR dem eigentlichen Druckstart-Befehl zusaetzlich die
        # geraeteseitige (persistente) Zeitraffer-Einstellung passend zur
        # Nutzer-Checkbox setzen - siehe _set_ipcam_timelapse() fuer die
        # ausfuehrliche Begruendung (Fehlerbehebung: bisher wurde nur das
        # job-bezogene "timelapse"-Feld im project_file-Befehl gesetzt,
        # was die persistente Geraete-Einstellung nicht beeinflusst hat).
        self._set_ipcam_timelapse(bool(ams_summary.get("timelapse", False)))
        # WICHTIG: Der Befehl enthielt bisher nur eine Teilmenge
        # der von Bambu Studio selbst gesendeten Felder. Recherche nach
        # einem gemeldeten Problem ("Druck startet, haengt dann aber beim
        # Materialladen - nur bei bestimmten Materialien wie ASA-CF, PLA
        # unbetroffen") ergab per Vergleich mit mehreren unabhaengigen,
        # dokumentierten Referenz-Payloads (Cinder's Blog "Bambu AMS
        # Filament Mapping", als "funktioniert zuverlaessig" bestaetigt;
        # OpenBambuAPI-Projekt, Doridian/OpenBambuAPI auf GitHub): es
        # fehlten mehrere Felder, allen voran `bed_type` - ohne dieses
        # Feld ist unklar, welchen Druckbett-Typ die Firmware annimmt,
        # was insbesondere bei anspruchsvolleren Materialien (hohe
        # Bett-/Duesentemperatur, wie ASA-CF) zu Problemen im weiteren
        # Startablauf fuehren kann. Ergaenzt um den vollstaendigen,
        # dokumentierten Feldsatz - alle zusaetzlichen Felder sind laut
        # beiden Quellen fuer lokale (nicht Cloud-)Drucke unkritisch mit
        # "0" bzw. "auto" zu befuellen.
        job_name = os.path.splitext(os.path.splitext(remote_name)[0])[0] or remote_name
        # Nutzer lieferte fuer einen H2S mit eingestecktem
        # USB-Stick den vollstaendigen Beweis: das FTPS-Verzeichnislisting
        # (v2.2.9-Diagnose) zeigt die hochgeladene Datei DIREKT im
        # FTP-Wurzelverzeichnis (kein "cache"-Unterordner, widerlegt die
        # In docs/historie.md v2.2.9 dokumentierte Cache-Vermutung) - der
        # bisher gesendete Pfad "file:///sdcard/<datei>" zeigt also exakt
        # dorthin, wo die Datei tatsaechlich liegt, und trotzdem lehnt der
        # Drucker ihn mit "Nicht unterstuetzter Pfad oder Name der
        # Druckdatei" ab. Naheliegende Erklaerung: der Alias "sdcard"
        # selbst ist bei der H2-Serie (kein physischer SD-Kartenslot,
        # anders als X1/P1/A1) nicht gueltig. Die aktiv gepflegte
        # Referenzbibliothek bambulabs_api (in diesem Projekt bereits seit
        # v1.5.6 als vertrauenswuerdige Quelle fuer andere project_file-
        # Felder genutzt, OHNE eigene H2/X1-Fallunterscheidung) verwendet
        # fuer ALLE Modelle einheitlich "ftp:///<datei>" statt eines
        # storage-spezifischen Alias - passt exakt zu unserem Datei-Layout
        # (Datei liegt flach im FTP-Wurzelverzeichnis, kein Unterordner).
        # Um das seit MK5 bestaetigt funktionierende Verhalten bei X1/A1/
        # P1/X2 NICHT zu riskieren, wird diese Umstellung bewusst nur fuer
        # die Familien angewendet, bei denen der bisherige Pfad
        # nachweislich scheitert bzw. dieselbe Speicher-Eigenart wie H2
        # hat (P2S laut Bambu selbst technisch mit H2D/H2S verwandt, siehe
        # BAMBU_FAMILY_TO_FTPS_PROFILE oben) - experimentell, bis der
        # Nutzer den tatsaechlichen Druckstart bestaetigt oder verwirft.
        bambu_family = self.cfg.get("bambu_family", "x1")
        if bambu_family in ("h2", "p2"):
            print_url = f"ftp:///{remote_name}"
        else:
            print_url = f"file:///sdcard/{remote_name}"
        payload = {
            "print": {
                "sequence_id": "0",
                "command": "project_file",
                "param": "Metadata/plate_%d.gcode" % int(ams_summary.get("plate") or 1),
                "url": print_url,
                "bed_type": "auto",
                "project_id": "0",
                "profile_id": "0",
                "task_id": "0",
                "subtask_id": "0",
                "subtask_name": job_name,
                "use_ams": bool(ams_summary.get("use_ams")),
                # Vorher fest auf False - jetzt vom Nutzer im
                # AMS-Zuweisungs-Dialog beim Druckstart waehlbar (siehe
                # amsModalTimelapse-Checkbox im Frontend sowie
                # send_print()/start_confirm_print_job(), die den Wert bis
                # hierher durchreichen). Fehlt der Wert (z. B. Reprint/
                # FarmBot-Pfad ohne eigene Checkbox), bleibt der bisherige
                # Standard False erhalten - keine Verhaltensaenderung fuer
                # diese Pfade.
                "timelapse": bool(ams_summary.get("timelapse", False)),
                # WICHTIG: Bisher fest auf False, obwohl die
                # etablierte Referenzbibliothek "bambulabs_api" hierfuer
                # den Standardwert True verwendet
                # (PrinterMQTTClient.start_print_3mf(..., flow_calibration:
                # bool = True), siehe bambutools.github.io/bambulabs_api).
                # Ein gemeldetes Problem ("Mehrfarbdruck bleibt vor dem
                # Aufheizen haengen, Einzelfarb-Drucke funktionieren")
                # passt zu einer fehlenden Fluss-Kalibrierung: Mehrfarb-
                # Drucke brauchen zwingend Spuelvorgaenge beim Farbwechsel,
                # die ohne Kalibrierungsdaten offenbar zu einem Haengen-
                # bleiben schon vor dem eigentlichen Druckstart fuehren
                # koennen. Auf True umgestellt, um dem bestaetigten
                # Referenzverhalten zu entsprechen.
                # Vorher fest auf True - jetzt vom Nutzer im
                # AMS-Zuweisungs-Dialog beim Druckstart abwaehlbar (siehe
                # amsModalFlowCali-Checkbox im Frontend sowie
                # send_print()/start_confirm_print_job(), die den Wert bis
                # hierher durchreichen). Fehlt der Wert (z. B. Reprint/
                # FarmBot-Pfad ohne eigene Checkbox), bleibt der bisherige
                # Standard True erhalten - keine Verhaltensaenderung fuer
                # diese Pfade.
                "flow_cali": bool(ams_summary.get("flow_cali", True)),
                # Vorher fest auf True - jetzt vom Nutzer im
                # AMS-Zuweisungs-Dialog beim Druckstart abwaehlbar (siehe
                # amsModalBedLeveling-Checkbox im Frontend sowie
                # send_print()/start_confirm_print_job(), die den Wert bis
                # hierher durchreichen). Fehlt der Wert (z. B. Reprint/
                # FarmBot-Pfad ohne eigene Checkbox), bleibt der bisherige
                # Standard True erhalten - keine Verhaltensaenderung fuer
                # diese Pfade.
                "bed_leveling": bool(ams_summary.get("bed_leveling", True)),
                "layer_inspect": True,
                "vibration_cali": True,
            }
        }
        # Duesenversatz-Kalibrierung ueberspringen (Mehr-Duesen-
        # Drucker H2D/H2D Pro/H2C/X2D). Quellen (RECHERCHIERT, nicht an
        # Hardware getestet): Feld "nozzle_offset_cali" im project_file-
        # Befehl, Werte 0 = aus / 1 = an / 2 = automatisch (u. a. Bambuddy
        # start_print, H2C-Messung in eh-homelab/ScadBuddy #8921, X2D-
        # Capture in omars-lab/3d-models #507; Bambu Studio sendet
        # standardmaessig "auto"). Bewusst NUR bei abgewaehlter Option
        # gesendet (0): ohne Haken im Dialog bleibt der Befehl EXAKT wie
        # bisher (Drucker nimmt seinen eigenen Standard) - keine
        # Verhaltensaenderung fuer bestehende Ablaeufe.
        if ams_summary.get("nozzle_offset_cali") is False:
            payload["print"]["nozzle_offset_cali"] = 0
        if ams_summary.get("mapping") is not None:
            payload["print"]["ams_mapping"] = ams_summary["mapping"]
            # Zusaetzliches "ams_mapping2"-Feld, NUR fuer die
            # H2-Serie (H2S/H2D/H2D Pro/H2C). Hintergrund: ein vom Nutzer
            # per Diagnose-Log eingefangener ECHTER project_file-Befehl
            # Von Bambu Studio fuer einen H2D Pro (siehe docs/historie.md,
            # v2.2.20/v2.2.21) enthielt dieses Feld IMMER zusaetzlich zum
            # klassischen "ams_mapping" - ein paralleles Array mit
            # expliziten {"ams_id", "slot_id"}-Paaren statt eines flachen
            # Index, Platzhalter {"ams_id": 255, "slot_id": 255} fuer
            # nicht benoetigte Positionen. Vermutlich noetig, damit die
            # Firmware bei Druckern mit MEHREREN physischen Duesen (H2D/
            # H2D Pro) weiss, welcher Duese ein Filament zugeordnet ist -
            # ob das Feld bei den (vermutlich einduesigen) H2S/H2C
            # tatsaechlich gebraucht wird, ist nicht verifiziert, wird
            # hier aber aus Konsistenz zum beobachteten Verhalten fuer
            # die GESAMTE "h2"-Familie gesetzt. Bewusst NICHT fuer x1/a1/
            # p1/p2/x2 gesetzt, um das dort seit MK5 bestaetigt
            # funktionierende Verhalten nicht zu riskieren - fuer diese
            # Familien lag ohnehin kein Beweis vor, dass sie dieses Feld
            # ueberhaupt kennen oder brauchen.
            # Nutzer-Meldung - derselbe Fehler ("AMS-Material-Array
            # konnte nicht abgerufen werden") trat bei einem X1 mit externer
            # Spule auf (PPA-CF). Recherche: der ausfuehrliche Artikel zu
            # synman/bambu-printer-manager (Issue #55, "External Spool
            # Mapping") nennt fuer den Druck von der externen Spule bei ALLEN
            # Modellen use_ams=False + flaches ams_mapping=[-1] (Firmware
            # lehnt rohe 254/255 dort ab) PLUS ams_mapping2 mit
            # {"ams_id":255,"slot_id":0} fuer einduesige Drucker (X1, A1, P1,
            # P2S, H2S); 254 nur bei echten Zweidueser-Modellen. Daher wird
            # ams_mapping2 jetzt auch bei x1/a1/p1/p2/x2 gesendet - aber NUR,
            # wenn ein benutztes Filament extern liegt (reine AMS-Drucke
            # bleiben unveraendert, das seit MK5 funktionierende Verhalten
            # wird nicht angetastet). Nicht an echter Hardware getestet.
            _ml = ams_summary.get("mapping") or []
            _used = ams_summary.get("used")
            _ext_used = any(
                int(m) < 0 and (_used is None or pos in {int(u) for u in _used}) for pos, m in enumerate(_ml)
            ) and (_used is not None or all(int(x) < 0 for x in _ml))
            # Sonder-Einheiten (A2L, H3C, P3C) brauchen wie in Bambu Studio die Paare.
            _special = any(24 <= int(m) < 128 for m in _ml)
            if self.cfg.get("bambu_family", "x1") == "h2" or _special or _ext_used:
                # Bugfix "AMS-Material-Array konnte nicht abgerufen
                # werden" beim Druck mit EXTERNER Spule (nicht ueber das AMS).
                # Recherche (synman/bambu-printer-manager, Issues #55/#62, mit
                # einem echten Bambu-Studio-Mitschnitt): fuer ein BENUTZTES
                # Filament auf der externen Spule erwartet die Firmware in
                # "ams_mapping2" {"ams_id": 255, "slot_id": 0} (einduesig /
                # rechter Halter), waehrend der Platzhalter {255, 255} nur fuer
                # NICHT benoetigte Positionen gilt; das flache "ams_mapping"
                # bleibt -1. Bisher wurde fuer externe Spulen faelschlich auch
                # der Platzhalter {255,255} gesendet. NICHT verifiziert/
                # unterstuetzt: linker externer Halter von Zweidueser-Modellen
                # (dort waere ams_id 254 noetig - die zugehoerige Duese des
                # Filaments wird hier nicht ausgewertet, siehe docs/historie.md).
                used = ams_summary.get("used")
                mapping_list = ams_summary["mapping"]
                if used is None:
                    # Unbekannt (z. B. Pfad ohne Angabe): ist KEIN Fach
                    # zugeordnet, gelten alle Positionen als externe Spule.
                    used_set = set(range(len(mapping_list))) if all(int(x) < 0 for x in mapping_list) else set()
                else:
                    used_set = {int(u) for u in used}
                unit_ids = [int(u["id"]) for u in self.status.get("ams_units") or [] if str(u.get("id")).isdigit()]
                ams_mapping2 = []
                for pos, m in enumerate(mapping_list):
                    pair = _flat_index_to_ams_pair(m, unit_ids)
                    if pair is None:
                        if pos in used_set:
                            ams_mapping2.append({"ams_id": 255, "slot_id": 0})
                        else:
                            ams_mapping2.append({"ams_id": 255, "slot_id": 255})
                    else:
                        ams_mapping2.append({"ams_id": pair[0], "slot_id": pair[1]})
                payload["print"]["ams_mapping2"] = ams_mapping2
        # Nutzer meldete bei einem H2S (mit frisch eingestecktem
        # USB-Stick) den Druckerfehler "Nicht unterstuetzter Pfad oder
        # Name der Druckdatei" nach einem erfolgreichen FTPS-Upload.
        # Recherche (u. a. bambulab/BambuStudio Issue #8091 "Unable to
        # send file to Local Storage on H2S with properly formatted USB
        # drive", greghesp/ha-bambulab Issues #1512/#1520/#1521, Forum-
        # Thread "Inconsistent MQTT paths compared with FTP access")
        # zeigt: das exakte Pfad-/URL-Format, das die H2-Serie bei einem
        # USB-Stick (statt internem Speicher) fuer den MQTT-Druckstart-
        # Befehl erwartet, ist selbst in den aktivsten Community-Projekten
        # und laut Issue #8091 sogar in Bambu Studio selbst noch ungeklaert
        # (Stand dieser Recherche: offene, ungeloeste Issues ohne
        # bestaetigtes Ergebnis). Ein geratenes Pfad-Format wuerde gegen
        # die Projekt-Konvention verstossen, keine undokumentierten
        # Protokolldetails zu erfinden. Stattdessen: der tatsaechlich
        # gesendete Befehl wird protokolliert, damit bei einem erneuten
        # Fehlschlag echte Beweisdaten (statt Vermutungen) vorliegen.
        print(
            f"[MK6] Druckstart angefordert: Drucker='{self.cfg.get('name', self.id)}' "
            f"(Familie: {self.cfg.get('bambu_family', 'x1')}) url='{payload['print']['url']}' "
            f"param='{payload['print']['param']}' subtask_name='{job_name}'"
        )
        req_topic = f"device/{self.cfg['serial']}/request"
        result = self._client.publish(req_topic, json.dumps(payload))
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError("MQTT-Befehl zum Druckstart konnte nicht gesendet werden.")

    # Laufenden Druck abbrechen ("print"/"command":"stop") - exakt
    # dieselbe "print"-Befehlsstruktur wie bei _request_print() oben
    # ("command"/"sequence_id"/"param"), hier mit "command": "stop" und
    # leerem "param". Quelle: die bereits an anderer Stelle in diesem
    # Projekt als vertrauenswuerdig zitierte Referenzbibliothek
    # bambulabs_api (PrinterMQTTClient.stop_print()) sendet exakt dieses
    # Payload - keine geratenen/undokumentierten Felder.
    # Beleuchtung ein/aus - dokumentierter Befehl "ledctrl"
    # (system-Objekt, OpenBambuAPI mqtt.md): led_node, led_mode on/off.
    # Knoten aus "lights_report"; ohne Report: A1-Familie "work_light",
    # sonst "chamber_light".
    def set_light(self, on: bool):
        if not self._client or not self.status.get("connected"):
            raise RuntimeError("Keine aktive MQTT-Verbindung zum Drucker.")
        nodes = list(self.status.get("light_nodes") or [])
        if not nodes:
            nodes = ["work_light"] if self.cfg.get("bambu_family") in BAMBU_OPEN_FRAME_FAMILIES else ["chamber_light"]
        req_topic = f"device/{self.cfg['serial']}/request"
        for node in nodes:
            payload = {
                "system": {
                    "sequence_id": "0",
                    "command": "ledctrl",
                    "led_node": node,
                    "led_mode": "on" if on else "off",
                    "led_on_time": 500,
                    "led_off_time": 500,
                    "loop_times": 0,
                    "interval_time": 0,
                }
            }
            result = self._client.publish(req_topic, json.dumps(payload))
            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                raise RuntimeError("MQTT-Befehl fuer die Beleuchtung konnte nicht gesendet werden.")
        self.status["light_on"] = bool(on)

    def request_stop_print(self):
        if not self._client or not self.status.get("connected"):
            raise RuntimeError("Keine aktive MQTT-Verbindung zum Drucker - Abbrechen ist gerade nicht moeglich.")
        payload = {
            "print": {
                "sequence_id": "0",
                "command": "stop",
                "param": "",
            }
        }
        req_topic = f"device/{self.cfg['serial']}/request"
        result = self._client.publish(req_topic, json.dumps(payload))
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError("MQTT-Befehl zum Abbrechen konnte nicht gesendet werden.")
