
// ----------------------------------------------------------------------
// v2.6.0 NEUES FEATURE: FarmBot - eigenstaendige, drucker-unabhaengige
// Warteschlange mit automatischer Terminierung und Zuweisung an einen
// freien Drucker der gewaehlten Hersteller-/Familienauswahl. Siehe
// DashboardApp-Abschnitt "FarmBot" in app.py fuer den vollstaendigen
// Ablauf und die Begruendung der einzelnen Entscheidungen.
// ----------------------------------------------------------------------
let lastFarmbotList = [];

async function refreshFarmbotPanel(){
  let farmbots;
  try{
    farmbots = await fetch('/api/farmbots').then(r => r.json());
  } catch(e){
    return; // best effort - ein fehlender Abruf soll refresh() nicht blockieren
  }
  lastFarmbotList = farmbots;
  const el = document.getElementById('farmbotPanel');
  if(!el) return;
  const enabled = farmbots.filter(f => f.enabled);
  if(enabled.length === 0){
    el.innerHTML = '';
    return;
  }
  morphInto(el, enabled.map(cardForFarmbot).join(''));
}

function cardForFarmbot(fb){
  const isUltimaker = fb.manufacturer === 'ultimaker';
  const sub = (isUltimaker ? t('farmbot_sub_ultimaker') : t('farmbot_sub_bambu', {family: (fb.bambu_family || '').toUpperCase()}))
    + t('farmbot_sub_suffix', {start: fb.work_start, end: fb.work_end, days: fb.max_queue_days});
  const fitsText = fb.queue_count
    ? t('farmbot_fits_text', {fits: fb.fits_in_workday, total: fb.queue_count})
    : t('farmbot_queue_empty');
  return `
    <div class="farmbot-card">
      <div class="card-head">
        <div>
          <div class="name">${escapeHtmlP(fb.display_name)}</div>
          <div class="farmbot-sub">${sub}</div>
        </div>
        <div class="farmbot-actions">
          <span class="type-badge">${t('farmbot_queue_waiting_badge', {count: fb.queue_count})}</span>
          <button class="btn-mini" onclick="openFarmbotQueueModal('${fb.id}')">${t('btn_farmbot_queue')}</button>
        </div>
      </div>
      <div class="hint-text">${fitsText}</div>
      <div class="drop-zone" id="farmbot-dz-${fb.id}"
           ondragover="dzDragOver(event)" ondragleave="dzDragLeave(event)"
           ondrop="farmbotDzDrop(event,'${fb.id}')">
        ${isUltimaker ? t('farmbot_dz_gcode') : t('farmbot_dz_gcode3mf')}
      </div>
      <div class="modal-actions" style="padding-top:12px;">
        <button class="btn" onclick="farmbotStartNext('${fb.id}')">${t('btn_farmbot_start_next')}</button>
      </div>
    </div>`;
}

// Gemeinsame Upload-Logik fuer Drag&Drop direkt auf die Karte,
// Drag&Drop in das Warteschlangen-Modal UND den Datei-Auswahl-Button dort
// - siehe farmbotDzDrop()/farmbotDzDropIntoModal()/addFileToFarmbotQueue().
async function uploadFileToFarmbot(farmbotId, file, zoneEl){
  const fb = lastFarmbotList.find(f => f.id === farmbotId);
  const wantsGcode = fb && fb.manufacturer === 'ultimaker';
  const lower = file.name.toLowerCase();
  if(wantsGcode ? !lower.endsWith('.gcode') : !lower.endsWith('.gcode.3mf')){
    showToast(wantsGcode
      ? 'Nur fertig gesclicte .gcode-Dateien werden unterstuetzt (Export aus Cura).'
      : 'Nur fertig gesclicte .gcode.3mf-Dateien werden unterstuetzt (Export aus Bambu Studio/OrcaSlicer).', 'err');
    return;
  }
  if(zoneEl) zoneEl.classList.add('uploading');
  const form = new FormData();
  form.append('file', file);
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/jobs', { method:'POST', body: form });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Hinzufuegen zur FarmBot-Warteschlange.', 'err');
      return;
    }
    showToast('Zur FarmBot-Warteschlange hinzugefuegt.', 'ok');
  } catch(e){
    showToast('Netzwerkfehler beim Hochladen.', 'err');
    return;
  } finally {
    if(zoneEl) zoneEl.classList.remove('uploading');
  }
  await refreshFarmbotPanel();
  if(farmbotQueueModalId === farmbotId) await refreshFarmbotQueueModal();
}

