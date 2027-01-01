
async function openQueueModal(printerId){
  queueModalPrinterId = printerId;
  queueModalHasEntries = false;
  const qp = lastPrinterList.find(x => x.id === printerId);
  document.querySelector('#queueDropZone input[type=file]').accept =
    qp && GCODE_TYPES_JS.includes(qp.type) ? gcodeExts(qp.type).join(',') : '.3mf';
  document.getElementById('queueModalBody').innerHTML = '<div class="history-empty">Wird geladen ...</div>';
  document.getElementById('queueModal').classList.add('show');
  await refreshQueueModal();
}

function closeQueueModal(){
  document.getElementById('queueModal').classList.remove('show');
  document.getElementById('queueModalBody').innerHTML = '';
  queueModalPrinterId = null;
}

// Aktiviert/deaktiviert den "Druckraum leer"-Knopf anhand des
// zuletzt bekannten Druckerstatus (aus lastPrinterList, siehe refresh())
// - bei Bambu Lab wird dafuer EXPLIZIT der Status FINISH, IDLE oder (seit
// v2.1.1) FAILED verlangt (nicht nur "nicht am Drucken"), siehe
// DashboardApp.is_ready_for_next_print() fuer die serverseitige
// Gegenpruefung, die in jedem Fall zusaetzlich greift. Wird sowohl nach
// jedem Laden/Aendern der Warteschlange als auch bei jedem regulaeren
// 2,5-Sekunden-Status-Poll aufgerufen (siehe refresh()), damit der Knopf
// automatisch aktiv wird, sobald der laufende Druck fertig ist oder
// fehlgeschlagen ist, ohne dass der Nutzer das Modal schliessen/neu
// oeffnen muss.
// v2.1.1 - BUGFIX: vorher fehlte "FAILED" in dieser Liste (obwohl
// BAMBU_READY_FOR_NEXT_STATES es serverseitig bereits erlaubte) - ein
// fehlgeschlagener Druck liess den Knopf dauerhaft deaktiviert stehen,
// die Warteschlange war damit blockiert, bis ein neuer Druck ausserhalb
// der Warteschlange gestartet wurde.
function updateQueueSendButtonState(){
  const btn = document.getElementById('queueSendNextBtn');
  const hint = document.getElementById('queueSendHint');
  if(!btn || !queueModalPrinterId) return;
  const p = lastPrinterList.find(x => x.id === queueModalPrinterId);
  const state = (p && p.gcode_state) ? String(p.gcode_state).toUpperCase() : '';
  const isBambu = p && p.type === 'bambu';
  const ready = isBambu ? ['FINISH', 'IDLE', 'FAILED'].includes(state)
    : (p && p.queue_ready !== undefined) ? p.queue_ready : !PRINTER_BUSY_STATES_JS.includes(state);

  if(!queueModalHasEntries){
    btn.disabled = true;
    hint.textContent = 'Die Warteschlange ist leer.';
  } else if(!ready){
    btn.disabled = true;
    hint.textContent = isBambu
      ? `Warten, bis der Drucker fertig ist (aktueller Status: ${escapeHtmlP(state || 'unbekannt')}).`
      : `Warten, bis der Drucker fertig ist (aktueller Status: ${escapeHtmlP(state || 'unbekannt')}).`;
  } else {
    btn.disabled = false;
    hint.textContent = '';
  }
}

async function refreshQueueModal(){
  const printerId = queueModalPrinterId;
  if(!printerId) return;
  const body = document.getElementById('queueModalBody');
  let entries;
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue');
    entries = await res.json();
  } catch(e){
    body.innerHTML = '<div class="history-empty">Warteschlange konnte nicht geladen werden.</div>';
    queueModalHasEntries = false;
    updateQueueSendButtonState();
    return;
  }
  if(queueModalPrinterId !== printerId) return; // Modal wurde inzwischen geschlossen/gewechselt
  queueModalHasEntries = !!(entries && entries.length);
  updateQueueSendButtonState();
  if(!entries || entries.length === 0){
    body.innerHTML = '<div class="history-empty">Die Warteschlange ist leer.</div>';
    return;
  }
  // Aeltester (=naechster) Auftrag zuerst - siehe PrintQueueStore-Kommentar.
  body.innerHTML = entries.map((e, i) => {
    const thumb = e.has_image
      ? `<img class="history-thumb" src="/api/printers/${printerId}/queue/${e.job_id}/thumbnail" alt="">`
      : `<div class="history-thumb-placeholder">${FILE_ICON}</div>`;
    const label = (i === 0) ? '<b>Naechster:</b> ' : '';
    const durText = formatDuration(e.duration_sec);
    const durHtml = durText ? ` &middot; Druckzeit ca. ${durText}` : '';
    return `
      <div class="history-item queue-item">
        <div class="queue-order-btns">
          <button class="btn-mini" ${i === 0 ? 'disabled' : ''} title="Nach oben" onclick="moveQueueEntry('${printerId}','${e.job_id}',-1)">&uarr;</button>
          <button class="btn-mini" ${i === entries.length - 1 ? 'disabled' : ''} title="Nach unten" onclick="moveQueueEntry('${printerId}','${e.job_id}',1)">&darr;</button>
        </div>
        ${thumb}
        <div class="history-body">
          <div class="history-filename">${label}${escapeHtmlP(e.filename)}</div>
          <div class="history-date">In Warteschlange seit ${e.added_at}${durHtml}</div>${costHtml(e.cost)}
        </div>
        <div class="history-actions">
          <button class="btn-mini" title="${t('parts_mark_btn')}" onclick="markStandardPart('queue','${printerId}','${e.job_id}')">&#9734; ${t('parts_mark_short')}</button>
          <button class="btn-mini" onclick="openAssignModal('queue','${printerId}','${e.job_id}')">${t('btn_assign')}</button>
          <button class="btn-mini btn-delete" onclick="deleteQueueEntry('${printerId}','${e.job_id}')">${t('btn_delete')}</button>
        </div>
      </div>`;
  }).join('');
}

