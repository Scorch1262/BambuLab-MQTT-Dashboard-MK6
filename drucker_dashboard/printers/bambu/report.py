"""Bambu-Lab-Anbindung, Teil: report."""

from datetime import datetime
import time

from drucker_dashboard.cameras import _argb_to_css
from drucker_dashboard.gcode.targets import BAMBU_OPEN_FRAME_FAMILIES
from drucker_dashboard.printers.bambu.filament import _decode_chamber_temp, _slot_to_flat_index
from drucker_dashboard.printers.bambu.slots import decode_snow, local_tray_now, special_unit


class PrinterConnectionReportMixin:
    def _apply_print_report(self, p: dict):
        s = self.status
        s["connected"] = True
        s["last_update"] = datetime.now().strftime("%H:%M:%S")

        if "gcode_state" in p:
            s["gcode_state"] = p["gcode_state"]
        if "mc_percent" in p:
            s["progress"] = p["mc_percent"]
        if "subtask_name" in p and p["subtask_name"]:
            s["file_name"] = p["subtask_name"]
        elif "gcode_file" in p and p["gcode_file"]:
            s["file_name"] = p["gcode_file"]
        # Diagnose fuer "Kammertemperatur zeigt immer -degC" bei
        # Druckern, die laut Druckerfamilie eigentlich einen Kammersensor
        # haben (X1-Serie; A1 hat generell keinen, siehe README/Frontend-
        # Ausblendung fuer bambu_family=="a1"). "chamber_temper" ist der
        # bekannte (getippte) Feldname im offiziellen Bambu-MQTT-Protokoll
        # - als defensiver Fallback wird zusaetzlich der (theoretisch
        # denkbare, in manchen Firmware-Staenden kolportierte) Feldname
        # OHNE den Tippfehler akzeptiert, falls "chamber_temper" fehlt.
        # Liefert WEDER das eine NOCH das andere Feld einen Wert, obwohl
        # die konfigurierte Druckerfamilie einen Kammersensor haben sollte,
        # wird das EINMALIG pro Verbindung geloggt (Server-Konsole) - das
        # ist die Grundlage, um mit einer echten Rohnutzlast (kompletter
        # "print"-Report dieses Druckers) den tatsaechlichen Feldnamen zu
        # verifizieren, statt hier ungeprueft weiterzuraten.
        if "chamber_temper" in p:
            s["chamber_temp"] = _decode_chamber_temp(p["chamber_temper"], s)
        elif "chamber_temp" in p:
            s["chamber_temp"] = _decode_chamber_temp(p["chamber_temp"], s)
        else:
            # Nutzer-Vorschlag (noch NICHT extern/per Quelle
            # bestaetigt, siehe docs/historie.md): fuer X1C und H2S soll die
            # Kammertemperatur unter "device.ctc.info.temp" liegen ("ctc"
            # vermutlich "Chamber Temperature Control"). Struktur von
            # "info" (Objekt oder Liste) ist nicht gesichert bekannt -
            # daher rein defensiv, beide Formen versucht, und bei Erfolg
            # EINMALIG geloggt (nicht stillschweigend uebernommen), damit
            # sich der Wert gegen die tatsaechliche Kammertemperatur am
            # Drucker pruefen laesst, bevor er als endgueltig geloest gilt.
            ctc_temp = None
            try:
                info = p.get("device", {}).get("ctc", {}).get("info")
                if isinstance(info, dict):
                    ctc_temp = info.get("temp")
                elif isinstance(info, list):
                    for entry in info:
                        if isinstance(entry, dict) and entry.get("temp") is not None:
                            ctc_temp = entry.get("temp")
                            break
            except (AttributeError, TypeError):
                ctc_temp = None
            if ctc_temp is not None:
                s["chamber_temp"] = _decode_chamber_temp(ctc_temp, s)
                if not getattr(self, "_chamber_ctc_logged", False):
                    self._chamber_ctc_logged = True
                    print(
                        f"[MK6] Kammertemperatur ueber 'device.ctc.info.temp' "
                        f"gefunden: Drucker='{self.cfg.get('name', self.id)}' "
                        f"Wert={ctc_temp!r} - bitte pruefen, ob das mit der "
                        f"tatsaechlichen Kammertemperatur am Drucker uebereinstimmt "
                        f"(noch nicht extern bestaetigtes Feld, siehe docs/historie.md)."
                    )
            elif self.cfg.get("bambu_family", "x1") not in BAMBU_OPEN_FRAME_FAMILIES and not getattr(
                self, "_chamber_missing_logged", False
            ):
                self._chamber_missing_logged = True
                print(
                    f"[MK6] Hinweis: Drucker '{self.cfg.get('name', self.id)}' "
                    f"(Familie: {self.cfg.get('bambu_family', 'x1')}) liefert kein "
                    f"'chamber_temper'/'chamber_temp'/'device.ctc.info.temp'-Feld im "
                    f"MQTT-Report. Rohreport-Schluessel in diesem Update: "
                    f"{sorted(p.keys())}"
                )
        if "nozzle_temper" in p:
            s["nozzle_temp"] = p["nozzle_temper"]
        if "bed_temper" in p:
            s["bed_temp"] = p["bed_temper"]
        # Soll-/Zieltemperatur fuer Duese/Bett - community-
        # dokumentierte Feldnamen "nozzle_target_temper"/"bed_target_temper"
        # im selben "pushing.pushall"-MQTT-Report wie die bereits
        # verwendeten Ist-Werte (siehe Doridian/OpenBambuAPI, mqtt.md).
        # Defensiv nur bei Vorhandensein uebernommen, analog zu den
        # anderen optionalen Feldern hier.
        if "nozzle_target_temper" in p:
            s["nozzle_target_temp"] = p["nozzle_target_temper"]
        if "bed_target_temper" in p:
            s["bed_target_temp"] = p["bed_target_temper"]
        if "mc_remaining_time" in p:
            s["remaining_min"] = p["mc_remaining_time"]
        # Fuer den RTSPS-Kamera-Stream (siehe
        # bambu_rtsp_mjpeg_generator()) - das "ipcam"-Unterobjekt steckt
        # (wie "ams" auch) nicht in jedem einzelnen MQTT-Update, sondern
        # typischerweise nur in vollen "pushall"-Antworten. Deshalb wie
        # bei den uebrigen optionalen Feldern hier NUR bei Vorhandensein
        # uebernehmen (sonst bliebe der zuletzt bekannte Wert erhalten,
        # statt bei jedem Teil-Update faelschlich auf None zu fallen).
        ipcam = p.get("ipcam")
        if isinstance(ipcam, dict) and "rtsp_url" in ipcam:
            s["ipcam_rtsp_url"] = ipcam["rtsp_url"]

        # Beleuchtung - "lights_report" (Liste {node, mode}) im
        # print-Report (Doridian/OpenBambuAPI, mqtt.md); Knoten z. B.
        # "chamber_light"/"work_light". Nur bei Vorhandensein uebernommen.
        lr = p.get("lights_report")
        if isinstance(lr, list):
            nodes, on_any = [], None
            for ent in lr:
                if isinstance(ent, dict) and ent.get("node"):
                    nodes.append(str(ent["node"]))
                    if on_any is None:
                        on_any = False
                    if str(ent.get("mode", "")).lower() == "on":
                        on_any = True
            if nodes:
                s["light_nodes"] = nodes
                s["light_on"] = on_any

        # Luefterdrehzahlen - die Felder cooling_fan_speed (Bauteil),
        # big_fan1_speed (Zusatz/Aux), big_fan2_speed (Kammer) und
        # heatbreak_fan_speed (Hotend) liefern Werte 0-15 (Bambu-Stufen);
        # Umrechnung in Prozent = Stufe / 15 * 100 (Annahme, nicht an
        # jedem Modell verifiziert). Nur vorhandene Felder werden gesetzt.
        fan_map = (
            ("cooling_fan_speed", "part"),
            ("big_fan1_speed", "aux"),
            ("big_fan2_speed", "chamber"),
            ("heatbreak_fan_speed", "heatbreak"),
        )
        # Offene Rahmen (A1/A1 mini/A2L) haben weder Zusatz- noch Kammerluefter -
        # diese Felder werden nicht uebernommen, die Kachel zeigt sie dann gar nicht.
        open_frame = self.cfg.get("bambu_family", "x1") in BAMBU_OPEN_FRAME_FAMILIES
        for key, name in fan_map:
            if open_frame and name in ("aux", "chamber"):
                s.get("fans", {}).pop(name, None)
                continue
            if key in p:
                try:
                    lvl = max(0.0, min(15.0, float(p[key])))
                except (TypeError, ValueError):
                    continue
                fans = s.setdefault("fans", {})
                fans[name] = int(round(lvl / 15.0 * 100))

        ams_root = p.get("ams", {}).get("ams")
        if isinstance(ams_root, list):
            slots = []
            units = []
            for unit in ams_root:
                for tray in unit.get("tray", []):
                    slots.append(
                        {
                            "slot": f"{unit.get('id', '0')}-{tray.get('id', '0')}",
                            "type": tray.get("tray_type") or "-",
                            # Genaue Sorte (z. B. "PLA Matte"), vom AMS
                            # im Feld "tray_sub_brands" gemeldet (OpenBambuAPI);
                            # fehlt es, bleibt der Wert leer.
                            "sub_brand": (tray.get("tray_sub_brands") or "").strip(),
                            # Leeres Fach - das AMS meldet dann weder
                            # Sorte (tray_type/tray_sub_brands leer) noch eine
                            # echte Farbe (tray_color leer bzw. "00000000").
                            "empty": not (
                                (tray.get("tray_type") or "").strip() or (tray.get("tray_sub_brands") or "").strip()
                            ),
                            "color": _argb_to_css(tray.get("tray_color")),
                            "remain": tray.get("remain", -1),
                        }
                    )
                # Luftfeuchtigkeit je AMS-Einheit (nicht je Fach) -
                # community-dokumentiertes Feld "humidity" im Bambu-MQTT-
                # Protokoll (u. a. genutzt von der Home-Assistant-Bambu-
                # Lab-Integration), eine STUFE von 1 (trocken) bis 5
                # (feucht) - KEIN Prozentwert. Defensiv geparst: fehlt das
                # Feld oder ist es nicht als Zahl auswertbar, wird die
                # Einheit einfach ohne Feuchte-Angabe gefuehrt, statt zu
                # raten.
                humidity = None
                try:
                    if unit.get("humidity") is not None:
                        humidity = int(unit["humidity"])
                except (TypeError, ValueError):
                    humidity = None
                # Nutzer meldete, dass ein H2S (AMS 2 Pro) die
                # Luftfeuchte tatsaechlich als 44% anzeigt, das Dashboard
                # aber nur "1" zeigte. Recherche (u. a. greghesp/ha-bambulab
                # Issue #1235 und maziggy/bambuddy Issue #3140) ergab: das
                # aeltere AMS (vier Slots) liefert NUR "humidity" (Stufe
                # 1-5). Das neuere AMS 2 Pro liefert ZUSAETZLICH das Feld
                # "humidity_raw" - den tatsaechlichen Prozentwert (0-100).
                # Beide Felder koennen parallel vorhanden sein. Ebenfalls
                # defensiv geparst, keine Annahme ueber Wertebereich.
                humidity_raw = None
                try:
                    if unit.get("humidity_raw") is not None:
                        humidity_raw = int(unit["humidity_raw"])
                except (TypeError, ValueError):
                    humidity_raw = None
                # Temperatur je AMS-Einheit - community-
                # dokumentiertes Feld "temp" im selben Einheit-Objekt wie
                # "humidity"/"humidity_raw" (Quelle: Doridian/OpenBambuAPI,
                # mqtt.md - Beispielwert "22.7", Grad Celsius als String).
                # Defensiv geparst: fehlt das Feld oder ist es keine Zahl,
                # bleibt die Einheit ohne Temperaturangabe - das Frontend
                # zeigt in diesem Fall KEIN Temperatur-Feld an (kein
                # Platzhalter/Rateanzeige), siehe renderAms().
                temp = None
                try:
                    if unit.get("temp") is not None:
                        temp = float(unit["temp"])
                except (TypeError, ValueError):
                    temp = None
                units.append(
                    {
                        "id": unit.get("id", "0"),
                        "humidity": humidity,
                        "humidity_raw": humidity_raw,
                        "temp": temp,
                    }
                )
            s["ams"] = slots
            s["ams_units"] = units

            # markiert, welches AMS-Fach aktuell tatsaechlich in
            # den Druckkopf geladen ist - community-dokumentiertes Feld
            # "ams.tray_now" (Doridian/OpenBambuAPI, mqtt.md): "254"
            # bedeutet externe Spule/vt_tray, sonst der flache Index
            # (ams_id*4+tray_id) des aktiven Fachs fuer reguläre Einheiten
            # - exakt dieselbe, bereits verifizierte Formel wie
            # _slot_to_flat_index() (siehe dort). Fuer AMS-HT-Faecher
            # (Einheit-ID >= 128) ist die genaue Bedeutung von "tray_now"
            # nicht gesondert dokumentiert; der Vergleich nutzt trotzdem
            # dieselbe _slot_to_flat_index()-Formel, OHNE eine zusaetzliche,
            # unbestaetigte Annahme ueber den Wertebereich zu treffen.
            tray_now_raw = p.get("ams", {}).get("tray_now")
            tray_now = None
            unit_trays = {}
            for sl in slots:
                unit_str, _, tray_str = sl["slot"].partition("-")
                if unit_str.isdigit() and tray_str.isdigit():
                    unit_trays.setdefault(int(unit_str), set()).add(int(tray_str))
            try:
                if tray_now_raw is not None:
                    tray_now = local_tray_now(int(tray_now_raw), unit_trays)
            except (TypeError, ValueError):
                tray_now = None

            # Nutzer meldete, dass der Pfeil fuer das "gerade
            # verwendete Material" bei Mehrfach-Duesen-Druckern (H2D/H2D
            # Pro) bei Multi-Material-Drucken teilweise bei EINEM Material
            # haengen bleibt. Vermutete Ursache (RECHERCHIERT, aber NOCH
            # NICHT an echter Hardware bestaetigt - siehe docs/historie.md):
            # das oben genutzte globale Feld "ams.tray_now" scheint bei
            # Druckern mit MEHREREN Duesen nicht zuverlaessig abzubilden,
            # welche der beiden Duesen GERADE druckt. Die aktiv gepflegte
            # Referenz-Integration greghesp/ha-bambulab (pybambu/models.py)
            # dokumentiert dafuer PRO-DUESE Felder unter
            # "device.extruder":
            #   - "info": Liste je Duese mit "id" (0/1) und "snow" (unteres
            #     Nibble = Fach-Index INNERHALB der jeweiligen AMS-Einheit,
            #     der Rest = Index der AMS-Einheit selbst - eine ANDERE
            #     Bit-Aufteilung als die *4-Formel von "tray_now"!).
            #   - "state": unteres Nibble = Anzahl Duesen, naechstes Nibble
            #     = Index der GERADE AKTIVEN Duese.
            # Dieselben AMS-Konstanten (4 Faecher/Einheit, HT-Einheiten ab
            # Index 128), die dieses Projekt bereits selbst verifiziert
            # hat, tauchen dort ebenfalls auf - ein Hinweis auf dieselbe,
            # korrekte Quelle, aber KEIN Beweis fuer die "snow"/"state"-
            # Bit-Aufteilung selbst. Wird daher bewusst NUR verwendet, wenn
            # MINDESTENS 2 Duesen-Eintraege mit gueltigem "snow"-Feld
            # vorhanden sind (sonst exakt das bisherige, unveraenderte
            # Verhalten ueber "tray_now" - fuer X1/P1/A1 (eine Duese) also
            # KEINE Verhaltensaenderung). Bei Erfolg wird dies EINMALIG
            # geloggt, damit sich die Markierung gegen die tatsaechliche
            # Anzeige am Drucker-Display pruefen laesst, bevor sie als
            # endgueltig geloest gilt.
            active_flat_index = None
            active_nozzle_id = None
            snow_kind = None
            try:
                extruder = p.get("device", {}).get("extruder")
                if isinstance(extruder, dict):
                    info = extruder.get("info")
                    state = extruder.get("state")
                    # Anzahl Duesen merken (fuer den Hinweis
                    # "Duesenversatz-Kalibrierung ueberspringen" im
                    # Druckdialog); nur gesetzt, wenn "info" vorhanden ist.
                    if isinstance(info, list) and info:
                        s["nozzle_count"] = len(info)
                    # "snow" je Duese: Einheit * 256 + Fach (Mitschnitte H2D/H3C/P3C).
                    # Genutzt bei mehreren Duesen und bei Einheiten mit eigenem
                    # Nummernbereich; sonst bleibt es bei "ams.tray_now".
                    use_snow = isinstance(info, list) and (len(info) >= 2 or any(map(special_unit, unit_trays)))
                    if use_snow and state is not None:
                        active_nozzle_id = (int(state) >> 4) & 0xF
                        active_entry = next(
                            (e for e in info if isinstance(e, dict) and e.get("id") == active_nozzle_id),
                            None,
                        )
                        if active_entry is not None and active_entry.get("snow") is not None:
                            snow_kind, active_flat_index = decode_snow(int(active_entry["snow"]))
            except (TypeError, ValueError, KeyError):
                snow_kind, active_flat_index = None, None

            # Nutzer meldete (H2S + AMS 2 Pro), dass der orange Pfeil
            # bei leer gelaufener Rolle waehrend des Drucks auf Fach 0 springt,
            # obwohl dort ein ganz anderes Material (z. B. PA6-GF bei PLA-Druck)
            # liegt. Beim Rollenwechsel meldet der Drucker kurzzeitig Werte,
            # die auf ein unbeteiligtes Fach zeigen. Deshalb wird der Kandidat
            # (aus "tray_now" bzw. "device.extruder") WAEHREND eines Drucks
            # plausibilisiert, siehe _stabilize_active_slot(). Ausserhalb eines
            # Drucks und bei externer Spule bleibt alles wie bisher.
            multi_nozzle_path = snow_kind is not None
            tray_tar_raw = p.get("ams", {}).get("tray_tar")
            tray_tar = None
            try:
                if tray_tar_raw is not None and str(tray_tar_raw).strip() != "":
                    tray_tar = int(tray_tar_raw)
            except (TypeError, ValueError):
                tray_tar = None
            if multi_nozzle_path:
                cand_flat = active_flat_index
            elif tray_now is not None and tray_now not in (254, 255):
                cand_flat = tray_now
            else:
                cand_flat = None
            printing_now = str(s.get("gcode_state") or "").upper() in ("RUNNING", "PAUSE", "PREPARE")
            ext_spool = snow_kind == "external" if multi_nozzle_path else tray_now == 254
            if ext_spool or not printing_now:
                self._active_hold = self._active_material = self._active_prev = None
                final_flat = cand_flat
            else:
                final_flat = self._stabilize_active_slot(slots, cand_flat, None if multi_nozzle_path else tray_tar, p)
            for slot_entry in slots:
                slot_entry["active"] = (
                    final_flat is not None
                    and not slot_entry.get("empty")
                    and _slot_to_flat_index(slot_entry["slot"]) == final_flat
                )
            s["ams_external_spool_active"] = ext_spool
            if multi_nozzle_path and not getattr(self, "_extruder_active_tray_logged", False):
                self._extruder_active_tray_logged = True
                print(
                    f"[MK6] Aktives AMS-Fach wird ueber 'device.extruder' (Duese {active_nozzle_id}) "
                    f"bestimmt. Drucker='{self.cfg.get('name', self.id)}'."
                )

    def _stabilize_active_slot(self, slots, cand_flat, tar_flat, p):
        """Plausibilisiert das aktive AMS-Fach waehrend eines Drucks.

        Regeln (nur bei laufendem Druck):
          - Ein leeres/unbekanntes Fach ist nie aktiv.
          - Meldet der Drucker keinen gueltigen Wert (z. B. 255 beim
            Rollenwechsel), bleibt das zuletzt gueltige Fach markiert; ist
            dieses inzwischen leer, gilt das Ziel-Fach ("ams.tray_tar").
          - Springt der Wert auf ein Fach, das weder das gemeldete Ziel
            ("tray_tar") noch das bisherige Fach ist, gilt das als
            voruebergehender Ausreisser: es bleibt beim bisherigen bzw. beim
            Ziel-Fach.
          - Das Material des zuletzt markierten Fachs wird gemerkt: Ist dieses
            Fach leer oder der Druck pausiert, wird kein Fach mit anderem
            Material markiert (in der Pause auch keines mit anderer Farbe) -
            dann lieber gar kein Zeiger, bis passendes Material gemeldet wird.
        Ohne "tray_tar" (oder bei Mehrduesen-Pfad) greift nur die
        Gueltigkeits-/Halte-Regel. Die tatsaechliche Bedeutung der Felder
        beim Rollenwechsel des H2S ist NICHT an echter Hardware bestaetigt;
        Abweichungen werden deshalb einmalig je Wertekombination geloggt."""
        valid = {}
        for sl in slots:
            if not sl.get("empty"):
                valid[_slot_to_flat_index(sl["slot"])] = True
        held = getattr(self, "_active_hold", None)
        if held is not None and held not in valid:
            held_ok = None
        else:
            held_ok = held
        tar_ok = tar_flat if (tar_flat is not None and tar_flat in valid) else None
        cand_ok = cand_flat if (cand_flat is not None and cand_flat in valid) else None

        result = cand_ok
        reason = None
        if cand_ok is None:
            result = held_ok if held_ok is not None else tar_ok
            reason = "kein gueltiges Fach gemeldet"
        elif tar_ok is not None and cand_ok != tar_ok and held_ok is not None and cand_ok != held_ok:
            result = tar_ok
            reason = "Sprung auf unbeteiligtes Fach"
        elif (
            tar_ok is None
            and held_ok is not None
            and cand_ok != held_ok
            and self._slot_type_by_flat(slots, cand_ok) != self._slot_type_by_flat(slots, held_ok)
        ):
            # Kein Ziel-Fach gemeldet: Wechsel auf ein ANDERES Material wird
            # erst uebernommen, wenn er mind. 8 s unveraendert gemeldet wird
            # (kurze Ausreisser beim Rollenwechsel werden so ausgeblendet).
            now_t = time.monotonic()
            pend = getattr(self, "_active_pending", None)
            if pend is None or pend[0] != cand_ok:
                self._active_pending = (cand_ok, now_t)
                result = held_ok
                reason = "Materialwechsel noch unbestaetigt"
            elif now_t - pend[1] < 8.0:
                result = held_ok
                reason = "Materialwechsel noch unbestaetigt"
        if reason is not None:
            key = (cand_flat, tar_flat, held, result)
            if getattr(self, "_active_diag_key", None) != key:
                self._active_diag_key = key
                amsd = p.get("ams", {}) if isinstance(p.get("ams"), dict) else {}
                print(
                    f"[MK6] Aktives AMS-Fach geglaettet ({reason}): Drucker="
                    f"'{self.cfg.get('name', self.id)}' Kandidat={cand_flat} "
                    f"tray_now={amsd.get('tray_now')!r} tray_pre={amsd.get('tray_pre')!r} "
                    f"tray_tar={amsd.get('tray_tar')!r} bisher={held} -> angezeigt={result}"
                )
        result = self._guard_material(slots, result, valid)
        if result == cand_ok:
            self._active_pending = None
        return result

    def _guard_material(self, slots, result, valid):
        """Verhindert beim Leerlaufen einer Rolle den Sprung auf fremdes Material und merkt sich das Fach."""
        held = getattr(self, "_active_hold", None)
        material = getattr(self, "_active_material", None)
        previous = getattr(self, "_active_prev", None)
        paused = str(self.status.get("gcode_state") or "").upper() == "PAUSE"
        now = time.monotonic()
        # Der Drucker kann kurz VOR Pause und Leer-Meldung umspringen: dann zurueck zum vorigen Fach
        if previous and paused and previous[0] not in valid and now - previous[2] < 120:
            held, material = previous[0], previous[1]
            self._active_hold, self._active_material, self._active_prev = held, material, None
        if result is None:
            return None
        found = self._slot_material(slots, result)
        if material and result != held:
            if (paused or held not in valid) and found[0] != material[0]:
                return None
            if paused and found[1] != material[1]:
                return None
            if found[0] != material[0]:
                self._active_prev = (held, material, now)
        self._active_hold, self._active_material = result, found
        return result

    @staticmethod
    def _slot_material(slots, flat):
        for sl in slots:
            if _slot_to_flat_index(sl["slot"]) == flat:
                return (sl.get("type") or "").strip().upper(), sl.get("color")
        return None, None

    @staticmethod
    def _slot_type_by_flat(slots, flat):
        for sl in slots:
            if _slot_to_flat_index(sl["slot"]) == flat:
                return (sl.get("type") or "").strip().upper()
        return None