async function farmbotDzDrop(ev, farmbotId){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0) return;
  await uploadFileToFarmbot(farmbotId, files[0], zone);
}

async function farmbotDzDropIntoModal(ev){
  ev.preventDefault();
  const zone = ev.currentTarget;
  zone.classList.remove('dragover');
  const files = ev.dataTransfer.files;
  if(!files || files.length === 0 || !farmbotQueueModalId) return;
  await uploadFileToFarmbot(farmbotQueueModalId, files[0], zone);
}

async function addFileToFarmbotQueue(farmbotId, inputEl){
  const file = inputEl.files[0];
  inputEl.value = '';
  if(!file) return;
  await uploadFileToFarmbot(farmbotId, file, null);
}

// Warteschlangen-Modal eines FarmBot - Aufbau/Verhalten bewusst
// angelehnt an das Warteschlangen-Modal eines einzelnen Druckers
// (openQueueModal()/refreshQueueModal()), aber OHNE manuelle Umsortier-
// Pfeile (die Reihenfolge wird hier immer automatisch neu berechnet,
// siehe DashboardApp._reorder_farmbot_queue()).
let farmbotQueueModalId = null;

async function openFarmbotQueueModal(farmbotId){
  farmbotQueueModalId = farmbotId;
  const fb = lastFarmbotList.find(f => f.id === farmbotId);
  document.getElementById('farmbotQueueModalTitle').textContent =
    (fb ? fb.display_name : t('farmbot_default_name')) + t('farmbot_queue_modal_title_suffix');
  document.getElementById('farmbotQueueModalBody').innerHTML = `<div class="history-empty">${t('loading_generic')}</div>`;
  document.getElementById('farmbotQueueModal').classList.add('show');
  await refreshFarmbotQueueModal();
}

function closeFarmbotQueueModal(){
  document.getElementById('farmbotQueueModal').classList.remove('show');
  document.getElementById('farmbotQueueModalBody').innerHTML = '';
  farmbotQueueModalId = null;
}

async function refreshFarmbotQueueModal(){
  const farmbotId = farmbotQueueModalId;
  if(!farmbotId) return;
  const body = document.getElementById('farmbotQueueModalBody');
  const hint = document.getElementById('farmbotQueueHint');
  const btn = document.getElementById('farmbotQueueNextBtn');
  let entries;
  try{
    entries = await fetch('/api/farmbots/' + farmbotId + '/jobs').then(r => r.json());
  } catch(e){
    body.innerHTML = '<div class="history-empty">Warteschlange konnte nicht geladen werden.</div>';
    return;
  }
  if(farmbotQueueModalId !== farmbotId) return; // Modal wurde inzwischen geschlossen/gewechselt
  btn.disabled = !(entries && entries.length);
  hint.textContent = (entries && entries.length) ? '' : 'Die Warteschlange ist leer.';
  if(!entries || entries.length === 0){
    body.innerHTML = '<div class="history-empty">Die Warteschlange ist leer.</div>';
    return;
  }
  // Aeltester (=naechster) Auftrag zuerst - siehe PrintQueueStore-Kommentar.
  // Pfeile fuer haendische Umsortierung (siehe moveFarmbotQueueEntry())
  // - wird beim naechsten Datei-Upload automatisch wieder ueberschrieben
  // (siehe Hinweistext unten und DashboardApp.add_farmbot_job()).
  body.innerHTML = entries.map((e, i) => {
    const thumb = e.has_image
      ? `<img class="history-thumb" src="/api/farmbots/${farmbotId}/jobs/${e.job_id}/thumbnail" alt="">`
      : `<div class="history-thumb-placeholder">${FILE_ICON}</div>`;
    const label = (i === 0) ? '<b>Naechster:</b> ' : '';
    const durText = formatDuration(e.duration_sec);
    const durHtml = durText ? ` &middot; Druckzeit ca. ${durText}` : ' &middot; Druckzeit unbekannt (wird ans Ende gestellt)';
    return `
      <div class="history-item queue-item">
        <div class="queue-order-btns">
          <button class="btn-mini" ${i === 0 ? 'disabled' : ''} title="Nach oben" onclick="moveFarmbotQueueEntry('${farmbotId}','${e.job_id}',-1)">&uarr;</button>
          <button class="btn-mini" ${i === entries.length - 1 ? 'disabled' : ''} title="Nach unten" onclick="moveFarmbotQueueEntry('${farmbotId}','${e.job_id}',1)">&darr;</button>
        </div>
        ${thumb}
        <div class="history-body">
          <div class="history-filename">${label}${escapeHtmlP(e.filename)}</div>
          <div class="history-date">In Warteschlange seit ${e.added_at}${durHtml}</div>
        </div>
        <div class="history-actions">
          <button class="btn-mini btn-delete" onclick="deleteFarmbotQueueEntry('${farmbotId}','${e.job_id}')">${t('btn_delete')}</button>
        </div>
      </div>`;
  }).join('');
}

