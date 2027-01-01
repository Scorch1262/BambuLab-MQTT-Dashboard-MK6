
function renderDropZone(printerId){
  return `
    <div class="drop-zone" id="dz-${printerId}"
         ondragover="dzDragOver(event)"
         ondragleave="dzDragLeave(event)"
         ondrop="dzDrop(event,'${printerId}')">
      Fertig gesclicte .gcode.3mf-Datei hier ablegen zum Drucken
      <div class="dz-hint">${t('dz_hint_developer_mode')}</div>
    </div>`;
}

function dzDragOver(ev){
  ev.preventDefault();
  ev.currentTarget.classList.add('dragover');
}
function dzDragLeave(ev){
  ev.currentTarget.classList.remove('dragover');
}

// Merkt sich Zuordnungs-Modal-Zustand fuer den aktuell offenen Vorgang
let amsModalJobId = null;
let amsModalPrinterId = null;
let amsModalTotalFilaments = 0;

async function dzDrop(ev, printerId){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0) return;
  const file = files[0];

  if(!file.name.toLowerCase().endsWith('.gcode.3mf')){
    showToast('Nur .gcode.3mf-Dateien werden unterstuetzt.', 'err');
    return;
  }
  await dzUploadFile(printerId, file, false, zone);
}

// Eigentlicher Upload (auch fuer "Trotzdem hochladen" / Alternativ-
// drucker aus dem Druckertyp-Popup); force=true ueberspringt die Pruefung.
async function dzUploadFile(printerId, file, force, zone){
  if(zone) zone.classList.add('uploading');
  const form = new FormData();
  form.append('file', file);
  if(force) form.append('force', '1');
  try{
    const res = await fetch('/api/printers/' + printerId + '/print/prepare', { method:'POST', body: form });
    const data = await res.json();
    if(res.status === 409 && data.code === 'printer_mismatch'){
      showMismatchPopup(data, file, printerId, 'prepare');
      return;
    }
    if(!res.ok){
      showToast(data.error || 'Fehler beim Vorbereiten des Druckauftrags.', 'err');
      return;
    }
    // Drucker war beschaeftigt - Datei wurde automatisch in
    // die Warteschlange gelegt, statt den AMS-Dialog zu oeffnen.
    if(data.mode === 'queued'){
      showToast(queuedToastText(data, 'Datei'), 'ok');
      return;
    }
    openAmsModal(printerId, data);
  } catch(e){
    showToast('Netzwerkfehler beim Hochladen.', 'err');
  } finally {
    if(zone) zone.classList.remove('uploading');
  }
}

// Popup "Datei fuer anderen Druckertyp erzeugt" mit Alternativdrucker
let mmState = null;
function showMismatchPopup(info, file, printerId, mode){
  mmState = {info, file, printerId, mode};
  document.getElementById('mmText').textContent = t('mm_text', {
    file: info.filename || file.name,
    detected: info.detected_model ? (info.detected_model + ' \u2013 ' + info.detected_family_label) : info.detected_family_label,
    printer: info.printer_name,
    pfam: info.printer_family_label
  });
  const alt = document.getElementById('mmAlt');
  const alts = info.alternatives || [];
  if(alts.length){
    alt.innerHTML = '<div style="font-size:12px; color:var(--text-dim); margin-bottom:6px;">' + escapeHtmlP(t('mm_alt_hint')) + '</div>'
      + alts.map(a => '<button class="btn" style="margin:0 6px 6px 0;" onclick="mismatchUseAlt(\'' + a.id + '\')">' + escapeHtmlP(t('mm_suggest', {name: a.name})) + '</button>').join('');
  } else {
    alt.innerHTML = '<div style="font-size:12px; color:var(--text-dim);">' + escapeHtmlP(t('mm_none')) + '</div>';
  }
  document.getElementById('mismatchModal').classList.add('show');
}
function mismatchClose(){ document.getElementById('mismatchModal').classList.remove('show'); }
function mismatchCancel(){ mismatchClose(); mmState = null; }
async function mismatchUseAlt(altId){
  const st = mmState; mismatchClose(); mmState = null;
  if(!st) return;
  if(st.mode === 'queue') await uploadFileToQueue(altId, st.file, false);
  else if(st.mode === 'gprint') await gcodeSend(altId, st.file, false);
  else await dzUploadFile(altId, st.file, false, null);
}
async function mismatchForce(){
  const st = mmState; mismatchClose(); mmState = null;
  if(!st) return;
  if(st.mode === 'queue') await uploadFileToQueue(st.printerId, st.file, true);
  else if(st.mode === 'gprint') await gcodeSend(st.printerId, st.file, true);
  else await dzUploadFile(st.printerId, st.file, true, null);
}

