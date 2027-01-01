
function stateClass(state){
  if(!state) return '';
  const s = String(state).toUpperCase();
  if(['RUNNING','PRINTING','WASHING','CURING','BUSY','OPERATIONAL'].includes(s)) return 'running';
  if(['PAUSE','PAUSED'].includes(s)) return 'paused';
  return '';
}

function formatRemaining(totalMinutes){
  if(totalMinutes === undefined || totalMinutes === null) return '';
  const mins = Math.max(0, Math.round(totalMinutes));
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  if(h > 0){
    return `${h} h ${m} min verbleibend`;
  }
  return `${m} min verbleibend`;
}

// Rundet eine Temperaturangabe auf HOECHSTENS 2 Nachkommastellen
// (weniger, falls die Zahl von sich aus glatt ist - "23" statt "23.00").
// Manche Backends (v. a. Bambu-MQTT) liefern Temperaturen mit deutlich
// mehr Nachkommastellen, als fuer die Anzeige sinnvoll ist.
function formatTemp(v){
  if(v === undefined || v === null) return '–';
  const n = Math.round(v * 100) / 100;
  return Number.isFinite(n) ? n : '–';
}

// Kleines Verlaufsdiagramm je Temperaturanzeige -----------------
// Rein client-seitig im Browser-Speicher (kein Backend-Persistieren, kein
// zusaetzlicher API-Endpunkt noetig) - fuellt sich aus den ohnehin schon
// alle 2,5 Sekunden abgerufenen Status-Werten (siehe refresh()). Geht beim
// Neuladen der Seite verloren, das ist fuer eine kleine "Trend"-Anzeige
// bewusst in Ordnung (kein Anspruch auf dauerhafte Temperaturhistorie).
const tempHistory = {}; // printerId -> { [feldname]: number[] }
const TEMP_HISTORY_MAX_POINTS = 40; // ~100 Sekunden bei 2,5s-Poll-Takt

function recordTempHistory(printerId, field, value){
  if(value === undefined || value === null) return;
  const n = Number(value);
  if(!Number.isFinite(n)) return;
  if(!tempHistory[printerId]) tempHistory[printerId] = {};
  const bucket = tempHistory[printerId];
  const arr = bucket[field] || (bucket[field] = []);
  arr.push(n);
  if(arr.length > TEMP_HISTORY_MAX_POINTS) arr.shift();
}