// Haendische Umsortierung der FarmBot-Warteschlange, auf
// ausdruecklichen Nutzerwunsch - Aufbau identisch zu moveQueueEntry()
// (Warteschlange eines einzelnen Druckers). Die so gewaehlte Reihenfolge
// bleibt bestehen, bis der naechste Auftrag hinzugefuegt wird - DANACH
// sortiert DashboardApp.add_farmbot_job() automatisch wieder neu (siehe
// _reorder_farmbot_queue()), unveraendert wie seit v2.6.0.
async function moveFarmbotQueueEntry(farmbotId, jobId, direction){
  let entries;
  try{
    entries = await fetch('/api/farmbots/' + farmbotId + '/jobs').then(r => r.json());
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
    const res = await fetch('/api/farmbots/' + farmbotId + '/jobs/reorder', {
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
  await refreshFarmbotQueueModal();
}

async function deleteFarmbotQueueEntry(farmbotId, jobId){
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/jobs/' + jobId, { method:'DELETE' });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Warteschlangen-Eintrag konnte nicht geloescht werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Loeschen.', 'err');
    return;
  }
  await refreshFarmbotPanel();
  if(farmbotQueueModalId === farmbotId) await refreshFarmbotQueueModal();
}

// "Naechsten Druck starten" - zweistufig: pick_farmbot_job()
// (serverseitig OHNE Seiteneffekt) ermittelt Auftrag + Zieldrucker und
// meldet, ob eine Kamera-Bestaetigung "Druckraum frei" noetig ist (siehe
// DashboardApp.pick_farmbot_job() - nur wenn der Zieldrucker zuvor etwas
// fertig gedruckt hat); erst danach fuehrt farmbotDoAssign() die
// tatsaechliche Zuweisung/den Druckstart aus (assign_farmbot_job()).
let farmbotPendingPick = null;

async function farmbotStartNext(farmbotId, excludePrinterIds){
  let data;
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/pick', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ exclude_printer_ids: excludePrinterIds || [] })
    });
    data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Aktuell kein naechster Druck moeglich.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler.', 'err');
    return;
  }
  farmbotPendingPick = {
    farmbotId: farmbotId,
    jobId: data.job_id,
    printerId: data.printer_id,
    excludePrinterIds: (excludePrinterIds || []).slice(),
  };
  if(data.needs_bed_confirm){
    openFarmbotBedModal(data);
  } else {
    await farmbotDoAssign();
  }
}

// Kamera-Bestaetigung "Druckraum frei" - nur wenn der Zieldrucker
// zuvor etwas fertig gedruckt hat (siehe pick_farmbot_job()). "Anderer
// Drucker" wiederholt die Auswahl unter Ausschluss dieses Druckers.
function openFarmbotBedModal(data){
  document.getElementById('farmbotBedModalHint').textContent =
    `"${data.filename}" soll auf "${data.printer_name}" gedruckt werden - dieser Drucker hat zuvor bereits ` +
    `etwas fertig gedruckt. Bitte zunaechst den Druckraum leeren, dann bestaetigen - oder einen anderen ` +
    `Drucker waehlen lassen.`;
  const img = document.getElementById('farmbotBedCamImg');
  img.onerror = function(){ img.style.display = 'none'; };
  img.style.display = '';
  img.src = '/camera/' + data.printer_id + '?_=' + Date.now();
  document.getElementById('farmbotBedModal').classList.add('show');
}