// Grobe Zuordnung Hex-Farbe -> deutscher Farbname (naechster Treffer per
// RGB-Abstand). Eine exakte Farbe laesst sich nicht immer 1:1 in ein Wort
// uebersetzen - das ist eine bewusste, für die Anzeige ausreichende
// Näherung, keine Farbmanagement-Software. Der exakte Hex-Wert bleibt bei
// Bedarf als Tooltip (title-Attribut) abrufbar.
const NAMED_COLORS = [
  ['Schwarz', '000000'], ['Weiss', 'FFFFFF'], ['Grau', '808080'],
  ['Hellgrau', 'D3D3D3'], ['Dunkelgrau', '404040'],
  ['Rot', 'FF0000'], ['Dunkelrot', '8B0000'], ['Rosa', 'FFC0CB'],
  ['Pink', 'FF1493'], ['Magenta', 'FF00FF'],
  ['Orange', 'FFA500'], ['Gelb', 'FFFF00'], ['Hellgelb', 'FFFFE0'],
  ['Braun', '8B4513'], ['Beige', 'F5F5DC'],
  ['Gruen', '008000'], ['Hellgruen', '90EE90'], ['Dunkelgruen', '006400'],
  ['Olivgruen', '808000'],
  ['Tuerkis', '40E0D0'], ['Cyan', '00FFFF'],
  ['Blau', '0000FF'], ['Hellblau', 'ADD8E6'], ['Dunkelblau', '00008B'],
  ['Marineblau', '000080'],
  ['Lila', '800080'], ['Violett', '8A2BE2'],
  ['Gold', 'FFD700'], ['Silber', 'C0C0C0'], ['Kupfer', 'B87333'],
];

function hexToRgb(hex){
  const h = (hex || '').replace('#', '');
  return {
    r: parseInt(h.substring(0, 2), 16) || 0,
    g: parseInt(h.substring(2, 4), 16) || 0,
    b: parseInt(h.substring(4, 6), 16) || 0,
  };
}