// Baut ein kleines Inline-SVG-Liniendiagramm aus den zuletzt erfassten
// Werten - bewusst ohne externe Chart-Bibliothek (das Dashboard bleibt
// eine einzelne Datei / PyInstaller-onefile-tauglich, siehe Kommentar am
// Dateianfang). Liefert einen leeren String, solange weniger als 2 Punkte
// vorliegen (noch keine sinnvolle Linie moeglich, z. B. direkt nach dem
// Start des Dashboards).
// "cssClass" waehlt die Farbe der Linie aus (siehe CSS -
// "temp-spark" = rot fuer Temperaturen, "humidity-spark" = blau fuer die
// AMS-Luftfeuchtigkeit) - beide nutzen denselben currentColor-Mechanismus,
// nur die jeweilige Klasse setzt eine andere Textfarbe.
function sparklineSvg(values, cssClass){
  if(!values || values.length < 2) return '';
  const w = 54, h = 18, pad = 2;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = (max - min) || 1; // vermeidet Division durch 0 bei konstanter Temperatur
  const step = (w - pad * 2) / (values.length - 1);
  const points = values.map((v, i) => {
    const x = pad + i * step;
    const y = h - pad - ((v - min) / range) * (h - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');
  return `<svg class="${cssClass || 'temp-spark'}" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}">` +
         `<polyline points="${points}" fill="none" stroke="currentColor" stroke-width="1.5" ` +
         `stroke-linejoin="round" stroke-linecap="round"/></svg>`;
}

// Gemeinsamer Baustein fuer alle Temperatur-Chips (Bambu/OctoPrint/
// Creality/Ultimaker) - erfasst den aktuellen Wert in tempHistory UND
// rendert Chip + Sparkline in einem Aufwasch, damit das nicht in jeder
// Karten-Renderfunktion einzeln dupliziert werden muss.
function tempChip(printerId, field, label, value, target){
  recordTempHistory(printerId, field, value);
  const history = (tempHistory[printerId] && tempHistory[printerId][field]) || [];
  // Label wird ueber den Feldnamen uebersetzt (I18N), statt den
  // vom Aufrufer uebergebenen deutschen Text direkt zu verwenden - der
  // dritte Parameter bleibt aus Kompatibilitaetsgruenden erhalten
  // (Fallback, falls field unbekannt ist), wird aber im Normalfall nicht
  // mehr benutzt.
  const key = {nozzle: 'temp_nozzle', bed: 'temp_bed', chamber: 'temp_chamber'}[field];
  const text = key ? t(key) : label;
  // Optionaler fuenfter Parameter "target" - ist er vorhanden
  // (nicht undefined/null), wird zusaetzlich zum Ist-Wert die Soll-
  // Temperatur mit "/" getrennt angezeigt ("210 / 220°C"). Fehlt er
  // (Drucker/Verbindungstyp liefert keine Soll-Temperatur), bleibt die
  // Anzeige unveraendert nur beim Ist-Wert - kein Platzhalter.
  const hasTarget = (target !== undefined && target !== null);
  const valueText = hasTarget ? `${formatTemp(value)} / ${formatTemp(target)}` : formatTemp(value);
  // Label in eigenem Span ("chip-label"), damit es bei engem
  // Platz (siehe .ams-temp-row-CSS) per Ellipsis gekuerzt werden kann,
  // ohne den eigentlichen Messwert anzutasten.
  return `<div class="temp-chip"><span class="chip-label">${escapeHtmlP(text)}</span> <b>${valueText}&deg;C</b>${sparklineSvg(history)}</div>`;
}

// Kleines Vorschaubild des aktuellen/zuletzt gestarteten
// Druckauftrags neben dem Fortschrittsbalken - Quelle ist der neueste
// Verlaufseintrag dieses Druckers (current_thumb_job_id/
// current_thumb_has_image, siehe DashboardApp.all_status()), also
// dieselbe Vorschau wie im Verlaufs-Fenster. Bleibt leer, wenn (noch)
// kein ueber das Dashboard gesendeter Auftrag im Verlauf existiert -
// betrifft z. B. OctoPrint/Creality/Formlabs (kein Versand ueber das
// Dashboard moeglich) oder einen frisch angelegten Drucker.
function progressThumb(p){
  if(!p.current_thumb_has_image || !p.current_thumb_job_id) return '';
  return `<img class="progress-thumb" src="/api/printers/${p.id}/history/${p.current_thumb_job_id}/thumbnail" ` +
         `alt="" title="${t('title_progress_thumb')}">`;
}

// Woertliche Einordnung der Bambu-Feuchte-Stufe (1 = trocken/gut
// bis 5 = feucht/schlecht - dieselbe Skala wie zuvor nur im Tooltip
// genannt). NUTZER-FEEDBACK der Rohwert allein ("4") war ohne
// Hover auf den Massstab nicht als "eher schlecht" erkennbar - deshalb
// jetzt ZUSAETZLICH als sichtbares Wort neben der Zahl, nicht nur im
// Tooltip. "severity" steuert zusaetzlich die Ampelfarbe der Punkte
// (siehe humidityScale()).
const HUMIDITY_LEVELS = {
  1: { label: 'trocken',      severity: 'good' },
  2: { label: 'leicht feucht', severity: 'good' },
  3: { label: 'mittel',       severity: 'mid'  },
  4: { label: 'feucht',       severity: 'bad'  },
  5: { label: 'sehr feucht',  severity: 'bad'  },
};

// v2.2.2 (erweitert in v2.2.3 um Ampelfarbe + Wort-Label): kleiner 1-5-
// Massstab neben dem Feuchte-Rohwert, damit die Zahl allein eingeordnet
// werden kann. Fuenf Punkte, gefuellt bis einschliesslich der aktuellen
// Stufe UND in Ampelfarbe (gruen=trocken/gut, gelb=mittel, rot=feucht/
// schlecht) statt einheitlich blau - damit "gut oder schlecht" auch ohne
// Hover sofort erkennbar ist. Ein Tooltip nennt die Skala zusaetzlich in
// Worten.
function humidityScale(value){
  if(value === undefined || value === null) return '';
  const level = HUMIDITY_LEVELS[value];
  const severity = level ? level.severity : '';
  const dots = [1, 2, 3, 4, 5].map(i =>
    `<span class="humidity-dot${i <= value ? ' filled ' + severity : ''}"></span>`
  ).join('');
  return `<span class="humidity-scale" title="Feuchte-Stufe: 1 = trocken/gut, 5 = feucht/schlecht">${dots}</span>`;
}

// Sichtbares Wort-Label ("trocken"/"feucht"/...) direkt neben dem
// Zahlenwert, in derselben Ampelfarbe wie der Massstab - siehe
// HUMIDITY_LEVELS oben fuer den Hintergrund dieser Ergaenzung.
function humidityLabel(value){
  const level = HUMIDITY_LEVELS[value];
  if(!level) return '';
  return `<span class="humidity-label ${level.severity}">${escapeHtmlP(level.label)}</span>`;
}

// Chip fuer die AMS-Luftfeuchtigkeit - nutzt bewusst dieselbe
// tempHistory-Infrastruktur wie tempChip() (generischer Werteverlauf,
// nicht spezifisch fuer Temperaturen), da eine Sparkline hier identisch
// funktioniert. Der Rohwert ist eine Bambu-eigene Stufe von 1 (trocken)
// bis 5 (feucht), KEIN Prozentwert - daher ohne Einheit angezeigt, dafuer
// seit v2.2.2 mit humidityScale() als Einordnungshilfe direkt daneben.
// Sparkline-Linie in Blau (eigene CSS-Klasse "humidity-spark"),
// auf ausdruecklichen Nutzerwunsch von der roten Temperatur-Sparkline
// unterschieden.
// Nutzer meldete bei einem H2S (AMS 2 Pro), dass der Drucker
// selbst 44% Luftfeuchte anzeigt, das Dashboard aber nur die Stufe "1"
// zeigte - fuer sich genommen nicht falsch, aber ohne die 1-5-Skala im
// Kopf nicht einzuordnen. Recherche ergab: das AMS 2 Pro liefert
// zusaetzlich zur Stufe ("humidity") den tatsaechlichen Prozentwert im
// Feld "humidity_raw" (aeltere AMS-Einheiten liefern dieses Feld gar
// nicht). Ist rawPercent vorhanden, wird JETZT der selbsterklaerende
// Prozentwert als Hauptanzeige verwendet (und auch im Verlaufsdiagramm
// aufgezeichnet) - Wort-Label und Ampel-Punkte bleiben dabei an der
// vom Drucker gelieferten Stufe ("value") ausgerichtet, da nur diese
// die vom Hersteller vorgesehene gut/mittel/schlecht-Einordnung traegt.
// Nutzer bemerkte eine widerspruechliche Anzeige zwischen zwei
// Druckern - u. a. einen H2-Wert von 41% als "trocken", aber einen
// X1-Wert von 24% als "feucht" (obwohl 24% RH fuer sich genommen eher
// trockener wirkt als 41%). Ursache: Wort-Label und Ampel-Punkte wurden
// bisher IMMER aus der 1-5-Stufe ("value") abgeleitet, auch wenn
// zusaetzlich ein Prozentwert ("rawPercent") vorlag - beide Felder sind
// aber laut Recherche (maziggy/bambuddy Issue #3140) NICHT notwendig
// gleich skaliert: es gibt einen dokumentierten Bug/Eigenheit, wonach die
// 1-5-Rohstufe je nach AMS-Generation in ANDERER Reihenfolge gemeldet
// wird (mal 1=trocken...5=feucht, mal umgekehrt) - welche Richtung ein
// konkretes Geraet tatsaechlich meldet, ist nicht zuverlaessig bekannt
// Und wird hier bewusst NICHT geraten (siehe docs/historie.md fuer die volle
// Herleitung). Ist ein Prozentwert vorhanden, ist er die praezisere,
// selbsterklaerende Angabe (kein Rate-Massstab noetig) - Wort-Label und
// Punkte werden deshalb JETZT NUR NOCH angezeigt, wenn KEIN Prozentwert
// vorliegt (aeltere AMS-Einheiten ohne humidity_raw). Damit widersprechen
// sich Anzeige und Einordnung nicht mehr.
function humidityChip(printerId, field, label, value, rawPercent){
  const hasRaw = (rawPercent !== undefined && rawPercent !== null);
  const recordedValue = hasRaw ? rawPercent : value;
  recordTempHistory(printerId, field, recordedValue);
  const history = (tempHistory[printerId] && tempHistory[printerId][field]) || [];
  const display = hasRaw ? `${rawPercent}%` : ((value === undefined || value === null) ? '–' : value);
  const levelKnown = !hasRaw && (value !== undefined && value !== null && HUMIDITY_LEVELS[value]);
  // Label in eigenem Span ("chip-label"), damit es bei engem
  // Platz (siehe .ams-temp-row-CSS) per Ellipsis gekuerzt werden kann,
  // ohne den eigentlichen Messwert anzutasten.
  return `<div class="temp-chip"><span class="chip-label">${label}</span> <b>${display}</b>${levelKnown ? humidityLabel(value) : ''}${levelKnown ? humidityScale(value) : ''}` +
         `${sparklineSvg(history, 'humidity-spark')}</div>`;
}

// Chip fuer einen MQTT-Extra-Sensor mit "display": "temperature"
// oder "humidity" (siehe Backend-Feld in _validate_extra_fields()) -
// nutzt bewusst dieselbe tempHistory/sparklineSvg-Infrastruktur wie
// tempChip()/humidityChip() oben, damit ein eigener MQTT-Temperatur-
// oder Feuchtesensor GENAUSO aussieht und sich GENAUSO verhaelt wie die
// vom Drucker selbst gelieferten Werte (Nutzerwunsch: "genau wie die vom
// Drucker uebermittelten Sensordaten"). Der Feld-Schluessel fuer
// tempHistory ist "extra_<id>" - eigener Namensraum, kollidiert also
// nicht mit den festen Feldern "nozzle"/"bed"/"chamber"/"ams_humidity_*".
// Der Rohwert kommt als Text vom zweiten MQTT-Broker (ExtrasMqttManager)
// und wird nur dann als Zahl behandelt/aufgezeichnet, wenn er sich auch
// tatsaechlich in eine Zahl umwandeln laesst (z. B. "23.4") - ein
// nicht-numerischer Sensorwert wird stattdessen unveraendert als Text
// angezeigt, OHNE Sparkline (die braeuchte zwingend Zahlen).
function extraChip(printerId, extra){
  const field = 'extra_' + extra.id;
  const raw = extra.value;
  const num = (raw === undefined || raw === null || raw === '') ? NaN : Number(raw);
  const isNumeric = Number.isFinite(num);
  if(isNumeric) recordTempHistory(printerId, field, num);
  const history = (tempHistory[printerId] && tempHistory[printerId][field]) || [];
  const shown = isNumeric ? formatTemp(num) : ((raw === undefined || raw === null || raw === '') ? '–' : raw);
  const unitSuffix = extra.unit ? extra.unit : '';
  const sparkClass = (extra.display === 'humidity') ? 'humidity-spark' : 'temp-spark';
  return `<div class="temp-chip">${escapeHtmlP(extra.label)} <b>${shown}${unitSuffix}</b>${isNumeric ? sparklineSvg(history, sparkClass) : ''}</div>`;
}

// Liefert die Chips ALLER Sensor-Extras eines Druckers, deren "display"
// auf "temperature" oder "humidity" gesetzt ist - zum Einfuegen direkt in
// die bestehende "Temperaturen"-Zeile jeder Karte (renderBambuCard etc.),
// bzw. bei Formlabs (kein eigener Temperaturen-Bereich) fuer eine
// eigens dafuer eingeblendete Zeile. renderExtras() unten blendet
// dieselben Eintraege bewusst aus dem generischen "Sensoren & Schalter"-
// Bereich aus, damit nichts doppelt erscheint.
function extraTempChips(printerId, extras){
  if(!extras || extras.length === 0) return '';
  return extras
    .filter(e => e.kind === 'sensor' && (e.display === 'temperature' || e.display === 'humidity'))
    .map(e => extraChip(printerId, e))
    .join('');
}

// AMS-Einheit-ID aus dem "slot"-Bezeichner "<ams_unit>-<tray>"
// extrahieren (siehe DashboardApp._apply_print_report() im Python-Teil,
// derselbe Bezeichner, der bereits fuer "flat_index"/"ams_mapping"
// gebraucht wird - hier rein zur Anzeige, keine neue Datenquelle).
function amsUnitIdFromSlot(slot){
  if(!slot) return null;
  const parts = String(slot).split('-');
  return parts[0];
}

// Lesbare Beschriftung einer AMS-Einheit fuer die Anzeige. Eine AMS HT
// (Einheit-ID >= 128, siehe _is_ams_ht_slot() im Python-Teil) hat genau
// 1 Fach und wird als "AMS HT" beschriftet statt mit ihrer technischen,
// hochgezaehlten ID - mehrere AMS-HT-Einheiten in derselben Kette sind
// laut Python-Kommentar NICHT verifiziert, werden hier aber (falls
// doch vorhanden) ueber die mitgefuehrte ID unterscheidbar gehalten,
// statt sie faelschlich zusammenzufassen.
// Einheiten mit eigenem Namen (siehe printers/bambu/slots.py)
function amsSpecialName(id){
  if(id === 16) return 'AMS lite';
  if(id === 32) return 'AMS 3H';
  return (id >= 33 && id <= 39) ? 'AMS 3P' : null;
}

function amsUnitLabel(rawId){
  const id = parseInt(rawId, 10);
  if(!Number.isFinite(id)) return `AMS ${rawId}`;
  if(id >= 128) return id === 128 ? 'AMS HT' : `AMS HT (${id})`;
  const special = amsSpecialName(id);
  if(special) return special;
  return `AMS ${id}`;
}

// Faecher nach AMS-Einheit gruppiert, damit bei mehreren an
// einen Drucker angeschlossenen AMS-Einheiten erkennbar ist, welche
// Materialrollen zusammen in derselben physischen Einheit stecken (auf
// ausdruecklichen Nutzerwunsch). Die Reihenfolge der Faecher bleibt
// dabei unveraendert (wie vom Drucker gemeldet) - es wird nur
// GRUPPIERT, nicht umsortiert. Ein Beschriftungs-Kopf je Einheit
// erscheint nur, wenn tatsaechlich MEHR als eine Einheit erkannt wurde
// - bei nur einer AMS-Einheit (der mit Abstand haeufigste Fall) sieht
// die Karte dadurch weiterhin genauso aus wie vor diesem Feature.
function groupAmsBySlotUnit(ams){
  const groups = [];
  const indexByUnit = {};
  (ams || []).forEach(t => {
    const unitId = amsUnitIdFromSlot(t.slot);
    if(!(unitId in indexByUnit)){
      indexByUnit[unitId] = groups.length;
      groups.push({ unitId, trays: [] });
    }
    groups[indexByUnit[unitId]].trays.push(t);
  });
  return groups;
}

function renderAms(printerId, ams, amsUnits, bambuFamily, externalSpoolActive){
  if(!ams || ams.length === 0){
    return '<div class="empty-ams">Kein AMS erkannt / keine Fach-Daten.</div>';
  }
  // Ist laut Drucker gerade eine externe Spule geladen (Feld
  // "ams.tray_now" == 254, siehe _apply_print_report()), ist KEIN
  // AMS-Fach aktiv - ohne diesen Hinweis wuerde man sich fragen, warum
  // kein Fach markiert ist, obwohl gerade gedruckt wird.
  const externalSpoolHtml = externalSpoolActive
    ? `<div class="ams-external-spool-hint">&#9654; Extern/manuell am Display geladen (kein AMS-Fach aktiv)</div>`
    : '';
  // Bei der A1-Familie wird das "AMS Lite" verbaut, das (anders
  // als das vollwertige AMS der X1-Serie) KEINEN Feuchtesensor besitzt.
  // Auf ausdruecklichen Nutzerwunsch wird die Feuchteanzeige deshalb bei
  // bambuFamily === 'a1' GRUNDSAETZLICH unterdrueckt - unabhaengig davon,
  // ob/was das AMS Lite an "humidity"-Rohwert meldet (manche Firmware-
  // Staende liefern dort einen bedeutungslosen Platzhalterwert statt gar
  // kein Feld, siehe _apply_print_report() - der reine "Feld vorhanden?"-
  // Filter unten reicht bei der A1-Familie also nicht aus). Analog zur
  // Bereits bestehenden Kammertemperatur-Ausblendung fuer A1.
  const isA1 = bambuFamily === 'a1' || bambuFamily === 'a2';
  const humidityByUnit = {};
  (amsUnits || []).forEach(u => { humidityByUnit[u.id] = u; });

  const groups = groupAmsBySlotUnit(ams);
  // Andere Hersteller nennen ihre Einheit selbst (ACE, CFS, QIDI Box ...)
  const showUnitLabels = groups.length > 1 || (amsUnits || []).some(u => u.label);
  const unitName = id => {
    const label = (humidityByUnit[id] || {}).label;
    if(!label) return amsUnitLabel(id);
    return groups.length > 1 ? `${label} ${parseInt(id, 10) || 0}` : label;
  };

  return groups.map(g => {
    const slotsHtml = g.trays.map(t => {
      const remain = (t.remain === undefined || t.remain === null || t.remain < 0) ? '–' : t.remain + '%';
      const width = (t.remain && t.remain > 0) ? t.remain : 0;
      // Markiert das Fach, dessen Material laut Drucker (Feld
      // "ams.tray_now", siehe _apply_print_report()) GERADE tatsaechlich
      // in den Druckkopf geladen ist - mit hervorgehobenem Rahmen und
      // einem kleinen Badge, damit es auch ohne Hover auffaellt.
      const activeClass = t.active ? ' ams-slot-active' : '';
      const activeBadge = t.active
        ? `<div class="ams-active-badge" title="Aktuell in den Druckkopf geladen">&#9654;</div>`
        : '';
      return `<div class="ams-slot${activeClass}">
        <div class="ams-swatch" style="background:${t.color}"></div>
        ${activeBadge}
        <div class="ams-meta" title="${escapeHtmlP(t.type)}">${escapeHtmlP(t.type)}</div>
        <div class="ams-track"><div class="ams-fill" style="width:${width}%; background:${t.color}"></div></div>
        <div class="ams-remain">${remain}</div>
      </div>`;
    }).join('');

    // Luftfeuchtigkeit je AMS-Einheit, mit
    // Verlaufsdiagramm - nur anzeigen, wenn fuer GENAU DIESE Einheit
    // tatsaechlich ein Wert vorliegt (manche AMS-Firmwarestaende liefern
    // das Feld gar nicht, siehe _apply_print_report()).
    const u = humidityByUnit[g.unitId];
    const hasHumidity = !isA1 && u && (
      (u.humidity !== undefined && u.humidity !== null) ||
      (u.humidity_raw !== undefined && u.humidity_raw !== null)
    );
    const humidityChipHtml = hasHumidity
      ? humidityChip(printerId, `ams_humidity_${g.unitId}`, `Feuchte ${unitName(g.unitId)}`, u.humidity, u.humidity_raw)
      : '';

    // Temperatur je AMS-Einheit - NUR anzeigen, wenn der
    // Drucker fuer GENAU DIESE Einheit tatsaechlich einen Wert
    // uebertraegt (Feld "temp", siehe _apply_print_report()); fehlt es,
    // wird bewusst KEIN Feld/Platzhalter dargestellt (Nutzerwunsch).
    const hasTemp = u && (u.temp !== undefined && u.temp !== null);
    const tempChipHtml = hasTemp
      ? tempChip(printerId, `ams_temp_${g.unitId}`, `Temp. ${unitName(g.unitId)}`, u.temp)
      : '';

    // Temperatur- und Feuchte-Chip werden jetzt in EINER
    // gemeinsamen ".temps"-Zeile ausgegeben (Temp. zuerst, dann
    // Feuchte), statt wie bisher in zwei getrennten
    // ".temps"-Divs untereinander - auf Nutzerwunsch sollen sich beide
    // Angaben nebeneinander (hintereinander) anordnen, nicht
    // uebereinander. ".temps" ist bereits ein Flex-Container (siehe
    // CSS), daher reicht es, beide Chips in denselben Container zu
    // packen; reicht der Platz nicht, umbricht die Zeile ganz normal
    // (flex-wrap, wie bei den anderen Temperatur-Zeilen im Dashboard).
    const tempHumidityHtml = (hasTemp || hasHumidity)
      ? `<div class="temps ams-temp-row">${tempChipHtml}${humidityChipHtml}</div>`
      : '';

    const labelHtml = showUnitLabels ? `<div class="ams-unit-label">${unitName(g.unitId)}</div>` : '';
    return `<div class="ams-unit-group">${labelHtml}${slotsHtml}${tempHumidityHtml}</div>`;
  }).join('') + externalSpoolHtml;
}

// Luefter-Symbol (3 Fluegel + Nabe), dreht sich animiert; je hoeher der
// Prozentwert, desto kuerzer die Umlaufzeit (100 % = 0,3 s, 1 % = ca. 2,5 s);
// bei 0 % steht das Symbol still. prefers-reduced-motion stoppt die Animation.
function fanIconSvg(pct){
  const v = Math.max(0, Math.min(100, Number(pct) || 0));
  const dur = v > 0 ? (2.5 - (v / 100) * 2.2).toFixed(2) : 0;
  const blade = 'M12 11C9.6 9.7 9.2 5.4 11 3.4C12.9 1.8 15.6 3.4 15 6.6C14.7 8.5 13.6 10.2 12 11Z';
  return '<svg class="fan-ico' + (v > 0 ? ' spin' : '') + '" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"' + (v > 0 ? ' style="animation-duration:' + dur + 's"' : '') + '>'
    + '<g fill="currentColor"><path d="' + blade + '"/><path d="' + blade + '" transform="rotate(120 12 12)"/><path d="' + blade + '" transform="rotate(240 12 12)"/></g>'
    + '<circle cx="12" cy="12" r="1.9" fill="var(--panel, #12161b)" stroke="currentColor" stroke-width="1"/></svg>';
}
// Netzschalter: erscheint nur, wenn fuer den Drucker einer konfiguriert ist (status.power).
function renderPower(printerId){
  const p = (lastPrinterList || []).find(x => x.id === printerId);
  if(!p || !p.power) return '';
  const state = p.power.state;
  return `<div class="power-row">
    <span class="power-label">&#9211; ${t('power_label')}</span>
    <button class="btn-mini power-on ${state === 'on' ? 'state-on' : ''}" onclick="powerCommand('${printerId}','on')">${t('btn_on')}</button>
    <button class="btn-mini off power-off ${state === 'off' ? 'state-on' : ''}" onclick="powerCommand('${printerId}','off')">${t('btn_off')}</button>
  </div>`;
}
async function powerCommand(printerId, action, confirmed){
  const p = (lastPrinterList || []).find(x => x.id === printerId) || {};
  if(action === 'off' && !confirmed && !confirm(t('power_confirm_off', {name: p.name || ''}))) return;
  try{
    const res = await fetch('/api/printers/' + encodeURIComponent(printerId) + '/power', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({action: action, confirm: !!confirmed})
    });
    const data = await res.json().catch(() => ({}));
    if(res.status === 409 && data.code === 'printing'){
      if(confirm(t('power_confirm_printing', {name: p.name || ''}))) await powerCommand(printerId, action, true);
      return;
    }
    if(!res.ok){ showToast(data.error || 'Fehler', 'err'); return; }
    showToast(t(action === 'on' ? 'power_sent_on' : 'power_sent_off'), 'ok');
    refresh();
  } catch(e){ showToast(String(e), 'err'); }
}

function renderExtras(printerId, extras){
  // Beleuchtungs-Schalter (Bambu) steht in derselben Zeile wie die
  // MQTT-Schalter; Zustand aus "lights_report" (light_on), sonst unbekannt.
  const plRef = (lastPrinterList || []).find(x => x.id === printerId);
  const lightHtml = (plRef && plRef.light_supported)
    ? `<div class="extra-switch light-switch">
        <span><span class="emo">&#128161;</span> ${t('light_label')}</span>
        <button class="btn-mini ${plRef.light_on === true ? 'state-on' : ''}" onclick="lightCommand('${printerId}',true)">${t('btn_on')}</button>
        <button class="btn-mini off ${plRef.light_on === false ? 'state-on' : ''}" onclick="lightCommand('${printerId}',false)">${t('btn_off')}</button>
      </div>`
    : '';
  // Luefter (Prozent) im selben Bereich wie der Licht-Schalter
  const fanNames = [['part','fan_part'],['aux','fan_aux'],['chamber','fan_chamber'],['heatbreak','fan_heatbreak']];
  const fanVals = (plRef && plRef.fans) ? fanNames.filter(f => plRef.fans[f[0]] !== undefined && plRef.fans[f[0]] !== null) : [];
  const fanHtml = fanVals.length
    ? `<div class="extra-switch fan-box" title="${t('fan_title')}">
        ${fanVals.map(f => `<span class="fan-item">${fanIconSvg(plRef.fans[f[0]])}<span class="fan-l">${t(f[1])}</span> <b>${plRef.fans[f[0]]}%</b></span>`).join('')}
      </div>`
    : '';
  if((!extras || extras.length === 0) && !lightHtml && !fanHtml) return '';
  if(!extras) extras = [];
  // Sensoren mit "display": "temperature"/"humidity" erscheinen
  // stattdessen direkt in der Temperaturen-Zeile (siehe extraTempChips())
  // - hier ausblenden, damit sie nicht zusaetzlich ein zweites Mal im
  // generischen "Sensoren & Schalter"-Bereich auftauchen. Schalter sind
  // von dieser Unterscheidung nicht betroffen (kein "display"-Feld,
  // bleiben immer hier).
  const visible = extras.filter(e => !(e.kind === 'sensor' && (e.display === 'temperature' || e.display === 'humidity')));
  if(visible.length === 0 && !lightHtml && !fanHtml) return '';
  return `<div class="extras-section">
    <div class="field-label">Sensoren &amp; Schalter</div>
    <div class="extras-row">
      ${lightHtml}
      ${fanHtml}
      ${visible.map(e => {
        if(e.kind === 'switch'){
          return `<div class="extra-switch">
            <span>${escapeHtmlP(e.label)}</span>
            <button class="btn-mini" onclick="extraCommand('${printerId}','${e.id}','on')">${t('btn_on')}</button>
            <button class="btn-mini off" onclick="extraCommand('${printerId}','${e.id}','off')">${t('btn_off')}</button>
          </div>`;
        }
        // Zeigt jetzt IMMER ein Verlaufsdiagramm (Sparkline), nicht
        // nur bei "display": "temperature"/"humidity" (siehe extraChip()
        // oben, dieselbe tempHistory-Infrastruktur, eigener Feld-
        // Namensraum "extra_<id>") - nur bei tatsaechlich numerischem Wert
        // (ein Text-Sensorwert wird weiterhin ohne Diagramm angezeigt).
        const raw = e.value;
        const num = (raw === undefined || raw === null || raw === '') ? NaN : Number(raw);
        const isNumeric = Number.isFinite(num);
        if(isNumeric) recordTempHistory(printerId, 'extra_' + e.id, num);
        const history = (tempHistory[printerId] && tempHistory[printerId]['extra_' + e.id]) || [];
        const val = isNumeric ? formatTemp(num) : ((raw === undefined || raw === null || raw === '') ? '–' : raw);
        return `<div class="extra-sensor"><span>${escapeHtmlP(e.label)}</span><b>${val}${e.unit ? ' ' + e.unit : ''}</b>${isNumeric ? sparklineSvg(history) : ''}</div>`;
      }).join('')}
    </div>
  </div>`;
}

// Letzte Druckerliste aus refresh() - wird ohne erneuten
// Netzwerk-Request fuer den Zuweisen-Dialog (openAssignModal()) genutzt,
// damit dort eine aktuelle Auswahl an Ziel-Druckern zur Verfuegung steht.
let lastPrinterList = [];

// Zuletzt vom Server geladene Raumliste - analog zu lastPrinterList
// fuer Stellen, die ohne erneuten Request darauf zugreifen (z. B. das
// Zuweisen-Dropdown in refreshPrinterManageList()).
let lastGroupList = [];
// Wie lastGroupList, fuer renameGroup()/editRtspCamera() - dort
// wird NICHT der Name/die URL als eingebetteter JS-String-Literal-Wert
// ins onclick-Attribut geschrieben (koennte bei Anfuehrungszeichen im
// Namen das HTML-Attribut vorzeitig beenden), sondern nur die ID - der
// aktuelle Name/die URL wird beim Aufruf aus dieser Liste nachgeschlagen.
let lastCamsList = [];

// Wie lastCamsList, fuer eigenstaendige (nicht an einen Drucker
// gebundene) MQTT-Sensoren/Schalter - siehe cardForStandaloneExtra() und
// die Verwaltung im "MQTT-Geraete"-Abschnitt des Einstellungen-Modus
// (renderMqttExtrasList()).
let lastStandaloneExtrasList = [];

function cardForPrinter(p){
  if(p.type === 'octoprint') return renderOctoPrintCard(p);
  if(FL_TYPES.includes(p.type)) return renderFormlabsCard(p);
  if(CREALITY_TYPES.includes(p.type)) return renderCrealityCard(p);
  if(p.type === 'ultimaker') return renderUltimakerCard(p);
  if(LAN_TYPES.includes(p.type)) return renderCrealityCard(p);
  if(PRUSA_TYPES.includes(p.type)) return renderPrusaCard(p);
  return renderBambuCard(p);
}

// Kachel fuer eine externe RTSP-Kamera - erscheint (seit v2.4.0,
// anstelle des vorherigen gemeinsamen "Kameras"-Knopfs/-Modals) direkt als
// eigenes Grid-Element neben den Drucker-Karten, im jeweils zugewiesenen
// Raum. Zeigt bewusst nur Name + Kamera-Symbol (keine Druckfunktionen).
function cardForCamera(c){
  return `
    <div class="camera-card">
      <div>
        <span class="name">${escapeHtmlP(c.name)}</span>
        <span class="type-badge">${t('camera_type_badge')}</span>
      </div>
      <div class="cam-icon" title="${t('tooltip_show_camera')}" onclick="openExternalCam('${c.id}')">${CAM_ICON}</div>
    </div>`;
}

// Kachel fuer einen eigenstaendigen (nicht an einen Drucker
// gebundenen) MQTT-Sensor/Schalter - erscheint, analog zur Kamera-Kachel,
// direkt als eigenes Grid-Element im jeweils zugewiesenen Raum. Ein
// Schalter zeigt dieselben Ein/Aus-Knoepfe wie im druckergebundenen Fall
// (siehe renderExtras()), nur ueber standaloneExtraCommand() statt
// extraCommand() (anderer, druckerunabhaengiger Endpunkt).
function cardForStandaloneExtra(e){
  if(e.kind === 'switch'){
    return `
      <div class="camera-card">
        <div>
          <span class="name">${escapeHtmlP(e.label)}</span>
          <span class="type-badge">${t('switch_type_badge')}</span>
        </div>
        <div>
          <button class="btn-mini" onclick="standaloneExtraCommand('${e.id}','on')">${t('btn_on')}</button>
          <button class="btn-mini off" onclick="standaloneExtraCommand('${e.id}','off')">${t('btn_off')}</button>
        </div>
      </div>`;
  }
  // Verlaufsdiagramm (Sparkline) auch fuer eigenstaendige Sensoren
  // - dieselbe tempHistory-Infrastruktur wie bei druckergebundenen Extras
  // (renderExtras()), nur unter einem eigenen, druckerunabhaengigen
  // "Pseudo-Drucker"-Schluessel "__standalone__" einsortiert, damit sich
  // eigenstaendige und druckergebundene Sensor-IDs nicht ueberschneiden
  // koennen.
  const raw = e.value;
  const num = (raw === undefined || raw === null || raw === '') ? NaN : Number(raw);
  const isNumeric = Number.isFinite(num);
  if(isNumeric) recordTempHistory('__standalone__', 'extra_' + e.id, num);
  const history = (tempHistory['__standalone__'] && tempHistory['__standalone__']['extra_' + e.id]) || [];
  const val = isNumeric ? formatTemp(num) : ((raw === undefined || raw === null || raw === '') ? '–' : raw);
  // Sparkline-Farbe wie bei druckergebundenen Extras (siehe
  // extraChip() oben) nach "display" waehlen, statt immer die Default-
  // Farbe (temp-spark/rot) zu nehmen - ein eigenstaendiger Sensor mit
  // "display": "humidity" soll genauso blau sein wie derselbe Sensor,
  // waere er einem Drucker zugeordnet.
  const sparkClass = (e.display === 'humidity') ? 'humidity-spark' : 'temp-spark';
  return `
    <div class="camera-card">
      <div>
        <span class="name">${escapeHtmlP(e.label)}</span>
        <span class="type-badge">${t('sensor_type_badge')}</span>
      </div>
      <div><b>${val}${e.unit ? ' ' + e.unit : ''}</b>${isNumeric ? sparklineSvg(history, sparkClass) : ''}</div>
    </div>`;
}

// Kacheln nur dort aktualisieren, wo sich etwas geaendert hat. Frueher wurde die Liste alle
// 2,5 s komplett neu gesetzt; Safari (iPad) hat keine Scroll-Verankerung und sprang dabei nach oben.
function morphInto(box, html){
  const tpl = document.createElement('template'); tpl.innerHTML = html;
  morphChildren(box, tpl.content);
}
function morphChildren(cur, next){
  const want = Array.from(next.childNodes);
  want.forEach((n, i) => {
    const o = cur.childNodes[i];
    if(!o) cur.appendChild(n);
    else if(o.nodeName !== n.nodeName) cur.replaceChild(n, o);
    else morphNode(o, n);
  });
  while(cur.childNodes.length > want.length) cur.removeChild(cur.lastChild);
}
function morphNode(o, n){
  if(o.nodeType !== 1){ if(o.nodeValue !== n.nodeValue) o.nodeValue = n.nodeValue; return; }
  if(o.isEqualNode(n)) return;
  Array.from(o.attributes).forEach(a => { if(!n.hasAttribute(a.name)) o.removeAttribute(a.name); });
  Array.from(n.attributes).forEach(a => { if(o.getAttribute(a.name) !== a.value) o.setAttribute(a.name, a.value); });
  morphChildren(o, n);
  if(document.activeElement === o) return;   // laufende Eingabe nicht ueberschreiben
  if(o.nodeName === 'INPUT' && o.type !== 'file'){ o.value = n.value; o.checked = n.checked; }
  if(o.nodeName === 'SELECT') Array.from(o.options).forEach(p => { p.selected = p.defaultSelected; });
}

async function refresh(){
  const [printers, groups, cams, standaloneExtras] = await Promise.all([
    fetch('/api/status').then(r => r.json()),
    fetch('/api/groups').then(r => r.json()).catch(() => lastGroupList),
    fetch('/api/rtsp-cameras').then(r => r.json()).catch(() => lastCamsList),
    fetch('/api/standalone_extras').then(r => r.json()).catch(() => lastStandaloneExtrasList)
  ]);
  lastPrinterList = printers;
  lastGroupList = groups;
  lastCamsList = cams;
  lastStandaloneExtrasList = standaloneExtras;
  // FarmBot-Feld(er) oberhalb der Raeume - eigener, von Raeumen
  // unabhaengiger Abruf (siehe renderFarmbotPanel()/#farmbotPanel).
  refreshFarmbotPanel();
  if(farmbotQueueModalId) refreshFarmbotQueueModal();
  // Haelt den "Druckraum leer"-Knopf live aktuell, falls die
  // Warteschlange gerade offen ist (z. B. der Nutzer wartet darauf, dass
  // ein Bambu-Lab-Drucker fertig wird, ohne das Modal zu schliessen).
  if(queueModalPrinterId) updateQueueSendButtonState();
  const list = document.getElementById('printerList');

  if(printers.length === 0 && cams.length === 0 && standaloneExtras.length === 0){
    morphInto(list, `<div class="empty-state">
      ${t('empty_no_printers')}
      <div><button class="btn" onclick="enterSettingsMode()">${t('btn_add_printer_empty')}</button></div>
    </div>`);
    return;
  }

  // Ohne angelegte Raeume unveraendertes Verhalten
  // (flache Liste, sortiert nach "order", Drucker vor Kameras vor
  // eigenstaendigen Sensoren/Schaltern) - mit Raeumen wird nach Raum
  // gruppiert angezeigt (Drucker, Kameras UND eigenstaendige Sensoren/
  // Schalter koennen alle einem Raum zugewiesen werden), leere Raeume
  // werden im Bedien-Modus nicht angezeigt (siehe Kommentar bei
  // .room-header/.room-group).
  const byOrder = (a, b) => (a.order || 0) - (b.order || 0);
  if(groups.length === 0){
    morphInto(list, printers.slice().sort(byOrder).map(cardForPrinter).join('') +
                      cams.slice().sort(byOrder).map(cardForCamera).join('') +
                      standaloneExtras.slice().sort(byOrder).map(cardForStandaloneExtra).join(''));
    return;
  }
  const printersByGroup = {};
  printers.forEach(p => {
    const gid = p.group_id || '__none__';
    (printersByGroup[gid] = printersByGroup[gid] || []).push(p);
  });
  const camsByGroup = {};
  cams.forEach(c => {
    const gid = c.group_id || '__none__';
    (camsByGroup[gid] = camsByGroup[gid] || []).push(c);
  });
  const standaloneByGroup = {};
  standaloneExtras.forEach(e => {
    const gid = e.group_id || '__none__';
    (standaloneByGroup[gid] = standaloneByGroup[gid] || []).push(e);
  });
  let html = '';
  groups.forEach(g => {
    const pMembers = (printersByGroup[g.id] || []).slice().sort(byOrder);
    const cMembers = (camsByGroup[g.id] || []).slice().sort(byOrder);
    const eMembers = (standaloneByGroup[g.id] || []).slice().sort(byOrder);
    if(pMembers.length === 0 && cMembers.length === 0 && eMembers.length === 0) return;
    html += `<div class="room-header">${escapeHtmlP(g.name)}</div>`;
    html += `<div class="room-group">${pMembers.map(cardForPrinter).join('')}${cMembers.map(cardForCamera).join('')}${eMembers.map(cardForStandaloneExtra).join('')}</div>`;
  });
  const pUngrouped = (printersByGroup['__none__'] || []).slice().sort(byOrder);
  const cUngrouped = (camsByGroup['__none__'] || []).slice().sort(byOrder);
  const eUngrouped = (standaloneByGroup['__none__'] || []).slice().sort(byOrder);
  if(pUngrouped.length || cUngrouped.length || eUngrouped.length){
    html += `<div class="room-header">Ohne Raum</div>`;
    html += `<div class="room-group">${pUngrouped.map(cardForPrinter).join('')}${cUngrouped.map(cardForCamera).join('')}${eUngrouped.map(cardForStandaloneExtra).join('')}</div>`;
  }
  morphInto(list, html);
}

// Hinweis, wenn die MQTT-Verbindung zu diesem Bambu-Drucker
// gerade nicht steht ("connected": false) - vorher blieben die zuletzt
// empfangenen Duese-/Bett-/Kammer-Werte beim Verbindungsabbruch
// UNVERAENDERT stehen (siehe PrinterConnection._on_disconnect() in
// app.py - setzt bewusst nur "connected", nicht die einzelnen
// Messwerte, zurueck), ohne das irgendwo kenntlich zu machen. Gemeldeter
// Fall: Status-Punkt dauerhaft rot, Temperaturen wirkten trotzdem wie
// "live", weil es sich um eingefrorene alte Werte handelte - die Kamera
// (voellig unabhaengig von dieser MQTT-Verbindung, siehe
// bambu_rtsp_mjpeg_generator()) zeigte parallel ein echtes Live-Bild,
// was den Eindruck "der Drucker ist doch erreichbar" verstaerkte.
function renderBambuCard(p){
  const online = p.connected;
  const pct = p.progress || 0;
  const remMin = formatRemaining(p.remaining_min);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${online ? 'online' : ''}"></span>
          <span class="name">${escapeHtmlP(p.name)}</span>
          <span class="ip">${p.ip}</span>
          <span class="type-badge">Bambu Lab</span>
        </div>
        <div class="head-right">
          <span class="state-badge ${stateClass(p.gcode_state)}">${escapeHtmlP(p.gcode_state || 'UNKNOWN')}</span>
          <div class="cam-icon" title="${t('tooltip_show_camera')}" onclick="openCam('${p.id}')">${CAM_ICON}</div>
          <div class="hist-icon" title="${t('tooltip_history')}" onclick="openHistoryModal('${p.id}')">${HIST_ICON}</div>
          <button type="button" class="maint-btn" title="${t('btn_maint_title')}" onclick="openLogFor('${p.id}')"><span class="emo">&#128295;</span> ${t('btn_maint')}</button>
          ${renderQueueIcon(p)}
        </div>
      </div>
      <div class="card-body">
        <div>
          <div class="field-label" data-i18n="field_current_file">Aktuelle Datei</div>
          <div class="file-name">${escapeHtmlP(p.file_name || '-')} ${remMin ? ' &middot; ' + remMin : ''}</div>

          <div class="field-label">Fortschritt</div>
          <div class="progress-row">
            ${progressThumb(p)}
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
            <div class="progress-pct">${pct}%</div>
            ${abortButtonHtml(p)}
          </div>

          <div class="field-label">Temperaturen</div>
          ${online ? '' : `<div class="hint-text" style="margin-top:0;">
            Nicht verbunden - die folgenden Werte sind die zuletzt bekannten
            ${p.last_update ? '(Stand ' + p.last_update + ')' : ''}, KEINE
            Live-Daten mehr.
          </div>`}
          <div class="temps">
            ${(p.bambu_family === 'a1' || p.bambu_family === 'a2') ? '' : tempChip(p.id, 'chamber', 'Kammer', p.chamber_temp, p.chamber_target_temp)}
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
        </div>
        <div>
          <div class="ams-title">${t('ams_filament_title')}</div>
          ${renderAms(p.id, p.ams, p.ams_units, p.bambu_family, p.ams_external_spool_active)}
          ${renderDropZone(p.id)}
        </div>
      </div>
      ${renderPower(p.id)}
      ${renderExtras(p.id, p.extras)}
    </div>`;
}