function closeFarmbotBedModal(){
  const img = document.getElementById('farmbotBedCamImg');
  img.onerror = null;
  img.src = '';
  document.getElementById('farmbotBedModal').classList.remove('show');
}

async function farmbotBedOtherPrinter(){
  if(!farmbotPendingPick) return;
  const { farmbotId, printerId, excludePrinterIds } = farmbotPendingPick;
  farmbotPendingPick = null;
  closeFarmbotBedModal();
  await farmbotStartNext(farmbotId, excludePrinterIds.concat([printerId]));
}

async function farmbotBedConfirmFree(){
  closeFarmbotBedModal();
  await farmbotDoAssign();
}

async function farmbotDoAssign(){
  if(!farmbotPendingPick) return;
  const { farmbotId, jobId, printerId } = farmbotPendingPick;
  farmbotPendingPick = null;
  let data;
  try{
    const res = await fetch('/api/farmbots/' + farmbotId + '/assign', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ job_id: jobId, printer_id: printerId })
    });
    data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Starten des Druckauftrags.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Starten.', 'err');
    return;
  }
  if(data.mode === 'bambu'){
    // Zuordnung erfolgt bewusst HIER (nach Drucker-Auswahl UND
    // Bestaetigung der Verfuegbarkeit) - siehe assign_farmbot_job(). Der
    // bestehende AMS-Dialog kuemmert sich um den Rest (confirmAmsModal()
    // sendet an /api/printers/<id>/print/confirm, identisch zum manuellen
    // Drag&Drop-Upload).
    openAmsModal(data.printer_id, data);
  } else {
    showToast('Druck gestartet.', 'ok');
  }
  await refreshFarmbotPanel();
  if(farmbotQueueModalId === farmbotId) await refreshFarmbotQueueModal();
}

// FarmBot-Verwaltung im Einstellungen-Modus (Anlegen/Bearbeiten/
// Loeschen/Aktivieren) - Aufbau angelehnt an refreshCamerasManageList()/
// openCameraModal().
function refreshFarmbotManageList(farmbots){
  lastFarmbotList = farmbots;
  const el = document.getElementById('farmbotManageList');
  if(!farmbots.length){
    el.innerHTML = `<div class="hint-text">${t('empty_no_farmbots')}</div>`;
    return;
  }
  el.innerHTML = farmbots.map(fb => `
    <div class="manage-row">
      <div class="manage-info">
        ${escapeHtmlP(fb.display_name)}${fb.enabled ? '' : ` <span class="hint-text">(${t('farmbot_disabled_hint')})</span>`}
        <div class="manage-sub">
          ${fb.manufacturer === 'bambu' ? t('farmbot_sub_bambu', {family: (fb.bambu_family || '').toUpperCase()}) : t('farmbot_sub_ultimaker')}
          ${t('farmbot_manage_sub_suffix', {start: fb.work_start, end: fb.work_end, days: fb.max_queue_days})}
        </div>
      </div>
      <div class="manage-actions">
        <button class="btn-mini" onclick="toggleFarmbotEnabled('${fb.id}', ${!fb.enabled})">${fb.enabled ? t('btn_disable') : t('btn_enable')}</button>
        <button class="btn-mini" title="${t('btn_edit')}" onclick="startEditFarmbot('${fb.id}')">${t('btn_edit')}</button>
        <button class="btn-mini btn-delete" title="${t('btn_remove')}" onclick="deleteFarmbot('${fb.id}')">&times;</button>
      </div>
    </div>`).join('');
}

async function toggleFarmbotEnabled(farmbotId, newEnabled){
  const fb = lastFarmbotList.find(f => f.id === farmbotId);
  if(!fb) return;
  await saveFarmbotFields(farmbotId, Object.assign({}, fb, { enabled: newEnabled }));
}

let farmbotModalEditId = null;