// Farbname jetzt ueber HSV statt "naechster Treffer im RGB-Raum".
// Fehler vorher: gedeckte Brauntoene (z. B. PLA Matte "Dark Brown",
// ca. #7D6556) lagen RGB-seitig naeher an "Grau" (#808080) als an dem
// satten "Braun" (#8B4513) und wurden als Grau angezeigt, obwohl der
// Farbbalken im Dashboard korrekt braun war. Jetzt: erst Neutralton
// (kaum Saettigung) -> Weiss/Grau/Schwarz nach Helligkeit, sonst nach
// Farbwinkel, mit Helligkeits-/Saettigungsstufen; Orange/Rot mit
// niedriger Helligkeit bzw. gedaempfter Saettigung = Braun-Familie.
// Weiterhin nur eine Naeherung fuer die Anzeige (Hex bleibt als Tooltip).
function colorNameFor(hex){
  const c = hexToRgb(hex);
  const r = c.r / 255, g = c.g / 255, b = c.b / 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
  const v = mx, sat = mx === 0 ? 0 : d / mx;
  let h = 0;
  if(d > 0){
    if(mx === r) h = ((g - b) / d) % 6;
    else if(mx === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h = (h * 60 + 360) % 360;
  }
  if(v < 0.16) return 'Schwarz';
  if(sat < 0.12){                       // Neutralton
    if(v > 0.93) return 'Weiss';
    if(v > 0.78) return 'Hellgrau';
    if(v > 0.5) return 'Grau';
    return 'Dunkelgrau';
  }
  // Braun-Familie: warme Toene (Rot bis Orange/Gelbbraun) mit gedaempfter
  // Helligkeit oder Saettigung - aber NICHT das satte Dunkelrot (sat > .85).
  const reddish = (h >= 350 || h < 15);
  // helles Rosa (Rot-/Pinktoene mit wenig Saettigung, hell)
  if((reddish || (h >= 320 && h < 350)) && sat < 0.45 && v > 0.8) return 'Rosa';
  const warm = (h >= 355 || h < 50);
  const brownish = reddish ? (sat < 0.78 && v < 0.78)
                           : (sat < 0.85 && (v < 0.78 || sat < 0.5) && !(sat > 0.8 && v > 0.9));
  if(warm && brownish){
    if(v < 0.36) return 'Dunkelbraun';
    if(sat < 0.3 && v > 0.78) return 'Beige';
    if(v > 0.62 && sat < 0.55) return 'Hellbraun';
    return 'Braun';
  }
  if(reddish){
    return v < 0.6 ? 'Dunkelrot' : 'Rot';
  }
  if(h < 42) return (sat < 0.35 && v > 0.85) ? 'Beige' : 'Orange';
  if(h < 68){
    if(v < 0.6) return 'Olivgruen';
    if(sat < 0.35 && v > 0.85) return 'Hellgelb';
    return 'Gelb';
  }
  if(h < 80) return v < 0.6 ? 'Olivgruen' : 'Hellgruen';
  if(h < 165){
    if(v < 0.5) return 'Dunkelgruen';
    if(sat < 0.5 && v > 0.8) return 'Hellgruen';
    return 'Gruen';
  }
  if(h < 195) return sat < 0.5 && v > 0.8 ? 'Hellblau' : 'Tuerkis';
  if(h < 250){
    if(v < 0.6) return 'Dunkelblau';
    if(sat < 0.5 && v > 0.8) return 'Hellblau';
    return 'Blau';
  }
  if(h < 290) return v < 0.5 ? 'Dunkelblau' : (h < 270 ? 'Violett' : 'Lila');
  return (h < 320) ? 'Magenta' : 'Pink';
}

// Hinweistext, wenn ein Auftrag automatisch in die Warteschlange
// gelegt wurde - je nach Grund ("offline" = Drucker nicht erreichbar,
// sonst beschaeftigt).
function queuedToastText(data, what){
  const why = (data && data.reason === 'offline') ? 'Drucker ist offline' : 'Drucker ist beschaeftigt';
  return why + ' - ' + what + ' wurde in die Warteschlange gelegt.';
}

function openAmsModal(printerId, data){
  amsModalJobId = data.job_id;
  amsModalPrinterId = printerId;
  // WICHTIG: Anzahl ALLER im Projekt definierten Filamente
  // (nicht nur der hier angezeigten, ggf. gefilterten) - wird beim
  // Zusammenbauen des finalen ams_mapping-Arrays in confirmAmsModal()
  // gebraucht, siehe dortiger Kommentar.
  amsModalTotalFilaments = data.total_filaments || (data.filaments ? data.filaments.length : 0);

  document.getElementById('amsModalFilename').textContent = data.filename;
  resetAmsProgress();
  // Bei jedem neu geoeffneten Dialog zuruecksetzen - sonst
  // wuerde eine fuer einen vorherigen Druck angehakte Checkbox
  // faelschlich fuer den naechsten Druck uebernommen.
  document.getElementById('amsModalTimelapse').checked = false;
  // Ebenfalls bei jedem neu geoeffneten Dialog zuruecksetzen -
  // Standard hier bewusst AN (siehe Kommentar im HTML).
  document.getElementById('amsModalBedLeveling').checked = true;
  // Ebenfalls bei jedem neu geoeffneten Dialog zuruecksetzen -
  // Standard hier bewusst AN (siehe Kommentar im HTML).
  document.getElementById('amsModalFlowCali').checked = true;
  // Duesenversatz-Kalibrierung - nur bei Mehr-Duesen-Druckern
  // sichtbar, Standard AN (= Befehl unveraendert, siehe _request_print()).
  document.getElementById('amsModalNozzleOffset').checked = true;
  document.getElementById('amsOptNozzle').hidden = !data.multi_nozzle;

  const rows = document.getElementById('amsModalRows');
  if(!data.filaments || data.filaments.length === 0){
    rows.innerHTML = `<div class="hint-text">${t('ams2_no_filaments')}</div>`;
  } else if(!data.ams_trays || data.ams_trays.length === 0){
    rows.innerHTML = `<div class="hint-text">${t('ams2_no_trays')}</div>`
      + data.filaments.map((f, i) => amsRowHtml(f, i, [])).join('');
  } else {
    rows.innerHTML = data.filaments.map((f, i) => amsRowHtml(f, i, data.ams_trays)).join('');
  }

  document.getElementById('amsModal').classList.add('show');
}

// Neue Darstellung - je Filament eine Karte mit antippbaren
// Fach-Kacheln (statt Radio-Buttons + Dropdown). Die Auswahl steht in
// row.dataset.choice (Zahl; -1 = Extern) und startet mit dem Vorschlag aus
// der Datei - dadurch ist die Logik in confirmAmsModal() identisch zu
// vorher ("Vorschlag" = suggested, sonst gewaehltes Fach).
function amsTrayTitle(t){
  const brand = (t.sub_brand || '').trim();
  return brand || t.type || '-';
}

function amsChipHtml(i, value, dotColor, title, sub, remain, isSuggested, isSelected, summary, isEmpty){
  const bar = (remain === null || remain === undefined || remain < 0) ? ''
    : `<div class="ams2-chip-bar"><i style="width:${Math.max(0, Math.min(100, remain))}%"></i></div>`;
  const dot = dotColor ? `<span class="ams2-dot" style="background:#${dotColor}"></span>`
                       : `<span class="ams2-dot" style="background:repeating-linear-gradient(45deg,#2a313b,#2a313b 4px,#1a2027 4px,#1a2027 8px)"></span>`;
  return `<button type="button" class="ams2-chip${isSelected ? ' selected' : ''}${isEmpty ? ' empty' : ''}"${isEmpty ? ' disabled' : ''} data-value="${value}" data-summary="${(summary || title).replace(/"/g, '&quot;')}" onclick="amsPick(${i}, ${value})">
      ${isSuggested ? `<span class="ams2-badge">${t('ams2_suggestion')}</span>` : ''}
      ${dot}
      <span class="ams2-chip-main">
        <div class="ams2-chip-title">${title}</div>
        <div class="ams2-chip-sub">${sub}</div>
        ${bar}
      </span>
    </button>`;
}

function amsRowHtml(filament, i, amsTrays){
  const suggested = (filament.suggested_tray === undefined) ? -1 : filament.suggested_tray;
  const suggestedTray = amsTrays.find(t => t.flat_index === suggested) || null;
  const hasSuggestion = suggested !== -1 && suggestedTray !== null;
  const filamentColorName = colorNameFor(filament.color);
  const filamentHexTitle = '#' + (filament.color || '').toUpperCase();

  // Mehrere physische AMS-Einheiten: Faecher je Einheit
  // gruppiert mit Kopfzeile, Fach-Nummer = flat_index (unveraendert).
  const distinctUnits = new Set(amsTrays.map(tr => amsUnitIdFromSlot(tr.slot)));
  const showUnit = distinctUnits.size > 1;

  const chips = [];
  if(showUnit){
    groupAmsBySlotUnit(amsTrays).forEach(g => {
      chips.push(`<div class="ams2-unit">${amsUnitLabel(g.unitId)}</div>`);
      g.trays.forEach(tr => chips.push(amsChipHtml(i, tr.flat_index, tr.empty ? '' : tr.color,
        `Fach ${tr.flat_index}`, tr.empty ? t('ams2_empty') : `${amsTrayTitle(tr)} &middot; ${colorNameFor(tr.color)}`, tr.empty ? null : tr.remain,
        tr.flat_index === suggested && hasSuggestion, tr.flat_index === suggested && hasSuggestion,
        `${amsUnitLabel(g.unitId)} \u00b7 Fach ${tr.flat_index} \u00b7 ${amsTrayTitle(tr)}`, !!tr.empty)));
    });
  } else {
    amsTrays.forEach(tr => chips.push(amsChipHtml(i, tr.flat_index, tr.empty ? '' : tr.color,
      `AMS-Fach ${tr.flat_index}`, tr.empty ? t('ams2_empty') : `${amsTrayTitle(tr)} &middot; ${colorNameFor(tr.color)}`, tr.empty ? null : tr.remain,
      tr.flat_index === suggested && hasSuggestion, tr.flat_index === suggested && hasSuggestion,
      `AMS-Fach ${tr.flat_index} \u00b7 ${amsTrayTitle(tr)}`, !!tr.empty)));
  }
  // Extern (Wert -1) immer als letzte Kachel; ausgewaehlt, wenn die Datei
  // keinen passenden AMS-Treffer vorschlaegt.
  chips.push(amsChipHtml(i, -1, '', t('ams2_external'), t('ams2_external_sub'), null, false, !hasSuggestion));

  const chosenText = hasSuggestion
    ? `${showUnit ? amsUnitLabel(amsUnitIdFromSlot(suggestedTray.slot)) + ' &middot; Fach ' : 'AMS-Fach '}${suggestedTray.flat_index} &middot; ${amsTrayTitle(suggestedTray)}`
    : t('ams2_external');
  const note = (!hasSuggestion && amsTrays.length)
    ? `<div class="ams2-note">${t('ams2_no_match')}</div>` : '';

  return `
    <div class="ams-row ams2-card" data-filament-index="${i}" data-true-index="${filament.index}" data-suggested="${suggested}" data-choice="${hasSuggestion ? suggested : -1}">
      <div class="ams2-card-head">
        <div class="ams2-want" title="${filamentHexTitle}">
          <span class="ams2-dot" style="background:#${filament.color}"></span>
          <div>
            <div class="ams2-want-name">Filament ${i + 1}</div>
            <div class="ams2-want-sub">${escapeHtmlP(filament.type || '-')} &middot; ${filamentColorName}</div>
          </div>
        </div>
        <span class="ams2-arrow">&rarr;</span>
        <div class="ams2-chosen" id="ams2-chosen-${i}">${chosenText}</div>
      </div>
      ${note}
      <div class="ams2-chips">${chips.join('')}</div>
    </div>`;
}

// Kachel antippen: Auswahl merken, Markierung + Kurzfassung oben aktualisieren.
function amsPick(i, value){
  const row = document.querySelector(`#amsModalRows .ams-row[data-filament-index="${i}"]`);
  if(!row) return;
  row.dataset.choice = String(value);
  row.querySelectorAll('.ams2-chip').forEach(c => c.classList.toggle('selected', c.dataset.value === String(value)));
  const sel = row.querySelector('.ams2-chip.selected');
  const target = document.getElementById('ams2-chosen-' + i);
  if(sel && target) target.textContent = sel.dataset.summary;
}

function closeAmsModal(){
  document.getElementById('amsModal').classList.remove('show');
  document.getElementById('amsModalRows').innerHTML = '';
  resetAmsProgress();
}

function resetAmsProgress(){
  document.getElementById('amsProgressWrap').style.display = 'none';
  document.getElementById('amsProgressBar').style.width = '0%';
  document.getElementById('amsProgressLabel').textContent = '';
  document.getElementById('amsModalConfirmBtn').disabled = false;
  document.getElementById('amsModalConfirmBtn').textContent = t('btn_start_print');
  document.getElementById('amsModalCancelBtn').disabled = false;
}

function setAmsProgress(percent, label){
  document.getElementById('amsProgressWrap').style.display = 'block';
  document.getElementById('amsProgressBar').style.width = Math.max(0, Math.min(100, percent)) + '%';
  document.getElementById('amsProgressLabel').textContent = label;
}

function formatBytes(n){
  if(n >= 1024 * 1024) return (n / (1024 * 1024)).toFixed(1) + ' MB';
  if(n >= 1024) return (n / 1024).toFixed(0) + ' KB';
  return n + ' B';
}

async function cancelAmsModal(){
  const jobId = amsModalJobId;
  const printerId = amsModalPrinterId;
  closeAmsModal();
  amsModalJobId = null;
  amsModalPrinterId = null;
  amsModalTotalFilaments = 0;
  if(jobId){
    try{ await fetch('/api/printers/' + printerId + '/print/cancel', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({job_id: jobId})
    }); } catch(e){ /* Aufraeumen ist best-effort */ }
  }
}

