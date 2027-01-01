# Historie und Hintergruende (bis v3.11.0)

Fruehere Entwicklungsnotizen, unveraendert. Wichtig fuer Protokoll-Erkenntnisse (vor allem Bambu FTPS/MQTT).
Dateiangaben wie `app.py` beziehen sich auf den Aufbau vor v4.0.0; heute siehe [architektur.md](architektur.md).

**Hinweis zu MK6:** Dies ist eine neue, eigenstaendig versionierte Ausgabe
(Versionszaehlung startet bei v1.0.0, siehe Abschnitt 9) auf Basis von
MK5 v1.6.8 - technisch ein rein additiver Fortsatz, kein Rewrite. Die
gesamte Architektur, alle Druckertypen und alle in MK5 hart erarbeiteten
Lessons Learned (Abschnitt 6/7, insbesondere die FTPS-Saga) gelten
unveraendert weiter. Neu in MK6 (v1.0.0): Druckauftrags-Verlauf je
Drucker (Abschnitt 5, Unterabschnitt "Druckauftrags-Verlauf").

---

## 1. Was ist das Projekt

Ein lokal laufendes Web-Dashboard (Flask, Python) für 3D-Drucker im
eigenen Netzwerk. Zeigt Fortschritt, aktuelle Datei, Temperaturen, Kamera
und (je nach Hersteller) weitere Daten in dunkel gehaltenen Karten
(Design angelehnt an Anduril Lattice) an. Läuft als Python-Skript oder als
über PyInstaller/GitHub Actions gebaute Windows-.exe.

**Zielumgebung:** Wird typischerweise per PyInstaller in eine Windows-EXE
gepackt und läuft neben `config.json` im selben Ordner. GitHub-Actions-
Workflow zum automatischen Bauen ist bereits vorhanden.

---

## 2. Datei-/Repo-Struktur

```
app.py                          <- das komplette Programm (Backend + Frontend in einer Datei)
ftps_upload_helper.py           <- separate Hilfsanwendung fuer den Bambu-FTPS-Upload (seit v1.5.3)
config.example.json             <- Beispiel-Config mit allen Druckertypen
requirements.txt                <- flask, paho-mqtt, pyinstaller
README.md                       <- ausführliche Nutzer-Doku (Setup, alle Druckertypen, GitHub Actions)
.gitignore
.github/workflows/build-exe.yml <- GitHub-Actions-Workflow, baut DruckerDashboard + FtpsUploadHelper
print_history/                  <- LAUFZEIT-Ordner (nicht im Repo, siehe .gitignore), automatisch
                                    angelegt neben der exe/app.py - ein Unterordner je Drucker-ID
                                    mit dessen Druckauftrags-Verlauf (seit MK6, siehe Abschnitt 5)
print_queue/                    <- LAUFZEIT-Ordner (nicht im Repo, siehe .gitignore), analog zu
                                    print_history/ - ein Unterordner je Drucker-ID mit dessen
                                    Warteschlange (seit MK6 v1.2.0, siehe Abschnitt 5)
```

`app.py` ist bewusst **eine einzige Datei** (mittlerweile > 4000 Zeilen):
Backend-Klassen, Flask-Routen und das komplette Frontend (HTML/CSS/JS) als
ein großer Python-String (`INDEX_HTML`, per `render_template_string`
ausgeliefert). Das hat sich für PyInstaller-Kompatibilität bewährt (kein
`--add-data` nötig, keine externen Template-/Static-Ordner).

---

## 3. Architektur-Überblick

- **Ein Connection-Objekt pro Drucker**, in einem eigenen Daemon-Thread,
  das per Polling (HTTP) oder MQTT-Callback seinen `self.status`-Dict
  aktuell hält. Jede Connection-Klasse hat `start()`, `stop()`, ein
  `status`-Dict mit `connected`, `last_update`, `error` u.a.
- **`DashboardApp`** verwaltet alle Connections (`self.connections`,
  `id -> Connection`), lädt/speichert `config.json`, dispatcht beim
  Anlegen (`_start_printer`) und beim Hinzufügen (`add_printer`) nach
  `type` auf die passende Connection-Klasse.
- **Flask-Routen** (`GET/POST /api/printers`, `DELETE /api/printers/<id>`,
  `GET /api/status`, `POST /api/printers/<id>/extras/<extra_id>/command`,
  `GET /camera/<id>`, `GET /`) sind dünne Wrapper um `DashboardApp`.
- **Frontend** pollt `GET /api/status` alle 2,5 Sekunden und rendert pro
  Drucker-Typ eine eigene Karten-Renderfunktion in JS
  (`renderBambuCard`, `renderFormlabsCard`, `renderOctoPrintCard`,
  `renderCrealityCard`, `renderUltimakerCard`). Der Dispatch dazu steht in
  `refresh()`.
- **Config-Datei** (`config.json`) liegt neben der exe/dem Skript
  (`base_dir()`), wird beim ersten Start automatisch mit
  `DEFAULT_CONFIG` angelegt. `load_config()` ergänzt fehlende Felder via
  `setdefault` (rückwärtskompatibel zu älteren `config.json`-Ständen).

### Wichtigste Codestellen zum Wiederfinden

| Was | Wo (grep-Muster) |
|---|---|
| Bekannte Druckertypen | `KNOWN_TYPES`, `FORMLABS_TYPES`, `CREALITY_TYPES` |
| Default-Konfiguration | `DEFAULT_CONFIG = {` |
| Verbindungsklassen | `class PrinterConnection`, `class FormlabsLocalApiConnection`, `class OctoPrintConnection`, `class CrealityConnection`, `class UltimakerConnection`, `class ExtrasMqttManager` |
| Druckauftrag senden (Bambu) | `PrinterConnection.preview_print()`, `PrinterConnection.send_print()`, `PrinterConnection._request_print()`, `PrinterConnection.pause_mqtt()`/`resume_mqtt()`/`wait_for_mqtt_reconnect()`, `class ImplicitFtpTls`, `FTPS_PROFILES`, `_find_ftps_upload_helper()`, `ftps_upload_helper.py` (separate Datei/exe, eigenes `PROFILES`-Dict), `_run_ftps_upload_worker()` + Sentinel-Check `--ftps-upload-worker` (Fallback, ganz frueh im Modul), `DashboardApp.add_printer()` (Parameter `bambu_family`), `DashboardApp.prepare_print_job()`/`start_confirm_print_job()`/`cancel_print_job()`/`get_print_progress()`, Routen `POST /api/printers` (Feld `bambu_family`)/`POST /api/printers/<id>/print/prepare`\|`/confirm`, `GET .../print/progress/<job_id>`, `POST .../print/cancel`, JS `renderDropZone()`/`dzDrop()`/`openAmsModal()`/`confirmAmsModal()`/`pollAmsProgress()`/`submitAdd()` (Feld `f_bambu_family`) |
| Druckauftrag senden (Ultimaker, seit v1.6.3) | `_parse_digest_challenge()`, `_build_digest_authorization()`, `_build_multipart_body()`, `UltimakerConnection.start_pairing()`/`check_pairing()`/`_digest_challenge()`/`send_print()`, `DashboardApp.start_ultimaker_pairing()`/`check_ultimaker_pairing()`/`send_ultimaker_print_now()` (nutzt dieselben `_print_jobs`/`_print_progress`-Strukturen wie Bambu weiter), Routen `POST /api/printers/<id>/ultimaker/pair/start`\|`/pair/status`\|`POST .../ultimaker/print` (nutzt die BESTEHENDEN generischen `GET .../print/progress/<job_id>`-Routen weiter, keine eigenen noetig), JS `renderUltimakerDropZone()`/`pairUltimaker()`/`dzDropUltimaker()`/`pollUltimakerProgress()` |
| AMS-Zuordnungsvorschlag | `PrinterConnection.preview_print()` (liefert `total_filaments`), `_parse_3mf_filaments()` (liefert `(filamente, gesamtanzahl)`), `_parse_plate1_used_filament_indices()`, `_find_matching_tray()` (Farbtoleranz seit v1.6.6), `_color_distance()`, `COLOR_MATCH_TOLERANCE`, `_types_compatible()`, `_slot_to_flat_index()`, JS `openAmsModal()`/`amsRowHtml()` (`data-true-index`)/`confirmAmsModal()` (baut `ams_mapping` an den echten Filament-Positionen, nicht Anzeige-Reihenfolge) |
| Versionsnummer | `APP_VERSION` (ganz oben in `app.py`), Route `GET /api/version`, `.github/workflows/build-exe.yml` (liest die Version per Regex aus) |
| Druckauftrags-Verlauf (seit MK6) | `class PrintHistoryStore`, `_extract_thumbnail()`, `PRINT_HISTORY_MAX_JOBS`, `DashboardApp.history`, `DashboardApp._start_printer()` (legt Ordner an), `DashboardApp.get_print_history()`/`delete_print_history_entry()`/`get_print_history_thumbnail_path()`/`reprint_from_history()`, Routen `GET/DELETE .../history`, `GET .../history/<job_id>/thumbnail`, `POST .../history/<job_id>/reprint`, JS `openHistoryModal()`/`refreshHistoryModal()`/`reprintHistoryEntry()`/`deleteHistoryEntry()`, `.hist-icon` in jeder Karte |
| Orchestrierung | `class DashboardApp` |
| REST-Routen | `@app.route(` |
| Frontend-HTML/JS | `INDEX_HTML = r"""` (ein einziger großer String bis zum Dateiende) |
| Kartenrenderer (JS) | `function render...Card(p){` |
| Typ-Formular (JS) | `function toggleTypeFields()`, `function submitAdd()` |

---

## 4. Unterstützte Druckertypen (Stand jetzt)

| `type`-Wert | Hersteller/Gerät | Anbindung | Auth nötig? | Kamera |
|---|---|---|---|---|
| `bambu` | Bambu Lab (P1/X1/A1) | MQTT/TLS, Port 8883, `device/{serial}/report` | Access Code + Seriennummer | Ja, eigenes reverse-engineertes Protokoll Port 6000 |
| `formlabs` | Formlabs Drucker (Form 3/4/Fuse) | Formlabs **Local API** über `PreFormServer` (Standard `http://localhost:44388`) | Nein, aber PreFormServer muss laufen | Nein |
| `formlabs_wash` | Form Wash L | wie `formlabs`, andere Labels | Nein | Nein |
| `formlabs_cure` | Form Cure L | wie `formlabs`, andere Labels | Nein | Nein |
| `octoprint` | Beliebiger Drucker mit OctoPrint | REST-API, `/api/printer`, `/api/job` | **API-Key Pflicht** | Ja, mjpg-streamer-Standard-URL (überschreibbar) |
| `creality_k1`, `creality_k1c`, `creality_k1max`, `creality_k1se`, `creality_other` | Creality Klipper-Drucker | Moonraker-API, Port 7125 | Optional (meist LAN-trusted) | Ja, Crowsnest-Standard-URL (überschreibbar) |
| `ultimaker` | Ultimaker UM3/S-Serie/Factor 4 | offizielle lokale REST-API `/api/v1/` | Nein fuer Status (nur lesend); Digest-Auth-Kopplung fuer Druckstart (seit v1.6.3) | Ja, mjpg-streamer-Standard-URL (überschreibbar) |

**Wichtiges Architekturprinzip:** Die 5 `creality_*`-Typen und die 3
`formlabs_*`-Typen nutzen **jeweils dieselbe Connection-Klasse** – der
`type`-Wert dient dort nur der Beschriftung/dem Label auf der Karte, nicht
einer unterschiedlichen technischen Anbindung. Bei einer neuen
Geräte-„Version" für einen bereits unterstützten Hersteller reicht es
daher meist, nur den Type-Tuple und die Frontend-Labels zu erweitern,
**keine neue Connection-Klasse** zu schreiben.

---

## 5. Weitere Features

- **Bambu Lab: Druckauftrag per Drag & Drop, zweistufig (prepare/confirm).**
  Jede Bambu-Karte hat ein Ablage-Feld unter der AMS-Anzeige
  (`renderDropZone()`). Akzeptiert werden ausschließlich bereits fertig
  gesclicte `.gcode.3mf`-Dateien — bewusst keine rohen `.gcode`-Dateien,
  da sich diese laut mehreren Community-Quellen nicht zuverlässig per
  MQTT starten lassen (siehe README, Abschnitt 4a). Ablauf:
  1. **Prepare:** `POST /api/printers/<id>/print/prepare` (multipart,
     Feld `file`) → `DashboardApp.prepare_print_job()` speichert die
     Datei serverseitig temporär (unter einer `job_id`, siehe
     `DashboardApp._print_jobs`) und ruft
     `PrinterConnection.preview_print()` auf: liest Farbe+Typ jedes
     Filaments aus `Metadata/project_settings.config` und schlägt anhand
     der live gemeldeten AMS-Fächer (`self.status["ams"]`) eine Zuordnung
     vor. **Es wird an dieser Stelle noch nichts an den Drucker
     gesendet.**
  2. **Frontend-Dialog** (`openAmsModal()`): zeigt die Vorschläge als
     editierbare Dropdowns pro Filament — analog zur AMS-Zuordnung in
     Bambu Studio. Der Nutzer kann jede Zuordnung von Hand ändern, bevor
     etwas passiert.
  3. **Confirm:** `POST /api/printers/<id>/print/confirm` ({job_id,
     mapping}) → `DashboardApp.confirm_print_job()` →
     `PrinterConnection.send_print()`, der zuerst per FTPS (Port 990,
     **implizites** TLS via `ImplicitFtpTls`, Login `bblp`/Access Code)
     hochlädt und danach über die MQTT-Verbindung das Kommando
     `project_file` mit der vom Nutzer bestätigten `ams_mapping` sendet.
     Alternativ `POST .../print/cancel` verwirft den Vorgang und räumt
     die Temp-Datei auf.
  Setzt **Developer Mode** am Drucker voraus (separate Einstellung
  zusätzlich zum LAN-Modus). Nicht bestätigte Jobs werden nach 20 Minuten
  automatisch aufgeräumt (`_purge_stale_print_jobs()`).
  **Nur benötigte Filamente:** `_parse_3mf_filaments()` filtert die
  vollständige Filamentliste aus `project_settings.config` (JSON) auf
  die Schnittmenge mit den in `Metadata/slice_info.config` (XML, nur in
  gesliceten Dateien vorhanden) für **Plate 1** tatsächlich verbrauchten
  Filamenten (`_parse_plate1_used_filament_indices()`, `<filament id=…>`-
  Elemente, id ist dort 1-basiert). Fehlt `slice_info.config` oder liefert
  keine Treffer, fällt die Funktion defensiv auf die volle Liste zurück
  (kein Risiko, nur weniger präzise) — Quelle für die Dateistruktur:
  siehe Kommentare in `app.py` bzw. README Abschnitt 4a.
  **Dialog-UX (v1.3.0):** pro benötigtem Filament zwei Radio-Optionen
  — "Vorschlag aus Datei verwenden" (automatischer Farbmatch oder
  "Extern/manuell") vs. "Anderes Material aus dem AMS wählen" (Dropdown
  mit den übrigen erkannten Fächern). `confirmAmsModal()` liest pro Zeile
  aus, welche Option gewählt ist, bevor `mapping` ans Backend geht.
  **v1.3.2:** Hex-Farbcode zusätzlich zum Farbfeld als Text angezeigt.
  **v1.4.0:** Hex-Text durch **Farbwort** ersetzt (`NAMED_COLORS`-Palette
  + `colorNameFor()`: nächster Treffer per RGB-Abstand zu einer festen
  Liste deutscher Farbnamen; exakter Hex-Wert bleibt als `title`-Tooltip
  erhalten, keine geratene 1:1-Übersetzung, sondern eine bewusste
  Näherung für die Anzeige) — betrifft benötigtes Filament, Vorschlagstext
  und "anderes Material"-Dropdown gleichermaßen.
  **Fortschrittsanzeige (v1.4.0):** `POST .../print/confirm` läuft jetzt
  asynchron — `DashboardApp.start_confirm_print_job()` startet
  `conn.send_print(..., on_progress=...)` in einem Hintergrund-Thread
  (`threading.Thread(daemon=True)`) und antwortet sofort. Fortschritt
  liegt in `DashboardApp._print_progress[job_id]` (eigener Lock), wird
  über `GET .../print/progress/<job_id>` abgefragt. Frontend
  (`pollAmsProgress()`) pollt alle 400ms und aktualisiert Balken +
  Prozent + übertragene/gesamte Bytes (`formatBytes()`).
  **Wichtige Verhaltensänderung:** Bei einem Fehler werden Job und
  Temp-Datei jetzt bewusst NICHT gelöscht (anders als in v1.2.0/v1.3.x) —
  ein erneuter Klick auf "Drucken starten" nutzt dieselbe `job_id` und
  denselben Datei-Inhalt erneut, ohne dass der Nutzer die Datei nochmal
  hochladen oder die AMS-Zuordnung neu auswählen muss. Nur bei Erfolg,
  explizitem Cancel, oder nach 20 Minuten Inaktivität
  (`_purge_stale_print_jobs()`) wird aufgeräumt.
  **FTPS-Drosselung (v1.4.0):** In `_ftps_upload_once()` nach jedem
  gesendeten 4096-Byte-Block `time.sleep(0.015)` ergänzt. Hintergrund:
  Nutzer-Feedback zeigte, dass zwei unabhängige Upload-Versuche exakt
  bei demselben Byte-Stand abbrachen (69632 Bytes, = 17×4096) — ein
  scheinbar reproduzierbarer Abbruch, der auf einen druckerseitigen
  Pufferüberlauf beim SD-Karten-Schreiben hindeutete.
  **v1.4.1 - bessere Diagnose statt weiterer Theorien:** Nach Einbau der
  Drosselung brach ein weiterer Upload-Versuch bereits nach 8192 Bytes
  ab (2×4096) — anders als der 69632-Byte-Abbruch aus v1.4.0. Die
  Retry-Logik wurde erweitert, um **alle 3 Versuche mit jeweiligem
  Byte-Stand** zu sammeln und gemeinsam in der Fehlermeldung anzuzeigen
  (`attempts`-Liste in `_ftps_upload()`), statt nur den letzten Versuch.
  **v1.4.2 - konkreter Bug gefunden und behoben:** Die v1.4.1-Diagnose
  zeigte, dass **alle 3 Versuche exakt bei 8192 Bytes** abbrachen -
  perfekt reproduzierbar, kein Netzwerk-Zufall. Beim Review von
  `_ftps_upload_once()` fiel auf: der manuelle Upload-Ablauf (seit
  v1.3.1, fuer stufenspezifische Fehlermeldungen) ruft
  `ftp.ntransfercmd(f"STOR {remote_name}")` direkt auf und **ueberspringt
  dabei das `TYPE I`-Kommando**, das `ftplib.FTP.storbinary()` in der
  Python-Standardbibliothek normalerweise automatisch VOR jedem Upload
  sendet (`self.voidcmd('TYPE I')`), um den Server explizit auf
  Binaermodus umzuschalten. Jetzt in `_ftps_upload_once()` vor
  `ntransfercmd()` ergaenzt (`ftp.voidcmd("TYPE I")`).

  **v1.4.3 - Zwischenschritt, spaeter widerlegt.** Der Fehler trat
  danach erneut exakt bei 8192 Bytes auf, alle 3 Versuche identisch.
  Vermutung zu diesem Zeitpunkt: TLS-inspizierende Sicherheitssoftware
  oder Firmen-Firewall (Rueckfrage beim Nutzer ergab beides zutreffend:
  AV mit HTTPS-Pruefung installiert + verwaltetes Netzwerk - passte zum
  Muster, war aber letztlich die falsche Fährte). `_ftps_upload()`
  bekam einen `same_offset`-Check, der bei identischem Byte-Stand ueber
  alle 3 Versuche einen AV/Firewall-Hinweis anhaengte.

  **v1.4.4 - TATSAECHLICHE URSACHE GEFUNDEN UND BEHOBEN.** Der Nutzer
  konnte einen direkten Vergleichstest mit FileZilla durchfuehren
  (identische Datei, Drucker, Netzwerk, Rechner) - **FileZilla hat die
  Datei problemlos uebertragen.** Das widerlegt die AV-/Firewall-Theorie
  aus v1.4.3 eindeutig (waere ein AV/Firewall-Problem, haette es auch
  FileZilla betroffen) und beweist: das Problem lag im **Dashboard-
  eigenen Code**, nicht im Netzwerk. Der manuelle Upload-Ablauf (seit
  v1.3.1, fuer stufenspezifische Fehlermeldungen eingefuehrt) sendet in
  ungewoehnlich kleinen 4-KB-Bloecken mit kuenstlicher `time.sleep()`-
  Pause zwischen jedem Block (seit v1.4.0) - ein Sende-Muster, das kein
  "normaler" FTP-Client wie FileZilla verwendet. **Fix:** kompletter
  Rueckbau von `_ftps_upload_once()` auf `ftp.storbinary()` (Pythons
  Standardmechanismus - Bytes werden in ueblichen 8-KB-Bloecken direkt
  hintereinander gesendet, kein Pacing, `TYPE I` automatisch inklusive).
  Das entspricht jetzt strukturell dem, was auch FileZilla macht.
  Die stufenspezifische Fehlerdiagnose (PASV vs. Transfer vs. Abschluss-
  Bestaetigung, eingefuehrt in v1.3.1) wurde dabei bewusst aufgegeben -
  sie hatte ihren Zweck erfuellt (den Bug einzugrenzen), aber die
  benoetigte Umsetzung (manueller Ablauf statt `storbinary()`) war die
  eigentliche Fehlerursache. `storbinary()` unterstuetzt einen
  `callback`-Parameter, ueber den die Fortschrittsanzeige
  (`on_progress`) unveraendert weiterfunktioniert. Bei einem Fehler
  wird weiterhin der Byte-Stand aus dem Callback-Zaehler in die
  Fehlermeldung eingebaut (`sent_state["sent"]`), nur ohne die
  Phasen-Unterscheidung von vorher.
  Der `same_offset`-Hinweis aus v1.4.3 (AV/Firewall-Vermutung) wurde
  wieder entfernt, da er sich als falsch herausgestellt hat.
  **Lesson Learned fuer die Weiterarbeit:** Ein ungewoehnliches,
  selbstgebautes Sende-/Zeitmuster (viele kleine Bloecke + kuenstliche
  Pausen) kann selbst OHNE erkennbaren Netzwerk-/TLS-Grund zu
  Verbindungsabbruechen fuehren, die sich wie ein Server-/Netzwerk-
  problem anfuehlen. Ein Vergleichstest mit einem bekannt funktionierenden
  Referenz-Client (hier: FileZilla) war der entscheidende Schritt, um
  das einzugrenzen - fuer aehnliche Debugging-Situationen in Zukunft
  eine gute erste Anlaufstelle, statt weiter an TLS-Parametern zu drehen.

  **v1.4.5 - zweite versteckte Abweichung gefunden und entfernt.**
  Trotz v1.4.4 trat der Fehler weiterhin auf, jetzt bei einem anderen,
  aber wieder festen Vielfachen der `storbinary()`-Blockgroesse
  (73728 = 9×8192 Bytes, alle 3 Versuche identisch). Der Rueckbau in
  v1.4.4 hatte nur die manuelle Sende-Schleife selbst ersetzt - die
  `ImplicitFtpTls`-Klasse (definiert seit v1.3.1, unveraendert durch
  v1.4.4) hatte aber IMMER NOCH eine ueberschriebene `ntransfercmd()`-
  Methode, die bewusst OHNE TLS-Session-Wiederverwendung fuer die
  Datenverbindung arbeitete (Theorie aus v1.3.1, nie bestaetigt).
  Zusaetzlich war weiterhin `ctx.maximum_version = TLSv1_2` gesetzt
  (aus v1.2.0, ebenfalls nie als tatsaechlich hilfreich bestaetigt).
  Beides sind Abweichungen vom Standardverhalten von Python/`ftplib`,
  die FileZilla mit hoher Wahrscheinlichkeit NICHT hat (FileZilla laesst
  TLS-Version frei aushandeln und nutzt vermutlich Session-Resumption
  wo sinnvoll). Beide Overrides entfernt:
  - `ImplicitFtpTls.ntransfercmd()`-Override komplett geloescht → Python
    nutzt wieder das eingebaute `ftplib.FTP_TLS.ntransfercmd()`
    (inklusive Session-Wiederverwendung via `session=self.sock.session`).
    `ImplicitFtpTls` ueberschreibt jetzt nur noch `sock` (Property) fuer
    das beim Verbindungsaufbau zwingend noetige Socket-Wrapping fuer
    implizites TLS - keine weiteren Anpassungen.
  - `ctx.maximum_version = ssl.TLSVersion.TLSv1_2` in `_ftps_upload_once()`
    entfernt → TLS-Version wird wieder frei ausgehandelt (typischerweise
    TLS 1.3, falls vom Drucker unterstuetzt).
  `ssl.OP_IGNORE_UNEXPECTED_EOF` (aus v1.2.0) wurde NICHT entfernt - das
  betrifft nur den sauberen Verbindungsabschluss (close_notify-
  Handling), nicht die Datenuebertragung selbst, und ist ein reines
  Sicherheitsnetz ohne beobachtete Nebenwirkungen.
  **Damit besteht der komplette FTPS-Upload-Pfad jetzt nur noch aus dem
  fuer implizites TLS absolut zwingenden Minimum plus Standard-
  `ftplib`-Verhalten** - keine weiteren spekulativen Anpassungen im
  Python-Code selbst mehr uebrig, die entfernt werden koennten. Das
  stellte sich jedoch als NICHT ausreichend heraus (siehe v1.4.6): der
  Fehler trat danach bei exakt demselben Byte-Wert wie zuvor erneut auf,
  was zeigt, dass die in v1.4.5 entfernten Overrides gar nicht die
  eigentliche Ursache waren.
  **v1.4.6/v1.4.7 - curl-Experiment (seit v1.4.9 wieder verworfen).**
  Nachdem v1.4.5 (minimaler Python-`ftplib`-Code) auf einem X1C erneut
  exakt beim selben Byte-Wert scheiterte, wurde der Upload testweise auf
  einen **`curl`-Unterprozess** umgestellt (curl bringt eine eigene,
  von Python unabhaengige TLS-Implementierung mit). v1.4.7 ergaenzte
  `--verbose`-Diagnose und ein `--tlsv1.2 --tls-max 1.2`-Experiment
  (curl unter Windows nutzt **Schannel**, nicht OpenSSL - ein anderer
  Code-Pfad als der vorherige Python-Versuch). **Ergebnis:** curl
  scheiterte auf X1C UND X1E genauso wie Python zuvor
  (`Send failure: Connection was reset` auf der Datenverbindung,
  Kontrollverbindung stets erfolgreich) - siehe v1.4.9 unten fuer die
  Konsequenz daraus. v1.4.8 war ein reiner Build-Fix ohne
  Verhaltensaenderung (f-string-Syntax, siehe Lessons Learned Punkt 6).

  **v1.4.9 - RUeCKBAU auf Python-`ftplib` (curl-Ansatz verworfen).**
  Der entscheidende neue Befund: curl (Schannel) scheitert auf X1C/X1E
  mit **exakt demselben Muster** wie Python zuvor - Kontrollverbindung
  (Port 990) baut sauber auf, die anschliessende PASV-Datenverbindung
  wird aber sofort zurueckgesetzt (`Send failure: Connection was
  reset`), noch bevor im `--verbose`-Log eine TLS-Aushandlung fuer diese
  zweite Verbindung sichtbar wird. **Das bedeutet: sowohl Python/OpenSSL
  als auch curl/Schannel scheitern an der X1-Serie, nur FileZilla
  (vermutlich GnuTLS) funktioniert.** Recherche ergab einen sehr
  aehnlichen dokumentierten Fall (anderer FTPS-Server, andere Clients):
  manche strikten FTPS-Server verlangen, dass die TLS-Sitzung der
  Datenverbindung nachweislich eine Fortsetzung der Kontrollverbindungs-
  Sitzung ist - FileZilla implementiert das korrekt, andere Clients
  (im gefundenen Fall FireFTP) nicht (Quelle: Adobe-Community-Forum,
  "FTPS TLS session resumption", 2015). Ob das exakt unsere Ursache
  ist, bleibt unbestaetigt - Python uebergibt zwar bereits
  `session=self.sock.session` beim Wrap der Datenverbindung (siehe
  `ftplib.FTP_TLS.ntransfercmd()`, Standardverhalten seit v1.4.5), was
  eigentlich Session-Resumption bedeuten sollte, scheiterte aber
  trotzdem - daher bleibt die genaue Ursache letztlich ungeklaert.
  **Entscheidung:** Da weder Python noch curl das X1-Problem loesen,
  aber curl eine zusaetzliche externe Abhaengigkeit (muss auf dem
  System vorhanden sein) einfuehrt OHNE einen Vorteil zu bringen, wurde
  bewusst auf den einfacheren Python-`ftplib`-Ansatz (Stand v1.4.5)
  zurueckgewechselt - der nachweislich fuer einen Teil der Druckerflotte
  (A1 Mini) zuverlaessig funktioniert, waehrend der curl-Ansatz keinen
  Mehrwert brachte. Konkrete Aenderungen:
  - `PrinterConnection._ftps_upload_once()`: komplett zurueckgebaut auf
    `ImplicitFtpTls` + `ftp.storbinary()` (identisch zum Code-Stand von
    v1.4.5 - kein `curl`, kein `subprocess`, keine `--verbose`-Log-
    Verarbeitung mehr).
  - `class ImplicitFtpTls`: Docstring aktualisiert, Klasse ist wieder
    aktiv (wird wieder instanziiert). Keine funktionale Aenderung
    gegenueber v1.4.5 (nur `sock`-Property-Override, kein
    `ntransfercmd()`-Override).
  - Nicht mehr benoetigte Imports entfernt: `subprocess`, `shutil`, `re`.
  - `_ftps_upload()` (Retry-Wrapper) faengt wieder
    `(ssl.SSLError, OSError, EOFError, RuntimeError, *ftplib.all_errors)`
    statt der curl-spezifischen `subprocess.SubprocessError`.
  - README Abschnitt 4a dokumentiert das X1-Problem jetzt offen als
    **bekannte, ungeloeste Einschraenkung** mit FileZilla als
    Workaround, statt eine (nicht mehr zutreffende) technische
    curl-Begruendung zu zeigen.
  **Getestet:** Regex-Sicherheitsscan auf die in v1.4.8 behobene
  f-string-Backslash-Problematik (keine neuen Faelle); vollstaendiger
  Async-Confirm-Flow inkl. Progress-Polling gegen `127.0.0.1:990`
  (erwartete Verbindungsverweigerung, aber korrekter Codepfad ohne
  curl-Referenzen bestaetigt); Verifikation per `inspect.getsource()`,
  dass `ImplicitFtpTls.ntransfercmd` wieder von `ftplib.FTP_TLS` geerbt
  wird (kein Override mehr) und `_ftps_upload_once` wieder
  `ImplicitFtpTls`/`storbinary` statt `curl` nutzt.
  **Fuer die Weiterarbeit:** Das X1-Problem ist damit NICHT geloest,
  nur die Zusatzkomplexitaet von curl ohne Nutzen wieder entfernt.
  Sinnvolle naechste Schritte, falls jemand weiter forschen moechte:
  (1) OpenSSL-basierter curl-Build (https://curl.se/windows/, nicht die
  Windows-eigene Schannel-Variante) manuell testen, um Schannel als
  Ursache ein- oder auszuschliessen (Ergebnis stand zum Zeitpunkt dieser
  Uebergabe noch aus); (2) FileZillas tatsaechlich ausgehandelte
  TLS-Version/Cipher-Suite aus dessen Nachrichtenprotokoll auslesen und
  versuchen, dieselbe explizit zu erzwingen; (3) Wireshark-Mitschnitt
  von FileZilla vs. Python/curl zum direkten ClientHello-Vergleich;
  (4) Firmware-Update-Check am X1C/X1E bzw. Bambu-Lab-Support-Kontakt,
  falls sich alle Client-seitigen Optionen als wirkungslos erweisen.

  **v1.5.0 - GRUNDURSACHE GEFUNDEN UND BEHOBEN (per Recherche-Auftrag).**
  Da alle bisherigen Client-seitigen Experimente (TLS-Version, Session-
  Reuse-An/Aus, curl statt Python, verschiedene Blockgroessen/Pacing)
  ergebnislos blieben, wurde ein dedizierter Recherche-Auftrag gestartet
  (Web-Suche nach bekannten Bambu-X1-FTPS-Problemen, Analyse bestehender
  Open-Source-Bambu-Python-Bibliotheken). Ergebnis, durch mehrere
  unabhaengige Quellen bestaetigt:
  - Die **X1-Serie (X1C/X1E) laeuft intern auf vsftpd** mit aktivierter
    Option `require_ssl_reuse` (laut vsftpd.conf(5)-Manpage seit v2.1.0,
    Standard: an). Diese Option verlangt, dass die TLS-Sitzung der
    PASV-Datenverbindung nachweislich eine Fortsetzung der Sitzung der
    Kontrollverbindung ist - ein Schutz gegen Session-Hijacking. Quelle:
    **greghesp/ha-bambulab, GitHub Discussion #1497** ("ftp TLS session
    copy?", Aug 2025): "we've determined that the X1C is running vsftpd
    and vsftpd forces ssl session context reuse as a form of avoiding
    session hijack." Der server-seitige Fehlertext dafuer (`522 SSL
    connection failed; session reuse required`) ist im TFyre/bambu-farm-
    Repo sowie in einem Bambu-Forum-Thread ("Issues with ftp connection")
    dokumentiert.
  - **Pythons `ftplib.FTP_TLS.ntransfercmd()` uebergibt bereits
    standardmaessig `session=self.sock.session`** beim Aufbau der
    Datenverbindung - die Sitzung wird also korrekt wiederverwendet.
    ABER: `ftplib.FTP.storbinary()` ruft am ENDE der Uebertragung
    automatisch `conn.unwrap()` auf, wenn `conn` eine `SSLSocket` ist
    (bestaetigt durch Einsicht in den tatsaechlichen CPython-Quellcode,
    `inspect.getsource(ftplib.FTP.storbinary)` in diesem Projekt selbst
    ausgefuehrt). Das zerstoert die gemeinsame TLS-Sitzung in einer
    Weise, die vsftpds `require_ssl_reuse`-Pruefung nicht toleriert -
    exakt das beobachtete `ssl.SSLEOFError` ("EOF occurred in violation
    of protocol").
  - **Warum A1 Mini nicht betroffen war:** die A1/P1-Serie nutzt einen
    leichteren, ESP32-basierten FTPS-Server ohne diese strikte vsftpd-
    Pruefung (Quelle: ha-bambulab-Maintainer-Aussage in derselben
    Diskussion).
  - **Warum FileZilla immer funktionierte:** es fuehrt TLS-Session-
    Wiederverwendung durchgehend korrekt durch und unterlaesst das
    problematische abschliessende `unwrap()`.
  - **Community-Bestaetigung des Fixes:** mehrere bestehende Open-Source-
    Bambu-Python-Bibliotheken loesen exakt dieses Problem identisch:
    `greghesp/ha-bambulab` (`pybambu/models.py`) mit einer eigenen
    `storbinary_no_unwrap()`-Funktion; `bambulabs_api` (PyPI/GitHub,
    Version 2.6.6, Commit `5bd1e84`) mit einer explizit als "Add unwrap
    connection option" bezeichneten Ergaenzung.
  - **Zusaetzliche Bestaetigung (unabhaengiger Beleg fuer generelles
    Bambu-FTPS-Datenkanal-Verhalten):** BambuStudio GitHub Issue #1404
    ("Uploading files to the P1P via ftps hangs/resets... at ~256kb")
    zeigt, dass Bambu-Drucker-Firmware generell fuer reproduzierbare
    Abbrueche bei groesseren FTPS-Uploads bekannt ist, unabhaengig vom
    Client - konsistent mit dem hier beobachteten Verhalten.
  **Implementierte Aenderung:**
  - Neue Modul-Funktion `_storbinary_no_unwrap(ftp, cmd, fp, blocksize,
    callback)`: Nachbau von `ftplib.FTP.storbinary()`, aber OHNE das
    abschliessende `conn.unwrap()`. Wird in `_ftps_upload_once()` anstelle
    von `ftp.storbinary()` aufgerufen.
  - `_ftps_upload_once()`: TLS zusaetzlich wieder auf maximal Version 1.2
    begrenzt (`ctx.maximum_version = TLSv1_2`) - laut Recherche ist
    Session-Reuse bei TLS 1.2 (Session-ID-basiert) in der Praxis
    zuverlaessiger als bei TLS 1.3 (Session-Ticket-basiert) ueber zwei
    getrennte Sockets hinweg. **Wichtig:** diese Einschraenkung allein
    hatte in fruehen Versuchen (v1.2.0-v1.4.4) NICHT geholfen - sie wirkt
    laut Recherche nur in Kombination mit dem No-Unwrap-Fix.
  - `ImplicitFtpTls`: unveraendert (kein `ntransfercmd()`-Override mehr
    noetig, da Pythons Standardverhalten die Session bereits korrekt
    uebergibt - das eigentliche Problem lag ausschliesslich im
    `unwrap()`-Aufruf innerhalb von `storbinary()`).
  **Getestet (ohne echten Drucker):** Ein Mock-`SSLSocket`-Objekt
  verifiziert, dass `_storbinary_no_unwrap()` `unwrap()` NIE aufruft, alle
  Daten korrekt sendet, und dieselben FTP-Kommandos (`TYPE I`, `STOR ...`)
  wie das Original sendet; Quellcode-Vergleich mit dem echten
  `ftplib.FTP.storbinary()` (per `inspect.getsource()`) bestaetigt, dass
  der einzige strukturelle Unterschied das fehlende `unwrap()` ist;
  vollstaendiger Async-Confirm-Flow inkl. Progress-Polling weiterhin
  funktionsfaehig.

  **v1.5.0 WAR EINE FALSCHE FAEHRTE - siehe v1.5.1 unten fuer die
  tatsaechliche Ursache.** Der No-Unwrap-Fix aenderte beim echten Test
  gegen X1C NICHTS (exakt derselbe Byte-Abbruch bei 73728 wie vorher).
  Der Python-Bugtracker-Issue-31727-Fix (der kanonische, im Web breit
  zitierte Ursprung des "no unwrap"-Patterns) behebt nachweislich einen
  ANDEREN Fehler (Abbruch am ENDE einer Uebertragung/bei `nlst()`),
  nicht einen Abbruch WAEHREND der Uebertragung bei 11% - die
  Diagnose war also fuer ein aehnlich aussehendes, aber tatsaechlich
  anderes Problem korrekt, traf aber nicht das hier vorliegende.

  **v1.5.1 - ZWISCHENSCHRITT: Prozess-Isolation (loeste das Problem noch
  NICHT vollstaendig, siehe v1.5.2 fuer die tatsaechliche Loesung).** Um
  die vsftpd-Theorie aus v1.5.0 endgueltig zu pruefen, wurde ein KOMPLETT
  EIGENSTAENDIGES Diagnose-Skript erstellt (`ftps_test_minimal.py`, als
  exe via eigenem GitHub-Actions-Workflow `build-ftps-test.yml` gebaut,
  da der Nutzer keine `.py`-Dateien direkt ausfuehren kann) - voellig
  unabhaengig von Flask/MQTT/Threading, nur reines `ftplib`. Ergebnis,
  in zwei Schritten:
  1. Erster Testlauf (mit No-Unwrap-Trick): Datei wurde **VOLLSTAENDIG
     (100%) uebertragen**, brach aber bei der Abschluss-Bestaetigung
     mit `426 Failure reading network stream` ab - ein voellig anderes
     Symptom als der bisherige 11%-Abbruch! Das allein war schon der
     entscheidende Hinweis: ausserhalb der App kommt der Upload viel
     weiter als innerhalb.
  2. Zweiter Testlauf (Vergleichsskript mit ZWEI automatischen Tests:
     Test A = normales `unwrap()`, Test B = No-Unwrap-Trick):
     **Test A war ein VOLLSTAENDIGER ERFOLG** ("226 Transfer complete."),
     Test B scheiterte wie erwartet am Abschluss (426-Fehler).
  **Schlussfolgerung (zum damaligen Zeitpunkt, spaeter praezisiert):**
  Standard-`ftplib`-Verhalten funktioniert einwandfrei, WENN es
  ausserhalb der App als eigener Prozess laeuft. Vermutung war zunaechst
  **Ressourcen-/Scheduling-Konkurrenz zwischen zwei Python-Threads im
  selben Prozess** (GIL-Kontention waehrend TLS-Handshake-Schritten).
  **Implementierte Aenderung (v1.5.1):**
  - `_storbinary_no_unwrap()` entfernt, `ImplicitFtpTls` wieder auf
    reines Standardverhalten zurueckgesetzt (kein Override mehr noetig).
  - **Der komplette FTPS-Upload laeuft seitdem in einem eigenen
    Betriebssystem-PROZESS statt einem Thread.** Neue Funktion
    `_run_ftps_upload_worker(argv)`: fuehrt NUR den Upload durch (kein
    Flask, kein MQTT, keine `DashboardApp`), meldet Fortschritt/Ergebnis
    als JSON-Zeilen auf stdout. Ausgeloest ueber einen Sentinel-
    Kommandozeilen-Parameter `--ftps-upload-worker <ip> <access_code>
    <datei> <ziel>`, mit dem sich die exe/das Skript selbst per
    `subprocess.Popen([sys.executable, ...])` erneut aufruft.
  - **Wichtig fuer die Code-Struktur:** Der Sentinel-Check
    (`if len(sys.argv) > 1 and sys.argv[1] == "--ftps-upload-worker":
    ... sys.exit(0)`) sitzt bewusst ganz frueh im Modul, DIREKT nach der
    `ImplicitFtpTls`-Klasse und VOR `dash = DashboardApp()` - andernfalls
    wuerde der Kindprozess unnoetig auch alle Drucker-Verbindungen
    aufbauen und einen zweiten Flask-Server versuchen zu starten. Bei
    kuenftigen Refactorings diese Reihenfolge unbedingt beibehalten.
  - `PrinterConnection._ftps_upload_once()` startet den Subprozess,
    liest dessen stdout zeilenweise (JSON: `{"type": "progress", ...}`,
    `{"type": "done", ...}`, `{"type": "error", ...}`) und uebersetzt
    das in `on_progress()`-Aufrufe bzw. eine `RuntimeError` mit Byte-
    Stand, exakt wie vorher aus Sicht des Aufrufers (`send_print()`,
    `DashboardApp.start_confirm_print_job()` etc. mussten NICHT
    angepasst werden - gilt weiterhin in v1.5.2).
  - Diagnose-Tool `ftps_test_minimal.py` (Version 2, mit automatischem
    A/B-Vergleichstest) plus `.github/workflows/build-ftps-test.yml`
    wurden dem Nutzer separat als eigenstaendiges Mini-Repo/Zip
    bereitgestellt - nicht Teil des Haupt-Dashboards, aber nuetzlich
    fuer aehnliche Diagnosen in Zukunft.

  **v1.5.2 - TATSAECHLICHE URSACHE: gleichzeitige MQTT- + FTPS-
  Verbindung, nicht Python-Threading.** Beim echten Test gegen X1C
  scheiterte der Upload trotz vollstaendiger Prozess-Isolation (v1.5.1)
  ERNEUT, mit demselben Byte-Bereich (65536-73728) wie zuvor. Das
  widerlegt die GIL-/Thread-Kontentions-Theorie aus v1.5.1 endgueltig:
  ein komplett separater Betriebssystem-Prozess kann per Definition
  nicht am Python-GIL des Hauptprozesses "hungern". Was in ALLEN
  bisherigen Versuchen (Thread wie Prozess) unveraendert blieb: die
  MQTT-Verbindung im Hauptprozess lief durchgehend weiter, waehrend die
  FTPS-Datenverbindung parallel dazu aufgebaut wurde. Das Standalone-
  Diagnoseskript aus v1.5.1 hatte dagegen NIE eine MQTT-Verbindung
  offen. **Schlussfolgerung: der Drucker (X1-Serie) kann eine aktive
  MQTT-Verbindung und eine neue, datenintensive FTPS-Verbindung
  offenbar nicht zuverlaessig gleichzeitig bedienen** - vermutlich eine
  Einschraenkung des eingebetteten Netzwerk-Stacks bei gleichzeitiger
  Auslastung durch zwei TLS-Sitzungen. Das erklaert auch, warum A1 Mini
  nicht betroffen ist (vermutlich robusterer Netzwerk-Stack) und warum
  FileZilla/das Standalone-Testskript immer funktionierten (dort war nie
  eine parallele MQTT-Verbindung zum selben Drucker aktiv).
  **Implementierte Aenderung:**
  - `PrinterConnection` bekommt drei neue Methoden: `pause_mqtt()`
    (trennt die MQTT-Verbindung und unterdrueckt automatisches
    Reconnect via ein neues `self._paused`-Flag, das `_connect_loop()`
    respektiert), `resume_mqtt()` (hebt die Pause wieder auf), und
    `wait_for_mqtt_reconnect(timeout)` (blockierendes Warten bis
    `status["connected"]` wieder `True` ist, mit Timeout).
  - `send_print()` ruft jetzt `pause_mqtt()` VOR dem FTPS-Upload auf.
    Bei **Erfolg** wird `resume_mqtt()` + `wait_for_mqtt_reconnect(15)`
    aufgerufen, BEVOR `_request_print()` (das MQTT-Kommando fuer den
    Druckstart) gesendet wird - die Verbindung muss dafuer wieder aktiv
    sein. Bei **Fehlschlag** wird `resume_mqtt()` zwar auch aufgerufen
    (Verbindung soll sich im Hintergrund von selbst erholen), aber
    bewusst NICHT blockierend auf den Reconnect gewartet - der Fehler
    soll dem Nutzer sofort angezeigt werden, nicht erst nach bis zu 15s
    zusaetzlicher Wartezeit (siehe Test unten, das hat die Fehler-
    Rueckmeldung von ca. 20s auf ca. 5s beschleunigt).
  - `_connect_loop()` prueft `self._paused` am Anfang jeder Iteration
    und ueberspringt in dem Fall den Verbindungsaufbau komplett (statt
    wie vorher automatisch nach wenigen Sekunden neu zu verbinden).
  **Getestet (ohne echten Drucker):** Isolierte Tests fuer
  `pause_mqtt()`/`resume_mqtt()`/`wait_for_mqtt_reconnect()` mit einem
  Fake-MQTT-Client (verifiziert: Disconnect wird ausgeloest, Status
  wird korrekt gesetzt, Timeout-Verhalten korrekt); Test, dass
  `_connect_loop()` waehrend der Pause KEINEN Verbindungsversuch
  unternimmt; Test, dass nach `resume_mqtt()` automatisch neu verbunden
  wird; Test der Aufrufreihenfolge in `send_print()` (pause → Upload →
  bei Erfolg: resume + wait, bei Fehler: nur resume, kein wait) per
  Mock; vollstaendiger Async-Confirm-Flow-Test bestaetigt sowohl die
  korrekte Funktion als auch die beschleunigte Fehler-Rueckmeldung
  (ca. 5s statt vorher ca. 20s bei einem fehlgeschlagenen Upload).
  **Ein Test gegen einen echten X1C/X1E mit dieser MQTT-Pause-Loesung
  konnte in dieser Umgebung nicht durchgefuehrt werden** - Bestaetigung
  durch den Nutzer steht zum Zeitpunkt dieser Übergabe noch aus. Sollte
  auch das nicht helfen, waere der naechste Verdacht ein generelleres
  Netzwerk-/Bandbreitenproblem statt einer reinen Verbindungsanzahl-
  Beschraenkung - dann waere ein Wireshark-Mitschnitt waehrend eines
  Uploads (mit UND ohne aktive MQTT-Verbindung, zum direkten Vergleich)
  der naechste sinnvolle Schritt.
  **v1.5.2 WAR ERNEUT EINE FALSCHE FAEHRTE - siehe v1.5.3 unten fuer die
  tatsaechliche, bestaetigte Ursache.** Trotz MQTT-Pause scheiterte der
  Upload beim echten Test auf X1C wieder exakt identisch (73728 Bytes),
  was die "gleichzeitige Verbindung"-Theorie ebenfalls widerlegte.

  **v1.5.3 - TATSAECHLICHE, BESTAETIGTE URSACHE: Selbstaufruf-Muster
  wird von Windows Defender als verdaechtig eingestuft.** Der
  entscheidende Vergleichstest: Nutzer fuehrte auf einem komplett
  isolierten Testnetzwerk (nur Windows Defender, kein Firmen-Proxy/AV)
  mit EXAKT DERSELBEN DATEI nacheinander (a) das Dashboard und (b) das
  eigenstaendige Diagnose-Tool (`ftps_test_minimal.py`/`FtpsTest.exe`)
  aus. Ergebnis: **Dashboard scheiterte identisch bei 73728 Bytes (11%),
  das Standalone-Tool uebertrug im selben Moment, im selben Netzwerk,
  mit derselben Datei erfolgreich 100% ("226 Transfer complete").** Das
  schliesst Netzwerk, Firmen-Sicherheitssoftware UND jede TLS-/Threading-
  /Verbindungs-Theorie endgueltig aus - der einzige verbleibende
  Unterschied zwischen beiden war der Programm-Aufrufmechanismus:
  - Standalone-Tool: normaler Programmstart durch den Nutzer (Doppelklick).
  - Dashboard (bis v1.5.2): rief sich SELBST mit einem versteckten
    Kommandozeilen-Argument (`--ftps-upload-worker`) erneut auf, um den
    Upload in einem separaten Prozess durchzufuehren (die Prozess-
    Isolation aus v1.5.1 war technisch korrekt umgesetzt - nur der
    AUFRUFMECHANISMUS war das eigentliche Problem, nicht die
    Prozess-Isolation an sich).
  **Erklaerung:** Ein Programm, das eine Kopie von sich selbst mit einem
  versteckten Kommandozeilen-Flag startet, ist ein Verhaltensmuster, das
  Sicherheitssoftware wie Windows Defender aehnlich wie manche
  Schadsoftware-Lademechanismen (z. B. Dropper/Loader-Patterns)
  behandeln kann - mit moeglichen Auswirkungen auf den Netzwerkverkehr
  des betroffenen Prozesses (z. B. durch Echtzeitueberwachung/AMSI-
  Scanning, das TLS-Handshake-Timing stoert), OHNE dass irgendetwas
  sichtbar blockiert oder eine Warnung angezeigt wird - was erklaert,
  warum dieses Verhalten so schwer zu diagnostizieren war.
  **Implementierte Aenderung:**
  - Neue Datei `ftps_upload_helper.py`: eigenstaendiges Skript mit der
    kompletten FTPS-Upload-Logik (eigene, minimale Kopie von
    `ImplicitFtpTls` + Hauptfunktion), das JSON-Fortschritts-/
    Ergebniszeilen auf stdout ausgibt - vom Aufruf-Interface her
    identisch zum bisherigen `_run_ftps_upload_worker()`.
  - Neue Funktion `_find_ftps_upload_helper()` in `app.py`: sucht nach
    `FtpsUploadHelper.exe` (Windows) bzw. `FtpsUploadHelper` (macOS/
    Linux) im selben Ordner wie die Haupt-exe (`base_dir()`).
  - `PrinterConnection._ftps_upload_once()`: ruft jetzt bevorzugt die
    gefundene Helfer-exe direkt auf (`subprocess.Popen([helper_path,
    ip, access_code, local_path, remote_name])`) - KEIN Selbstaufruf
    mehr. Der alte Sentinel-Mechanismus (`_run_ftps_upload_worker()` +
    der frueh im Modul plazierte `--ftps-upload-worker`-Check) bleibt
    als Fallback bestehen, falls die Helfer-exe (noch) nicht gefunden
    wird (z. B. im Entwicklungsbetrieb ohne vorherigen Build, oder
    falls jemand nur `app.py` ohne die separate Helfer-exe verteilt).
  - `pause_mqtt()`/`resume_mqtt()`/`wait_for_mqtt_reconnect()` aus
    v1.5.2 wurden NICHT zurueckgebaut - sie schaden nicht und bleiben
    als zusaetzliche, risikoarme Vorsichtsmassnahme bestehen (auch wenn
    sie sich als nicht ursaechlich fuer das eigentliche Problem erwiesen
    haben).
  - **Build-Workflow (`build-exe.yml`) grundlegend angepasst:** baut
    jetzt PRO PLATTFORM zwei Executables (`DruckerDashboard` +
    `FtpsUploadHelper`) und packt beide gemeinsam in ein Zip, da sie im
    selben Ordner ausgeliefert werden muessen (`_find_ftps_upload_helper()`
    sucht relativ zum Ordner der Haupt-exe). Windows nutzt dafuer
    PowerShells eingebautes `Compress-Archive` (keine zusaetzliche
    Tool-Abhaengigkeit), macOS weiterhin `zip -j` (bewahrt das
    Exec-Bit fuer beide Binaries).
  **Getestet (ohne echten Drucker):** `_find_ftps_upload_helper()` mit
  und ohne vorhandene Helfer-Datei verifiziert; `_ftps_upload_once()`
  mit einem Fake-Helfer-Skript, das die JSON-Kommunikation exakt
  nachbildet (Progress + Done) - bestaetigt, dass die Helfer-exe
  bevorzugt und korrekt angesprochen wird; Fallback-Pfad (kein Helfer
  vorhanden) weiterhin funktionsfaehig; vollstaendiger Async-Confirm-
  Flow-Test weiterhin erfolgreich. **Ein Test gegen einen echten
  X1C/X1E mit dieser Loesung konnte in dieser Umgebung nicht
  durchgefuehrt werden** - Bestaetigung durch den Nutzer stand zum
  Zeitpunkt dieser Übergabe noch aus, ist aber durch den vorangegangenen
  direkten A/B-Vergleichstest des Nutzers (Standalone-Tool vs.
  damaliges Dashboard, identische Datei/Netzwerk) außergewöhnlich gut
  abgesichert - das war der erste Fall in der gesamten Debugging-
  Chronologie, bei dem der einzige verbleibende Unterschied klar
  identifizierbar UND eine bekannte, dokumentierte Klasse von Sicherheits-
  software-Verhalten war (nicht nur eine plausible Theorie).

  **v1.5.3 WAR EBENFALLS EINE FALSCHE FAEHRTE - siehe v1.5.4 unten fuer
  die tatsaechliche, endgueltig bestaetigte Ursache.** Der Nutzer testete
  `FtpsUploadHelper.exe` komplett eigenstaendig (Dashboard vollstaendig
  geschlossen, Helfer-exe manuell von der Kommandozeile mit den
  Positions-Argumenten aufgerufen) - und selbst DANN scheiterte der
  Upload identisch bei 73728 Bytes. Das widerlegte die "Selbstaufruf-
  Muster wird als verdaechtig eingestuft"-Theorie endgueltig: die
  Helfer-exe ist ein voellig normales, unabhaengig gestartetes Programm
  ohne jeden Bezug zum Dashboard-Prozess, und scheiterte trotzdem exakt
  gleich.

  **v1.5.4 - TATSAECHLICHE, ENDGUELTIG BESTAETIGTE URSACHE: fehlende
  TLS-Session-Wiederverwendung - eine SELBST VERURSACHTE Regression.**
  Nachdem auch die separate Helfer-exe eigenstaendig scheiterte, blieb
  nur noch ein direkter Code-Vergleich zwischen der scheiternden
  `ftps_upload_helper.py` und dem erfolgreichen `ftps_test_minimal.py`
  (Test A). Der entscheidende Unterschied: `ftps_test_minimal.py`
  ueberschreibt `ntransfercmd()` explizit mit
  `session=self.sock.session`, waehrend `ftps_upload_helper.py` (und
  `app.py`s `ImplicitFtpTls` seit v1.4.5) KEIN solches Override hatte,
  in der Annahme, Pythons `ftplib.FTP_TLS.ntransfercmd()` wuerde das
  bereits automatisch tun. **Diese Annahme war schlicht falsch** -
  verifiziert per `inspect.getsource(ftplib.FTP_TLS.ntransfercmd)`
  direkt in diesem Projekt (Python 3.12): die eingebaute Methode
  uebergibt beim Wrap der Datenverbindung nur `server_hostname=self.host`,
  OHNE jedes `session=`-Argument. Es fand also seit v1.4.5 (als das
  urspruengliche `ntransfercmd()`-Override entfernt wurde) UEBERHAUPT
  KEINE TLS-Session-Wiederverwendung mehr fuer die Datenverbindung
  statt - fuer die X1-Serie (vsftpd mit `require_ssl_reuse`, siehe
  v1.5.0-Recherche weiter oben) fatal.
  **Das bedeutet: die urspruengliche vsftpd/Session-Reuse-Diagnose aus
  v1.5.0 war INHALTLICH KORREKT.** Sie wurde damals nur falsch
  umgesetzt und getestet: `_storbinary_no_unwrap()` (v1.5.0) entfernte
  zwar das problematische `unwrap()` am Ende, ergaenzte aber NIE die
  fehlende Session-Wiederverwendung beim Verbindungsaufbau (da zu dem
  Zeitpunkt faelschlich angenommen wurde, das sei bereits Standard-
  verhalten). Der v1.5.0-Test war also faktisch ein Test von "kein
  `unwrap()` UND weiterhin keine Session-Wiederverwendung" - beide
  fehlerhaft dokumentierten/ungetesteten Annahmen zusammen fuehrten zur
  falschen Schlussfolgerung "vsftpd-Theorie widerlegt".
  **Implementierte Aenderung:**
  - `ImplicitFtpTls` in `app.py` UND `ftps_upload_helper.py` bekommt
    wieder ein `ntransfercmd()`-Override, das `session=self.sock.session`
    beim Wrap der Datenverbindung uebergibt - exakt der Code, der im
    Diagnose-Testskript (Test A) nachweislich funktioniert hat. Normales
    `unwrap()`-Verhalten (kein Override von `storbinary()` mehr noetig)
    bleibt bestehen, ebenfalls wie in Test A.
  - Beide Docstrings wurden korrigiert, um die widerlegte "ist bereits
    Standardverhalten"-Annahme zu entfernen und stattdessen explizit auf
    die Verifikation per `inspect.getsource()` zu verweisen - falls
    jemand in Zukunft wieder versucht sein sollte, dieses Override als
    "unnoetig" zu entfernen, sollte der Docstring das verhindern.
  **Getestet (ohne echten Drucker):** `inspect.getsource()`-basierte
  Tests bestaetigen sowohl fuer `app.py` als auch `ftps_upload_helper.py`,
  dass `ntransfercmd` jetzt ueberschrieben ist und `session=self.sock.session`
  sowie `server_hostname=self.host` enthaelt; vollstaendiger Async-
  Confirm-Flow-Test weiterhin erfolgreich. **Ein Test gegen einen echten
  X1C/X1E mit dieser Loesung konnte in dieser Umgebung nicht durchgefuehrt
  werden**, ist aber die bislang am besten abgesicherte Loesung der
  gesamten Chronologie: sie entspricht buchstaeblich dem vom Nutzer selbst
  verifizierten, erfolgreichen Referenz-Code (Test A aus
  `ftps_test_minimal.py`), Zeile fuer Zeile.
  **KORRIGIERTES Lesson Learned (das vorherige, in v1.5.3 dokumentierte
  "Lesson Learned" war selbst Teil der Fehleinschaetzung und wird hier
  ersetzt):** Der eigentliche Fehler zog sich durch mehrere Versionen:
  in v1.4.5 wurde eine Code-Vereinfachung (Entfernen des `ntransfercmd()`-
  Overrides) vorgenommen, gestuetzt auf eine NICHT VERIFIZIERTE Annahme
  ueber Pythons Standardverhalten. Diese unbelegte Annahme wurde
  anschliessend ueber mehrere weitere Versionen (v1.4.5 bis v1.5.3)
  unhinterfragt fortgeschrieben, obwohl sie bei jeder folgenden
  Fehlersuche staendig neu haette challenged werden koennen. Erst der
  Vergleich mit dem Nutzer-eigenen, tatsaechlich funktionierenden Referenz-
  Code (nicht mit einer Web-Recherche oder einer weiteren Theorie) deckte
  die falsche Annahme auf. **Die zentrale Lektion:** Aussagen ueber das
  Verhalten von Standardbibliotheken ("X macht das bereits automatisch")
  sollten nicht aus Erinnerung/Training uebernommen, sondern bei
  sicherheitsrelevanten oder fehleranfaelligen Code-Pfaden aktiv mit
  `inspect.getsource()` oder aehnlichen Mitteln gegen die tatsaechlich
  installierte Version verifiziert werden - besonders wenn genau diese
  Annahme die Grundlage fuer das Entfernen von Code ist. Ein einziger
  `inspect.getsource(ftplib.FTP_TLS.ntransfercmd)`-Aufruf haette diesen
  gesamten Irrweg (v1.4.5 bis v1.5.3, mehrere fehlgeschlagene
  Alternativ-Theorien) von Anfang an vermieden.

  **v1.5.5 - Folgefehler nach erfolgreichem FTPS-Fix: falsche AMS-
  Zuordnung bei Verbundwerkstoffen.** Nachdem der FTPS-Upload seit
  v1.5.4 zuverlaessig funktioniert (vom Nutzer fuer PLA auf X1C und X1E
  bestaetigt), meldete der Nutzer ein neues, unabhaengiges Problem:
  Drucke mit **ASA-CF** wurden korrekt uebertragen und gestartet,
  blieben dann aber beim Materialladen haengen. Nach Ausschluss von
  Hardware-Ursachen (gehaertete Duese vorhanden, keine AMS-HT
  angeschlossen) fiel bei Code-Review auf: `_find_matching_tray()`
  verglich Materialtypen per reinem Teilstring-Test
  (`want_type not in tray_type and tray_type not in want_type`) - das
  hat einen gefaehrlichen blinden Fleck, da "ASA" ein Teilstring von
  "ASA-CF" ist (ebenso "PLA" in "PLA-CF", "PETG" in "PETG-CF" usw.).
  Ein Fach mit reinem ASA konnte dadurch bei uebereinstimmender Farbe
  faelschlich als passende automatische Zuordnung fuer ein ASA-CF-
  Filament vorgeschlagen werden. Wurde dieser Vorschlag vom Nutzer
  uebernommen (Standard-Verhalten im Dialog), sendete das Dashboard die
  falsche Fach-Nummer an den Drucker; beim Laden erkennt der RFID-Chip
  im Fach ein anderes Material als im Slicer hinterlegt, was am Drucker
  typischerweise eine Bestaetigungs-Abfrage auf dem Display ausloest -
  ohne jemanden vor Ort sieht das wie ein Haengenbleiben aus.
  **Implementierte Aenderung:** Neue Funktion `_types_compatible(want_type,
  tray_type)` ersetzt die rohe Teilstring-Pruefung in
  `_find_matching_tray()`. Logik: beide Typ-Strings werden am ersten "-"
  in Basis-Name und Suffix aufgeteilt (`"ASA-CF".partition("-")` →
  Basis `"ASA"`, Suffix `"CF"`); **die Suffixe muessen exakt
  uebereinstimmen** (leerer Suffix bei unverstaerkten Materialien zaehlt
  als eigener Wert, der nicht zu einem gefuellten Suffix passt), erst
  DANACH darf der Basis-Name weiterhin locker verglichen werden (fuer
  Faelle wie "PLA" vs. "PLA BASIC", die weiterhin funktionieren sollen).
  Das schliesst systematisch alle Verbundwerkstoff-Kombinationen aus
  (PLA-CF, PETG-CF, PA-CF, ABS-GF, PPS-CF usw. koennen nie mehr mit
  ihrer unverstaerkten Grundvariante verwechselt werden), nicht nur den
  konkret gemeldeten ASA/ASA-CF-Fall.
  **Getestet:** `_types_compatible()` isoliert fuer alle relevanten
  Faelle (ASA vs. ASA-CF in beide Richtungen falsch; PLA-CF, PETG-CF,
  PA-CF, ABS-GF vs. ihre Grundvariante ebenfalls falsch; exakte Matches
  weiterhin wahr; lockere Basis-Matches ohne Suffix wie "PLA"/"PLA
  BASIC" weiterhin wahr; gleiches Suffix mit lockerer Basis wie
  "PLA-CF"/"PLA BASIC-CF" weiterhin wahr; leere Typen weiterhin nicht
  blockierend). `_find_matching_tray()` mit dem exakten Bug-Szenario
  (schwarzes ASA-CF-Filament, AMS hat sowohl ein schwarzes ASA- als
  auch ein schwarzes ASA-CF-Fach): waehlt jetzt korrekt das ASA-CF-Fach,
  ueberspringt das ASA-Fach trotz Farb-Uebereinstimmung. Vollstaendiger
  End-to-End-Test ueber `POST /print/prepare` mit derselben Ausgangslage
  bestaetigt die korrekte Vorauswahl (`suggested_tray`) bis in die
  tatsaechliche API-Antwort hinein.
  **Fuer die Weiterarbeit:** Dieselbe Problemklasse (Teilstring-
  Ueberschneidungen) koennte theoretisch auch bei anderen, bisher nicht
  bekannten Bambu-Materialbezeichnungen mit anderer Suffix-Konvention
  auftreten (z. B. falls Bambu je ein Material ohne "-" als Trenner
  einfuehrt, das trotzdem eine Verbundwerkstoff-Variante ist) - aktuell
  nicht bekannt, aber falls in Zukunft ein aehnliches Symptom mit einem
  anderen Materialpaar auftritt, zuerst `_types_compatible()` mit den
  konkreten Typ-Strings durchtesten, bevor eine neue Ursache vermutet
  wird.

  **v1.5.6 - Folgefehler nach v1.5.5: AMS-Zuordnung war schon korrekt,
  trotzdem Haengenbleiben beim Materialladen.** Der Nutzer meldete
  zurueck: das ASA-CF-Fach wurde bereits in v1.5.4 korrekt vorgeschlagen
  (der Drucker hatte tatsaechlich ASA-CF geladen) - die v1.5.5-Diagnose
  (Verbundwerkstoff-Verwechslung) war also fuer DIESEN konkreten Fall
  nicht die Ursache (der Fix selbst bleibt trotzdem sinnvoll fuer den
  allgemeinen Fall). Wichtige Zusatzinfo vom Nutzer: keine
  Fehlermeldung am Display, Material wurde schon mehrfach erfolgreich
  gedruckt (kein grundsaetzliches Erstdruck-Problem). Da eine "falsche
  AMS-Zuordnung mit RFID-Mismatch" typischerweise eine sichtbare
  Bestaetigungs-Abfrage ausloest, aber KEINE Fehlermeldung auftrat,
  wurde der Verdacht auf das MQTT-Kommando selbst gelenkt: ein
  Vergleich des tatsaechlich gesendeten `project_file`-Befehls mit
  mehreren unabhaengig dokumentierten, als "funktioniert zuverlaessig"
  bestaetigten Referenz-Payloads (Cinder's Blog "Bambu AMS Filament
  Mapping"; Doridian/OpenBambuAPI auf GitHub) zeigte: unser Befehl
  enthielt nur eine Teilmenge der Felder, die Bambu Studio selbst
  sendet. Insbesondere fehlte **`bed_type`** komplett - ohne dieses
  Feld ist unklar, welchen Druckbett-Typ die Firmware fuer den
  weiteren Startablauf annimmt, was bei anspruchsvolleren Materialien
  (hoehere Bett-/Duesentemperatur, wie ASA-CF) eher zu Problemen fuehren
  kann als bei unkritischeren Materialien wie PLA - was zur beobachteten
  Materialabhaengigkeit passt. Ebenfalls fehlten `subtask_name`,
  `project_id`, `profile_id`, `task_id` (laut OpenBambuAPI-Spezifikation
  fuer lokale Drucke immer `"0"`, aber offenbar Teil des vollstaendigen,
  von der Firmware erwarteten Befehlsformats).
  **Implementierte Aenderung:** `_request_print()` sendet jetzt den
  vollstaendigen, dokumentierten Feldsatz: `"bed_type": "auto"` (laesst
  die Firmware selbst anhand der eingelegten Druckplatte entscheiden -
  die sicherste Wahl, keine Annahme ueber die tatsaechlich verwendete
  Platte), `"subtask_name"` (Auftragsname, aus dem Dateinamen ohne
  `.gcode.3mf`-Endung abgeleitet - zusaetzlicher Vorteil: der Drucker
  zeigt jetzt einen sinnvollen Namen statt eines leeren/generischen
  Werts an), sowie `"project_id"`, `"profile_id"`, `"task_id"` (alle
  `"0"`, wie fuer lokale/nicht-Cloud-Drucke dokumentiert).
  **Getestet (ohne echten Drucker):** vollstaendige Payload-Struktur
  gegen einen simulierten MQTT-Client verifiziert (alle neuen Felder
  korrekt gesetzt, `ams_mapping`/`use_ams` weiterhin korrekt aus der
  Nutzer-Zuordnung uebernommen); `subtask_name`-Extraktion fuer mehrere
  Dateinamen-Varianten getestet (inkl. Namen mit mehreren Punkten);
  vollstaendiger End-to-End-Test ueber `send_print()`. **Ein Test gegen
  einen echten Drucker mit ASA-CF konnte in dieser Umgebung nicht
  durchgefuehrt werden** - Bestaetigung durch den Nutzer stand zum
  Zeitpunkt dieser Übergabe noch aus.
  **Fuer die Weiterarbeit, falls der Fehler nach v1.5.6 weiterhin
  auftritt:** Ein MQTT-Sniffer (z. B. MQTT Explorer, mosquitto_sub)
  parallel zu Bambu Studio mitlaufen lassen und den *tatsaechlich* von
  Bambu Studio gesendeten `project_file`-Befehl fuer denselben Druck
  direkt mit unserem vergleichen (Byte-fuer-Byte-JSON-Diff) waere der
  naechste, praeziseste Schritt - zuverlaessiger als weitere
  Community-Referenz-Payloads zu vergleichen, da es den tatsaechlichen
  Befehl DIESES Druckers/dieser Firmware-Version zeigt.

  **v1.5.7 - X1C/X1E jetzt vom Nutzer bestaetigt funktionsfaehig, dafuer
  A1 Mini kaputt: echter Zielkonflikt zwischen Druckerfamilien
  entdeckt.** Der Nutzer bestaetigte: X1C und X1E uebertragen und
  starten Drucke jetzt zuverlaessig (v1.5.4-v1.5.6 haben ihr Ziel
  erreicht). ABER: der A1 Mini, der laut Nutzer in einer fruehen
  Version (vor der Session-Reuse-Einfuehrung in v1.5.4) bereits
  einwandfrei funktioniert hatte, scheiterte jetzt neu mit einem
  bisher unbekannten Fehlerbild: `The read operation timed out` -
  und zwar erst bei **exakt 100% uebertragenen Bytes** (`390206/390206`).
  Das ist ein voellig anderes Symptom als der X1-Abbruch (der brach
  waehrend der Uebertragung bei ~11% ab) - hier wird die komplette
  Datei erfolgreich gesendet, aber das Lesen der Server-Abschluss-
  bestaetigung (die "226 Transfer complete"-Antwort) blockiert bis zum
  Timeout. **Ursache:** Die in v1.5.4 eingefuehrte TLS-Session-
  Wiederverwendung (`session=self.sock.session` in `ntransfercmd()`),
  die fuer die X1-Serie zwingend noetig ist (vsftpd mit
  `require_ssl_reuse`), scheint beim A1 Mini genau umgekehrt zu wirken:
  sein leichterer, vermutlich ESP32-basierter FTPS-Server kommt mit
  einer wiederverwendeten TLS-Sitzung fuer die Datenverbindung nicht
  klar und schliesst die Verbindung nach der Uebertragung nicht wie
  erwartet ab (oder sendet die Abschluss-Antwort nicht in einer Weise,
  die unser Client noch korrekt zuordnen kann). **Beide Druckerfamilien
  brauchen also nachweislich GEGENSAETZLICHES Verhalten** - es gibt
  keine einzelne Einstellung, die fuer beide gleichzeitig korrekt ist.
  **Implementierte Aenderung:**
  - `ImplicitFtpTls` (in `app.py` UND `ftps_upload_helper.py`) bekommt
    einen neuen Konstruktor-Parameter `reuse_session: bool = True`.
    `ntransfercmd()` uebergibt `session=self.sock.session` nur noch,
    wenn `reuse_session` gesetzt ist; sonst wird die Datenverbindung wie
    vor v1.5.4 ohne Sitzungs-Wiederverwendung gewrappt.
  - `ftps_upload_helper.py`s `main()` akzeptiert ein optionales 5.
    Kommandozeilen-Argument ("1"/"0") fuer `reuse_session` (Standard
    "1", falls weggelassen - fuer Abwaertskompatibilitaet bei manuellem
    Aufruf). Analog fuer `_run_ftps_upload_worker()` in `app.py` (der
    Fallback-Sentinel-Mechanismus, falls die Helfer-exe fehlt).
  - `PrinterConnection._ftps_upload()` (der 3-Versuche-Retry-Wrapper)
    **alterniert jetzt zwischen den Versuchen**: Versuch 1 = mit
    Sitzungs-Wiederverwendung (`reuse_pattern = [True, False, True]`),
    Versuch 2 = ohne, Versuch 3 = wieder mit. Dadurch wird garantiert
    innerhalb der 3 Versuche fuer JEDES der beiden bekannten
    Druckerverhalten die passende Variante gefunden, ohne dass das
    Dashboard das Druckermodell vorher kennen muss. Die Fehlermeldung
    bei einem endgueltigen Fehlschlag nennt jetzt zusaetzlich, welche
    Variante bei welchem Versuch verwendet wurde (z. B. "Versuch 1 (mit
    Sitzungs-Wiederverwendung): ...").
  - `PrinterConnection._ftps_upload_once()` bekommt einen neuen
    Parameter `reuse_session: bool = True`, reicht ihn als 5. CLI-
    Argument an die Helfer-exe bzw. den Sentinel-Fallback durch.
  **Getestet (ohne echten Drucker):** Zwei Fake-Helfer-Skripte simulieren
  jeweils ein Druckerverhalten exakt nachgebildet vom real gemeldeten
  Symptom: (1) "A1-Mini-artig" - schlaegt bei `reuse=1` mit dem exakten
  gemeldeten Timeout-Fehler fehl, gelingt bei `reuse=0`; (2) "X1-artig"
  - schlaegt bei `reuse=0` fruehzeitig fehl (analog zum urspruenglichen
  X1-Symptom), gelingt bei `reuse=1`. In BEIDEN Faellen findet
  `_ftps_upload()` durch die Alternierung automatisch die passende
  Variante innerhalb der 3 Versuche, ohne manuelles Eingreifen. Fehler-
  Fall (beide Varianten schlagen fehl) zeigt korrekt beide Label in der
  zusammengefassten Fehlermeldung. Vollstaendiger Async-Confirm-Flow-
  Test weiterhin erfolgreich, inkl. Pruefung, dass die Fehlermeldung im
  Fehlerfall die neuen Label enthaelt.
  **Ein Test gegen einen echten A1 Mini mit dieser Loesung konnte in
  dieser Umgebung nicht durchgefuehrt werden** - Bestaetigung durch den
  Nutzer stand zum Zeitpunkt dieser Übergabe noch aus. Die X1C/X1E-
  Funktionsfaehigkeit sollte durch die Alternierung nicht negativ
  beeinflusst werden (Versuch 1 bleibt unveraendert "mit Reuse", was
  fuer die X1-Serie bereits nachweislich funktioniert - im Idealfall
  aendert sich fuer X1-Nutzer also gar nichts spuerbar, ausser dass der
  A1-Mini-Fall jetzt zusaetzlich abgedeckt ist).
  **Fuer die Weiterarbeit:** Sollte sich herausstellen, dass es noch
  weitere Druckermodelle mit einem DRITTEN, bisher unbekannten
  FTPS-Verhalten gibt, das mit BEIDEN Alternierungs-Varianten
  scheitert, waere der naechste Schritt, das erfolgreiche Verhalten
  fuer dieses Modell separat zu diagnostizieren (analog zum bisherigen
  Vorgehen: isoliertes Testskript, dann Vergleich) und ggf. eine
  dritte Variante in die Alternierung aufzunehmen (z. B. `reuse_pattern
  = [True, False, True]` auf eine laengere Sequenz erweitern, falls 3
  Versuche fuer 3 unterschiedliche Druckerverhalten nicht mehr reichen).
  Denkbar waere auch, das erfolgreiche `reuse_session`-Verhalten pro
  Drucker-Seriennummer in `config.json` zu merken (kein Neuraten bei
  jedem Druck mehr noetig) - aktuell nicht implementiert, da die
  Alternierung selbst bereits ausreichend zuverlaessig und einfach ist.

  **v1.5.8 - v1.5.7 WAR UNVOLLSTAENDIG: A1-Mini-Timeout trat AUCH ohne
  Sitzungs-Wiederverwendung auf, echte Ursache lag (auch) am TLS-
  Versions-Deckel.** Der Nutzer bestaetigte: X1C funktioniert weiterhin
  einwandfrei, der A1 Mini scheiterte aber weiterhin identisch - UND
  ZWAR BEI ALLEN 3 VERSUCHEN, also auch bei Versuch 2 (ohne Sitzungs-
  Wiederverwendung). Das widerlegt die alleinige "Sitzungs-
  Wiederverwendung ist die A1-Mini-Ursache"-Theorie aus v1.5.7
  eindeutig: der Timeout nach 100% uebertragenen Bytes trat identisch
  mit UND ohne `reuse_session` auf. Beim erneuten Abgleich mit der
  zuletzt beim Nutzer bestaetigt funktionierenden Version (v1.4.5) fiel
  ein zweiter, bisher uebersehener Unterschied auf: **der TLS-Versions-
  Deckel auf 1.2** (`ctx.maximum_version = ssl.TLSVersion.TLSv1_2`) war
  in v1.4.5 NICHT aktiv (wurde in v1.2.0 eingefuehrt, in v1.4.5 als
  unbestaetigte Vorsichtsmassnahme wieder entfernt, dann in v1.5.0 fuer
  die X1-Serie wieder eingefuehrt und seitdem unveraendert IMMER aktiv
  - auch fuer den A1 Mini, was in v1.5.7 uebersehen wurde). Es ist
  plausibel, dass der A1 Mini mit einer erzwungenen TLS-1.2-Verbindung
  (statt frei auszuhandeln, typischerweise TLS 1.3) beim saubereren
  Verbindungsabschluss ins Stocken geraet.
  **Implementierte Aenderung:** Statt eines einzelnen Schalters
  (`reuse_session`) gibt es jetzt zwei vollstaendige, benannte
  Verbindungsprofile (`FTPS_PROFILES` in `app.py`, `PROFILES` in
  `ftps_upload_helper.py` - inhaltlich identisch, aus technischen
  Gruenden in beiden Dateien dupliziert, da `ftps_upload_helper.py`
  komplett eigenstaendig als exe gebaut wird und keine Imports aus
  `app.py` haben kann):
  ```python
  {
      "x1": {"cap_tls12": True,  "reuse_session": True},
      "a1": {"cap_tls12": False, "reuse_session": False},
  }
  ```
  `_build_ftps_context(profile)` (app.py) / `_build_context(profile)`
  (ftps_upload_helper.py) bauen den SSL-Kontext je nach Profil auf -
  der TLS-1.2-Deckel wird nur noch fuer Profil "x1" gesetzt. Das 5.
  Kommandozeilen-Argument an die Helfer-exe/den Sentinel-Fallback ist
  jetzt ein Profilname-String ("x1"/"a1") statt "1"/"0". Die
  Alternierung in `_ftps_upload()` verwendet weiterhin dasselbe Muster
  (`profile_pattern = ["x1", "a1", "x1"]`) - X1-Nutzer bleiben also
  unveraendert beim ersten Versuch erfolgreich, A1-Mini-Nutzer sollten
  jetzt beim zweiten Versuch (Profil "a1": kein TLS-Deckel + keine
  Sitzungs-Wiederverwendung, exakt das v1.4.5-Verhalten) erfolgreich
  sein.
  **Getestet (ohne echten Drucker):** Zwei Fake-Helfer-Skripte, diesmal
  anhand des UEBERGEBENEN PROFILNAMENS (nicht mehr nur True/False)
  reagierend: (1) "A1-Mini-artig" - scheitert bei Profil "x1" mit dem
  exakten gemeldeten Timeout, gelingt bei Profil "a1"; (2) "X1-artig" -
  scheitert bei Profil "a1", gelingt bei Profil "x1" (unveraendert
  sofort im ersten Versuch, wie bereits in v1.5.7 verifiziert).
  Profilnamen-Aufloesung im Helferskript getestet (gueltige Namen "x1"/
  "a1", unbekannte Namen fallen sicher auf "x1" zurueck). Fehlerfall
  (beide Profile schlagen fehl) zeigt jetzt "Profil x1"/"Profil a1" in
  der zusammengefassten Fehlermeldung statt der vorherigen "mit/ohne
  Sitzungs-Wiederverwendung"-Formulierung. Vollstaendiger Async-
  Confirm-Flow-Test weiterhin erfolgreich.
  **Ein Test gegen einen echten A1 Mini mit dieser Loesung konnte in
  dieser Umgebung nicht durchgefuehrt werden** - Bestaetigung durch den
  Nutzer stand zum Zeitpunkt dieser Übergabe noch aus. Das ist jetzt
  der ZWEITE Versuch, den A1-Mini-Fall zu loesen (v1.5.7 reichte nicht
  aus) - falls Profil "a1" beim naechsten Test IMMER NOCH denselben
  Timeout zeigt, waere die naechste zu pruefende Variable die
  Blockgroesse (aktuell fest 8192 Bytes) oder der Verbindungs-Timeout
  (aktuell fest 25 Sekunden, siehe `ftp.connect(ip, 990, timeout=25)`)
  - beide waren in der v1.4.5-Basisversion identisch zu heute und daher
  bisher nicht als Verdaechtige betrachtet, sollten aber bei einem
  erneuten Fehlschlag nicht mehr ausgeschlossen werden.
  **Lesson Learned:** Nach der ersten (unvollstaendigen) Diagnose in
  v1.5.7 waere ein sorgfaeltigerer, VOLLSTAENDIGER Vergleich ALLER
  Unterschiede zur zuletzt bestaetigt funktionierenden Version (statt
  nur der einen naheliegendsten Variable) von Anfang an gruendlicher
  gewesen. Bei einem Regressionsfall (etwas, das FRUEHER nachweislich
  funktionierte, JETZT aber nicht mehr) ist ein systematischer Diff
  gegen die zuletzt bestaetigt funktionierende Version tendenziell
  zuverlaessiger als eine Einzelhypothese, auch wenn diese zunaechst
  plausibel erscheint - besonders wenn (wie hier) mehrere Aenderungen
  seit der letzten Bestaetigung akkumuliert wurden.

  **v1.5.9 - ENDGUELTIGE URSACHE GEFUNDEN: schlicht zu kurzes Timeout,
  nicht TLS.** Der Nutzer testete `FtpsUploadHelper.exe` mit Profil
  "a1" (= exakt die historisch bestaetigt funktionierende v1.4.5-
  Konfiguration) KOMPLETT EIGENSTAENDIG (Dashboard vollstaendig
  geschlossen) - und selbst DANN trat exakt derselbe Timeout auf
  ("The read operation timed out" bei 390206/390206 Bytes, 100%). Das
  ist der entscheidende Beleg: TLS-Konfiguration (Version, Sitzungs-
  Wiederverwendung) UND Dashboard-Kontext (MQTT-Pause, Subprozess-
  Isolation) sind damit BEIDE endgueltig als Ursache ausgeschlossen -
  der Fehler tritt identisch auf, wenn buchstaeblich nichts anderes als
  reines `ftplib` mit der historisch korrekten Konfiguration laeuft,
  voellig unabhaengig vom Dashboard. Da die Datei nachweislich
  VOLLSTAENDIG ankommt (100% in jedem einzelnen Testlauf ueber die
  gesamte Chronologie hinweg, nie ein Abbruch waehrend der eigentlichen
  Uebertragung), bleibt als einzig verbleibende Erklaerung: der A1 Mini
  braucht nach Abschluss der Datenuebertragung schlicht LAENGER als das
  bisherige **25-Sekunden-Zeitlimit**, um die Datei fertig zu
  verarbeiten (z. B. SD-Karten-Schreibvorgang, Pruefsumme) und seine
  "226 Transfer complete"-Abschluss-Antwort zu senden - das Dashboard
  gab vorzeitig auf, obwohl der Drucker die Datei laengst korrekt
  erhalten hatte und nur noch etwas Zeit brauchte, um das zu
  bestaetigen.
  **Implementierte Aenderung:** `ftp.connect(ip, 990, timeout=25)` auf
  `timeout=120` angehoben, in `ftps_upload_helper.py` UND `app.py`s
  Sentinel-Fallback (`_run_ftps_upload_worker()`). Dieser Timeout-Wert
  wird von `ftplib.FTP` fuer ALLE Socket-Operationen der Verbindung
  verwendet (nicht nur den initialen Verbindungsaufbau), betrifft also
  auch das Lesen der finalen Abschluss-Antwort nach `storbinary()`.
  Das aeussere `subprocess.Popen(...).wait(timeout=30)` in
  `_ftps_upload_once()` (app.py) musste NICHT angepasst werden: es
  greift erst NACH der zeilenweisen stdout-Leseschleife, die selbst
  kein eigenes Zeitlimit hat und beliebig lange auf den Kindprozess
  wartet - `proc.wait(timeout=30)` danach ist nur eine Formsache zum
  Einsammeln des bereits abgeschlossenen Prozesses, kein zusaetzliches
  Zeitlimit fuer die eigentliche FTP-Operation (per Code-Inspektion
  bestaetigt, nicht nur angenommen).
  **Getestet (ohne echten Drucker):** Fake-Helfer-Skript simuliert einen
  "langsamen, aber letztlich erfolgreichen" Drucker (Antwort kommt nach
  einer verzoegerten Zeitspanne, die frueher als Fehlschlag gegolten
  haette) - Upload gelingt jetzt korrekt, statt vorzeitig abzubrechen;
  vollstaendiger Async-Confirm-Flow-Test weiterhin erfolgreich; beide
  Timeout-Werte (`ftps_upload_helper.py` und `app.py`-Fallback) per
  Code-Inspektion auf den neuen Wert verifiziert.
  **Ein Test gegen einen echten A1 Mini konnte in dieser Umgebung nicht
  durchgefuehrt werden** - Bestaetigung durch den Nutzer stand zum
  Zeitpunkt dieser Übergabe noch aus. Das ist der DRITTE Anlauf fuer
  den A1-Mini-Fall (v1.5.7 und v1.5.8 reichten nicht aus). Sollte auch
  120 Sekunden nicht ausreichen, waere ein weiteres Anheben (z. B. auf
  300s) der naechste, sehr risikoarme Schritt - es gibt keinen Hinweis
  darauf, dass eine laengere Wartezeit selbst irgendein Problem
  verursachen wuerde, im Gegensatz zu den bisherigen TLS-Experimenten.
  **Lesson Learned (Ergaenzung zu v1.5.8):** Die "vollstaendige-
  Verbindungsprofile"-Analyse in v1.5.8 hat einen wichtigen Hinweis
  bereits selbst geliefert und dann nicht konsequent zu Ende verfolgt:
  das Symptom "Datei kommt zu 100% an, aber Abschluss-Antwort wird nie
  gelesen" beschreibt praezise ein TIMING-Problem (Timeout), nicht ein
  TLS-Konfigurationsproblem (das typischerweise die Uebertragung selbst
  stoeren wuerde, nicht nur das Lesen einer Antwort danach). Der
  Symptom-Text selbst ("The read operation timed out") war die ganze
  Zeit der staerkste Hinweis auf die Ursache. Bei einem `socket.timeout`/
  `TimeoutError` in einer Fehlermeldung sollte das Zeitlimit selbst
  immer eine der ersten zu pruefenden Variablen sein, nicht erst nach
  mehreren anderen Theorien.

  **NACHTRAG zu v1.5.9: Bestaetigung durch Nutzer ergab - Fehler
  bleibt bestehen, VIERTER Anlauf fuer A1 Mini noch offen.** Der Nutzer
  bestaetigte, dass der Fehler nach dem Timeout-Update weiterhin
  auftritt. Auf Nachfrage, ob es jetzt spuerbar laenger dauert (naeher
  an den neuen 120s) oder weiterhin gleich schnell wie vorher: die
  Antwort war uneindeutig ("dauert sehr lange, hat es aber vorher auch
  schon") - das laesst offen, ob das einzelne 120s-Zeitlimit pro
  Versuch tatsaechlich ausgeschoepft wird (was fuer "einfach noch mehr
  Zeit geben" spraeche) oder ob der Fehler weiterhin schnell auftritt
  (was gegen die reine Timeout-Theorie spraeche und eher auf eine
  aktiv zurueckgesetzte/vom Netzwerk gekappte Verbindung hindeuten
  wuerde, die nicht einfach durch laenger Warten geloest werden kann).
  **Fuer die Weiterarbeit:** Eine PRAeZISE Zeitmessung (Stoppuhr vom
  Start des Uploads bis zur finalen Fehlermeldung, in Sekunden) ist der
  naechste noetige Datenpunkt, um zwischen diesen beiden Erklaerungen zu
  unterscheiden - bisher nicht eingeholt, da der Fokus in derselben
  Nutzer-Ruecksprache auf ein zweites, neu gemeldetes Problem
  (Mehrfarb-Druck haengt beim Aufheizen, siehe v1.5.10 unten) verlagert
  wurde. Der A1-Mini-FTPS-Fall bleibt damit zum Zeitpunkt dieser
  Uebergabe ungeloest - siehe Abschnitt 7 fuer den vollstaendigen
  Status und naechste Schritte.

  **v1.5.10 - NEUES, EIGENSTAENDIGES PROBLEM: Mehrfarb-/Mehrmaterial-
  Druck haengt beim Aufheizen des Druckbetts (unabhaengig vom FTPS-
  Thema, betrifft X1C).** Waehrend der A1-Mini-FTPS-Fall noch offen
  war, meldete der Nutzer ein NEUES Symptom bei einem X1C: bei einem
  Mehrfarb-Druck (2-3 verschiedene Filamente, u. a. mit geringer
  Farbabweichung wie Gruen/Hellgruen, manuell im Dialog korrekt dem
  passenden AMS-Fach zugeordnet) wird die Datei korrekt uebertragen
  und der Druckauftrag im Speicher des Druckers angelegt, der Drucker
  beginnt aber NICHT mit dem Aufheizen des Druckbetts - er "steht"
  einfach, laesst sich aber abbrechen. Reine Einzelfarb-Drucke (PLA,
  ASA-CF) funktionieren weiterhin einwandfrei seit v1.5.6/v1.5.4.
  **Entscheidender Diagnoseschritt:** Derselbe, bereits erfolgreich
  uebertragene Druckauftrag wurde direkt am Display des Druckers
  (SD-Karten-Ansicht, nicht ueber das Dashboard) gestartet - **das
  funktionierte einwandfrei.** Das bewies eindeutig: die Datei und die
  AMS-Zuordnung sind vollstaendig in Ordnung, das Problem liegt
  spezifisch im von unserem Dashboard gesendeten MQTT-`project_file`-
  Kommando (analog zur bereits geloesten ASA-CF-Diagnose aus v1.5.6,
  aber ein anderes konkretes Feld betreffend).
  **Recherche:** Ein bekannter, gut dokumentierter Bambu-Firmware-
  Fehlerzustand "Failed to get AMS mapping table" tritt bei Mehrfarb-
  Drucken auf und wurde in zahlreichen GitHub-Issues (bambulab/
  Bambu-Handy#171, bambulab/BambuStudio#10181/#3965/#7257) und Forum-
  Threads dokumentiert - interessanterweise tritt dieser Fehler auch
  bei offiziellem Bambu Studio/der Handy-App auf (verschiedenste
  Ursachen: Firmware-Bugs, SD-Karten-Probleme, `filament_id`-
  Inkonsistenzen in der `.3mf`), ist also NICHT zwangslaeufig auf
  einen falschen MQTT-Befehl zurueckzufuehren. Ein Blog-Post (Cinder's
  Blog) behauptete, das `ams_mapping`-Array muesse IMMER genau 4
  Elemente haben (ein Eintrag pro physischem AMS-Fach) - das wurde
  durch die offizielle Dokumentation der etablierten Referenz-
  bibliothek **bambulabs_api** widerlegt: dort ist `ams_mapping:
  list[int]` mit Standardwert `[0]` dokumentiert - eine VARIABLE-LAeNGE-
  Liste mit einem Eintrag pro tatsaechlich benoetigtem Filament, exakt
  wie unser Dashboard es bereits implementiert (`_slot_to_flat_index()`,
  siehe Codestellen-Tabelle) - die 4-Elemente-Theorie war also eine
  falsche Faehrte, die NICHT weiterverfolgt wurde.
  Stattdessen fiel beim Vergleich mit `bambulabs_api`s dokumentierter
  API-Signatur ein anderer, konkreter Unterschied auf:
  `PrinterMQTTClient.start_print_3mf(..., flow_calibration: bool =
  True)` - die Referenzbibliothek verwendet standardmaessig **True**,
  waehrend unser Code `"flow_cali": False` fest einprogrammiert hatte
  (seit der urspruenglichen Payload-Erstellung, nie hinterfragt - auch
  nicht im v1.5.6-Rewrite, der zwar `bed_type` & Co. ergaenzte, aber
  `flow_cali` unangetastet liess). Mehrfarb-Drucke benoetigen beim
  Farbwechsel zwingend Spuelvorgaenge (Purging), fuer die vermutlich
  Kalibrierungsdaten vorhanden sein muessen - plausible Erklaerung fuer
  ein Haengenbleiben, das schon VOR dem eigentlichen Druckstart
  (Aufheizen) auftritt, waehrend Einzelfarb-Drucke (kein Farbwechsel
  noetig) davon unberuehrt bleiben.
  **Implementierte Aenderung:** `"flow_cali": False` auf `"flow_cali":
  True` geaendert in `_request_print()` (app.py), mit ausfuehrlichem
  Kommentar zur Begruendung und Quelle.
  **Getestet (ohne echten Drucker):** Payload-Struktur mit einem
  simulierten MQTT-Client fuer ein Mehrfach-Filament-Szenario
  (`ams_mapping = [0, 3, 5]`) verifiziert - `flow_cali: true` korrekt
  gesetzt, Mehrfach-Mapping unveraendert korrekt uebernommen;
  vollstaendiger End-to-End-Test ueber `/print/prepare` + `/print/
  confirm` mit einem 2-Filament-Szenario (leicht unterschiedliche
  Gruentoene, `#00FF00`/`#90EE90`) bestaetigt korrekte automatische
  Zuordnung UND korrekten Payload-Aufbau bis in die tatsaechliche
  MQTT-Nachricht hinein.
  **Ein Test gegen einen echten Mehrfarb-Druck auf X1C konnte in dieser
  Umgebung nicht durchgefuehrt werden** - Bestaetigung durch den Nutzer
  stand zum Zeitpunkt dieser Übergabe noch aus.
  **Fuer die Weiterarbeit, falls der Fehler nach v1.5.10 weiterhin
  auftritt:** Da "Failed to get AMS mapping table" laut Recherche ein
  bekanntermassen vielschichtiges Bambu-Firmware-Problem mit vielen
  moeglichen Ursachen ist (nicht nur `flow_cali`), waere der naechste
  Schritt ein MQTT-Sniffer-Vergleich (analog zum in v1.5.6 dokumentierten
  Vorschlag): den tatsaechlich von Bambu Studio beim Senden DESSELBEN
  Mehrfarb-Druckauftrags gesendeten `project_file`-Befehl direkt
  mitschneiden und Feld fuer Feld mit unserem vergleichen - das waere
  fuer diesen spezifischen Drucker/diese Firmware-Version wesentlich
  aussagekraeftiger als weitere Referenz-Payload-Vergleiche aus der
  Community.

  **v1.6.0 - A1-MINI-FTPS-PROBLEM ENDGUELTIG GELOEST: die v1.5.9-
  Timeout-Theorie war ebenfalls falsch - richtige Ursache war der
  formale TLS-Verbindungsabschluss (unwrap()), nicht die Wartezeit.**
  Der Nutzer lieferte den entscheidenden neuen Datenpunkt: eine
  Uebertragung DERSELBEN Datei per **Bambu Studio** schliesst bereits
  **1-2 Sekunden nach Erreichen von 100%** erfolgreich ab. Das
  widerlegt die v1.5.9-Timeout-Theorie vollstaendig - der A1 Mini ist
  nachweislich NICHT langsam, sondern antwortet prompt. Das lenkte den
  Verdacht auf den einzigen verbleibenden Schritt zwischen "Datei
  komplett gesendet" und "Antwort gelesen": Pythons
  `ftplib.FTP.storbinary()` ruft nach der Datenuebertragung automatisch
  `conn.unwrap()` auf - ein formaler TLS-Verbindungsabschluss der
  Datenverbindung, bei dem auf ein TLS-`close_notify` vom Server
  gewartet wird (per Quellcode-Inspektion in `ftplib` verifiziert, wie
  bereits in v1.5.0 dokumentiert - siehe dortige Chronologie, wo dieselbe
  Mechanik fuer ein AeHNLICHES, aber nicht identisches Problem bei der
  X1-Serie untersucht und dort verworfen wurde). Vermutung: der A1 Mini
  sendet die eigentliche "226 Transfer complete"-Antwort zwar prompt,
  reagiert aber nicht sauber auf das formale TLS-`close_notify`, das
  `unwrap()` erwartet - waehrend Bambu Studio (eigene C++-Implementierung,
  nicht Pythons `ftplib`) vermutlich keinen solchen formalen TLS-
  Abschluss der Datenverbindung abwartet, sondern die Verbindung nach
  der Uebertragung einfach schliesst.
  **Wichtiger Kontext:** Diese "No-Unwrap"-Technik wurde bereits EINMAL
  zuvor implementiert und wieder verworfen - in v1.5.0
  (`_storbinary_no_unwrap()`, damals fuer die X1-Serie gedacht, um ein
  anderes Problem [vsftpd `require_ssl_reuse`] zu loesen). Das
  scheiterte damals, weil beim X1C ohne `unwrap()` ein `426 Failure
  reading network stream`-Fehler auftrat (dokumentiert in `ftps_test_
  minimal.py`s Test-B-Ergebnis, siehe fruehere Chronologie). Das
  bedeutet: **No-Unwrap ist fuer die X1-Serie SCHAEDLICH, aber fuer den
  A1 Mini genau die Loesung** - ein weiterer Beleg dafuer, dass beide
  Druckerfamilien grundverschiedene FTPS-Server-Implementierungen
  haben und gegensaetzliches Client-Verhalten brauchen (analog zu den
  bereits bekannten Unterschieden bei TLS-Version und Sitzungs-
  Wiederverwendung, siehe v1.5.7/v1.5.8).
  **Implementierte Aenderung:**
  - `PROFILES`/`FTPS_PROFILES` bekommen ein drittes Feld
    `"skip_unwrap"`: `x1` = `False` (unveraendert, normales `unwrap()`
    bleibt fuer die X1-Serie bestehen), `a1` = `True` (neu).
  - Neue Funktion `_storbinary_no_unwrap()` (identisch in `app.py` und
    `ftps_upload_helper.py` - inhaltlich dieselbe wie die 2025 in
    v1.5.0 entfernte Version, jetzt wieder eingefuehrt und ueber das
    Profil-System sauber nur fuer `a1` aktiv): Nachbau von
    `ftplib.FTP.storbinary()`, aber ohne das abschliessende
    `conn.unwrap()`.
  - `main()` (ftps_upload_helper.py) und `_run_ftps_upload_worker()`
    (app.py, Sentinel-Fallback) waehlen je nach `profile["skip_unwrap"]`
    zwischen `ftp.storbinary()` (normal, `x1`) und
    `_storbinary_no_unwrap()` (`a1`).
  - Das 120-Sekunden-Zeitlimit aus v1.5.9 wurde NICHT zurueckgebaut -
    es schadet nicht und bleibt als zusaetzliche, risikoarme
    Absicherung bestehen, auch wenn es nicht die eigentliche Ursache
    war.
  **Getestet (ohne echten Drucker):** `_storbinary_no_unwrap()` isoliert
  mit einem Mock-Objekt verifiziert (unwrap() wird nie aufgerufen, Daten
  korrekt gesendet, `close()` erfolgt trotzdem normal ueber den
  `with`-Block); zwei Fake-Helfer-Szenarien: (1) A1-Mini-artig - Profil
  "x1" scheitert mit dem exakten gemeldeten Timeout, Profil "a1"
  (skip_unwrap) gelingt sofort (< 2s); (2) X1-artig - unveraendert:
  Profil "x1" gelingt weiterhin sofort im ersten Versuch, keine
  Regression fuer die bereits funktionierende X1-Serie. Vollstaendiger
  Async-Confirm-Flow-Test weiterhin erfolgreich.
  **Ein Test gegen einen echten A1 Mini konnte in dieser Umgebung nicht
  durchgefuehrt werden** - Bestaetigung durch den Nutzer stand zum
  Zeitpunkt dieser Übergabe noch aus. Das ist der FUENFTE Anlauf fuer
  den A1-Mini-FTPS-Fall (v1.5.7, v1.5.8, v1.5.9 reichten nicht aus),
  diesmal aber mit einem entscheidenden neuen empirischen Datenpunkt
  (Bambu-Studio-Vergleichszeit) statt einer weiteren ungeprueften
  Theorie - deutlich besser abgesichert als die vorherigen Versuche.
  **Lesson Learned:** Der Nutzer-Hinweis "Bambu Studio braucht nur 1-2s"
  war der entscheidende Durchbruch - eine einzige konkrete
  Vergleichsmessung gegen ein bekanntermassen funktionierendes
  Referenzprogramm hat mehr bewirkt als mehrere Runden Theoretisieren
  ueber TLS-Parameter. Dieses Muster hat sich jetzt zum wiederholten
  Mal bestaetigt (vgl. den X1-Durchbruch durch den A/B-Vergleichstest
  in v1.5.3/v1.5.4): bei hartnaeckigen, protokollnahen Bugs ist eine
  Messung gegen eine bekannte, funktionierende Referenzimplementierung
  fast immer aufschlussreicher als eine weitere Parameter-Theorie.

  **v1.6.1 - UX-Verbesserung (kein Bugfix): Druckerfamilie beim
  Anlegen waehlbar, spart unnoetigen ersten Fehlversuch.** Nutzer-
  Wunsch: da nun bekannt ist, dass X1- und A1-Serie unterschiedliche,
  teils gegensaetzliche FTPS-Verbindungsprofile brauchen (siehe
  FTPS_PROFILES/PROFILES, v1.5.4-v1.6.0), soll die Alternierungs-
  Reihenfolge nicht mehr blind bei "x1" starten, sondern das dem Nutzer
  bereits bekannte Druckermodell direkt beim ersten Versuch verwenden.
  **Implementierte Aenderung:**
  - Neues Konfigurationsfeld `bambu_family` (Werte: `"x1"` oder `"a1"`,
    Standard `"x1"`) pro Bambu-Drucker in `config.json`.
  - `DashboardApp.add_printer()`: neuer Parameter `bambu_family="x1"`,
    validiert gegen `("x1", "a1")` (unbekannte Werte fallen sicher auf
    `"x1"` zurueck), im Drucker-Dict gespeichert.
  - `api_add_printer()`-Route: liest `data.get("bambu_family")` aus dem
    POST-Body, validiert ebenfalls defensiv, reicht es an `add_printer()`
    durch.
  - `load_config()`: `setdefault("bambu_family", "x1")` fuer alle
    bestehenden Bambu-Drucker in einer bereits vorhandenen
    `config.json` (Rueckwaertskompatibilitaet - alte Konfigurationen
    ohne dieses Feld funktionieren unveraendert weiter, mit "x1" als
    implizitem Verhalten wie bisher).
  - `PrinterConnection._ftps_upload()`: `profile_pattern` wird jetzt
    dynamisch aus `self.cfg.get("bambu_family", "x1")` gebaut - das
    bekannte Profil steht an erster UND dritter Stelle, das jeweils
    andere an zweiter Stelle (bleibt als automatischer Fallback
    bestehen, z. B. falls die Familie versehentlich falsch gewaehlt
    wurde oder sich das Druckermodell im Nachhinein aendert).
  - Frontend: neues `<select id="f_bambu_family">`-Dropdown im
    "Drucker hinzufuegen"-Formular (nur sichtbar/relevant bei Typ
    `bambu`, da im selben `bambuFields`-Div wie Access Code/
    Seriennummer), Standardauswahl "X1-Serie". `submitAdd()` sendet
    `body.bambu_family` mit; `openAddModal()` setzt das Dropdown beim
    Oeffnen auf den Standardwert zurueck.
  - `config.example.json`: Beispiel-Bambu-Eintrag um `"bambu_family":
    "x1"` ergaenzt.
  **Bewusst NICHT implementiert:** kein Bearbeiten-Dialog fuer
  bestehende Drucker (existiert im gesamten Programm ohnehin nicht -
  Drucker koennen nur hinzugefuegt oder entfernt werden). Wer die
  Familie eines bereits angelegten Druckers nachtraeglich aendern
  moechte, muss entweder `config.json` manuell bearbeiten (Feld
  `bambu_family` beim jeweiligen Drucker-Eintrag) oder den Drucker
  entfernen und mit der richtigen Familie neu anlegen.
  **Getestet (ohne echten Drucker):** `add_printer()` mit `bambu_family=
  "a1"` gespeichert und verifiziert; `_ftps_upload()` mit einem Fake-
  Helfer, der protokolliert, welches Profil beim JEWEILS ERSTEN Aufruf
  verwendet wird - bestaetigt fuer `bambu_family="a1"` (nutzt "a1"
  zuerst) UND `bambu_family="x1"` (nutzt "x1" zuerst, unveraendertes
  Verhalten); Standardwert ohne explizite Angabe ist weiterhin "x1";
  `load_config()` mit einer manuell erstellten "alten" `config.json`
  ohne `bambu_family`-Feld getestet - wird korrekt per `setdefault` auf
  "x1" ergaenzt; vollstaendiger API-Test ueber `POST /api/printers`
  fuer drei Faelle (gueltiges "a1", ungueltiger Wert -> Fallback "x1",
  Feld komplett weggelassen -> Fallback "x1"); HTML-Smoke-Test bestaetigt
  das neue Dropdown-Element ist im Formular vorhanden.
  **Fuer die Weiterarbeit:** Falls in Zukunft weitere Bambu-Druckerfamilien
  mit jeweils eigenen FTPS-Anforderungen bekannt werden (z. B. P1-Serie,
  falls sich diese anders als A1 oder X1 verhalten sollte - bisher nicht
  getestet), waere die Dropdown-Liste und `FTPS_PROFILES`/`PROFILES`
  entsprechend um einen dritten Eintrag zu erweitern sowie
  `profile_pattern` in `_ftps_upload()` auf mehr als 3 Versuche
  auszuweiten oder die Zuordnung Familie→Profil zu verfeinern.

  **NACHTRAG: FTPS-Upload beim A1 Mini funktioniert (bestaetigt), aber
  neuer, ANDERSARTIGER Fehler beim Druckstart entdeckt - kein Bug,
  Konfigurationsproblem.** Der Nutzer bestaetigte: mit `bambu_family=
  "a1"` gelingt der FTPS-Upload jetzt beim ALLERERSTEN Versuch (die
  gesamte FTPS-Saga v1.5.0-v1.6.0 gilt damit als vollstaendig geloest
  UND vom Nutzer bestaetigt). Danach trat aber ein neuer, voellig
  anderer Fehler auf: der Drucker meldete beim Druckstart **"Die
  Ueberpruefung des MQTT-Befehls ist fehlgeschlagen"** ("MQTT command
  verification failed"). Recherche ergab (offizielle Bambu-Wiki-Seite,
  HMS-Code 0500-0500-0001-0007): dieser Fehler tritt auf, wenn der
  **Developer Mode** fuer das jeweilige Geraet NICHT aktiv ist - mit
  aktiviertem Developer Mode werden Autorisierung/Authentifizierung der
  MQTT-Befehle komplett uebersprungen. Der Nutzer bestaetigte: Developer
  Mode war fuer den A1 Mini tatsaechlich NICHT aktiviert (obwohl LAN-
  Modus bereits lief) - das ist eine Pro-Geraet-Einstellung, die separat
  fuer jeden Drucker gesetzt werden muss.
  **KORREKTUR (September 2026, ueber einen anderen Chat gemeldet):** die
  hier und in README Abschnitt 2 urspruenglich genannte Fundstelle "Bambu
  Handy App" fuer diese Einstellung ist FALSCH und wurde ungeprueft
  uebernommen. Im reinen LAN-Modus ist die Verbindung zwischen Drucker
  und Bambu-Handy-App gekappt - der Developer Mode kann dort gar nicht
  eingeschaltet werden. Aktivierung erfolgt stattdessen **lokal am
  Drucker selbst** ueber dessen eigene Einstellungen (genauer Menuepfad
  je nach Druckermodell vermutlich unterschiedlich - nicht recherchiert/
  geraten, siehe Regel "kein Raten bei undokumentierten Ablaeufen").
  README Abschnitt 2 wurde entsprechend korrigiert (v2.2.18).
  **Kein Software-Fix noetig** - der Nutzer aktivierte Developer Mode
  fuer den A1 Mini, danach sollte der Druck normal starten (Bestaetigung
  stand zum Zeitpunkt dieser Übergabe noch aus, aber die Diagnose ist
  durch offizielle Bambu-Dokumentation eindeutig bestaetigt, nicht nur
  vermutet). README Abschnitt 4 wurde um einen expliziten Hinweis auf
  dieses Fehlerbild und seine Ursache ergaenzt, damit zukuenftige Nutzer
  mit mehreren Druckern das nicht uebersehen.
  **Wichtiger Hintergrund fuer die Weiterarbeit, falls Developer Mode
  bestaetigt aktiviert ist und der Fehler TROTZDEM weiterhin auftritt:**
  Seit Januar 2025 verlangt neuere Bambu-Firmware fuer bestimmte
  "kritische" MQTT-Befehle zusaetzlich eine **X.509-Zertifikat-Signatur**
  (RSA-SHA256), die offiziell nur ueber die proprietaere "Bambu Connect"-
  Anwendung erfolgt - das damals von Bambu eingefuehrte Firmware-Update
  hat viele Drittanbieter-Tools (OctoPrint, Home Assistant, eigene
  Skripte) zunaechst komplett unterbrochen. Community-Forscher haben das
  in der "Bambu Connect"-App eingebettete X.509-Zertifikat samt privatem
  Schluessel extrahiert (siehe Hackaday-Artikel "Bambu Connect's
  Authentication X.509 Certificate and Private Key Extracted", Januar
  2025) - dieses Material ist inzwischen oeffentlich bekannt und in
  mehreren aktiv gepflegten Open-Source-Projekten eingebettet (u. a.
  `schwarztim/bambu-mcp`, `griches/bambu-mcp`). Sollte sich herausstellen,
  dass Developer Mode allein (entgegen der offiziellen Bambu-Doku) nicht
  ausreicht, waere die Implementierung einer aehnlichen X.509-Signatur
  fuer den `project_file`-Befehl der naechste Schritt - das ist aber ein
  nicht-trivialer Umfang (Krypto-Bibliothek, Zertifikat/Schluessel-
  Verwaltung, Signatur-Format) und sollte nur bei tatsaechlichem Bedarf
  angegangen werden, nicht praeventiv.

  **v1.6.2 - NEUER, ECHTER STRUKTURELLER BUG GEFUNDEN UND BEHOBEN:
  "Failed to get AMS mapping table" bei Mehrfarb-Drucken auf X1C -
  falsches Indexierungsschema im ams_mapping-Array.** Nachdem A1 Mini
  vollstaendig bestaetigt funktioniert (FTPS-Saga endgueltig
  abgeschlossen) und der Developer-Mode-Hinweis den vorherigen MQTT-
  Verifikationsfehler geklaert hatte, meldete der Nutzer einen NEUEN
  Fehler beim Drucken eines Mehrfarb-Modells auf einem X1C: der Drucker
  zeigte explizit auf dem Display **"Die Zuordnungstabelle des AMS
  konnte nicht abgerufen werden"** - die deutsche Uebersetzung des
  bereits in der v1.5.10-Recherche gefundenen, dokumentierten Bambu-
  Fehlers "Failed to get AMS mapping table".
  **Ursachenanalyse per Code-Review (kein weiterer Recherche-Auftrag
  noetig, der Bug war im eigenen Code klar erkennbar nach genauem
  Nachvollziehen des Datenflusses):**
  - `_parse_3mf_filaments()` filtert die vollstaendige Filamentliste aus
    `project_settings.config` (0-basiert, ALLE im Projekt konfigurierten
    Filamente) auf die per `slice_info.config` fuer Plate 1 tatsaechlich
    benoetigte Teilmenge - dabei bleibt zwar das ORIGINALE `index`-Feld
    pro Filament-Dict erhalten, ABER:
  - `PrinterConnection.preview_print()` baute das `suggestion`-Array
    bisher per einfachem `.append()` in der Reihenfolge der GEFILTERTEN
    Liste - die Position im Array entsprach also der Position in der
    gefilterten Anzeige-Liste, NICHT dem echten `index`-Feld.
  - Im Frontend baute `confirmAmsModal()` das an `/print/confirm`
    gesendete `mapping`-Array ebenfalls per einfachem `Array.from(rows)
    .map(...)` - rein positionsbasiert nach DOM-Reihenfolge, ohne
    jemals den echten Filament-Index zu beruecksichtigen (`amsRowHtml()`
    setzte `data-filament-index` auf die Schleifenposition `i`, nicht
    auf `filament.index`).
  - Ergebnis: Enthielt ein Projekt z. B. 4 Filamente, von denen Plate 1
    nur die Filamente mit echtem Index 1 und 3 benoetigt (Luecke bei 0
    und 2 - z. B. weil das Projekt urspruenglich mit mehr Farboptionen
    angelegt wurde, als auf DIESER Platte verwendet werden), wurde ein
    KOMPAKTES 2-Element-Array `[wert_fuer_index_1, wert_fuer_index_3]`
    gesendet - der Drucker interpretiert Position 0 und 1 aber als
    Zuordnung fuer die Filamente MIT ECHTEM INDEX 0 und 1, nicht 1 und
    3. Eine voellig falsche, vom Drucker als ungueltig zurueckgewiesene
    Zuordnungstabelle.
  - **Warum das bei Einzelfarb-Drucken (PLA, ASA-CF - beide bereits
    bestaetigt funktionierend) nie auffiel:** bei nur einem verwendeten
    Filament mit dem (haeufigsten) echten Index 0 sind kompaktes und
    "echtes" Array zufaellig identisch (`[wert]` an Position 0 in
    beiden Faellen) - der Bug hat also gezielt Mehrfarb-Drucke mit
    einer Indexluecke getroffen, nicht Einzelfarb-Drucke.
  **Implementierte Aenderung (Backend UND Frontend gemeinsam noetig):**
  - `_parse_3mf_filaments()`: Rueckgabe geaendert zu einem Tupel
    `(filamente, gesamtanzahl)` - `gesamtanzahl` ist die Laenge des
    VOLLSTAENDIGEN `filament_colour`-Arrays aus `project_settings.config`
    (noch vor dem Filtern auf Plate 1), damit die Aufrufer wissen, wie
    gross das finale `ams_mapping`-Array sein muss.
  - `PrinterConnection.preview_print()`: gibt zusaetzlich
    `total_filaments` zurueck (unveraendert `filaments` mit dem
    jeweils ECHTEN `index`-Feld pro Eintrag, wie es das auch vorher
    schon tat - das Feld war schon da, wurde nur nie konsequent
    genutzt).
  - `/api/printers/<id>/print/prepare`-Route: gibt `total_filaments`
    zusaetzlich in der JSON-Antwort mit aus.
  - Frontend `openAmsModal()`: neue globale Variable
    `amsModalTotalFilaments`, aus `data.total_filaments` uebernommen.
  - Frontend `amsRowHtml()`: neues `data-true-index="${filament.index}"`-
    Attribut pro Zeile (zusaetzlich zum bisherigen `data-filament-index`,
    das weiterhin die Schleifenposition fuer DOM-IDs/Radio-Gruppen haelt
    - diese beiden Zwecke wurden bewusst getrennt, um unnoetig grosse
    Aenderungen an der DOM-Struktur/den Radio-Gruppennamen zu vermeiden).
  - Frontend `confirmAmsModal()`: baut das `mapping`-Array jetzt als
    `new Array(amsModalTotalFilaments).fill(-1)` und traegt jede
    Zuordnung an der Position `trueIndex` (aus `data-true-index`) ein,
    statt einfach in DOM-Reihenfolge zu pushen. Nicht angezeigte
    Filamente (aus der urspruenglichen Datei, aber nicht auf Plate 1
    benoetigt) bleiben korrekt auf `-1`.
  - `amsModalTotalFilaments` wird beim Schliessen/Abschluss des Modals
    (in `cancelAmsModal()` und beim `'done'`-Progress-Status) auf `0`
    zurueckgesetzt, um Zustandslecks zwischen verschiedenen Druckauftraegen
    zu vermeiden.
  **Getestet (ohne echten Drucker):** `_parse_3mf_filaments()` mit einer
  eigens gebauten `.gcode.3mf`-Testdatei, die EXAKT das Bug-Szenario
  nachbildet (4 Filamente im Projekt, Plate 1 nutzt nur die mit echtem
  Index 1 und 3) - bestaetigt, dass die echten Indizes 1 und 3 erhalten
  bleiben (nicht zu 0 und 1 umnummeriert); `preview_print()` end-to-end
  mit derselben Testdatei bestaetigt korrekte `total_filaments` (4) und
  korrekte `suggested_tray`-Zuordnung pro echtem Index; vollstaendiger
  HTTP-Route-Test (`POST /print/prepare`) bestaetigt `total_filaments`
  in der tatsaechlichen JSON-Antwort. **Die Frontend-JS-Logik wurde
  zusaetzlich isoliert mit Node.js direkt getestet** (nicht nur gelesen):
  ein Node-Skript baut die exakte `confirmAmsModal()`-Logik nach und
  bestaetigt, dass bei simulierten `rows` mit `trueIndex` 1 und 3 sowie
  `amsModalTotalFilaments=4` korrekt das Array `[-1, 0, -1, 1]`
  entsteht - UND ein Vergleichslauf mit der ALTEN (fehlerhaften) Logik
  zeigt explizit den Unterschied (altes Verhalten haette `[0, 1]`
  geliefert, die falsche, vom Drucker zurueckgewiesene Zuordnung).
  Ausserdem: Regressionstest fuer den Einzelfarb-Fall (ein Filament mit
  echtem Index 0) bestaetigt identisches Verhalten wie vorher - keine
  Regression fuer die bereits funktionierenden Faelle. Vollstaendiger
  End-to-End-Test von der `.3mf`-Datei bis zum finalen MQTT-`ams_mapping`-
  Feld in `_request_print()`s Payload bestaetigt den kompletten
  Datenfluss.
  **Ein Test gegen einen echten Mehrfarb-Druck auf X1C konnte in dieser
  Umgebung nicht durchgefuehrt werden** - Bestaetigung durch den Nutzer
  stand zum Zeitpunkt dieser Übergabe noch aus. Anders als bei den
  vorherigen FTPS-Runden ist dieser Fix aber kein Verhaltens-Experiment,
  sondern die Behebung eines klar nachvollziehbaren, durch Tests
  bewiesenen strukturellen Bugs (Index-Verwechslung) - entsprechend hoch
  ist die Zuversicht, dass dies das gemeldete Symptom tatsaechlich behebt.
  **Fuer die Weiterarbeit, falls der Fehler nach v1.6.2 weiterhin
  auftritt:** Falls es noch einen weiteren, bisher nicht erkannten Fall
  von Index-Verwechslung gibt (z. B. falls die tatsaechliche Filament-
  Nummerierung des Druckers nicht 0-basiert ist, wie hier angenommen,
  sondern in einer noch anderen Konvention), waere ein MQTT-Sniffer-
  Vergleich (Bambu Studio vs. unser Dashboard fuer denselben Mehrfarb-
  Druckauftrag) der praeziseste naechste Schritt, um das exakte, vom
  Drucker erwartete Array-Format zu verifizieren.

  **v1.6.3 - NEUES FEATURE (kein Bugfix): Druckauftrag per Drag & Drop
  jetzt auch fuer Ultimaker-Drucker.** Auf Nutzerwunsch erweitert: analog
  zu Bambu Lab (Abschnitt "Bambu Lab: Druckauftrag...") koennen jetzt
  auch fertig gesclicte `.gcode`-Dateien (Cura-Export) per Drag & Drop
  auf die Ultimaker-Karte gezogen werden, um den Druck zu starten.
  **Wesentlicher Unterschied zu Bambu:** die Ultimaker-API verlangt fuer
  schreibende Aktionen (Datei-Upload, Druckstart) zusaetzlich zur reinen
  Statusabfrage eine gesonderte **Kopplung** (id/key-Paar), die der
  Drucker erst nach Bestaetigung AM EIGENEN DISPLAY ausgibt - vergleichbar
  mit Bluetooth-Pairing. Diese Kopplung ist einmalig pro Drucker noetig
  (Zugangsdaten werden dauerhaft in `config.json` gespeichert), nicht bei
  jedem Druck erneut.
  **Recherche (offizielle Ultimaker-Swagger-Doku + mehrere unabhaengige
  UltiMaker-Forum-Threads, konsistent beschrieben - keine geratenen
  Endpunkte):**
  - Kopplung: `POST /api/v1/auth/request` (Pflichtfelder `application`/
    `user`, sonst Fehler "application or user not supplied") liefert
    sofort ein `id`/`key`-Paar zurueck - dieses ist aber erst gueltig,
    NACHDEM der Nutzer eine am Drucker-Display erscheinende
    Bestaetigungs-Abfrage angenommen hat. Der Status wird per
    `GET /api/v1/auth/check/{id}` abgefragt (Polling), bis `"authorized"`
    oder `"unauthorized"` zurueckkommt.
  - Druckauftrag: `POST /api/v1/print_job` (multipart/form-data, Felder
    `file` + `jobname`), authentifiziert per **HTTP Digest Auth** (RFC
    2617) mit dem id/key-Paar als Benutzername/Passwort.
  - Bekannte Einschraenkung aus der Recherche: Firmware 8.1 hatte einen
    dokumentierten Bug, der `/auth/request` voruebergehend unbrauchbar
    machte (spaeter gepatcht) - als Hinweis in der README aufgenommen,
    kein Workaround im Code noetig (betrifft nur veraltete Firmware).
  **Implementierte Aenderung:**
  - Neue Modul-Funktionen `_parse_digest_challenge()` (parst einen
    `WWW-Authenticate: Digest ...`-Header), `_build_digest_authorization()`
    (baut den `Authorization`-Header nach RFC 2617, MD5, qop=auth, reine
    `hashlib`/`secrets`-Standardbibliothek, keine externe Digest-Auth-
    Bibliothek) und `_build_multipart_body()` (manueller multipart/
    form-data-Aufbau, da `urllib` dafuer keine eingebaute Unterstuetzung
    hat und sich fuer dieses eine Formular keine zusaetzliche
    Abhaengigkeit lohnt).
  - **Bewusste Design-Entscheidung gegen Pythons eingebauten
    `urllib.request.HTTPDigestAuthHandler`:** dieser wuerde bei jeder
    Anfrage zwingend ZWEI Round-Trips brauchen (erst unauthentifiziert
    -> 401, dann erneut MIT Anmeldedaten) - bei einem potenziell
    mehrere MB grossen `.gcode`-Upload wuerde die Datei dabei zweimal
    uebertragen. Stattdessen: `UltimakerConnection._digest_challenge()`
    loest die 401-Challenge ueber den bewusst LEICHTEN Endpunkt
    `/api/v1/auth/verify` aus (keine Datei-Uebertragung), danach wird
    der eigentliche Upload mit bereits fertig berechnetem
    `Authorization`-Header nur EINMAL gesendet.
  - `UltimakerConnection.start_pairing()`/`check_pairing()`/`send_print()`
    - neue Methoden, analog zur Struktur von `PrinterConnection` bei
    Bambu, aber deutlich einfacher (kein AMS-Aequivalent, kein FTPS,
    keine Profile/Alternierung noetig).
  - `DashboardApp.__init__()`: neues `self._ultimaker_pending_auth`-Dict
    (`printer_id -> (auth_id, auth_key, gestartet_um)`) fuer laufende,
    noch nicht bestaetigte Kopplungsanfragen - NUR waehrend einer
    laufenden Kopplung befuellt, danach entfernt (bei Erfolg wandern
    id/key dauerhaft in `config.json`, siehe `get_printer_cfg()` +
    `save_config()`; bei Fehlschlag/Timeout [2 Minuten] wird der Eintrag
    verworfen).
  - `DashboardApp.start_ultimaker_pairing()`/`check_ultimaker_pairing()`/
    `send_ultimaker_print_now()` - orchestrieren Kopplung bzw.
    Druckauftrag. **Wichtig:** `send_ultimaker_print_now()` startet den
    Druck SOFORT nach dem Hochladen (kein zweistufiger prepare/confirm-
    Ablauf wie bei Bambu noetig, da keine AMS-Zuordnung zu bestaetigen
    ist) - nutzt aber dieselben `_print_jobs`/`_print_progress`-
    Strukturen weiter, sodass die BESTEHENDEN generischen Routen
    `GET /print/progress/<job_id>` unveraendert wiederverwendet werden
    koennen (keine neuen Progress-/Cancel-Routen noetig).
  - Drei neue Flask-Routen: `POST /api/printers/<id>/ultimaker/pair/start`,
    `GET .../ultimaker/pair/status`, `POST .../ultimaker/print`.
  - `DashboardApp.all_status()`: liefert zusaetzlich `ultimaker_paired`
    (bool) fuer Drucker vom Typ `ultimaker`, damit das Frontend weiss,
    ob die Ablage-Flaeche oder der Kopplungs-Button angezeigt werden soll.
  - Frontend: `renderUltimakerDropZone()` (zeigt je nach `ultimaker_paired`
    entweder die Ablage-Flaeche oder einen "Jetzt koppeln"-Button),
    `pairUltimaker()` (startet Kopplung, pollt Status alle 2s bis zu
    130s), `dzDropUltimaker()` (validiert `.gcode`-Endung, laedt hoch),
    `pollUltimakerProgress()` (pollt denselben generischen Progress-
    Endpunkt wie Bambu, zeigt Toast bei `done`/`error`). Neue CSS-Klasse
    `.drop-zone.dz-disabled` fuer den ungekoppelten Zustand; `.btn-mini`
    (bereits vorhanden) fuer den Kopplungs-Button wiederverwendet.
  **Bewusste Vereinfachung:** kein granulares Fortschritts-Feedback
  waehrend des Uploads (die Ultimaker-API bietet dafuer keinen Hook wie
  Bambus FTPS-Callback) - die Ablage-Flaeche zeigt nur einen "wird
  hochgeladen"-Zustand ohne Prozentanzeige. Da gcode-Dateien i. d. R.
  deutlich kleiner als Bambus `.gcode.3mf`-Pakete sind, wurde das als
  akzeptabler Scope-Kompromiss bewertet, nicht als fehlende Funktion.
  **Getestet (ohne echten Drucker, aber ungewoehnlich gruendlich fuer
  ein neues Feature):**
  - `_parse_digest_challenge()`/`_build_digest_authorization()` isoliert
    getestet UND die berechnete Response-Hash-Kette manuell (per Hand
    nachgerechnetem MD5) gegen RFC 2617 verifiziert - nicht nur auf
    "sieht plausibel aus" geprueft.
  - `_build_multipart_body()` isoliert auf korrekte Struktur getestet.
  - `UltimakerConnection.send_print()` gegen einen ECHTEN, selbst
    geschriebenen `http.server.HTTPServer`-Testserver getestet, der die
    Digest-Antwort SERVERSEITIG selbst nachrechnet und nur bei
    korrekter Signatur akzeptiert - eine deutlich staerkere Verifikation
    als ein reiner Client-seitiger Test, da sie beweist, dass ein
    echter, unabhaengiger RFC-2617-Digest-Server die Anfrage als gueltig
    akzeptieren wuerde.
  - `start_pairing()`/`check_pairing()` gegen einen simulierten Server
    getestet (korrekte Felder gesendet, Antwort korrekt verarbeitet).
  - Alle drei neuen Flask-Routen end-to-end getestet: erfolgreiche
    Kopplung inkl. Persistierung in `config.json` und `ultimaker_paired`-
    Statusanzeige; vollstaendiger Druckauftrag-Flow von der Upload-Route
    bis zum digest-authentifizierten `send_print()`-Aufruf (wieder gegen
    den echten Test-HTTP-Server); alle Fehlerfaelle (falsche Datei-
    endung, fehlende Kopplung, fehlende Datei, Kopplungsstatus ohne
    laufende Anfrage, abgelaufene Kopplungsanfrage inkl. korrektem
    Aufraeumen).
  - Vollstaendiger Regressionstest mit gemischten Druckertypen
    (Bambu + Ultimaker gleichzeitig) bestaetigt keine gegenseitige
    Beeintraechtigung; `ultimaker_paired`-Feld erscheint korrekt NUR bei
    Ultimaker-Druckern, nicht bei anderen Typen.
  **Ein Test gegen einen echten Ultimaker-Drucker (inkl. der Display-
  Bestaetigung) konnte in dieser Umgebung nicht durchgefuehrt werden** -
  Bestaetigung durch den Nutzer stand zum Zeitpunkt dieser Übergabe noch
  aus. Die Implementierung folgt aber sehr genau der offiziellen, von
  mehreren unabhaengigen Quellen konsistent bestaetigten API-Dokumentation
  und wurde (soweit ohne echten Drucker moeglich) ungewoehnlich gruendlich
  gegen einen echten, unabhaengigen Digest-Auth-Server verifiziert.
  **Fuer die Weiterarbeit, falls beim ersten echten Test Probleme
  auftreten:**
  1. Falls die Kopplungsanfrage selbst fehlschlaegt (schon Schritt 1):
     Firmware-Version pruefen - Firmware 8.1 (vor einem Patch) hatte
     laut Recherche einen bekannten Bug bei `/auth/request`.
  2. Falls die Kopplung gelingt, der Druckstart aber mit HTTP 401
     scheitert: moeglicherweise erwartet die konkrete Firmware-Version
     ein anderes `algorithm`-Feld oder eine andere qop-Variante als
     `auth` (z. B. `auth-int`, das den Nachrichtenkoerper mit in den
     Hash einbezieht) - dann muesste `_build_digest_authorization()`
     um diese Variante ergaenzt werden.
  3. Falls "No file received" trotz korrekter Digest-Auth auftritt
     (ein in der Recherche gefundenes, von mehreren Nutzern unabhaengig
     berichtetes Symptom bei multipart-Uploads): den exakten Aufbau des
     multipart-Bodys mit einem Netzwerk-Mitschnitt (Wireshark) gegen
     einen erfolgreichen curl-Aufruf vergleichen - moeglicherweise
     erwartet die Firmware eine bestimmte Feld-Reihenfolge (`jobname`
     vor `file` oder umgekehrt) oder einen zusaetzlichen Header.

  **v1.6.4 - ERSTER PRAXISTEST (gegen einen Nachbau, nicht Original-
  Hardware): Kopplung funktionierte, Druckstart scheiterte mit
  "Erwartete Digest-Authentifizierungs-Anfrage (401) blieb aus".**
  Der Nutzer testete v1.6.3 gegen "Ultimaker Connect Raspi MK1" - ein in
  einem ANDEREN Chat von Claude selbst gebautes, separates Projekt
  (Raspberry Pi + USB-angeschlossener Ultimaker 2+, bildet die
  Netzwerk-API eines netzwerkfaehigen Ultimaker nach, damit Cura ihn
  wie einen normalen Netzwerkdrucker erkennt - siehe eigene
  Memory-Datei `/areas/ultimaker-connect-raspi.md` fuer Details zu
  jenem Projekt). **Der Chatverlauf jenes Projekts konnte trotz
  mehrerer conversation_search-Versuche mit verschiedenen Suchbegriffen
  nicht aufgefunden werden** - die exakte Implementierung des
  Nachbaus (welche Endpunkte er tatsaechlich unterstuetzt) ist daher
  NICHT bekannt, nur aus dem Fehlerbild erschlossen.
  **Ursachenanalyse:** Die Fehlermeldung selbst war eindeutig:
  `UltimakerConnection._digest_challenge()` (v1.6.3-Implementierung)
  fragte gezielt den separaten Endpunkt `GET /api/v1/auth/verify` ab,
  um die Digest-Challenge (realm/nonce) zu erhalten - erwartete dabei
  eine 401-Antwort mit `WWW-Authenticate: Digest ...`. Blieb diese aus,
  wurde eine Fehlermeldung geworfen. Da die KOPPLUNG (auth/request +
  auth/check) beim Nutzer nachweislich funktionierte, aber der
  Druckstart an dieser Stelle scheiterte, ist die wahrscheinlichste
  Erklaerung: der Nachbau implementiert `/api/v1/auth/verify` schlicht
  NICHT (dieser Endpunkt ist in der offiziellen Doku vorhanden, aber
  fuer die KERNFUNKTION - Kopplung + Druckstart - nicht zwingend
  erforderlich, ein Nachbau koennte ihn daher plausibel ausgelassen
  haben, ohne dass das dem urspruenglichen Auftrag "Netzwerk-API
  nachbilden, damit Cura den Drucker erkennt" widersprechen wuerde).
  **Implementierte Aenderung (Robustheits-Fix, kein Rate-Versuch):**
  `_digest_challenge()` fragt die Digest-Challenge jetzt nicht mehr
  ueber den separaten `/api/v1/auth/verify`-Endpunkt ab, sondern direkt
  vom TATSAECHLICHEN Ziel-Endpunkt `/api/v1/print_job` (per leerem
  `POST`, `data=b""`, OHNE Datei) - das ist ohnehin der Endpunkt, dessen
  Digest-Realm/Nonce fuer den anschliessenden echten Upload gebraucht
  wird, und muss fuer die Kernfunktion "Druckauftraege senden" so oder
  so korrekt auf eine unautorisierte Anfrage mit 401 + Digest-Challenge
  reagieren - unabhaengig davon, ob zusaetzliche Nebenendpunkte wie
  `/auth/verify` implementiert sind. Das macht die Implementierung
  robuster gegenueber Nachbauten/vereinfachten API-Implementierungen,
  ohne die Kompatibilitaet zu echter Ultimaker-Hardware zu gefaehrden
  (die REALE Ultimaker-API muss laut Dokumentation ohnehin auch
  `/print_job` selbst mit Digest-Auth schuetzen - das war nie
  fraglich, nur OB zusaetzlich `/auth/verify` separat existiert).
  Fehlermeldung fuer den verbleibenden Fehlerfall (Server akzeptiert die
  leere Anfrage komplett ohne 401) wurde praezisiert: erklaert jetzt
  explizit, dass entweder gar keine Digest-Authentifizierung verlangt
  wird oder das Antwortverhalten von der Doku abweicht.
  **Getestet (ohne echte Hardware, aber gezielt gegen das exakte
  gemeldete Fehlerbild):** ein simulierter Server, der `/api/v1/auth/
  verify` bewusst NICHT implementiert (404) aber `/print_job` korrekt
  per Digest schuetzt, akzeptiert jetzt den kompletten `send_print()`-
  Ablauf - dieses Szenario schlug mit dem v1.6.3-Code nachweislich fehl
  (siehe Test in der Chat-Historie: `_digest_challenge()` warf exakt die
  vom Nutzer gemeldete Fehlermeldung, bevor der Fix angewendet wurde).
  Zusaetzlich: ein simulierter Server MIT `/auth/verify` bestaetigt
  keine Regression fuer echte Ultimaker-Hardware (die diesen Endpunkt
  laut Doku implementiert); ein dritter Test (Server verlangt gar keine
  Authentifizierung) bestaetigt die praezisierte Fehlermeldung.
  **Bestaetigung durch den Nutzer, dass der Druckstart gegen den
  Nachbau jetzt tatsaechlich funktioniert, stand zum Zeitpunkt dieser
  Übergabe noch aus** - der naechste sinnvolle Schritt waere:
  1. Erneuter Test gegen "Ultimaker Connect Raspi MK1".
  2. Falls IMMER NOCH derselbe Fehler auftritt: der Nachbau verlangt
     vermutlich GAR KEINE Digest-Authentifizierung fuer `/print_job`
     (dann wuerde die praezisierte Fehlermeldung das jetzt auch klar so
     sagen) - dann waere zu klaeren, ob der Nachbau ueberhaupt eine
     Authentifizierung fuer den Druckstart implementiert, und falls
     nein, ob unser Dashboard optional auch OHNE Digest-Auth senden
     koennen soll (waere ein separater, expliziter Kompatibilitaetsmodus,
     kein Ersatz fuer die Digest-Auth-Implementierung, da echte
     Ultimaker-Hardware diese zwingend braucht).
  3. Falls ein ANDERER Fehler auftritt (z. B. 400/415 bei der leeren
     Probe-Anfrage, noch bevor der Server ueberhaupt zur Auth-Pruefung
     kommt): der Nachbau prueft moeglicherweise erst die Multipart-
     Struktur, bevor er Authentifizierung prueft - dann muesste die
     Probe-Anfrage einen (leeren) aber strukturell gueltigen multipart/
     form-data-Body mitschicken statt eines komplett leeren Bodys.
  4. Am zuverlaessigsten waere grundsaetzlich, den Chatverlauf des
     "Ultimaker Connect Raspi"-Projekts zu finden (z. B. indem der
     Nutzer direkt danach fragt oder dessen `app.py` hochlaedt) und die
     tatsaechlich implementierten Endpunkte/das Auth-Verhalten direkt
     nachzulesen, statt weiter aus Fehlermeldungen zu erschliessen.

  **v1.6.5 - URSACHE ENDGUELTIG GEKLAeRT (echter Quellcode statt
  Vermutung): der Nachbau prueft beim Druckstart GAR KEINE
  Authentifizierung.** Der Nutzer lud auf Nachfrage `app.py`,
  `README.md` UND `ultimaker_api.py` des "Ultimaker Connect Raspi
  MK1"-Projekts direkt als Projekt-Dateien hoch (`/mnt/project/`) -
  damit konnte die tatsaechliche Implementierung erstmals direkt
  gelesen werden, statt weiter aus Fehlermeldungen zu erschliessen (wie
  in v1.6.3/v1.6.4 noch noetig, da der zugehoerige Chat trotz mehrerer
  `conversation_search`-Versuche nicht auffindbar war). Zentrale
  Erkenntnisse aus dem tatsaechlichen Code:
  - `GET /api/v1/auth/verify` liefert IMMER `200 {"message": "ok"}` -
    nie eine 401-Antwort. Das erklaert den ERSTEN gemeldeten Fehler
    (v1.6.3-Code fragte genau diesen Endpunkt ab).
  - `POST /api/v1/print_job` prueft AUSSCHLIESSLICH, ob ein multipart-
    Feld `"file"` vorhanden ist (`if "file" not in request.files:
    return 400`) - **keinerlei Digest-Authentifizierung, keine
    Ueberpruefung des id/key-Paars ueberhaupt**. Das erklaert den
    ZWEITEN gemeldeten Fehler (v1.6.4-Code sendete eine leere Probe-
    Anfrage OHNE Datei an genau diesen Endpunkt, was prompt mit 400
    beantwortet wurde - nicht weil Authentifizierung fehlschlug,
    sondern weil ueberhaupt keine Datei mitgeschickt wurde und der
    Handler diese Pruefung offenbar VOR jeder denkbaren Auth-Pruefung
    durchfuehrt - die aber ohnehin nirgends im Code existiert).
  - `POST /api/v1/auth/request`/`GET /api/v1/auth/check/<id>`
    implementieren den Kopplungs-Handshake zwar korrekt genug, damit
    unser Dashboard eine erfolgreiche Kopplung sieht (jede Anfrage wird
    laut Code-Kommentar UND README bewusst automatisch autorisiert, da
    der Pi kein Display fuer eine physische Bestaetigung hat) - das
    dabei erzeugte id/key-Paar wird aber an keiner Stelle im gesamten
    Modul jemals wieder verwendet oder ueberprueft. Die Kopplung ist
    also rein kosmetisch/protokollkonform fuer Cura's Verbindungs-
    Dialog, hat aber keine tatsaechliche Sicherheitsfunktion in diesem
    Nachbau.
  **Implementierte Aenderung (generelle, nicht nachbau-spezifische
  Robustheit):** `_digest_challenge()` (Ruecknahme der bisherigen
  Fehler-werfenden Semantik) wurde zu `_digest_challenge_or_none()`
  umgebaut: liefert weiterhin die geparste Challenge bei einer echten
  401+Digest-Antwort (fuer echte Ultimaker-Hardware zwingend
  erforderlich), liefert aber jetzt **`None` statt eine Exception zu
  werfen**, wenn die Probe-Anfrage IRGENDEINE andere Antwort bekommt
  (200, 400, 201, ...) - das deckt sowohl "akzeptiert alles ohne Auth"
  als auch "lehnt aus einem anderen Grund ab, der nichts mit
  Authentifizierung zu tun hat" (wie beim Nachbau: fehlende Datei) ab,
  ohne zwischen beiden unterscheiden zu muessen - in beiden Faellen ist
  die richtige Reaktion identisch: den echten Upload OHNE
  Authorization-Header senden. `send_print()` fuegt den
  `Authorization`-Header nur noch bedingt hinzu, wenn `challenge is not
  None`. **Wichtig: das ist kein nachbau-spezifischer Hack**, sondern
  eine allgemein sinnvolle Verhaltensweise ("nutze Authentifizierung,
  falls verlangt, sonst nicht") - echte Ultimaker-Hardware, die
  weiterhin zwingend 401+Digest liefert, ist davon unveraendert
  betroffen und funktioniert weiterhin wie bisher; nur Server, die GAR
  KEINE Auth verlangen, werden jetzt zusaetzlich unterstuetzt, statt
  einen (in diesem Fall falschen) Fehler zu erzwingen.
  **Getestet:** ein Test-Server, der EXAKT das Verhalten der echten
  `ultimaker_api.py` nachbildet (auth/verify immer 200, print_job prueft
  nur auf `"file"` im Multipart-Body, keinerlei Auth-Pruefung) -
  `send_print()` funktioniert jetzt korrekt End-to-End dagegen. Zusaetzlich
  weiterhin bestaetigt: (1) echte Ultimaker-Hardware-Simulation (401 +
  Digest-Challenge, korrekte Zugangsdaten) funktioniert unveraendert -
  keine Regression; (2) falsche Zugangsdaten bei einem Server, der
  tatsaechlich Digest-Auth verlangt, wird weiterhin korrekt als Fehler
  erkannt (nicht faelschlich als "keine Auth noetig" fehlinterpretiert,
  da dieser Fall ueber einen echten 401 mit gueltiger Digest-Challenge
  laeuft, nur die spaetere Antwort auf den ECHTEN Upload mit den
  falschen Daten schlaegt fehl - unveraendertes Verhalten). Vollstaendiger
  Regressionstest mit gemischten Druckertypen weiterhin erfolgreich.
  **Bestaetigung durch den Nutzer, dass der Druckstart gegen den
  Nachbau jetzt tatsaechlich funktioniert, stand zum Zeitpunkt dieser
  Übergabe noch aus** - basiert aber diesmal auf einer Verifikation
  gegen den TATSAECHLICHEN, vom Nutzer bereitgestellten Quellcode, nicht
  mehr auf einer Vermutung aus dem Fehlerbild - deutlich hoehere
  Zuversicht als bei den beiden vorherigen Versuchen.
  **Lesson Learned:** Nach ZWEI aufeinanderfolgenden Fehlversuchen, das
  Problem allein aus der Fehlermeldung zu erschliessen (v1.6.3, v1.6.4),
  war die direkte Einsicht in den tatsaechlichen Server-Code der
  entscheidende Schritt - beide vorherigen "Robustheits-Fixes" waren
  in sich schluessig und plausibel, trafen aber nicht die tatsaechliche
  Ursache, weil sie auf Annahmen ueber ein unbekanntes System beruhten.
  Bei der Fehlersuche gegen ein System, dessen Quellcode potenziell
  verfuegbar ist (hier: ein Projekt, das der Nutzer selbst mit Claude in
  einem anderen Chat gebaut hat), sollte das Anfordern des tatsaechlichen
  Codes VOR weiteren Vermutungen stehen, sobald mehr als ein
  Vermutungsversuch fehlgeschlagen ist.

  **v1.6.6 - NEUER, ECHTER BUG GEFUNDEN: Farb-Zuordnung verlangte
  byte-genaue Uebereinstimmung, obwohl die richtige Farbe physisch
  vorhanden war.** Waehrend der Ultimaker-Nachbau-Fall (v1.6.5) noch
  offen war, meldete der Nutzer ein NEUES, unabhaengiges Problem: der
  bereits mehrfach beobachtete "Aufheizen des Druckbetts"-Hang trat auf
  einem X1C erneut auf - diesmal bei einem EINFARBIGEN Druck mit
  automatischer AMS-Zuordnung, obwohl mehrfarbige Drucke seit den
  fruehe­ren Fixes (v1.5.10 flow_cali, v1.6.2 ams_mapping-Indizierung)
  zuverlaessig funktioniert hatten. **Diagnose-Weg (mehrere Abzweigungen,
  bis zur tatsaechlichen Ursache):**
  1. Zunaechst vermutet: `flow_cali:true` (seit v1.5.10 fuer ALLE Drucke
     erzwungen, nicht nur Mehrfarb-Drucke) koennte fuer Einzelfarb-
     Drucke einen neuen Regressions-Fehler verursachen - Recherche ergab
     aber keinen eindeutigen Beleg, UND mechanisch haette Flusskalibrierung
     erst NACH dem Aufheizen relevant werden duerfen, nicht davor - diese
     Theorie wurde deshalb nicht weiterverfolgt.
  2. Der bewaehrte Diagnose-Test (Druck direkt am Display starten) wurde
     vorgeschlagen, aber durch die Antworten des Nutzers ueberholt: er
     stellte fest, dass es **am AMS-Zuordnungsdialog selbst** liegt - im
     SELBEN Dialog fuehrt "automatischen Vorschlag uebernehmen" zum
     Haengenbleiben, "Material selbst auswaehlen" funktioniert.
  3. Erste Vermutung (falsch): ein JS-Bug beim Auslesen von "suggested"
     vs. manuell gewaehltem Wert - der Code-Review zeigte aber, dass
     beide Pfade strukturell korrekt denselben Werttyp liefern.
  4. Entscheidende Klarstellung durch den Nutzer: der Dialog zeigte in
     Wahrheit **"Keine passende Farbe im AMS gefunden"** - der
     automatische Vorschlag fiel also auf "Extern/manuell" zurueck,
     OBWOHL der Nutzer bestaetigte, dass Fach 0 tatsaechlich blaues PLA
     enthielt und die Datei "PLA Blau" verlangte - physisch war die
     richtige Spule vorhanden, unsere Zuordnung fand sie trotzdem nicht.
  **Tatsaechliche Ursache:** `_find_matching_tray()` verlangte bisher
  eine BYTE-GENAUE Hex-Farb-Uebereinstimmung (`tray_color != want_color:
  continue`). Der vom Slicer in der `.3mf` hinterlegte Farbwert fuer
  "Blau" und der vom AMS/RFID gemeldete Farbwert fuer dieselbe physische
  Spule "Blau" muessen aber nicht byte-identisch sein (z. B. durch
  unterschiedliche Bambu-Filament-Profile, Rundungsdifferenzen o. Ä.) -
  beide sind zweifellos "Blau" fuer einen Menschen, aber technisch zwei
  verschiedene Hex-Werte. Das erklaert auch die FRUeHERE Nutzer-
  Beobachtung (vor v1.6.6, siehe Chatverlauf zum X1C-Mehrfarb-Fall):
  "Gruen und Hellgruen ... sollte von der automatischen Zuordnung
  automatisch als passend akzeptiert werden" - dieselbe Grundursache,
  nur mit einem NOCH GROESSEREN Farbunterschied.
  **Implementierte Aenderung:**
  - Neue Funktion `_color_distance(hex_a, hex_b)`: berechnet den
    euklidischen Abstand zweier 6-stelliger Hex-Farben im RGB-Raum
    (0 = identisch).
  - Neue Konstante `COLOR_MATCH_TOLERANCE = 30` - **bewusst konservativ
    gewaehlt**: faengt kleine, unbeabsichtigte Abweichungen (Rundung,
    unterschiedliche Profile fuer "dieselbe" Farbe) ab, ist aber weit
    davon entfernt, tatsaechlich unterschiedliche Farben zu verwechseln
    (Gruen/Hellgruen liegen bei Distanz ~231, also weit ausserhalb der
    Toleranz - **bewusste Design-Entscheidung, Gruen/Hellgruen weiterhin
    NICHT automatisch gleichzusetzen**, da eine falsche automatische
    Zuordnung [Druck in der physisch falschen Farbe] schlimmer waere als
    der sichere Rueckfall auf manuelle Auswahl).
  - `_find_matching_tray()` umgebaut: statt "erstes Fach mit exakter
    Farbe gewinnt" jetzt "Fach mit der GERINGSTEN Farbabweichung
    INNERHALB der Toleranz gewinnt" (bei mehreren moeglichen Kandidaten
    wird der naechstliegende Farbwert bevorzugt; bei einem exakten
    Treffer aendert sich das Verhalten nicht).
  - Verbundwerkstoff-Trennung (`_types_compatible()`, v1.5.5) bleibt
    davon unberuehrt und wird weiterhin unabhaengig geprueft - ASA-CF
    kann also auch mit der neuen Farbtoleranz nicht mit reinem ASA
    verwechselt werden.
  **Getestet:** `_color_distance()` isoliert mit mehreren realistischen
  Werten kalibriert (kleine Abweichungen ~8 → innerhalb Toleranz,
  Gruen/Hellgruen ~231 → weit ausserhalb, eindeutig andere Farben wie
  Rot vs. Blau → weit ausserhalb); `_find_matching_tray()` mit dem
  EXAKTEN gemeldeten AMS-Setup (Fach 0 Blau, Fach 1 leer, Fach 2 Grau,
  Fach 4 Schwarz) und einem leicht abweichenden Blau-Hexwert fuer die
  Datei nachgebildet - waehlt jetzt korrekt Fach 0 statt "kein Treffer";
  Regressionstests fuer exakte Treffer, "am naechsten gewinnt bei
  mehreren Kandidaten", eindeutig unterschiedliche Farben (Rot vs. Blau)
  und die ASA/ASA-CF-Trennung (v1.5.5) bestaetigen keine Regression.
  Vollstaendiger End-to-End-Test von der `.3mf`-Datei bis zur `/print/
  prepare`-API-Antwort mit dem exakten gemeldeten AMS-Setup bestaetigt
  `suggested_tray: 0` (Blau) statt `-1` (Extern/manuell).
  **Offene, separate Beobachtung (nicht durch diesen Fix abgedeckt):**
  Der Nutzer merkte an, dass beim Rueckfall auf "Extern/manuell" (wenn
  wirklich keine passende Farbe gefunden wird) am Drucker-Display KEINE
  Material-Abfrage erscheint, sondern der Drucker einfach haengen
  bleibt. Das war bereits VOR v1.6.6 als offene, unbestaetigte
  Vermutung dokumentiert (siehe fruehe Chronologie zum A1-Mini-Druck-
  start: "der Druck muesste dann eigentlich trotzdem starten, ggf. mit
  Nachfrage am Display") - mit diesem Fall erstmals empirisch
  bestaetigt, dass es tatsaechlich zu einem Haengenbleiben statt einer
  Nachfrage kommt. Da dieser Fix (bessere Farb-Erkennung) den
  KONKRETEN gemeldeten Fall bereits loesen sollte (die passende Farbe
  wird jetzt gefunden, kein Rueckfall auf Extern/manuell mehr noetig),
  wurde diese separate Beobachtung nicht weiterverfolgt - waere aber
  relevant, falls in Zukunft ein Fall auftritt, bei dem TATSAECHLICH
  keine passende Farbe im AMS vorhanden ist (echtes Extern/manuell-
  Szenario) und der Druck dabei haengt statt eine Nachfrage zu zeigen.
  Dann waere zu klaeren, ob unser MQTT-Kommando fuer den externen/
  manuellen Fall ein zusaetzliches Feld braucht, das wir bisher nicht
  kennen - dafuer waere (wie schon mehrfach zuvor) ein MQTT-Sniffer-
  Vergleich mit Bambu Studio fuer einen absichtlich auf "Extern"
  gestellten Druck der praezisestee naechste Schritt.
  **Bestaetigung durch den Nutzer stand zum Zeitpunkt dieser Übergabe
  noch aus.**

  **v1.6.7 - NEUES FEATURE (kein Bugfix): H2-Serie als dritte
  Druckerfamilie ergaenzt.** Auf Nutzerwunsch: Bambu Lab hat seit der
  urspruenglichen X1/A1-Unterscheidung (v1.6.1) eine dritte Produktlinie
  eingefuehrt, die H2-Serie (H2S, H2D, H2D Pro, H2C - recherchiert und
  bestaetigt ueber mehrere offizielle/haendlerseitige Quellen, keine
  geratenen Modellnamen). Der Nutzer wies explizit an: mangels eigener
  Erkenntnisse zum FTPS-Verhalten der H2-Serie soll sie VORERST
  dieselbe Uebertragungsmethode wie die X1-Serie verwenden.
  **Implementierte Aenderung:**
  - Neue Zuordnungstabelle `BAMBU_FAMILY_TO_FTPS_PROFILE` (Modulebene,
    direkt nach `FTPS_PROFILES` platziert): bildet die vom Nutzer
    gewaehlte Druckerfamilie ("x1"/"a1"/"h2") auf ein tatsaechliches
    Verbindungsprofil aus `FTPS_PROFILES` ab. Fuer "h2" aktuell `"x1"`
    - eine bewusste, im Code ausfuehrlich begruendete Annahme (H2-Serie
    laeuft vermutlich wie X1C/X1E auf einer vollwertigen Linux-Basis,
    eher vergleichbar mit der X1- als der leichtgewichtigeren,
    vermutlich ESP32-basierten A1-Serie), aber unbestaetigt. Diese
    Trennung (Familie vs. tatsaechliches Profil) ist bewusst so
    gewaehlt, dass eine kuenftige Korrektur (z. B. falls die H2-Serie
    doch ein eigenes Profil braucht) NUR diese eine Zuordnungstabelle
    betrifft - `FTPS_PROFILES` selbst, `_ftps_upload()`s Alternierungs-
    Logik und alle Tests bleiben davon unberuehrt, es sei denn, ein
    komplett neues, drittes Profil wird noetig.
  - `PrinterConnection._ftps_upload()`: liest jetzt `known_profile =
    BAMBU_FAMILY_TO_FTPS_PROFILE.get(known_family, "x1")` statt die
    Familie direkt als Profilnamen zu verwenden - die Alternierungs-
    Logik selbst (bekanntes Profil an 1./3. Stelle, das jeweils andere
    als Fallback an 2. Stelle) bleibt unveraendert.
  - `api_add_printer()`-Route und `DashboardApp.add_printer()`:
    Validierung um `"h2"` erweitert (`bambu_family not in ("x1", "a1",
    "h2")` faellt weiterhin auf `"x1"` zurueck).
  - Frontend: neue `<option value="h2">H2-Serie (H2S, H2D, H2D Pro,
    H2C)</option>` im "Drucker hinzufuegen"-Formular, Hinweistext um
    einen Satz zur H2-Serie ergaenzt.
  - `load_config()`s Rueckwaertskompatibilitaets-`setdefault()` bleibt
    unveraendert (`"x1"` als Default fuer alle bestehenden Konfigu-
    rationen ohne dieses Feld) - keine Anpassung noetig, da "h2" nur
    ein zusaetzlicher, gueltiger Wert ist, kein veraendertes
    Standardverhalten.
  **Getestet:** H2-Drucker anlegen und `bambu_family="h2"` korrekt
  gespeichert bestaetigt; ungueltiger Familienwert faellt weiterhin
  korrekt auf `"x1"` zurueck; `BAMBU_FAMILY_TO_FTPS_PROFILE`-Zuordnung
  isoliert verifiziert (`h2`→`x1`, `x1`→`x1`, `a1`→`a1`); vollstaendiger
  FTPS-Upload-Test mit einem H2-Drucker bestaetigt, dass tatsaechlich
  das `x1`-Profil beim ERSTEN Versuch verwendet wird (Fake-Helfer
  protokolliert das verwendete Profil); Fallback-Alternierung fuer
  H2-Drucker getestet (simulierter Fehlschlag mit `x1`-Profil fuehrt
  korrekt zum Fallback auf `a1`-Profil im zweiten Versuch - die
  bestehende Alternierungs-Logik funktioniert unveraendert, unabhaengig
  von der Familie); Rueckwaertskompatibilitaet mit einer alten
  `config.json` ohne `bambu_family`-Feld bestaetigt (weiterhin `"x1"`);
  HTML-Formular enthaelt die neue Option; vollstaendiger Regressionstest
  mit allen drei Familien gleichzeitig (X1/A1/H2) angelegt und ueber
  `/api/status` abgefragt.
  **Kein Test gegen echte H2-Serie-Hardware moeglich** (dem Nutzer
  liegt aktuell offenbar keine vor) - die "x1"-Profil-Annahme ist
  reine Vorsichtsmassnahme, keine verifizierte Tatsache. Sollte ein
  Nutzer mit H2-Serie-Hardware kuenftig einen FTPS-Fehler melden, waere
  der erste Schritt zu pruefen, ob Profil "a1" (der automatische
  Fallback im zweiten Versuch) erfolgreich ist - falls ja, sollte
  `BAMBU_FAMILY_TO_FTPS_PROFILE["h2"]` einfach auf `"a1"` umgestellt
  werden. Falls WEDER "x1" NOCH "a1" fuer die H2-Serie funktionieren,
  waere ein komplett neues, drittes Profil in `FTPS_PROFILES` noetig -
  dann waere die gleiche Diagnose-Methodik wie bei A1 Mini angebracht
  (Vergleich mit Bambu Studio, TLS-Version/Sitzungs-Wiederverwendung/
  Verbindungsabschluss systematisch durchtesten, siehe Chronologie zu
  v1.5.0-v1.6.0 fuer das Vorgehen).

  **v1.6.8 - NEUES FEATURE (kein Bugfix): P1-, P2- und X2-Serie nach
  demselben Muster wie H2 (v1.6.7) ergaenzt.** Auf Nutzerwunsch,
  explizit "auf die gleiche Weise" wie H2: drei weitere Bambu-
  Produktlinien als Druckerfamilie waehlbar - P1 (P1P, P1S), P2 (P2S)
  und X2 (X2D). Modellnamen recherchiert und ueber mehrere unabhaengige
  Quellen (Bambu-eigene Vergleichsseite, Haendlerseiten, Fachportale)
  bestaetigt, keine geratenen Bezeichnungen. Alle drei nutzen - wie bei
  H2 bereits mangels eigener Erkenntnisse entschieden - vorerst
  dasselbe FTPS-Profil wie die X1-Serie:
  - **P1-Serie:** laut Bambu Labs eigener Ankuendigung des P2S
    technisch direkt von der X1 abgeleitet ("retained the core
    technology" der X1, nur guenstigere Hardware/weniger Sensorik,
    urspruenglich als preiswertere X1-Variante eingefuehrt) - von den
    ergaenzten Familien am ehesten TATSAECHLICH mit dem X1-Profil
    identisch, nicht nur mangels Alternative angenommen.
  - **X2-Serie (X2D):** offizieller, direkter Nachfolger der im Maerz
    2026 eingestellten X1C/X1E - ebenfalls vollwertige Linux-Basis zu
    erwarten, X1-Profil als naheliegendste Annahme.
  - **P2-Serie (P2S):** Nachfolger der P1-Serie, "combines ... the
    P1-Series with next-generation technologies from H2D/H2S" - laut
    Recherche technische Abstammung nicht ganz eindeutig zwischen
    P1-/X1- und H2-Technik, aber ebenfalls eher mit der X1- als mit
    der leichtgewichtigeren A1-Serie vergleichbar (beide sind
    vollwertige Linux-Systeme, kein ESP32-artiger Aufbau).
  **Implementierte Aenderung:**
  - `BAMBU_FAMILY_TO_FTPS_PROFILE` um drei Eintraege ergaenzt:
    `"p1": "x1"`, `"p2": "x1"`, `"x2": "x1"` (alle vorlaeufig, analog
    zu `"h2"`).
  - Validierung an beiden bisherigen Stellen (`api_add_printer()`-
    Route, `DashboardApp.add_printer()`) refaktoriert: statt der
    Familie gegen eine hartkodierte Tupel-Liste zu pruefen (die bei
    jeder neuen Familie an ZWEI Stellen synchron gehalten werden
    musste), wird jetzt direkt gegen die Schluessel von
    `BAMBU_FAMILY_TO_FTPS_PROFILE` geprueft (`bambu_family not in
    BAMBU_FAMILY_TO_FTPS_PROFILE`) - eine neue Familie kuenftig
    hinzuzufuegen erfordert dadurch nur noch EINEN Code-Ort (die
    Zuordnungstabelle selbst), nicht mehr mehrere synchron zu
    haltende Stellen. Diese Refaktorierung ist rein strukturell, kein
    Verhaltensunterschied fuer bestehende Familien.
  - Frontend: drei neue `<option>`-Eintraege im "Drucker hinzufuegen"-
    Formular (`p1`/`p2`/`x2`), Hinweistext auf "H2-, P1-, P2- und
    X2-Serie" erweitert.
  **Getestet:** alle drei neuen Familien einzeln angelegt und
  `bambu_family` korrekt gespeichert bestaetigt; Profilzuordnung fuer
  alle drei isoliert verifiziert (`p1`/`p2`/`x2` → jeweils `"x1"`);
  bestehende Familien (`x1`/`a1`/`h2`) nach der Refaktorierung
  weiterhin unveraendert korrekt; ungueltiger Wert faellt weiterhin auf
  `"x1"` zurueck; vollstaendiger FTPS-Upload-Test mit einem X2-Drucker
  bestaetigt, dass tatsaechlich das `x1`-Profil beim ERSTEN Versuch
  verwendet wird (Fake-Helfer protokolliert das verwendete Profil);
  vollstaendiger API-Route-Test fuer alle vier "unbestaetigten"
  Familien (h2/p1/p2/x2); HTML-Formular enthaelt alle neuen Optionen;
  Regressionstest mit allen SECHS Familien gleichzeitig angelegt und
  ueber `/api/status` abgefragt.
  **Kein Test gegen echte P1-, P2- oder X2-Serie-Hardware moeglich**
  (dem Nutzer liegt aktuell offenbar keine vor) - wie bei H2 sind die
  "x1"-Profil-Annahmen fuer P2 und X2 reine Vorsichtsmassnahmen, keine
  verifizierten Tatsachen (fuer P1 etwas besser abgesichert durch die
  direkte technische Abstammung von X1). Gleiches Vorgehen wie bei H2
  fuer die Weiterarbeit: bei gemeldeten FTPS-Fehlern zuerst pruefen, ob
  der automatische Fallback (Profil "a1" im zweiten Versuch) hilft -
  falls ja, genuegt eine einzeilige Aenderung der Zuordnungstabelle;
  falls nein, dieselbe Diagnose-Methodik wie beim A1-Mini-Fall
  anwenden (siehe Chronologie zu v1.5.0-v1.6.0).
- **Zweiter, unabhängiger MQTT-Broker** (`ExtrasMqttManager`) für frei
  definierbare Sensoren/Schalter, die einer Drucker-Karte angehängt
  werden. Aktivierung über `extras_mqtt` in `config.json`, Zuordnung über
  die `extras`-Liste je Drucker. **Nur config-basiert**, kein Formular in
  der Oberfläche dafür (bewusste Scope-Entscheidung).
- **Restdruckzeit** wird über `formatRemaining()` (JS) als „X h Y min
  verbleibend" formatiert (Bambu Lab, OctoPrint, Ultimaker liefern
  `remaining_min`; Formlabs/Creality liefern es nicht).
- **PyInstaller/GitHub Actions:** `pyinstaller --onefile --name
  DruckerDashboard --console app.py`. Der Workflow in
  `.github/workflows/build-exe.yml` baut bei jedem Push automatisch und
  legt das Ergebnis als Artifact ab (bei Tag-Push zusätzlich als Release).
- **Druckauftrags-Verlauf je Drucker (neu seit MK6 v1.0.0).** Fuer JEDEN
  Drucker (unabhaengig vom Typ) wird beim Anlegen/Programmstart
  automatisch `<Ordner der exe>/print_history/<drucker-id>/` angelegt
  (`DashboardApp._start_printer()` → `PrintHistoryStore.ensure_dir()`,
  laeuft sowohl fuer beim Start aus `config.json` geladene als auch neu
  ueber `add_printer()` hinzugefuegte Drucker, da beide Wege ueber
  `_start_printer()` fuehren). Tatsaechlich befuellt wird der Verlauf
  nur bei erfolgreichem Versand ueber die bestehenden Sende-Pfade:
  `DashboardApp.start_confirm_print_job()` (Bambu, nach `conn.send_print()`)
  und `DashboardApp.send_ultimaker_print_now()` (Ultimaker, nach
  `conn.send_print()`) rufen jeweils `self.history.add_entry(...)` VOR
  dem bestehenden `_cleanup_job_file()`-Aufruf auf (der die temporaere
  Upload-Datei loescht) - `add_entry()` KOPIERT die Datei zuvor in den
  Verlaufsordner, ruehrt das Original also nicht an.
  - Ablage: `<job_id><endung>` (Originaldatei), optional `<job_id>.png`
    (Vorschaubild, siehe unten), plus ein gemeinsames `index.json` je
    Drucker-Ordner (Liste, neueste zuerst). Automatische Begrenzung auf
    `PRINT_HISTORY_MAX_JOBS = 30` Eintraege je Drucker - `add_entry()`
    entfernt ueberzaehlige aeltere Eintraege samt Dateien direkt beim
    Einfuegen.
  - **Vorschaubilder:** bei Bambu (`.gcode.3mf`, ein ZIP-Container) wird
    das von Bambu Studio/OrcaSlicer mitgelieferte Plate-Vorschaubild
    gelesen (`Metadata/plate_1.png`, mit `Metadata/top_1.png` und einem
    generischen `Metadata/plate_*.png`-Scan als Fallback fuer abweichende
    Slicer-/Profilversionen - siehe `_extract_thumbnail()`). Bei
    Ultimaker (`.gcode`, reiner Cura-Textexport) wird BEWUSST **kein**
    Extraktionsversuch unternommen - anders als beim klar dokumentierten
    Bambu-ZIP-Format gibt es fuer in `.gcode`-Kommentaren eingebettete
    Vorschaubilder keine ueber alle Cura-Versionen/Profile hinweg
    verifizierte Struktur; ein Rateversuch wuerde gegen das Prinzip
    "keine Endpunkte/Formate raten" (siehe Abschnitt 6, Punkt 1)
    verstossen. Eintraege ohne Bild zeigen im Frontend ein generisches
    Datei-Icon (`FILE_ICON`) statt eines Fotos - kein Fehler.
  - **Untermenue je Kachel:** neues Uhr-Symbol (`.hist-icon`, JS-Konstante
    `HIST_ICON`) im `card-head` JEDER Karte (auch Formlabs/OctoPrint/
    Creality, obwohl dort aktuell nie Eintraege entstehen - Konsistenz
    "jeder Drucker bekommt einen Verlauf" wichtiger als Sonderfaelle je
    Typ) oeffnet ein Modal (`openHistoryModal()`) mit Dateiname, Datum
    und Vorschaubild/Platzhalter je Eintrag, plus "Erneut drucken"
    (`reprintHistoryEntry()`) und "Loeschen" (`deleteHistoryEntry()`).
  - **"Erneut drucken" ist additiv, keine Parallel-Logik:**
    `DashboardApp.reprint_from_history()` kopiert die Verlaufsdatei in
    einen frischen temporaeren Job-Ordner (identisch zum Muster von
    `api_print_prepare()`/`api_ultimaker_print()`) und ruft dann fuer
    Bambu-Drucker ganz normal `prepare_print_job()` auf - der Nutzer
    durchlaeuft also wieder den bestehenden AMS-Zuordnungsdialog
    (`openAmsModal()`), NICHT die urspruenglich beim ersten Druck
    gewaehlte Zuordnung blind wiederholt (AMS-Bestueckung kann sich seit
    dem letzten Druck geaendert haben). Fuer Ultimaker wird direkt
    `send_ultimaker_print_now()` wiederverwendet (keine AMS-Zuordnung
    noetig, Druck startet sofort). Die JSON-Antwort der Reprint-Route
    ist bei Bambu bewusst identisch zu `/print/prepare` aufgebaut, damit
    das Frontend `openAmsModal()` unveraendert wiederverwenden kann.
  - Entfernen eines Druckers (`remove_printer()`) loescht seinen
    Verlaufsordner NICHT automatisch (bewusste Entscheidung gegen
    stillen Datenverlust) - er bleibt als verwaister Ordner bestehen und
    kann bei Bedarf manuell geloescht werden.
  - **Getestet (ohne echten Drucker):** vollstaendiger Flask-Test-Client-
    Smoke-Test - Verlaufsordner wird beim Anlegen jedes Druckertyps
    automatisch erzeugt; `add_entry()`/Thumbnail-Extraktion gegen eine
    synthetisch gebaute, aber strukturell echte `.gcode.3mf`-Testdatei
    (`project_settings.config` + `slice_info.config` + `plate_1.png`);
    `GET .../history` liefert den Eintrag; Thumbnail-Route liefert
    korrektes PNG; `POST .../reprint` liefert dieselbe AMS-Vorschau wie
    `/print/prepare` (Filament-/Typ-Filterung nach Plate-1-Nutzung
    korrekt uebernommen); `DELETE` entfernt Eintrag + Dateien, Index
    bleibt bestehen; Pruning-Grenze (30 Eintraege) mit 35 nacheinander
    hinzugefuegten Eintraegen verifiziert (aelteste 5 samt Dateien
    entfernt); Ultimaker-Reprint ohne vorherige Kopplung liefert einen
    sauberen 400-Fehler statt einer Ausnahme; Drucker-Entfernung laesst
    den Verlaufsordner nachweislich unangetastet. Kein Test gegen echte
    Hardware noetig, da diese Funktion ausschliesslich mit bereits vom
    Dashboard verwalteten lokalen Dateien arbeitet, nicht mit neuen
    Drucker-Protokollaufrufen.
- **Kartenlayout 1/2/3-spaltig (neu seit MK6 v1.1.0).** Rein
  praesentatorische Erweiterung, keine Backend-/`config.json`-Aenderung.
  - **CSS:** `main`/`#printerList` ist ein CSS-Grid
    (`grid-template-columns:1fr` im Grundzustand). Zwei Modifier-Klassen
    `.cols-2`/`.cols-3` auf demselben Element schalten auf
    `repeat(2, 1fr)` bzw. `repeat(3, 1fr)` um, inkl. groesserer
    `max-width` (1100px/1600px/2000px), damit die Karten im Mehrspalten-
    Modus nicht unnoetig gestaucht werden. `@media`-Regeln reduzieren die
    Spaltenzahl automatisch bei schmalerem Browserfenster (3→2 unter
    1150px, 2/3→1 unter 760px) - die manuelle Auswahl bleibt dabei
    erhalten, nur die tatsaechlich gerenderte Spaltenzahl weicht
    voruebergehend ab.
  - **Card-interne Aufteilung folgt mit (Container Queries):** `.card-
    body` (Status links, Steuerung rechts) hatte bereits eine
    `@media(max-width:760px)`-Regel fuer schmale Browserfenster. Neu
    zusaetzlich: `.printer-card{ container-type:inline-size; }` +
    `@container (max-width:560px){ .card-body{ grid-template-
    columns:1fr; } }` - dadurch faellt die Karten-Innenaufteilung auch
    dann auf einspaltig zurueck, wenn die KARTE SELBST schmal wird (z. B.
    im 3-Spalten-Modus auf einem normal breiten Monitor), nicht nur bei
    schmalem Gesamtfenster. Rein additiv: Browser ohne Container-Query-
    Unterstuetzung ignorieren die `@container`-Regel einfach und nutzen
    weiterhin nur die bestehende `@media`-Regel - kein Fallback-Risiko.
  - **UI:** neue Schaltflaechen-Gruppe `.layout-switch` (Buttons "1"/"2"/
    "3") im `<header>`, neben "+ Drucker hinzufuegen". Aktiver Modus wird
    per `.layout-btn.active`-Klasse hervorgehoben.
  - **JS:** `setLayoutCols(cols)` setzt/entfernt `.cols-2`/`.cols-3` auf
    `#printerList`, markiert den aktiven Button und schreibt die Wahl in
    `localStorage['dashboardLayoutCols']`. `getLayoutCols()` liest das
    beim Seitenaufruf zurueck (Fallback 1, auch falls `localStorage`
    nicht verfuegbar ist, z. B. privater Modus - Try/Catch). Aufruf
    `setLayoutCols(getLayoutCols())` erfolgt beim Start noch vor
    `loadVersion()`/`refresh()`.
  - **Bewusst `localStorage` statt `config.json`:** dies ist eine reine
    Anzeige-Praeferenz je Browser/Geraet, keine geteilte Dashboard-
    Konfiguration - mehrere Personen/Bildschirme koennen unterschiedliche
    Layouts bevorzugen, ohne sich gegenseitig zu beeinflussen.
  - **Getestet:** `python3 -m py_compile app.py`; Flask-Test-Client-
    Smoke-Test prueft, dass `GET /` die neuen Marker enthaelt
    (`class="layout-switch"`, alle drei `setLayoutCols(n)`-Aufrufe,
    `getLayoutCols`-Funktion, `main.cols-2`/`main.cols-3`-Regeln);
    zusaetzlich `node --check` auf dem extrahierten `<script>`-Block
    (Syntaxpruefung des gesamten Frontend-JS, nicht nur des neuen Teils).
    Kein Hardware-Test noetig (rein clientseitige CSS/JS-Aenderung ohne
    neue Backend-Route).
- **Warteschlange je Drucker (neu seit MK6 v1.2.0).** Groesstes MK6-
  Feature seit dem Druckauftrags-Verlauf - siehe README Abschnitt 3j fuer
  die Nutzersicht. Kernidee: ein Druckauftrag wird nur dann SOFORT an
  einen Bambu-/Ultimaker-Drucker geschickt, wenn dieser gerade NICHT
  beschaeftigt ist; ansonsten landet er in einer neuen, editierbaren
  Warteschlange, die der Nutzer nach Fertigstellung des laufenden Drucks
  per Knopfdruck weiterverarbeitet.
  - **`PRINTER_BUSY_STATES`** (Modul-Konstante, direkt unter
    `PRINT_HISTORY_MAX_JOBS`): dieselbe Zustandsmenge, die `stateClass()`
    im Frontend fuer den "running"/"paused"-Badge nutzt (`RUNNING`,
    `PRINTING`, `WASHING`, `CURING`, `BUSY`, `OPERATIONAL`, plus bewusst
    `PAUSE`/`PAUSED` dazu - ein pausierter Druck belegt den Druckraum
    weiterhin). `DashboardApp.is_printer_busy()` prueft `gcode_state` der
    laufenden `PrinterConnection`/`UltimakerConnection` gegen diese Menge;
    ein unbekannter/nicht verbundener Drucker gilt bewusst als NICHT
    beschaeftigt (sonst waere er das faelschlich dauerhaft, solange noch
    kein Status empfangen wurde - ein echtes Verbindungsproblem wird
    ohnehin beim eigentlichen `send_print()` gemeldet).
  - **`PrintQueueStore`** (neue Klasse, direkt nach `PrintHistoryStore`):
    Ablage strukturell identisch zu `PrintHistoryStore`
    (`print_queue/<drucker-id>/index.json` + `<job_id><endung>` +
    optional `<job_id>.png`), mit EINEM bewussten Unterschied:
    `add_entry()` haengt neue Eintraege am ENDE der Liste an (nicht vorne
    wie beim Verlauf), damit Position 0 immer der AELTESTE/naechste
    Auftrag ist - passend zur gewuenschten Anzeige "aeltester zuerst"
    (Verlauf zeigt bewusst umgekehrt "neuester zuerst"). Zusaetzliches
    Feld je Eintrag: optionales `history_ref` ({"printer_id","job_id"}) -
    gesetzt, wenn der Auftrag urspruenglich aus einem Verlaufseintrag
    stammt. Neue Methode `reorder(printer_id, ordered_job_ids)` validiert,
    dass die uebergebene Menge an job_ids EXAKT der aktuellen Warteschlange
    entspricht (sonst No-Op mit `False`-Rueckgabe) - verhindert Datenverlust
    durch einen veralteten Reorder-Request (z. B. zwei gleichzeitig offene
    Browser-Tabs).
  - **Kein doppelter Verlaufseintrag beim Reprint (neue Anforderung):**
    `PrintHistoryStore.touch_entry(printer_id, job_id)` aktualisiert einen
    BESTEHENDEN Verlaufseintrag (Zeitstempel + an Position 0 verschoben),
    OHNE einen neuen Eintrag anzulegen. `DashboardApp.
    _record_history_after_send(job)` (neue gemeinsame Methode, ersetzt die
    frueher in `start_confirm_print_job()`/`send_ultimaker_print_now()`
    direkt aufgerufene `history.add_entry()`) entscheidet nach jedem
    ERFOLGREICHEN Senden: `job["history_ref"]` gesetzt UND dessen
    `printer_id` == Ziel-`printer_id` des gerade gesendeten Auftrags ->
    `touch_entry()` (kein Duplikat); sonst -> normales `add_entry()` (neuer
    Eintrag - korrekt, wenn der Auftrag einem ANDEREN Drucker zugewiesen
    wurde, denn dort wurde ja tatsaechlich zum ersten Mal gedruckt). Direkt
    im Anschluss: ist `job["queue_ref"]` gesetzt, wird dieser
    Warteschlangen-Eintrag jetzt entfernt (`queue.delete_entry()`) - ERST
    NACH bestaetigtem Erfolg, nicht schon beim Dequeuen (siehe naechster
    Punkt).
  - **`history_ref`/`queue_ref` durch den bestehenden Job-Fluss geschleift:**
    `prepare_print_job()` und `send_ultimaker_print_now()` haben je zwei
    neue optionale Parameter (`history_ref=None, queue_ref=None`), die im
    `_print_jobs[job_id]`-Eintrag mitgespeichert (Bambu) bzw. per Closure
    an den Worker-Thread weitergereicht werden (Ultimaker) - beide Wege
    laufen am Ende durch `_record_history_after_send()`. Rueckwaertskompatibel:
    beide Parameter sind optional, bestehende Aufrufstellen ohne diese
    Argumente verhalten sich unveraendert (`history_ref=None` -> immer
    `add_entry()`, wie vor v1.2.0).
  - **`reprint_from_history()` erweitert:** prueft jetzt zuerst
    `is_printer_busy()`. Beschaeftigt -> `queue.add_entry()` DIREKT mit der
    Verlaufsdatei als Quelle (kein Zwischenkopieren in einen Temp-Ordner
    noetig - `add_entry()` kopiert ohnehin, das Original im Verlauf bleibt
    unangetastet), `history_ref` auf den eigenen Verlaufseintrag gesetzt,
    Rueckgabe `{"mode": "queued", "queue_entry": {...}}`. NICHT
    beschaeftigt -> wie bisher ueber `prepare_print_job()`/
    `send_ultimaker_print_now()`, aber jetzt ebenfalls MIT `history_ref` -
    auch ein direktes (nicht ueber die Warteschlange gelaufenes) "Erneut
    drucken" soll den Verlaufseintrag nur aktualisieren, nicht verdoppeln.
  - **`_copy_to_temp_job_dir(stored_path, filename)`** (neue
    `@staticmethod`): extrahiert das vorher in `reprint_from_history()`
    inline stehende "temporaeren Job-Ordner anlegen + Datei hineinkopieren"
    - jetzt von `reprint_from_history()` UND `start_next_queued_print()`
    gemeinsam genutzt, um Code-Duplikation zu vermeiden. Reines
    Utility-Refactoring ohne Verhaltensaenderung.
  - **`start_next_queued_print(printer_id)`** (neue Methode - "Druckraum
    leer"-Knopf): prueft SICHERHEITSHALBER erneut `is_printer_busy()`
    (verhindert einen versehentlichen Doppel-Klick waehrend eines noch
    laufenden Drucks), nimmt dann den AELTESTEN Warteschlangen-Eintrag
    (`entries[0]`), kopiert dessen Datei in einen frischen Temp-Ordner und
    dispatcht - wortwoertlich identisch zu `reprint_from_history()` - an
    `prepare_print_job()` (Bambu, AMS-Dialog erscheint erneut, da sich die
    Bestueckung seit dem Einreihen geaendert haben kann) bzw.
    `send_ultimaker_print_now()` (Ultimaker, sofortiger Druckstart). Der
    Warteschlangen-Eintrag wird NICHT beim Dequeuen entfernt, sondern erst
    von `_record_history_after_send()` nach bestaetigtem Erfolg - ein
    Abbruch im AMS-Dialog oder ein Sendefehler verliert den Auftrag also
    nicht aus der Warteschlange, "Druckraum leer" kann einfach erneut
    geklickt werden.
  - **Warteschlange manuell bearbeitbar:** `enqueue_upload()` (manueller
    Datei-Upload direkt in die Warteschlange, unabhaengig vom Beschaeftigt-
    Status - fuer vorausschauendes Planen), `reorder_print_queue()`
    (duenner Wrapper um `queue.reorder()`), `delete_print_queue_entry()`.
  - **Zuweisung an einen ANDEREN Drucker (neue Anforderung):**
    `add_history_entry_to_queue(printer_id, job_id, target_printer_id)` -
    kopiert einen Verlaufseintrag in die Warteschlange eines beliebigen
    Ziel-Druckers (Default: der eigene, fuer "In Warteschlange legen"),
    OHNE den Verlaufseintrag selbst zu entfernen; `history_ref` zeigt
    weiterhin auf den URSPRUENGLICHEN Drucker, damit die Dedup-Logik oben
    korrekt entscheidet (touch beim Ursprungsdrucker, add_entry bei jedem
    anderen). `move_queue_entry(printer_id, job_id, target_printer_id)` -
    VERSCHIEBT (nicht kopiert) einen Warteschlangen-Eintrag samt eventuell
    vorhandenem `history_ref` in die Warteschlange eines anderen Druckers
    und entfernt ihn aus der urspruenglichen.
  - **Neue REST-Routen** (alle unter `/api/printers/<id>/...`): `GET
    queue` (Liste, aeltester zuerst), `POST queue` (manueller Upload direkt
    in die Warteschlange), `GET queue/<job_id>/thumbnail`, `DELETE
    queue/<job_id>`, `POST queue/reorder` (Body `{"order": [job_id, ...]}`),
    `POST queue/next` ("Druckraum leer"), `POST queue/<job_id>/assign`
    (Body `{"target_printer_id": ...}`), `POST history/<job_id>/queue`
    (Body optional `{"target_printer_id": ...}`, Default = eigener
    Drucker). Bestehende Routen erweitert: `POST print/prepare` und `POST
    ultimaker/print` pruefen jetzt zuerst `is_printer_busy()` und liefern
    bei beschaeftigtem Drucker `{"mode": "queued", "queue_entry": {...}}`
    statt den normalen AMS-Vorbereitungs-/Sofort-Druck-Antworten; `POST
    history/<job_id>/reprint` kann jetzt ebenfalls `mode: "queued"`
    liefern.
  - **`all_status()` liefert `queue_count`** je Drucker (Laenge der
    Warteschlangen-Liste) - fuer das Zaehl-Badge am Warteschlangen-Symbol
    der Kachel, ueber denselben bestehenden 2,5-Sekunden-Poll (`GET
    /api/status`), kein separater Endpunkt noetig.
  - **Frontend:** neues Listen-Icon (`QUEUE_ICON`, `renderQueueIcon()`) NUR
    auf Bambu-/Ultimaker-Karten (bewusste Scope-Entscheidung - nur diese
    Typen unterstuetzen Druckversand per Dashboard-Upload). Neues Modal
    `queueModal` (Liste mit ▲/▼-Sortier-Buttons, "Zuweisen", "Loeschen",
    Datei-Upload-Button, "Druckraum leer"-Knopf). Neues generisches Modal
    `assignModal` (Dropdown mit allen anderen Bambu-/Ultimaker-Druckern,
    populiert aus `lastPrinterList` - der zuletzt von `refresh()`
    abgerufenen Druckerliste, kein zusaetzlicher Request noetig) - von
    sowohl Verlaufs- als auch Warteschlangen-Eintraegen aus aufrufbar
    (`openAssignModal('history'|'queue', printerId, jobId)`). Verlaufs-
    Modal um Sortier-Umschalter (`toggleHistorySort()`, rein clientseitige
    Sortierung von `lastHistoryEntries` - kein erneuter Server-Request)
    sowie "In Warteschlange"/"Zuweisen"-Buttons erweitert. `dzDrop()`/
    `dzDropUltimaker()` behandeln jetzt `data.mode === 'queued'` (Toast
    statt AMS-Dialog/Sofort-Druck-Polling).
  - **Getestet (ohne echten Drucker):** vollstaendige Kette per Flask-Test-
    Client + direktem Aufruf der `DashboardApp`-Methoden (`gcode_state`
    einer `PrinterConnection` manuell auf `RUNNING`/`IDLE` gesetzt, um
    Beschaeftigt-/Idle-Zustaende zu simulieren, da kein echter Drucker
    verfuegbar ist): Upload waehrend Idle -> normaler `/print/prepare`-Ablauf
    (kein `mode`-Feld); Upload waehrend Busy -> `mode: "queued"`, Datei
    landet nachweislich in der Warteschlange, urspruengliche Temp-Datei
    wird aufgeraeumt; `queue/next` waehrend Busy liefert Fehler (kein
    Absenden); `queue/next` waehrend Idle dispatcht korrekt an
    `prepare_print_job()`, Eintrag bleibt bis zum bestaetigten Erfolg
    erhalten (nach `cancel_print_job()` weiterhin in der Warteschlange
    vorhanden); Reorder mit korrekter/inkorrekter Job-id-Menge (Validierung
    greift); Loeschen; `move_queue_entry()` verschiebt nachweislich
    zwischen zwei Druckern (Quelle leer danach, Ziel hat den Eintrag);
    `_record_history_after_send()` direkt getestet: gleicher Zieldrucker
    wie `history_ref` -> `touch_entry()` (Eintragszahl bleibt bei 1, kein
    Duplikat), ANDERER Zieldrucker -> neuer Eintrag dort, Quelle
    unveraendert; `queue_ref` wird nach simuliertem Erfolg korrekt aus der
    Warteschlange entfernt. Zusaetzlich `python3 -m py_compile app.py`,
    `node --check` auf dem gesamten extrahierten `<script>`-Block, sowie
    ein Flask-Test-Client-Check, dass `GET /` alle neuen HTML-/JS-Marker
    enthaelt (Modals, Funktionen, Icon). Kein Test gegen echte Hardware
    noetig/moeglich, da FTPS-Upload und MQTT-Druckstart bereits durch die
    bestehenden, unveraendert wiederverwendeten Funktionen
    (`prepare_print_job()`/`send_ultimaker_print_now()`) abgedeckt sind.
- **"Druckraum leer" bei Bambu Lab: strengere Bereitschaftspruefung (seit
  v2.0.1).** Bis v1.2.0 durfte die Warteschlange fortgesetzt werden,
  sobald der Drucker NICHT in `PRINTER_BUSY_STATES` war - das schloss
  Uebergangszustaende wie `PREPARE`/`SLICING` (Drucker raeumt intern noch
  auf/bereitet sich vor, ist aber noch nicht wirklich fertig) faelschlich
  mit ein. Auf expliziten Nutzerwunsch verlangt Bambu Lab jetzt EXPLIZIT
  einen der `BAMBU_READY_FOR_NEXT_STATES` (`FINISH` oder `IDLE`) - neue
  Konstante direkt unter `PRINTER_BUSY_STATES`.
  - **`DashboardApp.is_ready_for_next_print(printer_id)`** (neue Methode,
    ersetzt NUR fuer `start_next_queued_print()` die bisherige
    `is_printer_busy()`-Pruefung - `is_printer_busy()` selbst bleibt
    unveraendert und wird weiterhin fuer die Auto-Warteschlangen-
    Entscheidung beim Upload/Reprint verwendet, siehe Kommentar an der
    Methode): bei Bambu Lab `gcode_state in BAMBU_READY_FOR_NEXT_STATES`,
    bei allen anderen Typen (aktuell nur Ultimaker relevant) unveraendert
    `not is_printer_busy()` - der Nutzer hat die Verschaerfung
    ausdruecklich nur fuer "bambulab" verlangt.
  - **`start_next_queued_print()`** ruft jetzt `is_ready_for_next_print()`
    statt `is_printer_busy()` auf und liefert bei Bambu Lab eine
    spezifischere Fehlermeldung ("...Status muss FINISH oder IDLE
    sein...").
  - **Frontend:** neuer Button `id="queueSendNextBtn"` + Hinweistext
    `id="queueSendHint"` im `queueModal`. Neue Funktion
    `updateQueueSendButtonState()` spiegelt dieselbe Logik client-seitig
    (JS-Konstante `PRINTER_BUSY_STATES_JS` als Spiegel von
    `PRINTER_BUSY_STATES` - bei Aenderung dort auch hier nachziehen) und
    deaktiviert den Knopf, solange der Drucker (bei Bambu: Status nicht
    `FINISH`/`IDLE`) nicht bereit ist ODER die Warteschlange leer ist -
    inkl. Hinweistext mit dem aktuellen Status. Wird sowohl beim
    Oeffnen/Aktualisieren des Warteschlangen-Modals als auch bei JEDEM
    regulaeren 2,5-Sekunden-Status-Poll (`refresh()`) neu ausgewertet,
    solange das Modal offen ist - der Knopf wird also automatisch aktiv,
    sobald der Druck fertig ist, ohne dass der Nutzer das Modal schliessen
    und neu oeffnen muss. Die serverseitige Pruefung in
    `start_next_queued_print()` bleibt in jedem Fall zusaetzlich bestehen
    (Client-Deaktivierung ist Komfort, keine alleinige Absicherung).
  - **`APP_VERSION` 1.2.0 -> 2.0.1** auf ausdruecklichen Wunsch des
    Nutzers (als Gesamtsumme mehrerer MK6-Aenderungen), nicht ueber die
    sonst uebliche Automatik (README Abschnitt 0a) hergeleitet - im Code
    per Kommentar direkt bei `APP_VERSION` dokumentiert.
  - **Getestet:** direkte Methodentests fuer `is_ready_for_next_print()`/
    `start_next_queued_print()` mit `gcode_state` manuell auf `RUNNING`,
    `PREPARE` (Uebergangszustand, bewusst NICHT in `PRINTER_BUSY_STATES`,
    aber trotzdem als "nicht bereit" bestaetigt), `FINISH` und `IDLE`
    gesetzt - jeweils erwartetes Verhalten (abgelehnt/abgelehnt/
    dispatcht/bereit) verifiziert; Ultimaker-Verhalten unveraendert
    bestaetigt (busy/idle weiterhin ausreichend). Zusaetzlich `python3 -m
    py_compile app.py`, `node --check` auf dem vollstaendigen extrahierten
    `<script>`-Block, sowie ein Flask-Test-Client-Check, dass `GET /` die
    neuen Marker (`queueSendNextBtn`, `queueSendHint`,
    `updateQueueSendButtonState`, `PRINTER_BUSY_STATES_JS`) enthaelt.

---

## 6. Wichtige Design-Entscheidungen / Lessons Learned (bitte beachten!)

1. **Keine Endpunkte raten.** Der erste Formlabs-Versuch hat mit
   geratenen HTTP-Pfaden gearbeitet – das hat in der Praxis nicht
   funktioniert ("zeigt keine Daten an"). Seitdem gilt: neue Integrationen
   nur auf Basis von tatsächlich recherchierten/dokumentierten APIs
   umsetzen (offizielle Doku, Community-Reverse-Engineering mit
   Quellenbeleg, oder zumindest mehrere unabhängige Quellen). Wenn keine
   verlässliche API bekannt ist (z. B. Creality-Modelle mit reinem
   "Creality OS" ohne Klipper), wird die Integration **bewusst
   weggelassen** statt geraten – siehe README, Abschnitt 3d.
2. **Defensive Parsing als Fallback**, wenn das genaue Antwortformat
   unsicher ist (z. B. `FormlabsLocalApiConnection._find_first()` sucht
   rekursiv nach plausiblen Feldnamen statt starre Keys vorauszusetzen).
   Wird bewusst eingesetzt, wenn eine API zwar real existiert, ihr exaktes
   JSON-Schema aber nicht mit Sicherheit bekannt ist.
3. **Bugfix-Beispiel Bambu Kammertemperatur:** Die `pushall`-MQTT-Anfrage
   brauchte laut Bambu-Protokoll zwingend `"version": 1` und
   `"push_target": 1` - ohne diese Felder hat die Firmware den Request
   komplett ignoriert. Immer bei "Wert kommt nie an"-Bugs zuerst die
   Rohantwort/das exakte Request-Format gegen die Originaldokumentation
   prüfen, bevor Umgehungslösungen gebaut werden.
4. **Jede Änderung wird getestet, bevor sie ausgeliefert wird:**
   - `python3 -m py_compile app.py` (Syntax) - **Achtung:** prueft nur
     gegen die lokal installierte Python-Version (hier 3.12), nicht
     gegen die vom GitHub-Actions-Build genutzte Version (3.11) - siehe
     Punkt 6 unten fuer die daraus resultierende Faustregel.
   - Ein kurzes Python-Testskript, das `app.dash.add_printer(...)` für
     jeden betroffenen Typ aufruft und `app.app.test_client()` für die
     relevanten Routen nutzt (siehe vorherige Chat-Historie für konkrete
     Beispiele).
   - Vor jedem Ausliefern `rm -f config.json`, damit keine Test-Drucker
     versehentlich in der ausgelieferten Beispiel-Config landen.
5. **"Ohne den bisherigen Aufbau zu ändern" ernst nehmen:** Neue
   Druckertypen/Features werden **additiv** eingebaut (neue Klassen, neue
   `elif`-Zweige, neue Konstanten) statt bestehende Funktionen
   umzuschreiben. Rückwärtskompatibilität von `config.json` wird über
   `setdefault()` in `load_config()` sichergestellt.
6. **`py_compile` beim Entwickeln reicht nicht - Ziel-Python-Version
   beachten.** `.github/workflows/build-exe.yml` baut explizit mit
   **Python 3.11** (bewusste, stabile Wahl). Lokales Testen/Entwickeln
   lief bislang mit Python 3.12, das mehr Syntax erlaubt als 3.11 (z. B.
   Backslashes im Ausdrucksteil eines f-strings, seit PEP 701/Python
   3.12). Ein `python3 -m py_compile app.py` unter 3.12 erkennt solche
   Faelle NICHT als Fehler, obwohl der GitHub-Actions-Build (Python
   3.11) dann mit `SyntaxError: f-string expression part cannot include
   a backslash` fehlschlaegt (siehe v1.4.8-Bugfix in Abschnitt 5).
   **Faustregel fuer neue f-strings:** keine Backslashes (`\n`, `\t`,
   escaped quotes etc.) direkt im `{...}`-Ausdrucksteil verwenden -
   den entsprechenden String-Teil immer vorher in eine eigene Variable
   auslagern und nur diese Variable im f-string referenzieren. Bei
   Unsicherheit: der Container hier hat keinen Zugriff auf einen
   Python-3.11-Interpreter (nur 3.12 vorinstalliert, `apt install
   python3.11` nicht in den erlaubten Paketquellen) - ein manueller
   Regex-Scan auf "Backslash innerhalb von geschweiften Klammern in
   einem f-string" ist ein brauchbarer Ersatz-Check, falls unsicher.

---

## 7. Bekannte Unsicherheiten / offene Punkte für die Weiterarbeit

- **H2-, P1-, P2- und X2-Serie als Druckerfamilie waehlbar seit v1.6.7/
  v1.6.8 - FTPS-Profil "x1" ist fuer alle vier eine unbestaetigte
  Annahme (fuer P1 etwas besser abgesichert), kein Test gegen echte
  Hardware fuer irgendeine davon moeglich.** Der Nutzer bat explizit
  darum, alle vier mangels eigener Erkenntnisse vorerst wie die
  X1-Serie zu behandeln (`BAMBU_FAMILY_TO_FTPS_PROFILE["h2"/"p1"/"p2"/
  "x2"] = "x1"`, siehe Abschnitt 5 "v1.6.7"/"v1.6.8"). Falls ein Nutzer
  mit einer dieser Serien einen FTPS-Fehler meldet: zuerst pruefen, ob
  der automatische Fallback (Profil "a1" im zweiten Versuch) erfolgreich
  ist - falls ja, genuegt eine einzeilige Aenderung der Zuordnungstabelle
  fuer die betroffene Familie. Falls WEDER "x1" NOCH "a1" funktionieren,
  waere ein komplett neues, drittes Profil noetig - dann dieselbe
  Diagnose-Methodik wie beim A1-Mini-Fall anwenden (Vergleich mit Bambu
  Studio, TLS-Version/Sitzungs-Wiederverwendung/Verbindungsabschluss
  systematisch durchtesten, siehe Chronologie zu v1.5.0-v1.6.0).
- **Ultimaker-Druckauftrag per Drag & Drop (v1.6.3-v1.6.5) - Ursache
  endgueltig geklaert durch direkte Einsicht in den echten Nachbau-
  Quellcode, Bestaetigung durch Nutzer noch ausstehend.** Erster
  Praxistest lief gegen einen Nachbau ("Ultimaker Connect Raspi MK1",
  ein separates Claude-Projekt aus einem anderen Chat), nicht gegen
  echte Ultimaker-Hardware. Kopplung funktionierte durchgehend, der
  Druckstart scheiterte zunaechst zweimal in Folge (v1.6.3, v1.6.4),
  da beide Fixes auf VERMUTUNGEN ueber das Nachbau-Verhalten beruhten
  (der zugehoerige Chat war trotz mehrerer `conversation_search`-
  Versuche nicht auffindbar). Erst nachdem der Nutzer `app.py`,
  `README.md` UND `ultimaker_api.py` des Nachbaus direkt als
  Projekt-Dateien hochlud, liess sich die tatsaechliche Ursache klar
  erkennen: **der Nachbau prueft beim Druckstart (`POST /api/v1/
  print_job`) ueberhaupt keine Authentifizierung** - er verlangt nur,
  dass ein Datei-Feld vorhanden ist. Das Kopplungs-Handshake (auth/
  request + auth/check) ist rein kosmetisch fuer Cura's Verbindungs-
  Dialog, das dabei erzeugte id/key-Paar wird nie ueberprueft. Fix
  (v1.6.5): `_digest_challenge_or_none()` liefert jetzt `None` statt
  eine Exception zu werfen, wenn die Probe-Anfrage keine 401-Digest-
  Antwort bekommt - `send_print()` sendet dann ohne Authorization-
  Header. Echte Ultimaker-Hardware (verlangt zwingend Digest-Auth)
  bleibt davon unberuehrt. Siehe Abschnitt 5 "v1.6.5" fuer
  vollstaendige Details. **Noch KEIN Test gegen echte Ultimaker-
  Original-Hardware; Bestaetigung fuer den Nachbau durch den Nutzer
  stand zum Zeitpunkt dieser Übergabe ebenfalls noch aus** - diesmal
  aber mit deutlich hoeherer Zuversicht, da der Fix gegen den
  tatsaechlichen, vom Nutzer bereitgestellten Server-Code verifiziert
  wurde, nicht nur gegen eine Vermutung.
- **Formlabs-Feldnamen** (`FL_PROGRESS_KEYS`, `FL_FILE_KEYS`,
  `FL_MATERIAL_KEYS`, `FL_STATE_KEYS` in `app.py`) sind nicht an einem
  echten Gerät verifiziert, nur aus Doku-Fragmenten plausibel abgeleitet.
  Falls ein Nutzer meldet, dass Formlabs-Karten leer bleiben (obwohl
  PreFormServer läuft), zuerst die rohe JSON-Antwort von
  `GET http://localhost:44388/devices/` bzw. `/devices/{id}/` einsehen
  lassen und die Konstanten entsprechend ergänzen.
- **Ultimaker-Feldnamen** (`/api/v1/print_job`: `name`, `progress`,
  `time_elapsed`, `time_total`) sind mit mittlerer Sicherheit aus
  Community-Quellen/Cloud-API-Doku abgeleitet, aber nicht an echter
  Hardware getestet. Gleiches Vorgehen wie bei Formlabs, falls Daten
  fehlen: rohe Antwort von `http://<IP>/api/v1/print_job` prüfen.
- **Kein UI-Editor für Extras (Sensoren/Schalter).** Aktuell nur über
  manuelles Bearbeiten von `config.json` möglich. Ein Formular dafür wäre
  ein sinnvoller nächster Ausbauschritt, wurde aber aus Aufwandsgründen
  bisher nicht umgesetzt.
- **Keine Authentifizierung am Dashboard selbst.** Es ist für den Betrieb
  im vertrauenswürdigen LAN gedacht, nicht für den Betrieb im offenen
  Internet.
- **Bambu-Kamera-Protokoll** ist reverse-engineert (Community-Wissen,
  nicht offiziell von Bambu Lab dokumentiert) und könnte durch ein
  Firmware-Update brechen.
- **Druckauftrag-Feature (Abschnitt 5) ist ebenfalls reverse-engineert**
  (FTPS-Upload + MQTT `project_file`, keine offizielle Bambu-API) und
  könnte durch ein Firmware-Update brechen — gleiche Kategorie wie das
  Kamera-Protokoll. Das gilt auch für die AMS-Zuordnung: die
  Umrechnungsregel "4 Fächer pro AMS-Einheit" (`_slot_to_flat_index()`)
  ist Community-Konvention, nicht offiziell dokumentiert.
- **AMS-Zuordnungsvorschlag matcht nur auf exakte Farbe (+ groben
  Typ-Abgleich).** Kein Abgleich auf `filament_id`/Hersteller-SKU, kein
  RFID-Abgleich wie bei manchen kommerziellen Tools. Bei zwei optisch
  identischen Farben in unterschiedlichen Fächern wird das erste
  unbenutzte Fach vorgeschlagen (Reihenfolge in `self.status["ams"]`) —
  der Nutzer sieht und bestätigt das aber im Dialog vor dem Drucken, es
  ist also (seit v1.2.0) kein automatischer Blindgriff mehr.
- **Kein Fortschritts-/Upload-Balken beim Bestätigen.** ~~Der Button
  zeigt nur "Wird gesendet ..." ohne Prozentfortschritt des
  FTPS-Uploads selbst.~~ **Seit v1.4.0 erledigt** (Fortschrittsbalken +
  Prozent + Byte-Anzeige, siehe Abschnitt 5).
- **FTPS-Upload: X1-Serie (X1C, X1E) VOM NUTZER BESTAETIGT FUNKTIONS-
  FAEHIG. A1 Mini: geloest in v1.6.0 (fuenfter Anlauf), Bestaetigung
  durch Nutzer ausstehend.** Vollstaendige Chronologie siehe Abschnitt 5
  "Bambu Lab: Druckauftrag...". Kurzfassung der Fehldiagnosen: v1.5.7
  (Sitzungs-Wiederverwendung allein), v1.5.8 (TLS-Version + Sitzungs-
  Wiederverwendung als "x1"/"a1"-Profile), v1.5.9 (Zeitlimit 25s→120s,
  Theorie: Drucker sei nur langsam) - alle scheiterten beim Nutzer-Test
  identisch mit "The read operation timed out" bei 100% uebertragenen
  Bytes. **Entscheidender neuer Datenpunkt:** der Nutzer verglich mit
  Bambu Studio - dieselbe Datei wird dort bereits 1-2 Sekunden nach
  Erreichen von 100% erfolgreich uebertragen, was die "Drucker ist
  langsam"-Theorie aus v1.5.9 endgueltig widerlegte. **Tatsaechliche
  Ursache (v1.6.0):** Pythons `ftplib.storbinary()` ruft nach der
  Uebertragung automatisch einen formalen TLS-Verbindungsabschluss
  (`unwrap()`) auf, auf den der A1 Mini offenbar nicht sauber reagiert -
  waehrend Bambu Studio (eigene Implementierung) das vermutlich gar
  nicht erst abwartet. Fix: `_storbinary_no_unwrap()` (bereits einmal
  in v1.5.0 fuer die X1-Serie implementiert und dort wieder verworfen,
  jetzt gezielt nur fuer das "a1"-Profil reaktiviert) - siehe Abschnitt
  5 fuer vollstaendige Details. Wichtig: dieselbe Technik ist fuer die
  X1-Serie SCHAEDLICH (426-Fehler, siehe v1.5.0-Historie), fuer den A1
  Mini aber die Loesung - ein weiterer Beleg fuer grundverschiedene
  FTPS-Server-Implementierungen zwischen beiden Druckerfamilien.
  **Fuer die Weiterarbeit, falls der Fehler nach v1.6.0 weiterhin
  auftritt** (das waere der SECHSTE Anlauf):
  1. Pruefen, ob der Fehlertext identisch bleibt oder sich aendert (z. B.
     zu einem `426`-artigen Fehler, wie er bei der X1-Serie ohne
     `unwrap()` auftrat) - das waere ein wichtiges neues Datum.
  2. Falls weiterhin exakt derselbe Timeout: ein Wireshark-Mitschnitt
     von Bambu Studio (erfolgreich) vs. unserem Dashboard (scheiternd)
     fuer denselben Druckauftrag waere der praeziseste naechste Schritt -
     zeigt exakt, an welcher Stelle im TLS-/FTP-Protokollablauf sich
     beide Implementierungen tatsaechlich unterscheiden, statt weiter zu
     vermuten.
  3. Alternativ: die Blockgroesse (aktuell fest 8192 Bytes) systematisch
     variieren, falls sich ein Zusammenhang zur Dateigroesse zeigt.
  **Workaround, falls weiterhin ungeloest:** Datei manuell per FileZilla
  oder Bambu Studio hochladen, Druck am Display starten (README
  Abschnitt 4a).
- **Mehrfarb-/Mehrmaterial-Druck (X1C) - VOLLSTAENDIG behoben (zwei
  zusammenhaengende Ursachen, v1.5.10 + v1.6.2), Bestaetigung durch
  Nutzer fuer den zweiten Fix noch ausstehend.** Zwei getrennte, nach-
  einander aufgetretene Probleme, beide ausschliesslich beim Start
  ueber das Dashboard (derselbe Druckauftrag lief bei manuellem Start
  am Display jeweils problemlos an): (1) v1.5.10: Drucker begann nicht
  mit dem Aufheizen des Druckbetts - Ursache war `flow_cali` fest auf
  `False` statt dem von der Referenzbibliothek `bambulabs_api`
  standardmaessig verwendeten `True`. Fix bestaetigt wirksam (der
  Nutzer berichtete danach ueber einen ANDEREN, neuen Fehler - das
  Aufheiz-Problem selbst trat nicht wieder auf). (2) v1.6.2: neuer
  Fehler "Die Zuordnungstabelle des AMS konnte nicht abgerufen werden"
  ("Failed to get AMS mapping table") - Ursache war ein echter,
  struktureller Indexierungsfehler: das an den Drucker gesendete
  `ams_mapping`-Array wurde kompakt in ANZEIGE-Reihenfolge gebaut statt
  an den ECHTEN Filament-Positionen aus der `.gcode.3mf`, was bei
  Projekten mit mehr definierten Filamenten als auf der gedruckten
  Platte tatsaechlich verwendet (Indexluecken) zu einer fuer den
  Drucker ungueltigen Zuordnungstabelle fuehrte. Fix betrifft Backend
  UND Frontend gemeinsam (siehe Abschnitt 5 fuer vollstaendige Details,
  inkl. isoliertem Node.js-Test der JS-Logik). Anders als bei den
  FTPS-Themen ist dies ein klar bewiesener struktureller Bug, kein
  Verhaltens-Experiment - entsprechend hohe Zuversicht in die Loesung.
  **Fuer die Weiterarbeit, falls "Failed to get AMS mapping table" nach
  v1.6.2 weiterhin auftritt:** ein MQTT-Sniffer-Vergleich (Bambu Studio
  vs. unser Dashboard fuer denselben Mehrfarb-Druckauftrag) waere der
  naechste, praeziseste Schritt, um zu pruefen, ob es noch eine weitere,
  bisher unentdeckte Indexierungs-Eigenheit gibt (z. B. falls die
  Filament-Nummerierung in bestimmten Faellen doch nicht 0-basiert waere).
- **Farb-Zuordnung im AMS verlangte byte-genaue Uebereinstimmung -
  behoben in v1.6.6, Bestaetigung durch Nutzer ausstehend.** Ein X1C
  zeigte erneut das "Aufheizen des Druckbetts"-Haengenbleiben, diesmal
  bei einem EINFARBIGEN Druck mit automatischer AMS-Zuordnung (Mehrfarb-
  Drucke funktionierten seit v1.5.10/v1.6.2 zuverlaessig). Nach mehreren
  Diagnose-Abzweigungen (flow_cali-Regression vermutet, dann verworfen;
  JS-Bug beim Lesen des Vorschlags vermutet, dann per Code-Review
  widerlegt) stellte sich heraus: der AMS-Dialog zeigte "Keine passende
  Farbe im AMS gefunden", OBWOHL das entsprechende Fach nachweislich
  die richtige Farbe (Blau) enthielt. Ursache: `_find_matching_tray()`
  verlangte eine BYTE-GENAUE Hex-Farb-Uebereinstimmung - der vom Slicer
  hinterlegte und der vom AMS/RFID gemeldete Farbwert fuer "dieselbe"
  Farbe muessen aber nicht byte-identisch sein. Erklaert auch eine
  fruehere Beobachtung des Nutzers zu Gruen/Hellgruen. Fix: neue
  `_color_distance()`-Funktion (euklidischer RGB-Abstand) mit bewusst
  konservativer Toleranz (`COLOR_MATCH_TOLERANCE = 30`) - faengt kleine
  Profilabweichungen ab, verwechselt aber NICHT tatsaechlich
  unterschiedliche Farben wie Gruen/Hellgruen (Distanz ~231, weit
  ausserhalb der Toleranz). Siehe Abschnitt 5 "v1.6.6" fuer
  vollstaendige Details, inkl. einer separaten, noch offenen
  Beobachtung (Drucker zeigt bei echtem "Extern/manuell"-Rueckfall
  keine Material-Abfrage, sondern haengt) - dafuer waere bei Bedarf ein
  MQTT-Sniffer-Vergleich mit Bambu Studio der naechste Schritt.
- **AMS-Zuordnung bei Verbundwerkstoffen (PLA-CF, PETG-CF, ASA-CF, PA-CF,
  ABS-GF usw.) - Fix in v1.5.5 ausgeliefert, war aber NICHT die Ursache
  des konkret gemeldeten Falls (siehe naechster Punkt fuer die
  tatsaechliche Ursache).** Urspruengliche Vermutung: die Typ-Pruefung
  in `_find_matching_tray()` nutzte einen reinen Teilstring-Vergleich,
  der "ASA" faelschlich als Teilmenge von "ASA-CF" akzeptierte. Der
  Fix (`_types_compatible()`, siehe Abschnitt 5) ist weiterhin sinnvoll
  und bleibt bestehen - der Nutzer bestaetigte aber, dass die AMS-
  Zuordnung in seinem konkreten Fall schon VOR diesem Fix korrekt war
  (ASA-CF wurde tatsaechlich vorgeschlagen und war im Drucker geladen).
- **Druck haengt beim Materialladen (kein Fehlerdisplay) - Ursache
  gefunden und behoben in v1.5.6, Bestaetigung durch Nutzer ausstehend.**
  Nach Ausschluss der AMS-Zuordnung als Ursache (siehe oben) fiel beim
  Vergleich mit dokumentierten Referenz-MQTT-Payloads auf: das
  `project_file`-Kommando fehlte mehrere Felder, allen voran `bed_type`
  - ohne dieses Feld ist unklar, welchen Druckbett-Typ die Firmware
  annimmt, was bei anspruchsvolleren Materialien (ASA-CF: hohe
  Bett-/Duesentemperatur) eher zu Problemen fuehrt als bei PLA. Fix:
  vollstaendiger Feldsatz ergaenzt (`bed_type: "auto"`, `subtask_name`,
  `project_id`/`profile_id`/`task_id`, siehe Abschnitt 5 fuer Details).
  **Fuer die Weiterarbeit, falls das Problem nach v1.5.6 weiterhin
  auftritt:** Ein MQTT-Sniffer (MQTT Explorer, mosquitto_sub) parallel
  zu einem erfolgreichen Bambu-Studio-Druck auf demselben Drucker
  mitlaufen lassen und den *tatsaechlich* gesendeten `project_file`-
  Befehl direkt (Byte-fuer-Byte-JSON-Diff) mit unserem vergleichen -
  das zeigt den fuer DIESE konkrete Firmware-Version tatsaechlich
  erwarteten Befehl, zuverlaessiger als weitere Community-Referenzen.
  Separat, unabhaengig von diesem Thema: Auf dem A1 Mini hat die
  Datei-Uebertragung (mit Python-`ftplib`, v1.4.5) funktioniert, der
  Druck selbst startete aber nicht - laut Nutzer wahrscheinlich, weil
  kein passendes Material ausgewaehlt/geladen war. Das ist vermutlich
  kein Bug, sondern normales Verhalten (siehe `send_print()`/
  `_request_print()`: ohne AMS-Daten fallen alle Filamente auf
  "Extern/manuell" zurueck, `use_ams` wird `False` - der Druck muesste
  dann eigentlich trotzdem starten, ggf. mit Nachfrage am Display
  welches Material eingelegt ist). Falls das beim naechsten Test
  weiterhin auftritt, lohnt sich ein genauerer Blick auf die genaue
  Fehlermeldung/das Verhalten am Drucker-Display.
- **Kein Live-Neuladen der AMS-Vorschau, falls sich der AMS-Inhalt
  während der Dialog offen ist ändert.** Die Vorschläge basieren auf dem
  Status zum Zeitpunkt des Drag & Drop (`preview_print()`); wechselt der
  Nutzer waehrenddessen z. B. eine Spule, muss die Datei erneut
  gezogen werden, um einen aktualisierten Vorschlag zu bekommen (die
  manuelle Korrektur im Dropdown funktioniert davon unabhängig trotzdem).
- **Farbwort-Zuordnung ist eine Näherung** (`NAMED_COLORS` in `app.py`,
  ca. 30 Einträge, nächster RGB-Abstand). Bei changierenden/gemischten
  Filamenten (z. B. "Silk Dual Color") kann das angezeigte Wort nur
  ungefähr passen — der exakte Hex-Wert bleibt per Tooltip abrufbar.
- **macOS-Build ist unsigniert/nicht notarisiert** (GitHub Actions,
  `.github/workflows/build-exe.yml`, Runner `macos-14` = natives Apple
  Silicon). Nutzer müssen die Gatekeeper-Warnung beim ersten Start
  einmalig bestätigen (siehe README, Abschnitt 0).

---

## 9. Versionierung & Commit-Konvention

**MK6 startet die Versionszaehlung bewusst neu bei v1.0.0.** Grund:
MK6 ist ein eigenstaendig weitergefuehrtes Projekt (neuer Chat/neue
Übergabe-Kette), technisch aber ein rein additiver Fortsatz von MK5
v1.6.8 - kein Rewrite, keine Breaking Changes gegenueber MK5. Die
detaillierte, chronologische Versionshistorie von MK5 (v1.0.0 bis
v1.6.8, insbesondere die lange FTPS-Debugging-Saga) bleibt in der
MK5-`UEBERGABE.md` erhalten und gilt technisch unveraendert fort (siehe
Abschnitt 6/7 dieser Datei fuer die daraus uebernommenen Lessons
Learned) - sie wird hier nicht dupliziert, nur fortgesetzt.

- **v1.0.0 (MK6, diese Übergabe):** Basis = MK5 v1.6.8, unveraendert.
  Neues Feature (kein Bugfix): **Druckauftrags-Verlauf je Drucker** -
  automatisch angelegter Ordner neben der exe/dem Skript
  (`print_history/<drucker-id>/`), befuellt bei jedem erfolgreich ueber
  das Dashboard gesendeten Druckauftrag (Bambu, Ultimaker), einsehbar/
  erneut startbar/loeschbar ueber ein neues Untermenue an jeder Drucker-
  Kachel. Siehe Abschnitt 5 (Unterabschnitt "Druckauftrags-Verlauf") fuer
  die vollstaendige technische Beschreibung und den Testumfang.
- **v1.1.0 (MK6):** Neues Feature (kein Bugfix, rein additiv):
  **waehlbares Kartenlayout (1/2/3-spaltig)** fuer die Drucker-Kacheln.
  CSS-Grid auf `#printerList` mit Modifier-Klassen `.cols-2`/`.cols-3`,
  Umschalt-Buttons im Header, Auswahl je Browser in `localStorage`
  gemerkt (keine `config.json`-Aenderung). Card-interne Zweispalten-
  Aufteilung faellt zusaetzlich per CSS Container Query auf einspaltig
  zurueck, wenn die einzelne Karte schmal wird (z. B. im 3-Spalten-
  Modus), unabhaengig von der Fensterbreite. Siehe Abschnitt 5
  (Unterabschnitt "Kartenlayout 1/2/3-spaltig") fuer die vollstaendige
  technische Beschreibung und den Testumfang.
- **v1.2.0 (MK6):** Neues Feature (kein Bugfix, rein additiv): **Warte-
  schlange je Drucker** fuer Bambu Lab/Ultimaker. Ein Druckauftrag wird
  nur noch sofort gesendet, wenn der Drucker gerade NICHT beschaeftigt
  ist (`PRINTER_BUSY_STATES`/`is_printer_busy()`) - sonst landet er in
  einer neuen, editierbaren Warteschlange (`PrintQueueStore`), die per
  "Druckraum leer"-Knopf (`start_next_queued_print()`) nach Abschluss des
  laufenden Drucks weiterverarbeitet wird. Reihenfolge aeltester zuerst
  (bewusst umgekehrt zum Verlauf). Zusaetzlich: manuelles Hinzufuegen/
  Umsortieren/Loeschen in der Warteschlange, Uebernahme von Verlaufs-
  eintraegen in eine Warteschlange, Zuweisen von Verlaufs-/Warteschlangen-
  Eintraegen an einen ANDEREN Drucker im Dashboard, alphabetische
  Sortierung im Verlauf umschaltbar, sowie ein Dedup-Mechanismus
  (`PrintHistoryStore.touch_entry()`/`DashboardApp.
  _record_history_after_send()`), der verhindert, dass ein an DENSELBEN
  Drucker erneut gesendeter Verlaufseintrag doppelt im Verlauf auftaucht.
  Siehe Abschnitt 5 (Unterabschnitt "Warteschlange je Drucker") fuer die
  vollstaendige technische Beschreibung und den Testumfang.
- **v2.0.1 (MK6):** Verhaltensverfeinerung (kein Bugfix, additiv): bei
  Bambu Lab darf die Warteschlange erst fortgesetzt werden ("Druckraum
  leer"-Knopf), wenn der Drucker EXPLIZIT den Status `FINISH` oder `IDLE`
  meldet (`BAMBU_READY_FOR_NEXT_STATES`/`DashboardApp.
  is_ready_for_next_print()`) - bisher reichte "nicht in
  `PRINTER_BUSY_STATES`", was Uebergangszustaende wie `PREPARE`/`SLICING`
  faelschlich zuliess. Der Knopf im Frontend ist jetzt bis dahin
  deaktiviert (`updateQueueSendButtonState()`, live aktualisiert ueber den
  bestehenden 2,5-Sekunden-Status-Poll) statt erst beim Klick einen
  Serverfehler zu melden. Ultimaker-Verhalten unveraendert. Versionssprung
  1.2.0 -> 2.0.1 auf ausdruecklichen Nutzerwunsch (Gesamtsumme mehrerer
  MK6-Aenderungen), nicht nach der sonst ueblichen Automatik hergeleitet.
  Siehe Abschnitt 5 (Unterabschnitt ""Druckraum leer" bei Bambu Lab:
  strengere Bereitschaftspruefung") fuer die vollstaendige technische
  Beschreibung und den Testumfang.
- **v2.1.0 (MK6):** Vier additive Verbesserungen, keine davon ein Bugfix:
  1. **Drag & Drop in die Warteschlange:** die Drop-Zone im Warteschlangen-
     Fenster (`#queueDropZone`) nimmt Dateien jetzt genau wie die Drucker-
     Kachel selbst per Drag & Drop entgegen (`dzDropQueue()`), zusaetzlich
     zum bestehenden Datei-Auswahl-Button. Beide Wege teilen sich jetzt die
     Upload-Logik ueber die neue gemeinsame Funktion `uploadFileToQueue()`
     (vorher nur in `addFileToQueue()` enthalten). Client-seitige
     Endungspruefung anhand des Druckertyps des offenen Modals (`.gcode.3mf`
     bei Bambu, `.gcode` bei Ultimaker), serverseitige Pruefung unveraendert.
  2. **Loesch-Schaltflaechen/-Symbole durchgehend rot:** `.del-icon` ist
     jetzt permanent (nicht erst bei Hover) in der Warnfarbe `--danger`
     eingefaerbt; die "Loeschen"-Knoepfe in Verlauf/Warteschlange nutzen
     dafuer eine neue, eigene CSS-Klasse `.btn-mini.btn-delete` - bewusst
     NICHT die bestehende `.btn-mini.off`, da diese auch fuer den
     unabhaengigen "Aus"-Knopf eines Sensoren/Schalter-Eintrags
     (`renderExtras()`) verwendet wird, der fachlich keine destruktive
     Aktion ist und daher nicht rot werden soll.
  3. **Temperaturanzeige auf max. 2 Nachkommastellen gerundet:** neue
     JS-Hilfsfunktion `formatTemp(v)` (Duesen-/Bett-/Kammertemperatur bei
     allen unterstuetzten Druckertypen), da einzelne Backends (v. a.
     Bambu-MQTT) Werte mit deutlich mehr Nachkommastellen liefern, als fuer
     die Anzeige sinnvoll ist. Rein darstellungsseitig, keine Aenderung an
     gespeicherten/uebertragenen Rohwerten.
  4. **Zuweisen nur innerhalb derselben Bambu-Druckerfamilie:** ein
     Verlaufs- oder Warteschlangen-Eintrag kann nur noch einem Drucker
     DESSELBEN Typs zugewiesen werden, bei Bambu Lab zusaetzlich nur
     einem Drucker derselben `bambu_family` (z. B. nur A1 untereinander,
     nur X1 untereinander) - ein fuer eine Familie vorbereiteter
     Druckauftrag (Slicing/AMS-Zuordnung) ist auf einer anderen nicht
     ohne Weiteres gueltig. Umgesetzt ueber eine neue gemeinsame
     Backend-Pruefung `DashboardApp._validate_assign_target()`, angewendet
     in `add_history_entry_to_queue()` und `move_queue_entry()`;
     `all_status()` liefert dafuer neu `bambu_family` je Bambu-Drucker
     mit, das Frontend (`openAssignModal()`) filtert die Zielauswahl
     bereits clientseitig entsprechend vor.
  Siehe Abschnitt 5 (Unterabschnitt "Warteschlange je Drucker") fuer die
  Einordnung dieser Erweiterungen in den Gesamtkontext des Feature.
- **v2.1.1 (MK6): Bugfix.** Nach einem fehlgeschlagenen Druck (Bambu-Status
  `FAILED`) liess sich der naechste Warteschlangen-Auftrag NICHT mehr
  ueber "Druckraum leer" starten - `BAMBU_READY_FOR_NEXT_STATES` enthielt
  bisher nur `FINISH`/`IDLE` (siehe v2.0.1-Eintrag oben), `FAILED` fehlte.
  Der Drucker verharrt nach einem Fehlschlag dauerhaft in diesem Status
  (anders als die dort beschriebenen, tatsaechlich VORUEBERGEHENDEN
  Uebergangszustaende wie `PREPARE`/`SLICING`), die Warteschlange war also
  bis zu einem manuell ausserhalb der Warteschlange gestarteten Druck
  komplett blockiert. Fix: `FAILED` zu `BAMBU_READY_FOR_NEXT_STATES`
  hinzugefuegt (Backend, `DashboardApp.is_ready_for_next_print()`) UND zur
  identisch dupliziert gefuehrten Zustandsliste im Frontend
  (`updateQueueSendButtonState()`, vorher hart codiert `['FINISH','IDLE']`)
  - beide Stellen muessen synchron gehalten werden, da das Frontend den
  Knopf-Zustand rein optisch vorab spiegelt, die tatsaechliche Pruefung
  aber weiterhin serverseitig erfolgt. Fehlermeldungstext bei blockiertem
  Klick ebenfalls angepasst ("... FINISH, IDLE oder FAILED sein ...").
  Getestet: `is_ready_for_next_print()`/`is_printer_busy()` fuer alle
  relevanten Zustaende (`FINISH`, `IDLE`, `FAILED`, `RUNNING`, `PREPARE`,
  `PAUSE`) einzeln durchgespielt - `FAILED` liefert jetzt `ready=True`,
  `PREPARE` weiterhin `ready=False` (kein versehentliches Aufweichen der
  v2.0.1-Uebergangszustands-Sperre); `start_next_queued_print()` bei
  Status `FAILED` durchlaeuft die Bereitschaftspruefung jetzt bis zum
  eigentlichen Druckversand, statt vorher mit der Blockiermeldung
  abzubrechen; identische JS-Logik der Frontend-Kopie isoliert mit
  Node.js nachgebildet und bestaetigt.

- **v2.2.0 (MK6):** Drei additive Features plus eine Diagnose-Erweiterung
  fuer ein noch ungeklaertes Problem:
  1. **Temperatur-Verlaufsdiagramme (Sparklines):** neue gemeinsame
     Frontend-Funktion `tempChip(printerId, field, label, value)` ersetzt
     die bisher in jeder Karten-Renderfunktion (Bambu/OctoPrint/Creality/
     Ultimaker) duplizierten `<div class="temp-chip">`-Templates. Erfasst
     bei jedem Aufruf den aktuellen Wert in `tempHistory` (reines
     Browser-Gedaechtnis, `TEMP_HISTORY_MAX_POINTS = 40` bei 2,5s-Poll-
     Takt entspricht ca. 100 Sekunden) und rendert zusaetzlich eine kleine
     Inline-SVG-Sparkline (`sparklineSvg()`, min/max-skaliert, keine
     externe Chart-Bibliothek noetig - Projekt bleibt eine einzelne
     Datei/PyInstaller-onefile-tauglich). Keine serverseitige Persistenz,
     geht beim Neuladen der Seite bewusst verloren.
  2. **Keine Kammertemperatur-Anzeige bei der A1-Familie:** die Bambu-
     Karte blendet den Kammer-Chip jetzt komplett aus, wenn
     `p.bambu_family === 'a1'` (A1-Serie hat keinen Kammersensor) - vorher
     wurde unabhaengig von der Familie immer ein Chip gerendert, der bei
     fehlendem Sensor dauerhaft `-°C` zeigte.
  3. **Druckbild neben dem Fortschrittsbalken:** `DashboardApp.
     all_status()` liefert je Drucker zusaetzlich `current_thumb_job_id`/
     `current_thumb_has_image`, ermittelt aus dem NEUESTEN Verlaufseintrag
     dieses Druckers (`PrintHistoryStore.list_entries()[0]`, kein neuer
     Speicherort/keine neue Drucker-Anfrage noetig). Frontend-Funktion
     `progressThumb(p)` rendert daraus ein `<img>` (ueber die bereits
     bestehende Verlaufs-Thumbnail-Route), eingefuegt in JEDEN
     `progress-row`-Block (Bambu/OctoPrint/Creality/Ultimaker/Formlabs) -
     bei Druckertypen ohne Dashboard-Versand (OctoPrint/Creality/
     Formlabs) bleibt der Verlauf leer, das Bild erscheint dort also gar
     nicht erst (kein Sonderfall im Markup noetig).
  4. **Diagnose-Erweiterung fuer "X1-Kammertemperatur zeigt weiterhin
     -°C" (Nutzer-gemeldet, NICHT abschliessend geloest):**
     `_apply_print_report()` akzeptiert jetzt defensiv zusaetzlich zum
     bekannten (getippten) Feldnamen `chamber_temper` auch den Feldnamen
     OHNE Tippfehler (`chamber_temp`), falls dieser stattdessen im Report
     vorkommt - rein additiver Fallback, kein bestehendes Verhalten
     geaendert. Liefert WEDER das eine NOCH das andere Feld einen Wert,
     obwohl die konfigurierte Druckerfamilie (alles ausser "a1") einen
     Kammersensor haben sollte, wird das EINMALIG pro Verbindung auf der
     Server-Konsole geloggt, inklusive der tatsaechlich im Report
     vorhandenen Schluessel (`sorted(p.keys())`) - bewusst KEINE weitere
     Vermutung ueber den echten Feldnamen ohne reale Rohdaten (siehe
     Lessons Learned Punkt 1 "keine Endpunkte/Felder raten"). Der Nutzer
     wurde gebeten, eine echte `.gcode.3mf`/den Konsolen-Log-Ausschnitt
     bereitzustellen, sobald das Problem weiter eingegrenzt ist.
  Getestet: `_apply_print_report()` fuer drei Faelle durchgespielt (kein
  Kammerfeld bei X1 -> Log-Ausgabe + `chamber_temp=None`; kein Kammerfeld
  bei A1 -> KEIN Log, da A1 laut Konfiguration ohnehin keinen Sensor haben
  sollte; Fallback-Feldname `chamber_temp` vorhanden -> uebernommen);
  `all_status()` end-to-end mit einer echten (synthetisch gebauten)
  `.gcode.3mf`-Datei inkl. eingebettetem Vorschaubild durch
  `PrintHistoryStore.add_entry()` geschickt und bestaetigt, dass
  `current_thumb_job_id`/`current_thumb_has_image` korrekt gesetzt werden
  UND die bestehende Thumbnail-Route (`GET /api/printers/<id>/history/
  <job>/thumbnail`) darueber ein gueltiges PNG liefert; `tempChip()`/
  `sparklineSvg()`/`progressThumb()` isoliert mit Node.js getestet
  (Verlaufs-Array-Aufbau, Sparkline-Punktberechnung, leeres Ergebnis bei
  < 2 Punkten bzw. fehlendem Vorschaubild). Zusaetzlich `python3 -m
  py_compile app.py`, `node --check` auf dem vollstaendigen extrahierten
  `<script>`-Block, sowie ein Flask-Test-Client-Check, dass `GET /` alle
  neuen Marker (`tempChip(`, `progressThumb(`, `sparklineSvg(`,
  `bambu_family === 'a1'`, `current_thumb_has_image`) enthaelt.

- **v2.2.1 (MK6):** Zwei Ergaenzungen zu den v2.2.0-Sparklines:
  1. **Sparklines jetzt rot:** `.temp-spark` (SVG-`<polyline stroke=
     "currentColor">`) von `color:var(--text-dim)` auf `color:
     var(--danger)` umgestellt, auf ausdruecklichen Nutzerwunsch. Gilt
     fuer ALLE Sparklines (Temperatur UND die neue Luftfeuchtigkeit
     unten), da beide dieselbe CSS-Klasse verwenden.
  2. **AMS-Luftfeuchtigkeit inkl. Verlaufsdiagramm:** `PrinterConnection.
     _apply_print_report()` liest zusaetzlich zu den Fach-Daten je
     AMS-EINHEIT (nicht je Fach) das Feld `"humidity"` aus dem Bambu-
     MQTT-`ams`-Objekt - ein community-dokumentierter Indexwert 1
     (trocken) bis 5 (feucht), KEIN Prozentwert (u. a. von der Home-
     Assistant-Bambu-Lab-Integration in gleicher Bedeutung genutzt).
     Defensiv geparst (`int(unit["humidity"])` in `try/except`) - fehlt
     das Feld oder ist es nicht numerisch, wird die Einheit einfach ohne
     Feuchte-Angabe gefuehrt statt zu raten. Neues Statusfeld
     `ams_units` (Liste `{id, humidity}` je Einheit, Default `[]` im
     initialen `PrinterConnection.status`). Frontend: neue Funktion
     `humidityChip()` nutzt bewusst dieselbe `tempHistory`/
     `sparklineSvg()`-Infrastruktur wie `tempChip()` (generischer
     Werteverlauf, nicht auf Temperaturen beschraenkt) - `renderAms()`
     bekam dafuer zwei neue Parameter (`printerId`, `amsUnits`), Aufrufer
     entsprechend angepasst (`renderAms(p.id, p.ams, p.ams_units)`).
     Nur Einheiten mit tatsaechlich vorhandenem (nicht-`null`) Wert
     werden angezeigt.
  Getestet: `_apply_print_report()` mit zwei AMS-Einheiten durchgespielt
  (gueltiger String-Wert `"3"` -> `int` 3 uebernommen; ungueltiger Wert
  `"not-a-number"` -> `None`, kein Absturz); `all_status()` gibt
  `ams_units` korrekt weiter; `renderAms()` isoliert mit Node.js
  getestet (zeigt nur die Einheit mit gueltigem Wert, filtert `null`
  korrekt heraus; leere AMS-Liste weiterhin `"Kein AMS erkannt"`).
  Zusaetzlich `python3 -m py_compile app.py`, `node --check` auf dem
  vollstaendigen extrahierten `<script>`-Block, sowie ein
  Flask-Test-Client-Check, dass `GET /` die neuen Marker
  (`humidityChip(`, `ams_units`, `color:var(--danger)`,
  `renderAms(p.id, p.ams, p.ams_units)`) enthaelt.

- **v2.2.2 (MK6):** Zwei Ergaenzungen zur v2.2.1-Luftfeuchtigkeit:
  1. **Sparkline der AMS-Luftfeuchtigkeit jetzt blau:** `sparklineSvg()`
     bekam einen zweiten, optionalen Parameter `cssClass` (Default
     `'temp-spark'`, weiterhin rot fuer Temperaturen) - `humidityChip()`
     uebergibt jetzt explizit die neue Klasse `'humidity-spark'`
     (`color:var(--info)`, neue blaue CSS-Variable). Rein additive
     Signatur-Erweiterung, `tempChip()` (ruft `sparklineSvg()` weiterhin
     ohne zweites Argument auf) unveraendert.
  2. **1-5-Massstab neben dem Feuchte-Rohwert:** neue Funktion
     `humidityScale(value)` rendert fuenf kleine Punkte, gefuellt bis
     einschliesslich der aktuellen Stufe (Tooltip nennt zusaetzlich die
     Bedeutung in Worten: "1 = trocken, 5 = feucht") - platziert
     zwischen dem Zahlenwert und der Sparkline in `humidityChip()`, damit
     die reine Zahl (1-5) ohne Nachschlagen im README eingeordnet werden
     kann.
  Getestet: `sparklineSvg()` mit und ohne `cssClass`-Argument isoliert
  mit Node.js getestet (liefert die jeweils erwartete CSS-Klasse);
  `humidityScale()` fuer alle Stufen 1-5 sowie `undefined`/`null`
  durchgespielt (korrekte Anzahl gefuellter Punkte, leerer String bei
  fehlendem Wert); `humidityChip()` end-to-end bestaetigt Zahlenwert +
  Massstab + blaue Sparkline in korrekter Reihenfolge. Zusaetzlich
  `python3 -m py_compile app.py`, `node --check` auf dem vollstaendigen
  extrahierten `<script>`-Block, sowie ein Flask-Test-Client-Check, dass
  `GET /` die neuen Marker (`humidityScale(`, `humidity-spark`,
  `--info:`, `.humidity-dot`) enthaelt.

- **v2.2.3 (MK6):** Nutzer-Feedback zur v2.2.2-Luftfeuchtigkeits-Anzeige:
  der reine Zahlenwert ("4") war ohne Hover auf den Massstab nicht als
  "eher schlecht" erkennbar. Fix (rein additiv, kein bestehendes
  Verhalten geaendert):
  - Neue Konstante `HUMIDITY_LEVELS` (1-5 -> `{label, severity}`,
    `severity` ∈ `good`/`mid`/`bad`) ordnet jeder Stufe ein Wort
    ("trocken", "leicht feucht", "mittel", "feucht", "sehr feucht") UND
    eine Ampelfarbe zu.
  - Neue Funktion `humidityLabel(value)` rendert das Wort-Label direkt
    neben dem Zahlenwert (in `humidityChip()` zwischen `<b>Wert</b>` und
    dem Massstab eingefuegt).
  - `humidityScale()` faerbt die gefuellten Punkte jetzt in derselben
    Ampelfarbe statt einheitlich blau (CSS `.humidity-dot.filled.good/
    .mid/.bad`) - die Sparkline-Linie selbst (`.humidity-spark`) bleibt
    bewusst blau, wie in v2.2.2 explizit gewuenscht; nur der Massstab
    bekommt die zusaetzliche Ampelfarbe.
  Getestet: `humidityLabel()`/`humidityScale()` fuer alle Stufen 1-5
  sowie `undefined` isoliert mit Node.js durchgespielt (korrektes
  Label/korrekte Severity-Klasse je Stufe, leerer String bei fehlendem
  Wert); `humidityChip()` end-to-end bestaetigt Reihenfolge Zahl -> Wort-
  Label -> Massstab -> blaue Sparkline. Zusaetzlich `python3 -m
  py_compile app.py`, `node --check` auf dem vollstaendigen extrahierten
  `<script>`-Block, sowie ein Flask-Test-Client-Check, dass `GET /` die
  neuen Marker (`humidityLabel(`, `HUMIDITY_LEVELS`, `.humidity-label`)
  enthaelt.

- **v2.2.4 (MK6):** UI-Bugfix/Verbesserung fuer Verlaufs- und
  Warteschlangen-Fenster: bei vielen Eintraegen scrollte bisher das
  GESAMTE Modal (`.modal{overflow-y:auto}` galt fuer Kopf, Werkzeuge/
  Drop-Zone, Liste UND die Aktions-Knoepfe am Ende gemeinsam) - "Schliessen"
  bzw. "Druckraum leer - naechsten senden" waren am Fuss einer langen
  Liste erst nach vollstaendigem Durchscrollen erreichbar (Nutzer-
  gemeldet: "sonst werden lange Druckverlaeufe unpraktisch").
  - HTML: `.modal-actions` (jetzt mit zusaetzlicher Klasse
    `modal-actions-top`) steht in beiden Modals jetzt VOR der Liste,
    nicht mehr danach.
  - CSS: `.history-modal` (gemeinsame Basisklasse von `historyModal`/
    `queueModal`) bekam `display:flex; flex-direction:column;
    overflow:hidden` - Kopf/Werkzeuge/Aktionen/Drop-Zone/Hinweistext sind
    `flex-shrink:0` (bleiben also in ihrer natuerlichen Groesse fix),
    NUR die neue Klasse `.history-modal-scroll` (auf `#historyModalBody`/
    `#queueModalBody`) bekommt `overflow-y:auto; min-height:0` - dadurch
    scrollt jetzt AUSSCHLIESSLICH die Liste selbst, waehrend Kopf- und
    Aktionsbereich permanent sichtbar bleiben (kein reines Verschieben
    der Knoepfe wie bei einer einfachen HTML-Reihenfolgeaenderung ohne
    CSS-Anpassung - das haette bei langen Listen weiterhin zum
    Wegscrollen der Knoepfe gefuehrt).
  - `.history-modal-tools` verlor dabei ihren negativen oberen Rand
    (`margin:-8px...` -> `margin:0...`), der nur zum direkten Anschluss
    an die (jetzt weiter oben stehende) Ueberschrift gedacht war und nach
    der Umsortierung zu Ueberlappung mit dem neuen Aktionsbereich gefuehrt
    haette.
  - Nur `.history-modal` betroffen (Basis fuer Verlaufs-/Warteschlangen-
    Fenster) - die generische `.modal`-Klasse (addModal/amsModal/
    assignModal) bleibt unveraendert, da deren Inhalte typischerweise
    nicht lang genug werden, um dasselbe Problem zu haben.
  Getestet: Flask-Test-Client bestaetigt per String-Positionsvergleich im
  gerenderten HTML, dass `modal-actions-top` in BEIDEN Modal-Bloecken vor
  `id="historyModalBody"` bzw. `id="queueModalBody"` steht. Zusaetzlich
  `python3 -m py_compile app.py` und `node --check` auf dem vollstaendigen
  extrahierten `<script>`-Block (HTML-Restrukturierung aendert nichts an
  JS-Funktionen/IDs, alle bestehenden `getElementById()`-Aufrufe bleiben
  gueltig).

- **v2.2.5 (MK6):** Auf ausdruecklichen Nutzerwunsch: Feuchteanzeige bei
  der A1-Familie generell unterdrueckt, wenn ein AMS Lite verbunden ist.
  Hintergrund: die A1-Serie wird mit dem "AMS Lite" betrieben, das -
  anders als das vollwertige AMS der X1-Serie - KEINEN echten
  Feuchtesensor besitzt. Der bisherige Filter in `renderAms()` (nur
  Einheiten mit tatsaechlich vorhandenem `humidity`-Feld anzeigen, siehe
  v2.2.1) reicht dafuer NICHT zwingend aus, falls manche Firmware-Staende
  des AMS Lite dort einen bedeutungslosen Platzhalterwert (z. B. `0`)
  statt gar kein Feld liefern - das waere sonst faelschlich als echte
  "trocken"-Messung anzeigt worden. Fix: `renderAms()` bekam einen
  vierten Parameter `bambuFamily` - ist er `'a1'`, wird die komplette
  Feuchteermittlung uebersprungen (`units = []`), UNABHAENGIG vom
  Rohwert. Aufrufer angepasst: `renderAms(p.id, p.ams, p.ams_units,
  p.bambu_family)`. Analog zur bereits bestehenden Kammertemperatur-
  Ausblendung fuer A1 (v2.2.0).
  Getestet: `renderAms()` isoliert mit Node.js fuer zwei Faelle
  durchgespielt - identische AMS-Einheit mit Platzhalterwert
  `humidity:0`, einmal mit `bambuFamily:'a1'` (keine Feuchteanzeige im
  Ergebnis-HTML) und einmal mit `bambuFamily:'x1'` (Feuchteanzeige wie
  gewohnt vorhanden) - bestaetigt den Unterschied. Zusaetzlich `python3
  -m py_compile app.py`, `node --check` auf dem vollstaendigen
  extrahierten `<script>`-Block, sowie ein Flask-Test-Client-Check, dass
  `GET /` die neuen Marker (`renderAms(p.id, p.ams, p.ams_units,
  p.bambu_family)`, `isA1`, `bambuFamily`) enthaelt.

- **v2.2.6 (MK6):** Nutzer-gemeldet: Upload auf H2S scheitert in allen 3
  Versuchen mit `553 Could not create file` (bei 0 Bytes). Analyse: 553
  ist eine inhaltliche Ablehnung des STOR-Kommandos durch den FTP-Server
  des Druckers - TLS-Handshake und Login haben also funktioniert, das ist
  KEIN Netzwerk-/PASV-/TLS-Profil-Problem (die bisherige Fehlermeldung
  verwies faelschlich auf PASV/Firewall). Recherche: bei H2-Serie (und
  P2S) erreicht FTPS ausschliesslich den USB-Stick, nicht den internen
  eMMC-Speicher (synman/bambu-printer-manager Issue #64: "FTPS reaches
  the USB stick and nothing else"; Bambu Studio nutzt fuer den internen
  Speicher einen separaten, undokumentierten Tunnel-Mechanismus mit
  `storage:"emmc"`). Bambu-Wiki "Failed to send print files" nennt
  fehlendes/volles/zu langsames Speichermedium generell als Ursache.
  Fix in `_ftps_upload()`: enthaelt die Fehlermeldung eines Versuchs
  "553", wird SOFORT abgebrochen (keine weiteren, sinnlosen Versuche mit
  anderem TLS-Profil) und eine spezifische Klartext-Meldung ausgegeben
  (USB-Stick bei H2/P2S, microSD bei X1/P1/A1). Alle anderen Fehler
  laufen unveraendert durch die 3 Versuche. Bewusst NICHT umgesetzt:
  Upload in den internen Speicher (undokumentierter Tunnel, siehe
  Lessons Learned Punkt 1). Offen/unverifiziert: ob der MQTT-Druckbefehl
  (`"url": "file:///sdcard/<datei>"`) bei der H2-Serie mit USB-Stick
  unveraendert funktioniert - falls der Upload nach Einstecken des Sticks
  klappt, der Druck aber nicht startet, ist das der naechste Pruefpunkt.
  Getestet: `_ftps_upload()` mit gemocktem `_ftps_upload_once()` - bei
  553 genau 1 Versuch + neue Meldung; bei anderem Fehler ("timed out")
  weiterhin 3 Versuche (x1/a1/x1) + bisherige Meldung. `py_compile`.
- **v2.2.7 (MK6):** Zwei Nutzer-Rueckmeldungen zu einem H2S nach dem
  Einstecken eines USB-Sticks (siehe v2.2.6, dort als offene Frage
  markiert): (1) Der Druckstart scheitert jetzt mit dem
  Druckerfehler "Nicht unterstuetzter Pfad oder Name der Druckdatei".
  (2) Die AMS-Feuchte zeigt "1" an, obwohl der Drucker selbst 44%
  ausweist.
  - **Zu (2), geloest:** Recherche (greghesp/ha-bambulab Issue #1235,
    maziggy/bambuddy Issue #3140) ergab: das neuere AMS 2 Pro (H2-Serie)
    liefert im MQTT-Report ZUSAETZLICH zur bisherigen 1-5-Stufe
    (`humidity`) das Feld `humidity_raw` - den tatsaechlichen
    Prozentwert. Aeltere AMS-Einheiten (vier Slots, AMS Lite) liefern
    dieses Feld nicht. Fix: `_apply_print_report()` parst `humidity_raw`
    jetzt zusaetzlich und defensiv (analog zu `humidity`, siehe
    Kommentar dort) in `ams_units`. Frontend (`humidityChip()`): ist ein
    Prozentwert vorhanden, wird er als Hauptanzeige verwendet (z. B.
    "44%") und auch im Verlaufsdiagramm aufgezeichnet; Wort-Label und
    Ampel-Punkte (`humidityLabel()`/`humidityScale()`) bleiben bewusst an
    der vom Hersteller gelieferten Stufe (`humidity`) ausgerichtet, da
    nur diese die vorgesehene gut/mittel/schlecht-Einordnung traegt - ein
    aus dem Prozentwert selbst abgeleiteter Schwellwert waere geraten
    und nicht dokumentiert. `renderAms()`: eine AMS-Einheit wird jetzt
    auch angezeigt, wenn NUR `humidity_raw` vorhanden ist (nicht mehr
    zwingend `humidity`). Getestet: Node-Test mit dem exakten
    Nutzer-Fall (`humidity=1, humidity_raw=44`) -> zeigt "44%" +
    Label/Punkte fuer Stufe 1; Legacy-Fall (nur `humidity=4`, kein
    `humidity_raw`) -> unveraendertes Verhalten wie vor v2.2.7; A1-Familie
    weiterhin komplett unterdrueckt (siehe v2.2.5), auch wenn
    `humidity_raw` vorhanden waere. Backend-Test mit
    `PrinterConnection._apply_print_report()`: korrektes Parsing fuer
    AMS-2-Pro-Fall, Legacy-Fall und defensiv fuer nicht-numerisches
    `humidity_raw`. `py_compile`, `node --check`.
  - **Zu (1), bewusst NICHT geraten geloest:** Recherche (u. a.
    [BambuStudio Issue #8091](https://github.com/bambulab/BambuStudio/issues/8091)
    "Unable to send file to Local Storage on H2S with properly formatted
    USB drive", ha-bambulab Issues #1512/#1520/#1521, Forum-Thread
    "Inconsistent MQTT paths compared with FTP access") zeigt: das exakte
    Pfad-/URL-Format, das die H2-Serie/P2S bei USB-Speicher (statt
    internem Speicher) fuer den MQTT-Druckstart-Befehl (`project_file`)
    erwartet, ist selbst in den aktivsten Community-Projekten noch offen
    - Issue #8091 zeigt, dass selbst Bambu Studio dieses Szenario (Stand
    dieser Recherche) nicht zuverlaessig beherrscht. `_request_print()`
    sendet unveraendert `"url": "file:///sdcard/{remote_name}"` (siehe
    OpenBambuAPI/mqtt.md: dieser Pfad wird dort explizit als generischer
    "root path" dokumentiert, unabhaengig vom physischen Speichermedium -
    fuer X1/P1/A1 mit microSD ist er nachweislich seit MK5 im produktiven
    Einsatz). Ein spekulatives Aendern dieses Pfads speziell fuer H2/P2S
    ohne dokumentierte Grundlage wuerde gegen die Projekt-Konvention
    verstossen, keine undokumentierten Protokolldetails zu erfinden -
    zumal ein falscher Pfad das bestehende, funktionierende Verhalten bei
    X1/P1/A1 gefaehrden koennte, wenn er printer-family-abhaengig
    umgestellt wuerde, ohne dass fuer H2/P2S ueberhaupt ein bestaetigt
    richtiger Ersatzwert bekannt ist. Stattdessen: `_request_print()`
    protokolliert jetzt bei jedem Druckstart die exakt gesendete
    `url`/`param`/`subtask_name` in der Konsole (`[MK6] Druckstart
    angefordert: ...`), damit bei einem erneuten Fehlschlag echte
    Beweisdaten statt Vermutungen vorliegen. In README Abschnitt 4 als
    bekannte offene Einschraenkung dokumentiert, inkl. Interims-Workaround
    (Druckstart direkt am Drucker ueber "Vom USB-Stick drucken", da dort
    nicht der MQTT-Weg verwendet wird). Getestet:
    `_request_print()` mit gemocktem MQTT-Client - Log-Zeile erscheint
    mit korrekten Werten, `publish()` wird wie zuvor aufgerufen, keine
    Verhaltensaenderung ausser der zusaetzlichen Log-Zeile.
- **v2.2.8 (MK6):** Nutzer-gemeldet, beim Versuch die v2.2.7-
  Diagnosezeile fuer das offene H2S-Druckstart-Problem einzusehen: die
  `[MK6] Druckstart angefordert: ...`-Zeile taucht im OpenWrt-Systemlog
  (`logread -f | grep -i mk6`) auf einem per `procd`-Autostart-Skript
  (siehe MK5-Chat "Dashboard auf GL.inet Brume 2 installieren") laufenden
  Router gar nicht auf, obwohl Flasks eigene Zugriffs-Logzeilen (`GET
  /api/status` usw.) zuverlaessig ankommen. Root Cause (kein
  Community-Protokoll, sondern dokumentiertes CPython-Verhalten): schreibt
  ein Python-Programm auf eine Standardausgabe, die kein Terminal ist
  (z. B. weil `procd` sie in eine Pipe/den Log-Daemon umleitet), puffert
  `sys.stdout` per Default BLOCKWEISE statt zeilenweise
  (`sys.stdout.line_buffering` ist in diesem Fall `False`) - `print()`-
  Aufrufe koennen dadurch beliebig lange im Puffer haengen bleiben, bevor
  sie tatsaechlich geschrieben werden. Flasks Zugriffs-Log laeuft ueber
  das `logging`-Modul auf `sys.stderr` und war davon nicht betroffen,
  daher der Unterschied. Fix: direkt nach den Imports werden
  `sys.stdout`/`sys.stderr` jetzt explizit per
  `reconfigure(line_buffering=True)` (Python 3.7+) auf zeilenweise
  Pufferung umgestellt, mit `try/except (AttributeError, ValueError)` als
  Fallback fuer Umgebungen ohne `TextIOWrapper`-stdout. Betrifft ALLE
  bestehenden und kuenftigen `print()`-Diagnosezeilen im Programm, nicht
  nur die aus v2.2.7 - reine Verhaltensaenderung bei WANN geschrieben
  wird, nicht WAS. Getestet: (a) `sys.stdout.line_buffering` in einem
  frischen Python-Prozess mit `stdout` als Pipe (kein Terminal) ist ohne
  den Fix nachweislich `False`; (b) Subprozess-Test, der `app.py`
  importiert (loest `reconfigure()` aus) und danach in eine Pipe
  schreibt: Testzeile kommt in <1s beim lesenden Ende an (vorher
  potenziell erst beim Prozessende/Pufferueberlauf). `py_compile`.
- **v2.2.9 (MK6):** Mit dem Buffering-Fix aus v2.2.8 konnte der Nutzer
  die v2.2.7-Diagnosezeile endlich einsehen:
  `url='file:///sdcard/test_druckbereit20.gcode.3mf' param='Metadata/
  plate_1.gcode' subtask_name='test_druckbereit20'` fuer einen H2S. Damit
  ist bestaetigt, dass der Dashboard-Code weiterhin unveraendert den seit
  MK5 produktiv genutzten Pfad sendet - die naechste offene Frage ist,
  WOHIN der vorangehende FTPS-Upload (`STOR test_druckbereit20....`)
  auf einem H2S tatsaechlich schreibt, da `file:///sdcard/<name>` nur
  dann stimmen kann, wenn die Datei auch dort landet. Weitere Recherche
  (greghesp/ha-bambulab Issue #2148, "H2C: print_weight never updates")
  ergab einen konkreten Hinweis: bei der H2-Serie ist externer Speicher
  (SD/USB) per FTPS zwar erreichbar, dort wird aber offenbar ein
  `/cache/`-Unterordner verwendet (unabhaengig vom hier zusaetzlich
  bestehenden, unabhaengigen eMMC-Cache-Mechanismus fuer
  MakerWorld-Downloads, der NICHT gemeint ist) - ob unser eigener
  `STOR <name>`-Upload (ohne Pfadangabe, landet im FTP-Login-
  Arbeitsverzeichnis) dort automatisch hineinschreibt oder woanders, ist
  aber weiterhin NICHT bestaetigt (Community-Quellen widersprechen sich
  nicht, sind aber unvollstaendig). Statt das zu erraten: `_ftps_upload_once()`
  (sowohl in `ftps_upload_helper.py`, der primaer verwendeten
  Implementierung, als auch im Selbstaufruf-Fallback `_run_ftps_upload_worker()`
  in `app.py`) listet jetzt per `ftp.nlst()` das FTPS-Arbeitsverzeichnis
  DIREKT NACH dem Login und VOR dem eigentlichen `STOR`-Befehl, als neuer
  JSON-Nachrichtentyp `{"type": "diag", "message": "..."}` auf stdout.
  `_ftps_upload_once()` in `app.py` (liest die stdout-Zeilen des
  Subprozesses zeilenweise) gibt diese Zeile als
  `[MK6] FTPS-Diagnose (Drucker='...', Profil=...): ...` aus - dank
  v2.2.8 jetzt auch zuverlaessig in `logread` sichtbar. Bewusst als
  eigenstaendiger `try/except`: ein fehlschlagendes `NLST` (manche FTP-
  Server unterstuetzen es nicht) darf den eigentlichen Upload nicht
  verhindern oder verzoegern - im Fehlerfall wird stattdessen eine
  Diagnosezeile mit der Fehlermeldung selbst ausgegeben. Sobald der
  Nutzer diese Zeile fuer einen H2S liefert, zeigt sie exakt, ob dort
  bereits eine "cache"-Struktur besteht und wie sich der von uns
  gesendete Dateiname darin einordnet - das ist die fehlende
  Information, um den Pfad im naechsten Schritt entweder zu bestaetigen
  oder gezielt (nicht spekulativ) zu korrigieren. Getestet: Node/Python-
  Test mit gefaketem Helfer-Subprozess, der eine `diag`-Zeile ausgibt -
  `_ftps_upload_once()` gibt sie korrekt als `[MK6] FTPS-Diagnose ...`
  aus, der Upload selbst (Progress/Done) laeuft unveraendert durch.
  `py_compile` fuer `app.py` UND `ftps_upload_helper.py`, Flask-Smoke-Test.
- **v2.2.10 (MK6):** Der Nutzer lieferte die v2.2.9-Diagnosezeile fuer
  einen H2S: `['test_druckbereit20.gcode.3mf', 'timelapse']` - die Datei
  liegt DIREKT im FTP-Wurzelverzeichnis, KEIN `/cache/`-Unterordner. Die
  in v2.2.9 aufgestellte Cache-Vermutung ist damit widerlegt (echte
  Daten statt Annahme - genau der Zweck der Diagnose-Zeile). Der bisher
  gesendete Pfad `file:///sdcard/test_druckbereit20.gcode.3mf` zeigt also
  exakt dorthin, wo die Datei tatsaechlich liegt, und der Drucker lehnt
  ihn trotzdem ab - der Fehler liegt folglich nicht am Verzeichnis,
  sondern hoechstwahrscheinlich am Alias-Namen "sdcard" selbst, den die
  H2-Serie (kein physischer SD-Kartenslot, anders als X1/P1/A1) mutmasslich
  nicht kennt. Weitere, gezielte Recherche (nicht mehr allgemein "H2 MQTT
  Pfad", sondern konkret: "wie konstruiert eine aktiv gepflegte
  Referenzbibliothek das url-Feld") foerderte einen konkreten Fund
  zutage: `bambulabs_api` (BambuTools/bambulabs_api,
  `mqtt_client.py`/`start_print_3mf()`) verwendet fuer ALLE
  Bambu-Modelle einheitlich `"url": f"ftp:///{filename}"` - KEINEN
  storage-spezifischen Alias, KEINE Modell-Fallunterscheidung. Diese
  Bibliothek ist in diesem Projekt bereits seit v1.5.6 als
  vertrauenswuerdige Quelle etabliert (dort fuer `bed_type`/`flow_cali`
  u. a. Felder desselben `project_file`-Befehls verwendet). `"ftp:///"`
  (kein Host, kein Alias, nur der Dateiname) passt exakt zu unserem
  Datei-Layout (STOR laedt die Datei flach ins FTP-Wurzelverzeichnis,
  ohne Unterordner).
  Fix in `_request_print()`: fuer `bambu_family in ("h2", "p2")` wird
  jetzt `f"ftp:///{remote_name}"` statt `f"file:///sdcard/{remote_name}"`
  gesendet. P2S bewusst mitgenommen (nicht nur H2), da laut Bambu selbst
  "combines the P1-Series with next-generation technologies from the
  H2D/H2S" - dieselbe Speicher-Architektur-Verwandtschaft, die bereits
  in `BAMBU_FAMILY_TO_FTPS_PROFILE` (v1.6.7) fuer die FTPS-Profilwahl
  zugrunde liegt. X1/A1/P1/X2 bleiben UNVERAENDERT bei
  `file:///sdcard/<datei>`, um das dort seit MK5 bestaetigt
  funktionierende Verhalten nicht zu gefaehrden - eine pauschale
  Umstellung fuer ALLE Familien (wie bambulabs_api es selbst tut) waere
  zwar durch die Referenzbibliothek gedeckt, aber ein zusaetzliches,
  unnoetiges Risiko fuer bereits funktionierende Drucker, das durch
  nichts in dieser Aenderung gerechtfertigt ist.
  **Ausdruecklich nicht bestaetigt:** ob `ftp:///<datei>` den
  Druckstart bei H2/P2S tatsaechlich zum Laufen bringt - das ist eine
  begruendete, quellenbasierte Korrektur, kein verifizierter Fix (dafuer
  fehlt echte H2/P2S-Hardware). In README als experimentell markiert,
  Rueckmeldung des Nutzers nach dem naechsten Testdruck ausstehend.
  Getestet: `_request_print()` mit gemocktem MQTT-Client fuer alle 6
  Familien (x1/a1/p1/x2 unveraendert `file:///sdcard/...`, h2/p2 neu
  `ftp:///...`) - alle Assertions bestanden. `py_compile`,
  Flask-Smoke-Test.
- **v2.2.11 (MK6, reine Dokumentations-Aktualisierung):** Nutzer
  bestaetigte auf echter H2S-Hardware: **der Druckstart funktioniert
  jetzt** mit dem in v2.2.10 eingefuehrten `ftp:///<datei>`-Pfad fuer
  H2/P2S. Damit ist die komplette, in v2.2.6 begonnene Fehlerkette
  (553-Upload-Fehler ohne USB-Stick -> Buffering-Problem bei
  procd-Autostart -> FTPS-Cache-Vermutung widerlegt -> "sdcard"-Alias als
  eigentliche Ursache -> `ftp:///`-Fix) end-to-end verifiziert - kein
  offener Punkt mehr zu diesem Themenkomplex. README Abschnitt 4 von
  "experimentell, unbestaetigt" auf "vom Nutzer auf echtem H2S bestaetigt
  funktionsfaehig" aktualisiert. Keine Code-Aenderung in diesem Schritt -
  `APP_VERSION` dennoch erhoeht (siehe Regel unten: jede ausgelieferte
  Aenderung, auch reine Dokumentation, bekommt eine neue Version), damit
  der ausgelieferte Zip-Stand mit dem Doku-Stand synchron bleibt.
- **v2.2.12 (MK6):** Nutzer meldete drei Fragen/Beobachtungen: (1) warum
  zeigt jetzt auch der X1 einen Prozentwert fuer die AMS-Feuchte an
  (bisher nur beim H2S beobachtet)? (2) gibt der Drucker beim H2 wirklich
  einen genauen Prozentwert aus? (3) warum wird beim H2 ein Wert von 41%
  als "trocken" angezeigt, beim X1 aber 24% als "feucht" - das wirkt
  widerspruechlich (24% RH ist fuer sich genommen eher trockener als
  41%).
  - **Zu (1):** `humidity_raw` (der Prozentwert) ist eine Eigenschaft des
    AMS-2-Pro-**Zubehoerteils** selbst, nicht des Druckermodells - ein
    AMS 2 Pro kann auch nachtraeglich an einem X1 betrieben werden und
    meldet dann ebenfalls `humidity_raw`, unabhaengig vom Drucker. Die
    Formulierung in v2.2.7 ("beim H2S/H2D") war insofern ungenau/zu eng
    und wurde in README korrigiert.
  - **Zu (2):** Ehrliche Antwort recherchiert statt behauptet: es ist der
    vom AMS-2-Pro-Sensor gemeldete Rohwert, unveraendert durchgereicht.
    Bambu-Forum-Thread "AMS2 Pro humidity consistently measures too low"
    deutet auf eine systematische Tendenz zu niedrig gemessener
    Feuchtewerte bei diesem Sensor hin - das Dashboard nimmt keine
    eigene Kalibrierung/Korrektur vor und kann daher keine Garantie fuer
    Laborgenauigkeit geben. In README als Warnhinweis ergaenzt.
  - **Zu (3), der eigentliche Bug:** `humidityChip()` leitete Wort-Label
    und Punktreihe SEIT v2.2.7 IMMER aus der separaten 1-5-Rohstufe
    ("value"/`humidity`) ab - auch dann, wenn zusaetzlich ein
    Prozentwert ("rawPercent"/`humidity_raw`) vorlag. `levelKnown` prueft
    bisher nur `value !== undefined/null`, nicht aber `!hasRaw`. Beide
    Felder sind aber unterschiedliche Messkanaele, die laut Recherche
    (maziggy/bambuddy Issue #3140, bereits in v2.2.7 als Quelle fuer die
    Existenz von `humidity_raw` zitiert, dort aber nicht vollstaendig
    ausgewertet) NICHT notwendig gleich skaliert sind: die 1-5-Rohstufe
    wird je nach AMS-Generation offenbar in UNTERSCHIEDLICHER Richtung
    gemeldet (Issue #3140 dokumentiert fuer das aeltere Vier-Fach-AMS
    explizit eine Umkehrung: MQTT-Wert 1 = feucht, MQTT-Wert 5 = trocken -
    also GENAU UMGEKEHRT zur bisherigen `HUMIDITY_LEVELS`-Zuordnung in
    diesem Projekt). Welche Richtung ein konkretes AMS-2-Pro-Geraet fuer
    sein EIGENES `humidity`-Feld tatsaechlich verwendet (dieselbe wie das
    alte AMS, die umgekehrte, oder eine dritte), ist nicht zuverlaessig
    bekannt - eine pauschale Umkehr-Korrektur fuer ALLE Faelle waere
    daher selbst wieder eine Vermutung.
    Fix (bewusst der risikoaermste, vollstaendig quellenbasierte Schritt):
    statt die Richtung der 1-5-Stufe zu erraten, wird Wort-Label und
    Punktreihe jetzt NUR NOCH angezeigt, wenn KEIN Prozentwert vorliegt
    (`levelKnown = !hasRaw && ...`). Liegt ein Prozentwert vor, ist er
    die praezisere, direkt interpretierbare Angabe (kein Rate-Massstab
    noetig) - eine zusaetzliche, potenziell falsch gepolte Einordnung
    danaben wuerde nur verwirren, wie der Nutzer hier konkret erlebt hat.
    Die eigentliche Frage "ist die 1-5-Stufe bei AMS 2 Pro umgekehrt
    gepolt wie beim alten AMS?" bleibt fuer den index-only-Fall
    (Geraete OHNE `humidity_raw`, z. B. das klassische Vier-Fach-AMS)
    unveraendert offen und ist NICHT Teil dieses Fixes - dort aendert
    sich nichts, mangels Bestaetigung fuer eine bestimmte Richtung.
    Getestet (Node): H2-Fall (`value=1, raw=41`) und X1-Fall
    (`value=4, raw=24`) zeigen jetzt beide NUR den Prozentwert, kein
    Label/keine Punkte mehr; Legacy-Fall (`value=4`, kein raw) zeigt
    weiterhin unveraendert Label + Punkte. `py_compile`, `node --check`,
    Flask-Smoke-Test.
- **v2.2.13 (MK6):** drei Anliegen in einer Nachricht:
  1. **README gekuerzt/neu strukturiert:** die extensive Versions-fuer-
     Versions-Historie (USB-Stick-Saga, Buffering-Fix, FTPS-Diagnose-
     Fix, Feuchte-Widerspruch-Fix usw.) wurde aus der README entfernt -
     sie steht bereits vollstaendig hier in UEBERGABE.md. Die README
     beschreibt jetzt bewusst nur noch den AKTUELLEN Stand je Abschnitt,
     nicht mehr den Weg dorthin. Anker/Ueberschriften weitgehend
     beibehalten (kleinere Kuerzungen wie "(neu seit MK6 v1.2.0)" ->
     entfernt), damit externe Links auf Abschnitte nicht brechen.
  2. **GitHub-Actions-Workflow: Release jetzt bei JEDEM Push, nicht nur
     bei Tag-Push.** Bisher war der Schritt "An GitHub Release anhaengen"
     mit `if: startsWith(github.ref, 'refs/tags/v')` an einen manuellen
     `git tag vX.Y.Z && git push origin vX.Y.Z` gekoppelt - ohne diesen
     manuellen Schritt gab es nur Build-Artifacts unter "Actions", aber
     kein sichtbares Release. Geaendert: die Bedingung wurde entfernt,
     der Schritt laeuft jetzt bei jedem Lauf des Workflows (Push auf
     main, Tag-Push, `workflow_dispatch`). `tag_name` wird jetzt
     EXPLIZIT auf `v${{ steps.version.outputs.version }}` gesetzt (statt
     sich wie bisher implizit auf einen tag-foermigen `github.ref` zu
     verlassen, der bei einem normalen Branch-Push gar nicht existiert)
     und `target_commitish: ${{ github.sha }}` ergaenzt, damit GitHub bei
     Bedarf automatisch einen Tag am gebauten Commit anlegt. Ergebnis:
     jeder Push mit erhoehter `APP_VERSION` erzeugt automatisch ein neues
     GitHub Release mit beiden Zips; ein Push ohne Versionserhoehung
     aktualisiert lediglich die Assets des bestehenden Release mit
     demselben Tag (kein Fehler, kein Duplikat). Ein manueller Tag-Push
     auf einen aelteren Commit bleibt weiterhin moeglich. Workflow-Kommentar
     und README Abschnitt 0/0a entsprechend aktualisiert.
  3. **Kammertemperatur X1C/H2S - neuer Feld-Versuch (Nutzer-Vorschlag,
     NOCH NICHT extern bestaetigt):** Nutzer vermutet, das MQTT-Feld
     `print.device.ctc.info.temp` enthalte die Kammertemperatur bei X1C
     und H2S ("ctc" vermutlich "Chamber Temperature Control"). Diese
     Quelle ist NICHT unabhaengig verifiziert (keine offizielle Bambu-
     Dokumentation, kein externer Community-Beleg gefunden) - daher rein
     additiv als DRITTER Fallback nach den bestehenden `chamber_temper`/
     `chamber_temp`-Feldern eingebaut (`PrinterConnection._apply_print_report()`),
     nicht als Ersatz. Struktur von `info` ist nicht gesichert bekannt
     (koennte laut MQTT-Konventionen anderer Felder ein Objekt oder eine
     Liste sein) - daher werden defensiv BEIDE Formen probiert. Wird ein
     Wert gefunden, wird das einmalig pro Verbindung mit dem Wert auf der
     Konsole geloggt (`[MK6] Kammertemperatur ueber 'device.ctc.info.temp'
     gefunden: ... - bitte pruefen ...`), damit der Nutzer den Wert aktiv
     gegen die tatsaechliche Kammertemperatur am Drucker verifizieren
     kann, BEVOR das als geloest gilt - kein stillschweigendes Uebernehmen
     ungeprueften Nutzer-Inputs als Tatsache, konsistent mit der
     "keine Vermutungen zu undokumentierten Protokollen ohne Beleg"-
     Konvention dieses Projekts. Liefert ein Drucker gar keines der drei
     Felder, bleibt der bestehende "Hinweis: liefert kein Feld ..."-Log
     (jetzt alle drei Feldnamen nennend) unveraendert bestehen.
     Getestet (Python, 5 Faelle): `info` als Dict, `info` als Liste,
     Vorrang der bestehenden Felder vor `ctc.info.temp` (keine Aenderung
     wenn `chamber_temper` bereits vorhanden), kein Treffer (keiner der
     drei Felder vorhanden), leeres `device`-Dict (kein Crash) - alle
     bestanden. `py_compile`, Flask-Smoke-Test. README Abschnitt 3k/6
     entsprechend ergaenzt, als unbestaetigt gekennzeichnet.
- **v2.2.14 (MK6):** drei Anliegen:
  1. **Kammertemperatur `device.ctc.info.temp` bestaetigt:** Nutzer
     verglich den in v2.2.13 angezeigten Wert mit der Anzeige in Bambu
     Studio - stimmt ueberein. Der in v2.2.13 als "noch nicht extern
     bestaetigt" markierte Fallback gilt damit als GELOEST fuer X1C und
     H2S. Der einmalige Diagnose-Log-Hinweis in
     `PrinterConnection._apply_print_report()` bleibt trotzdem bewusst
     bestehen (schadet nicht und hilft, falls sich bei einem anderen
     Druckermodell/einer anderen Firmware-Version doch ein abweichender
     Wert zeigt) - nur die README-Formulierung wurde von "unbestaetigt"
     auf "bestaetigt" geaendert (Abschnitt 3k/6).
  2. **README erheblich weiter gekuerzt:** nach der Kuerzung in v2.2.13
     empfand der Nutzer die README weiterhin als "voellig ueberladen".
     Zweite, deutlich aggressivere Kuerzungsrunde: lange Fliesstext-
     Erklaerungen zu Detailverhalten (z. B. AMS-Farbabgleich-Details,
     ausfuehrliche Warnkaesten) auf das Wesentliche eingedampft, mehrere
     Abschnitte zu kompakten Tabellen/Stichpunktlisten verdichtet, nur
     noch die fuer die Einrichtung/den Betrieb tatsaechlich noetigen
     Fakten behalten. Alles Entfernte war bereits (oder ist weiterhin)
     vollstaendig in dieser Datei (UEBERGABE.md) dokumentiert - nichts
     ist verloren gegangen, nur nicht mehr in der Nutzer-README
     dupliziert.
  3. **Geschaetzte Druckzeit in Verlauf und Warteschlange (neues
     Feature):** Nutzer wollte pro Eintrag sehen, wie lange der Druck
     voraussichtlich dauert. Recherchiert statt geraten (siehe
     Printago-Blogartikel zum 3mf-Dateiformat, WebSearch-Beleg in
     diesem Chat): Bambu Studio/OrcaSlicer legen in
     `Metadata/slice_info.config` (derselben Datei, die bereits fuer die
     Filamentzuordnung ausgewertet wird) pro `<plate>` ein
     `<metadata key="prediction" value="...">` ab - dokumentiert als
     geschaetzte Druckzeit in SEKUNDEN. Cura (Ultimaker) schreibt
     unabhaengig von der Gcode-Variante im Kopfbereich der `.gcode`-Datei
     eine Zeile `;TIME:<sekunden>` (zu unterscheiden von den
     zeilenweisen `;TIME_ELAPSED:...`-Fortschrittsmarkierungen im
     restlichen Code).
     - Neue Funktion `_extract_print_duration_seconds()` in `app.py`:
       liest bei `.gcode.3mf` gezielt die Plate mit `index="1"` (dieselbe
       Plate, die tatsaechlich gedruckt wird) und deren
       `prediction`-Wert; bei `.gcode` werden nur die ersten 64 KB nach
       `;TIME:<zahl>` durchsucht (Kopfbereich, kein Vollscan noetig).
       Rein informativ wie schon `_extract_thumbnail()` - liefert `None`
       statt einer Ausnahme, wenn nichts gefunden wird.
     - `PrintHistoryStore.add_entry()` und `PrintQueueStore.add_entry()`
       rufen die neue Funktion auf und speichern das Ergebnis als
       `duration_sec` im jeweiligen Eintrag (`index.json`). Auch
       Eintraege, die aus dem Verlauf in eine Warteschlange gelegt/einem
       anderen Drucker zugewiesen werden (`add_history_entry_to_queue()`,
       `move_queue_entry()`), laufen ueber `queue.add_entry()` und
       bekommen die Dauer dadurch automatisch mit.
     - Frontend: neue Funktion `formatDuration(sec)` formatiert die
       Rohsekunden als kurze "Xh Ymin"-Anzeige (nur Minuten, wenn unter
       einer Stunde); liefert eine leere Zeichenkette bei fehlendem Wert
       (aeltere Eintraege ohne `duration_sec`, oder wenn keine Schaetzung
       extrahiert werden konnte) - der Aufrufer zeigt dann einfach keinen
       Zeit-Hinweis an. In `renderHistoryEntries()` und der
       Warteschlangen-Renderfunktion wird die formatierte Dauer direkt
       neben dem Datum angezeigt ("... &middot; Druckzeit ca. Xh Ymin").
     - Getestet (Python, 6 Faelle): Bambu-Plate-1-Treffer, fehlende
       slice_info.config, Plate-1 ohne `prediction`-Schluessel,
       Ultimaker-`;TIME:`-Treffer, nur `;TIME_ELAPSED:` ohne `;TIME:`
       (muss `None` liefern, keine Verwechslung), unpassende
       Dateiendung - alle bestanden. Getestet (Node, 7 Faelle):
       `formatDuration()` fuer verschiedene Sekundenwerte inkl.
       Rundung, Stunden-Grenzfall, `null`/`undefined` - alle bestanden.
       `py_compile`, `node --check`, Flask-Smoke-Test.
- **v2.2.15 (MK6):** Nutzer meldete, dass die manuelle
  `config.json`-Konfiguration eines MQTT-Sensors "nicht funktioniert"
  hat, und bat darum, das Anlegen von MQTT-Sensoren/-Schaltern komplett
  ueber die Web-Oberflaeche zu ermoeglichen statt per Hand-Editieren.
  Neues Feature, additiv (die bisherige `config.json`-Konfiguration
  bleibt vollstaendig funktionsfaehig und kompatibel - beide Wege
  schreiben/lesen dieselben Felder):
  - **Neue `DashboardApp`-Methoden:** `get_extras_mqtt_settings()`,
    `update_extras_mqtt_settings()`, `get_discovered_mqtt_topics()`,
    `add_extra()`, `update_extra()`, `delete_extra()` (plus die private
    Hilfsmethode `_get_extras_list()` und die statische
    `_validate_extra_fields()`, die Sensor- vs. Schalter-Pflichtfelder
    prueft und beim Bearbeiten die Art (`kind`) bewusst NICHT mehr
    aendern laesst - ein Schalter hat strukturell andere Pflichtfelder
    als ein Sensor, ein Wechsel waere kein sinnvolles "Bearbeiten" mehr).
  - **`update_extras_mqtt_settings()` baut die Broker-Verbindung SOFORT
    neu auf** (alte `ExtrasMqttManager`-Instanz wird gestoppt, eine neue
    mit den frischen Werten erstellt und gestartet) - vorher war dafuer
    ein kompletter Neustart des Dashboards/der exe noetig. Das duerfte
    ein Grund gewesen sein, warum die manuelle `config.json`-Aenderung
    des Nutzers "nicht funktioniert" hat: ohne Neustart blieben die
    alten (oder fehlerhaften) Broker-Einstellungen bis zum naechsten
    Programmstart aktiv, ohne dass das fuer den Nutzer ersichtlich war.
    Ein leer gelassenes Passwort-Feld beim Speichern laesst das
    bestehende Passwort unveraendert (ein explizit leerer String
    loescht es dagegen - siehe Kommentar in `update_extras_mqtt_settings()`).
  - **Neue `ExtrasMqttManager.list_topics()`:** liefert die zuletzt
    empfangenen Topic/Wert-Paare (dank des bereits bestehenden breiten
    `"#"`-Abos in `_on_connect()` ALLE Topics dieses Brokers, nicht nur
    konfigurierte Sensoren), alphabetisch sortiert, auf 300 Eintraege
    begrenzt. Zweck: der zweitwahrscheinlichste Grund fuer "hat nicht
    funktioniert" ist ein falsch abgetipptes Topic - die neue
    Sensor-/Schalter-Verwaltung im Frontend zeigt diese Liste an, damit
    der Nutzer das TATSAECHLICH ankommende Topic per Klick uebernehmen
    kann, statt es blind einzutippen.
  - **Neue Routen:** `GET/POST /api/extras_mqtt` (Broker-Einstellungen
    lesen/speichern), `GET /api/extras_mqtt/discovered` (siehe oben),
    `POST /api/printers/<id>/extras` (neuer Sensor/Schalter),
    `PUT /api/printers/<id>/extras/<extra_id>` (bearbeiten),
    `DELETE /api/printers/<id>/extras/<extra_id>` (loeschen - die
    bestehende `DELETE`-Route fuer den ganzen Drucker sowie die separate
    `POST .../extras/<id>/command`-Route fuer Schalter-Klicks bleiben
    unveraendert, unterschiedliche Pfade/Methoden, kein Konflikt).
  - **Neues Modal "MQTT-Sensoren & Schalter"** im Frontend (Button oben
    im Kopfbereich neben "+ Drucker hinzufuegen"): Broker-Formular,
    Formular fuer neue Sensoren/Schalter (inkl. Drucker-Auswahl aus
    `lastPrinterList`), Liste bestehender Eintraege je Drucker mit
    "Bearbeiten"/"Loeschen", sowie die Liste der zuletzt empfangenen
    Topics zum Uebernehmen per Klick (`useDiscoveredTopic()`). Beim
    Bearbeiten eines bestehenden Eintrags werden Drucker-Auswahl und
    Art (Sensor/Schalter) im Formular gesperrt (`disabled`), da beides
    nachtraeglich nicht aenderbar ist - nur die uebrigen Felder bleiben
    editierbar. `mqttEditState` haelt fest, ob das Formular gerade neu
    anlegt (`null`) oder einen bestehenden Eintrag bearbeitet
    (`{printerId, extraId}` -> `PUT` statt `POST` beim Absenden).
  - Bewusst KEINE HTML-Eskapierung neu eingefuehrt (Label/Topic-Werte
    landen direkt per Template-Literal im `innerHTML`) - konsistent mit
    dem Rest des bestehenden Frontends (`renderExtras()`,
    `renderHistoryEntries()` etc. verfahren genauso), da dieses
    Dashboard bewusst ein einzelner, lokaler, nicht mehrbenutzerfaehiger
    Client ohne Konto/Auth ist (siehe Projektkonzept, Abschnitt 1).
  - Getestet (Python/Flask-Test-Client, 19 Faelle): Drucker anlegen,
    Default-Broker-Einstellungen lesen, Broker-Einstellungen setzen,
    Broker-Einstellungen ohne Passwort aktualisieren (Passwort bleibt
    erhalten), ungueltiger Port, aktiviert ohne Host, Sensor anlegen,
    Schalter anlegen, fehlendes Label, Sensor ohne Topic, Schalter ohne
    Payloads, unbekannter Drucker, Sensor bearbeiten, unbekannten
    Eintrag bearbeiten, Extras ueber `/api/printers` sichtbar, Sensor
    loeschen, doppeltes Loeschen (404), leere Themenliste ohne
    verbundenen Broker, tatsaechliche Persistenz in `config.json`
    (inkl. Bestaetigung, dass das Passwort beim reinen Host-Update
    unveraendert blieb) - alle bestanden. Zusaetzlich
    `ExtrasMqttManager.list_topics()` isoliert getestet (Sortierung +
    `limit`). `py_compile`, `node --check` auf dem extrahierten
    `<script>`-Block, Flask-Smoke-Test.
  - README Abschnitt 2 aktualisiert: der neue Web-UI-Weg steht jetzt an
    erster Stelle, die manuelle `config.json`-Bearbeitung bleibt als
    Alternative dokumentiert.
- **v2.2.16 (MK6):** Nutzer wollte, dass MQTT-Temperatur-/Feuchte-
  Sensoren GENAUSO wie die vom Drucker selbst gelieferten Sensordaten
  ein kleines Verlaufsdiagramm zeigen UND im selben Kartenbereich
  (Temperaturen-Zeile) erscheinen - bisher landeten alle MQTT-Extra-
  Sensoren unabhaengig vom Inhalt im generischen "Sensoren & Schalter"-
  Bereich unten auf der Karte, ohne Sparkline. Additive Erweiterung des
  in v2.2.15 eingefuehrten Sensor-/Schalter-Systems:
  - **Neues Feld `"display"`** an Sensor-Eintraegen (nicht an
    Schaltern - fuer die ist die Unterscheidung sinnlos):
    `"generic"` (Standard, unveraendertes Verhalten - Anzeige im
    bisherigen Bereich unten), `"temperature"` oder `"humidity"`
    (Anzeige stattdessen in der Temperaturen-Zeile). Validierung in
    `_validate_extra_fields()`: ein fehlender/leerer/unbekannter Wert
    faellt defensiv auf `"generic"` zurueck statt einen Fehler zu
    werfen - das haelt VOR v2.2.16 angelegte Eintraege (ganz ohne dieses
    Feld in ihrer gespeicherten `config.json`) unveraendert im
    gewohnten Bereich, ohne Migrationsschritt.
  - **Neue Frontend-Funktion `extraChip(printerId, extra)`:** nutzt
    bewusst dieselbe `recordTempHistory()`/`sparklineSvg()`-
    Infrastruktur wie `tempChip()`/`humidityChip()` (siehe v2.2.0/
    v2.2.1), damit ein MQTT-Sensor sich optisch und funktional nicht
    von einem "echten" Drucker-Sensor unterscheidet. Eigener
    `tempHistory`-Feldschluessel `"extra_<id>"` (kollisionsfrei
    gegenueber den festen Feldern `nozzle`/`bed`/`chamber`/
    `ams_humidity_*`). Der Rohwert vom MQTT-Broker ist ein String -
    wird nur dann als Zahl aufgezeichnet/mit Sparkline angezeigt, wenn
    er sich tatsaechlich in eine gueltige Zahl umwandeln laesst (z. B.
    Home-Assistant-Sensoren melden manchmal `"unavailable"` statt einer
    Zahl) - sonst wird der Rohwert unveraendert als Text angezeigt, ohne
    Sparkline und ohne Aufzeichnung (ein nicht-numerischer Wert wuerde
    die Skalierung der Sparkline sonst zerstoeren). `"humidity"`-Anzeige
    bekommt die blaue `humidity-spark`-Linie, `"temperature"` die rote
    `temp-spark`-Linie - identisch zur bereits bestehenden Farbcodierung.
  - **Neue Funktion `extraTempChips(printerId, extras)`:** filtert aus
    den Extras eines Druckers alle Sensoren mit `display` in
    (`temperature`, `humidity`) heraus und rendert sie als
    zusammenhaengenden Chip-String zum Einfuegen in die bestehende
    `.temps`-Zeile - EINMAL pro Karten-Render aufgerufen (nicht pro
    Chip), damit `recordTempHistory()` nicht versehentlich mehrfach pro
    Refresh-Zyklus denselben Wert aufzeichnet.
  - **Eingebunden in alle Karten-Renderfunktionen** (`renderBambuCard`,
    `renderOctoPrintCard`, `renderCrealityCard`, `renderUltimakerCard`):
    `extraTempChips()` wird direkt in die bestehende `.temps`-Zeile
    neben den Drucker-eigenen `tempChip()`-Aufrufen eingefuegt. Formlabs
    (`renderFormlabsCard`) hat von Haus aus GAR KEINE Temperaturen-Zeile
    - dort wird eine eigene "Temperaturen"-Ueberschrift samt `.temps`-
    Zeile nur dann eingeblendet, wenn tatsaechlich mindestens ein
    passender MQTT-Sensor an diesem Drucker haengt (sonst keine leere
    Ueberschrift ohne Inhalt).
  - **`renderExtras()` (der bisherige generische "Sensoren & Schalter"-
    Bereich) blendet Sensoren mit `display` in (`temperature`,
    `humidity`) jetzt aus** - sonst wuerden sie doppelt erscheinen (einmal
    oben in der Temperaturen-Zeile, einmal unten im generischen
    Bereich). Schalter sind davon nicht betroffen (kein `display`-Feld,
    erscheinen weiterhin ausschliesslich unten).
  - **Modal "MQTT-Sensoren & Schalter" um Auswahlfeld "Anzeigebereich"
    ergaenzt** (nur sichtbar bei Art "Sensor", nicht bei "Schalter") -
    wird beim Anlegen/Bearbeiten mitgesendet/vorausgefuellt
    (`resetMqttExtraForm()`/`startEditMqttExtra()`/`submitMqttExtra()`).
    Die Eintragsliste im selben Modal (`renderMqttExtrasList()`) zeigt
    den gewaehlten Anzeigebereich zusaetzlich in der Unterzeile an
    ("Sensoren-Bereich"/"Temperaturen-Bereich"/"Feuchte-Bereich").
  - Getestet (Node, 7 Faelle, isolierte Function-Scope-Ausfuehrung statt
    `eval()` - vermeidet Redeclaration-Konflikte zwischen mehreren
    Testlaeufen): erste Messung ohne Sparkline (nur 1 Punkt), zweite
    Messung MIT Sparkline und `temp-spark`-Klasse, Feuchte-Sensor mit
    `humidity-spark`-Klasse, nicht-numerischer Wert (Text ohne
    Sparkline, kein Crash), fehlender Wert (Bindestrich-Platzhalter),
    `extraTempChips()`-Filterung (nur temperature/humidity-Sensoren,
    weder generische Sensoren noch Schalter), leere/`null`-Extras-Liste
    - alle bestanden.
    Getestet (Python/Flask-Test-Client, 8 Faelle): Sensor mit
    `display=temperature`, mit `display=humidity`, ohne `display`-Feld
    (Default "generic"), mit ungueltigem `display`-Wert (faellt auf
    "generic" zurueck), Schalter bekommt nie ein `display`-Feld,
    Bearbeiten aendert den Anzeigebereich, `display` erscheint korrekt
    im `/api/printers`-Status, UND explizit ein reiner Ruecktkompatibi-
    litaetstest: ein von Hand ins In-Memory-Config-Objekt eingefuegter
    "Alt-Eintrag" ganz OHNE `display`-Schluessel (simuliert eine vor
    v2.2.16 gespeicherte `config.json`) durchlaeuft `all_status()` ohne
    Fehler - alle bestanden. `py_compile`, `node --check` auf dem
    extrahierten `<script>`-Block, Flask-Smoke-Test.
  - README Abschnitt 2 (MQTT-Sensoren-Anleitung) um den neuen Schritt 4
    "Anzeigebereich waehlen" ergaenzt.

- **v2.2.17 (MK6, reine Dokumentations-Aktualisierung):** Nutzer meldete,
  dass die README noch den Stand "v2.2.14" als aktuelle Version auswies
  (Hinweiszeile direkt unter der Druckertyp-Tabelle), obwohl der
  inhaltliche Text der README (Abschnitt 2 mit der 4-Schritte-MQTT-
  Anleitung inkl. "Anzeigebereich waehlen", Abschnitt 5 mit der
  "Geschaetzte Druckzeit"-Beschreibung) bereits seit v2.2.15/v2.2.16
  korrekt war - lediglich die Versionsnummer in der Kopfzeile war beim
  Ausliefern dieser beiden Versionen nicht mitgezogen worden. Geprueft:
  vollstaendiger Durchlauf der README auf weitere veraltete Versions-
  oder Statusangaben (z. B. Reste der fruehren "noch nicht extern
  bestaetigt"-Formulierung zur Kammertemperatur aus v2.2.13) - keine
  weiteren Fundstellen. UEBERGABE.md selbst war bereits durchgaengig
  aktuell (Versionshistorie bis v2.2.16 vollstaendig), hier war keine
  Aenderung noetig ausser diesem neuen Eintrag. Geaendert wurde
  ausschliesslich die eine Versionsangabe in README.md (v2.2.14 ->
  v2.2.16 zum Zeitpunkt der Korrektur, jetzt mit diesem Eintrag
  konsistent auf v2.2.17 fortgeschrieben) sowie `APP_VERSION` in
  `app.py`. Kein Code-, Verhaltens- oder API-Unterschied zu v2.2.16.
  Getestet: `py_compile app.py`, `node --check` auf dem extrahierten
  `<script>`-Block, Flask-Smoke-Test (App startet, `/api/version`
  liefert "2.2.17") - alle bestanden, wie bei jeder Auslieferung
  unabhaengig vom Umfang der Aenderung.

- **v2.2.18 (MK6, reine Dokumentations-Korrektur):** Nutzer meldete einen
  in einem ANDEREN Chat entdeckten Sachfehler: README Abschnitt 2 nannte
  als Fundstelle fuer die Aktivierung des **Developer Mode** die "Bambu
  Handy App (pro Geraet)". Das ist falsch - im reinen LAN-Modus (den
  dieses Dashboard voraussetzt) ist die Verbindung zwischen Drucker und
  Bambu-Handy-App gekappt, der Developer Mode kann dort also gar nicht
  eingeschaltet werden. Aktivierung erfolgt stattdessen **lokal am
  Drucker selbst** ueber dessen eigene Einstellungen (weiterhin eine
  Pro-Geraet-Einstellung). Der genaue Menuepfad am Drucker-Display
  wurde NICHT recherchiert oder geraten, da er je nach Druckermodell
  vermutlich unterschiedlich ist (Regel: kein Raten bei undokumentierten,
  modellabhaengigen Ablaeufen ohne verifizierbare Quelle) - README nennt
  daher nur, DASS und WO (lokal am Geraet) die Einstellung vorgenommen
  wird, nicht den genauen Klickpfad.
  Geaendert:
  - README.md, Abschnitt 2 (Tabellenzeile "Bambu Lab"): "Bambu Handy App,
    pro Geraet" ersetzt durch "lokal am Drucker ueber dessen Einstellungen,
    pro Geraet" plus kurze Begruendung (LAN-Modus kappt die App-Verbindung).
    Abschnitt 4 verweist nur per Link auf Abschnitt 2 zurueck und musste
    nicht separat geaendert werden.
  - UEBERGABE.md: Korrektur-Hinweis direkt bei der urspruenglichen
    v1.6.x-Fehldiagnose ergaenzt (dort stand die falsche Angabe zuerst),
    damit die historische Narrative nicht stillschweigend umgeschrieben
    wird, sondern die spaetere Korrektur nachvollziehbar bleibt.
  Kein Code-, Verhaltens- oder API-Unterschied. Getestet: `py_compile
  app.py`, `node --check` auf dem extrahierten `<script>`-Block,
  Flask-Smoke-Test (App startet, `/api/version` liefert "2.2.18") - alle
  bestanden.

- **v2.2.19 (MK6, GitHub-Actions-Fix):** Nutzer meldete einen fehl-
  geschlagenen Workflow-Lauf: der Release-Schritt
  (`softprops/action-gh-release@v2`) brach mit `403 Resource not
  accessible by integration` ab, direkt im Anschluss `Unexpected error
  fetching GitHub release ... HttpError: Resource not accessible by
  integration`. Root Cause (bekanntes, dokumentiertes GitHub-Actions-
  Verhalten, nicht geraten): der automatisch erzeugte `GITHUB_TOKEN`
  bekommt, wenn ein Workflow KEINEN expliziten `permissions`-Block
  deklariert, die unter **Settings -> Actions -> General -> Workflow
  permissions** des Repos/der Organisation hinterlegte Vorgabe - und
  deren Standardwert ist seit 2023 bei neu angelegten Repos/Orgs oft
  "Read repository contents and packages permissions" (nur Lesezugriff).
  Anlegen eines Release bzw. des zugehoerigen Tags braucht aber
  Schreibzugriff auf `contents` - ohne diesen schlaegt genau der
  gemeldete Schritt fehl. Der Workflow `build-exe.yml` hatte seit seiner
  Einfuehrung nie einen `permissions`-Block, war also immer von der
  (unbekannten, nicht vom Projekt kontrollierten) Repo-/Org-Vorgabe
  abhaengig - frueher vermutlich durch eine permissivere Standard-
  einstellung oder durch den damals noch an Tag-Pushes gekoppelten Ablauf
  (vor v2.2.13) unbemerkt geblieben.
  Geaendert:
  - `.github/workflows/build-exe.yml`: `permissions: contents: write`
    auf Workflow-Ebene ergaenzt (direkt vor dem `on:`-Block) - macht den
    Token-Scope unabhaengig von der Repo-/Org-Standardeinstellung
    ausreichend. Kommentarblock oben im Workflow um Begruendung erweitert.
  - README.md, Abschnitt 0: Troubleshooting-Hinweis ergaenzt (fuer den
    seltenen Fall, dass eine Organisations-Richtlinie den expliziten
    `permissions`-Block selbst noch ueberstimmt - dann hilft nur die
    manuelle Umstellung auf "Read and write permissions" in den Repo-
    Einstellungen). Versionshinweis auf v2.2.19 fortgeschrieben.
  Kein Python-/JS-Code betroffen (reine CI/CD-Konfiguration) - die
  uebliche `py_compile`/`node --check`/Flask-Smoke-Test-Pruefung wurde
  trotzdem fuer `app.py` (Versionsnummer-Erhoehung) durchgefuehrt, eine
  inhaltliche Pruefung des Workflows selbst ist nur durch einen
  tatsaechlichen Push ins Zielrepo moeglich (nicht Teil dieser
  Auslieferung, liegt beim Nutzer).

- **v2.2.20 (MK6, AMS-HT-Bug gefunden + abgesichert, voller
  Protokoll-Fix noch offen):** Nutzer meldete einen Druckabbruch auf
  einem **H2D Pro** mit **AMS 2 Pro + AMS HT** (PLA-Stuetzmaterial sollte
  aus der HT kommen): nach den ersten Schichten erschien am Drucker
  **"Die Zuordnungstabelle des AMS konnte nicht abgerufen werden"** -
  derselbe Fehlertext wie beim X1C-Bug aus v1.6.2, aber eine GAENZLICH
  ANDERE Ursache (dort: Position-in-gefilterter-Liste statt
  Original-Index; hier: siehe unten). Auf Nachfrage: manuelle Zuordnung
  am Drucker-Display hatte schon beim damaligen X1C-Problem nicht
  geholfen, und der Nutzer hat keine Moeglichkeit fuer eine
  Wireshark-/Mitmproxy-Analyse - beides floss in die Loesung unten ein.

  **Root Cause (bestaetigt per Recherche, NICHT geraten):**
  `_slot_to_flat_index()` berechnet den an den Drucker gesendeten
  "ams_mapping"-Positionswert als `int(ams_einheit_id) * 4 +
  int(fach_id)` - eine Community-Konvention, die davon ausgeht, dass
  JEDE AMS-Einheit 4 Faecher hat. Zwei unabhaengige Quellen mit echten
  MQTT-Rohdaten (bambulab/BambuStudio Issue #7931, TigerTag-Project/
  TigerSpool-RFID Issue #8) sowie die offizielle Bambu-Produktseite der
  AMS HT bestaetigen: **die AMS HT hat nur 1 Fach und meldet sich mit
  der Einheit-ID 128** (nicht 0/1/2/3 wie reguläre Einheiten). Die
  bestehende Formel berechnet fuer ein HT-Fach also `128 * 4 + 0 =
  512` - ein voellig sinnloser Wert, der trotzdem unveraendert als
  "ams_mapping"-Position an den Drucker gesendet wurde (sowohl bei
  automatischer ALS AUCH bei manueller Auswahl ueber den eigenen
  Zuordnungsdialog des Dashboards, da beide denselben `flat_index`
  verwenden). Das erklaert exakt das beobachtete Verhalten: der Druck
  startet (laeuft zunaechst mit bereits geladenem Material), scheitert
  aber, sobald der Drucker versucht, die Position 512 in seiner
  Zuordnungstabelle aufzuloesen, um auf die HT umzuschalten.

  **Was NICHT getan wurde:** der tatsaechlich fuer AMS-HT-Faecher
  erwartete "ams_mapping"-Wert (oder ob dafuer ueberhaupt ein anderes
  Feld wie "ams_mapping2" noetig ist - laut einem Fund aus der
  Recherche zu einem verwandten Python-Projekt [synman/
  bambu-printer-manager Issue #62] nutzt BambuStudio fuer DUAL-DUESEN-
  Drucker wie den H2D teils ein eigenes "ams_mapping2"-Array mit
  virtuellen Tray-IDs pro physischem Extruder, z. B. 255/254 fuer
  externe Spulen - unklar, ob/wie das mit AMS-HT-Faechern
  zusammenspielt) ist NICHT dokumentiert und wurde NICHT geraten
  (Projekt-Konvention). Ein zweiter Recherche-Fund (TigerTag-Project/
  TigerSpool-RFID Issue #8, allerdings zu einem ANDEREN MQTT-Kommando
  als project_file) schreibt explizit "writing to an HT slot is
  unverified" - selbst dort existiert also kein bestaetigter Wert.

  **Implementierter Zwischenschritt (sicher, keine Vermutung):**
  1. Neue Funktion `_is_ams_ht_slot(slot)`: erkennt AMS-HT-Faecher
     anhand der Einheit-ID (>= 128 - eine normale AMS-Einheit hat immer
     eine kleine ID, 128 ist dafuer nie plausibel).
  2. `_find_matching_tray()` bekommt einen neuen Parameter
     `include_ht` (Default `False`): schliesst AMS-HT-Faecher
     standardmaessig von der automatischen Zuordnung aus - ein
     Filament, das farblich/materialmaessig zu einem HT-Fach passen
     wuerde, bekommt also keinen Vorschlag mehr (faellt auf "-1" /
     extern-manuell zurueck), statt den kaputten Wert 512 zu erzeugen.
  3. `preview_print()`: prueft bei jedem nicht automatisch zugeordneten
     Filament ZUSAETZLICH (nur informativ, `include_ht=True`), ob
     eigentlich ein HT-Fach gepasst haette, und liefert das als neues
     Feld `"ht_excluded"` mit - damit der Nutzer im Dialog nicht
     faelschlich denkt, es sei ueberhaupt kein passendes Material
     vorhanden. `ams_trays` traegt jetzt zusaetzlich
     `"unsupported_ht": true/false` pro Fach.
  4. Frontend (`amsRowHtml()`): AMS-HT-Faecher werden aus dem "Andere
     Wahl"-Dropdown ENTFERNT (der Nutzer kann sie ueber das Dashboard
     also gar nicht mehr versehentlich anwaehlen) - stattdessen ein
     deaktivierter Hinweis-Eintrag "AMS HT: automatische Zuordnung noch
     nicht unterstuetzt". Bei `ht_excluded` zeigt der Vorschlagstext
     explizit, DASS ein passendes HT-Fach existiert, aber bewusst nicht
     automatisch zugeordnet wird (statt des sonst irrefuehrenden "keine
     passende Farbe gefunden").
  5. README Abschnitt 4 um einen entsprechenden Hinweisabsatz ergaenzt.

  **Diagnose-Mechanismus fuer eine spaetere vollstaendige Loesung**
  (neu, `_log_foreign_project_file_command()` +
  Request-Topic-Abonnement in `_on_connect()`/`_on_message()`): da der
  Nutzer weder Wireshark noch Mitmproxy zur Verfuegung hat, nutzt diese
  Loesung eine Eigenschaft des lokalen MQTT-Brokers eines Bambu-
  Druckers selbst: jeder damit verbundene Client (bisher nur fuer das
  eigene "report"-Topic genutzt) kann grundsaetzlich JEDES Topic
  abonnieren, auch eines, auf das ein ANDERER Client (z. B. Bambu
  Studio) veroeffentlicht - das ist Standard-MQTT-Pub/Sub-Verhalten,
  keine besondere Berechtigung. Das Dashboard abonniert deshalb seit
  dieser Version zusaetzlich das eigene `device/<serial>/request`-Topic
  (bisher nur zum Publizieren eigener Befehle genutzt) und protokolliert
  JEDES darauf beobachtete `project_file`-Kommando vollstaendig auf der
  Server-Konsole (`[MK6-DIAG]`-Zeile) - unabhaengig davon, ob es vom
  Dashboard selbst oder von einem anderen Client stammt. Druckt der
  Nutzer also einmal reguleaer ueber Bambu Studio mit aktiver AMS-HT-
  Zuordnung, waehrend das Dashboard mit demselben Drucker verbunden
  bleibt, taucht der tatsaechlich von Bambu Studio gesendete, echte
  "ams_mapping"/"ams_mapping2"-Wert fuer das HT-Fach in der Konsole auf
  - verifizierte Beweisdaten statt einer Vermutung. Enthaelt keine
  Zugangsdaten (Access Code wird nur beim TLS-Handshake verwendet).
  Naechster Schritt, SOBALD diese Daten vorliegen: `_slot_to_flat_index()`
  entsprechend erweitern und die Einschraenkung aus diesem Eintrag
  (Punkte 1-5 oben) wieder aufheben.

  Getestet: `py_compile app.py`, `node --check` auf dem extrahierten
  `<script>`-Block, Flask-Smoke-Test (App startet, `/api/version`
  liefert "2.2.20"). Zusaetzlich gezielte Python-Tests fuer
  `_is_ams_ht_slot()` (Einheit-ID 128/129 -> True, 0/1/2/3 -> False,
  nicht auswertbarer Slot-String -> False) und `_find_matching_tray()`
  mit `include_ht=False/True` gegen eine simulierte AMS-2-Pro+AMS-HT-
  Konfiguration (HT-Fach wird bei `include_ht=False` nie vorgeschlagen,
  aber bei `include_ht=True` korrekt gefunden) - alle bestanden. Der
  neue Diagnose-Mechanismus selbst (`_log_foreign_project_file_command`)
  konnte nur isoliert mit einem simulierten Kommando-Payload getestet
  werden (loggt korrekt bei `command=="project_file"`, bleibt still bei
  `"pushall"` und anderen Kommandos) - ein Test mit einem ECHTEN,
  gleichzeitig verbundenen Bambu-Studio-Client ist nur beim Nutzer
  selbst moeglich.

  **Auch korrigiert:** der in v2.2.18 uebersehene zweite Fundort
  derselben "Bambu Handy App"-Falschangabe zur Developer-Mode-
  Aktivierung - diesmal in einem Code-Kommentar bei `send_print()`
  (nicht in der README, dort war v2.2.18 bereits vollstaendig).

- **v2.2.21 (MK6, zwei Anliegen: konfigurierbares Verlaufslimit +
  AMS-HT-Fix mit jetzt verifizierten Daten):**

  **1. Verlaufslimit ueber config.json.** Nutzer wollte die maximale
  Anzahl der je Drucker im Verlauf aufbewahrten Druckauftraege (bisher
  fest `PRINT_HISTORY_MAX_JOBS = 30`) ueber `config.json` einstellbar
  machen koennen (Zahl oder unendlich). Umgesetzt:
  - `PRINT_HISTORY_MAX_JOBS` nach ganz oben vorgezogen (vor
    `DEFAULT_CONFIG`, das jetzt direkt darauf verweist statt den Wert 30
    ein zweites Mal hart zu codieren).
  - Neues Feld `"history_max_jobs"` in `DEFAULT_CONFIG`/`config.example.json`
    (Standardwert 30, unveraendertes Verhalten fuer alle bestehenden
    Installationen ohne dieses Feld).
  - Neue Funktion `_resolve_history_max_jobs(raw_value)`: akzeptiert
    eine positive Ganzzahl (= Limit), `0`, `null` oder den Text
    `"unendlich"` (Gross-/Kleinschreibung egal, = kein Limit, intern als
    `None` repraesentiert), faellt bei jedem anderen Wert (negative
    Zahl, sonstiger Text, Kommazahl, ...) defensiv auf den Standardwert
    30 zurueck und loggt das EINMALIG beim Start (`[MK6] Warnung: ...`),
    damit ein Tippfehler in `config.json` auffaellt statt still
    ignoriert zu werden.
  - `PrintHistoryStore.__init__()` bekommt jetzt `max_jobs_per_printer`
    als Parameter (Default weiterhin `PRINT_HISTORY_MAX_JOBS` fuer
    direkte Testbarkeit ohne Config), `DashboardApp.__init__()` uebergibt
    `_resolve_history_max_jobs(self.cfg.get("history_max_jobs"))`.
  - **Wichtiger interner Stolperstein, der VOR dem Ausliefern aufgefallen
    ist:** `add_entry()` schnitt die Liste bisher per
    `entries[self.MAX_JOBS_PER_PRINTER:]`/`entries[:self.MAX_JOBS_PER_PRINTER]`
    zu. Mit `None` als Limit haette `entries[None:]` in Python NICHT
    "nichts", sondern "die GESAMTE Liste" ergeben (Python wertet
    `liste[None:]` identisch zu `liste[:]`) - das haette bei "unendlich"
    jeden einzelnen Verlaufseintrag faelschlich als "zu entfernen"
    markiert und seine Dateien geloescht, obwohl der Index sie behalten
    sollte. Deshalb jetzt ein expliziter `if self.max_jobs_per_printer
    is None: removed = []`-Zweig statt der reinen Slice-Syntax.
  - README Abschnitt 3 und `config.example.json` entsprechend ergaenzt.
  - Betrifft bewusst NUR den Verlauf (`PrintHistoryStore`), nicht die
    Warteschlange (`PrintQueueStore`) - die hat ohnehin kein Limit, ihre
    Groesse ergibt sich allein aus tatsaechlich wartenden Auftraegen.

  **2. AMS-HT-Fix mit verifizierten Daten (loest die in v2.2.20
  offengelassene Einschraenkung ab).** Der in v2.2.20 eingebaute
  Diagnose-Mechanismus hat funktioniert: der Nutzer druckte regulaer
  ueber Bambu Studio auf dem H2D Pro (AMS 2 Pro + AMS HT) und schickte
  die `[MK6-DIAG]`-Konsolenausgabe. Der eingefangene, ECHTE
  `project_file`-Befehl zeigt:
  ```
  "ams_mapping": [1, -1, -1, ..., -1, 128]   (Position 0 = AMS-2-Pro-Fach
                                               1, Position 16 = AMS-HT-Fach)
  "ams_mapping2": [
    {"ams_id": 0,   "slot_id": 1},            (dieselbe Position 0)
    {"ams_id": 255, "slot_id": 255} * 15,      (ungenutzte Positionen)
    {"ams_id": 128, "slot_id": 0}              (dieselbe Position 16: AMS HT)
  ]
  ```
  Zwei neue, jetzt BEWIESENE (nicht mehr vermutete) Fakten:
  - Der flache `"ams_mapping"`-Wert fuer ein AMS-HT-Fach ist schlicht
    die rohe Geraete-ID (**128**, OHNE Multiplikation mit 4) - waehrend
    reguläre Einheiten weiterhin der alten `Einheit*4+Fach`-Formel folgen
    (bestaetigt: Einheit 0, Fach 1 -> Wert 1).
  - Bambu Studio sendet beim H2D Pro ZUSAETZLICH ein paralleles Feld
    `"ams_mapping2"`: ein Array von `{"ams_id", "slot_id"}`-Paaren, EIN
    Eintrag pro Filament-Position (parallel zu `"ams_mapping"`), mit dem
    Platzhalter `{"ams_id": 255, "slot_id": 255}` fuer nicht benoetigte
    Positionen (ANDERE Konvention als das `-1` von `"ams_mapping"`!).
    Vermutlich noetig, damit die Firmware bei Druckern mit MEHREREN
    physischen Duesen (H2D/H2D Pro) weiss, welcher Duese ein Filament
    zugeordnet ist - ob/wie das bei den vermutlich einduesigen H2S/H2C
    gebraucht wird, ist NICHT verifiziert.

  Umgesetzt:
  - `_slot_to_flat_index()`: Einheit-ID >= 128 -> Rueckgabe `unit + tray`
    (kein `*4` mehr), sonst unveraendert `unit*4+tray`.
  - Neue Funktion `_flat_index_to_ams_pair(flat_index)`: rein
    mechanische Umkehrung der obigen Formel (KEINE neue Vermutung) -
    liefert `(ams_id, slot_id)` fuer einen gueltigen flachen Index, oder
    `None` fuer "kein Fach" (-1).
  - `_request_print()`: baut jetzt zusaetzlich `"ams_mapping2"` aus dem
    vorhandenen `"ams_mapping"` (per `_flat_index_to_ams_pair()`), aber
    NUR wenn `bambu_family == "h2"` (H2S/H2D/H2D Pro/H2C) - bewusst NICHT
    fuer x1/a1/p1/p2/x2 gesetzt, um das dort seit MK5 bestaetigt
    funktionierende Verhalten nicht anzutasten; fuer diese Familien lag
    ohnehin kein Beweis vor, dass sie dieses Feld kennen oder brauchen.
  - Die in v2.2.20 eingefuehrte Ausschluss-/Warnlogik fuer AMS-HT-Faecher
    (`unsupported_ht`/`ht_excluded`-Felder, `include_ht`-Parameter bei
    `_find_matching_tray()`, das deaktivierte Dropdown-Element im
    Frontend) wurde vollstaendig zurueckgebaut - AMS-HT-Faecher werden
    wieder ganz normal wie jedes andere Fach automatisch vorgeschlagen
    UND manuell waehlbar.
  - Der Diagnose-Mechanismus selbst (`_log_foreign_project_file_command()`,
    Request-Topic-Abonnement) BLEIBT bestehen - weiterhin nuetzlich fuer
    kuenftige, aehnlich unklare Protokollfragen.
  - README Abschnitt 4 aktualisiert: Einschraenkung aufgehoben, AMS HT
    als vollstaendig unterstuetzt beschrieben.

  Getestet: `py_compile app.py`. Gezielte Python-Tests: `_slot_to_flat_index()`
  liefert fuer `"128-0"` jetzt 128 (vorher 512) und fuer `"0-1"`
  weiterhin 1; `_flat_index_to_ams_pair()` liefert fuer 128 `(128, 0)`,
  fuer 1 `(0, 1)` und fuer -1 `None`; End-to-End-Test von `_request_print()`
  mit einer simulierten AMS-2-Pro+AMS-HT-Konfiguration auf einem
  `bambu_family="h2"`-Drucker zeigt im gesendeten Payload exakt dieselbe
  Struktur wie der eingefangene, echte Bambu-Studio-Befehl (gleiche
  `ams_mapping`-Werte UND gleiche `ams_mapping2`-Paare); derselbe Test
  mit `bambu_family="x1"` zeigt: `ams_mapping` wie gehabt, aber KEIN
  `ams_mapping2`-Feld im Payload (bestaetigt die Familien-Beschraenkung).
  `node --check` auf dem extrahierten `<script>`-Block, Flask-Smoke-Test
  (Version 2.2.21) - alle bestanden.

  **Drittes Anliegen in derselben Nachricht (recherchiert, NICHT
  umgesetzt): Kamera funktioniert bei Ultimaker und A1 problemlos, bei
  X1 und H2 gar nicht.** Root Cause per Recherche gefunden (siehe
  ClusterM/open-bamboo-networking Issue #105 sowie printerhive.com-
  Dokumentation, beide unabhaengig zum selben Ergebnis): Bambu-Drucker
  nutzen je nach Modellreihe DREI VERSCHIEDENE, inkompatible lokale
  Kamera-Protokolle, nicht eines fuer alle:
  - **A1/A1 Mini:** rohes MJPEG ueber TLS auf Port 6000 - genau das, was
    `bambu_mjpeg_generator()` aktuell implementiert. Deshalb funktioniert
    nur diese Familie.
  - **X1(C/E)/P1(P/S)/P2S:** **RTSPS** auf Port 322 (NICHT Port 6000) -
    zusaetzlich muss am Drucker separat zum "Developer Mode" noch die
    Einstellung **"LAN Only Liveview"** aktiviert werden (schaltet das
    MQTT-Statusfeld `ipcam.rtsp_url` von `"disable"` auf eine echte
    `rtsps://...`-Adresse um). Unser Code versucht aktuell IMMER Port
    6000 mit dem A1-Protokoll - bei dieser Familie laeuft das ins Leere
    bzw. liefert Muell ("JPEG magic mismatch" laut dortigem Issue).
  - **H2S/H2D/H2D Pro/H2C (und X2D):** ein neues, von Bambu NICHT
    offiziell dokumentiertes Protokoll namens **"BRTC"** - das bestaetigt
    sich uebrigens auch im v2.2.20-Diagnose-Mitschnitt oben: die
    `"url"` im echten `project_file`-Befehl lautet `"brtc://emmc/..."`,
    nicht `"ftp:///..."` wie bisher angenommen/gesendet (separate
    Beobachtung, siehe unten). Die Rohdaten-Framing von BRTC ist laut
    dem GitHub-Issue nur in Ansaetzen reverse-engineered (ein
    Ablehnungspaket wurde dokumentiert, ein funktionierender Frame-
    Mitschnitt bisher nicht) - eine Implementierung waere derzeit
    zwangslaeufig Raten, was die Projekt-Konvention ausdruecklich
    ausschliesst.

  Konsequenz/Vorschlag (dem Nutzer vorgelegt, Entscheidung noch
  ausstehend): X1/P1/P2S waere ueber FFmpeg (RTSPS -> MJPEG-
  Transcoding fuer den Browser) technisch sauber loesbar, braucht aber
  FFmpeg als NEUE Build-/Laufzeit-Abhaengigkeit (bei PyInstaller fuer
  Windows UND macOS mitzubundlen - vergleichbares Abwaegungsthema wie
  der im September verworfene eingebettete MQTT-Broker) sowie die
  manuelle Aktivierung von "LAN Only Liveview" an jedem betroffenen
  Drucker. H2-Serie (BRTC) ist aktuell NICHT seriös umsetzbar, ohne das
  Protokoll zu raten.

  **Separat notiert, noch zu pruefen:** der oben eingefangene echte
  H2D-Pro-Befehl verwendet `"url": "brtc://emmc/<datei>"` fuer den
  Speicherort, waehrend unser Code fuer die "h2"-Familie bisher
  `"ftp:///<datei>"` sendet (siehe `_request_print()`, Kommentar zu
  v2.2.10). Der aktuell bei diesem Nutzer bestaetigt funktionierende
  Druckstart (dieselbe Diagnose-Session) legt nahe, dass `"ftp:///..."`
  trotzdem akzeptiert wird (sonst waere der Druck gar nicht erst
  gestartet) - mittel-/langfristig waere aber zu pruefen, ob
  `"brtc://emmc/..."` das eigentlich "korrekte", von Bambu Studio selbst
  verwendete Schema fuer H2-Geraete ist und `"ftp:///..."` nur ein
  (zufaellig noch funktionierender) Alias. Keine Aenderung in v2.2.21,
  nur dokumentiert fuer eine kuenftige Session.

- **v2.2.22 (MK6): Kameraproblem X1/H2 geloest - FFmpeg/RTSPS fuer
  X1/P1/P2/H2/X2, automatisch per GitHub Actions mitgebaut.** Nutzer
  meldete: Kamera funktioniert bei Ultimaker und A1 problemlos, bei X1
  und H2 gar nicht. Recherche (siehe v2.2.21-Eintrag oben fuer den
  ersten, noch unvollstaendigen Stand) ergab zunaechst drei vermeintlich
  verschiedene Protokolle je Familie - bei der Umsetzung dieser Version
  wurde das praezisiert und dabei eine fruehere, ZU KURZ GEGRIFFENE
  Annahme korrigiert:

  **KORREKTUR der v2.2.21-Einschaetzung:** die vermutete eigene,
  undokumentierte "BRTC"-Kameraprotokoll fuer die H2-Serie beruhte auf
  einer Verwechslung. Das im v2.2.20/21-Diagnose-Mitschnitt beobachtete
  `"url": "brtc://emmc/..."` ist ein DATEISPEICHER-Schema im
  project_file-Druckstart-Kommando, hat mit dem Kamera-Stream nichts zu
  tun. Fuer die Kamera selbst bestaetigt der Bambu-Forum-Thread "H2C RTSP
  for Camera?" ausdruecklich, dass ein Nutzer nach Aktivieren der
  Druckereinstellung "LAN Only Liveview" (separat vom vollen LAN-Only-
  Modus) erfolgreich per RTSPS auf einen H2C zugegriffen hat - identisch
  zum bereits fuer X1/P1 bekannten Mechanismus. Ebenso bestaetigt der
  Bambu-Forum-Thread "P2S: Lan Only Liveview while in Cloud Mode?" diese
  Einstellung fuer die P2-Serie. **Alle Bambu-Familien ausser A1 nutzen
  also denselben RTSPS-Mechanismus fuer die Kamera** - es gibt keine
  dritte, unloesbare Protokollvariante.

  **Verifizierte technische Eckpunkte (mehrere unabhaengige, sich
  gegenseitig bestaetigende Quellen, keine geratenen Werte):**
  - Stream-URL: `rtsps://bblp:<access_code>@<ip>:322/streaming/live/1`
    (Benutzername "bblp" + Access Code als Passwort, wie beim
    bestehenden MJPEG-Port-6000-Protokoll und beim FTPS-Upload) - per
    ffplay von einem Nutzer im Bambu-Forum-Thread "How to access camera
    on LAN ?(firmware 01.06+)" bestaetigt, identisch in der
    Referenzimplementierung "bambustudio_mcp" (camera/stream.py).
  - MQTT-Statusfeld `print.ipcam.rtsp_url`: woertlicher String
    `"disable"`, solange "LAN Only Liveview" am Drucker nicht aktiviert
    ist (exakt so ausgewertet in der aktiv gepflegten Home-Assistant-
    Integration greghesp/ha-bambulab, pybambu/models.py: "if
    self.rtsp_url == 'disable': ..."); sonst eine echte RTSPS-URL.
  - `-rtsp_transport tcp` als FFmpeg-Option ausdruecklich empfohlen (u. a.
    im genannten H2C-Thread: "ffplay with TCP transport successfully
    connected") - UDP scheitert oefter an lokalen Firewalls/NAT.
  - FFmpeg-TLS-Zertifikatspruefung fuer RTSPS: mehrere Nutzerberichte
    (ffplay/ffmpeg ohne jede Sonderbehandlung erfolgreich gegen das
    selbstsignierte Zertifikat der Drucker verbunden) zeigen, dass kein
    spezielles "TLS ueberspringen"-Flag noetig ist - bewusst KEIN
    Flag gesetzt, um keine (zum Implementierungszeitpunkt erst seit
    Mitte 2025 in FFmpeg ueberhaupt existierende) TLS-Option zu
    erzwingen, die je nach mitgelieferter FFmpeg-Version gar nicht
    existiert.
  - Eingabe-Codec des Streams (H.264/H.265/bereits MJPEG) ist oeffentlich
    nicht dokumentiert UND fuer die Umsetzung nicht relevant: FFmpeg
    erkennt/dekodiert jeden Eingabe-Codec automatisch, die Ausgabe wird
    in jedem Fall explizit nach MJPEG neu kodiert (`-c:v mjpeg`).

  **Umsetzung:**
  - Neue Konstante `BAMBU_RTSPS_CAMERA_FAMILIES = {"x1","p1","p2","h2","x2"}`
    (alles ausser "a1", das weiterhin `bambu_mjpeg_generator()`/Port 6000
    nutzt, seit MK5 bestaetigt funktionierend).
  - `_apply_print_report()`: wertet jetzt zusaetzlich `print.ipcam.rtsp_url`
    aus und haelt ihn in `self.status["ipcam_rtsp_url"]` nach (wie bei
    anderen optionalen Feldern NUR bei Vorhandensein im jeweiligen
    Report uebernommen, da "ipcam" typischerweise nur in vollen
    "pushall"-Antworten steckt, nicht in jedem Teil-Update).
  - Neue Funktion `_find_ffmpeg_binary()` (Pendant zu
    `_find_ftps_upload_helper()`): sucht zuerst `ffmpeg(.exe)` neben der
    Haupt-exe, faellt im Entwicklungsbetrieb (kein PyInstaller-Build) auf
    eine ueber PATH erreichbare Installation zurueck.
  - Neue Funktion `bambu_rtsp_mjpeg_generator(ip, access_code,
    ffmpeg_path)`: startet FFmpeg als Subprozess
    (`-rtsp_transport tcp -i rtsps://bblp:<code>@<ip>:322/streaming/live/1
    -an -c:v mjpeg -q:v 5 -r 10 -f mpjpeg -`) und reicht dessen rohe
    Standardausgabe 1:1 als Flask-Response durch - FFmpegs eingebauter
    "mpjpeg"-Muxer erzeugt bereits einen fertigen
    "multipart/x-mixed-replace"-Bytestrom mit fest codiertem Boundary-
    String "ffserver" (libavformat/mpjpeg.c), eigenes Frame-Parsing wie
    bei `bambu_mjpeg_generator()` ist dafuer nicht noetig. Im
    `finally`-Block wird der FFmpeg-Subprozess beim Schliessen der
    Browser-Verbindung zuverlaessig beendet (verhindert verwaiste
    RTSPS-Verbindungen zum Drucker).
  - `/camera/<printer_id>`: fuer `bambu_family` in
    `BAMBU_RTSPS_CAMERA_FAMILIES` wird vor dem Start klar unterschieden:
    `ipcam_rtsp_url == "disable"` -> 409 mit Hinweis auf "LAN Only
    Liveview"; `None` (noch kein Report empfangen) -> 503 mit Hinweis
    auf kurz warten; `_find_ffmpeg_binary()` liefert `None` -> 500 mit
    Hinweis auf fehlendes FFmpeg; sonst `bambu_rtsp_mjpeg_generator()`.
    A1 bleibt unveraendert auf `bambu_mjpeg_generator()`.
  - Frontend (`openCam()`/`closeCam()`): bei einem Ladefehler des
    Kamera-`<img>` (die obigen Fehlerfaelle liefern kurzen Klartext statt
    eines Bildes) wird derselbe Pfad zusaetzlich per `fetch()` als Text
    abgerufen und die konkrete Fehlermeldung in einem neuen Textfeld im
    Kamera-Fenster angezeigt, statt nur ein kaputtes Bild-Icon zu zeigen.

  **GitHub-Actions-Workflow (`build-exe.yml`):** FFmpeg wird bei jedem
  Build automatisch besorgt und neben `DruckerDashboard.exe`/
  `FtpsUploadHelper.exe` ins Zip gelegt - kein manueller Nutzer-Schritt:
  - Windows: aktuelles Release von `GyanD/codexffmpeg` (GitHub-Spiegel
    der etablierten gyan.dev-Windows-Builds) ueber die GitHub-REST-API
    abgefragt (Asset-Name enthaelt die FFmpeg-Versionsnummer und aendert
    sich bei jedem FFmpeg-Release, deshalb bewusst zur Laufzeit ermittelt
    statt fest eingetragen), `ffmpeg.exe` nach dem Entpacken per Suche
    (nicht per angenommenem Pfad) gefunden.
  - macOS: stabile, versionsunabhaengige Download-API-URL von
    `evermeet.cx/ffmpeg` (`.../ffmpeg/getrelease/zip`).
    **Einschraenkung:** evermeet.cx bietet laut eigener Aussage
    ausdruecklich KEINE native Apple-Silicon(arm64)-Variante, nur Intel
    (x86_64) - obwohl der `macos-14`-Build-Runner selbst natives arm64
    ist. Der Build-Runner fuehrt das heruntergeladene FFmpeg nicht aus
    (bettet es nur ein), das ist unproblematisch; auf dem Mac des Nutzers
    laeuft dieses x86_64-FFmpeg dann unter Rosetta 2 (von macOS bei
    Bedarf automatisch zur Installation angeboten, meist einmalig und
    transparent) - als bewusster, dem Nutzer kommunizierter Kompromiss
    akzeptiert (vergleichbare Abwaegung wie beim im September 2026
    verworfenen eingebetteten MQTT-Broker).

  README Abschnitte 0/1/2/6 aktualisiert (Zip-Inhalt jetzt drei Dateien,
  "LAN Only Liveview"-Voraussetzung je Familie, FFmpeg-Fallback im
  Entwicklungsbetrieb, Grenzen-Abschnitt).

  Getestet: `py_compile app.py`; `node --check` auf dem extrahierten
  `<script>`-Block; Flask-Smoke-Test (Version 2.2.22); gezielte Tests fuer
  `_find_ffmpeg_binary()` (neben der exe gefunden / weder exe noch PATH
  -> None); End-to-End-Tests von `/camera/<printer_id>` ueber den Flask-
  Testclient mit einer simulierten `PrinterConnection` fuer alle vier
  Faelle (ipcam_rtsp_url `"disable"` -> 409 mit Hinweistext, `None` ->
  503, gesetzt aber FFmpeg fehlt -> 500 mit Hinweistext, A1 unveraendert
  weiterhin ueber `bambu_mjpeg_generator()` - mit einem Fake-Generator
  getestet, um den echten 5-Sekunden-Netzwerk-Timeout bei einer
  Fantasie-IP zu vermeiden); Quellcode-Abgleich von RTSPS-URL-Format,
  FFmpeg-Kommandozeile und Boundary-String-Konsistenz zwischen FFmpegs
  mpjpeg-Muxer und dem gesetzten Flask-Response-Mimetype. Der GitHub-
  Actions-Workflow selbst (FFmpeg-Download/-Einbettung) konnte in dieser
  Umgebung nicht end-to-end getestet werden (kein GitHub-Actions-Runner
  verfuegbar) - die einzelnen Bausteine (API-Antwortformat/Asset-
  Benennung von GyanD/codexffmpeg, stabile Download-URL von evermeet.cx)
  wurden aber gegen die jeweilige Live-Quelle verifiziert, nicht geraten.

- **v2.2.23 (MK6): RTSPS-Kamera (v2.2.22) haengt bei X1E/H2D Pro trotz
  aktivierter "LAN Only Liveview" - kein Bild, kein Fehler.** Nutzer
  testete v2.2.22 auf echter Hardware (X1E, H2D Pro, "LAN Only
  Liveview" nachweislich aktiviert) und meldete: Kamera-Fenster laedt
  dauerhaft, weder Bild noch Fehlermeldung - auch nach laengerem Warten.

  Das Fehlen JEDER Reaktion (keiner der vier in v2.2.22 eingebauten
  klaren Fehlerfaelle - 409/503/500 - griff) zeigt: die Pruefungen VOR
  dem FFmpeg-Start liefen alle unauffaellig durch (ipcam_rtsp_url war
  weder "disable" noch None, FFmpeg wurde gefunden) - der eigentliche
  FFmpeg-Subprozess selbst blieb haengen, OHNE jemals Daten ODER ein
  Prozessende zu liefern. Mangels Fehlermeldung aus der Server-Konsole
  (stderr des Subprozesses wurde bisher mit stderr=PIPE erzeugt, aber
  NIE gelesen) war die exakte Ursache zu diesem Zeitpunkt NICHT
  feststellbar - zwei unabhaengige, beide plausible Erklaerungen kommen
  in Frage und wurden BEIDE behoben, statt eine zu raten:

  1. **Bekanntes, ursachenunabhaengiges Python-subprocess-Problem:** wird
     `stderr=subprocess.PIPE` gesetzt, aber nie gelesen, kann der
     Betriebssystem-interne Pipe-Puffer volllaufen (typischerweise schon
     bei wenigen zehn KB) - FFmpeg blockiert dann beim naechsten
     Schreibversuch nach stderr UNBEGRENZT. Das allein erzeugt exakt das
     beschriebene Bild ("haengt fuer immer, kein Fehler"), unabhaengig
     davon, ob die RTSPS-Verbindung selbst ueberhaupt ein Problem hatte.
  2. **Fehlender Verbindungs-Timeout:** ohne explizites Zeitlimit kann
     FFmpeg bei einer RTSPS-Verbindung, die aus irgendeinem Grund nicht
     zustande kommt (TLS-Handshake haengt, Drucker antwortet nicht wie
     erwartet, o.ae.), ebenfalls unbegrenzt warten, statt mit einem
     auswertbaren Fehler abzubrechen.

  **Umsetzung (beide Punkte, keine Vermutung ueber die eigentliche
  Protokollursache noetig):**
  - Neue Funktion `_drain_ffmpeg_stderr(proc, ip)`: liest die
    Standardfehlerausgabe des FFmpeg-Subprozesses fortlaufend in einem
    eigenen Daemon-Thread und gibt jede Zeile sofort auf der Server-
    Konsole aus (Praefix `[MK6-FFMPEG]`) - behebt den moeglichen
    Deadlock UND liefert ab sofort echte Diagnosedaten, falls das
    Problem (teilweise) am RTSPS-Protokoll selbst liegt.
  - `bambu_rtsp_mjpeg_generator()`: startet diesen Thread direkt nach
    dem FFmpeg-Start; neue FFmpeg-Option `-timeout 15000000` (15
    Sekunden, in Mikrosekunden - Socket-I/O-Timeout fuer Verbindungsaufbau
    UND Lesen beim RTSP-Demuxer). Der Optionsname "timeout" ist bewusst
    gewaehlt statt des aelteren "stimeout": laut FFmpeg-Aenderungshistorie
    (avformat/rtsp: "Remove deprecated old options, rename
    stimeout->timeout", FFmpeg 4.4, 2021) wurde "stimeout" seitdem
    ENTFERNT, nicht nur umbenannt - ein aktueller, ueber GyanD/codexffmpeg
    bezogener FFmpeg-Build (siehe build-exe.yml) kennt nur noch den neuen
    Namen.
  - Getestet (ohne echte Druckerhardware, da hier nicht verfuegbar):
    Quellcode-Abgleich der neuen Timeout-Option; gezielter Test mit
    einem Fake-FFmpeg-Skript, das 5000 Zeilen auf stderr schreibt (bei
    weitem genug, um den OS-Pipe-Puffer zu fuellen) UND Daten auf
    stdout liefert - OHNE den Drain-Thread waere das mit hoher
    Wahrscheinlichkeit haengen geblieben, MIT Thread laeuft der
    Generator in 0,03s durch und liefert die Daten korrekt.
  - **Was NICHT getan wurde:** keine Aenderung an der RTSPS-URL selbst
    (`rtsps://bblp:<code>@<ip>:322/streaming/live/1`) oder an sonstigen
    FFmpeg-Optionen, da ohne die jetzt verfuegbare echte Fehlerausgabe
    aus der Server-Konsole unklar ist, ob/welches weitere Problem dort
    noch vorliegt - das waere Raten. Der Nutzer wurde gebeten, nach
    einem erneuten Versuch die `[MK6-FFMPEG]`-Zeilen aus der Server-
    Konsole mitzuteilen, falls das Kamera-Fenster weiterhin nicht
    funktioniert (jetzt entweder mit konkretem Fehlertext oder nach
    spaetestens ~15s mit einem auswertbaren Timeout-Fehler statt
    unbegrenztem Haengen).

- **v2.2.24 (MK6): tatsaechliche Ursache des Kamera-Haengers gefunden
  und behoben - "-tls_verify 0" gegen das selbstsignierte Druckerzertifikat.**
  Der in v2.2.23 eingebaute `[MK6-FFMPEG]`-Mitschnitt lieferte den
  Nutzer-Mitschnitt von ECHTER X1E- UND H2D-Pro-Hardware (beide mit
  aktivierter "LAN Only Liveview") und zeigte exakt dieselbe Fehlerkette
  bei beiden Geraeten:
  ```
  [tls] Peer certificate failed verification
  [in#0] Error opening input: I/O error
  Error opening input file rtsps://bblp:...@...:322/streaming/live/1.
  Error opening input files: I/O error
  ```

  **Root Cause (verifiziert, nicht geraten):** FFmpeg 9.0 - das ueber
  `GyanD/codexffmpeg` bezogene, zum Implementierungszeitpunkt von
  v2.2.22 aktuelle Release (siehe build-exe.yml) - hat den Standardwert
  der Option `tls_verify` von `0` (nicht pruefen) auf `1` (pruefen)
  umgestellt (siehe u. a. den Fachartikel "FFmpeg 9.0 defaults
  tls_verify to 1", lilting.ch). Die Bambu-Drucker verwenden fuer ihren
  RTSPS-Kamera-Stream - wie bereits beim bestehenden MJPEG-Port-6000-
  Protokoll (`ssl._create_unverified_context()`) und beim FTPS-Datei-
  Upload - ein SELBSTSIGNIERTES Zertifikat, das die seit FFmpeg 9.0
  standardmaessig aktive Pruefung folgerichtig ablehnt. Die Forum-
  Berichte, auf die sich die urspruengliche v2.2.22-Umsetzung stuetzte
  (erfolgreiche RTSPS-Verbindung per ffplay ohne Sonderbehandlung),
  stammten erkennbar von AELTEREN FFmpeg-Versionen (vor diesem
  Standardwert-Wechsel) - zum Zeitpunkt dieser Berichte gab es das
  Problem schlicht noch nicht.

  **Umsetzung:** neue FFmpeg-Option `-tls_verify 0` in der Kommandozeile
  von `bambu_rtsp_mjpeg_generator()` (vor `-i`, wie von der Projekt-
  Dokumentation zu dieser 2025 neu hinzugefuegten RTSP-TLS-Option
  verlangt) - deaktiviert die Zertifikatspruefung wieder explizit,
  konsistent mit der bereits an anderer Stelle in diesem Projekt
  etablierten Begruendung (Drucker im eigenen LAN, kein oeffentliches
  Zertifikat zu erwarten).

  Getestet: `py_compile app.py`, `node --check`, Flask-Smoke-Test
  (Version 2.2.24), Quellcode-Abgleich der neuen Option. Ein End-to-
  Ende-Test gegen echte Druckerhardware war in dieser Umgebung nicht
  moeglich - die Korrektur beruht auf der vom Nutzer gelieferten, echten
  FFmpeg-Fehlermeldung (identisch auf zwei unterschiedlichen Geraeten:
  X1E und H2D Pro) und einer extern dokumentierten, bekannten FFmpeg-
  Verhaltensaenderung, nicht auf einer Vermutung. Der Nutzer wurde
  gebeten, nach dieser Version erneut zu testen und bei weiterhin
  bestehenden Problemen wieder die `[MK6-FFMPEG]`-Konsolenausgabe zu
  teilen.

- **v2.2.25 (MK6): weiterhin keine Anzeige nach v2.2.24 - diesmal aber
  OHNE JEDE `[MK6-FFMPEG]`-Zeile.** Nutzer testete erneut (X1E, H2D
  Pro) und lieferte die Konsolenausgabe: nur die normalen Flask/
  Werkzeug-Zugriffsprotokoll-Zeilen (`GET /camera/... 200`), KEINE
  einzige `[MK6-FFMPEG]`-Zeile - weder die neue Start-Meldung aus
  v2.2.23 noch eine Fehlermeldung.

  **Diagnostische Einordnung (noch keine abschliessende Loesung,
  bewusst keine weitere Vermutung ueber das RTSPS-Protokoll selbst):**
  das voellige Fehlen JEDER `[MK6-FFMPEG]`-Zeile bedeutet, dass entweder
  (a) bereits der Start des FFmpeg-Subprozesses selbst haengt (ein
  `subprocess.Popen()`-Aufruf, der nie zurueckkehrt, ist in Python
  durchaus moeglich, u. a. wenn eine frisch heruntergeladene, unsignierte
  exe beim allerersten Ausfuehren von Antivirus-Software/Windows
  Defender einer Echtzeitpruefung unterzogen wird, die den Prozessstart
  faktisch verzoegert oder haengen laesst - siehe die identische,
  bereits dokumentierte Problematik bei `FtpsUploadHelper.exe` weiter
  oben in dieser Datei), oder (b) ein weiterer, hier bislang
  unbekannter Fehler VOR der ersten geloggten Zeile auftrat. Da der
  Code bisher ERST NACH dem Start von FFmpeg ueberhaupt etwas loggte,
  liess sich zwischen beiden Faellen nicht unterscheiden.

  **Zusaetzlich identifizierter, unabhaengig vom obigen Verdacht echter
  Code-Fehler (jetzt ebenfalls behoben):** ein Python-Generator fuehrt
  seinen Funktionskoerper nicht beim Aufruf aus, sondern erst bei der
  ERSTEN Iteration. Bei einer Flask-Streaming-Response (wie
  `bambu_rtsp_mjpeg_generator()`) geschieht diese erste Iteration ERST
  beim Senden des Response-Bodys - zu diesem Zeitpunkt sind Status
  (200) und Header laengst an den Browser verschickt. Das umgebende
  `try/except` in `/camera/<printer_id>` (`except Exception as e:
  return f"Kamera nicht erreichbar: {e}", 502`) konnte einen Fehler
  INNERHALB des Generators (z. B. ein fehlschlagendes `Popen()`, ein
  Lesefehler) deshalb NIE abfangen - er wurde bisher entweder komplett
  verschluckt oder hoechstens als unformatierter Python-Traceback auf
  der Konsole sichtbar, nie als die eigentlich vorgesehene klare
  Fehlermeldung im Kamera-Fenster. Diese Einschraenkung besteht
  identisch auch beim unveraenderten, seit MK5 bestehenden
  `bambu_mjpeg_generator()` (A1-Kamera) - dort bisher nie aufgefallen,
  weil dieser Pfad in der Praxis zuverlaessig funktioniert.

  **Umsetzung (rein diagnostisch, keine weitere Protokoll-Vermutung):**
  - Neue Logzeile UNMITTELBAR vor `subprocess.Popen()`
    ("Starte FFmpeg-Prozess...") UND unmittelbar danach ("FFmpeg-Prozess
    gestartet (PID ...)") - damit naechstes Mal eindeutig erkennbar ist,
    ob der Start selbst haengt (nur die erste Zeile erscheint) oder
    FFmpeg zwar startet, aber danach nichts mehr liefert (beide Zeilen
    erscheinen, aber keine Daten/kein Fehler folgen).
  - `subprocess.Popen()` jetzt in einem eigenen `try/except`: ein
    Fehlschlagen beim Start (z. B. ungueltige/korrupte exe) wird jetzt
    MIT voller Fehlermeldung und dem verwendeten Pfad geloggt, der
    Generator endet danach sauber (keine Daten, kein Haengen) statt den
    Fehler unbehandelt zu werfen.
  - Die Lese-Schleife selbst steht jetzt ebenfalls in einem
    `try/except`, das jeden Fehler waehrend des Streamens klar loggt;
    zusaetzlich wird beim regulaeren Streamende der tatsaechliche
    FFmpeg-Exitcode mitgeloggt (haette in v2.2.22-24 sofort gezeigt,
    OB und mit welchem Code FFmpeg sich beendet, statt stillschweigend
    aufzuhoeren).

  **An den Nutzer:** bitte folgende drei Dinge pruefen/mitteilen, um
  zwischen den beiden oben genannten Erklaerungen zu unterscheiden,
  statt dass hier weiter geraten wird:
  1. Erscheint nach dieser Version MINDESTENS die Zeile "Starte
     FFmpeg-Prozess..." in der Konsole? Wenn selbst die fehlt, liegt das
     Problem bereits VOR `bambu_rtsp_mjpeg_generator()` (z. B. in der
     Drucker-Status-Abfrage) - bitte dann den GESAMTEN Konsolen-
     Ausschnitt (nicht nur nach "[MK6-FFMPEG]" gefiltert) schicken.
  2. Falls die Start-Zeile erscheint, aber "FFmpeg-Prozess gestartet
     (PID ...)" NICHT folgt (auch nach laengerem Warten): Verdacht (a)
     bestaetigt sich (Antivirus/Windows Defender blockiert/verzoegert
     den Prozessstart) - bitte den Windows-Sicherheitsverlauf (Windows-
     Sicherheit -> Viren- & Bedrohungsschutz -> Schutzverlauf) auf
     einen Eintrag zu `ffmpeg.exe` pruefen, und/oder `ffmpeg.exe` direkt
     per Doppelklick/Terminal im selben Ordner wie `DruckerDashboard.exe`
     manuell starten (z. B. `ffmpeg -version`), um zu sehen, ob das
     Betriebssystem/die Sicherheitssoftware dabei eingreift.
  3. Falls beide Zeilen erscheinen: der naechste Teil der Ausgabe (PID,
     ggf. `[MK6-FFMPEG]`-Fehlerzeilen von FFmpeg selbst, oder der
     Exitcode beim Streamende) zeigt dann hoffentlich die naechste
     Stufe des eigentlichen Problems.

  Getestet: `py_compile app.py`, `node --check`, Flask-Smoke-Test
  (Version 2.2.25); gezielte Tests fuer `bambu_rtsp_mjpeg_generator()`:
  ungueltiger FFmpeg-Pfad -> Popen-Fehler wird geloggt, Generator endet
  sofort (< 1ms) statt zu haengen/zu crashen; funktionierendes Fake-
  FFmpeg-Skript -> Start-/Ende-Logzeilen erscheinen korrekt, normaler
  Datenfluss unveraendert. Ein Test gegen echte Druckerhardware war in
  dieser Umgebung weiterhin nicht moeglich.

## v2.2.26 - RTSPS-Kamera: Ursache des schwarzen Bildes gefunden und behoben (browserinkompatibles mpjpeg-Format)

  Nach v2.2.25 (umfangreiche Diagnose-Protokollierung) hat der Nutzer in
  enger Zusammenarbeit eine Serie gezielter, isolierender Tests auf
  echter Hardware (X1E) durchgefuehrt, jeweils auf Anfrage und mit
  manuell per PowerShell ausgefuehrten FFmpeg-Kommandos, um die Ursache
  des "Kamera-Fenster bleibt dauerhaft schwarz, kein Fehler"-Problems
  einzugrenzen, ohne weiter zu raten:

  1. `-loglevel debug ... -f null -`: Verbindung (TLS/RTSP), SDP-
     Aushandlung und H.264-Decoding laufen vollstaendig fehlerfrei (88
     Frames, 0 Dekodierfehler) - widerlegt jede verbleibende Vermutung
     zu Verbindungs-/Protokollproblemen aus v2.2.22-24.
  2. Einzelbild per `-frames:v 1` als JPG gespeichert: einwandfrei, gut
     erkennbar (widerlegt die Hypothese "Kamera liefert nur ein
     schwarzes Bild, z. B. mangels Gehaeusebeleuchtung").
  3. Direkter URL-Aufruf von `/camera/<id>` in einem neuen Browser-Tab
     (Chrome UND Firefox, sowohl ueber das Dashboard als auch per
     direktem Pfad): durchgehend schwarz, keine Fehlermeldung - bei
     BEIDEN Browser-Engines identisch, was eine browserspezifische
     Einzel-Eigenart unwahrscheinlich macht.
  4. Fortlaufende Aufnahme als einzelne JPG-Dateien (kein mpjpeg-
     Container, `image2`-Muxer ueber Dateinamensmuster): alle 104
     erzeugten Bilder einwandfrei.
  5. Fortlaufende Aufnahme MIT `-f mpjpeg` in eine lokale Datei
     geschrieben (90 MB fuer ca. 10-15s, unauffaellige Groesse),
     anschliessend mit FFmpeg selbst wieder in Einzelbilder zerlegt:
     ebenfalls alle einwandfrei.
  6. Der tatsaechliche HTTP-Response des LAUFENDEN Flask-Servers wurde
     per `curl.exe --max-time 10 .../camera/<id> -o live_capture.bin`
     (am Browser vorbei) aufgezeichnet (27,9 MB), und ebenfalls wieder
     in Einzelbilder zerlegt: ebenfalls alle einwandfrei.

  Diese Tests grenzen die Ursache zweifelsfrei ein: Verbindung, RTSPS/
  TLS, H.264-Decoding, MJPEG-Encoding, FFmpegs eigenes `mpjpeg`-Muxing
  UND die Uebertragung durch den Flask-Server sind alle nachweislich
  fehlerfrei. Einzig die Interpretation des von FFmpeg per `-f mpjpeg`
  erzeugten Byte-Stroms durch den Browser selbst (fuer `<img>`-Tags mit
  `multipart/x-mixed-replace`) schlaegt fehl.

  **Root Cause (recherchiert im FFmpeg-Quellcode, nicht vermutet):**
  `libavformat/mpjpeg.c`
  (https://code.ffmpeg.org/Traneptora/FFmpeg/src/commit/afbc4d2dac0434f645bbce80d5a47e11e4d6d5fb/libavformat/mpjpeg.c)
  zeigt, dass der `mpjpeg`-Muxer pro Bild exakt folgendes schreibt:
  ```
  --ffserver\n
  Content-type: image/jpeg\n\n
  <JPEG-Rohdaten>
  \n--ffserver\n
  ```
  Auffaellig und ursaechlich: **kein** `Content-Length`-Header pro Bild,
  und als Zeilenende nur `\n` (LF) statt des fuer HTTP-/MIME-Multipart
  (RFC 2046) eigentlich vorgeschriebenen `\r\n` (CRLF). FFmpeg selbst
  erkennt beim erneuten Einlesen die Bildgrenzen trotzdem zuverlaessig,
  weil sein eigener Demuxer die binaeren JPEG-Start-/Endmarker direkt im
  Datenstrom sucht, unabhaengig von der Textformatierung der Boundary -
  das erklaert, warum die FFmpeg-eigenen Tests (2, 4, 5, 6 oben) alle
  erfolgreich waren. Der strikte Multipart-Parser von Chrome und Firefox
  fuer `<img src="...">` verlangt dagegen eine korrekt begrenzte
  Boundary-/Header-Struktur und kann die Bildgrenzen in diesem nicht
  standardkonformen Format offenbar nicht zuverlaessig erkennen - mit
  dem Ergebnis eines dauerhaft leeren/schwarzen Bildes ohne jede
  Fehlermeldung, exakt das beobachtete Verhalten.

  Bestaetigt wird diese Erklaerung zusaetzlich dadurch, dass die
  bereits bestehende, seit MK5 nachweislich funktionierende A1-Kamera
  (`bambu_mjpeg_generator()`) das Multipart-Format NICHT FFmpeg
  ueberlaesst, sondern selbst konstruiert: Boundary `--frame`, CRLF-
  Zeilenenden, expliziter `Content-Length`-Header pro Bild - also genau
  die Eigenschaften, die dem `mpjpeg`-Muxer fehlen.

  **Fix:** FFmpeg liefert jetzt nur noch rohe JPEG-Bilddaten ohne jedes
  Text-Wrapping (`-f image2pipe` statt `-f mpjpeg` in der Kommandozeile
  von `bambu_rtsp_mjpeg_generator()` - `image2pipe` ist ein regulaerer,
  dokumentierter FFmpeg-Standard-Muxer fuer die Bildausgabe als reiner
  Byte-Strom, kein Spezialfall). `bambu_rtsp_mjpeg_generator()` puffert
  den eingehenden Byte-Strom und trennt die einzelnen Bilder anhand der
  im JPEG-Format fest definierten binaeren Marker auf (nicht geraten,
  sondern Teil der offiziellen JPEG/JFIF-Spezifikation): SOI-Marker
  `0xFFD8` ("Start of Image") markiert den Bildanfang, EOI-Marker
  `0xFFD9` ("End of Image") das Bildende. Jedes so erkannte, vollstaen-
  dige Bild wird anschliessend exakt im selben Format wie bei
  `bambu_mjpeg_generator()` (A1-Kamera) neu verpackt: `--frame\r\n`,
  `Content-Type: image/jpeg\r\n`, `Content-Length: <n>\r\n\r\n`,
  Bilddaten, `\r\n`. Die `Response`-Mimetype in der `/camera/<printer_id>`-
  Route wurde entsprechend von `boundary=ffserver` auf `boundary=frame`
  angepasst. Ein Sicherheitslimit (`MAX_FRAME_BUFFER_BYTES = 10_000_000`)
  verhindert unbegrenztes Pufferwachstum, falls durch eine gestoerte
  Verbindung ein JPEG-Endmarker fehlen sollte.

  Getestet: `py_compile app.py`, `node --check`, Flask-Smoke-Test
  (Version 2.2.26); gezielter Unit-Test der neuen Marker-Parsing-Logik
  mit einem Fake-FFmpeg-Prozess, dessen Ausgabe absichtlich mitten in
  einem SOI-Marker auf mehrere Chunks aufgeteilt wird (simuliert
  realistisches FFmpeg-Leseverhalten mit `read(4096)`) - beide
  erzeugten Test-JPEGs werden korrekt erkannt, mit passendem
  `Content-Length` und korrekten `\r\n`-Grenzen; gezielter Flask-Test
  der `/camera/<printer_id>`-Route mit demselben Fake-Prozess bestaetigt
  Status 200, `Content-Type: multipart/x-mixed-replace; boundary=frame`
  und einen mit `--frame\r\n` beginnenden Response-Body. Ein Test gegen
  echte Druckerhardware/echten Browser war in dieser Umgebung weiterhin
  nicht moeglich - das naechste Feedback des Nutzers nach einem Test im
  Dashboard selbst steht noch aus.

  **Update (direkt im Anschluss):** Nutzer bestaetigte v2.2.26 auf
  echter Hardware (Kamera an X1C und H2S getestet, funktioniert) - der
  Fix ist damit auch auf echter Hardware/echtem Browser verifiziert.

## v2.2.27 - Python-Versionskompatibilitaet: PEP-604-Unions brechen auf aelterem Python (Linux/OpenWrt-Deployment)

  Beim Versuch, v2.2.26 zusaetzlich zur Windows-exe auch auf einem
  GL.iNet-Router (GL-MT2500 "Brume 2", OpenWrt 21.02-SNAPSHOT, direkter
  Start per `python3 app.py`, kein PyInstaller) zu aktualisieren, blieb
  die App nach einem Routerneustart komplett unerreichbar. Manueller
  Start im Vordergrund zeigte die eigentliche Ursache sofort:
  ```
  TypeError: unsupported operand type(s) for |: 'type' and 'NoneType'
  ```
  in `PrintHistoryStore.__init__()` (Zeile `max_jobs_per_printer: int |
  None = ...`, eingefuehrt in v2.2.21 fuer die konfigurierbare
  Verlaufsgroesse). Root Cause (dokumentiertes Python-Sprachverhalten,
  nicht vermutet): die Kurzschreibweise `X | None` fuer Typ-Hinweise
  (PEP 604) wertet den `|`-Operator zwischen echten Typobjekten aus -
  das funktioniert nur ab Python 3.10, weil `type.__or__` erst seit
  dieser Version existiert. Funktionsannotationen werden beim Definieren
  der Funktion (hier: Klassenkoerper von `PrintHistoryStore`) sofort
  ausgewertet, daher scheiterte bereits der Import/Start des gesamten
  Moduls auf jedem Python vor 3.10 - nicht erst beim Aufruf der
  Funktion. Die bisherigen Windows-Builds (PyInstaller mit einer
  CI-seitig aktuellen Python-Version, siehe build-exe.yml) sowie die
  Entwicklungsumgebung hier liefen beide auf Python 3.10+, weshalb das
  bislang nirgends auffiel - das GL.iNet-Geraet ist der erste bekannte
  Einsatzort mit einem aelteren System-Python.

  Gesamte Codebasis nach allen `X | None`-Vorkommen durchsucht (Grep
  nach `\b(int|str|float|bool|bytes|dict|list)\s*\|\s*None\b` etc.):
  exakt zwei Fundstellen, beide aus v2.2.21 (`PrintHistoryStore.
  __init__()` und `_resolve_history_max_jobs()`). Keine weiteren
  Python-3.10+-spezifischen Konstrukte gefunden (z. B. kein
  `match`-Statement im Code).

  **Fix:** Beide Stellen auf `typing.Optional[...]` umgestellt (neuer
  Import `from typing import Optional`) - funktional identisch, aber
  seit Python 3.5 verfuegbar und damit kompatibel mit deutlich aelteren
  Python-Versionen, wie sie auf eingebetteten Linux-/Router-Systemen
  verbreitet sind.

  Getestet: `py_compile app.py`, `node --check`; `PrintHistoryStore`
  mit `None`, einem Integer und dem Standardwert instanziiert (alle
  drei funktionieren identisch zu vorher); `_resolve_history_max_jobs()`
  mit mehreren Werten aufgerufen; Flask-Smoke-Test (`/api/status`)
  erfolgreich. Ein Test mit einem echten Python-Interpreter vor 3.10 war
  in dieser Entwicklungsumgebung nicht moeglich (hier nur 3.10-3.13
  verfuegbar) - der Fix selbst (`typing.Optional` statt `X | None`) ist
  jedoch eine reine, allgemein bekannte Syntax-Rueckwaertskompatibilitaet
  ohne Verhaltensaenderung, keine Vermutung ueber unbekanntes Verhalten.
  Empfehlung an den Nutzer: nach der Aktualisierung auf dem Router
  `python3 --version` zu pruefen, um die tatsaechlich dort laufende
  Version zu kennen (README Abschnitt 1 jetzt entsprechend ergaenzt).

## v2.2.28 - Neue LINUX-INSTALL.md (reine Dokumentation, kein Code geaendert)

  Im direkten Anschluss an v2.2.27 wurde das GL.iNet-Dashboard (siehe
  dort) erfolgreich auf v2.2.26/27 aktualisiert, die Kamera funktionierte
  aber weiterhin nicht. Gemeinsame Fehlersuche per SSH/`logread` ergab
  zwei weitere, nacheinander aufgetretene und geloeste Probleme, die
  beide ueber den engeren Projektumfang hinaus allgemein relevant sind
  fuer jede Linux-/OpenWrt-Installation dieses Dashboards:

  1. **FFmpeg-Fehler "Option tls_verify not found"**: Das verwendete
     statische FFmpeg-Build (johnvansickle.com, Version 7.0.2) stammt
     von vor Mai/Juli 2025. Recherche in der FFmpeg-Entwicklerliste
     (https://ffmpeg.org/pipermail/ffmpeg-devel/2025-May/343202.html,
     Patch "avformat/rtsp: add TLS options") bestaetigt: Optionen wie
     `tls_verify` wurden fuer RTSPS-Verbindungen ueber den RTSP-Demuxer
     erst durch diesen Patch ueberhaupt nutzbar/durchgereicht - auf
     aelteren FFmpeg-Versionen schlaegt die Option daher mit genau
     dieser Meldung fehl, unabhaengig vom Rest der Konfiguration.
  2. **Danach `./ffmpeg: not found`, obwohl die Datei vorhanden war**:
     Das als Ersatz probierte Build von BtbN/FFmpeg-Builds (aktuelle
     FFmpeg-9.0-Linie, hat den obigen Patch) ist dynamisch gegen glibc
     gelinkt (bestaetigt per `grep -a 'ld-linux'` auf der Binaerdatei:
     eingebetteter Pfad `/lib/ld-linux-aarch64.so.1`). OpenWrt nutzt
     aber musl-libc und hat diesen Linker-Pfad nicht - der Kernel kann
     die Datei nicht laden, BusyBox' `ash` meldet das irrefuehrend als
     "not found". Geloest mit einem echten statischen Build von
     mwader/static-ffmpeg (https://github.com/wader/static-ffmpeg,
     laut eigener Dokumentation "hardened static PIE binaries with no
     external dependencies", ausdruecklich OpenWrt-tauglich), extrahiert
     aus dem Docker-Image `mwader/static-ffmpeg:9.0.2` auf einem
     Rechner mit Docker Desktop (siehe Mac-Testfall des Nutzers) und
     per `scp` auf den Router uebertragen - danach lief die Kamera auch
     auf diesem Geraet.

  Da beide Probleme (und ihre Loesungen) fuer jede kuenftige Linux-/
  OpenWrt-Installation dieses Dashboards erneut auftreten wuerden, hat
  der Nutzer gebeten, eine eigene Installationsanleitung nach diesem
  Vorbild dem Repository beizulegen. Neue Datei `LINUX-INSTALL.md`
  (Repository-Wurzel, neben README.md) dokumentiert: Voraussetzungen
  (Python-Version), Dateien uebertragen, manueller Testlauf, FFmpeg fuer
  musl-Systeme (inkl. des oben recherchierten Docker-Wegs mit genauem
  Dockerfile-Inhalt und Befehlen fuer macOS/Windows/Linux), ein
  generisches procd-Autostart-Skript (Standard-OpenWrt-Vorlage, keine
  druckerspezifische Vermutung) inkl. Hinweis, dass ein normaler
  Geraete-Neustart ohne aktiviertes (`enable`) Autostart-Skript die App
  NICHT automatisch wieder hochfaehrt (genau das urspruengliche Problem
  des Nutzers, das zu dieser gesamten Fehlersuche fuehrte), sowie eine
  Fehlerbehebungs-Tabelle mit allen in diesem und den vorherigen drei
  Versionen tatsaechlich aufgetretenen Fehlerbildern. README Abschnitt 1
  verweist jetzt auf diese neue Datei.

  Reine Dokumentationsaenderung, kein Code in `app.py` angefasst.
  Getestet: `py_compile app.py`, `node --check`, Flask-Smoke-Test
  (`/api/status`) - alle unveraendert erfolgreich, da keine
  Code-Aenderung vorliegt; `LINUX-INSTALL.md` manuell gegenkontrolliert
  gegen die tatsaechlichen, in diesem Chat mit dem Nutzer gemeinsam
  durchgefuehrten und bestaetigt erfolgreichen Schritte (kein
  erfundener Installationsweg).

## v2.3.0 - Bedien-/Einstellungsmodus, Raeume/Gruppen, frei konfigurierbare externe RTSP-Kameras, Drucker-/Raum-Reihenfolge

  Auf expliziten Nutzerwunsch umfangreiche, additive Erweiterung der
  Oberflaeche um eine klare Trennung zwischen taeglicher Bedienung und
  seltener Konfiguration - als MINOR (nicht PATCH) versioniert, da der
  Funktionsumfang entsprechend gross ist (ausdruecklicher Wunsch des
  Nutzers, siehe Kommentar bei `APP_VERSION`).

  **Config-Schema (additiv, mit Migration in `load_config()`):**
  - `"groups"`: Liste von Raeumen/Gruppen `{"id","name","order"}`.
  - `"rtsp_cameras"`: Liste frei konfigurierbarer, vom Drucker
    unabhaengiger RTSP(S)-Kameras `{"id","name","url","order"}`.
  - Jeder Drucker bekommt zusaetzlich `"group_id"` (Raum-Zuordnung,
    `None` = kein Raum) und `"order"` (Anzeige-Reihenfolge). Bestehende
    `config.json`-Dateien ohne diese Felder werden beim Laden defensiv
    ergaenzt (`group_id: None`, `order` anhand der bisherigen
    Listenreihenfolge) - keine manuelle Migration noetig, bestaetigt per
    Test mit einer vorher existierenden, aelteren `config.json`-Struktur.

  **Backend (`DashboardApp`, additive neue Methoden):** `get_groups()`/
  `add_group()`/`rename_group()`/`remove_group()`/`reorder_groups()`,
  `assign_printer_group()`/`reorder_printers()`, `get_rtsp_cameras()`/
  `add_rtsp_camera()`/`update_rtsp_camera()`/`remove_rtsp_camera()`,
  `get_settings()`/`update_history_max_jobs()` (macht `"history_max_jobs"`,
  bisher nur per Hand in `config.json` aenderbar, seit v2.3.0 ueber die
  Oberflaeche nutzbar - wirkt sofort auf den laufenden
  `PrintHistoryStore`, kein Neustart noetig, analog zu
  `update_extras_mqtt_settings()`). `remove_group()` loescht NIE Drucker,
  sondern setzt nur deren `group_id` zurueck - verhindert versehentlichen
  Datenverlust beim Aufraeumen von Raeumen.

  **Neue REST-Routen:** `GET/POST /api/groups`, `PUT/DELETE
  /api/groups/<id>`, `POST /api/groups/reorder`, `POST
  /api/printers/<id>/group`, `POST /api/printers/reorder`, `GET/POST
  /api/rtsp-cameras`, `PUT/DELETE /api/rtsp-cameras/<id>`, `GET
  /camera/rtsp/<id>` (Stream), `GET/PUT /api/settings`. Reorder-Routen
  validieren wie die bereits bestehende `/api/printers/<id>/queue/reorder`
  per Mengen-Vergleich (`sorted(ordered_ids) == sorted(vorhandene_ids)`),
  gleiche Fehlerbehandlung (409 bei Abweichung).

  **Kamera-Streaming fuer externe RTSP-Kameras**: NEUE, eigenstaendige
  Funktion `generic_rtsp_mjpeg_generator()` statt Umbau der bestehenden,
  auf echter X1E-/H2D-Pro-Hardware diagnostizierten und bestaetigt
  funktionierenden `bambu_rtsp_mjpeg_generator()` (siehe deren
  Kommentarblock, v2.2.22-26) - bewusste Entscheidung GEGEN eine
  Parametrisierung/Refactoring der bewiesenen Funktion, um deren
  Testabdeckung/Vertrauenswuerdigkeit nicht zu gefaehrden (additiv bleibt
  additiv, auch wenn das etwas FFmpeg-Kommandozeilen-/JPEG-Marker-Code
  verdoppelt). Fachlicher Unterschied: die URL kommt bereits vollstaendig
  vom Nutzer (kein zusammengebautes `rtsps://bblp:<code>@<ip>:322/...`),
  `-tls_verify 0` wird nur bei `rtsps://`-URLs gesetzt (bei reinem
  `rtsp://` nicht zutreffend). `_drain_ffmpeg_stderr()` wurde dafuer von
  einem festen `ip`-Parameter auf einen generischen `log_label`-String
  umgestellt (reine Beschriftungsaenderung der `[MK6-FFMPEG]`-Logzeilen,
  fuer den bestehenden Bambu-Pfad exakt gleicher Log-Text wie zuvor -
  manuell gegenkontrolliert).

  **Frontend:** neuer Umschalter "⚙ Einstellungen"/"← Zur Bedienung" oben
  im Kopfbereich. Bedien-Modus zeigt weiterhin alle bisherigen Karten-
  Funktionen (Kamera, Verlauf, Warteschlange, Drag & Drop, Temperaturen,
  AMS, Extras) sowie die Kartenlayout-Auswahl und neu eine "Kameras"-
  Schaltflaeche fuer die externen RTSP-Kameras (wiederverwendet dasselbe
  Anzeige-Modal wie die Drucker-Kamera, dafuer `openCam(id)` in
  `openCamUrl(url)` + duennen Wrapper aufgeteilt). Die "+ Drucker
  hinzufuegen"-Schaltflaeche, das "×"-Icon auf jeder Karte sowie der
  bisherige "MQTT-Sensoren"-Knopf wurden aus dem Bedien-Modus entfernt
  und sind nur noch im neuen Einstellungen-Bereich erreichbar (eigener
  Seitenbereich `#settingsPanel`, kein weiteres Modal - mehrere
  unabhaengige Listen gleichzeitig sichtbar erleichtert das Zuweisen von
  Druckern zu Raeumen). Raum-/Drucker-Umsortierung nutzt dieselben
  ▲/▼-Schaltflaechen (`.queue-order-btns`/`.btn-mini`) wie die bereits
  bestehende Warteschlangen-Umsortierung (`moveQueueEntry()`) - bewusste
  Wiederverwendung eines bereits funktionierenden, dem Nutzer vertrauten
  Bedienkonzepts statt Drag & Drop (deutlich weniger Fehleranfaelligkeit/
  Code als eine eigene Drag-&-Drop-Implementierung). Umbenennen von
  Raeumen/Bearbeiten von Kamera-Name+URL bewusst per `window.prompt()`
  gelost (kein zusaetzliches Modal noetig) - dabei WICHTIG: der aktuelle
  Name/die URL wird beim Aufruf aus der zuletzt geladenen Liste
  (`lastGroupList`/`lastCamsList`) nachgeschlagen, NICHT als String in
  das `onclick`-Attribut eingebettet - ein Name/eine URL mit
  Anfuehrungszeichen wuerde sonst das umgebende HTML-Attribut vorzeitig
  beenden (erst beim Schreiben bemerkt und korrigiert, bevor es zu einem
  echten Fehler wurde).

  Gruppierte Kartenanzeige: `main`/`#printerList` ist bereits ein
  CSS-Grid (`display:grid`, siehe bestehende `.cols-2`/`.cols-3`-Klassen
  fuer die Kartenlayout-Auswahl) - eine Raum-Ueberschrift als direktes
  Kind bekommt `grid-column:1/-1` (volle Breite), die zugehoerigen
  Drucker-Karten werden in einen Wrapper mit `display:contents` gepackt,
  damit sie weiterhin direkt als eigene Grid-Elemente von `main`
  behandelt werden (nicht als ein einziges grosses Element) - ohne
  Aenderung an der bestehenden Grid-/Spalten-Logik selbst. Ohne
  angelegte Raeume bleibt die Anzeige unveraendert eine flache, nach
  `order` sortierte Liste; leere Raeume werden im Bedien-Modus nicht
  angezeigt.

  Getestet: `py_compile app.py`; `node --check` auf dem extrahierten
  `<script>`-Block (Hinweis: die automatische Extraktion per regulaerem
  Ausdruck ab dem ERSTEN Vorkommen von "<script>" im Dateitext griff
  faelschlich auf eine Erwaehnung des Worts in einem Docstring-Kommentar
  weiter oben in `app.py` - korrigiert durch Suche ab dem LETZTEN
  Vorkommen von "<script>"); Flask-Test-Client-Smoke-Test deckt alle
  neuen Routen ab (Drucker/Raum/Kamera anlegen, umbenennen, zuweisen,
  umsortieren inkl. der 409-Fehlerfaelle bei inkonsistenter
  Reihenfolge, Raum loeschen mit Pruefung dass zugewiesene Drucker
  erhalten bleiben, RTSP-URL-Validierung, `history_max_jobs` inkl.
  Live-Uebernahme in den laufenden `PrintHistoryStore`) sowie die
  Config-Migration anhand einer manuell nachgebauten, aelteren
  `config.json`-Struktur ohne die neuen Felder.

## v2.4.0 - Externe RTSP-Kameras: eigene Anmeldung + Raum-Zuweisung, Kartenlayout 4-spaltig, Kameras als eigene Kachel statt gemeinsamem Knopf

  Direkter Nachfolger von v2.3.0, auf weiteren expliziten Nutzerwunsch:

  1. **Zugangsdaten fuer externe RTSP-Kameras**: bisher musste der Nutzer
     Zugangsdaten selbst als `rtsp://user:pass@host/pfad` in die URL
     einbauen - scheitert bei Sonderzeichen im Passwort (`@`, `:`, `/`
     u.ae. muessten nach RFC 3986 prozentkodiert werden, das kann vom
     Nutzer nicht erwartet werden). Jetzt zwei eigene Felder
     ("Benutzername"/"Passwort") in `config.json` (`"username"`,
     `"password"`, Klartext - konsistent mit allen anderen bereits
     vorhandenen Zugangsdaten dieses Programms wie Access Code, API-Keys
     etc., die ebenfalls unverschluesselt in `config.json` liegen; dieses
     Dashboard hat grundsaetzlich KEIN Authentifizierungs-/
     Berechtigungssystem, ist aber auch ausdruecklich nur fuer den
     Einsatz im eigenen, vertrauenswuerdigen LAN gedacht, siehe README
     einleitend). Neue Funktion `build_rtsp_url_with_auth(url, username,
     password)` baut die vollstaendige URL ERST unmittelbar vor dem
     FFmpeg-Aufruf zusammen (`urllib.parse.quote()` fuer die
     Prozentkodierung, IPv6-Hosts werden fuer die Netloc wieder in
     eckige Klammern gefasst, siehe RFC 3986 Abschnitt 3.2.2) - sind
     beide Felder leer, bleibt die URL unveraendert (deckt weiterhin
     Kameras ab, bei denen die Zugangsdaten wie vor v2.4.0 bereits in der
     URL stehen); sind sie gesetzt, ersetzen sie etwaige in der URL
     bereits enthaltene Zugangsdaten vollstaendig.

  2. **Kameras koennen jetzt Raeumen zugewiesen werden**, genau wie
     Drucker: `"group_id"` auf jedem `rtsp_cameras`-Eintrag,
     `assign_rtsp_camera_group()`/`POST /api/rtsp-cameras/<id>/group`
     (identisches Muster wie bei Druckern). `remove_group()` setzt jetzt
     korrekterweise auch die `group_id` betroffener KAMERAS zurueck, nicht
     nur die der Drucker - beim ersten Testlauf tatsaechlich vergessen
     und durch den Flask-Smoke-Test aufgefallen (Assertion schlug fehl,
     weil eine geloeschte Gruppe die Kamera-Zuordnung nicht aufraeumte),
     noch in dieser Version korrigiert.

  3. **Kein gemeinsamer "Kameras"-Knopf mehr**: der in v2.3.0 eingefuehrte
     Knopf samt Listen-Modal wurde wieder entfernt (ausdruecklicher
     Nutzerwunsch). Stattdessen erscheint jede externe Kamera als eigene,
     schlanke `.camera-card`-Kachel direkt im Grid (`cardForCamera()`),
     zusammen mit den Druckern nach Raum gruppiert (dieselbe
     `.room-group`/`display:contents`-Technik wie bei Druckern). Ohne
     Raum-Zuordnung erscheinen Kameras unter "Ohne Raum"; refresh() zeigt
     den "keine Drucker hinterlegt"-Hinweis jetzt nur noch, wenn AUCH
     keine Kameras vorhanden sind.

  4. **Kartenlayout 4-spaltig**: vierter Layout-Knopf, neue CSS-Klasse
     `main.cols-4` (zusaetzliche Media-Query-Stufe bei 1500px, damit vier
     Spalten auf kleineren Bildschirmen sauber auf drei/zwei reduzieren,
     analog zur bereits bestehenden Stufenlogik von `.cols-3`).

  **Frontend-Konsequenz aus Punkt 1+2**: das bisherige `window.prompt()`-
  basierte Bearbeiten einer Kamera reicht fuer vier Felder (Name, URL,
  Benutzername, Passwort) plus Raum-Auswahl nicht mehr aus - ersetzt
  durch ein einzelnes `#cameraModal` (wiederverwendet dieselbe
  `.modal`-Optik wie `#addModal`) fuer Anlegen UND Bearbeiten
  (`openCameraModal(camId)`, `camId` leer = Anlegen). Raum-Zuweisung
  laeuft beim Anlegen direkt ueber `group_id` im POST-Body (ein Request
  genuegt), beim Bearbeiten bewusst ueber den separaten
  `/group`-Endpunkt (wie bei Druckern) statt ueber PUT - verhindert ein
  versehentliches Leeren der Raum-Zuordnung, falls das PUT irgendwann
  ohne `group_id`-Feld aufgerufen wird.

  Getestet: `py_compile`; `node --check` auf dem (erneut ab dem LETZTEN
  "<script>"-Vorkommen extrahierten) Script-Block; `build_rtsp_url_with_
  auth()` direkt mit mehreren Faellen (ohne Zugangsdaten, nur Benutzername,
  Benutzername+Passwort mit Sonderzeichen `@`/`:`/`/`, Ersetzen bereits
  vorhandener URL-Zugangsdaten); Flask-Smoke-Test fuer Kamera-Anlegen mit
  Zugangsdaten+Raum, Raum-Zuweisung/-Aenderung/-Entfernung per eigener
  Route, Bearbeiten-Route laesst `group_id` unangetastet, sowie dass ein
  geloeschter Raum die Kamera-Zuordnung zuverlaessig aufraeumt (deckte den
  oben beschriebenen, noch in dieser Version behobenen Fehler auf);
  Config-Migration einer alten `rtsp_cameras`-Struktur ohne die neuen
  Felder (`username`/`password`/`group_id`); Index-Smoke-Test prueft,
  dass das alte Kameras-Modal/der Knopf nicht mehr im HTML vorkommen und
  die neuen Elemente (Kamera-Modal-Felder, 4. Layout-Knopf) vorhanden sind.

## v2.5.0 - Eigenstaendige MQTT-Sensoren/Schalter ohne Druckerzuordnung, "Speichern"-Knopf verschoben

  Direkter Nachfolger von v2.4.0, als Fehlerbehebung plus kleine
  UI-Korrektur gemeldet:

  1. **Fehler: MQTT-Sensor/-Schalter ohne Drucker liess sich nicht
     anlegen.** Ursache: die GESAMTE Extras-Datenstruktur war seit
     v2.2.15 zwingend an einen bestehenden Drucker gebunden
     (`printer_cfg["extras"]`, siehe `_get_extras_list(printer_id)` -
     lieferte `(None, None)`, wenn kein (oder noch kein) passender
     Drucker existierte). Im Frontend hatte `#mq_printer` kein "kein
     Drucker"-Feld, und `submitMqttExtra()` brach bei leerer Auswahl mit
     einer Fehlermeldung ab, OHNE ueberhaupt eine Anfrage zu senden -
     auch das Auswaehlen eines Topics aus "zuletzt empfangene Topics"
     half nichts, weil `useDiscoveredTopic()` nur das Topic-Feld setzt,
     nicht die Drucker-Pflichtauswahl umgeht.

     Behoben durch eine NEUE, separate Liste `"standalone_extras"` in
     `config.json` (additiv, parallel zu `printer_cfg["extras"]` - die
     druckergebundene Struktur bleibt vollstaendig unveraendert). Neue
     `DashboardApp`-Methoden `get_standalone_extras()`/
     `add_standalone_extra()`/`update_standalone_extra()`/
     `delete_standalone_extra()`/`assign_standalone_extra_group()`/
     `send_standalone_extra_command()` nutzen dieselbe
     `_validate_extra_fields()`-Validierung wie die druckergebundene
     Variante (keine Doppelung der Pflichtfeld-Regeln). Neue Routen:
     `GET/POST /api/standalone_extras`, `PUT/DELETE
     /api/standalone_extras/<id>`, `POST
     /api/standalone_extras/<id>/group`, `POST
     /api/standalone_extras/<id>/command`.

     Frontend: `#mq_printer` zeigt jetzt zusaetzlich die Option "Kein
     Drucker (eigenstaendig)" (leerer `value`,
     `populateMqttPrinterSelect()`). `submitMqttExtra()`/
     `deleteMqttExtra()`/`startEditMqttExtra()` pruefen jetzt, ob
     `printerId` gesetzt ist, und sprechen je nachdem die
     druckergebundene ODER die neue, eigenstaendige Route an - der
     fruehere Abbruch bei leerer Drucker-Auswahl (`if(!printerId){...
     return;}`) wurde dafuer ENTFERNT. `renderMqttExtrasList()` ist jetzt
     `async` (laedt `/api/standalone_extras` frisch, bevor die Liste neu
     aufgebaut wird) und zeigt eigenstaendige Eintraege zusaetzlich zu den
     druckergebundenen, mit "(kein Drucker)" statt eines Druckernamens.

     Eigenstaendige Sensoren/Schalter erscheinen im Bedien-Modus als
     eigene, schlanke Kachel (`cardForStandaloneExtra()`, optisch wie
     `.camera-card` aufgebaut - ein Sensor zeigt den aktuellen Wert, ein
     Schalter dieselben Ein/Aus-Knoepfe wie im druckergebundenen Fall,
     nur ueber den neuen `standaloneExtraCommand()`-Endpunkt). Sie sind,
     genau wie Drucker und externe Kameras, einem Raum zuweisbar
     (`group_id`-Feld, Dropdown direkt in der Eintragsliste des
     MQTT-Dialogs, `assignStandaloneExtraGroup()`) und werden in
     `refresh()` nach demselben `.room-group`-Muster einsortiert.
     `remove_group()` setzt beim Loeschen eines Raums jetzt auch die
     `group_id` betroffener eigenstaendiger Eintraege zurueck (analog zu
     Druckern/Kameras, nach demselben Muster wie der in v2.4.0 fuer
     Kameras behobene Fehler - hier von Anfang an mit beruecksichtigt).

  2. **"Speichern"-Knopf fuer den Druckverlauf verschoben**: sass bisher
     im "Druckverlauf"-Abschnitt des Einstellungen-Modus, direkt unter
     dem Eingabefeld fuer `history_max_jobs` - sah dadurch aus, als
     wuerde er (ausschliesslich) zu diesem Abschnitt gehoeren, obwohl er
     tatsaechlich die einzige Speichern-Aktion der gesamten
     Einstellungs-Seite war. Jetzt in der Kopfzeile des
     Einstellungen-Modus (`#settingsModeControls`), direkt neben
     "← Zur Bedienung" - `onclick="saveHistorySettings()"` und die
     Funktion selbst sind unveraendert, nur die Position im HTML wurde
     geaendert.

  Getestet: `py_compile`; `node --check` auf dem (ab dem letzten
  `<script>`-Vorkommen extrahierten) Script-Block; Flask-Smoke-Test fuer
  Anlegen (Sensor UND Schalter) ohne Drucker, Auflisten, Validierung
  (fehlendes Pflichtfeld -> 400), Bearbeiten, Raum-Zuweisung samt
  Zuruecksetzen beim Loeschen des Raums, Schalter-Kommando-Route,
  Loeschen (inkl. 404 bei unbekannter ID); Regressionstest, dass die
  druckergebundene Extras-Route (`POST /api/printers/<id>/extras`) sowie
  `/api/status` unveraendert funktionieren; Config-Migration einer alten
  `config.json` ohne den neuen Schluessel `"standalone_extras"` (wird
  defensiv mit `[]` ergaenzt, wie alle bisherigen additiven
  Config-Erweiterungen dieses Projekts).

## v2.5.1 - Verlaufsdiagramm fuer ALLE MQTT-Sensoren, MQTT-Bereich im Einstellungen-Modus jetzt inline

  Direkter Nachfolger von v2.5.0, zwei vom Nutzer gemeldete Punkte (beide
  ausdruecklich als PATCH eingestuft - reine Fehlerbehebungen/
  Anpassungen, kein neuer Funktionsumfang):

  1. **Alle Sensoren zeigen jetzt ein Verlaufsdiagramm.** Vorher bekam
     nur ein MQTT-Sensor mit `"display": "temperature"` oder
     `"humidity"` eine Sparkline (ueber `extraChip()`/`extraTempChips()`
     in der Temperaturen-Zeile) - ein Sensor mit `"display": "generic"`
     (Standard, Anzeige im Bereich "Sensoren & Schalter" unterhalb der
     Karte) zeigte nur den nackten Wert, ohne Verlauf. Behoben, OHNE die
     bestehende Trennung nach `display` anzutasten (die entscheidet
     weiterhin nur noch, WO ein Sensor angezeigt wird, nicht mehr OB er
     eine Sparkline bekommt):
     - `renderExtras()` (druckergebundene generische Sensoren)
       zeichnet jetzt bei numerischem Wert ebenfalls per
       `recordTempHistory()`/`sparklineSvg()` auf, unter demselben
       Feld-Namensraum `"extra_<id>"` wie `extraChip()` - ein Sensor, der
       zwischenzeitlich den Anzeigebereich wechselt, verliert seinen
       bisherigen Verlauf also nicht.
     - `cardForStandaloneExtra()` (eigenstaendige Sensoren, seit v2.5.0)
       zeichnet ebenso auf, unter einem eigenen Pseudo-Drucker-Schluessel
       `"__standalone__"` in `tempHistory` (verhindert Kollisionen mit
       druckergebundenen Extra-IDs, auch wenn zufaellig identisch).
     - Ein nicht-numerischer Sensorwert (Text) zeigt weiterhin KEIN
       Diagramm (technisch nicht sinnvoll), wie bei `extraChip()` schon
       bisher.

  2. **MQTT-Bereich im Einstellungen-Modus ist jetzt inline.** Vorher war
     "MQTT-Geraete (Sensoren/Schalter)" der einzige Abschnitt des
     Einstellungen-Modus, dessen GESAMTE Verwaltung (Broker-
     Einstellungen, Anlegen-Formular, Eintragsliste, zuletzt empfangene
     Topics) hinter einem einzelnen Knopf ("MQTT-Geraete verwalten") in
     einem grossen eigenen Modal steckte - "Drucker verwalten"/"Raeume/
     Gruppen"/"Externe RTSP-Kameras" zeigen ihre Verwaltungslisten dagegen
     alle direkt inline im Einstellungen-Bereich, mit allenfalls einem
     kleinen Modal NUR fuer das Anlegen/Bearbeiten eines einzelnen
     Eintrags (vgl. `#cameraModal`). Umgestellt auf dasselbe Muster:
     - Broker-Einstellungen (Felder `mq_enabled`/`mq_host`/.../`mq_tls`
       plus "Broker-Einstellungen speichern") sitzen jetzt direkt im
       "MQTT-Geraete"-Abschnitt, IDs unveraendert (nur die Position im
       HTML hat sich geaendert) - `saveExtrasMqttSettings()` zeigt Fehler
       jetzt per `showToast()` statt eines eigenen `#mqttError`-Felds
       (das sitzt jetzt im neuen, kleineren Anlegen/Bearbeiten-Modal),
       konsistent mit `createGroup()`/`deleteRtspCamera()` etc.
     - Die Eintragsliste (`mqttExtrasList`) sitzt ebenfalls direkt im
       Abschnitt, wird ueber die neue Funktion
       `refreshMqttSettingsSection()` mitgeladen, wenn
       `refreshSettingsPanel()` laeuft - genau wie
       `refreshPrinterManageList()`/`refreshGroupsManageList()`/
       `refreshCamerasManageList()`.
     - Anlegen/Bearbeiten eines EINZELNEN Sensors/Schalters passiert
       weiterhin in einem Modal (`#mqttExtraModal`, strukturell wie
       `#cameraModal`), geoeffnet ueber den neuen Knopf "+ Sensor/
       Schalter hinzufuegen" (`openAddMqttExtraModal()`) bzw. beim
       Bearbeiten ueber `startEditMqttExtra()` (oeffnet das Modal jetzt
       selbst, statt wie bisher nur Formularfelder in einem bereits
       offenen grossen Modal zu aendern). `closeMqttExtraModal()` ersetzt
       das alte `closeMqttModal()`; das bisherige Konzept "Bearbeiten
       abbrechen, Formular bleibt aber offen" (`cancelMqttExtraEdit()`,
       eigener Knopf `#mqttCancelEditBtn`) entfaellt zugunsten des
       einfacheren Camera-Modal-Musters ("Abbrechen" schliesst das Modal
       vollstaendig) - `resetMqttExtraForm()` bleibt als reiner
       Formular-Reset-Helfer bestehen.
     - `#mqttModal` (das alte, grosse Modal) wurde komplett entfernt;
       `openMqttModal()`/`closeMqttModal()`/`cancelMqttExtraEdit()`
       existieren nicht mehr.

  Getestet: `py_compile`; `node --check` auf dem (ab dem letzten
  `<script>`-Vorkommen extrahierten) Script-Block; Flask-Smoke-Test
  prueft, dass `index.html` das neue `#mqttExtraModal` enthaelt, `#mqttModal`
  NICHT mehr vorkommt und die neuen Funktionsnamen
  (`openAddMqttExtraModal`, `refreshMqttSettingsSection`) im ausgelieferten
  HTML vorhanden sind; Regressionstest fuer Anlegen/Abrufen/Loeschen eines
  eigenstaendigen Extras sowie `/api/status` (am reinen Frontend-/
  Darstellungs-Umbau in diesem Schritt hat sich backend-seitig nichts
  veraendert, Status-Routen unveraendert funktionsfaehig).

  **Versionierungs-Hinweis:** auf ausdruecklichen Nutzerwunsch werden
  bereits ausgelieferte Versionsnummern NICHT nachtraeglich geaendert
  (v2.5.0 bleibt v2.5.0). Da es sich bei den beiden Punkten dieses
  Eintrags um reine Fehlerbehebungen/Anpassungen handelt, wird
  ausschliesslich die letzte Versionsstelle erhoeht (v2.5.0 -> v2.5.1,
  PATCH) statt einer weiteren MINOR-Stufe.

## v2.5.2 - MQTT-Verbindungs-Logging ("[MK6-MQTT]"), Hinweis auf veraltete Temperaturwerte bei getrennter Verbindung

  Direkter Nachfolger von v2.5.1, Diagnose/Fix fuer einen vom Nutzer
  gemeldeten, zunaechst widerspruechlich wirkenden Fall: beim A1 mini
  bleibt der Status-Punkt dauerhaft rot, obwohl Kamera UND Temperatur-
  werte angezeigt werden - bei X1/H2-Druckern wird der Punkt dagegen
  gruen, sobald sie im WLAN angemeldet sind.

  **Diagnose (per Rueckfragen an den Nutzer eingegrenzt, nicht geraten):**
  Status bleibt dauerhaft (nicht nur kurzzeitig flackernd) rot, auch
  ohne gleichzeitig verbundenes Bambu Studio; die angezeigten Werte sind
  die normalen Duese-/Bett-/Kammer-Temperaturen (nicht die eigens per
  zweitem MQTT-Broker eingerichteten Extras) und aktualisieren sich
  NICHT mehr - es handelt sich also um eingefrorene alte Werte. Die
  Kamera liefert parallel ein echtes, bewegtes Livebild.

  Daraus liess sich der Mechanismus klar herleiten, OHNE das zugrunde
  liegende Netzwerk-/Konfigurationsproblem selbst zu erraten (dafuer
  fehlt der Zugriff auf den echten Drucker/die echte config.json):
  - Der Status-Punkt (`online = p.connected` im Frontend) spiegelt
    AUSSCHLIESSLICH `PrinterConnection.status["connected"]` wider -
    gesetzt einzig in `_on_connect()`(True bei `rc == 0`)/
    `_on_disconnect()`/dem Exception-Handler in `_connect_loop()`
    (jeweils False). Die Kamera (`bambu_rtsp_mjpeg_generator()`, Port
    6000/"LAN Only Liveview" bzw. bei der A1-Serie ganz ohne weitere
    Einstellung) ist eine VOELLIG unabhaengige Verbindung - ihr
    Funktionieren sagt nichts ueber die MQTT-Verbindung aus.
  - `_on_disconnect()` setzte bisher NUR `"connected"` zurueck, nicht
    aber `nozzle_temp`/`bed_temp`/`chamber_temp`/`progress`/etc. - diese
    blieben nach einem Verbindungsabbruch unveraendert stehen und sahen
    dadurch weiterhin wie aktuelle, live aktualisierte Werte aus, obwohl
    sie es nicht mehr waren. Das erklaert den gemeldeten Widerspruch
    vollstaendig, unabhaengig von der eigentlichen Account-/Netzwerk-
    Ursache beim A1 mini.
  - Die eigentliche Ursache, WARUM die MQTT-Verbindung beim A1 mini nie
    (auch nicht kurzzeitig) zustande kommt, liess sich aus der Ferne
    NICHT bestimmen - dafuer fehlte bisher jede Konsolen-Ausgabe: ein
    abgelehnter Verbindungsversuch (`_on_connect()` mit `rc != 0`, z. B.
    falscher Access Code/Seriennummer) und ein reiner Netzwerkfehler
    (Exception in `_connect_loop()`, z. B. Firewall/falscher Port) sahen
    fuer den Nutzer identisch aus (nur "rot"), obwohl die Ursachen und
    noetigen Korrekturen komplett unterschiedlich sind.

  **Fix (additiv, aendert kein Verbindungsverhalten, nur Sichtbarkeit):**
  - `_on_connect()` protokolliert jetzt IMMER (Erfolg und Ablehnung) mit
    Praefix `[MK6-MQTT]`, inkl. `mqtt.connack_string(rc)` fuer die vom
    MQTT-Protokoll vorgegebene Klartext-Bedeutung (z. B. "Connection
    Refused: not authorised" bei falschem Access Code/Seriennummer, vs.
    "Connection Accepted" bei Erfolg) - analog zum bestehenden
    `[MK6-FFMPEG]`-Praefix-Schema fuer die Kamera-Diagnose.
  - `_on_disconnect()` protokolliert einen unerwarteten Abbruch
    (`rc != 0`) ebenfalls mit diesem Praefix.
  - Der Exception-Handler in `_connect_loop()` (vorher: Fehler komplett
    verschluckt, nur `time.sleep(5)`) protokolliert jetzt die
    tatsaechliche Exception (`{e!r}`) - macht z. B. einen Verbindungs-
    Timeout oder ein abgelehntes TCP-Handshake sichtbar.
  - `renderBambuCard()` zeigt jetzt, wenn `!p.connected`, einen Hinweis
    direkt ueber den Temperaturwerten ("Nicht verbunden - die folgenden
    Werte sind die zuletzt bekannten ... KEINE Live-Daten mehr."),
    inklusive Zeitstempel aus `last_update`, statt die veralteten Werte
    kommentarlos wie aktuell aussehen zu lassen. Bewusst nur fuer die
    Bambu-Karte umgesetzt (dort gemeldet); dieselbe Technik liesse sich
    bei Bedarf auf OctoPrint/Creality/Ultimaker/Formlabs uebertragen.

  Getestet: `py_compile`; `node --check` auf dem (ab dem letzten
  `<script>`-Vorkommen extrahierten) Script-Block; isolierter Test von
  `_on_connect()`/`_on_disconnect()` gegen eine `PrinterConnection`-
  Instanz ohne echten Netzwerkzugriff (simulierte `rc`-Werte 0, 5, 7) -
  bestaetigt sowohl die korrekte `[MK6-MQTT]`-Konsolenausgabe (inkl.
  korrekt aufgeloestem Klartext "not authorised" fuer `rc=5`) als auch
  das weiterhin korrekte Setzen von `status["connected"]`;
  Flask-Smoke-Test bestaetigt den neuen Stale-Hinweis im ausgelieferten
  HTML sowie unveraendert funktionsfaehige `/api/status`-Route (reiner
  Logging-/Anzeige-Fix, keine Aenderung an Protokoll oder Datenmodell).

  **Offen:** die eigentliche Ursache des gemeldeten A1-Mini-Falls (ob
  falscher Access Code/Seriennummer, Firewall/Netzwerksegmentierung auf
  Port 8883, oder etwas anderes) ist damit noch nicht behoben, nur
  diagnostizierbar gemacht - Nutzer wurde gebeten, nach einem Neustart
  des Dashboards die `[MK6-MQTT]`-Zeilen fuer den A1 mini aus der
  Server-Konsole mitzuteilen, um gezielt weiterzumachen.

## v2.5.3 - Erweiterte MQTT-Diagnose: Standzeit bis Abbruch, Schritt-fuer-Schritt-Logging nach Connect

  Direkter Nachfolger von v2.5.2. Nutzer-Rueckmeldung (mit dem in v2.5.2
  eingefuehrten `[MK6-MQTT]`-Log, getestet mit v2.5.1 - dort noch ohne
  dieses Logging, daher zunaechst erneut mit v2.5.2 angefragt) fuer den
  A1 mini:

  ```
  [MK6-MQTT] (A1 Mini / 192.168.178.71): Verbindung erfolgreich (rc=0: Connection Accepted.)
  [MK6-MQTT] (A1 Mini / 192.168.178.71): Verbindung unerwartet getrennt (rc=7).
  ```

  **Einordnung (aus der MQTT-Client-Bibliothek, nicht geraten):** `rc=7`
  im `on_disconnect`-Callback von `paho-mqtt` ist der Bibliothekscode
  `MQTT_ERR_CONN_LOST` - ein unerwartet geschlossener Socket (z. B. TCP-
  Verbindungsabbruch), KEIN vom MQTT-Protokoll gesendeter Abmelde-Grund
  und KEIN `CONNACK`-Code wie bei `_on_connect()`. Die Verbindung wird
  also zunaechst angenommen, bricht dann aber von aussen (Netzwerk oder
  Drucker-Firmware) wieder ab - der genaue Ausloeser (sofort nach einer
  bestimmten Aktion dieses Dashboards, oder erst nach Ablauf des
  Keepalive-Intervalls von 30s) ließ sich aus dieser einen Logzeile noch
  nicht bestimmen, da bisher nur Connect und Disconnect, nicht aber die
  dazwischenliegenden Schritte (Subscribe auf "report"-/"request"-Topic,
  Senden der "pushall"-Anfrage) protokolliert wurden. Bewusst KEINE
  Spekulation ueber eine A1-mini-spezifische Firmware-Eigenart ohne
  weitere Daten - stattdessen genauere Protokollierung ergaenzt.

  **Fix (additiv, rein diagnostisch, aendert kein Verbindungsverhalten):**
  - `_on_connect()` protokolliert jetzt zusaetzlich jeden einzelnen
    Schritt nach einer erfolgreichen Verbindung: Abo des "report"-Topics,
    Abo des "request"-Topics, Senden der "pushall"-Anfrage.
  - Der Zeitpunkt der erfolgreichen Verbindung wird in
    `self._connected_at` gemerkt.
  - `_on_disconnect()` gibt bei einem unerwarteten Abbruch (`rc != 0`)
    jetzt zusaetzlich die Standzeit seit dem letzten erfolgreichen
    Connect aus (`time.time() - self._connected_at`).

  Damit laesst sich beim naechsten Reproduzieren ablesen, ob der Abbruch
  z. B. "0.1s" nach dem Connect (= direkt durch eine der drei Aktionen
  ausgeloest) oder erst nach rund 30s (= Keepalive-Problem, z. B. PINGREQ
  wird vom A1 mini nicht wie erwartet beantwortet) erfolgt.

  Getestet: `py_compile`; `node --check` auf dem extrahierten Script-
  Block; isolierter Test von `_on_connect()`/`_on_disconnect()` mit einem
  `FakeClient` (ohne echten Netzwerkzugriff) fuer die Faelle
  "Connect rc=0 dann Disconnect rc=7 nach ~0.3s" (bestaetigt korrekte
  Standzeit-Ausgabe "0.3s" und alle drei Schritt-Logzeilen in der
  richtigen Reihenfolge), "Connect rc=5" (abgelehnt, keine Schritt-Logs)
  und "Connect rc=0 dann Disconnect rc=0" (regulaer, keine Abbruch-
  Logzeile) - alle Assertions bestanden; Flask-Smoke-Test (`/`,
  `/api/status`) weiterhin unveraendert funktionsfaehig.

  **Offen (unveraendert):** die eigentliche Ursache des Abbruchs selbst
  ist weiterhin nicht bekannt - Nutzer wurde gebeten, mit dieser Version
  erneut zu reproduzieren und die vollstaendigen `[MK6-MQTT]`-Zeilen
  (inkl. Standzeit) fuer den A1 mini mitzuteilen.

## v2.5.4 - Experiment: Abo des "request"-Topics fuer A1-Drucker probeweise ausgesetzt

  Direkter Nachfolger von v2.5.3. Nutzer-Rueckmeldung mit v2.5.3 (zweimal
  reproduziert):

  ```
  [MK6-MQTT] (A1 Mini / 192.168.178.71): Verbindung erfolgreich (rc=0: Connection Accepted.)
  [MK6-MQTT] (A1 Mini / 192.168.178.71): Topic 'device/0309DA3B0700815/report' abonniert.
  [MK6-MQTT] (A1 Mini / 192.168.178.71): Topic 'device/0309DA3B0700815/request' abonniert.
  [MK6-MQTT] (A1 Mini / 192.168.178.71): 'pushall'-Anfrage gesendet.
  [MK6-MQTT] (A1 Mini / 192.168.178.71): Verbindung unerwartet getrennt (rc=7), Standzeit seit Connect: 0.0s.
  ```

  **Einordnung:** Standzeit "0.0s" schliesst ein Keepalive-/Timeout-
  Problem (haette erst nach ca. 30s auftreten muessen) aus - der Abbruch
  erfolgt stattdessen unmittelbar im Anschluss an die drei Aktionen nach
  dem Connect (Abo "report"-Topic, Abo "request"-Topic, "pushall"-
  Anfrage). WICHTIG: da `_on_connect()` diese drei Aktionen synchron
  ausfuehrt, bevor der Disconnect ueberhaupt verarbeitet werden kann,
  belegt die Logreihenfolge allein NICHT, dass die "pushall"-Anfrage (die
  letzte Aktion) die Ursache ist - jede der drei Aktionen, oder auch der
  CONNACK-Handshake selbst, kommt infrage. Es gibt KEINEN Zugriff auf die
  A1-Firmware-Dokumentation, um das sicher zu bestimmen.

  **Entscheidung fuer einen kontrollierten Test statt weiterer Spekulation:**
  Von den drei Aktionen ist das Abo des "request"-Topics die einzige rein
  diagnostische (siehe UEBERGABE.md v2.2.20: dient nur dem Mitlesen
  fremder `project_file`-Kommandos zur AMS-HT-Mapping-Analyse) - weder
  das "report"-Topic-Abo noch die "pushall"-Anfrage koennen ohne
  Funktionsverlust (keine Statuswerte mehr) entfallen. Es ist daher die
  einzige der drei Aktionen, die sich risikofrei probeweise aussetzen
  laesst, um sie als Ursache ein- oder auszugrenzen.

  **Fix/Experiment (reversibel, nur fuer `bambu_family == "a1"`):**
  - `_on_connect()` ueberspringt fuer A1-Drucker das Abo des eigenen
    "request"-Topics; `self._request_topic` bleibt in diesem Fall
    ungesetzt (von `_on_message()` ueber `getattr(..., None)` bereits
    abgesichert, keine Anpassung dort noetig).
  - Eine neue `[MK6-MQTT]`-Logzeile macht das Ueberspringen sichtbar.
  - "report"-Topic-Abo und "pushall"-Anfrage bleiben fuer A1-Drucker
    unveraendert bestehen - nur das diagnostische Mitlesen fremder
    Druckstart-Kommandos (praktisch relevant nur fuer AMS-HT-Mapping-
    Analyse, siehe v2.2.20) waere bei A1-Druckern dann nicht mehr
    verfuegbar, falls sich die Vermutung bestaetigt.
  - X1/P1/H2 (alle `bambu_family != "a1"`) sind unveraendert, da fuer
    diese laut Nutzer kein Problem gemeldet wurde.

  Getestet: `py_compile`; `node --check` auf dem extrahierten Script-
  Block; isolierter Test mit einem `FakeClient` fuer `bambu_family="a1"`
  (bestaetigt: nur "report"-Topic abonniert, "pushall" trotzdem gesendet,
  `_request_topic` bleibt `None`) und `bambu_family="x1"` (bestaetigt:
  Verhalten unveraendert, beide Topics abonniert); zusaetzlich bestaetigt,
  dass `_on_message()` fuer einen Report auf einem A1-Drucker ohne
  gesetztes `_request_topic` fehlerfrei durchlaeuft; Flask-Smoke-Test
  (`/`, `/api/status`) weiterhin unveraendert funktionsfaehig.

  **Ergebnis des Experiments: siehe v2.5.5 - bestaetigt.**

## v2.5.5 - A1-Verbindungsabbruch bestaetigt behoben, Firmware als Ursache ausgeschlossen

  Direkter Nachfolger von v2.5.4. Nutzer-Rueckmeldung:
  - Vergleichstest mit der deutlich aelteren v2.2.19 (vor Einfuehrung des
    "request"-Topic-Abos in v2.2.20) funktioniert beim A1 mini
    einwandfrei -> bestaetigt, dass die Drucker-Firmware selbst in
    Ordnung ist und das Problem ausschliesslich im Dashboard-seitigen
    MQTT-Client lag.
  - Mit v2.5.4 (Abo des "request"-Topics fuer A1-Drucker ausgesetzt)
    haelt die Verbindung zum A1 mini jetzt dauerhaft - sowohl im Test als
    auch im Produktivbetrieb bestaetigt.

  Damit ist der in v2.5.2 erstmals gemeldete Fall ("Status-Punkt bleibt
  bei A1 mini dauerhaft rot") vollstaendig aufgeklaert und behoben:
  - Grundursache: das seit v2.2.20 zusaetzlich zum "report"-Topic
    abonnierte eigene "request"-Topic (rein diagnostisch, fuer das
    Mitlesen fremder `project_file`-Kommandos zur AMS-HT-Mapping-
    Analyse) fuehrte beim A1 mini unmittelbar nach dem Connect zu einem
    von der Drucker-Firmware (oder deren eingebettetem Broker)
    ausgeloesten Verbindungsabbruch (`rc=7`/`MQTT_ERR_CONN_LOST`,
    Standzeit 0,0s) - X1/H2 sind davon nicht betroffen.
  - Die genaue firmwareseitige Ursache (z. B. ob die A1-Serie eine andere
    Broker-Implementierung nutzt, die ein Abo des eigenen "request"-
    Topics durch einen Client nicht toleriert) bleibt mangels Zugriff auf
    die A1-Firmware-Dokumentation unbekannt - fuer die Loesung war das
    nicht erforderlich, da das Abo ohnehin nur diagnostischen, keinen
    betrieblichen Zweck hatte.

  **Aenderung in diesem Schritt:** keine Code-Aenderung (die Logik aus
  v2.5.4 bleibt unveraendert) - lediglich Kommentare in `app.py`, die
  `[MK6-MQTT]`-Logzeile beim Ueberspringen des Subscribes sowie README
  und dieser Eintrag wurden von "Experiment"/"probeweise"/"nicht
  bestaetigt" auf einen bestaetigten, dauerhaften Fix aktualisiert.

  Getestet: `py_compile`; `node --check` auf dem extrahierten Script-
  Block; derselbe `FakeClient`-Regressionstest wie in v2.5.4 (A1: nur
  "report"-Topic abonniert, X1: beide Topics abonniert) erneut
  bestaetigt nach der Kommentaraenderung; Flask-Smoke-Test (`/`,
  `/api/status`) weiterhin unveraendert funktionsfaehig.

  **Fuer A1-Drucker weiterhin bewusst nicht verfuegbar:** die
  Mitprotokollierung fremder `project_file`-Druckstart-Kommandos (siehe
  `_log_foreign_project_file_command()`, v2.2.20) - relevant nur fuer die
  Analyse des `ams_mapping`-Formats von AMS-HT-Faechern bei gleichzeitig
  verbundenem Bambu Studio/Handy; alle anderen Funktionen (Status,
  Temperaturen, Fortschritt, Kamera, Drucksteuerung) sind fuer A1-Drucker
  unveraendert vollstaendig nutzbar.

## v2.5.6 - Sparkline-Farbe eigenstaendiger Luftfeuchte-Sensoren korrigiert

  Auf ausdruecklichen Nutzerwunsch: "Luftfeuchtigkeits Diagramme sollen
  immer blau sein auch wenn sie keinem Drucker zugeordnet sind".

  **Ursache:** `extraChip()` (druckergebundene Sensoren mit "display":
  "temperature"/"humidity", siehe v2.2.16/v2.5.1) waehlt die Sparkline-
  Klasse bereits korrekt anhand von `extra.display` (`humidity-spark` =
  blau vs. `temp-spark` = rot). `cardForStandaloneExtra()` (eigenstaendige
  Sensoren, seit v2.5.0, mit Verlaufsdiagramm seit v2.5.1) rief
  `sparklineSvg(history)` dagegen OHNE zweites Argument auf - `cssClass`
  faellt in `sparklineSvg()` dann auf den Default `'temp-spark'` (rot)
  zurueck, unabhaengig vom tatsaechlichen `display`-Feld des Sensors.
  `_validate_extra_fields()` setzt dieses Feld fuer druckergebundene UND
  eigenstaendige Sensoren identisch, das Frontend hat die Unterscheidung
  beim eigenstaendigen Fall schlicht nicht ausgewertet.

  **Fix (additiv, nur dieser eine Fall):** `cardForStandaloneExtra()`
  bestimmt `sparkClass` jetzt genau wie `extraChip()`
  (`e.display === 'humidity' ? 'humidity-spark' : 'temp-spark'`) und
  reicht sie an `sparklineSvg()` weiter. Druckergebundene Sensoren
  (bereits korrekt) sowie generische (nicht temperature/humidity)
  eigenstaendige Sensoren (weiterhin rot, da fuer sie keine andere Farbe
  gefordert war) sind unveraendert.

  Getestet: `py_compile`; `node --check` auf dem extrahierten Script-
  Block; per Regex gegen den extrahierten Script-Block bestaetigt, dass
  `cardForStandaloneExtra()` jetzt `sparkClass` nach `e.display` waehlt
  und an `sparklineSvg(history, sparkClass)` uebergibt; Flask-Smoke-Test
  (`/`, `/api/status`) weiterhin unveraendert funktionsfaehig.

## v2.6.0 - NEUES FEATURE: FarmBot (eigenstaendige, drucker-unabhaengige Warteschlange)

  Auf ausdruecklichen Nutzerwunsch: "Erweitere das Programm um eine
  mittelgroße neue Funktion ... FarmBot" (vollstaendige Anforderung
  siehe Chatverlauf) - eine eigene, von den Warteschlangen einzelner
  Drucker UNABHAENGIGE Warteschlange, die automatisch einem gerade
  freien Drucker der gewaehlten Hersteller-/Familienauswahl zugewiesen
  wird, mit automatischer Terminierung (moeglichst viele Drucke im
  Arbeitstag-Fenster) und Lastverteilung ueber mehrere passende Drucker.

  **Vor der Umsetzung per `AskUserQuestion` geklaerte, bindende
  Design-Entscheidungen** (da die Anforderung an mehreren Stellen
  mehrere sinnvolle Umsetzungen zuliess):
  - Druckdauer-Schaetzung: **nur automatisch** (aus Datei-Metadaten,
    siehe `_extract_print_duration_seconds()`, bereits bestehend seit
    v2.2.14) - Dateien, bei denen das fehlschlaegt, werden NICHT
    manuell geschaetzt, sondern bei der Sortierung ans Ende gestellt.
  - AMS-Zuordnung (Bambu): erfolgt **direkt beim Start des jeweiligen
    Druckauftrags, nach Auswahl des Druckers UND Bestaetigung der
    Verfuegbarkeit** (nicht vorher) - wortgenau die vom Nutzer gewaehlte
    Formulierung.
  - Kamera-Bestaetigung "Druckraum frei": **nur wenn der ausgewaehlte
    Drucker zuvor bereits etwas fertig gedruckt hat** (nicht bei einem
    frischen/noch nie benutzten Drucker).
  - "Naechsten Druck starten"-Knopf ausserhalb des Arbeitstag-Fensters:
    **bleibt bedienbar** - nur die automatische Umsortierung orientiert
    sich am Fenster.
  - Unterstuetzte Hersteller: **nur Bambu Lab und Ultimaker** (einzige
    Druckertypen mit bereits bestehendem automatisiertem Upload+Druck-
    start ohne Eingriff am Drucker selbst; OctoPrint/Creality bleiben
    bewusst aussen vor, siehe `FARMBOT_MANUFACTURERS`).

  **Datenmodell** (`DEFAULT_CONFIG["farmbots"]`, migriert in
  `load_config()`): je FarmBot `id`, `order`, `name_suffix`, `enabled`,
  `manufacturer`, (bei Bambu zusaetzlich `bambu_family`), `work_start`,
  `work_end`, `max_queue_days`. `PrintQueueStore` wurde dafuer um einen
  `root`-Konstruktorparameter erweitert (Default weiterhin
  `"print_queue"`, unveraendertes Verhalten fuer alle bestehenden
  Aufrufer) - `DashboardApp.farmbot_queue` ist eine zweite Instanz mit
  `root="farmbot_queue"`, nutzt also dieselbe bereits getestete Ablage-/
  Index-/Dauer-Schaetzungs-Logik (inkl. `_extract_print_duration_
  seconds()`/Thumbnail-Extraktion) ohne Code-Duplizierung, in einem
  komplett getrennten Ordner (`farmbot_queue/<farmbot_id>/`).

  **Backend (`DashboardApp`, neuer Abschnitt "FarmBot" vor
  `all_status()`):**
  - CRUD: `get_farmbots()`, `get_farmbot_cfg()`, `add_farmbot()`,
    `update_farmbot()`, `delete_farmbot()`, `_validate_farmbot_work_
    window()`, `get_farmbots_status()`.
  - Warteschlange: `get_farmbot_jobs()`, `add_farmbot_job()`,
    `delete_farmbot_job()`, `get_farmbot_job_thumbnail_path()`.
  - Terminierung: `_work_window_budget_minutes()` (Restzeit des
    Arbeitstag-Fensters), `_farmbot_status_extra()` (liefert u. a.
    `fits_in_workday` fuer die Anzeige), `_reorder_farmbot_queue()` -
    wird nach JEDEM Hinzufuegen automatisch aufgerufen: ueberfaellige
    Auftraege (>= `max_queue_days`) zuerst (laengste Wartezeit zuerst),
    danach die uebrigen nach kuerzester bekannter Druckdauer ("Shortest
    Job First" - nachweislich optimal fuer "maximale Anzahl fertig-
    gestellter Auftraege in einem Zeitbudget"), unbekannte Dauer ans
    Ende.
  - Drucker-Auswahl: `_update_bed_confirm_flags()` (erkennt je Drucker
    typ-uebergreifend den Uebergang beschaeftigt&rarr;frei ueber
    `PRINTER_BUSY_STATES`, OHNE druckerspezifische Status-Werte zu
    erraten - noetig, da Ultimakers API kein eigenes "gerade fertig
    geworden"-Signal liefert; wird bei jedem `all_status()`-Aufruf
    mitausgefuehrt, kein eigener Hintergrund-Thread), `_farmbot_
    matching_printers()`, `pick_farmbot_job()` (ermittelt OHNE
    Seiteneffekt Auftrag + freien Zieldrucker inkl. Lastverteilung
    ueber `_farmbot_print_counts`, meldet `needs_bed_confirm`),
    `assign_farmbot_job()` (fuehrt die Zuweisung tatsaechlich aus).

  **Wichtige Architekturkorrektur waehrend der Umsetzung:** urspruenglich
  war geplant, `assign_farmbot_job()` nach dem Hochladen SOFORT den
  Warteschlangen-Eintrag zu entfernen und den Lastverteilungs-Zaehler zu
  erhoehen. Tatsaechlich laufen `prepare_print_job()`/`send_ultimaker_
  print_now()` beide ASYNCHRON (Hintergrund-Thread, Erfolg erst ueber
  `_record_history_after_send()` nach abgeschlossenem FTPS-Upload/
  Druckstart) - ein sofortiges Entfernen haette bei einem fehlgeschlagenen
  Upload den Auftrag unwiederbringlich aus der Warteschlange verloren.
  Behoben nach demselben bereits bestehenden Muster wie `history_ref`/
  `queue_ref`: `prepare_print_job()` und `send_ultimaker_print_now()`
  nehmen jetzt zusaetzlich einen `farmbot_ref`-Parameter entgegen
  (`{"farmbot_id":..., "job_id":...}`), gespeichert in `_print_jobs`, und
  `_record_history_after_send()` entfernt den Warteschlangen-Eintrag samt
  Lastverteilungs-/Bett-Flag-Aktualisierung ERST NACH bestaetigtem Erfolg.

  **Unabhaengigkeit von der druckereigenen Warteschlange** (ausdruecklicher
  Nutzerwunsch: "Der Betrieb der Funktion soll unabhängig von der
  direkten Zuweisung von Druckaufträgen an Drucker über das Dashboard
  sein"): `assign_farmbot_job()` laeuft NICHT ueber `self.queue`/
  `start_next_queued_print()` (koennte mit dort bereits manuell liegenden
  Auftraegen desselben Druckers kollidieren), sondern direkt wie ein
  frischer manueller Drag&Drop-Upload auf die Drucker-Kachel selbst,
  ueber dieselben Basisfunktionen (`prepare_print_job()`/`send_
  ultimaker_print_now()`) - eine bereits laufende eigene Warteschlange
  des Zieldruckers bleibt dadurch komplett unberuehrt.

  **Flask-Routen** (`/api/farmbots*`): `GET`/`POST /api/farmbots`,
  `PUT`/`DELETE /api/farmbots/<id>`, `GET`/`POST /api/farmbots/<id>/jobs`,
  `GET /api/farmbots/<id>/jobs/<job_id>/thumbnail`,
  `DELETE /api/farmbots/<id>/jobs/<job_id>`,
  `POST /api/farmbots/<id>/pick` (Schritt 1, ohne Seiteneffekt),
  `POST /api/farmbots/<id>/assign` (Schritt 2, startet tatsaechlich).
  Bei Bambu liefert `/assign` dieselben Felder wie `/print/prepare`
  (`job_id`, `filename`, `filaments`, `ams_trays`, `total_filaments`) -
  das Frontend nutzt dafuer den **bestehenden** AMS-Dialog
  (`openAmsModal()`/`confirmAmsModal()`) samt bestehendem Bestaetigungs-
  Endpunkt `/api/printers/<id>/print/confirm` weiter, komplett ohne
  Sonderfall fuer FarmBot dort - reiner Code-Reuse.

  **Frontend:**
  - `#farmbotPanel` (neues `<div>` oberhalb von `#printerList`, da
    FarmBot keine `group_id`/Raum-Zuordnung hat) mit einer Karte
    (`.farmbot-card`) je aktiviertem FarmBot: Dropzone fuer die
    passende Dateiendung, Warteschlangen-Zaehler, "passt heute noch
    rechnerisch X von Y"-Hinweis und ein eigener "Naechsten Druck
    starten"-Knopf direkt auf der Karte.
  - Warteschlangen-Modal (`farmbotQueueModal`) - Aufbau angelehnt an
    das bestehende `queueModal` eines einzelnen Druckers, aber OHNE
    manuelle Umsortier-Pfeile (Reihenfolge ist immer automatisch).
  - Kamera-Bestaetigungs-Modal (`farmbotBedModal`) mit den zwei
    Schaltflaechen "Druckraum frei"/"Anderer Drucker" - erscheint nur,
    wenn `pick_farmbot_job()` `needs_bed_confirm: true` meldet.
  - Einstellungen-Abschnitt "FarmBot" (Anlegen/Bearbeiten/Loeschen/
    Aktivieren) mit eigenem Modal (`farmbotModal`), Aufbau angelehnt an
    das bestehende Drucker-Anlegen-Modal (identische Druckerfamilie-
    Auswahl bei Bambu).
  - `enterSettingsMode()`/`exitSettingsMode()` blenden `#farmbotPanel`
    jetzt entsprechend aus-/ein (gehoert zum Bedien-, nicht zum
    Einstellungen-Modus).

  Getestet: `py_compile`; `node --check` auf dem extrahierten Script-
  Block; Flask-Test-Client end-to-end (FarmBot anlegen/bearbeiten/
  loeschen inkl. Validierung des Arbeitstag-Fensters; Datei-Upload in
  die Warteschlange; `_reorder_farmbot_queue()` mit gemischten
  Dauern inkl. unbekannter Dauer bestaetigt korrekt sortiert
  [kuerzeste zuerst, unbekannt ans Ende]; `pick_farmbot_job()` ohne
  passenden Drucker, mit freiem Drucker und nach simuliertem
  Druckende inkl. `needs_bed_confirm: true`; vollstaendiger Ablauf
  `assign_farmbot_job()` &rarr; `start_confirm_print_job()` mit
  simulierter Drucker-Verbindung bestaetigt, dass der Warteschlangen-
  Eintrag ERST nach erfolgreichem Druckstart entfernt wird, der
  Lastverteilungs-Zaehler korrekt erhoeht wird, das Bett-Bestaetigungs-
  Flag zurueckgesetzt wird UND automatisch ein Verlaufseintrag beim
  Zieldrucker entsteht).

## v2.6.1 - FarmBot: Arbeitstag-Fenster begrenzt nur das Starten, nicht die Fertigstellung

  Auf ausdruecklichen Nutzerwunsch, als Klarstellung/Korrektur zu
  v2.6.0: "Der Arbeitstag soll auch nur für den Start des letzten
  Druckes relevant sein, da der Drucker auch außerhalb des
  Arbeitstages ohne menschlichen Bediener weiterarbeiten kann aber
  halt keine neuen Drucke starten kann."

  **Ursache:** `_farmbot_status_extra()` (liefert u. a.
  `fits_in_workday` fuer die Anzeige "passt heute noch X mal") brach
  die Aufsummierung bereits ab, wenn die Druckdauer DES GERADE
  GEPRUEFTEN Auftrags allein schon die verbleibende Restzeit im
  Arbeitstag-Fenster ueberschritt (`if dur > remaining: break`) - das
  verlangte implizit, dass auch der letzte, gerade noch rechtzeitig
  gestartete Auftrag VOR Feierabend FERTIG wird, um mitgezaehlt zu
  werden. Tatsaechlich kann ein einmal gestarteter Druck unbeaufsichtigt
  ueber das Fensterende hinaus weiterlaufen - nur das STARTEN eines
  NEUEN Auftrags soll auf das Arbeitstag-Fenster begrenzt sein. Die
  eigentliche Sortierreihenfolge selbst (`_reorder_farmbot_queue()`,
  "Shortest Job First" fuer alle nicht-ueberfaelligen Auftraege) war
  davon nicht betroffen - sie ist unabhaengig vom genauen
  Budget-Grenzwert optimal, nur die Deutung des Grenzwerts in der
  "fits"-Zaehlung war falsch.

  **Fix (additiv, nur dieser eine Zaehl-Algorithmus):**
  `_farmbot_status_extra()` zaehlt einen Auftrag jetzt bereits dann als
  "passt noch rein" (= heute noch startbar), wenn vor seinem Start noch
  positive Restzeit im Fenster uebrig ist (`remaining > 0`) - seine
  eigene Druckdauer darf diese Restzeit danach unterschreiten ODER
  ueberschreiten (dann laeuft der Drucker eben unbeaufsichtigt ueber
  Feierabend hinaus weiter); fuer den NAECHSTEN Auftrag ist die Restzeit
  dann aber verbraucht (der Drucker wird ja erst nach Feierabend wieder
  frei), die Schleife bricht beim naechsten Durchlauf ab. Docstrings von
  `_work_window_budget_minutes()`/`_reorder_farmbot_queue()` entsprechend
  klargestellt ("startbar" statt "fertigstellbar"). Frontend-Hinweistext
  in `cardForFarmbot()` (`#farmbotPanel`) umformuliert, damit er nicht
  mehr impliziert, die Auftraege muessten heute noch fertig werden.
  README Abschnitt 8 ebenfalls entsprechend ergaenzt.

  Getestet: `py_compile`; `node --check` auf dem extrahierten
  Script-Block; gezielter Regressionstest mit vier Auftraegen
  (Dauern 50/40/30 Minuten + eine Datei ohne auslesbare Dauer) und
  einem simulierten Restzeit-Budget von 100 Minuten - bestaetigt, dass
  nach der Umsortierung (kuerzeste zuerst: 30/40/50/unbekannt) jetzt
  korrekt `fits_in_workday == 3` geliefert wird (der 50-Minuten-Auftrag
  zaehlt mit, obwohl seine Druckdauer die zu diesem Zeitpunkt
  verbleibenden 30 Minuten Restzeit ueberschreitet - vorher waere hier
  faelschlich nur `2` geliefert worden); Flask-Smoke-Test (`/`,
  `/api/status`, `/api/version`, `/api/farmbots`) weiterhin
  funktionsfaehig.

## v2.7.0 - FarmBot: haendische Umsortierung der Warteschlange

  Auf ausdruecklichen Nutzerwunsch: "Es soll möglich sein die
  Reihenfolge der FarmBot Warteschlange händisch zu ändert, bei der
  nächsten hochgeladenen Datei wird wieder automatisch umsortiert."

  **Umsetzung (additiv, Aufbau 1:1 angelehnt an die bestehende
  haendische Umsortierung der Warteschlange eines einzelnen Druckers,
  siehe `reorder_print_queue()`/`moveQueueEntry()`):**
  - Backend: `DashboardApp.reorder_farmbot_queue(farmbot_id,
    ordered_job_ids)` - duenner Wrapper um `PrintQueueStore.reorder()`
    (bereits bestehend, validiert bereits, dass die uebergebene Liste
    exakt dieselbe Menge an job_ids wie die aktuelle Warteschlange
    enthaelt).
  - Neue Route `POST /api/farmbots/<id>/jobs/reorder`, Body
    `{"order": [job_id, ...]}` - Aufbau identisch zu
    `/api/printers/<id>/queue/reorder`.
  - Frontend: im Warteschlangen-Modal (`farmbotQueueModal`) jeder
    Eintrag jetzt mit ▲/▼-Schaltflaechen (`moveFarmbotQueueEntry()`,
    Aufbau identisch zu `moveQueueEntry()`), plus Hinweistext, dass die
    naechste hochgeladene Datei die Reihenfolge wieder automatisch
    ueberschreibt.

  **Kein Aenderungsbedarf am automatischen Umsortieren selbst:**
  `DashboardApp.add_farmbot_job()` ruft bereits seit v2.6.0 nach JEDEM
  Hinzufuegen unbedingt `_reorder_farmbot_queue()` auf - das
  "automatisch wieder umsortieren beim naechsten Upload" war also
  bereits vorhandenes Verhalten und musste nicht separat umgesetzt
  werden, nur die haendische Zwischenstufe fehlte bisher.

## v2.8.0 - NEUES FEATURE: Mehrsprachige Oberflaeche (de/en/fr/es/zh/ja/tr) + Erststart-Sprachauswahl

  Auf ausdruecklichen Nutzerwunsch: "Erweiter die Software um die
  Moeglichkeit in den Einstellungen die gesamte Oberflaeche zwischen
  deutsch, Englisch und 4-5 weiteren verbreitete Sprachen umzuschalten.
  Wenn das Programm beim Start keine config Datei findet soll die
  spracheinstelling als erstes bei oeffnen der Seite angezeigt werden."

  **Vorab per `AskUserQuestion` geklaerte Scope-Entscheidungen (beide
  bindend fuer die gesamte Umsetzung):**
  1. Zusaetzliche Sprachen (ueber Deutsch/Englisch hinaus): Franzoesisch,
     Spanisch, Chinesisch, Japanisch, Tuerkisch - zusammen mit
     Deutsch/Englisch also 7 Sprachen (`de`, `en`, `fr`, `es`, `zh`,
     `ja`, `tr`).
  2. Uebersetzungstiefe: NUR die Oberflaeche (Labels, Schaltflaechen,
     Hinweis-/Platzhaltertexte) - Fehlermeldungen vom Server
     (`jsonify({"error": ...})`, ca. 150+ Stellen im Python-Teil)
     bleiben bewusst aussen vor und sind weiterhin ausschliesslich
     Deutsch. Das ist eine bewusste, dem Nutzer so kommunizierte
     Einschraenkung, kein Versehen - eine vollstaendige Uebersetzung
     aller Server-Fehlermeldungen in 7 Sprachen haette den Umfang dieser
     Aenderung um ein Vielfaches gesprengt und widerspricht dem additiven,
     risikoarmen Charakter der bisherigen Aenderungen an diesem Projekt.

  **Backend (Python-Teil):**
  - `SUPPORTED_LANGUAGES = ("de", "en", "fr", "es", "zh", "ja", "tr")`
    (Modulkonstante, neben `FARMBOT_MANUFACTURERS`).
  - `DEFAULT_CONFIG["language"] = "de"`.
  - `CONFIG_WAS_FRESH` (Modul-Flag, `bool`): wird in `load_config()` auf
    `True` gesetzt, wenn beim Aufruf (= Programmstart) noch KEINE
    `config.json` existierte (und dann sofort eine mit den
    Default-Werten angelegt) - sonst bleibt es `False`. Einziger Zweck:
    `DashboardApp.get_settings()` liefert dieses Flag unter
    `"first_run"` an das Frontend, das daraus ableitet, ob die
    Erststart-Sprachauswahl angezeigt werden muss. Wird bei jedem
    erfolgreichen `update_language()`-Aufruf (= erstes Speichern von
    Einstellungen, ueblicherweise die Sprachauswahl selbst) wieder auf
    `False` gesetzt, damit ein spaeterer Neustart des Prozesses die
    Auswahl nicht erneut zeigt (die `config.json` existiert dann ja
    bereits).
  - `load_config()`: validiert `cfg["language"]` gegen
    `SUPPORTED_LANGUAGES` (faellt bei unbekanntem/fehlendem Wert auf
    `"de"` zurueck) - schuetzt vor einer manuell fehlerhaft editierten
    `config.json`.
  - `DashboardApp.get_settings()` liefert jetzt zusaetzlich `"language"`
    und `"first_run"` (siehe oben); `DashboardApp.update_language(lang)`
    validiert, speichert und setzt `CONFIG_WAS_FRESH` zurueck.
  - `PUT /api/settings` akzeptiert zusaetzlich das Feld `"language"`
    (unabhaengig von `"history_max_jobs"`, beide koennen auch einzeln
    gesendet werden); bei unbekanntem Sprachcode `400` mit
    `{"error": "Unbekannter Sprachcode."}`.

  **Frontend (eingebettetes `<script>` in `INDEX_HTML`):**
  - Jedes uebersetzbare, STATISCH im HTML vorhandene Element (Header,
    alle Einstellungs-Abschnitte, alle Modals) wurde mit
    `data-i18n="<key>"` (Textinhalt), `data-i18n-placeholder="<key>"`
    (Platzhalter von `<input>`) bzw. `data-i18n-title="<key>"`
    (`title`-Attribut/Tooltip) markiert - der im HTML stehende
    deutsche Text bleibt dabei als Fallback/Lesbarkeit im Quellcode
    erhalten, wird aber beim Start durch `applyTranslations()`
    ueberschrieben.
  - Jede DYNAMISCH per JavaScript erzeugte Oberflaeche (Drucker-/Kamera-/
    FarmBot-Kacheln, Verwaltungslisten, generierte Modal-Inhalte) nutzt
    stattdessen direkt `t('<key>', vars)` innerhalb der jeweiligen
    Template-Strings (`cardForPrinter()`/`cardForCamera()`/
    `cardForStandaloneExtra()`/`cardForFarmbot()`/`tempChip()`/
    `refreshPrinterManageList()`/`refreshFarmbotManageList()`/
    `renderExtras()`/`renderHistoryEntries()`/`openFarmbotQueueModal()`
    usw.) - ein nachtraegliches `applyTranslations()` waere hier
    wirkungslos, da diese Bereiche bei jedem `refresh()`-Zyklus (alle
    2,5 s) per `innerHTML` komplett neu aufgebaut werden und daher
    automatisch in der jeweils aktuellen Sprache erscheinen.
  - `t(key, vars)`: liefert `I18N[currentLang][key]`, faellt bei
    fehlendem Key auf `I18N.de[key]` zurueck (und als letzte Stufe auf
    den Key selbst, damit die Oberflaeche nie "undefined" anzeigt);
    `vars` (optionales Objekt) ersetzt `{platzhalter}`-Muster im Text
    per einfachem String-Replace (siehe z. B. `farmbot_sub_bambu`,
    `farmbot_fits_text` mit `{fits}`/`{total}`).
  - `I18N`: ein Objekt mit den 7 Sprachcodes als Top-Level-Keys, je
    7 Sprachen mit identischem Key-Satz (129 Keys je Sprache, per
    Vollstaendigkeits-Check in Node.js verifiziert - siehe Testprotokoll
    unten).
  - `LANGUAGE_NAMES`: native Sprachbezeichnungen (Deutsch/English/
    Francais/Espanol/中文/日本語/Turkce) fuer das `<select
    id="languageSelect">` im Einstellungen-Bereich UND fuer die
    Erststart-Sprachauswahl - bewusst NICHT uebersetzt, da beim
    Erststart die Zielsprache per Definition noch nicht feststeht.
  - `applyTranslations()`: wendet die aktuelle Sprache auf alle
    `data-i18n*`-Elemente an, setzt zusaetzlich `document.documentElement
    .lang`.
  - `changeLanguage(lang, skipSave)`: setzt `currentLang`, ruft
    `applyTranslations()` auf, baut alle bereits gezeichneten
    dynamischen Bereiche (Kacheln + alle Verwaltungslisten) sofort neu
    auf (statt auf den naechsten periodischen `refresh()` zu warten) und
    speichert die Wahl per `PUT /api/settings` (ausser `skipSave` ist
    gesetzt - genutzt von der Erststart-Auswahl, die danach ohnehin
    sofort `changeLanguage()` MIT Speichern aufruft, der Parameter
    existiert fuer moegliche zukuenftige Vorschau-Zwecke).
  - `showFirstRunLanguagePicker()`: baut ein Overlay mit einer
    Schaltflaeche je Sprache (Beschriftung = `LANGUAGE_NAMES`, siehe
    oben) und einem sprachneutralen Kopftext ("Sprache / Language /
    Langue / Idioma / 语言 / 言語 / Dil"); wird NUR aufgerufen, wenn
    `/api/settings` beim Seitenaufbau `first_run: true` liefert.
  - Bootstrap am Dateiende umgebaut: `initLanguageAndStart()` (ersetzt
    die bisherigen direkten Aufrufe von `setLayoutCols()`/
    `loadVersion()`/`refresh()`/`setInterval()`) laedt zuerst
    `/api/settings`, setzt `currentLang` entsprechend, ruft
    `applyTranslations()`/`populateLanguageSelect()` auf, zeigt bei
    Bedarf die Erststart-Auswahl und startet erst DANACH den normalen
    Seitenaufbau (`refresh()` + Intervall) - verhindert ein kurzes
    Aufblitzen der falschen Sprache beim Laden.
  - `refreshSettingsPanel()`: synchronisiert `currentLang` zusaetzlich
    mit dem vom Server gemeldeten Wert (falls z. B. ueber ein anderes
    Geraet/Browser-Tab geaendert) und ruft `populateLanguageSelect()`
    auf, damit das Dropdown immer den tatsaechlich aktiven Wert zeigt.

  **Getestet (siehe auch Abschnitt 6, Punkt 4 fuer das allgemeine
  Testvorgehen):**
  - `python3 -m py_compile app.py` - fehlerfrei.
  - `node --check` auf den extrahierten `<script>`-Inhalt - fehlerfrei.
  - Flask-Test-Client in einer isolierten `/tmp`-Kopie (siehe
    Testvorgehen in Abschnitt 6): `GET /api/settings` liefert bei
    frischer (nicht existierender) `config.json` `first_run: true` und
    `language: "de"`; `PUT /api/settings` mit `{"language": "en"}`
    speichert, setzt `first_run` auf `false` und wird danach auch beim
    naechsten `GET` so zurueckgegeben; `PUT` mit einem unbekannten Code
    (`"xx"`) liefert `400`; `GET /` liefert weiterhin `200` und enthaelt
    sowohl `languageSelect` als auch die `I18N`-Definition; alle 7
    Sprachcodes einzeln per `PUT` erfolgreich gesetzt.
  - Node.js-Vollstaendigkeits-Check: das `I18N`-Objektliteral wurde aus
    dem extrahierten Skript isoliert ausgewertet und fuer alle 7
    Sprachen gegen die 129 Keys der deutschen Referenz verglichen - kein
    Key fehlt oder ist ueberzaehlig in irgendeiner Sprache.
  - Manuell durchgegangen: alle per `data-i18n*` markierten HTML-Stellen
    und alle `t()`-Aufrufe im JS wurden gegen die 129 definierten Keys
    abgeglichen (keine verwendeten, aber undefinierten Keys; keine
    definierten, aber ungenutzten Keys ausser den drei Temperatur-Keys,
    die ueber eine Lookup-Tabelle statt eines woertlichen `t(...)`-
    Aufrufs referenziert werden).

  Getestet: `py_compile`; `node --check` auf dem extrahierten
  Script-Block; Flask-Test-Client end-to-end (drei Auftraege anlegen,
  per `/jobs/reorder` haendisch umsortieren und die neue Reihenfolge
  bestaetigt pruefen; eine unvollstaendige/ungueltige Reihenfolge wird
  mit HTTP 409 abgelehnt und die Warteschlange bleibt dabei
  unveraendert; ein weiterer Datei-Upload loest danach wie erwartet
  wieder die automatische Neusortierung aus).

## v2.9.0 - NEUES FEATURE: laufenden Druck abbrechen

  Auf ausdruecklichen Nutzerwunsch: "Passe das Dashboard so an das ein
  laufender Druck abgebrochen werden kann."

  **Vorgehen:** fuer jeden Druckertyp erst recherchiert, ob/wie ein
  Abbruch-Befehl offiziell dokumentiert ist (Projekt-Konvention: keine
  geratenen Protokolldetails), dann je eine neue Methode auf der
  jeweiligen `*Connection`-Klasse ergaenzt, zusammengefuehrt ueber einen
  einzigen Dispatch (`DashboardApp.abort_print()`):

  - **Bambu Lab** (`PrinterConnection.request_stop_print()`): MQTT-Befehl
    `{"print": {"sequence_id": "0", "command": "stop", "param": ""}}`,
    gesendet auf `device/<serial>/request` - exakt dieselbe
    "print"-Befehlsstruktur wie beim bereits bestehenden Druckstart
    (`_request_print()`, `"command": "project_file"`). Quelle: die in
    diesem Projekt bereits seit v1.5.6 als vertrauenswuerdig zitierte
    Referenzbibliothek `bambulabs_api`
    (`PrinterMQTTClient.stop_print()`) sendet exakt dieses Payload.
  - **Ultimaker** (`UltimakerConnection.abort_print()`): `PUT
    /api/v1/print_job/state` mit `{"target": "abort"}`, offiziell
    dokumentiert in der am Drucker selbst abrufbaren Swagger-Doku
    (`/docs/api/`, siehe Klassendoku). Verlangt dieselbe Digest-
    Authentifizierung wie der bestehende Druckstart (`send_print()`) -
    die Challenge wird bewusst ueber die bereits bestehende Probe gegen
    `/api/v1/print_job` geholt (`_digest_challenge_or_none()`, UNVERAENDERT
    gelassen) statt eine zweite, identische Probe gegen
    `/print_job/state` zu bauen: laut RFC 2617 gilt eine Digest-Challenge
    fuer den gesamten "Protection Space" (hier: alle schreibenden
    Endpunkte desselben Druckers), nicht nur fuer den einen Pfad, ueber
    den sie angefragt wurde.
  - **OctoPrint** (`OctoPrintConnection.cancel_print()`): `POST /api/job`
    mit `{"command": "cancel"}` - offiziell dokumentierter Endpunkt
    ("Issue a job command", docs.octoprint.org/en/master/api/job.html).
    `OctoPrintConnection` war bisher rein lesend (nur `_get()`) - erste
    schreibende Methode dieser Klasse.
  - **Creality/Klipper** (`CrealityConnection.cancel_print()`): `POST
    /printer/print/cancel` - offiziell dokumentierter Moonraker-Endpunkt
    (moonraker.readthedocs.io, "Printer Administration"). Ebenfalls
    erste schreibende Methode dieser bisher rein lesenden Klasse.
  - **Formlabs** (Drucker/Wash L/Cure L): bewusst NICHT unterstuetzt.
    Druckauftraege werden bei diesem Typ nicht ueber das Dashboard
    gestartet (siehe README-Tabelle, Spalte "Druck per Drag & Drop" -
    "-"), sondern lokal per PreForm - fuer einen Fernabbruch gibt es
    keinen von der Formlabs Local API offiziell dokumentierten
    Endpunkt. Ein geratener Endpunkt waere ein Verstoss gegen die
    Projekt-Konvention.

  `DashboardApp.abort_print(printer_id)` dispatcht rein nach
  `printer["type"]` auf die passende Connection-Methode, faengt jede
  Exception der jeweiligen Methode ab und reicht deren Meldung als
  Fehlertext durch (`(False, str(e))`) - fuer einen unbekannten/nicht
  verbundenen Drucker oder einen nicht unterstuetzten Typ liefert es
  direkt `(False, "<erklaerender Text>")`.

  Neue Route `POST /api/printers/<id>/print/abort` - bewusst ein
  eigener Pfad, NICHT `/print/cancel` (der Pfad existiert bereits seit
  MK5/MK6 fuer einen anderen Zweck: dort wird nur ein vorbereiteter,
  aber noch nicht bestaetigter Auftrag verworfen, BEVOR er ueberhaupt
  an den Drucker gesendet wurde - siehe `api_print_cancel()`/
  `cancel_print_job()`. `/print/abort` bricht dagegen einen auf dem
  Drucker BEREITS LAUFENDEN Druck ab. Beide Routen bewusst
  nebeneinander bestehen gelassen, um den bestehenden, funktionierenden
  Vorbereitungs-Abbruch nicht anzufassen).

  **Frontend:** neuer "Abbrechen"-Knopf (`abortButtonHtml()`) im
  `progress-row` jeder Drucker-Karte der vier unterstuetzten Typen
  (Bambu/OctoPrint/Creality/Ultimaker - NICHT in der Formlabs-Karte).
  Erscheint nur, wenn `stateClass(p.gcode_state)` gerade `"running"`
  oder `"paused"` ist (dieselbe Zustandsmenge, die auch den
  laufend/pausiert-Badge einfaerbt) - verhindert einen Klick ins Leere
  (Drucker meldet sonst nur eine fuer den Nutzer verwirrende
  "kein Druckauftrag aktiv"-Fehlermeldung). `abortPrint(printerId)`
  fragt per `confirm()` (uebersetzter Text, `t('confirm_abort_print')`)
  noch einmal nach, bevor `POST /print/abort` gesendet wird - der
  Abbruch ist nicht rueckgaengig zu machen. Neue i18n-Keys
  (`btn_abort_print`, `confirm_abort_print`, `toast_abort_sent`,
  `toast_abort_failed`, `toast_abort_network_error`) in allen 7
  Sprachen ergaenzt (siehe v2.8.0) - Fehlertext vom Server selbst
  (`data.error`) bleibt wie bei allen anderen Server-Fehlermeldungen
  auf Deutsch, nur der umgebende Toast-Fallback/die Bestaetigung sind
  uebersetzt.

  **Getestet:** `python3 -m py_compile app.py` - fehlerfrei; `node
  --check` auf dem extrahierten `<script>`-Block - fehlerfrei;
  Node.js-Vollstaendigkeits-Check (134 Keys je Sprache, alle 7 Sprachen
  identisch); Flask-Test-Client in isolierter `/tmp`-Kopie:
  `POST /api/printers/<unbekannt>/print/abort` liefert `400` mit
  erklaerender Fehlermeldung; `GET /` enthaelt weiterhin `abortButtonHtml`
  und `print/abort`. Zusaetzlich `DashboardApp.abort_print()` direkt
  gegen vier eingeschleuste Fake-Connection-Objekte (je eines pro
  unterstuetztem Typ) getestet: jede ruft nachweislich die fuer ihren
  Typ richtige Methode auf (`request_stop_print`/`cancel_print`/
  `abort_print`); ein Formlabs-Drucker liefert `(False, ...)` mit der
  "nicht unterstuetzt"-Meldung; eine Exception innerhalb der
  Connection-Methode (simuliert: "MQTT kaputt") wird unveraendert als
  Fehlertext durchgereicht. Kein Test gegen echte Drucker-Hardware
  moeglich (wie bei allen reinen Protokoll-Implementierungen in diesem
  Projekt ohne Zugriff auf das jeweilige Geraet).

## v2.10.0 - NEUES FEATURE: mehrere AMS-Einheiten pro Drucker unterscheiden

  Auf ausdruecklichen Nutzerwunsch: "Passe das Programm so an das man wenn
  mehrere AMS an einen Drucker angeschlossen sind erkennen kann welche
  Materialrollen zusammen in einem AMS sind."

  **Analyse vor der Umsetzung:** zuerst geprueft, ob ueberhaupt
  Backend-Aenderungen notwendig sind. Ergebnis: NEIN. Bambu-Drucker melden
  AMS-Faecher per MQTT bereits als Liste von Einheiten
  (`report["ams"]["ams"]`), jede mit eigener `"id"` und einer `"tray"`-Liste;
  `_apply_print_report()` baut daraus bereits pro Fach einen String
  `"<ams_unit_id>-<tray_id>"` (z. B. `"0-0"`, `"1-2"`) als `"slot"`-Feld, und
  `preview_print()` reicht dieses `"slot"`-Feld bereits unveraendert an das
  Frontend weiter (fuer den Zuweisungs-Dialog). Die Einheiten-Information war
  also bereits durchgehend vorhanden, wurde im Frontend bisher aber schlicht
  nicht ausgewertet. Entsprechend wurden ausschliesslich das eingebettete
  JS/CSS in `app.py` geaendert, kein Python-Code.

  **Neue JS-Hilfsfunktionen** (vor `renderAms()` ergaenzt):
  - `amsUnitIdFromSlot(slot)`: extrahiert die Einheiten-ID aus dem
    bestehenden `"<unit>-<tray>"`-Konventions-String (Split bei `"-"`,
    erster Teil).
  - `amsUnitLabel(rawId)`: liefert die Anzeigebeschriftung - `"AMS HT"` ab
    ID 128 (deckt sich mit dem bereits bestehenden Code-Kommentar zur
    AMS-HT-Sonderbehandlung bei der Flat-Index-Berechnung: Einheiten-ID
    >= 128 = Humidity Tower, genau 1 Fach, NICHT die normale
    "*4 pro Einheit"-Formel), sonst `"AMS <id>"`.
  - `groupAmsBySlotUnit(ams)`: gruppiert eine flache Fach-Liste anhand von
    `amsUnitIdFromSlot()` in der Reihenfolge, in der die Einheiten zuerst
    auftreten (kein Sortieren/Raten einer physischen Verkabelungsreihenfolge
    - es wird nur die vom Drucker gemeldete Gruppierung sichtbar gemacht).

  **`renderAms()` (Drucker-Karte) umgebaut:** Faecher werden jetzt ueber
  `groupAmsBySlotUnit()` gruppiert gerendert; eine Einheiten-Beschriftung
  (`.ams-unit-label`) erscheint nur, wenn mehr als eine Einheit erkannt
  wurde (`groups.length > 1`) - bei nur einer Einheit bleibt die Ausgabe
  byte-identisch zur Vorversion. Die Feuchte-Anzeige (`humidityChip()`) wird
  jetzt pro Einheit einzeln unter der jeweiligen Gruppe gerendert statt wie
  bisher gesammelt am Ende - dazu wird `amsUnits` (die bereits bestehende
  Liste mit `humidity`/`humidity_raw` je Einheit) per `id` in eine Lookup-Map
  umgebaut. Neue CSS-Regeln `.ams-unit-group`/`.ams-unit-label` (gestrichelte
  Trennlinie zwischen Gruppen, dezente Mono-Font-Beschriftung in
  Kapitaelchen).

  **`amsRowHtml()` (Zuweisungs-Dialog, gemeinsam genutzt von Drag & Drop-
  Druckstart, Reprint und FarmBot-Zuweisung - 5 Aufrufstellen) ebenfalls
  umgebaut:** wird mehr als eine Einheit unter den verfuegbaren Faechern
  erkannt (`distinctUnits.size > 1`), bekommt sowohl das vorgeschlagene Fach
  als auch jede Option in der "anderes Fach waehlen"-Dropdown-Liste eine
  Einheiten-Beschriftung vorangestellt; die Dropdown-Optionen werden
  zusaetzlich per `<optgroup label="...">` nach Einheit gruppiert. Bei nur
  einer Einheit bleibt Text/Verhalten exakt wie bisher (`"AMS-Fach <n>"`
  ohne Einheiten-Praefix, keine `<optgroup>`-Verschachtelung).

  **Versionsnummer:** als MINOR eingestuft (neue, aber additive
  Nutzer-sichtbare Faehigkeit; kein Bugfix, kein Breaking Change) - analog
  zur Einstufung von v2.9.0 (Druckabbruch) als MINOR trotz "nur" additiver
  Frontend-Logik.

  **Getestet:** `python3 -m py_compile app.py` - fehlerfrei; `node --check`
  auf dem extrahierten `<script>`-Block - fehlerfrei; gezielte
  vm-basierte Funktionstests fuer `amsUnitIdFromSlot()`/`amsUnitLabel()`/
  `groupAmsBySlotUnit()` mit synthetischen Mehrfach-Einheiten-Daten
  (inkl. AMS HT, ID >= 128); Test auf Backend-Seite: ein synthetischer
  MQTT-Report mit zwei AMS-Einheiten durch eine echte
  `PrinterConnection._apply_print_report()`-Instanz geschickt und
  bestaetigt, dass das resultierende `"slot"`-Feld korrekt
  `"<unit>-<tray>"` fuer beide Einheiten liefert; Flask-Test-Client in
  isolierter `/tmp`-Kopie: `GET /` liefert weiterhin 200 und enthaelt die
  neuen Funktionsnamen. Kein Test gegen echte Mehrfach-AMS-Hardware
  moeglich (wie bei allen Protokoll-/Daten-Implementierungen in diesem
  Projekt ohne Zugriff auf das jeweilige Geraet) - die Gruppierungslogik
  selbst haengt aber nicht von echter Hardware ab, da sie ausschliesslich
  auf dem bereits bestehenden, unveraenderten `"slot"`-Datenformat
  aufsetzt.

## v2.10.1 - BUGFIX: FFmpeg-Download im macOS-Build robuster gemacht

  Auf Meldung des Nutzers: "Der build für Mac schlägt fehl." Log-Auszug
  des fehlgeschlagenen Schritts zeigte `unzip`-Fehler
  "End-of-central-directory signature not found" beim Entpacken von
  `ffmpeg_dl/ffmpeg.zip`.

  **Ursache:** im Workflow-Schritt "macOS - FFmpeg herunterladen"
  (`.github/workflows/build-exe.yml`) wurde bisher
  `curl -sL "https://evermeet.cx/ffmpeg/getrelease/zip" -o
  ffmpeg_dl/ffmpeg.zip` verwendet - `-s` (silent) und `-L` (Redirects
  folgen) OHNE `-f` (fail on HTTP error). Liefert evermeet.cx einen
  HTTP-Fehler- oder Block-Statuscode (z. B. 403/429) statt des
  Archivs, speichert curl den Antwort-Body trotzdem klaglos als
  `ffmpeg.zip` ab - `unzip` scheitert dann an einer Datei, die gar
  kein ZIP-Archiv ist, mit der oben genannten, fuer das eigentliche
  Problem wenig aussagekraeftigen Fehlermeldung.

  **Fix (nur `.github/workflows/build-exe.yml`, kein `app.py`-Code):**
  - `curl -fL --retry 5 --retry-delay 8 --retry-all-errors`: `-f`
    laesst curl bei einem echten HTTP-Fehlercode sofort mit klarer
    Fehlermeldung abbrechen statt eine ungueltige Datei zu erzeugen;
    `--retry`/`--retry-all-errors` wiederholt den Download zunaechst
    mehrfach, falls es sich nur um ein vorübergehendes Problem
    (Rate-Limit, kurzer Ausfall) handelt.
  - Browser-User-Agent ergaenzt (`-A "Mozilla/5.0 ..."`), da manche
    Anbieter automatisierte Downloads ohne Browser-UA blockieren.
  - Zusaetzliche, von curls Exit-Code unabhaengige Pruefung, ob die
    heruntergeladene Datei tatsaechlich mit der ZIP-Magic `"PK"`
    beginnt, bevor `unzip` ueberhaupt aufgerufen wird - im Fehlerfall
    werden die ersten 300 Byte der Antwort zur Diagnose ausgegeben
    statt der kryptischen unzip-Meldung.

  **Getestet:** YAML-Syntax des Workflows mit `python3 -c "import
  yaml; yaml.safe_load(...)"` geprueft - fehlerfrei; die neue
  Shell-Logik (PK-Magic-Pruefung, `find`/`unzip`-Pfad) isoliert in
  `/tmp` mit zwei synthetischen Faellen durchgetestet (ungueltige
  Antwort [HTML-Fehlerseite] wird korrekt als Fehler erkannt; ein
  echtes, minimal befuelltes ZIP wird korrekt akzeptiert und das
  enthaltene Binary gefunden). Kein Test gegen den echten
  GitHub-Actions-Runner/evermeet.cx moeglich (kein Zugriff auf das
  CI-System von hier aus) - ob evermeet.cx aktuell nur vorübergehend
  oder dauerhaft blockiert/ausgefallen ist, bleibt offen; der Fix
  sorgt in beiden Faellen zumindest fuer eine klar lesbare
  Fehlermeldung statt der bisherigen unzip-Kryptik.

  **Versionsnummer:** auf Nutzerwunsch ("gib immer eine
  Versionsnummer mit aus") erhaelt nun auch diese reine CI/Workflow-
  Aenderung (ohne `app.py`-Code) eine Versionsnummer - als PATCH
  eingestuft (Bugfix, keine neue Faehigkeit, kein Breaking Change).

## v2.10.2 - BUGFIX: macOS-Build schlaegt bei totem FFmpeg-Download nicht mehr komplett fehl

  Trotz v2.10.1 schlug der naechste tatsaechliche Lauf weiterhin fehl -
  jetzt aber mit einer klaren curl-Meldung statt der alten unzip-
  Kryptik: `curl: (56) The requested URL returned error: 410` (mehrfach,
  auch nach allen Retries). Nutzer-Rueckmeldung dazu: "übernimm den
  teil aus V2.9.0 dort hat alles funktioniert".

  **Pruefung, ob ein Rueckbau auf den alten (seit v2.2.22 unveraenderten)
  Code tatsaechlich helfen wuerde:** NEIN. HTTP 410 ("Gone") wird vom
  evermeet.cx-Server selbst fuer genau diesen Endpunkt
  (`/ffmpeg/getrelease/zip`) zurueckgegeben - das ist kein
  Rate-Limit/Block (das waere 403/429), sondern die explizite Aussage
  des Servers, dass die Ressource dauerhaft entfernt wurde. Ein
  Rueckbau auf die alte `-sL`-ohne-`-f`-Variante wuerde das Problem
  nicht loesen, sondern nur wieder hinter der alten, nicht
  aussagekraeftigen unzip-Fehlermeldung verstecken. Die oeffentliche
  Info-Seite von evermeet.cx (nicht der Download-Endpunkt selbst)
  listete den Endpunkt zum Pruefzeitpunkt zwar weiterhin als
  dokumentiert, was signalisiert, dass sich die tatsaechliche
  Serverantwort und die eigene Doku der Quelle (zumindest vorlaeufig)
  auseinanderbewegt haben.

  Eine alternative, zuverlaessig **verifizierte** Download-Quelle fuer
  ein natives macOS-arm64-FFmpeg-Binary konnte in der verfuegbaren Zeit
  NICHT mit hinreichender Sicherheit ermittelt werden (Kandidat
  `eugeneware/ffmpeg-static` auf GitHub Releases bezieht seine
  Apple-Silicon-Builds laut eigener Doku von osxexperts.net, aber das
  exakte Asset-Namensschema liess sich nicht verifizieren) - gemaess
  Projekt-Konvention ("keine geratenen Protokoll-/API-Details") wurde
  bewusst darauf verzichtet, eine ungeprüfte URL einzubauen.

  **Stattdessen gewaehlter Fix:** der FFmpeg-Download-Schritt bricht
  bei endgueltigem Fehlschlag (nach allen Retries) nicht mehr den
  gesamten Workflow ab (`set +e` um den curl-Aufruf, kein `exit 1`
  mehr am Ende dieses Schritts), sondern gibt nur eine
  `::warning::`-Zeile im Workflow-Log aus und baut OHNE FFmpeg weiter.
  Der nachfolgende Zip-Schritt prueft jetzt per `[ -f dist/ffmpeg ]`,
  ob die Datei vorhanden ist, und packt je nach Ergebnis zwei oder drei
  Dateien ins Zip (`DruckerDashboard-v<Version>-macos-arm64.zip`).
  Begruendung fuer diese Abwaegung: `app.py` toleriert ein fehlendes
  FFmpeg bereits zur Laufzeit vollstaendig (`_find_ffmpeg_binary()`,
  siehe README Abschnitt 6/7) - betroffen ist ausschliesslich die
  Kamera der X1/P1/P2/H2/X2-Serie, mit klarer Fehlermeldung im
  Kamera-Fenster statt Absturz; alle anderen Funktionen (inkl.
  A1-Kamera, Druckstart, Abbruch, AMS-Anzeige, FarmBot usw.) bleiben
  voll funktionsfaehig. Ein kompletter Build-Abbruch fuer ein bereits
  anderweitig abgefangenes, nicht-kritisches Feature waere
  unverhaeltnismaessig. Der Download-Versuch inkl. Retry- und
  PK-Magic-Pruefung aus v2.10.1 bleibt vollstaendig erhalten - sobald
  die Quelle wieder erreichbar ist, wird FFmpeg automatisch wieder
  eingebettet, ohne dass dafuer etwas am Workflow geaendert werden
  muss.

  README.md (Abschnitt 0, neuer Hinweisblock) ergaenzt: beschreibt
  dieses Verhalten fuer Nutzer, die ein Zip ohne FFmpeg bekommen und
  sich fragen, warum die X1/P1/P2/H2/X2-Kamera nicht funktioniert.

  **Getestet:** YAML-Syntax erneut mit `python3 -c "import yaml;
  yaml.safe_load(...)"` geprueft - fehlerfrei; die neue Shell-Logik
  isoliert in `/tmp` mit drei synthetischen Faellen durchgetestet
  (curl schlaegt fehl/Exit-Code != 0 -> Warnung + kein `dist/ffmpeg`;
  curl liefert 200 aber eine HTML-Fehlerseite statt Zip -> ebenfalls
  Warnung + kein `dist/ffmpeg`; curl liefert ein gueltiges Zip ->
  FFmpeg wird wie bisher eingebettet) - alle drei Faelle verhalten
  sich korrekt. Zusaetzlich der Zip-Schritt isoliert mit und ohne
  vorhandenes `dist/ffmpeg` getestet (`unzip -l` zeigt im einen Fall
  2, im anderen 3 Dateien im resultierenden Zip - jeweils korrekt).
  Kein Test gegen den echten GitHub-Actions-Runner moeglich (kein
  Zugriff auf das CI-System von hier aus) - ob/wann evermeet.cx wieder
  erreichbar ist, bleibt offen und wird durch dieses Verhalten nicht
  mehr blockierend fuer den restlichen Build.

## v2.10.3 - BUGFIX: vorgeschlagenes AMS-Fach fehlte in der "andere Wahl"-Dropdown

  Auf ausdruecklichen Nutzerwunsch: "Bei der manuellen
  materalzuweisung für einen Druck sollen alle Fächer des ams
  angezeigt werden auch das automatisch ausgewählte sonst ist die
  Ansicht verwirrend."

  **Ursache:** in `amsRowHtml()` (Zuweisungs-Dialog: Drag & Drop-
  Druckstart, Reprint, FarmBot-Zuweisung) wurde das vom Slicer/der
  Datei vorgeschlagene Fach (`filament.suggested_tray`) bisher aus der
  "Anderes Material aus dem AMS waehlen"-Dropdown herausgefiltert
  (`otherTrays = amsTrays.filter(t => t.flat_index !== suggested)`) -
  die Annahme war, es stehe ja schon oben als eigene Vorschlag-Zeile.
  In der Praxis fehlte dadurch in der Dropdown-Liste einfach ein Fach,
  ohne dass fuer den Nutzer erkennbar war, warum - gerade beim
  Vergleichen von Restmengen/Farben zwischen den Faechern verwirrend.

  **Fix:** die Dropdown-Liste zeigt jetzt IMMER alle vorhandenen
  AMS-Faecher an (kein Filtern nach `suggested` mehr), das
  vorgeschlagene Fach bekommt zusaetzlich den Hinweis "(Vorschlag)"
  direkt im Options-Text, damit weiterhin erkennbar bleibt, welches
  das automatisch gewaehlte ist. Waehlt der Nutzer es ueber die
  Dropdown-Liste statt ueber die separate Vorschlag-Radiobox aus,
  landet funktional derselbe `flat_index` im Request - kein
  Unterschied im Backend-Verhalten, nur eine vollstaendigere Anzeige.
  Die bestehende `<optgroup>`-Gruppierung nach AMS-Einheit (seit
  v2.10.0) bleibt unveraendert erhalten und wirkt jetzt auch auf das
  vorgeschlagene Fach, falls mehrere Einheiten angeschlossen sind.

  **Getestet:** `python3 -m py_compile app.py` - fehlerfrei; `node
  --check` auf dem extrahierten `<script>`-Block - fehlerfrei; direkter
  vm-basierter Funktionstest von `amsRowHtml()` mit zwei synthetischen
  Faellen (eine AMS-Einheit mit 3 Faechern; zwei AMS-Einheiten mit
  Vorschlag in der zweiten Einheit) - in beiden Faellen liefert die
  Dropdown-Liste korrekt alle 3 Faecher inkl. des als "(Vorschlag)"
  markierten vorgeschlagenen Fachs, `<optgroup>`-Gruppierung bleibt im
  Mehrfach-Einheiten-Fall erhalten; Flask-Test-Client in isolierter
  `/tmp`-Kopie: `GET /` liefert 200 und enthaelt die neue
  "(Vorschlag)"-Markierung im HTML.

## v2.11.0 - NEUE FEATURES: AMS-Temperatur, Soll-Temperaturen, aktives Fach, Zeitraffer-Toggle

  Auf ausdruecklichen Nutzerwunsch (vier Teilanforderungen in einer
  Nachricht):
  1. "Für die AMs soll auch die Temperatur angezeigt werden wenn sie
     übertragen wird wenn nicht soll auch kein Feld dafür dargestellt
     werden"
  2. "bei den Temperaturen von düse und Bett sollen mit einem /
     getrennt auch die soll Temperatur angezeigt werden"
  3. "es soll auch erkennbar sein welches material aus welchem ams
     fach grade in den Druckkopf geladen ist"
  4. "es soll beim starte eines Druckes möglich sein die Zeitraffer
     aufnahme für den Druck ein und auszuschalten"

  **Recherche vor der Umsetzung (Projekt-Konvention: keine geratenen
  Protokolldetails):** fuer die noch unbekannten MQTT-Feldnamen (AMS-
  Temperatur, aktives Fach, Duesen-/Bett-Soll-Temperatur) wurde zuerst
  die bereits im Projekt als vertrauenswuerdig genutzte Quelle
  Doridian/OpenBambuAPI (GitHub, `mqtt.md`) konsultiert - dieselbe
  Referenz, die bereits fuer `bed_type`/`ams_mapping2`/die
  Abbruch-Befehle herangezogen wurde (siehe v1.5.6ff., v2.2.21). Diese
  dokumentiert:
  - **AMS-Temperatur:** Feld `"temp"` innerhalb jedes Einheit-Objekts
    in `print.ams.ams[]`, Beispielwert `"22.7"` (String, Grad Celsius) -
    direkt neben den bereits genutzten Feldern `"humidity"`/
    `"humidity_raw"`.
  - **Aktives Fach:** Feld `"tray_now"` bei `print.ams.tray_now`
    (Geschwister des `"ams"`-Arrays, NICHT pro Einheit) - Kommentar der
    Doku: "254 if external spool / vt_tray, otherwise is
    ((ams_id * 4) + tray_id) for current tray". Diese Formel ist
    IDENTISCH zur bereits verifizierten `_slot_to_flat_index()` fuer
    reguläre Einheiten (Einheit*4+Fach) - kein neues Rateschema noetig,
    nur ein Vergleich gegen den bereits vorhandenen `flat_index`. Fuer
    AMS-HT-Faecher (Einheit-ID >= 128) ist die Bedeutung von
    `tray_now` NICHT separat dokumentiert; der Vergleich nutzt trotzdem
    dieselbe, bereits verifizierte Formel, ohne eine zusaetzliche,
    unbestaetigte Annahme zu treffen. Der Wert `255` (bei keinem
    aktiven Fach) wird in der Doku nicht explizit erklaert - wird hier
    daher einfach als "kein bekanntes Fach aktiv" behandelt (keine
    Fach-Markierung, kein "externe Spule"-Hinweis), ohne eine
    unbestaetigte Bedeutung zu unterstellen.
  - **Duesen-/Bett-Soll-Temperatur:** Felder
    `"nozzle_target_temper"`/`"bed_target_temper"`, direkt neben den
    bereits genutzten Ist-Werten `"nozzle_temper"`/`"bed_temper"` im
    selben `pushing.pushall`-Report.
  - **Timelapse-Feld:** im `print.project_file`-Befehl selbst (also
    bereits bekannt/bestehend in `_request_print()`) als einfacher
    Boolean dokumentiert (Beispiel `"timelapse": true`).

  Fuer die OctoPrint-/Creality-/Ultimaker-Verbindungen wurden die
  bereits offiziell dokumentierten, in diesem Projekt an anderer Stelle
  bereits als vertrauenswuerdig zitierten APIs verwendet: OctoPrint
  liefert `"target"` im selben Temperatur-Objekt wie `"actual"`
  (docs.octoprint.org); Moonraker liefert `"target"` im selben Objekt
  wie `"temperature"` fuer `extruder`/`heater_bed`
  (moonraker.readthedocs.io, "Printer Objects") - wird bereits
  mitgeliefert, da das ganze Objekt ohne Feldauswahl abgefragt wird;
  Ultimaker liefert `"target"` in derselben Antwort wie `"current"`
  (am Drucker selbst abrufbare Swagger-Doku, bereits seit v1.6.3 als
  Quelle genutzt).

  **Backend-Aenderungen** (`_apply_print_report()` fuer Bambu, je ein
  kleiner Zusatz in `OctoPrintConnection._refresh()`/
  `CrealityConnection._refresh()`/`UltimakerConnection._refresh()`):
  - Neue Status-Felder `nozzle_target_temp`/`bed_target_temp` (Default
    `None`) in allen vier Druckertyp-Klassen.
  - Neues Feld `"temp"` je AMS-Einheit in `ams_units` (defensiv
    geparst wie `humidity`/`humidity_raw` - fehlt es oder ist es keine
    Zahl, bleibt die Einheit ohne Temperaturangabe).
  - Neues Feld `"active"` je AMS-Fach in `ams` (Bool, True fuer das
    Fach, dessen `_slot_to_flat_index()`-Wert mit `tray_now`
    uebereinstimmt) sowie ein neues Status-Feld
    `ams_external_spool_active` (True bei `tray_now == 254`).

  **Frontend-Aenderungen:**
  - `tempChip()` bekommt einen fuenften, optionalen Parameter
    `target` - ist er vorhanden, wird "Ist / Soll°C" angezeigt, sonst
    unveraendert nur der Ist-Wert. Alle 4 Aufrufstellen fuer Duese/Bett
    (Bambu/OctoPrint/Creality/Ultimaker-Kartenvorlagen) uebergeben jetzt
    zusaetzlich `p.nozzle_target_temp`/`p.bed_target_temp`.
  - `renderAms()` zeigt pro AMS-Einheit (wenn vorhanden) einen
    Temperatur-Chip zusaetzlich zur Feuchte, markiert das aktive Fach
    mit einem `.ams-slot-active`-Hintergrund + `.ams-active-badge`
    ("▶ geladen") und zeigt bei aktiver externer Spule einen Hinweis
    unterhalb der Faecher-Liste (`.ams-external-spool-hint`). Neuer
    fuenfter Parameter `externalSpoolActive`.
  - Neue Checkbox `amsModalTimelapse` im AMS-Zuweisungs-Dialog (HTML),
    wird bei jedem `openAmsModal()`-Aufruf auf "aus" zurueckgesetzt und
    von `confirmAmsModal()` als `timelapse`-Feld an `/print/confirm`
    mitgesendet - gilt automatisch fuer ALLE vier Wege, die ueber
    denselben Dialog laufen (Drag & Drop, Reprint, FarmBot-Zuweisung,
    Warteschlange-"naechster Auftrag"), da sie alle `openAmsModal()`
    nutzen. Neuer i18n-Key `label_timelapse` in allen 7 Sprachen
    ergaenzt (135 statt bisher 134 Keys je Sprache).

  **API-/Methoden-Aenderungen:** `POST /api/printers/<id>/print/confirm`
  akzeptiert jetzt optional `"timelapse": true/false` (Default `false`
  bei Fehlen, keine Verhaltensaenderung fuer bestehende Aufrufer);
  durchgereicht via `DashboardApp.start_confirm_print_job(job_id,
  mapping, timelapse=False)` ->
  `PrinterConnection.send_print(..., timelapse=False)` ->
  `ams_summary["timelapse"]` -> `_request_print()`, wo das bisher hart
  auf `False` stehende `"timelapse"`-Feld im `project_file`-Befehl jetzt
  `bool(ams_summary.get("timelapse", False))` ist.

  **Getestet:** `python3 -m py_compile app.py` - fehlerfrei; `node
  --check` auf dem extrahierten `<script>`-Block - fehlerfrei;
  strukturelle i18n-Vollstaendigkeitspruefung (alle 7 Sprachen: 135
  identische Keys, `label_timelapse` in allen vorhanden); direkter
  Backend-Test von `_apply_print_report()` mit drei synthetischen
  Faellen (zwei AMS-Einheiten mit `tray_now` auf ein reguläres Fach ->
  korrekt genau dieses Fach als `active` markiert, Temperatur nur bei
  der Einheit mit `"temp"`-Feld; `tray_now == 254` -> kein Fach aktiv,
  `ams_external_spool_active = True`; kein `tray_now`-Feld vorhanden
  [aeltere Firmware] -> kein Fach aktiv, kein Fehler) - alle drei Faelle
  korrekt; direkter Frontend-Test von `renderAms()`/`tempChip()` per
  vm-Ausfuehrung mit synthetischen Daten (aktives Fach wird markiert,
  Temperatur-Chip nur bei vorhandenem Wert, externe-Spule-Hinweis nur
  bei aktiver externer Spule, `tempChip()` mit/ohne `target`-Parameter)
  - alle Faelle korrekt; Flask-Test-Client in isolierter `/tmp`-Kopie:
  `GET /` liefert 200 und enthaelt alle neuen Marker
  (`ams-active-badge`, `ams-external-spool-hint`, `amsModalTimelapse`,
  `label_timelapse`); `POST /print/confirm` mit zusaetzlichem
  `"timelapse": true`-Feld wird ohne Serverfehler verarbeitet (erwarteter
  400 fuer unbekannte `job_id`). Kein Test gegen echte Mehrfach-AMS-/
  Zeitraffer-Hardware moeglich (wie bei allen Protokoll-Implementierungen
  in diesem Projekt ohne Zugriff auf das jeweilige Geraet).

---

## v2.12.0 - AENDERUNGEN: Aktiv-Pfeil umplatziert, "manuell am Display" entfernt, Bettnivelierung abwaehlbar

  Auf ausdruecklichen Nutzerwunsch (drei Teilanforderungen in einer
  Nachricht):
  1. "Zeige bei dem Material welches grade im Zugriff ist nur den
     Pfeil an aber keinen text, zeige den Pfeil aber auf der anderen
     Seite der Farb Quadrate an (zwischen der prozentualen
     vortschrittanzeige und der Farbe des Materiales"
  2. "entferne den text abschnitt 'manuell am Display' bei der
     material Auswahl komplett, diese Auswahl erscheint am Drucker nie
     und verwirrt nur"
  3. "es soll beim starte eines Druckes möglich sein die automatische
     bettnivelierung für den Druck ein und auszuschalten (standardmäßig
     ausgewählt)"

  **Interpretation von Punkt 1 (keine Rueckfrage noetig, da eindeutig
  aus Kontext ableitbar):** "auf der anderen Seite der Farb Quadrate"
  bezieht sich auf die bisherige Position des Badges (am Ende der
  Zeile, hinter der Fuellstand-Prozentanzeige) - "die andere Seite"
  ist somit direkt NACH dem Farbquadrat (`.ams-swatch`), VOR der
  Material-Typ-Anzeige. Umgesetzt in `renderAms()`: `activeBadge`
  zeigt jetzt nur noch `&#9654;` (ohne den bisherigen Text " geladen")
  und wurde in der Template-Reihenfolge von hinter `.ams-remain` nach
  direkt hinter `.ams-swatch` verschoben (neue Reihenfolge: Swatch ->
  Pfeil -> Material-Typ -> Fuellstands-Balken -> Prozentanzeige).

  **Interpretation von Punkt 2:** der Wortlaut "diese Auswahl erscheint
  am Drucker nie" bezieht sich auf den TEXT "manuell am Display" in der
  manuellen Material-Zuordnung (`amsRowHtml()`, AMS-Zuweisungs-Dialog
  vor dem Druckstart) - NICHT auf den funktionalen Wert `-1`
  (= "kein AMS-Fach, externe Spule"), der unveraendert benoetigt wird,
  wenn kein passendes Fach gewaehlt werden soll. Umgesetzt: die
  Dropdown-Option `<option value="-1">Extern / manuell am
  Display</option>` heisst jetzt nur noch `<option
  value="-1">Extern</option>`; der Fallback-Text bei fehlendem
  Automatik-Vorschlag ("Extern / manuell am Display (keine passende
  Farbe im AMS gefunden)") heisst jetzt "Extern (keine passende Farbe
  im AMS gefunden)". Der separate Status-Hinweis in `renderAms()`
  ("Extern/manuell am Display geladen") - der eine tatsaechlich vom
  Drucker gemeldete externe Spule anzeigt, keine Auswahlmoeglichkeit -
  ist bewusst UNVERAENDERT geblieben, da er nicht Teil der
  "material Auswahl" ist, auf die sich Punkt 2 bezieht.

  **Umsetzung von Punkt 3:** analog zur bestehenden Zeitraffer-Checkbox
  (v2.11.0) wurde eine zweite Checkbox `amsModalBedLeveling` im
  AMS-Zuweisungs-Dialog ergaenzt - mit INVERTIERTEM Standard (Haekchen
  GESETZT, da automatische Bettnivelierung normalerweise gewuenscht
  ist und das bisherige, fest codierte Verhalten war). Durchreichung
  identisch zur Zeitraffer-Checkbox: `confirmAmsModal()` liest den
  Checkbox-Wert und sendet ihn als `"bed_leveling"` an `POST
  /api/printers/<id>/print/confirm` -> `DashboardApp
  .start_confirm_print_job(job_id, mapping, timelapse, bed_leveling=True)`
  -> `PrinterConnection.send_print(..., bed_leveling=True)` ->
  `ams_summary["bed_leveling"]` -> `_request_print()`, wo das bisher
  hart auf `True` stehende `"bed_leveling"`-Feld im `project_file`-
  Befehl jetzt `bool(ams_summary.get("bed_leveling", True))` ist (Feld-
  Spelling bewusst wie bisher im Projekt verwendet - "bed_leveling",
  NICHT "bed_levelling" wie in manchen externen Referenzen). Fehlt der
  Wert (Reprint-/FarmBot-Pfad ohne eigene Checkbox-Uebergabe an diese
  Stelle, oder aelterer Browser-Cache), bleibt der bisherige Standard
  `True` erhalten - keine Verhaltensaenderung fuer diese Pfade. Neuer
  i18n-Key `label_bed_leveling` in allen 7 Sprachen ergaenzt (136 statt
  bisher 135 Keys je Sprache).

  **Getestet (isolierte `/tmp`-Kopie):** `python3 -m py_compile app.py`
  - fehlerfrei; `node --check` auf dem extrahierten `<script>`-Block -
  fehlerfrei; strukturelle i18n-Vollstaendigkeitspruefung per
  Brace-Matching (alle 7 Sprachen: 136 identische Keys,
  `label_bed_leveling` in allen vorhanden); Textpruefung, dass
  "manuell am Display" in der Material-Auswahl (Dropdown-Option sowie
  Fallback-Label) nicht mehr vorkommt, waehrend der funktionale
  `-1`-Wert und der unveraenderte Status-Hinweis fuer tatsaechlich
  geladene externe Spulen erhalten bleiben; Reihenfolge-Pruefung des
  neuen Templates (`.ams-swatch` -> Badge -> `.ams-meta` ->
  `.ams-remain`); direkter Backend-Test von `_request_print()` mit
  synthetischem `ams_summary` (einmal `"bed_leveling": False` ->
  Payload-Feld `False`; einmal Feld fehlt -> Payload-Feld `True` als
  Default) - beide Faelle korrekt; Flask-Test-Client: `GET /` liefert
  200, enthaelt `APP_VERSION == "2.12.0"` und die `/print/confirm`-
  Route. Kein Test gegen echte Hardware moeglich (wie bei allen
  Protokoll-Implementierungen in diesem Projekt ohne Zugriff auf das
  jeweilige Geraet).

---

## v2.13.0 - AENDERUNGEN + BUGFIX: AMS-Temp/Feuchte nebeneinander, Fluss-Kalibrierung abwaehlbar, Zeitraffer-Bug behoben

  Auf ausdruecklichen Nutzerwunsch (zwei neue Features + ein gemeldeter
  Fehler in einer Nachricht):
  1. "Die Angaben Felder für die Feuchtigkeit und die Temperatur der
     ams sollen sich hintereinander anordnen nicht übereinander"
  2. "es soll auch möglich sein die Fluss Kalibrierung beim
     übertragen eines Druckaufträge abzuwählen"
  3. Fehler: "es wird auch ein Zeitraffer Video aufgenommen wenn es
     beim übertragen durch das Dashboard abgewählt war"

  **Umsetzung von Punkt 1:** `renderAms()` erzeugte bisher ZWEI
  getrennte `<div class="temps ...">`-Container pro AMS-Einheit (einen
  fuer den Temperatur-Chip, einen fuer den Feuchte-Chip) - da `.temps`
  zwar intern `display:flex` ist, aber jeder Container sein eigenes
  Block-Element bleibt, standen beide Chips untereinander statt
  nebeneinander. Behoben durch Zusammenfassen beider Chips in EINEM
  gemeinsamen `.temps`-Container (Reihenfolge: Temperatur, dann
  Feuchte) - die bestehende Flex-/Wrap-Eigenschaft von `.temps` sorgt
  jetzt automatisch fuer eine nebeneinanderliegende Anordnung, mit
  Zeilenumbruch nur wenn der Platz nicht reicht (wie bei den anderen
  Temperatur-Zeilen im Dashboard). `tempChip()`/`humidityChip()` selbst
  unveraendert, nur deren Einbettung geaendert.

  **Umsetzung von Punkt 2:** exakt analog zur bestehenden
  Bettnivelierungs-Checkbox (v2.12.0) - dritte Checkbox
  `amsModalFlowCali` im AMS-Zuweisungs-Dialog, Standard AN (wie bisher
  fest vorgegeben). Durchreichung identisch: `confirmAmsModal()` ->
  `POST /print/confirm` (`"flow_cali"`) -> `DashboardApp
  .start_confirm_print_job(..., flow_cali=True)` ->
  `PrinterConnection.send_print(..., flow_cali=True)` ->
  `ams_summary["flow_cali"]` -> `_request_print()`, wo das bisher hart
  auf `True` stehende `"flow_cali"`-Feld im `project_file`-Befehl jetzt
  `bool(ams_summary.get("flow_cali", True))` ist. Neuer i18n-Key
  `label_flow_cali` in allen 7 Sprachen ergaenzt (137 statt bisher 136
  Keys je Sprache).

  **Root-Cause-Recherche zu Punkt 3 (Projekt-Konvention: keine
  geratenen Protokolldetails, erst recherchieren):** das bestehende
  `"timelapse"`-Feld im `project_file`-Druckstart-Befehl wurde bereits
  korrekt gesetzt (verifiziert durch direkten Test) - der Fehler lag
  also nicht in der eigenen Durchreichung. Recherche in der bereits als
  vertrauenswuerdig genutzten Quelle Doridian/OpenBambuAPI (GitHub,
  `mqtt.md`) ergab die eigentliche Ursache: dieses Feld ist offenbar
  nur ein JOB-bezogener Hinweis. Die TATSAECHLICHE Aufnahme wird von
  einer DAVON GETRENNTEN, am Geraet PERSISTENTEN Kamera-Einstellung
  gesteuert - im Status-Report sichtbar als `"ipcam": {"timelapse":
  "enable"/"disable", ...}`, umschaltbar per eigenem, ebenfalls
  dokumentiertem Befehl:
  ```
  {"camera": {"sequence_id": "0", "command": "ipcam_timelapse",
              "control": "enable" | "disable"}}
  ```
  Blieb diese - z. B. noch von Bambu Studio oder der Bambu-Handy-App -
  auf "enable" stehen, nahm der Drucker WEITERHIN ein Zeitraffer-Video
  auf, unabhaengig davon, was im `project_file`-Befehl stand. Bestaetigt
  u. a. durch einen im Bambu-Lab-Forum gemeldeten, bislang ungeloesten
  Fall mit identischem Symptom ("H2D prints started on printer record
  timelapse when unselected").

  **Fix:** neue Methode `PrinterConnection._set_ipcam_timelapse(enabled:
  bool)` sendet den obigen `camera`/`ipcam_timelapse`-Befehl passend zur
  Nutzer-Checkbox - aufgerufen in `_request_print()` UNMITTELBAR VOR dem
  eigentlichen Druckstart-Befehl (zusaetzlich, nicht ersatzweise zum
  bestehenden `"timelapse"`-Feld), damit Geraete-Einstellung und
  Druckauftrag-Feld uebereinstimmen. Ein Fehlschlag dieses zusaetzlichen
  Befehls blockiert den eigentlichen Druckstart NICHT (best effort, nur
  protokolliert) - die Kernfunktion "Drucken" darf nicht an einer
  Kamera-Nebeneinstellung scheitern.

  **Getestet (isolierte `/tmp`-Kopie):** `python3 -m py_compile app.py`
  - fehlerfrei; `node --check` auf dem extrahierten `<script>`-Block -
  fehlerfrei; strukturelle i18n-Vollstaendigkeitspruefung per
  Brace-Matching (alle 7 Sprachen: 137 identische Keys,
  `label_flow_cali` in allen vorhanden); Pruefung, dass Temperatur- und
  Feuchte-Chip im selben `.temps`-Container landen; direkter
  Backend-Test von `_request_print()` mit synthetischem `FakeClient`
  (zeichnet alle `publish()`-Aufrufe auf): bei `timelapse=False` wird
  GENAU EIN zusaetzlicher `camera`/`ipcam_timelapse`-Befehl mit
  `control: "disable"` VOR dem `print`-Befehl gesendet; bei
  `timelapse=True` entsprechend `control: "enable"`; `flow_cali`/
  `bed_leveling` im `project_file`-Befehl korrekt `False` bei
  expliziter Abwahl, `True` als Default bei fehlendem Wert (Reprint/
  FarmBot-Pfad ohne eigene Checkbox - keine Verhaltensaenderung fuer
  diese Pfade); Flask-Test-Client: `GET /` liefert 200, enthaelt
  `APP_VERSION == "2.13.0"`. Kein Test gegen echte Hardware moeglich
  (wie bei allen Protokoll-Implementierungen in diesem Projekt ohne
  Zugriff auf das jeweilige Geraet) - insbesondere konnte NICHT
  verifiziert werden, ob der Drucker den `ipcam_timelapse`-Befehl auch
  tatsaechlich wie dokumentiert umsetzt; sollte das Problem trotz dieser
  Aenderung weiterhin auftreten, waere das naechste Diagnosemittel ein
  Mitschnitt des tatsaechlichen `ipcam`-Status-Feldes vor/nach dem
  Befehl.

---

## v2.13.1 - BUGFIXES: AMS-Temp/Feuchte wirklich nebeneinander, aktiver Pfeil bei Mehrduesen-Druckern

  Auf ausdruecklichen Nutzerwunsch (zwei gemeldete Fehler nach v2.13.0):
  1. "die beiden angaben (Temperatur und Feuchtigkeit) des ams werden
     immer noch meistens untereinander dargestellt"
  2. "der Zeiger welches material grade verwendet wird bleibt bei
     teilweise bei Multi material und düsen drucken bei einem
     material hängen"

  **Root-Cause zu Punkt 1:** die in v2.13.0 zusammengefuehrten Temp-/
  Feuchte-Chips sitzen zwar bereits in einem gemeinsamen Flex-
  Container (`.temps`), dieser erlaubt aber per `flex-wrap:wrap` einen
  Zeilenumbruch - und die AMS-Spalte im Karten-Layout (`.card-body`,
  1.3fr/1fr-Grid, bei mehreren Druckerkarten pro Reihe oft nur 300-
  450px breit) reicht fuer zwei Chips samt Sparkline nebeneinander in
  der Praxis fast nie, wodurch der Umbruch fast immer greift. Fix:
  gezielt NUR fuer diese eine Zeile (Klasse `.ams-temp-row`, NICHT
  global fuer `.temps`, das an anderer Stelle z. B. fuer Sensor-Chips
  bewusst umbrechen soll) auf `flex-wrap:nowrap` umgestellt, Abstand
  verkleinert, beide Chips auf `flex-shrink:0` gesetzt und als
  Fallback fuer sehr schmale Karten `overflow-x:auto` ergaenzt - beide
  Chips stehen jetzt immer nebeneinander, brechen aber nie die
  Kartenbreite.

  **Root-Cause-Recherche zu Punkt 2 (Projekt-Konvention: erst
  recherchieren, keine geratenen Protokolldetails):** das bisher fuer
  die Markierung genutzte globale Feld `print.ams.tray_now` (siehe
  v2.11.0) hat bei Einzel-Duesen-Druckern (X1/P1/A1) im eigenen Test
  weiterhin korrekt funktioniert - der Fehler trat laut Nutzer gezielt
  bei MULTI-MATERIAL- UND DUESEN-Drucken auf, was auf die H2-Serie
  (H2D/H2D Pro, zwei Duesen) hindeutet. Recherche in der aktiv
  gepflegten, weit verbreiteten Home-Assistant-Referenz-Integration
  greghesp/ha-bambulab (Quelldatei `pybambu/models.py`) ergab: diese
  dokumentiert fuer genau diesen Fall PRO-DUESE Statusfelder unter
  `device.extruder`:
  ```
  "device": {
    "extruder": {
      "info": [
        {"id": 0, "snow": <Bit-gepackt: unteres Nibble = Fach-Index
                            INNERHALB der AMS-Einheit, Rest = Index
                            der AMS-Einheit>},
        {"id": 1, "snow": ...}
      ],
      "state": <Bit-gepackt: unteres Nibble = Anzahl Duesen,
                 naechstes Nibble = Index der GERADE AKTIVEN Duese>
    }
  }
  ```
  Bestaetigend: dieselben AMS-Konstanten (4 Faecher pro Einheit,
  AMS-HT-Einheiten ab Index 128), die dieses Projekt bereits selbst
  per echtem MQTT-Mitschnitt verifiziert hat (siehe
  `_slot_to_flat_index()`, v2.2.21), tauchen in genau dieser Quelldatei
  ebenfalls als Konstanten auf - ein Hinweis auf dieselbe korrekte
  Quelle, aber KEIN Beweis fuer die "snow"/"state"-Bit-Aufteilung
  selbst (die Quelle zeigt nur Kommentare zur Bit-Bedeutung, nicht den
  Dekodier-Code selbst; die Felder konnten nicht an eigener Hardware
  verifiziert werden).

  **Umsetzung:** `_apply_print_report()` prueft jetzt zusaetzlich
  `p["device"]["extruder"]` - NUR wenn `info` mindestens 2 Eintraege
  mit gueltigem `snow`-Feld und `state` vorhanden sind (Mehrduesen-
  Fall), wird die aktive Duese aus `state` ermittelt, deren `snow`-Wert
  in (AMS-Einheit, Fach) dekodiert und ueber die bereits bestehende,
  verifizierte `_slot_to_flat_index()` in den flachen Index umgerechnet
  - DIESER Wert bestimmt dann die Markierung, statt des (fuer
  Mehrduesen-Drucker offenbar unzuverlaessigen) globalen `tray_now`.
  Fehlen diese Felder (Einzel-Duesen-Drucker X1/P1/A1, oder nur 1
  Duesen-Eintrag), bleibt exakt das bisherige `tray_now`-Verhalten
  erhalten - KEINE Verhaltensaenderung fuer diese Drucker. Bei Nutzung
  des neuen Pfads wird dies einmalig in der Server-Konsole protokolliert
  (analog zum bereits bestehenden Vorgehen bei der unbestaetigten
  `device.ctc.info.temp`-Kammertemperatur, siehe v2.2.13) - als
  Grundlage, um die Korrektheit gegen die tatsaechliche Anzeige am
  Drucker-Display zu pruefen.

  **Getestet (isolierte `/tmp`-Kopie):** `python3 -m py_compile app.py`
  - fehlerfrei; `node --check` auf dem extrahierten `<script>`-Block -
  fehlerfrei; direkter Backend-Test von `_apply_print_report()` mit
  drei synthetischen Faellen: (1) Einzel-Duesen-Report ohne
  `device.extruder` -> unveraendertes `tray_now`-Verhalten; (2)
  Mehrduesen-Report mit `device.extruder` (2 Duesen, aktive Duese 1,
  deren `snow` auf AMS-Einheit 2/Fach 3 zeigt) UND einem bewusst
  "veralteten" `tray_now` (zeigt auf Fach 0-1) -> korrekt wird Fach 2-3
  markiert, NICHT das veraltete `tray_now`; (3) `device.extruder` mit
  nur 1 Duesen-Eintrag -> korrekter Fallback auf `tray_now` - alle drei
  Faelle korrekt; Flask-Test-Client: `GET /` liefert 200, enthaelt
  `APP_VERSION == "2.13.1"`. Kein Test gegen echte Mehrduesen-Hardware
  moeglich (wie bei allen Protokoll-Implementierungen in diesem
  Projekt ohne Zugriff auf das jeweilige Geraet) - die "snow"/"state"-
  Bit-Aufteilung selbst bleibt bis zur Bestaetigung durch den Nutzer
  (Vergleich mit der tatsaechlichen Anzeige am Drucker-Display, bzw.
  der einmaligen Log-Zeile) unverifiziert.

---

## v2.13.2 - VERFEINERUNG: AMS-Temp/Feuchte stauchen statt scrollen

  Nutzer-Feedback zur v2.13.1-Loesung (horizontaler Scrollbalken bei
  zu wenig Platz): "die Lösung mit den scroll balken gefällt mir
  nicht, stauche lieber das Diagramm und kürze den text wenn der platz
  eng wird".

  **Umsetzung:** `overflow-x:auto`/der feste `flex-shrink:0` aus
  v2.13.1 wurden entfernt. Stattdessen:
  - `.ams-temp-row .temp-chip` nutzt jetzt `flex:1 1 0; min-width:0`
    (statt fester Breite) - beide Chips teilen sich den verfuegbaren
    Platz und duerfen aktiv schrumpfen.
  - Das Label (bisher ein reiner Text-Knoten direkt im Chip) wird in
    `tempChip()`/`humidityChip()` jetzt in einen eigenen
    `<span class="chip-label">` gepackt, der per
    `text-overflow:ellipsis` bei Platzmangel gekuerzt wird (z. B.
    "Temp. AMS 1" -> "Temp. A…").
  - Die Sparkline-SVG wird innerhalb dieser Zeile per CSS auf eine
    kleinere Darstellungsgroesse (30x13 statt 54x18) gestaucht - der
    SVG-`viewBox` sorgt dafuer, dass die Linie dabei automatisch
    mitskaliert, ohne das Markup selbst (`sparklineSvg()`) aendern zu
    muessen.
  - Der eigentliche Messwert (`<b>...°C</b>` bzw. `<b>...%</b>`) bleibt
    bewusst `flex-shrink:0`/`white-space:nowrap` - er wird NIE
    abgeschnitten, nur Label und Diagramm weichen bei Platzmangel.

  Betrifft ausschliesslich die AMS-Temperatur/Feuchte-Zeile
  (`.ams-temp-row`) - andere Verwendungen von `tempChip()`/
  `humidityChip()` (Duesen-/Bett-Temperatur, Sensoren) sind durch die
  neue `chip-label`-Span-Verpackung optisch unveraendert, da dort keine
  der neuen `.ams-temp-row`-spezifischen CSS-Regeln greifen.

  **Getestet (isolierte `/tmp`-Kopie):** `python3 -m py_compile app.py`
  - fehlerfrei; `node --check` auf dem extrahierten `<script>`-Block -
  fehlerfrei; Pruefung per Regex, dass keine aktive `overflow-x`-
  CSS-Regel mehr existiert (nur noch als erklaerender Kommentartext);
  Pruefung, dass `.ams-temp-row .temp-chip` auf `flex:1 1 0`/
  `min-width:0` umgestellt ist; Pruefung, dass `tempChip()`/
  `humidityChip()` das Label in `<span class="chip-label">` wrappen;
  Pruefung, dass der Messwert (`<b>`) weiterhin `flex-shrink:0`/
  `white-space:nowrap` hat; Flask-Test-Client: `GET /` liefert 200,
  enthaelt `APP_VERSION == "2.13.2"`. Visuelle Pruefung des tatsaechlich
  gestauchten Zustands bei sehr schmalen Karten war ohne echten Browser
  nicht moeglich - sollte die Kuerzung in der Praxis zu aggressiv oder
  zu zoegerlich ausfallen, laesst sich das ueber die CSS-Werte in
  `.ams-temp-row`/`.chip-label`/`svg` feinjustieren.

## v2.14.0 - Update-Button, Offline->Warteschlange, Externe-Spule-Fix

**Externe Spule (H2-Familie).** Fehler: Fehlermeldung zum AMS-Material-
Array bei Druck mit externer Spule. Fix in `_request_print()`:
`ams_mapping2` fuer Position mit flat -1: benutzt -> `{255,0}`, unbenutzt
-> `{255,255}`; `ams_mapping` bleibt -1, `use_ams` False. "Benutzt" kommt
aus dem neuen Feld `used` (Frontend `confirmAmsModal()` -> `/print/confirm`
-> `start_confirm_print_job()` -> `send_print(used_indices=)` ->
`ams_summary["used"]`); fehlt es (None), gelten alle Positionen als
benutzt, wenn das gesamte Mapping -1 ist. Quellen: synman/bambu-printer-
manager Issues #55/#62 (echter Bambu-Studio-Payload). UNVERIFIZIERT: linker
externer Halter bei Dual-Nozzle (`ams_id 254`) nicht behandelt; kein
Hardwaretest. X1/A1/P1 unveraendert.

**Offline -> Queue.** `DashboardApp.is_printer_offline()` /
`queue_reason()` ("busy"/"offline"/None); genutzt in `api_print_prepare`,
Ultimaker-Upload und `reprint_from_history()`; Antwort enthaelt `reason`,
JS `queuedToastText()`. Unbekannte Drucker gelten nicht als offline.

**Update-Mechanismus.** `update_check()`/`update_apply()`, Routen
`GET /api/update/check`, `POST /api/update/apply`. Laedt NUR von
`raw.githubusercontent.com/Scorch1262/BambuLab-MQTT-Dashboard-MK6/main/`
(`app.py` Pflicht, `ftps_upload_helper.py` optional), `compile()`-Pruefung,
Semver-Vergleich (nur hoehere Version), `.bak`, `os.replace`, Neustart per
`os.execv`. Deaktiviert bei `sys.frozen`. Keine Authentifizierung (wie das
restliche Dashboard, LAN-Betrieb) - Vertrauen in das GitHub-Repo; bewusst
keine Signaturpruefung. UI: Button `#updateBtn`, JS `updateClick()`/
`checkUpdateSilent()`, 10 neue i18n-Keys `upd_*` (jetzt 147 je Sprache).

**README.** Bild `Bilder.png` (Repo-Screenshot v2.2.16, ohne Personennamen)
eingebunden und im Paket enthalten. Neuer Abschnitt 17.

Tests (isoliert): py_compile, node --check, i18n-Gleichheit, Flask-Smoke,
Update-Check/Apply mit gemocktem Netz (Syntaxfehler, gleiche Version, EXE,
Netzfehler), `ams_mapping2`-Faelle, `queue_reason`, `used`-Validierung.

## v2.14.1 - X1-Fix externe Spule, Update-Button in Einstellungen + EXE-Update

**X1 externe Spule (PPA-CF).** Nutzer: derselbe Fehler trat bei einem X1
auf, nicht nur H2. Recherche: Artikel zu synman/bambu-printer-manager
Issue #55 ("External Spool Mapping"): fuer externe Spule bei ALLEN Modellen
`use_ams=False`, flaches `ams_mapping=[-1]` (Firmware lehnt rohe 254/255 ab)
plus `ams_mapping2=[{"ams_id":255,"slot_id":0}]` bei einduesigen Druckern
(X1/A1/P1/P2S/H2S), 254 nur bei echten Zweidueser-Modellen (H2D/H2D Pro/H2C/
X2D). Umsetzung in `_request_print()`: `ams_mapping2` wird jetzt auch bei
Nicht-H2-Familien gesendet, aber NUR wenn ein benutztes Filament extern
liegt (`_ext_used`); reine AMS-Drucke unveraendert. Gegenindiz/Unsicherheit:
bambuddy Issue #859 (X1C, externe Spule) zeigt, dass der Fehler dort auch
nach aehnlicher Aenderung nicht sicher behoben war (Hypothese: Firmware
fragt AMS-Mapping, weil AMS verbaut ist) - NICHT an Hardware verifiziert.
254 fuer Zweidueser weiterhin nicht behandelt (Familie "h2" unterscheidet
nicht).

**Update-Button.** Von Kopfzeile in Einstellungen ("Programm-Update") verlegt.
Jetzt asynchron: `POST /api/update/apply` startet Thread, `GET
/api/update/status` (idle/running/restarting/error). EXE-Betrieb (`sys.frozen`):
Release-Asset `DruckerDashboard-v<ver>-<windows|macos-arm64>.zip` (Namen aus
build-exe.yml, Tag `v<ver>`), HEAD-Pruefung (`release_pending`), Zip-Test, MZ-
Pruefung, laufende EXE -> `.old` (Windows erlaubt Umbenennen), neue EXE/
FtpsUploadHelper schreiben, Rollback bei Fehler, ffmpeg unberuehrt;
`_cleanup_old_binaries()` beim Start. Neustart EXE: Windows per detached
`cmd /c timeout 3 & start`, sonst `os.execve`, jeweils mit
`PYINSTALLER_RESET_ENVIRONMENT=1`. i18n jetzt 151 Keys je Sprache. Tests
mit gemocktem Netz/Zip; NICHT mit echtem Release/echter EXE getestet.

## v2.15.0 - Log-Anzeige in den Einstellungen, generiertes README-Bild

`_LogBuffer`/`LOG_BUFFER` (Ringpuffer 2000 Zeilen) + `_TeeStream` ersetzt
`sys.stdout`/`sys.stderr` (Original bleibt, None bei Fenster-EXE wird
abgefangen); installiert VOR `DashboardApp()`. werkzeug-Zugriffszeilen per
`_ACCESS_LOG_RE` herausgefiltert (sonst Puffer in Minuten voll). Routen
`GET /api/log?since=<n>`, `POST /api/log/clear`. UI: Abschnitt `#logBox`
am Ende von `#settingsPanel`, `pollLog()`/`startLogPolling()` nur im
Einstellungen-Modus, `copyLog()`/`clearLog()`; 7 neue i18n-Keys `log_*`
(158 je Sprache). Interpretation der Nutzerbitte "zeige unten in den
Einstellungen das Log an" = Konsolen-/Programm-Log (es gab keinen
Log-Puffer). `Bilder.png` neu per Playwright mit Demo-Daten (all_status
gemockt, erfundene Namen) generiert; "geniert" wurde als "generiert"
gelesen.

## v2.16.0 - Drucker bearbeiten, globale Warteschlange

**Bearbeiten.** `DashboardApp.update_printer()` + `PUT /api/printers/<id>`,
`GET /api/printers/<id>/config` (ohne Geheimnisse, nur `has_access_code`/
`has_api_key`). Typ unveraenderlich; leerer Access Code/API-Key = behalten;
Verbindung wird gestoppt und per `_start_printer()` neu gestartet. UI: Knopf
`btn_edit` in `refreshPrinterManageList()`, `openEditModal()` nutzt das
Hinzufuegen-Modal mit `editPrinterId`/`setAddModalMode()`.

**Globale Warteschlange.** `GLOBAL_QUEUE_KEY="__global__"` als Schluessel im
selben `PrintQueueStore` (Ordner `print_queue/__global__/`). `_qk(printer_id)`
liefert den globalen Schluessel, wenn `cfg["global_queue"]` UND
`global_queue_eligibility()` (>=2 Drucker, alle gleicher Typ bambu/ultimaker,
bei bambu gleiche `bambu_family`) - sonst die Drucker-ID. `_qk` ist in allen
Queue-Zugriffen (Status-Badge, Liste, Loeschen, Reorder, Thumbnail, enqueue,
History->Queue, reprint, `start_next_queued_print` inkl. `queue_ref`)
eingebaut. `move_queue_entry` ist bei aktiver globaler Queue gesperrt.
`set_global_queue()`/`_migrate_queues()` mergen beim Einschalten nach
`added_at`, beim Ausschalten in die Queue des ersten Druckers;
`_reconcile_global_queue()` nach add/update/remove. Routen `GET/POST
/api/global_queue`; UI-Checkbox `#globalQueueToggle` (disabled + Begruendung
`gq_reason_*`). Interpretation "Familie": wie `_validate_assign_target()`.
Es gibt weiterhin KEINEN Auto-Start - "Druckraum leer" bleibt manuell.
i18n 170 Keys je Sprache. Tests: Mock-Verbindungen (Merge, Sync zwischen
Druckern, Familienwechsel, Entfernen, queue_ref) + Playwright-Check der UI.

## v2.17.0 - App-Symbol (Home-Bildschirm)

Eigenes Symbol (PIL-gezeichnet, 1024 px -> 180/192/512/32 px, ohne
Transparenz, Farben `#0a0c0f`/`#ff9142`/`#3ddc97`) als Base64 in `_APP_ICONS`
eingebettet (Dashboard bleibt Einzeldatei). Routen: `/apple-touch-icon.png`
(+ `-precomposed`), `/icon-192.png`, `/icon-512.png`, `/favicon.ico|png`,
`/manifest.webmanifest` (standalone, Name "Drucker Dashboard"/"Drucker").
`<head>`: apple-touch-icon, icon, manifest, apple-mobile-web-app-capable/
-title/-status-bar-style=`black` (bewusst NICHT black-translucent, sonst
laeuft der Header unter die Statusleiste), theme-color. iOS cached das Symbol
beim Anlegen - Verknuepfung ggf. neu anlegen. NICHT auf echtem iPad getestet
(Routen/HTML getestet).

## v2.18.1 - Leere AMS-Faecher, Mac-Build-Runner, README aufgeraeumt

**Leere Faecher im Zuweisungs-Dialog.** Ein leeres AMS-Fach meldet keine
Sorte (`tray_type`/`tray_sub_brands` leer) und Farbe `00000000`; das
Dashboard machte daraus `#000000`/Dunkelgrau. Jetzt traegt jeder Slot
`empty` (= weder `tray_type` noch `tray_sub_brands`), `preview_print()`
gibt es als `ams_trays[].empty` weiter. Dialog: Kachel "Leer"
(schraffierter Punkt, ohne Restmengenbalken, `disabled`, abgedunkelt);
`_find_matching_tray()` ueberspringt leere Faecher. i18n-Schluessel
`ams2_empty` (187 je Sprache). Die Uebersicht auf der Karte ist
unveraendert. Offen: ob jede Firmware leere Faecher wirklich mit leerem
`tray_type` meldet (Annahme aus OpenBambuAPI/Praxis, nicht am Geraet geprueft).

**Mac-Build.** Fehler "The configuration 'macos-14-arm64-us-xl' is not
supported": GitHub hat das macOS-14-Runner-Image am 02.11.2026 abgeschaltet
(github.blog Changelog 2026-10-01). Matrix-Runner von `macos-14` auf
`macos-15` (arm64; alternativ `macos-latest` = macos-26) umgestellt. Der
Asset-Name `-macos-arm64.zip` (Self-Update) bleibt gleich.

**README** thematisch neu gegliedert (10 Abschnitte, aktueller Stand statt
Versions-Chronik); die Historie steht weiterhin hier.

## v2.18.0 - Dialog-Redesign, Farbnamen-Fix, Duesenversatz-Kalibrierung

**Farbnamen.** `colorNameFor()` von naechstem RGB-Treffer auf HSV-Regeln
umgestellt (Ursache: Hex ~#7D6556 lag RGB-naeher an Grau #808080 als an
Braun #8B4513). Regeln: Neutral (sat<.12) nach Helligkeit; warme Toene
(Rot-Orange) mit gedaempfter Saettigung/Helligkeit = Braun-Familie, satte
Rottoene bleiben Rot/Dunkelrot; Rosa/Pink/Beige/Hell-/Dunkelvarianten.
Test: 25 Beispielfarben. `NAMED_COLORS` ist jetzt ungenutzt (bewusst
stehen gelassen, additiv). Tray-Feld `sub_brand` (MQTT `tray_sub_brands`,
z. B. "PLA Matte") wird mitgefuehrt und in den Kacheln angezeigt.

**Dialog.** Neues Layout `.ams2` (Kopf/Body/Fuss), Karten je Filament mit
Kacheln (`amsChipHtml()`, `amsPick()`); Auswahl in `row.dataset.choice`
(Start = Vorschlag), `confirmAmsModal()` liest sie - Mapping-/`used`-Logik
unveraendert. IDs der Checkboxen unveraendert. Option-Kachel `#amsOptNozzle`
per `hidden` (NICHT per inline-display, `.ams2-opt` hat `display:flex
!important`). 16 neue i18n-Keys `ams2_*` (186 je Sprache).

**Duesenversatz.** MQTT-Feld `nozzle_offset_cali` im project_file, Werte
0 = aus / 1 = an / 2 = automatisch (Quellen: Bambuddy start_print laut
mcp-printable-rs #111 - sendet nur an H2D/H2D Pro/H2C/X2D, 0 an
Einduesige; H2C-Messung eh-homelab/ScadBuddy #8921; X2D-Capture
omars-lab/3d-models #507; Bambu Studio Standard = auto). Wir senden das Feld
NUR bei abgewaehlter Option (0); sonst bleibt der Befehl wie bisher.
Erkennung Mehr-Duesen: `status["nozzle_count"]` = Laenge von
`device.extruder.info` (v2.13.1-Feld), Vorschau liefert `multi_nozzle`
(4 Antwort-Stellen). UNVERIFIZIERT: ob jede Firmware das Feld per LAN
beachtet; Erkennung greift erst, wenn der Drucker `extruder.info` gemeldet hat.

**Regel für die Weiterarbeit (unveraendert seit MK5): bei jeder
ausgelieferten Änderung `APP_VERSION` in `app.py` erhöhen (semantisch:
MAJOR.MINOR.PATCH — siehe README, Abschnitt 0a) und einen passenden
Commit-Text mitliefern.**

<details>
<summary>Vollstaendige MK5-Versionshistorie (v1.1.0-v1.6.8, vor MK6) - zum Aufklappen</summary>

- Frühere Version (MK5, v1.6.8): (v1.1.0: Drag-&-Drop-Druckfeature,
  macOS-Build, Versionierung selbst. v1.2.0: AMS-Zuordnung als
  bestätigbarer Dialog statt Sofort-Druck. v1.3.0: Dialog zeigt nur noch
  die für den jeweiligen Druck tatsächlich benötigten Filamente
  [`slice_info.config`-Auswertung statt kompletter Projekt-Filamentliste],
  klare "Vorschlag vs. anderes Material"-Auswahl pro Filament. v1.3.1:
  FTPS-Datenverbindung ohne TLS-Session-Resumption + stufenspezifische
  Fehlermeldungen, da der `EOF occurred in violation of protocol`-Fehler
  trotz der Massnahmen aus v1.2.0 weiterhin reproduzierbar beim
  eigentlichen Datei-Upload auftrat. v1.3.2: Hex-Farbcode zusätzlich als
  Text im AMS-Dialog; großzügigerer Timeout + Byte-Fortschritt in der
  Fehlermeldung für die FTPS-Datenverbindung, nachdem Nutzer-Feedback
  bestätigte, dass der Fehler konkret während der laufenden Übertragung
  auftritt, nicht beim Verbindungsaufbau. v1.4.0: Farbe wird als Wort
  statt Hex-Code angezeigt; echter Fortschrittsbalken mit Prozent- und
  Byte-Anzeige beim Senden [asynchroner Confirm-Ablauf mit Polling];
  FTPS-Upload gedrosselt [Pause pro Block], nachdem zwei Versuche exakt
  beim selben Byte-Stand abbrachen — deutliches Indiz für einen
  druckerseitigen Pufferüberlauf statt Netzwerk-Flakiness. v1.4.1:
  Diese Theorie widerlegt (ein Versuch nach Drosselung brach noch
  früher/anders ab) - Fehlermeldung zeigt jetzt alle 3 Retry-Versuche
  einzeln statt nur den letzten, für bessere Diagnose. v1.4.2: Diese
  Diagnose zeigte perfekt reproduzierbare Abbrüche bei exakt 8192 Bytes
  über alle 3 Versuche — Review ergab einen konkreten fehlenden
  FTP-Protokollschritt (`TYPE I`, Binärmodus-Umschaltung), der beim
  Umbau in v1.3.1 versehentlich verlorengegangen war; jetzt ergänzt.
  v1.4.3: `TYPE I` hat den Fehler NICHT behoben (weiterhin exakt 8192
  Bytes) — Rückfrage beim Nutzer ergab TLS-inspizierende Antivirus-
  Software + verwaltetes Firmennetzwerk, Vermutung TLS-Inspektion als
  Ursache (spaeter widerlegt). v1.4.4: FileZilla-Vergleichstest bewies
  das Gegenteil — FileZilla überträgt dieselbe Datei im selben Netzwerk
  problemlos. Upload auf `ftp.storbinary()` zurückgebaut (statt der
  seit v1.3.1 manuellen Sende-Schleife) — reichte allein aber nicht,
  Fehler trat weiterhin bei festem Blockgrößen-Vielfachen auf. v1.4.5:
  zweite übersehene Abweichung gefunden — `ImplicitFtpTls` hatte
  weiterhin eine `ntransfercmd()`-Überschreibung ohne TLS-Session-
  Wiederverwendung (seit v1.3.1) und `_ftps_upload_once()` erzwang
  weiterhin TLS-Version 1.2 (seit v1.2.0), beides unbestätigte
  Altlasten. Beides entfernt — Upload-Pfad besteht jetzt nur noch aus
  dem für implizites TLS zwingend nötigen Minimum + Standard-`ftplib`-
  Verhalten, keine weiteren spekulativen Anpassungen mehr vorhanden.
  Bestätigung durch Nutzer stand zum Zeitpunkt dieser Übergabe noch aus.
  v1.4.6: Fehler trat auf dem X1C danach erneut exakt beim selben
  Byte-Wert auf wie vor v1.4.5 — zeigt, dass die dort entfernten
  Overrides gar nicht die Ursache waren. FTPS-Upload komplett auf einen
  `curl`-Unterprozess umgestellt statt Pythons `ftplib`/`ssl` zu nutzen
  [curl = von Python unabhängige TLS-Bibliothek, vorinstalliert auf
  Windows/macOS/Linux]. **Wichtige Präzisierung nach Auslieferung:**
  Nutzer-Feedback ergab, dass v1.4.5 [reiner Python-Code] auf einem A1
  Mini erfolgreich übertragen hatte, während derselbe Code auf dem X1C
  weiterhin scheiterte — das Problem ist also vermutlich X1C-spezifisch
  [Firmware-Eigenheit], nicht ein grundsätzliches Python/TLS-Problem.
  Ob curl [v1.4.6] das X1C-Problem tatsächlich löst, stand zum
  Zeitpunkt dieser Übergabe noch aus — siehe Abschnitt 7 für die
  offenen Fragen und nächsten Schritte. v1.4.7: Antwort kam — curl
  scheiterte ebenfalls, UND zwar auf X1C UND X1E [nicht nur X1C]. Damit
  eindeutig bestätigt: X1-Serie-spezifisches Problem, betrifft sowohl
  Python `ssl` als auch curl. Verbose-Logging [`--verbose`] ergänzt für
  echte TLS-Diagnose statt nacktem Exit-Code; `--tlsv1.2 --tls-max 1.2`
  als neues Experiment über curls Schannel-Backend [anderer Code-Pfad
  als der bereits gescheiterte Python/OpenSSL-Versuch]. Ergebnis stand
  zum Zeitpunkt dieser Übergabe noch aus. v1.4.8: reiner Build-Fix, kein
  Verhaltensunterschied — GitHub-Actions-macOS-Build schlug fehl
  [`SyntaxError: f-string expression part cannot include a backslash`],
  da der Runner mit Python 3.11 baut, während lokal mit 3.12 entwickelt
  wurde [dort seit PEP 701 erlaubt]. Betroffene Stelle in der
  curl-Fehlermeldungs-Konstruktion behoben, String-Teil vor dem
  f-string separat zusammengebaut. v1.4.9: curl-Ansatz wieder verworfen
  — curl (Schannel) scheiterte auf X1C/X1E identisch zu Python zuvor,
  brachte also keinen Vorteil bei zusätzlicher externer Abhängigkeit.
  Rückbau auf den einfacheren Python-`ftplib`-Ansatz [Stand v1.4.5],
  der nachweislich für einen Teil der Druckerflotte [A1 Mini]
  funktioniert. v1.5.0: Grundursache per Recherche vermutet — X1-Serie
  läuft auf vsftpd mit `require_ssl_reuse`, Pythons `storbinary()`
  verletze das durch ein abschließendes `unwrap()` [`_storbinary_no_unwrap()`
  als Fix] — **stellte sich als falsche Fährte heraus, änderte beim
  echten Test nichts**. v1.5.1: Prozess-Isolation des Uploads
  [Sentinel-Parameter `--ftps-upload-worker`] als Fix für eine vermutete
  Thread-/GIL-Konkurrenz mit dem MQTT-Hintergrundthread — **ebenfalls
  eine falsche Fährte**, scheiterte beim echten Test auf X1C identisch
  erneut. v1.5.2: vermutete gleichzeitige MQTT+FTPS-Verbindung als
  Ursache [Fix: `pause_mqtt()`/`resume_mqtt()`/`wait_for_mqtt_reconnect()`]
  — **ebenfalls eine falsche Fährte**, scheiterte beim echten Test
  erneut identisch (73728 Bytes). v1.5.3: vermutete Ursache — das
  Dashboard rief sich bis dahin selbst mit einem versteckten
  Kommandozeilen-Argument neu auf, was Windows Defender ähnlich wie
  manche Schadsoftware-Lademechanismen behandeln könnte. Fix: separate,
  eigenständig mitgelieferte Hilfsanwendung
  [`FtpsUploadHelper.exe`/`ftps_upload_helper.py`] statt Selbstaufruf —
  **ebenfalls eine falsche Fährte**: scheiterte beim Test sogar bei
  komplett eigenständigem Aufruf (Dashboard geschlossen) identisch.
  v1.5.4: tatsächliche, per direktem Code-Vergleich mit dem
  funktionierenden Referenzskript bestätigte Ursache — `ntransfercmd()`
  in `ImplicitFtpTls` übergab seit v1.4.5 kein `session=self.sock.session`
  mehr, basierend auf einer nie verifizierten Annahme über Pythons
  Standardverhalten (per `inspect.getsource()` widerlegt: die eingebaute
  Methode macht das nicht automatisch). Die ursprüngliche vsftpd-Diagnose
  aus v1.5.0 war die ganze Zeit inhaltlich richtig, nur unvollständig
  umgesetzt. Fix: `ntransfercmd()`-Override mit `session=self.sock.session`
  in `app.py` UND `ftps_upload_helper.py` wieder ergänzt — entspricht
  jetzt Zeile für Zeile dem vom Nutzer verifizierten Referenzcode. **Vom
  Nutzer bestätigt: mehrere PLA-Drucke auf X1C und X1E ohne Probleme.**
  v1.5.5: neues, unabhängiges Problem gemeldet — ASA-CF-Drucke blieben
  beim Materialladen hängen (PLA nicht betroffen). Ursache vermutet: zu
  lockere Teilstring-Typprüfung in `_find_matching_tray()` akzeptierte
  "ASA" als Teilmenge von "ASA-CF" (analog für alle Verbundwerkstoffe).
  Fix: neue Funktion `_types_compatible()` — **bestätigte sich beim
  Nutzer-Test als NICHT die Ursache dieses konkreten Falls** (Zuordnung
  war schon vorher korrekt), Fix bleibt aber für den allgemeinen Fall
  sinnvoll. v1.5.6: tatsächliche Ursache gefunden — das gesendete
  `project_file`-MQTT-Kommando fehlte mehrere von Bambu Studio selbst
  gesendete Felder, allen voran `bed_type`, was bei anspruchsvolleren
  Materialien wie ASA-CF (hohe Bett-/Düsentemperatur) zu einem
  Hängenbleiben beim Materialladen führen kann. Fix: vollständiger
  Feldsatz ergänzt [`bed_type: "auto"`, `subtask_name`, `project_id`/
  `profile_id`/`task_id`]. **Vom Nutzer bestätigt: X1C und X1E
  übertragen und starten Drucke jetzt zuverlässig.** v1.5.7: dabei
  aufgedeckter Zielkonflikt — der A1 Mini (fkt. vor v1.5.4 einwandfrei)
  scheiterte neu mit einem neuen Fehlerbild [Timeout nach 100%
  übertragenen Bytes]. Vermutete Ursache: TLS-Session-Wiederverwendung.
  Fix: `reuse_session`-Parameter, Alternierung über die 3 Versuche
  [mit/ohne/mit] — **beim Nutzer-Test scheiterten aber ALLE 3 Versuche
  identisch, auch ohne Sitzungs-Wiederverwendung: v1.5.7 war
  unvollständig.** v1.5.8: zweiter, übersehener Unterschied zu v1.4.5
  gefunden — der seit v1.5.0 immer aktive TLS-1.2-Deckel. Fix: zwei
  vollständige, benannte Profile ("x1": TLS-1.2 + Session-Reuse; "a1":
  freie TLS-Aushandlung ohne Session-Reuse, exakt v1.4.5-Verhalten)
  statt eines Einzelschalters, Alternierung zwischen beiden über die 3
  Versuche — **beim Nutzer-Test scheiterte auch Profil "a1" identisch:
  v1.5.8 ebenfalls unvollständig.** v1.5.9: Nutzer testete Profil "a1"
  komplett eigenständig [Dashboard geschlossen] — derselbe Timeout trat
  SELBST DANN auf, was TLS UND Dashboard-Kontext beide endgültig
  ausschloss. Vermutete Ursache: schlicht ein zu kurzes Zeitlimit
  [25 Sekunden]. Fix: Zeitlimit auf 120 Sekunden angehoben
  [`ftp.connect(ip, 990, timeout=120)`] — **beim Nutzer-Test besteht der
  Fehler WEITERHIN: v1.5.9 ebenfalls nicht bestätigt erfolgreich, vierter
  Anlauf für den A1-Mini-Fall bleibt offen**. v1.5.10:
  separates, neu gemeldetes Problem — Mehrfarb-Druck auf X1C blieb beim
  Aufheizen des Druckbetts hängen [Einzelfarb-Drucke funktionieren
  weiterhin]. Direkter Start am Display bewies: Datei/AMS-Zuordnung
  korrekt, Ursache im MQTT-Kommando. Fund: `flow_cali` war fest auf
  `False` gesetzt, Referenzbibliothek `bambulabs_api` nutzt standardmäßig
  `True`. Fix: `flow_cali` auf `True` geändert. Eine Alternativtheorie
  [`ams_mapping` müsse immer 4 Elemente haben] wurde durch
  `bambulabs_api`s Dokumentation widerlegt und nicht verfolgt.
  v1.6.0: entscheidender neuer Datenpunkt für den A1-Mini-Fall — Nutzer
  verglich mit Bambu Studio, das dieselbe Datei bereits 1-2s nach 100%
  erfolgreich überträgt, was die Timeout-Theorie aus v1.5.9 endgültig
  widerlegte. Tatsächliche Ursache: `ftplib.storbinary()` ruft nach der
  Übertragung automatisch `conn.unwrap()` [formaler TLS-Abschluss] auf,
  worauf der A1 Mini offenbar nicht sauber reagiert. Fix:
  `_storbinary_no_unwrap()` [bereits einmal in v1.5.0 für die X1-Serie
  implementiert und dort verworfen, jetzt gezielt nur für Profil "a1"
  reaktiviert] — schädlich für X1, aber die Lösung für A1 Mini.
  Fünfter Anlauf für den A1-Mini-Fall; Bestätigung durch Nutzer für
  beide offenen Fälle [A1-Mini-FTPS, Mehrfarb-Druck] stand zum
  Zeitpunkt dieser Übergabe noch aus. v1.6.1: reine UX-Verbesserung
  [kein Bugfix] — neues Feld `bambu_family` ["x1"/"a1", Standard "x1"]
  beim Anlegen eines Bambu-Druckers wählbar, steuert die Startreihenfolge
  in `_ftps_upload()`s Profil-Alternierung, sodass das bereits bekannte
  Druckermodell direkt im ersten statt im zweiten Versuch verwendet
  wird. Rückwärtskompatibel über `setdefault()` in `load_config()`.
  **A1 Mini vom Nutzer bestätigt: FTPS-Upload funktioniert jetzt
  einwandfrei — die gesamte FTPS-Saga [v1.5.0–v1.6.1] gilt damit als
  abgeschlossen.** v1.6.2: neuer, echter struktureller Bug gefunden —
  "Failed to get AMS mapping table" bei Mehrfarb-Drucken auf X1C. Das
  gesendete `ams_mapping`-Array wurde kompakt in Anzeige-Reihenfolge
  gebaut statt an den echten Filament-Positionen aus der `.gcode.3mf`,
  was bei Indexlücken [mehr Filamente im Projekt als auf der Platte
  verwendet] zu einer vom Drucker abgelehnten Zuordnungstabelle führte.
  Betraf nur Mehrfarb-Drucke — bei Einzelfarb-Drucken sind kompaktes
  und echtes Array zufällig identisch. Fix in Backend
  [`_parse_3mf_filaments()` liefert jetzt `(filamente, gesamtanzahl)`,
  `preview_print()` liefert `total_filaments`] UND Frontend
  [`confirmAmsModal()` baut das Array jetzt an den echten
  `data-true-index`-Positionen] gemeinsam. Isoliert mit Node.js
  getestet, inkl. Vergleichslauf alte vs. neue Logik. Bestätigung durch
  Nutzer stand zum Zeitpunkt dieser Übergabe noch aus. v1.6.3: neues
  Feature [kein Bugfix] auf Nutzerwunsch — Druckauftrag per Drag & Drop
  jetzt auch fuer Ultimaker (`.gcode`-Dateien, Cura-Export). Erfordert
  einmalige Kopplung [Digest-Auth id/key-Paar, Bestaetigung am Drucker-
  Display] vor dem ersten Druck. Eigene RFC-2617-Digest-Auth-
  Implementierung [`_build_digest_authorization()`] statt Pythons
  eingebautem `HTTPDigestAuthHandler`, um die Datei nur einmal statt
  zweimal senden zu muessen. Gegen einen echten, selbst geschriebenen
  Digest-Auth-Testserver verifiziert. Kompletter Test gegen einen
  echten Ultimaker-Drucker stand zum Zeitpunkt dieser Übergabe noch aus.
  v1.6.4: erster Praxistest — gegen "Ultimaker Connect Raspi MK1" [ein
  Nachbau aus einem anderen Chat, nicht Original-Hardware]. Kopplung
  funktionierte, Druckstart scheiterte: "Erwartete Digest-
  Authentifizierungs-Anfrage (401) blieb aus". Ursache vermutet:
  Challenge wurde über den separaten Endpunkt `/api/v1/auth/verify`
  angefragt, den der Nachbau vermutlich nicht implementiert. Fix:
  Challenge wird direkt vom Ziel-Endpunkt `/api/v1/print_job` geholt
  [leerer POST] — **beim erneuten Test schlug auch dieser Fix fehl**
  ["HTTP 400, erwartet: 401"]: v1.6.4 ebenfalls unvollständig. v1.6.5:
  Nutzer lud den TATSÄCHLICHEN Quellcode des Nachbaus hoch [app.py,
  README.md, ultimaker_api.py] — direkte Einsicht ergab: der Nachbau
  prüft beim Druckstart überhaupt KEINE Authentifizierung, nur ob ein
  Datei-Feld vorhanden ist. Fix: `_digest_challenge_or_none()` liefert
  `None` statt Exception, wenn keine 401-Digest-Antwort kommt —
  `send_print()` sendet dann ohne Authorization-Header, funktioniert
  für beide Fälle [echte Hardware mit Zwangs-Auth UND Server ohne Auth]
  gleichzeitig. Gegen den exakten Nachbau-Code getestet. Bestätigung
  durch Nutzer stand zum Zeitpunkt dieser Übergabe noch aus. v1.6.6:
  separates, neu gemeldetes Problem — X1C blieb erneut beim Aufheizen
  hängen, diesmal bei einem EINFARBIGEN Druck mit automatischer
  AMS-Zuordnung. Nach mehreren verworfenen Zwischentheorien [flow_cali-
  Regression, JS-Bug] stellte sich heraus: der Dialog zeigte "Keine
  passende Farbe im AMS gefunden", obwohl das Fach nachweislich die
  richtige Farbe enthielt. Ursache: `_find_matching_tray()` verlangte
  eine byte-genaue Hex-Farb-Übereinstimmung — Slicer- und AMS/RFID-
  Farbwert für "dieselbe" Farbe müssen nicht byte-identisch sein. Fix:
  neue `_color_distance()`-Funktion [euklidischer RGB-Abstand] mit
  bewusst konservativer Toleranz [`COLOR_MATCH_TOLERANCE = 30`] — fängt
  kleine Profilabweichungen ab, verwechselt aber nicht tatsächlich
  unterschiedliche Farben wie Grün/Hellgrün [Distanz ~231]. Bestätigung
  durch Nutzer stand zum Zeitpunkt dieser Übergabe noch aus. v1.6.7:
  neues Feature [kein Bugfix] auf Nutzerwunsch — H2-Serie [H2S, H2D,
  H2D Pro, H2C] als dritte Druckerfamilie ergänzt. Neue Zuordnungs-
  tabelle `BAMBU_FAMILY_TO_FTPS_PROFILE` bildet Familie auf FTPS-Profil
  ab; für "h2" vorerst identisch zu "x1" [Nutzer-Vorgabe, mangels
  eigener Erkenntnisse]. Kein Test gegen echte H2-Hardware möglich —
  reine Vorsichtsannahme, kein verifiziertes Verhalten. v1.6.8: auf
  Nutzerwunsch "auf die gleiche Weise" — P1- [P1P, P1S], P2- [P2S] und
  X2-Serie [X2D] ergänzt, alle drei vorerst ebenfalls auf "x1" gemappt.
  P1 dabei etwas besser abgesichert [laut Bambu direkt technisch von
  X1 abgeleitet], X2D als offizieller X1C/X1E-Nachfolger ebenfalls
  plausibel, P2 am unsichersten [Mischung aus P1- und H2-Technik laut
  Recherche]. Validierung an beiden Stellen [Route, add_printer()]
  refaktoriert: prüft jetzt gegen die Schlüssel von
  `BAMBU_FAMILY_TO_FTPS_PROFILE` statt einer doppelt gepflegten
  Tupel-Liste — künftige Familien brauchen dadurch nur noch einen
  Code-Ort. Kein Test gegen echte P1-/P2-/X2-Hardware möglich).

</details>

- `APP_VERSION` ist die einzige Quelle der Wahrheit; der GitHub-Actions-
  Workflow liest sie automatisch per Regex aus `app.py` aus.
- Empfohlener Ablauf beim Ausliefern einer neuen Version: `APP_VERSION`
  anpassen → committen mit dem mitgelieferten Commit-Text → taggen
  (`git tag vX.Y.Z && git push origin vX.Y.Z`) → GitHub Actions baut
  automatisch Windows-exe + macOS-arm64-Build und hängt beide ans
  Release an.

---

## 10. Wie man weiterarbeitet

1. `app.py`, `README.md` und dieses Dokument in den neuen Chat geben.
2. Bei neuen Druckertypen: erst kurz recherchieren, ob/wie eine lokale
   API existiert (siehe Abschnitt 6, Punkt 1), dann analog zu den
   bestehenden `*Connection`-Klassen eine neue Klasse anlegen (oder eine
   bestehende um einen neuen `type`-Wert erweitern, falls die Anbindung
   technisch identisch ist wie bei Creality/Formlabs).
3. Neue Typen müssen an folgenden Stellen ergänzt werden (siehe Tabelle
   in Abschnitt 3 "Wichtigste Codestellen"):
   - Typ-Konstante (`KNOWN_TYPES` bzw. eigenes `*_TYPES`-Tuple)
   - `DashboardApp._start_printer()` und `add_printer()`
   - `api_add_printer()` (Validierung der Pflichtfelder)
   - `camera_stream()` (falls Kamera unterstützt wird)
   - Frontend: `<select id="f_type">`-Option, ein neues `<div
     id="...Fields">` im Modal, `toggleTypeFields()`, `openAddModal()`
     (Felder zum Zurücksetzen ergänzen), `submitAdd()`, `refresh()`-
     Dispatch, eine neue `render...Card()`-Funktion
   - `config.example.json` um ein Beispiel ergänzen
   - `README.md` um einen neuen Abschnitt ergänzen (Nummerierung beachten)
4. Nach jeder Änderung: kompilieren + Smoke-Test (siehe Abschnitt 6,
   Punkt 4), bevor die Datei ausgeliefert wird.

## v2.19.0 - Material-Reiter (Datenbank, Bestand, Vergleich)

**Neu (rein additiv).** Kopfzeilen-Knopf „Material“ (`openMaterial()`/`closeMaterial()`,
Panel `#materialPanel`) mit Ansichten Bestand / Datenbank / Vergleich
(`renderMaterial()`, Praefix `mat*`/CSS `.mt-*`, i18n-Praefix `mat_*`, 67 Keys x 7 Sprachen).

**Backend.** `MATERIAL_DB` (eingebettetes JSON, 46 Linien / 304 Farben) und
`material_stock.json` (neben `config.json`, in `.gitignore`):
`GET /api/materials/db`, `GET`/`PUT /api/materials/stock` (Validierung:
Listenlaengen, Foto nur `data:image/` <= 300 kB, atomares Schreiben).
Stockformat: `{items:[{line,color,fav,photo}], fav_lines:[...]}`.

**Datenquellen / Lizenzen.** Farben+Hex: SpoolmanDB (MIT). Filament-Code/
Variant-ID: queengooborg/Bambu-Lab-RFID-Library (GPL-3.0; nur Fakten - Namen/
Nummern - uebernommen, kein Code). Eigenschaften: Bambu Lab Technical Data
Sheets und Filament Guide (Typwerte). Zusammenfuehrung ueber Produktlinie +
normalisierten Farbnamen; Farben nur in SpoolmanDB (Altbestand ohne Code)
bewusst nicht uebernommen. Bau-Skripte lagen unter `/tmp/mk6_build`
(`build_colors.py`, `build_db.py`), das Ergebnis ist in `app.py` eingebettet.

**Unsicherheiten.** (1) Kein echtes Produktfoto: generierte SVG-Spule (Farbe +
Effekt matt/silk/metal/sparkle/glow/transluzent) bzw. optional Nutzerfoto.
(2) Eigenschaftswerte sind teils je Material-Familie aus Einzel-Datenblaettern
uebernommen (Silk Multi-Color = Silk-Werte, PLA Tough+ = PLA-Tough-Werte,
PLA Basic Gradient = PLA-Basic-Dichte/Temp.); leer = nicht verifiziert; fuer 21 von 46
Linien (PLA Lite/Pure/Palette/Glow/Translucent, PETG Matte/Translucent, ABS-GF,
ASA Aero, PA6-GF, alle TPU ausser 95A HF, PVA, PPA-CF, PPS-CF, Support-Linien)
liegen keine mechanischen Werte vor, nur Temperatur-/Handhabungsdaten. (3) Datenblatt-Auffaelligkeiten:
PC-HDT-Werte wirken vertauscht (Filament Guide: 0,45 MPa = 117 C verwendet);
PAHT-CF- und PETG-CF-Schmelzpunkt beide 225 C wie gedruckt; PC FR nur UL94 V-0,
Dichte 1,18 und Vicat 114 (aus Haendlerangabe). (4) 7 Linien ohne RFID-Codes
(TPU 95A HF/90A/85A, PA6-CF, PET-CF, PPA-CF, PPS-CF) haben keine Bambu-Nummern; 16
Farben ohne Code, 7 ohne Hex (graues „?“). (5) „PLA Tough“ (aelteres Sortiment)
ist nicht enthalten. HDT = 0,45 MPa, sofern nicht anders im Datenblatt.

## v2.20.0 - Datenbank ergaenzt, eigene Materialien, Rollenbestand, Nachbestellliste

**Datenbank.** Ergaenzt aus Bambu-Datenblaettern/Store-Seiten: PA6-CF, PA6-GF,
PAHT-CF (V3.0: Zugfestigkeit 92, Vicat 220, HDT 194), ABS (Zug 41, Dehnung
10,5), ABS-GF, TPU 95A HF (Dichte 1,22, Tm 183, Zug 27,3, Dehnung >650 %),
TPU for AMS (68D), PLA Glow, PETG Translucent, PLA Aero, PVA (Tm 202, Dichte
1,27), Support for PA/PET (Tm 255, Dichte 1,17), PPS-CF (HDT 264), PETG HF,
PLA-CF (V3: Vicat 69, HDT 55, Tm 165, Tg 63). Neues Feld `shore`. Unsicher:
verschiedene Datenblattversionen weichen ab (PAHT-CF Zug 88 vs. 92 / Dehnung
8,4 vs. 10,4 -> V3.0 gewaehlt; ABS-Biegefestigkeit 62/64/68 -> Filament-Guide-
Wert 62 behalten; PA6-CF-HDT Guide 184 vs. Store 186 -> 186). Weiterhin ohne
mechanische Werte: PLA Lite/Pure/Palette/Translucent, PETG Matte, ASA Aero,
TPU 75A/85A/90A, PPA-CF, Support for PLA/ABS/PLA-PETG (keine verifizierbaren
Datenblaetter gefunden; TPU-Shore aus dem Namen).

**Eigene Materialien.** `custom_lines` in `material_stock.json`
(`{id,family,props,tags,colors:[{name,hex[],code}],custom:true}`), serverseitig
validiert (`_clean_custom_line`: nur bekannte Felder/Tags, Zahlenbereiche,
Hex 6-stellig, Name nicht doppelt zu DB-Namen). Formular `matRenderForm()`;
Umbenennen zieht Bestand/Favoriten mit; Loeschen entfernt den Bestand.

**Rollenbestand / Nachbestellung.** Bestandsitems tragen `qty` (0-9999,
Standard 1) und `reorder`. Reiter „Nachbestellung“ (`matRenderOrder`,
`matOrderCopy`). Markieren einer nicht vorhandenen Farbe legt ein Item mit
`qty:0` an. 24 neue i18n-Keys (278 je Sprache).

## v2.21.0 - Haupt-Reiter, eingeklappte Parameter, Export, Bearbeiten-Modus

**Haupt-Reiter.** `<nav class="main-tabs">` in der Kopfzeile (Drucker /
Materiallager, `showMainTab()`); der frueher Material-Knopf und der
Zurueck-Knopf (`#materialModeControls`) entfallen. Aus dem Einstellungen-Modus
wird zuerst `exitSettingsMode()` aufgerufen.

**Bestandsliste.** Parameter je Typ in `<details class="mt-par">` (standardmaessig
zu); Kartenkopf zeigt die Zahl der Farben *im Bestand* (`matCardHead(l, n)`).
Die Datenbank (`matView==='db'`) ist nur ueber „Bestand bearbeiten“ erreichbar,
„Fertig“ kehrt zurueck; der Reiter „Datenbank“ entfaellt.

**Rollenbestand 0.** Rollenzahl ist als Zahlenfeld direkt editierbar (0-9999);
0 wird gedaempft mit „aufgebraucht (0 Rollen)“ angezeigt (Material, das frueher
auf Lager war). Server akzeptiert `qty: 0` (seit v2.20.0).

**Export (nur clientseitig).** JSON `{format:'mk6-material-stock', version:1,
exported, items, fav_lines, custom_lines}` inkl. Fotos und eigener Materialien;
CSV (`;`, UTF-8 mit BOM) mit Material/Typ/Farbe/Nummer/Rollen/Favorit/
Nachbestellung/Eigenes. Kein Import (nicht gefordert) - als moegliche
Erweiterung offen. 8 neue i18n-Keys (286 je Sprache).

## v2.21.1 - feste Reiterposition, sortierbarer Bestand, keine Nachbestell-Hervorhebung

**Reiter.** `header` ist jetzt ein Grid (`1fr auto 1fr`): Titel links, `.main-tabs`
mittig (Spalte 2), Bedien-/Einstellungs-Knoepfe rechts (Spalte 3). Dadurch
bleiben die Reiter in Bedien-, Einstellungs- und Materiallager-Ansicht pixelgleich
(per Playwright geprueft: identische x/y-Position).

**Reihenfolge.** `line_order` (Liste von Typ-IDs) neu in `material_stock.json`
und PUT-API (<= 400 Eintraege); Typen ohne Eintrag folgen Favorit/alphabetisch
(`matLineOrder()`). Farben innerhalb eines Typs folgen der Reihenfolge von
`items` (`matMoveItem()`); die fruehere automatische Sortierung (Favorit zuerst,
alphabetisch) entfaellt. `line_order` ist im JSON-Export enthalten.

**Nachbestellung.** Die Markierung bleibt (`reorder`), wird in der Bestandsansicht
aber nicht mehr hervorgehoben (kein Rahmen, kein aktiver Warenkorb-Knopf);
Anzeige nur im Reiter „Nachbestellung“ (mit Zaehler). 4 neue i18n-Keys (290).

## v2.22.0 - UltiMaker-Materialien, Durchmesser-Unterteilung, DruckerFarm

**Material**
- `MATERIAL_DB` um 14 UltiMaker-Linien erweitert (`brand:'ultimaker'`, `diam:2.85`);
  alle Bambu-Linien `brand:'bambu'`, `diam:1.75`. Eigene Linien: `diam` (1.75|2.85),
  `brand:'custom'` (`_clean_custom_line`).
- Quellen: UltiMaker-TDS (PLA, Tough PLA, ABS, CPE, CPE+, PC, Nylon, PP, TPU 95A,
  PVA, PETG, PET CF), Support-Artikel (10 nicht-Composite-Materialien in 2,85 mm),
  Haendlerlisten (PETG-/PET-CF-Farben). **Unsicher**: Hex-Werte sind aus RAL
  angenaehert; nur belegte Kennwerte eingetragen (keine verifizierten
  Duesen-/Betttemperaturen fuer UM); Liste evtl. unvollstaendig.
- UI: Hersteller-Filter, Bestand in Abschnitte 1,75/2,85 mm (`matDiam`, `matMoveLine`
  verschiebt nur innerhalb des Abschnitts), Formularfeld Durchmesser,
  Transparent-/Translucent-Erkennung.

**DruckerFarm**
- Reiter `#tabFarm`, Panel `#farmPanel`; `showMainTab` kennt printers|material|farm,
  `openFarm/closeFarm`.
- Backend: `farm_layout.json`, `GET/PUT /api/farm/layout` (`_clean_farm_object`,
  max. 400 Objekte; Typen shelf|bench|printer|ams).
- Frontend (Block "v2.22.0: DruckerFarm" vor `enterSettingsMode`): isometrische
  SVG-Projektion `P(x,y,z)=[(x-y)*22,(x+y)*11 - z*1.1]`, Zelle = 20 cm, Boden 26x18;
  Modelle in `FARM_MODELS`/`FARM_AMS_MODELS`; Stil-Funktionen in `farmPrinterSvg`
  (enc, frame, slinger, ums, umopen). Zustand aus `/api/status` -> `farmState`
  (offline/idle/printing/paused/error); Animationen per CSS (`pf-*`), Phase ueber
  negatives `animation-delay`; Neuzeichnen pro Objekt nur bei geaenderter
  Signatur (`farmSig`). AMS-Spulen aus `status.ams` (`slot "u-t"`).
- Bearbeiten-Menue im Reiter (Palette, Auswahl, Zuweisung realer Drucker nach
  Hersteller, Regalboden, AMS-Nummer, Raster, Leeren).
- i18n: 38 neue Schluessel je Sprache (jetzt 328).
- Ehrlich: Modelle sind **stilisiert** und ohne Fotos/CAD nach allgemeiner Kenntnis
  der Geraete gebaut, nicht fotorealistisch. Echte Browser-Pruefung nur mit
  Playwright/Demo-Daten; Hover/Drag per Maus getestet, Touch ungetestet.

## v2.22.1 - detailgetreuere Druckermodelle in der DruckerFarm

- `farmPrinterSvg` komplett neu, neue Hilfsfunktion `farmCore` (Bett, Teil, Portal,
  Kopf). Modelltabelle `FARM_MODELS` um `fw`/`fd` (Gehaeuse in Zellen, zentriert
  in der Footprint-Flaeche), `bh`, `th`, `top`, `side`, `doors`, `spool`, `cols`,
  `heads` erweitert.
- Quellen (Masse/Aufbau): iFixit X1C (389x389x457 mm), Bambu-Quick-Start-Guide,
  Tom's Hardware/TechRadar/3dprintbeginner (X1C: Glasdeckel, getoente Tuer, Alu-Griff,
  Touchscreen, Spulenhalter hinten), Tom's Hardware/B&H (P2S 392x406x478 mm),
  B&H/Bambu-Store (H2D 514x492x626 mm, Seitenfenster laut Bambu-Wiki-Glossar),
  UltiMaker S5/S7-Seiten, TechRadar, All3DP (S5: Doppeltuer, S7: Einzeltuer,
  495x457x520 mm, Spulenhalter hinten, Display unten).
- **Unsicher/nicht verifiziert**: Die Bildinhalte der Hersteller-/Haendlerfotos
  konnten nicht angesehen werden (nur Titel/Text); Modelle sind nach Massen und
  Textbeschreibungen gebaut. A1/A1 mini (Saeulenzahl/-lage), S3/UM3 (Tuerzahl),
  UM2+ (Seitenbleche) und alle Farbtoene sind Schaetzungen.
- Bewegung physikalisch passend: CoreXY (Bambu enc/P1P, UltiMaker) Kopf X/Y,
  Bett senkt sich; Bettschieber (A1) Bett in Y, Portal steigt.

## v2.22.2 - Druckermodelle nach Herstellerfotos

- Vom Nutzer gelieferte Fotos (UltiMaker S5, Ultimaker 2, Bambu X1 Carbon, A1 mini,
  A1, A2L, P1S, P2S, X2D, H2D, H2S, H2C) als Vorlage; Funktionen `farmCore`,
  `farmPrinterSvg`, `farmAmsSvg` und `FARM_MODELS`/`FARM_AMS_MODELS` neu.
- Korrekturen gegenueber v2.22.1: UltiMaker S5/S7/S3 und UM2+ **weiss** (nicht
  schwarz); X1C silber; Display oben links an der Front (aufgesetzt bei X1/P2S/H2,
  flaches LCD bei P1S); Frontglas fast bis zum Boden; Seitenwand mit Logo;
  A1 mit zwei Saeulen + Querbalken, A1 mini mit einer Saeule rechts; keine
  Spulenhalter am Geraet; Bowdenschlaeuche bei UltiMaker.
- AMS: dunkle Box + Haube + Spulen; steht ein AMS ueber einem Drucker, wird es
  daraufgesetzt (`farmPrinterUnder`, z = Druckerhoehe), uebernimmt Ebene und (bei
  Bambu) die Zuordnung (`farmAutoAms`, beim Loslassen).
- Neue Modelle: `bambu_a2l`, `bambu_h2s`, `bambu_h2c`, `bambu_x2d` (**Massen
  geschaetzt**, nur Fotos als Quelle).
- Nicht verifiziert: Details die auf den Fotos nicht sichtbar sind (Rueckseite,
  S7/S3/UM3/P1P/H2C-Aussehen), alle Farbtoene sind Naeherungen.



## v2.23.0 - Frontale Regalansicht, Zoom, mehr Details

- Projektion: `fP(x,y,z) = [x*FARM_TW - y*FARM_KX, y*FARM_KY - z*FARM_ZS]` mit TW=30, KX=5, KY=6, ZS=1.5
  (1 Zelle = 20 cm = 30 px). y gross = naeher am Betrachter. Sichtbar: Front, Oberseite, rechte Seite.
- Umkehrung fuer Drag: `fy=p.y/KY; x=(p.x+fy*KX)/TW; y=fy`.
- Zeichenreihenfolge hinten->vorne nach Vorderkante `(y+d)*100 + x*0.01`, AMS +0.05.
- Zoom: `FARM.zoom` 1..4 (`farmZoomBy`), i18n-Key `farm_zoom` (7 Sprachen, 329 Keys).
- Helfer: `fRect, fCircF, fTxt, farmTube, farmScreenUI`; Modelle haben `txt`-Felder fuer Aufschriften.
- Beschriftung `.pf-label` 7px, Lampe r=2.2, Kabelboegen flacher.
- Grenzen: Rueckseiten, UM S7/S3/UM3, P1P, H2C-Optik nicht per Foto verifiziert; Masse A2L/H2S/H2C/X2D geschaetzt.


## v2.24.0 - Eingelegte Rollen im Materiallager, abgerundete Drucker

- Material: `matBuildLoaded(list)` aggregiert `/api/status` (nur `connected`, `ams[]` nicht leer) nach Katalog-Linie
  (`matFindLineFor`: sub_brand ohne "Bambu"-Praefix, exakt oder Suffix >= 5 Zeichen) und Farbe (`matFindColorFor`,
  RGB-Abstand <= 36 zu `hex[]`). Unbekanntes: Zeile mit Hex-Farbe. `matLoadedPoll` alle 5 s (Start `openMaterial`,
  Stopp `closeMaterial`), Neu-Rendern nur bei geaenderter Signatur und ohne fokussiertes Eingabefeld.
  Anzeige: `matLoadedHtml()` oben in `matRenderStock`, Badge `.mt-inprn` in `matColorTile`. Slot "128-x" = AMS HT.
  i18n: 7 neue Keys (`mat_loaded_*`, `mat_in_prn`, `mat_slot_*`), gesamt 336. Bestandsmengen bleiben unberuehrt.
- Rundung: `FARM_RAD=8`, `fRound`, `fRoundPoly` (gleichfarbiger Rand mit `stroke-linejoin=round`; nicht bei rgba/eigenem
  stroke), `fBox` (Front als `rect` mit rx, Oben/Seite gerundet), `fFq('L')` als `rect` mit rx.
- Test: t.py angepasst (Einstellungen-Button gezielt, Palette "X1 Carbon").
- Grenzen: Katalog-Zuordnung haengt am vom AMS gemeldeten `tray_sub_brands`; Fremdspulen ohne RFID erscheinen ohne
  Katalogzuordnung. UltiMaker meldet kein AMS, daher dort keine Anzeige.


## v2.25.0 - Zeichenstil nach Screenshot, Fortschrittsbalken, README-Bilder

- Stil (nur Optik, eigene Grafik, keine Spiel-Assets): `<defs>` in `farmSceneSvg` (pfWall, pfSide, pfFloor, pfSheen, pfCone,
  pfShadow), Wand/Boden als Verlaeufe, Deckenlampen + Lichtkegel je Regal (nur wenn Platz unter der Decke), `wallH` 290.
- Regal: Boden `FARM_BT=5` cm (farmZ/farmDims angepasst), orange `#dc8631` mit Glanz-/Schattenlinie, Pfosten grau, Schrauben
  (`fCircF`) je Boden, Lochreihe unten; Arbeitsplatte 69..75 cm.
- Druckerflaechen: `fFrontRect` (Kontur `rgba(8,10,14,.55)`, Glanz `url(#pfSheen)` ab 14 px Breite), Kontaktschatten (Ellipse).
- Fortschrittsbalken: `farmBar` + `farmBarTime(remaining_min)`, Farbe nach Zustand, nur bei Drucker auf Regal/Platte;
  Signatur `farmSig` enthaelt `remaining_min`. i18n `farm_bar_idle/offline/error` (7 Sprachen, gesamt 339).
- Namen `.pf-label` nur bei Hover/Edit, Position unter dem Balken.
- README: Bilder in `docs/` (farm_front, farm_zoom, farm_edit, material_loaded), erzeugt mit /tmp/mk6_t18/docs.py (Demo-Daten).
- Grenzen: Stil ist eine Anlehnung (Frontansicht, Farben, Balken), keine Kopie; Schattierung bleibt vektorbasiert.


## v2.26.0 - Werkstatt zuerst bauen (Modi), Duplizieren, Mitnahme

- `FARM.mode` = 'build' | 'dev' (Start: 'dev' wenn Drucker/AMS vorhanden, sonst 'build'). `farmSetMode`, `farmIsFurn`.
- Sperre: CSS `#farmSvg.m-build .pf-g(*)` und `#farmSvg.m-dev .pf-furn(*)` mit `pointer-events:none` (Klick faellt auf das
  Objekt dahinter), zusaetzlich Schutz in `farmDown`. Im Bau-Modus sind Geraete halbtransparent.
- Seitenleiste: Reiter oben, Palette je Modus (Moebel bzw. Bambu/UltiMaker/AMS), Hinweistexte, Button "Duplizieren" (`farmDup`).
- Mitnahme: `farmCarried(f)` (Geraete mit `farmSupportOf === f`) + `farmCarryMove` beim Ziehen und mit Pfeiltasten.
- i18n: 5 neue Keys (`farm_mode_*`, `farm_build_hint`, `farm_dev_hint`, `farm_dev_nofurn`, `farm_dup`), gesamt 345.
- Test: /tmp/mk6_t18/build.py (leere Werkstatt -> Regal/Platte setzen, ziehen, Duplizieren, Modus wechseln, Sperre, Mitnahme).
- Grenzen: Beim Loeschen eines Regals bleiben Geraete an ihrer Position stehen (wie vorher); Groessenaenderung
  nimmt Geraete nicht mit.


## v2.26.1 - Dunklere Werkstatt-Umgebung

- Nur Optik: Verlaeufe pfWall `#1f2630->#151b22`, pfSide `#181e26->#11161c`, pfFloor `#141a21->#0e1318`, Raster `#242c36`,
  Lichtkegel Deckkraft .13, Lampenkoerper `#6c757e`; Regalbretter `#b9792f`, Pfosten `#4a515b`/`#79818b`, Arbeitsplattenbeine `#6a727c`.
- Docs-Bilder in `docs/` neu erzeugt (docs.py/docs2.py). Keine Logik-Aenderung.


## v2.27.0 - Freie Regalboeden, Raum passt auf den Bildschirm, Auswahl-Bug, eckige Tueren

- Regalboeden: Feld `bz` (Liste cm-Hoehen, max. 5, 0..270) am Regal (Backend `_clean_farm_object`); Frontend `farmBoardZ` liest `bz`,
  Fallback `10+85*k`; `farmEnsureBz`, `farmSetBoard`, `farmShelfTop` (Regalhoehe). Boeden als `<g class="pf-board" data-board="k">`,
  Zeichenreihenfolge nach Hoehe sortiert. Maus: `FARM.drag.kind='board'`, Raster 5 cm, Umschalt = Regal statt Boden verschieben.
  Eingabefelder "Boden n: Hoehe (cm)". Duplizieren kopiert `bz`. Geraete folgen ueber `farmZ` (Level -> Bodenhoehe).
- Ansicht: `farmFit()` setzt `--farmH` = Fensterhoehe - Position - 66 px (min. 340); SVG `height:calc(var(--farmH)*zoom)`,
  Scroll-Container `max-height:var(--farmH)`. Getestet 1366x768 und 1920x1080 ohne Scrollbalken. Resize-Listener.
- Bug "Bambu-Drucker nicht auswaehlbar": Ursache CSS `#farmSvg.m-dev .pf-furn *{pointer-events:none}` - die Geraete auf einem Regal
  liegen im selben `<g class="pf-furn">` wie das Regal und wurden mitgesperrt. Jetzt nur `.pf-furn > :not(.pf-g)`.
  Getestet: Auswahl per Maus, Zuweisung des realen Druckers, Verschieben.
- Tueren: Bambu-Frontscheibe mit `data-sharp="1"` (rx 0.8) statt abgerundet (`fFq`); Gehaeuse/Sockel bleiben gerundet.
- i18n: `farm_board_h`, `farm_board_hint` (7 Sprachen, gesamt 347).
- Grenzen: Boeden koennen sich ueberschneiden/kreuzen (keine Mindestabstandspruefung); Regalhoehe > Raum (290 cm) wird nicht geprueft.


## v2.28.0 - Export, AMS auf Regalboden ueber Drucker, Markierung statt Abschnitt im Bestand

- Export: `farmExportSvg(scale)` baut die Szene neu (`FARM.edit=false`, Zoom 1), bettet relevante CSS-Regeln (`.pf-*`, `farmSvg`,
  Keyframes) und einen dunklen Hintergrund ein, setzt `font-family`, blendet Namen ein (`.pf-label{opacity:1 !important}`).
  `farmExport('png'|'svg')`: PNG ueber `Image` + `canvas` (Faktor 2,5), Download per `<a download>`. Dateiname `Werkstatt-<Datum>`.
- AMS: `farmPrinterUnder` verlangt jetzt gleiche Stuetze (Regal/Platte) UND gleiche Ebene; sonst steht das AMS auf seinem Boden.
  `farmAutoAms` setzt die Ebene beim Ablegen ueber einem Drucker nur, wenn `manual_level` nicht gesetzt ist; `farmSetProp('level')`
  setzt `manual_level=true` fuer AMS (Backend speichert `manual_level`). Hinweistext `farm_ams_hint`.
- Material: Abschnitt `matLoadedHtml` entfernt; Kachel bekommt `.mt-inprn` (Symbol + Anzahl, Tooltip `matLoadedWhere`) und Klasse
  `loaded`; `matLoadedExtra()` zeigt nur eine Zeile fuer eingelegte Rollen ohne Bestandseintrag.
- i18n: `farm_export`, `farm_ams_hint`, `mat_loaded_extra` (gesamt 350). Alte Keys `mat_loaded_sum/none`, `mat_in_prn` ungenutzt.
- Grenzen: PNG-Export laeuft im Browser (SVG -> Canvas), sehr grosse Szenen sind nicht begrenzt; Animationen sind im Export statisch;
  SVG enthaelt Systemschrift (Arial/Helvetica).


## v2.29.0 - Raum-Objekte in der DruckerFarm, kompaktes Layout im Bestand

- Bestand: `matRenderStock` setzt die Karten je Durchmesser in `.mt-cards` (Flex-Wrap); Karten mit <= 5 Eintraegen bekommen `.sm`
  mit `--n` (Basis `n*142px+44px`), aufgeklappte Parameter -> `:has(details[open])` volle Zeile.
- Backend: `FARM_TYPES` + `room` (`kind` fan|sensor|camera|lamp); `_clean_farm_object` bereinigt `x` (halbe Zellen), `z` (cm), `label`,
  fan/lamp: `ref`,`topic`,`on_vals`; sensor: `w`,`topic/topic2`,`unit/unit2`,`name1/name2`,`k1/k2`; camera: `cam`.
  Neue Routen `GET /api/farm/signals` (alle Sensoren/Schalter der Drucker + eigenstaendige, Werte der angefragten Topics `t=`, Kameras,
  mit `disc=1` bekannte Topics) und `POST /api/farm/switch` (`ref` `p:<drucker>:<extra>` | `s:<extra>`, `action` on|off; nutzt
  `send_extra_command` / `send_standalone_extra_command`).
- Frontend: Block `farmRoomSvg`/`farmFanSvg`/`farmLampSvg`/`farmCamSvg`/`farmSensorSvg` (Zeichnung auf der Rueckwand, `fRect`/`fBox` mit y=0),
  `farmOn` (Zustand aus Statustopic, sonst lokal `FARM.sw`), `farmHistPush` (`FARM.hist`, max. 90), `farmToggle`, `farmClick`
  (nur ausserhalb des Bearbeiten-Modus), Ziehen `FARM.drag.kind='wall'`, Pfeiltasten, `farmRoomProps`, `farmSetRoom`, `farmPickSensor`.
  `farmPoll` holt `/api/farm/signals` nur, wenn Raum-Objekte existieren oder bearbeitet wird. CSS `pf-spin`, `pf-air`, `pf-rec`.
  Export-Regex um `pfSpin|pfAir` erweitert.
- i18n: 29 neue Schluessel (gesamt 379), 7 Sprachen.
- Grenzen: nur Rueckwand; Schalter ohne Rueckmeldung; Graphen nur im Browser; keine Duplizier-Funktion fuer Raum-Objekte.


## v2.30.0 - AMS-Tooltip, Drop auf Drucker in der Farm, gleiche Kartenhoehe, kein Foto-Knopf

- AMS-Tooltip (`farmTipHtml`): sucht `st.ams_units` mit `id == o.ams_unit`, zeigt `temp` (°C) und `humidity_raw` (%) bzw. Stufe `humidity` mit `HUMIDITY_LEVELS`-Label.
- Drop: `farmDragOver/farmDragLeave/farmDrop` am `#farmWrap`; Ziel = `[data-oid]` Drucker/AMS -> `printer_id`; ruft die bestehenden Handler
  `dzDrop` (Bambu) bzw. `dzDropUltimaker` mit einem Wrapper-Objekt (`currentTarget` = echte Drop-Zone `#dz-<id>` oder Dummy-`div`) auf -> identisches
  Verhalten (Endungspruefung, Warteschlange, AMS-Dialog). Andere Typen/unzugewiesen/ausserhalb -> Toast. CSS `.pf-dropover`.
- Bestand: `.mt-cards` `align-items:stretch`, Karte als Flex-Spalte, `.mt-par{margin-top:auto}`.
- Foto-Knopf (`matPhoto`) in `matColorTile` entfernt (Funktion und Entfernen-Knopf fuer vorhandene Fotos bleiben).
- i18n: 7 neue Schluessel (gesamt 386).


## v2.31.0 - Dienst neu starten (Einstellungen)

- Backend: `BOOT_ID` (Prozessstart), `GET /api/version` liefert zusaetzlich `boot`; `POST /api/restart` startet `_restart_process()` in einem Thread
  (1,5 s Verzoegerung, damit die Antwort rausgeht).
- Fehlerbehebung in `_restart_process()` (Linux/macOS, Quellcode): Werkzeug legt den Listen-Socket vererbbar an, nach `os.execv` blieb er offen und der
  neue Prozess meldete "Address already in use" -> vor `execv` werden alle Dateideskriptoren ab 3 mit `os.closerange(3, 65536)` geschlossen. Betrifft
  auch den Neustart nach einem Update im Quellcode-Betrieb. Windows-Quellcode-Betrieb (`os.execv`) und EXE-Pfad (detached `cmd`) sind unveraendert
  und hier NICHT getestet.
- Frontend: Abschnitt "Dienst neu starten" in den Einstellungen, `restartClick()` (Rueckfrage, POST, pollt `/api/version` bis `boot` abweicht, dann `location.reload()`;
  nach ca. 5 Min Hinweis auf manuellen Neustart).
- i18n: 6 neue Schluessel `restart_*` (gesamt 392).


## v2.31.1 - Kacheln im Bestand zeilenweise auf einer Linie

- Ursache des Versatzes: Karten einer Zeile waren zwar gleich hoch (`align-items:stretch`), aber umbrechende Kopfzeilen (Name, Tags, Pfeile) schoben die Kacheln
  einzelner Karten nach unten. `matAlignRows()` (nach `renderMaterial`, bei `resize`, bei `toggle` der Parameter, nach `document.fonts.ready`) gruppiert die
  Karten je `.mt-cards` nach `offsetTop` (= Zeile) und setzt `min-height` der Kopfzeilen und der `.mt-grid`-Bereiche auf das Maximum der Zeile; `.mt-head` mit `align-content:flex-start`.
- Getestet bei 1880/1500/1100 px Breite: Kachel-Oberkanten, Karten- und Kachelhoehen je Zeile identisch, auch nach Aufklappen der Parameter.


## v2.32.0 - Speicherort der Druckdateien

- Neu: `STORAGE_SUBDIRS` (print_history, print_queue, farmbot_queue), `set_storage_dir()`, `files_root()` (gewaehlter Ordner, bei Fehler Fallback `base_dir()` + einmalige Warnung).
  `PrintHistoryStore.dir_for` und `PrintQueueStore.dir_for` nutzen `files_root()`. `config.json`-Schluessel `storage_dir` (leer = Standard), `GET /api/settings` liefert ihn mit.
  config.json, material_stock.json und farm_layout.json bleiben bewusst im Programmordner.
- API: `GET /api/storage` (configured/effective/default/is_default/files/bytes/status), `GET /api/storage/browse?path=` (nur Ordnernamen, Laufwerke unter Windows, ausgeblendet: Namen mit `.`/`$`),
  `POST /api/storage/mkdir`, `POST /api/storage/apply {path, move}`. Der Ordner-Dialog liest das Dateisystem des Servers; das Dashboard hat keine Anmeldung (wie alle anderen Endpunkte).
- `storage_apply()`: Pruefungen (nicht identisch, nicht in/ueber den Datenordnern des anderen Orts, beschreibbar, freier Platz). Ohne `move`: nur umschalten. Mit `move`: Hintergrund-Thread
  `_storage_move_worker`: Phase 1 kopiert (ueber `.part`-Datei) ohne Sperre; Phase 2 haelt kurz die Locks der drei Stores, kopiert Nachzuegler, fuehrt `index.json` per `job_id` zusammen
  (`_storage_merge_index`), prueft Groessen, schaltet um (`_storage_switch`: config + `files_root`), loescht erst dann die alten Dateien und leere Ordner. Fehler in Phase 1/Pruefung -> Zustand `error`, nichts veraendert.
- Frontend: Abschnitt "Speicherort der Druckdateien" nach "Druckverlauf", Ordner-Dialog `#storModal`, `storage*()`-Funktionen, Fortschrittsbalken (Polling `/api/storage`).
  "Dienst neu starten" steht jetzt als letzter Abschnitt (nach Log).
- i18n: 24 neue Schluessel `stor_*` (gesamt 416). Doku-Bild `docs/settings_storage.png` (Beispielwerte).
- Getestet (Linux): Verschieben hin und zurueck inkl. index-Zusammenfuehrung (4 Eintraege), Umschalten ohne Verschieben, Fehlerfall (Kopierfehler -> nichts geaendert), Fehlerfaelle der Pruefungen, Browse/mkdir, UI per Playwright.
  NICHT getestet: Windows-Laufwerksliste/UNC-Pfade, Netzlaufwerke, sehr grosse Datenmengen.


## v2.33.0 - Ansicht fuer kleine Bildschirme (5" hochkant)

- Reine CSS-Aenderung, ein neuer Block am Ende des `<style>`: `@media (max-width:760px)` und `@media (max-width:400px)`. Keine Funktion, keine Texte, keine API geaendert.
- Ausgangslage (Messung bei 480 px): einziger Ueberlauf war die Kopfzeile (Reiter + Layout-Umschalter + Einstellungen, scrollWidth 865). Dialoge hatten feste Breiten (400/460/480/560 px).
- Kopfzeile: Flex mit Umbruch, Reiter als eigene volle Zeile (`order:3`), `.layout-switch` ausgeblendet (unter 760 px ist ohnehin 1 Spalte), kleinere Buttons; im Einstellungsmodus brechen "Zur Bedienung/Speichern" unter den Titel um.
- Dialoge: `.modal-backdrop:not(.cam-modal) .modal{width:100% !important; max-height:100dvh-16px}` (ueberschreibt die festen Breiten), `.ams2` ohne Innenabstand (eigene Kopf/Fuss-Bereiche), Knoepfe in Dialogfuessen flexibel. Kamera-Vollansicht (`.cam-modal`) ausgenommen.
- Einstellungen: `.manage-row` bricht um (Name oben, Auswahl/Knoepfe darunter), kleinere Abstaende; Karten-/Material-/Farm-Padding reduziert.
- Getestet mit Playwright bei 480x853 und 360x640: `scrollWidth == Viewportbreite` im Drucker-Reiter, Einstellungen, Materiallager und DruckerFarm; alle 11 Dialoge liegen komplett im Bild; Regression t.py/v30.py/mat.py ohne Fehler.
  NICHT getestet: echtes Touch-Geraet/5"-Hardware, Querformat auf dem kleinen Display, DruckerFarm-Bedienung per Touch (Zoom/Verschieben unveraendert).
- Doku-Bilder `docs/mobile_printers.png`, `docs/mobile_ams.png` (Beispieldaten).


## v2.33.1 - AMS-Balken gleich lang

- Fehler: In `renderAms()` bekam das geladene Fach (`.ams-slot-active`) ein Marker-Element (`.ams-active-badge`, 8 px + 10 px Abstand) als zusaetzliches Flex-Kind; die Namensspalte `.ams-meta` blieb 110 px breit, dadurch begann der Balken (`.ams-track`) 18 px weiter rechts und war kuerzer.
- Fix (nur CSS): Badge feste Breite 8 px, `.ams-slot-active .ams-meta{width:92px}` gleicht das aus; `.ams-meta` mit `overflow:hidden; text-overflow:ellipsis` und `title` fuer lange Namen.
- Gemessen (Playwright, 4 Faecher, 2. aktiv): Balken-Start und -Ende in allen Zeilen identisch (819,3 / 1051 px). Nicht getestet: andere Schriftarten/Skalierung im echten Browser des Nutzers.


## v2.34.0 - DruckerFarm-Umbau, Materiallager

- **Trennwand** (`type:"wall"`): Backend `_clean_farm_object` (orient x|y, len 1-60, h 50-290, door), Frontend `farmWallSvg` (halbtransparent, Tuer = 4 Zellen Luecke + Sturz), Palette in Schritt 1, Props in der Seitenleiste; `farmIsFurn` schliesst Waende ein (Schritt 1).
- **Raumgroesse automatisch:** `FARM_W/FARM_D` sind jetzt `let` und werden in `farmAutoSize()` (Aufruf am Anfang von `farmSceneSvg`) aus dem Umriss + 2 Zellen berechnet (min 12x7, max `FARM_MAXW/MAXD` 60x30, gerade Werte); waehrend `FARM.drag` nur wachsend. `farmClamp` begrenzt nur noch auf MAX. `farmRoomH()` = hoechstes Objekt + 35 cm (215-290). Ansicht: viewBox-Raender kleiner, `farmFit` min 420 px / Rand 40.
- **Mehrfachauswahl:** `FARM.multi`, `FARM.marq`; Rahmen in `farmDown` (freie Flaeche), `farmMarqUpdate/farmMarqFinish` (Auswahl nach Objektmitte in SVG-Koordinaten), Drag `kind:'multi'` (gemeinsame Begrenzung, AMS-Nachbearbeitung), Pfeiltasten/Entf, Umschalt+Klick. Seitenleiste zeigt Anzahl.
- **Modelle:** `FARM_BRANDS`, `FARM_BRAND_TYPES`/`farmBrandTypes()` (Zuordnung echter Drucker-Typen), IIFE `add(...)` nach `FARM_MODELS` (jetzt 50 Modelle), neuer Stil `resin`, Parameter `mk` (Herstellertext) und `txt` fuer enc/frame/slinger. Alle Masse geschaetzt.
- **Material:** `MAT_BRANDS` (+eSUN, Polymaker, SUNLU, PrimaSelect; 29 neue Linien in `MATERIAL_DB`, brand-IDs esun/polymaker/sunlu/primaselect), `matTempBadges`, `matTempBar` (Skala 0-400 °C), hervorgehobene Zeilen `tm`/`noz`, Herstellermarke auf der Karte.
- i18n: 15 neue Schluessel (gesamt 431), 7 Sprachen gleich.
- Getestet (Linux, Playwright): alle 50 Modelle zeichnen ohne NaN/Fehler, Wand + Raumgroesse, Rahmenauswahl (3 Drucker) und gemeinsames Verschieben, Materialfilter/Badges/Skala. NICHT getestet: Touch-Bedienung des Rahmens, Windows/Mac, Wand-Darstellung bei sehr vielen Objekten, Datenwerte der neuen Hersteller gegen Datenblaetter.


## v2.34.1 - Materiallager: Temperaturstabilitaet, Creality, Recreus

- `matStab(l)` (HDT > Vicat > Tg > Tm), `matTempBadges` zeigt *Formstabil bis X °C* + Schmelzpunkt, `matTempBar` Skala 0-300 °C mit HDT/Vicat/Tg/Tm (Duesentemperatur entfernt); Zeilenhervorhebung hdt/vicat/tg/tm.
- `MAT_BRANDS` + creality, recreus; 15 neue Linien (10 Creality, 5 Recreus); HDT-Typwerte fuer die Linien von eSUN/Polymaker/SUNLU/PrimaSelect ergaenzt (PLA 55, PETG 70, ABS 90, ASA 95, PC 110 °C). Alle Werte Naeherungen, nicht gegen Datenblaetter geprueft.
- i18n: +2 Schluessel (433). Getestet: py_compile, node --check, Sprachparitaet, Playwright-Ansicht Creality (Badges, Skala).


## v2.34.2 - Erweichungstemperaturen, Farm-Kamera

- `MAT_TYP` (Familienwerte HDT/Vicat) + `matVals()`: fehlende HDT/Vicat werden typisch ergaenzt (`typ:true`, Anzeige "~" + "typisch"); `matTempBadges`/`matTempBar` nutzen `matVals`. Werte sind Schaetzungen je Familie, nicht aus Datenblaettern.
- Farm: Kamera-Auswahl mit `optgroup` RTSP (`FARM.sig2.cameras`, Ref `c:<id>`) vor Drucker-Kameras; Tooltip-Live-Bild (`/camera/rtsp/<id>` bzw. `/camera/<printer>`) mit 400-ms-Verzoegerung, `farmTipHide` beendet den Stream. i18n +4 (437).
- Getestet: Tooltip-Bild-URL, Gruppen, Badges, ohne JS-Fehler. NICHT getestet: echter RTSP-Stream/ffmpeg im Tooltip.


## v2.35.0 - Druckeinstellungen, Mindestmenge, Textfelder

- Material: `matTempBadges` nur noch Formstabil. `matPrintHtml(l)` + `MAT_PS` (Luefter/Geschwindigkeit/Platte/Hinweis je Familie, `n` = Alias fuer Hinweistext) + `MAT_PS_KEYS` (noz/bed/dry/hard/enc wandern aus der Parametertabelle in den Block "Empfohlene Druckeinstellungen"). Familienwerte sind Richtwerte aus eigener Kenntnis, nicht je Produkt geprueft.
- Bestand: Feld `min` je Item (Backend-Bereinigung 0-9999, Default 0), `matNeedsOrder(i)` = `reorder` oder `qty < min`; Nachbestellliste, Kopieren und Zaehler nutzen es (nichts wird persistiert, die Liste ergibt sich aus dem Bestand). Kachel `.low`.
- Vergleich: `matRenderCmp` mit optgroups "Im Bestand" / "Weitere Materialien".
- Farm: Typ `text` (Backend: text 60 Zeichen, size 1-5, color #rrggbb, bold), `farmTextSvg`/`farmTextPx`, in `farmIsFurn` (Schritt 1), sortiert hinter den Objekten; Kamera `dir` ('r'|'l'), `farmCamSvg` als Seitenansicht. i18n +30 (467).
- Getestet (Playwright): Mindestmenge -> Nachbestellung, Vergleichsgruppen, Text anlegen/aendern, Kamera-dir im Layout, keine JS-Fehler. Nicht getestet: Text-Export (PNG/SVG), sehr lange Texte im Raum, Mindestmenge bei sehr grossem Bestand.


## v2.35.1 - Bugfix: Platte 2+ (Filament-Zuweisung)

- Ursache: `_parse_plate1_used_filament_indices`, `_extract_print_duration_seconds`, `_extract_thumbnail` und der `project_file`-Befehl nahmen fest Platte 1 an. Eine einzeln exportierte Platte N>=2 enthaelt `Metadata/plate_N.gcode` und `<plate>` mit `index=N` -> keine Treffer -> Rueckfall auf ALLE Projekt-Filamente.
- Fix: `_bambu_plate_number(local_path)` (plate_1 vorhanden -> 1, sonst kleinste plate_N), genutzt in allen vier Stellen; `send_print` legt `plate` in `ams_summary`, `_request_print` sendet `param: Metadata/plate_<N>.gcode`.
- Getestet mit synthetischen 3MF-Dateien (Platte 1, 2, 3, Datei mit Platte 1+2). NICHT mit einer echten Bambu-Studio-Datei und NICHT am echten Drucker getestet (Annahme: Einzelexport einer Platte N enthaelt plate_N.gcode, wie in der Community-Doku zum Format).


## v2.35.2 - Fortschrittsbalken bei schmalem Fenster

- `.progress-row` ist jetzt `flex-wrap:wrap` mit `.progress-track{flex:1 1 120px;min-width:120px}`; der Abbrechen-Knopf (`.btn-mini` in der Zeile) hat `order:9` und wird per `::after` (order 8, volle Breite, Hoehe 0) in eine eigene Zeile rechtsbuendig geschoben. Balkenhoehe 12 px. Gilt fuer alle Druckertypen (gemeinsame CSS-Klasse).
- Getestet (Playwright, 96 % Fortschritt, Fensterbreiten 320/480/640/900/1400 px): Fuellung = 96 % der Balkenbreite, Knopf unter dem Balken. Der Screenshot des Nutzers lag nicht vor, die Ursache (Balken zwischen Vorschaubild, Prozentanzeige und Knopf eingequetscht) ist aus dem CSS abgeleitet.


## v2.35.3 - Aktives AMS-Fach beim Rollenwechsel (H2S + AMS 2 Pro)

- Meldung: Wenn waehrend des Drucks eine Rolle leer laeuft, sprang der orange Pfeil auf Fach 0, obwohl dort ein anderes Material (PA6-GF bei PLA-Druck) liegt.
- Aenderung in `_apply_print_report()` + neue Methode `_stabilize_active_slot()` (nur bei `gcode_state` RUNNING/PAUSE/PREPARE, nicht bei externer Spule 254): leere Faecher sind nie aktiv; meldet der Drucker keinen gueltigen Wert (z. B. 255), bleibt das zuletzt gueltige Fach markiert (ist es leer, gilt `ams.tray_tar`); springt der Wert auf ein Fach, das weder `tray_tar` noch das bisherige Fach ist, bleibt die Anzeige beim bisherigen bzw. beim Ziel-Fach. Ohne `tray_tar` wird ein Wechsel auf ein ANDERES Material erst nach 8 s unveraenderter Meldung uebernommen. Mehrduesen-Pfad (`device.extruder`): nur Gueltigkeits-/Halte-Regel.
- Jede geglaettete Abweichung wird einmalig je Wertekombination mit `tray_now`/`tray_pre`/`tray_tar` geloggt (`[MK6] Aktives AMS-Fach geglaettet ...`).
- NICHT an echter Hardware bestaetigt: was der H2S beim Rollenwechsel tatsaechlich in `tray_now`/`tray_tar` meldet, ist unbekannt; die Regeln sind eine Schutzmassnahme. Getestet mit simulierten Reports (Rollenwechsel mit/ohne `tray_tar`, 255, leeres Fach, Multicolor-Wechsel, Leerlauf, externe Spule, Zeitverzoegerung).

## v2.36.0 - Beleuchtungs-Schalter und Formlabs Cloud

- **Licht (Bambu):** `lights_report` im print-Report -> `status["light_nodes"]`/`["light_on"]`; `PrinterConnection.set_light(on)` sendet `{"system":{"command":"ledctrl","led_node":...,"led_mode":"on|off","led_on_time":500,"led_off_time":500,"loop_times":0,"interval_time":0}}` je Knoten (OpenBambuAPI mqtt.md); Fallback ohne Report: A1 `work_light`, sonst `chamber_light`. Route `POST /api/printers/<id>/light` `{"on":bool}`; `all_status()` liefert `light_supported`. Frontend: `renderExtras()` zeigt den Schalter in der Extras-Zeile (`lightCommand()`, Klasse `.state-on`). Nicht an echter Hardware getestet (insb. ob Firmware im LAN-Modus ledctrl ohne Zusatzfreigabe annimmt); andere Druckertypen bewusst ohne Licht (keine belegte API).
- **Formlabs Cloud:** `FormlabsCloudClient` (OAuth2 Client Credentials, POST `https://api.formlabs.com/developer/v1/o/token/`, `GET /printers/`, Token-Cache, 1 Abruf/30 s fuer alle Karten, 401 -> Token neu, 429 -> Meldung) + `FormlabsCloudConnection`. Zuordnung Karte->Cloud-Drucker: `fl_serial` (config.json) > Alias = Kartenname > Seriennummer = Kartenname > einziger Drucker. Fortschritt aus `currently_printing_layer/layer_count` (sonst Zeit), Material aus `material_name` bzw. eingesetzter Kartusche. Aktiv, wenn Client-ID und Secret gesetzt sind (nur Typ `formlabs`; Wash/Cure bleiben auf PreFormServer). Einstellungen -> "Formlabs Cloud" (`PUT /api/formlabs-cloud`, `POST /api/formlabs-cloud/test`); Secret wird nie ausgeliefert, leeres Feld = unveraendert. `config.json`: `formlabs_cloud{client_id,client_secret}`.
- Quelle: offizielle Formlabs-Web-API-Doku (formlabs-web-api-latest.html); das Repo Barytonsax/ha-formlabs nutzt dieselbe Cloud-API (README geprueft, Quellcode nicht abrufbar). Die Doku nennt widerspruechlich `grant_type=client_credentials` (Beschreibung) und `client_secret` (Beispiel); verwendet wird `client_credentials`. Werte von `printer_status.status` sind nicht vollstaendig dokumentiert.
- NICHT mit echtem Formlabs-Konto/Drucker getestet (Netzwerk der Entwicklungsumgebung erlaubt api.formlabs.com nicht): getestet mit gemockten Antworten (Token, 401-Wiederholung, Cache, Zuordnung, Fortschritt/Material, Flask-Routen, Secret-Schutz) und Playwright (Licht-Schalter, Einstellungs-Bereich). i18n: 11 neue Schluessel x 7 Sprachen (478).

## v2.36.1 - Formlabs vollstaendig offline (PreForm API v1)

- Anlass: Nutzer verlangt vollstaendig offline nutzbare Formlabs-Anbindung (Cloud bleibt nur optional). Quelle: developer.formlabs.com (Devices-Referenz, Device-Konzept, CLI-Seite).
- Befund: Die aktuelle Local API (PreForm API v1, `1.0.0-alpha.2`) nutzt `GET /v1/device/list/` und `POST /v1/device/discover/` (Body `timeout_seconds`, `printer` = IP/Seriennummer; blockiert bis zum Timeout). Die bisher benutzten Pfade `/devices/` und `/discover-devices/` stammen aus der aelteren Version (0.8-0.9) und sind in der v1-Doku nicht aufgefuehrt - vermutlich der Grund fuer "funktioniert immer noch nicht" (NICHT an echter Hardware bestaetigt).
- Aenderung in `FormlabsLocalApiConnection`: v1 zuerst, bei 404/405 Rueckfall auf alt (zuletzt erfolgreiche Variante wird gemerkt, `_api`); `_list_devices()`; Discover-Timeout 25 s; Wiederholung der Suche alle 60 s solange nicht verbunden; v1 liefert alles in der Liste (kein Einzelabruf). Neue Felder: `estimated_print_time_remaining_ms` -> `remaining_min` (Anzeige in der Karte), `tank_material_code`/`cartridge_data[].cartridgeMaterialCode`/`printer_material_code`/`cylinder_material_code` -> Material. `status` ist laut Doku menschenlesbar ("nicht darauf matchen") und wird nur angezeigt.
- Grenze: die v1-Geraeteliste enthaelt weder Jobname noch Prozentwert (Fuse: nur `printing_layer`) - es wird nichts erfunden; Fortschrittsbalken bleibt bei 0 %, Restzeit wird angezeigt. Lokale Drucker werden laut Doku ohne Login gefunden; Dashboard-/Fleet-Control-Geraete brauchen Login. Der PreFormServer selbst muss auf einem PC im Netz laufen (Fehlermeldung nennt das jetzt).
- Getestet mit Fake-Server (v1-only, alt-only, falsche IP, nicht erreichbar); nicht mit echtem PreFormServer/Drucker. Die OpenAPI-Datei war nur teilweise lesbar (Geraete-Schemas aus der Devices-Seite).

## v2.37.0 - PreFormServer aus dem Dashboard verwalten

- Anlass: Nutzerwunsch "PreFormServer mit in das Programm integrieren". Der Server wird bewusst NICHT mitgeliefert: Formlabs verteilt ihn getrennt von PreForm und nennt in der Doku keine Weitergabebedingungen (Headless-Guide); ausserdem war ein Download hier nicht moeglich. Stattdessen startet/stoppt das Dashboard ihn (`PreFormServerManager`).
- Aufrufe laut developer.formlabs.com: Windows `C:\PreFormServer\PreFormServer.exe --port <p>`, macOS `/Applications/PreFormServer.app/Contents/MacOS/PreFormServer --port <p>`, Docker `formlabs/preform-server:release-latest` (`-p 127.0.0.1:<p>:<p> --port <p>`); "READY FOR INPUT" in der Ausgabe = bereit. Suchreihenfolge: konfigurierter Pfad (`preform_autostart.exe`) > Umgebungsvariable `PREFORM` > Standardpfade > Docker. Port aus `preform_server` (nur localhost). Laeuft bereits ein Server am Port, wird er erkannt ("extern") und nicht doppelt gestartet. Stoppen beendet den ganzen Prozessbaum (POSIX: Prozessgruppe, Windows: taskkill /T; Docker: `docker stop`).
- config.json: `preform_autostart{enabled,exe}`; `enabled` startet den Server beim Dashboard-Start (atexit-Stopp; Umgebungsvariable `MK6_NO_PREFORM_AUTOSTART` unterdrueckt den Autostart, z. B. fuer Tests). Routen: `GET/PUT /api/preformserver`, `POST /api/preformserver/start|stop`. UI: Einstellungen -> "PreFormServer (Formlabs, offline)". 15 neue i18n-Schluessel x 7 Sprachen (493).
- Ein vom Dashboard gestarteter Server bleibt ausgeloggt (Doku: von Terminal gestartet = ausgeloggt) - fuer lokale Drucker ist laut Doku kein Login noetig.
- Getestet mit einem Fake-Server-Skript (Start, READY-Erkennung, doppelter Start, Stopp inkl. Kindprozess, externer Server, Remote-URL, fehlendes Programm/Docker, Docker-Daemon nicht erreichbar) und Playwright; NICHT mit dem echten PreFormServer, nicht unter Windows/macOS.

## v2.38.0 - PreFormServer im Release-Zip

- Workflow (`build-exe.yml`): neue Schritte "Windows/macOS - PreFormServer herunterladen". Quelle: https://formlabs.com/support/Formlabs-API-downloads-and-release-notes/ - Links nach dem Muster `https://downloads.formlabs.com/PreFormServer/Release/<Version>/PreForm_Server_win_<Version>_release_releaser_<Build>.zip` bzw. `PreForm_Server_mac-arm64_...`; der Link mit der hoechsten Version wird per Regex (pwsh) bzw. `grep | sort -V` gewaehlt. Rueckfall: zuletzt bekannter Link (3.66.0, 10.12.2026): win `.../3.66.0/PreForm_Server_win_3.66.0_release_releaser_679_143247.zip`, mac-arm64 `.../3.66.0/PreForm_Server_mac-arm64_3.66.0_release_releaser_679_169938.zip`. Schlaegt alles fehl: nur Warnung, Zip ohne PreFormServer.
- Windows: der gesamte Ordner, in dem `PreFormServer.exe` im Archiv liegt, wird nach `dist/` kopiert; Zip jetzt `Compress-Archive dist/*`. macOS: `PreFormServer.app` (oder Binary) nach `dist/`, Zip per `zip -qry` (Exec-Bits).
- app.py: `PreFormServerManager.bundled_exe()` sucht neben der Dashboard-exe (`PreFormServer.exe`, `PreFormServer`, `PreFormServer.app/Contents/MacOS/PreFormServer`, Unterordner `PreFormServer/`); hoechste Prioritaet nach dem konfigurierten Pfad. `maybe_autostart()`: startet automatisch, wenn `preform_autostart.enabled` ODER (mitgelieferter Server gefunden UND mind. ein Formlabs-Drucker eingerichtet); beim Programmstart vor den Druckerverbindungen und beim Hinzufuegen eines Formlabs-Druckers. Erneute Geraetesuche alle 20 s solange nicht verbunden. i18n-Hinweistext (pfs_hint) in 7 Sprachen angepasst. Docker bleibt Rueckfall.
- NICHT geprueft: ein echter Workflow-Lauf (kein Zugriff auf GitHub Actions/Formlabs-Server von hier; die Download-Seite konnte nur ueber den Web-Abruf gelesen werden, ob sie fuer den Runner ohne Browser dieselben Links liefert, ist offen -> dann greift der Rueckfall-Link); Aufbau des Formlabs-Zips (Lage von PreFormServer.exe bzw. .app) ist angenommen und wird per Suche gefunden; Groesse des Zips (Compress-Archive-Grenze 2 GB). Lizenz: Formlabs nennt keine Weitergabebedingungen.
- Getestet lokal: Erkennung neben dem Programm, Autostart nur mit Formlabs-Drucker, Versionsauswahl (sort -V), YAML-Struktur des Workflows.

## v2.39.0 - Formlabs Form Studio 1 und Form Studio Wash+Cure
- Neue Typen `formlabs_studio1` (Drucker, mit Material/Restzeit, Cloud-Modus moeglich) und `formlabs_studio_wc` (Wash+Cure, nur Zyklusstatus) in `FORMLABS_TYPES`; `FORMLABS_PRINTER_TYPES` fuer Material-/Cloud-Logik.
- Gleiche Klasse `FormlabsLocalApiConnection` (Abgleich per IP in der PreFormServer-Geraeteliste).
- UI: Typ-Auswahl, `FL_LABELS`, `FL_TYPES`, Farm-Marken/Modell `fl_studio_wc`, Kamera-Filter.
- UNGEPRUEFT: Die Formlabs-Doku (Local API Devices) listet beide Geraete nicht; Wash+Cure hat keine dokumentierte Netzwerkschnittstelle. Fehlertext enthaelt entsprechenden Hinweis.

## v2.40.0 - Formlabs in der Materialdatenbank
- `MATERIAL_DB` um 66 Zeilen erweitert (`brand:"formlabs"`, neues Feld `kind` = `resin`|`powder`, `family` "Resin"/"SLS"); bestehende Zeilen unveraendert (per Test geprueft). Meta-Quelle ergaenzt.
- Frontend: `matDiam()` liefert `kind` falls gesetzt; Lager-Gruppen `[1.75, 2.85, 'resin', 'powder']`; Kartenkopf zeigt Resin/Pulver statt mm; Hersteller Formlabs in `MAT_BRANDS`; i18n `mat_kind_resin`, `mat_kind_powder`, `mat_kind_h` (7 Sprachen, 496 Schluessel).
- Zahlenwerte nur belegt (siehe README); keine Duesen-/Bett-/Trocknungswerte. Alte/ausgelaufene Harze und Starter-Packs fehlen bewusst.

## v2.41.0 - Kammertemperatur-Fix, Formlabs-Symbole und -Werte
- Bambu: `_decode_chamber_temp()` - `chamber_temper`/`chamber_temp`/`device.ctc.info.temp` >= 65536 ist gepackt (untere 16 Bit Ist, obere 16 Bit Soll; 3932220 = 60/60). Soll landet in `status["chamber_target_temp"]` (noch nicht angezeigt). Aus Nutzerbefund (X1C, X1E, H2S) abgeleitet, NICHT an Hardware verifiziert.
- Materiallager: `matKindSvg()` (Flasche/Dose), `matSpoolSvg(..., kind)`.
- MATERIAL_DB: 63 Formlabs-Zeilen mit ts/el/em/fs, tg/hdt/vicat wo belegt (Quellen in `meta.sources`).

## v2.42.0 - Kammer Ist/Soll
- `chamber_target_temp` (aus dem gepackten ctc-Wert) wird in Kartenanzeige (`tempChip`, 2 Stellen) und DruckerFarm-Tooltip als "Ist / Soll" gezeigt. Soll erscheint nur, wenn der Drucker es liefert (aktive Kammerheizung); nicht an Hardware verifiziert.

## v2.43.0 - Luefter-Anzeige
- `_apply_print_report`: `status["fans"]` = {part, aux, chamber, heatbreak} in Prozent (Stufe 0-15 / 15). `renderExtras()` zeigt `.fan-box` neben dem Licht-Schalter; i18n `fan_title/fan_part/fan_aux/fan_chamber/fan_heatbreak` (501 Schluessel). Skalierung und Feldzuordnung nicht an allen Modellen verifiziert (H2D/H2S haben evtl. weitere Luefter, die fehlen).

## v2.44.0 - Luefter-Symbol
- `fanIconSvg(pct)` (3 Fluegel + Nabe, SVG) ersetzt das Emoji; CSS `.fan-ico.spin` mit `@keyframes fanSpin`, Umlaufzeit 2,5 s (1 %) bis 0,3 s (100 %), 0 % steht still, `prefers-reduced-motion` ohne Animation.

## v3.0.0 - Druckertyp-Pruefung und Standardteile (grosse Erweiterung)
- **Pruefung:** `_detect_bambu_target()` (project_settings.config `printer_model` -> slice_info `printer_model_id` -> Gcode-Config-Block), `_bambu_family_from_text()`, `DashboardApp.check_upload_target()`. `POST /api/printers/<id>/print/prepare` und `.../queue` antworten bei Familien-Abweichung mit HTTP 409 `{code:"printer_mismatch", alternatives:[...]}`; Formularfeld `force=1` ueberspringt. Frontend: `dzUploadFile()`, `showMismatchPopup()`, `mismatchUseAlt/Force/Cancel`, Modal `#mismatchModal`.
- **Standardteile:** `StandardPartsStore(PrintQueueStore)` (Ordner `standard_parts/all/`, `index.json` + `groups.json`), Eintragsfelder `printer_type, bambu_family, source_printer_name, sha1 (Duplikat-Erkennung), group_id, source_ref`. Methoden `parts_mark/list/delete/group_create/group_update/group_delete/set_group/to_queue`. Routen `/api/standard-parts` (GET), `/mark`, `/<id>` DELETE, `/<id>/thumbnail`, `/<id>/group`, `/<id>/queue`, `/groups` POST, `/groups/<gid>` PUT/DELETE.
- **UI:** Reiter `#tabParts`, Panel `#partsPanel`, `openParts/closeParts/partsRender`, `markStandardPart()` (☆ in Warteschlange und Verlauf), Modal `#partsNameModal`; CSS `.parts-*` (Projektrahmen `--gc`). i18n +30 Schluessel (531 je Sprache).
- Nicht verifiziert: Modell-IDs N2S/O1D/O1S/O1E/O1C; echte Slicer-Dateien aller Modelle; Gruppen-Drucken (ganzes Projekt auf einmal in Warteschlange) ist NICHT enthalten.

## README-Ueberarbeitung (ohne Programmaenderung, Stand v3.0.0)

README.md komplett neu gegliedert und von ca. 726 auf ca. 230 Zeilen gekuerzt: 1 Installation, 2 Drucker einrichten, 3 Reiter Drucker (Oberflaeche, Karte, Drag & Drop inkl. Typpruefung, Verlauf/Warteschlangen/FarmBot, MQTT), 4 Standardteile, 5 Materiallager, 6 DruckerFarm, 7 Einstellungen & Betrieb, 8 Build & Release, 9 Fehlersuche. Die Versionstabelle (12.11) wurde aus der README entfernt; der Versionsverlauf steht in dieser Datei. Kein Code geaendert, APP_VERSION bleibt 3.0.0.

## v3.1.0 - Ersatzteile und Wartungsbuch

- Backend (vor `/api/materials/db`): `_SPARE_PARTS_RAW` (Zeilenformat `Kategorie|Name|Familien|Symbol|Artikelnr.`, 130 Teile, IDs per `_build_spare_parts_db()`), `SPARE_PARTS_DB`, `spare_parts_stock.json` (`items`: id/qty/min/reorder/note, `custom`: eigene Teile mit `custom-`-ID), Routen `GET /api/spareparts`, `PUT /api/spareparts/stock`.
- Wartungsbuch: `maintenance_log.json` = `{printers:{id:{name,type,family,deleted,first_seen,deleted_on}}, entries:[{id,printer_id,date,hours,kind,title,note,parts,cost,created}]}`. `maint_sync()` merkt Drucker (bei `GET /api/maintenance`, bei POST und in `DashboardApp.remove_printer()` vor dem Loeschen) und markiert fehlende als `deleted`. Routen `GET /api/maintenance`, `POST/PUT/DELETE /api/maintenance/<printer>[/<entry>]`; Validierung in `_clean_maint_entry` (Datum JJJJ-MM-TT, Stunden/Kosten Zahl >= 0, Art aus `MAINT_KINDS`); POST-Feld `deduct` zieht Teile vom Bestand ab.
- Frontend: Materiallager-Ansichten `parts` und `log` (`spRender/spRenderList/lgRender/lgRenderForm`, `SP_ICONS` = 40 SVG-Symbole), CSS `.sp-*`/`.lg-*`; 60 neue i18n-Schluessel (591 je Sprache).
- Bekannte Luecken: Katalog nicht je Store-Artikelnummer; Familienzuordnung genaehert; Artikelnummern nur wo auf Haendler-/Storeseiten gesehen (FAC005, FAE010, FAF001-G, CAB035, FAC057, FAH046, DLB023, FAC034, FAM003, DLB022, SAA024, FAM016, FAC038, FAW001, FAH001-S-3, AFL001, FAT003, FAC033, FAF005-N, FAE015, FAZ001, FAS001, FAC003, DIS006, FAH022, FAH003-P, FAS050, DIS002, FAF002-P, FAC097, FAS051, SAA052, FAH001-N-1, DLB030, FAH027, FAE014-N); Druckstunden nur manuell; kein Wartungs-Knopf an der Druckerkarte.

## v3.1.1 - Wartungsbuch als eigener Reiter, Wartung-Knopf, Euro-Preise

- Wartungsbuch aus dem Materiallager entfernt: eigener Hauptreiter `#tabLog` + Panel `#logPanel` (`openLog/closeLog/openLogFor/lgRefresh`, `showMainTab` kennt printers/material/farm/parts/log). Knopf `.maint-btn` ("Wartung") in der Kopfzeile aller 5 Karten-Renderer ruft `openLogFor(printerId)` (waehlt den Drucker vor).
- Preise: sechstes Feld in `_SPARE_PARTS_RAW` (EUR, `a` = ab-Preis, 24 Teile, EU-Store-Seiten Stand 20.12.2026: z. B. Part Cooling Fan A1 10,99, Aux Part Cooling Fan 32,79, Mainboard ab 56,99, X1 Screen 160,00, AMS Hub 54,99); `price`/`price_from` im Katalog, Nutzerpreis `price` je Bestandseintrag (`_clean_price`); Anzeige `spPrice()/spEur()`, Lagerwert `spRenderValue()`; 8 neue i18n-Schluessel (599 je Sprache).
- Hinweis: Mehrdeutige Preise aus Suchausschnitten (z. B. TH Board, AC Board, Front Housing P1) wurden bewusst nicht uebernommen.

## v3.2.0 - Ersatzteile Bestand/Katalog getrennt, Wartungsbuch-Layout, X2D/A2L

- Ersatzteile: Ansicht `parts` = nur gelistete Teile (`listed` in `spare_parts_stock.json`, Migration: qty>0 oder min>0 oder reorder), Ansicht `partsdb` = voller Katalog ("In Bestand"/"Im Bestand"). Eigene Teile werden beim Anlegen gelistet. Neue i18n-Keys `sp_stock_empty/sp_add_stock/sp_in_stock/sp_remove_stock` (603 Keys je Sprache).
- Wartungsbuch: `.lg-tab` mit `table-layout:fixed`; Datum 92 px, Stunden 84 px, Art 112 px, Bezeichnung auto (Achtung: `.mt-props th{width:34%}` muss per `th:nth-child(4){width:auto}` neutralisiert werden).
- X2D (Familie `x2`) und A2L (neue Familie `a2`): Erkennung per Modellname (`\bx2d?\b`, `\ba2l?\b`), `BAMBU_OPEN_FRAME_FAMILIES={a1,a2}` (keine Kammer/AMS-Lite-Feuchte, Licht work_light), FTPS-Profil a2->a1 (Fallback x1 automatisch), Kamera a2: RTSPS falls rtsp-URL gemeldet, sonst MJPEG 6000. Ersatzteil-Familien x2 (aus p2) und a2 (aus a1+p2) approximiert. Alles ohne Hardwarepruefung.
- H2S-MQTT-Dump (vom Nutzer): offline durch `_apply_print_report` geprueft, parst fehlerfrei (Kammer ueber `device.ctc.info.temp`, Luefter alle 0 im Leerlauf -> Skala 0-15 vs 0-100 nicht pruefbar; `device.airduct.parts[]` unausgewertet, Zuordnung undokumentiert). Fuer Verifikation wird ein Dump waehrend eines laufenden Drucks benoetigt.

## v3.3.0 - Ersatzteilkatalog modellgenau

- Auslöser: allgemeine Teile ("Textured PEI Plate" fuer alle) passten nicht zu A1 mini/X1C/H2S. Katalog komplett neu: `SPARE_MODELS` (16 Modelle inkl. AMS-Varianten, Serie je Modell), `_SPARE_GROUPS` (Tipp-Kuerzel), `_SPARE_PARTS_RAW` Format `cat|name|modelle|icon|sku|preis|flag|hinweis` (flag `u` = Zuordnung nach Bauart, nicht belegt -> Karte "Passung pruefen"). 194 Teile, 62 mit `u`. `fams` der Teile enthaelt jetzt Modell-Schluessel (nicht mehr Familien); `/api/spareparts` liefert zusaetzlich `models`.
- Belegt (Recherche 20.12.2026): Plattengroessen A1 mini 180×180, A1/P1/X1/P2S/X2D 256×256 (Engineering FAP042), H2D/H2S 350×320 (FAP038), H2C 330×320 (FAP039/FAP035; A2L laut Haendler), Hotends FAH018-021 (A1-Serie inkl. A2L), FAH023-026 (H2/P2S/X2D), H2C-Induktion FAH052/054/055, H2S-Teile FAE029/030, FAF020, FAS065, FAC148-V1, FAH046; X2D/P2S FAS069/FAS075/CAB048. Preise nur EUR und nur modellgenau (A1-mini-/A1-Serie-EU-Store), USD/CAD-Preise nicht uebernommen.
- Migration: `_SPARE_LEGACY` (alte 130 IDs) -> `_migrate_spare_legacy` wandelt Bestand in `custom-alt-<id>` ("(alt)", `legacy:true`); alte Familien in eigenen Teilen via `_SPARE_OLD_FAM` auf Modelle abgebildet; `_load_spare_stock` liefert immer die bereinigte Fassung (behebt fehlendes `listed` bei Bestaenden aus v3.1.x).
- Frontend: `SP_MODELS/SP_SERIES/SP_FAM_MODELS`, `spModelSel` (Filter je Modell oder "s:<Serie>"), `spFamHit`, Karten mit Hinweis/Badge, Wartungsbuch-Teileauswahl nach Modell (`lgModel`). i18n 611 Keys je Sprache.
- Offen/ungeprueft: X2D/A2L-Plattenzuordnung (nur Engineering Plate belegt fuer X2D), alle `u`-Teile, A2L-Teile ausser Hotends/Gear/Cutter/Adapter; keine Preise fuer H2/P2S/X1/P1-Teile ausser frueher uebernommenen.

## v3.3.1 - Luefteranzeige offene Rahmen

- `_apply_print_report`: bei `bambu_family` in `BAMBU_OPEN_FRAME_FAMILIES` (a1, a2) werden `big_fan1_speed` (aux) und `big_fan2_speed` (chamber) nicht uebernommen -> Kachel zeigt nur Bauteil/Hotend. Mit H2S-Dump offline geprueft (a1/a2: part+heatbreak; h2/x1: alle vier). Gilt nach der eingestellten Familie; P1P/P1S unveraendert (nicht belegt).

## v3.3.2 - Sicherheits-/Robustheits-Audit

Methode: pyflakes + bandit, Muster-Suche (subprocess/eval/send_file/urlopen/open), manuelle Pruefung der Routen mit Dateipfaden, Frontend-Interpolationen (`${...}`) auf unmaskierte externe Werte.
Behoben:
- **XSS:** `useDiscoveredTopic('${t.topic}')` (MQTT-Topic im JS-String des Klick-Handlers -> Code-Einschleusung durch Broker) jetzt per `data-topic`; unmaskierte Werte aus MQTT/Druckerdaten (Topic, Wert, Dateiname, Status, Tray-Typ, Labels, Namen, URLs) laufen durch `escapeHtmlP()`.
- **CSRF:** `before_request`-Pruefung des Origin-Headers bei POST/PUT/DELETE/PATCH (403 bei fremdem Host); JSON-Body max. 8 MB (413). Opt-out `MK6_ALLOW_CROSS_ORIGIN=1`.
- **Header:** X-Content-Type-Options nosniff, X-Frame-Options SAMEORIGIN, Referrer-Policy same-origin (CSP bewusst nicht gesetzt: Inline-Skripte).
- **Pfade:** `_safe_seg()` fuer Drucker-IDs in den Verlaufs-/Warteschlangen-Ordnern.
- **Webcam-URL:** nur http(s)/rtsp(s) (verhindert z. B. `javascript:` bei der Weiterleitung), beim Anlegen und Bearbeiten.
- **Speicher:** MQTT-Wertespeicher (Abo auf `#`) auf 4000 Topics/2000 Zeichen je Wert begrenzt (LRU), mit Lock (vorher `RuntimeError` moeglich beim Sortieren waehrend Schreibzugriff).
- **Datenverlust:** `save_config()` atomar (Temp-Datei + `os.replace`, fsync), Rechte 600.
Bewusst nicht geaendert / Restrisiko: kein Login (Heimnetz), Bambu-/Formlabs-Protokolle nutzen MD5/SHA1/unverifiziertes TLS (durch die Geraete vorgegeben), Access Code steht beim FTPS-Upload kurz in der Prozess-Kommandozeile, Auto-Update vertraut dem GitHub-Repo (compile()-Pruefung, keine Signatur), kein DNS-Rebinding-Schutz.


## v3.4.0
- `MAINT_KINDS` um error/solution/delivery/pickup/status/note erweitert (`lg_kind_*` ×7, CSS `.lg-<kind>`, Formular-Liste `kinds` in JS).
- Familien `h3` (H3C) / `p3` (P3C): `BAMBU_FAMILY_LABELS`, `_bambu_family_from_text`, `BAMBU_FAMILY_TO_FTPS_PROFILE` (x1, unverifiziert), `BAMBU_ADAPTIVE_CAMERA_FAMILIES`, beide `<option>`-Listen, `SP_MODELS/SP_SERIES/SP_FAM_MODELS`, `SPARE_MODELS`, `_SPARE_OLD_FAM`-Map. Keine Teile im Katalog (nichts belegt).
- Standardteile: `.parts-groups` (flex-wrap), Rahmenbreite per `frameW()` aus Fensterbreite und Auftragszahl, Resize-Listener (150 ms Debounce) in `partsRender`.
- i18n: 617 Schlüssel je Sprache.


## v3.5.0
- Wartungsbuch: `_maint_apply_stock()`; Eintragsfeld `deducted` {id: Menge}; POST/PUT liefern `short`. Vor v3.5.0 abgezogene Eintraege haben kein `deducted`: Haken beim Bearbeiten ist aus, erneutes Anhaken bucht erneut.
- Bilder: `SP_ICONS` sind jetzt Funktionen (Variante), `SP_DEFS` (Verlaeufe), `spVariant`, `spIcon(k, sz, p)`.
- Namen: `_spare_store_names()`, `_SPARE_STORE_EN/DE`, Feld `names`; IDs unveraendert (Katalogname).
- Farm: `_farm_hist_worker` (Daemon-Thread), `/api/farm/signals` liefert `hist`; `farmHistPush` entfernt.
- i18n: 619 Schluessel je Sprache.


## v3.5.1
- Teilebilder: SVG-Zeichnungen (`SP_ICONS`, `SP_DEFS`, `spVariant`, `spIcon`) entfernt. Neu: `_SPARE_IMG_B64` (57 WebP 480x360, base64, am Dateiende - lange Zeilen), `_spare_img(icon, name)` waehlt das Motiv, Feld `img` je Katalogteil, Route `/api/spareparts/img/<name>.webp` (unbekannt -> `kit`), JS `spPic(p)`, `SP_ICON_KEYS`.
- Bei geaenderten Bildern `?v=351` in `spPic` erhoehen (Browser-Cache 7 Tage).
- Quelle der Bilder: `tools/ersatzteil_bilder_3d.py` (Blender `bpy`), zum Betrieb nicht noetig.

## v3.6.0
- Katalog: 6 Wolframkarbid-Hotends (H2/P2S/X2D, FAH040-045), Motive `nozzle_wc`, `nozzle_wc_hf` (`?v=360`).
- Prusa: Typen `PRUSA_TYPES`, Klasse `PrusaLinkConnection` (Digest), Route `/api/printers/<id>/prusa/print`, JS `renderPrusaCard`. Keine Warteschlange. Nicht an Hardware geprueft.
- Wartungszustand: `MAINT_PROFILES` (Intervalle + Quellen), `maintenance_state.json`, Thread `_maint_hours_worker`, Routen `/api/maintstate[...]`, JS `ms*`. Creality: `/server/history/totals` alle 300 s.
- Von Hand gewaehlte Werte: Luefter "einige hundert Stunden" -> 300 h; Elektronik 600-800 h -> 600; CORE One 3-6 Monate -> 91 Tage; XL 200-300 h -> 200.
- i18n: 696 Schluessel je Sprache.

## v3.7.0
- Druckeransicht: `morphInto()` statt `innerHTML` in `refresh()`/Farmbot-Panel (iPad/Safari sprang beim Scrollen nach oben). Nicht in Safari nachgestellt.
- MATERIAL_DB: Marke `kexcelled` (10 Linien 2,85 mm), PrimaSelect um ABS+, PLA Glow, PLA Satin, 2,85-mm-Linien und fehlende Farben ergaenzt. Bestehende Farbnamen unveraendert (Bestand verweist darauf).
- Nicht einzeln belegt: 2,85-mm-Farben von ABS/ABS+ (PrimaSelect); KEXCELLED-ABS-Temperaturen typisch; KEXCELLED TPU/Spezialmaterialien fehlen.

## v3.8.0
- Ersatzteilnamen/-hinweise in allen 7 Sprachen (`_SP_TR`, `_SP_NOTES`, `_sp_translate`); Katalognamen/IDs unveraendert. Neue Teile dort mit eintragen.
- Wartung faellig nur noch nach Druckstunden (`MAINT_HOURS_PER_DAY = 3`); Altbestand wird einmalig migriert (`unit_v = 2`).
- "Erledigt" = ein Klick, schreibt serverseitig ins Wartungsbuch (`log: true`).
- Neue Bilder `fitting4`, `pulley`. Eigene Teilefotos: `/api/spareparts/photo/<id>`, Ordner `spare_photos/` (gitignored, nicht im In-App-Update enthalten, bleibt erhalten).
- Herstellerfotos werden bewusst nicht mit ausgeliefert.

## v3.8.1
- Foto-Knopf nur in `matView === 'partsdb'`.
- DruckerFarm: Prusa-Modelle MK3.5S, MK3.9S, MINI+, CORE One, XL; Drag & Drop (.gcode/.bgcode) auf Prusa. Kein FarmBot/Warteschlange fuer Prusa.

## v3.9.0 - Warteschlange fuer alle G-Code-Drucker
- `GCODE_TYPES` (ultimaker, octoprint, creality_*, prusa_*): ein gemeinsamer Weg `send_file_print_now` + Route `/api/printers/<id>/file/print` (alte Routen bleiben als Alias).
- Neu: `OctoPrintConnection.send_print` (`POST /api/files/local`, print=true), `CrealityConnection.send_print` (`POST /server/files/upload`, print=true). Nur nach API-Doku, nicht an Hardware geprueft.
- Dateipruefung: `_detect_gcode_model` / `_printer_model_key` / `_check_gcode_target`; neues Druckerfeld `gcode_model`. Antwortformat wie Bambu (409 `printer_mismatch`).
- Doppelstart-Schutz: `upload_active`, `_queue_ids_in_flight`, 15 s Sperre nach Druckstart (`_just_started`).
- OctoPrint "Operational" gilt als frei (vorher in `PRINTER_BUSY_STATES`, Abbrechen-Knopf im Leerlauf sichtbar).
- FarmBot bleibt Bambu/Ultimaker. Formlabs ohne Warteschlange.

## v3.10.0 - PrimaSelect Flex, Hersteller bei Bambu Lab
- `MATERIAL_DB`: 8 neue PrimaSelect-Sorten (TPU 64D/77D/80A/85A/90A/95A 1,75 mm; FLEX 45D 1,75 und 2,85 mm). Farben nach primacreator.com/Haendlerseiten, Farbwerte angenaehert.
- Temperaturen teils Herstellerangabe, bei 80A/90A uebernommen; Trocknung 55 C/8 h ist der uebliche TPU-Wert, keine Angabe des Herstellers.
- Bambu-Sorten zeigen das Herstellerschild; `matName()` stellt "Bambu Lab" in Vergleich, Bestellliste, CSV und geladenem Filament voran.

## v3.10.1 - Farbverlauf der Wartungsbalken
- `msColor()` liefert statt drei Stufen einen stufenlosen HSL-Verlauf (Restzeit 100 % gruen, 50 % gelb, 0 % rot); gilt fuer Druckerbalken, Aufgabenbalken und deren Text.

## v3.11.0 - Wartungsbalken fuellen sich
- `msBar()` zeigt den verbrauchten Anteil (`msUsed()` = 100 - pct); faellig/ueberfaellig = voll und rot. Die API liefert `pct` weiter als Restzeit. Prozentzahl und `ms_hint` (7 Sprachen) angepasst.