function toggleFarmbotManufacturerFields(){
  const isUltimaker = document.getElementById('fb_manufacturer').value === 'ultimaker';
  document.getElementById('farmbotBambuFields').style.display = isUltimaker ? 'none' : '';
  document.getElementById('farmbotUltimakerHint').style.display = isUltimaker ? '' : 'none';
}

function openAddFarmbotModal(){
  farmbotModalEditId = null;
  document.getElementById('farmbotModalTitle').textContent = 'FarmBot hinzufuegen';
  document.getElementById('farmbotModalError').style.display = 'none';
  document.getElementById('fb_name_suffix').value = '';
  document.getElementById('fb_enabled').checked = true;
  document.getElementById('fb_manufacturer').value = 'bambu';
  document.getElementById('fb_bambu_family').value = 'x1';
  document.getElementById('fb_work_start').value = '08:00';
  document.getElementById('fb_work_end').value = '18:00';
  document.getElementById('fb_max_queue_days').value = '3';
  toggleFarmbotManufacturerFields();
  document.getElementById('farmbotModal').classList.add('show');
}

function startEditFarmbot(farmbotId){
  const fb = lastFarmbotList.find(f => f.id === farmbotId);
  if(!fb) return;
  farmbotModalEditId = farmbotId;
  document.getElementById('farmbotModalTitle').textContent = 'FarmBot bearbeiten';
  document.getElementById('farmbotModalError').style.display = 'none';
  document.getElementById('fb_name_suffix').value = fb.name_suffix || '';
  document.getElementById('fb_enabled').checked = !!fb.enabled;
  document.getElementById('fb_manufacturer').value = fb.manufacturer;
  document.getElementById('fb_bambu_family').value = fb.bambu_family || 'x1';
  document.getElementById('fb_work_start').value = fb.work_start;
  document.getElementById('fb_work_end').value = fb.work_end;
  document.getElementById('fb_max_queue_days').value = fb.max_queue_days;
  toggleFarmbotManufacturerFields();
  document.getElementById('farmbotModal').classList.add('show');
}

function closeFarmbotModal(){
  document.getElementById('farmbotModal').classList.remove('show');
  farmbotModalEditId = null;
}

function collectFarmbotModalFields(){
  return {
    name_suffix: document.getElementById('fb_name_suffix').value.trim(),
    enabled: document.getElementById('fb_enabled').checked,
    manufacturer: document.getElementById('fb_manufacturer').value,
    bambu_family: document.getElementById('fb_bambu_family').value,
    work_start: document.getElementById('fb_work_start').value.trim(),
    work_end: document.getElementById('fb_work_end').value.trim(),
    max_queue_days: document.getElementById('fb_max_queue_days').value.trim(),
  };
}

async function submitFarmbotModal(){
  const data = collectFarmbotModalFields();
  const errBox = document.getElementById('farmbotModalError');
  errBox.style.display = 'none';
  const isEdit = !!farmbotModalEditId;
  let res, resData;
  try{
    res = await fetch(isEdit ? '/api/farmbots/' + farmbotModalEditId : '/api/farmbots', {
      method: isEdit ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data)
    });
    resData = await res.json().catch(() => ({}));
  } catch(e){
    errBox.textContent = 'Netzwerkfehler beim Speichern.';
    errBox.style.display = 'block';
    return;
  }
  if(!res.ok){
    errBox.textContent = resData.error || 'FarmBot konnte nicht gespeichert werden.';
    errBox.style.display = 'block';
    return;
  }
  closeFarmbotModal();
  showToast('Gespeichert.', 'ok');
  refreshSettingsPanel();
}

async function saveFarmbotFields(farmbotId, data){
  try{
    const res = await fetch('/api/farmbots/' + farmbotId, {
      method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data)
    });
    if(!res.ok){
      const resData = await res.json().catch(() => ({}));
      showToast(resData.error || 'Aenderung konnte nicht gespeichert werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Speichern.', 'err');
    return;
  }
  refreshSettingsPanel();
}

async function deleteFarmbot(farmbotId){
  try{
    const res = await fetch('/api/farmbots/' + farmbotId, { method:'DELETE' });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'FarmBot konnte nicht entfernt werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Entfernen.', 'err');
    return;
  }
  showToast('FarmBot entfernt.', 'ok');
  refreshSettingsPanel();
}