async function confirmAmsModal(){
  const jobId = amsModalJobId;
  const printerId = amsModalPrinterId;
  if(!jobId) return;

  const rows = document.querySelectorAll('#amsModalRows .ams-row');
  // WICHTIG (v1.6.2 - Bugfix "Zuordnungstabelle des AMS konnte nicht
  // abgerufen werden" bei Mehrfarb-Drucken): Der Drucker erwartet ein
  // ams_mapping-Array, dessen POSITIONEN den originalen Projekt-
  // Filament-IDs entsprechen (aus der .3mf), NICHT die Position in
  // dieser (ggf. gefilterten) Anzeige-Liste. Deshalb wird hier ein
  // VOLLSTAENDIG GROSSES Array (Laenge = amsModalTotalFilaments)
  // gebaut, mit -1 ("extern/manuell") an allen nicht angezeigten
  // Positionen, und jedes angezeigte Filament wird an seiner ECHTEN
  // Position (data-true-index, aus dem Backend uebernommen) einsortiert
  // - nicht an der Position in der Anzeige-Reihenfolge.
  const mapping = new Array(amsModalTotalFilaments || rows.length).fill(-1);
  const usedIdx = [];  // v2.14.0: benutzte Positionen, siehe api_print_confirm()
  rows.forEach(row => {
    const i = row.dataset.filamentIndex;
    const trueIndex = parseInt(row.dataset.trueIndex, 10);
    // Auswahl kommt aus den Fach-Kacheln (data-choice, Start =
    // Vorschlag aus der Datei); Wert -1 = Extern wie bisher.
    const value = parseInt(row.dataset.choice, 10);
    if(!Number.isNaN(trueIndex) && trueIndex >= 0 && trueIndex < mapping.length){
      mapping[trueIndex] = value;
      usedIdx.push(trueIndex);
    }
  });

  const btn = document.getElementById('amsModalConfirmBtn');
  btn.disabled = true;
  btn.textContent = 'Wird gesendet ...';
  document.getElementById('amsModalCancelBtn').disabled = true;
  setAmsProgress(0, 'Wird gestartet ...');

  // Zeitraffer-Einstellung aus der Checkbox mitsenden - siehe
  // api_print_confirm()/_request_print() auf Backend-Seite.
  const timelapse = document.getElementById('amsModalTimelapse').checked;
  // Bettnivelierungs-Einstellung aus der Checkbox mitsenden -
  // siehe api_print_confirm()/_request_print() auf Backend-Seite.
  const bedLeveling = document.getElementById('amsModalBedLeveling').checked;
  // Fluss-Kalibrierungs-Einstellung aus der Checkbox mitsenden -
  // siehe api_print_confirm()/_request_print() auf Backend-Seite.
  const flowCali = document.getElementById('amsModalFlowCali').checked;
  // Duesenversatz-Kalibrierung (nur Mehr-Duesen-Drucker; bei
  // ausgeblendeter Option bleibt der Wert true = Befehl unveraendert).
  const nozzleOffsetCali = document.getElementById('amsModalNozzleOffset').checked;

  try{
    const res = await fetch('/api/printers/' + printerId + '/print/confirm', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({job_id: jobId, mapping: mapping, timelapse: timelapse, bed_leveling: bedLeveling, flow_cali: flowCali, nozzle_offset_cali: nozzleOffsetCali, used: usedIdx})
    });
    const data = await res.json();
    if(!res.ok){
      resetAmsProgress();
      showToast(data.error || 'Fehler beim Starten des Druckauftrags.', 'err');
      return;
    }
    await pollAmsProgress(printerId, jobId);
  } catch(e){
    resetAmsProgress();
    showToast('Netzwerkfehler beim Senden.', 'err');
  }
}