async function moveQueueEntry(printerId, jobId, direction){
  let entries;
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue');
    entries = await res.json();
  } catch(e){
    showToast('Netzwerkfehler beim Umsortieren.', 'err');
    return;
  }
  const ids = entries.map(e => e.job_id);
  const idx = ids.indexOf(jobId);
  const newIdx = idx + direction;
  if(idx < 0 || newIdx < 0 || newIdx >= ids.length) return;
  [ids[idx], ids[newIdx]] = [ids[newIdx], ids[idx]];
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue/reorder', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({order: ids})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Reihenfolge konnte nicht geaendert werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Umsortieren.', 'err');
    return;
  }
  await refreshQueueModal();
}

async function deleteQueueEntry(printerId, jobId){
  if(!confirm('Diesen Auftrag wirklich aus der Warteschlange entfernen?')) return;
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue/' + jobId, { method:'DELETE' });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Fehler beim Loeschen.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Loeschen.', 'err');
    return;
  }
  await refreshQueueModal();
}

// Gemeinsame Upload-Logik fuer "Datei auswaehlen" (addFileToQueue)
// UND Drag&Drop (dzDropQueue) im Warteschlangen-Modal - vermeidet doppelten
// Code fuer beide Wege, eine Datei in die Warteschlange zu legen.
async function uploadFileToQueue(printerId, file, force){
  if(!file || !printerId) return;
  const form = new FormData();
  form.append('file', file);
  if(force) form.append('force', '1');
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue', { method:'POST', body: form });
    const data = await res.json();
    if(res.status === 409 && data.code === 'printer_mismatch'){
      showMismatchPopup(data, file, printerId, 'queue');
      return;
    }
    if(!res.ok){
      showToast(data.error || 'Fehler beim Hinzufuegen zur Warteschlange.', 'err');
    } else {
      showToast('Datei wurde in die Warteschlange gelegt.', 'ok');
    }
  } catch(e){
    showToast('Netzwerkfehler beim Hochladen.', 'err');
  }
  await refreshQueueModal();
}

async function addFileToQueue(printerId, fileInput){
  const file = fileInput.files && fileInput.files[0];
  if(!file || !printerId) return;
  try{
    await uploadFileToQueue(printerId, file);
  } finally {
    fileInput.value = '';
  }
}

// Drag&Drop einer Datei auf die Drop-Zone im Warteschlangen-Modal -
// analog zu dzDrop()/dzDropUltimaker() auf der Drucker-Kachel selbst. Die
// erwartete Dateiendung haengt vom Druckertyp des gerade geoeffneten Modals ab.
async function dzDropQueue(ev){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const printerId = queueModalPrinterId;
  if(!printerId) return;
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0) return;
  const file = files[0];

  const p = lastPrinterList.find(x => x.id === printerId);
  const isGcode = p && GCODE_TYPES_JS.includes(p.type);
  const name = file.name.toLowerCase();
  const okExt = isGcode ? gcodeExts(p.type).some(x => name.endsWith(x)) : name.endsWith('.gcode.3mf');
  if(!okExt){
    showToast(isGcode ? gcodeExtError(p.type) : 'Nur .gcode.3mf-Dateien werden unterstuetzt.', 'err');
    return;
  }

  zone.classList.add('uploading');
  try{
    await uploadFileToQueue(printerId, file);
  } finally {
    zone.classList.remove('uploading');
  }
}

async function sendNextQueued(printerId){
  if(!printerId) return;
  try{
    const res = await fetch('/api/printers/' + printerId + '/queue/next', { method: 'POST' });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Naechster Auftrag konnte nicht gesendet werden.', 'err');
      return;
    }
    closeQueueModal();
    if(data.mode === 'ultimaker'){
      showToast('Naechster Druckauftrag wird gesendet ...', 'ok');
      await pollUltimakerProgress(printerId, data.job_id, { classList: { add(){}, remove(){} } });
    } else {
      openAmsModal(printerId, data);
    }
  } catch(e){
    showToast('Netzwerkfehler beim Senden.', 'err');
  }
}

// Auftrag (Verlauf oder Warteschlange) einem anderen Drucker
// im Dashboard zuweisen -----------------------------------------------
let assignContext = null; // {kind: 'history'|'queue', printerId, jobId}

function printerTypeLabel(type){
  if(type === 'bambu') return 'Bambu Lab';
  if(type === 'octoprint') return 'OctoPrint';
  if(type === 'ultimaker') return 'Ultimaker';
  return PRUSA_LABELS[type] || CREALITY_LABELS[type] || type;
}
function openAssignModal(kind, printerId, jobId){
  assignContext = { kind, printerId, jobId };
  const sourceP = lastPrinterList.find(p => p.id === printerId);
  const sourceType = sourceP ? sourceP.type : null;
  // Bei Bambu Lab darf nur einem Drucker DERSELBEN Druckerfamilie
  // zugewiesen werden (z.B. nur A1 untereinander, nur X1 untereinander) -
  // analog zur Pruefung in _validate_assign_target() im Backend.
  const sourceFamily = sourceP ? sourceP.bambu_family : null;
  const sel = document.getElementById('assignTargetSelect');
  sel.innerHTML = lastPrinterList
    .filter(p => p.id !== printerId && p.type === sourceType &&
                 (sourceType !== 'bambu' || p.bambu_family === sourceFamily))
    .map(p => `<option value="${p.id}">${escapeHtmlP(p.name)} (${printerTypeLabel(p.type)})</option>`)
    .join('');
  if(!sel.options.length){
    showToast(sourceType === 'bambu'
      ? 'Kein anderer Bambu-Lab-Drucker derselben Druckerfamilie im Dashboard vorhanden.'
      : 'Kein anderer passender Drucker im Dashboard vorhanden.', 'err');
    assignContext = null;
    return;
  }
  document.getElementById('assignModal').classList.add('show');
}

function closeAssignModal(){
  document.getElementById('assignModal').classList.remove('show');
  assignContext = null;
}

async function confirmAssign(){
  if(!assignContext) return;
  const targetId = document.getElementById('assignTargetSelect').value;
  const { kind, printerId, jobId } = assignContext;
  const url = (kind === 'queue')
    ? `/api/printers/${printerId}/queue/${jobId}/assign`
    : `/api/printers/${printerId}/history/${jobId}/queue`;
  try{
    const res = await fetch(url, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({target_printer_id: targetId})
    });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Zuweisung fehlgeschlagen.', 'err');
      return;
    }
    showToast('Auftrag wurde zugewiesen.', 'ok');
    closeAssignModal();
    if(kind === 'queue') await refreshQueueModal();
    else await refreshHistoryModal();
  } catch(e){
    showToast('Netzwerkfehler bei der Zuweisung.', 'err');
  }
}

// Beleuchtung des Druckers ein/aus
async function lightCommand(printerId, on){
  try{
    const res = await fetch(`/api/printers/${printerId}/light`, {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({on})
    });
    if(!res.ok){
      const d = await res.json().catch(() => ({}));
      showToast((d.error || t('light_failed')), 'err');
      return;
    }
    const pl = (lastPrinterList || []).find(x => x.id === printerId);
    if(pl) pl.light_on = on;
    refresh();
  } catch(e){ showToast(t('light_failed'), 'err'); }
}

async function extraCommand(printerId, extraId, action){
  await fetch(`/api/printers/${printerId}/extras/${extraId}/command`, {
    method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action})
  });
}

// Wie extraCommand(), fuer einen eigenstaendigen (nicht an einen
// Drucker gebundenen) Schalter - siehe cardForStandaloneExtra().
async function standaloneExtraCommand(extraId, action){
  await fetch(`/api/standalone_extras/${extraId}/command`, {
    method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action})
  });
}

// JS-Spiegel von PRINTER_BUSY_STATES (app.py) - fuer
// updateQueueSendButtonState() (nicht-Bambu-Zweig). Bei Aenderung dort
// auch hier nachziehen.
const PRINTER_BUSY_STATES_JS = ['RUNNING','PRINTING','WASHING','CURING','BUSY','OPERATIONAL','PAUSE','PAUSED'];