async function pollAmsProgress(printerId, jobId){
  while(amsModalJobId === jobId){
    await new Promise(r => setTimeout(r, 400));
    let data;
    try{
      const res = await fetch('/api/printers/' + printerId + '/print/progress/' + jobId);
      if(!res.ok){
        resetAmsProgress();
        showToast('Fortschritt konnte nicht abgefragt werden.', 'err');
        return;
      }
      data = await res.json();
    } catch(e){
      resetAmsProgress();
      showToast('Netzwerkfehler beim Abfragen des Fortschritts.', 'err');
      return;
    }

    if(data.phase === 'uploading'){
      setAmsProgress(data.percent, `Wird auf den Drucker geladen ... ${data.percent}% (${formatBytes(data.sent)} / ${formatBytes(data.total)})`);
    } else if(data.phase === 'done'){
      setAmsProgress(100, 'Fertig.');
      const ams = data.ams;
      if(ams && ams.total > 0){
        showToast(`Druckauftrag gesendet (${ams.matched}/${ams.total} Filamente AMS-zugeordnet).`, 'ok');
      } else {
        showToast('Druckauftrag gesendet (ohne AMS-Zuordnung).', 'ok');
      }
      amsModalJobId = null;
      amsModalPrinterId = null;
      amsModalTotalFilaments = 0;
      closeAmsModal();
      return;
    } else if(data.phase === 'error'){
      resetAmsProgress();
      showToast(data.error || 'Fehler beim Senden des Druckauftrags.', 'err');
      // Modal + Job bleiben erhalten - "Drucken starten" erneut moeglich,
      // ohne die Datei nochmal hochladen oder die Zuordnung neu waehlen
      // zu muessen (siehe DashboardApp.start_confirm_print_job()).
      return;
    }
  }
}

// Toasts: unabhaengig vom alle 2,5s neu gerenderten Drucker-Grid, damit
// Erfolgs-/Fehlermeldungen nicht durch refresh() sofort wieder
// verschwinden.
function showToast(message, kind){
  const container = document.getElementById('toastContainer');
  const el = document.createElement('div');
  el.className = 'toast ' + (kind === 'err' ? 'err' : 'ok');
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 7000);
}
