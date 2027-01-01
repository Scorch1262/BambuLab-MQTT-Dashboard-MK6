
function renderOctoPrintCard(p){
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
          <span class="type-badge">OctoPrint</span>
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
          <div class="temps">
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
          ${p.error ? `<div class="error-hint">${p.error}</div>` : ''}
        </div>
        <div>
          <div class="field-label">${t('prusa_send')}</div>
          ${gcodeDropZone(p)}
          <div class="hint-text" style="margin-top:8px;">${t('hint_octoprint_no_chamber')}</div>
        </div>
      </div>
      ${renderPower(p.id)}
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

function renderCrealityCard(p){
  const online = p.connected;
  const pct = p.progress || 0;
  const label = CREALITY_LABELS[p.type] || LAN_LABELS[p.type] || 'Creality (Klipper)';
  const remMin = formatRemaining(p.remaining_min);
  const hasChamber = (p.chamber_temp !== undefined && p.chamber_temp !== null);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${online ? 'online' : ''}"></span>
          <span class="name">${escapeHtmlP(p.name)}</span>
          <span class="ip">${escapeHtmlP(p.ip)}</span>
          <span class="type-badge">${label}</span>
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
          <div class="temps">
            ${hasChamber ? tempChip(p.id, 'chamber', 'Kammer', p.chamber_temp, p.chamber_target_temp) : ''}
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
          ${p.error ? `<div class="error-hint">${escapeHtmlP(p.error)}</div>` : ''}
        </div>
        <div>
          <div class="field-label">${t('prusa_send')}</div>
          ${gcodeDropZone(p)}
          ${p.type.startsWith('creality') ? `<div class="hint-text" style="margin-top:8px;">${t('hint_creality_chamber')}</div>` : ''}
          ${p.ams && p.ams.length ? `<div class="ams-title" style="margin-top:14px;">${t('ams_filament_title')}</div>
          ${renderAms(p.id, p.ams, p.ams_units)}` : ''}
        </div>
      </div>
      ${renderPower(p.id)}
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

function renderPrusaCard(p){
  const pct = p.progress || 0;
  const rem = formatRemaining(p.remaining_min);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${p.connected ? 'online' : ''}"></span>
          <span class="name">${escapeHtmlP(p.name)}</span>
          <span class="ip">${escapeHtmlP(p.ip)}</span>
          <span class="type-badge">${PRUSA_LABELS[p.type]}</span>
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
          <div class="field-label">${t('field_current_file')}</div>
          <div class="file-name">${escapeHtmlP(p.file_name || '-')} ${rem ? ' &middot; ' + rem : ''}</div>
          <div class="field-label">Fortschritt</div>
          <div class="progress-row">
            ${progressThumb(p)}
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
            <div class="progress-pct">${pct}%</div>
            ${abortButtonHtml(p)}
          </div>
          <div class="field-label">Temperaturen</div>
          <div class="temps">
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
          ${p.error ? `<div class="error-hint">${escapeHtmlP(p.error)}</div>` : ''}
        </div>
        <div>
          <div class="field-label">${t('prusa_send')}</div>
          ${gcodeDropZone(p)}
        </div>
      </div>
      ${renderPower(p.id)}
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

// Upload-Feld fuer alle Drucker, die G-Code annehmen
const GCODE_TYPES_JS = ['ultimaker','octoprint'].concat(CREALITY_TYPES, PRUSA_TYPES, LAN_TYPES);
function gcodeExts(type){
  if(type === 'prusa_sl1') return ['.sl1','.sl1s'];
  if(type === 'prusa_other') return ['.gcode','.bgcode','.sl1','.sl1s'];
  if(PRUSA_TYPES.includes(type)) return ['.gcode','.bgcode'];
  if(type === 'makerbot') return ['.makerbot'];
  if(type === 'flashforge') return ['.gcode','.gx'];
  return ['.gcode'];
}
function gcodeExtError(type){
  const exts = gcodeExts(type);
  return exts.length === 1 && exts[0] === '.gcode' ? t('gcode_drop') : t('file_drop_ext').replace('{ext}', exts.join(' / '));
}
function gcodeDropZone(p){
  return `<div class="drop-zone" id="dz-${p.id}" ondragover="dzDragOver(event)" ondragleave="dzDragLeave(event)"
       ondrop="dzDropUltimaker(event,'${p.id}')">${gcodeExtError(p.type)}
      <div class="dz-hint"><span>${t('dz_or')}</span>
        <label class="btn-mini file-btn"><span>${t('dz_choose_file')}</span>
          <input type="file" accept="${gcodeExts(p.type).join(',')}" style="display:none" onchange="gcodeChoose('${p.id}', this)">
        </label></div>
    </div>`;
}
async function gcodeChoose(printerId, input){
  const file = input.files && input.files[0];
  if(file) await gcodeSend(printerId, file, false);
  input.value = '';
}

function renderUltimakerCard(p){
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
          <span class="type-badge">Ultimaker</span>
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
          <div class="temps">
            ${tempChip(p.id, 'nozzle', 'Duese', p.nozzle_temp, p.nozzle_target_temp)}
            ${tempChip(p.id, 'bed', 'Bett', p.bed_temp, p.bed_target_temp)}
            ${extraTempChips(p.id, p.extras)}
          </div>
          ${p.error ? `<div class="error-hint">${p.error}</div>` : ''}
        </div>
        <div>
          <div class="field-label">Druckauftrag senden</div>
          ${renderUltimakerDropZone(p.id, !!p.ultimaker_paired)}
          <div class="hint-text" style="margin-top:8px;">${t('hint_ultimaker_no_chamber')}</div>
        </div>
      </div>
      ${renderPower(p.id)}
      ${renderExtras(p.id, p.extras)}
    </div>`;
}

function renderUltimakerDropZone(printerId, paired){
  if(!paired){
    return `
      <div class="drop-zone dz-disabled">
        Kopplung mit dem Drucker erforderlich, bevor Druckauftraege
        gesendet werden koennen.
        <div class="dz-hint">
          <button type="button" class="btn-mini" onclick="pairUltimaker('${printerId}')">Jetzt koppeln</button>
        </div>
      </div>`;
  }
  return `
    <div class="drop-zone" id="dz-${printerId}"
         ondragover="dzDragOver(event)"
         ondragleave="dzDragLeave(event)"
         ondrop="dzDropUltimaker(event,'${printerId}')">
      Fertig gesclicte .gcode-Datei hier ablegen zum Drucken
      <div class="dz-hint">${t('dz_hint_cura_export')}</div>
    </div>`;
}

async function pairUltimaker(printerId){
  showToast('Kopplungsanfrage gesendet - bitte am Drucker-Display bestaetigen...', 'ok');
  try{
    const res = await fetch('/api/printers/' + printerId + '/ultimaker/pair/start', { method: 'POST' });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Kopplungsanfrage fehlgeschlagen.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler bei der Kopplungsanfrage.', 'err');
    return;
  }

  // Server-seitiges Zeitlimit liegt bei 120s - hier etwas grosszuegiger,
  // damit ein knapp verpasster letzter Poll nicht faelschlich als
  // Netzwerkfehler statt als Ablauf gemeldet wird.
  const deadline = Date.now() + 130000;
  while(Date.now() < deadline){
    await new Promise(r => setTimeout(r, 2000));
    try{
      const res = await fetch('/api/printers/' + printerId + '/ultimaker/pair/status');
      const data = await res.json();
      if(!res.ok){
        showToast(data.error || 'Kopplung fehlgeschlagen.', 'err');
        return;
      }
      if(data.status === 'authorized'){
        showToast('Kopplung erfolgreich - Druckauftraege koennen jetzt gesendet werden.', 'ok');
        refresh();
        return;
      }
      if(data.status === 'unauthorized'){
        showToast('Kopplung am Drucker-Display abgelehnt.', 'err');
        return;
      }
      // status === 'pending' -> weiter warten
    } catch(e){
      showToast('Netzwerkfehler beim Pruefen der Kopplung.', 'err');
      return;
    }
  }
  showToast('Kopplung abgelaufen (keine Bestaetigung am Display) - bitte erneut versuchen.', 'err');
}

async function dzDropUltimaker(ev, printerId){
  ev.preventDefault();
  ev.currentTarget.classList.remove('dragover');
  const files = ev.dataTransfer.files;
  if(files && files.length) await gcodeSend(printerId, files[0], false);
}

async function gcodeSend(printerId, file, force){
  const p = lastPrinterList.find(x => x.id === printerId) || (FARM.status || {})[printerId] || {};
  const type = p.type || 'ultimaker';
  if(!gcodeExts(type).some(x => file.name.toLowerCase().endsWith(x))){
    showToast(gcodeExtError(type), 'err');
    return;
  }
  const zone = document.getElementById('dz-' + printerId) || document.createElement('div');
  zone.classList.add('uploading');
  const form = new FormData();
  form.append('file', file);
  if(force) form.append('force', '1');
  let jobId = null;
  try{
    const res = await fetch('/api/printers/' + printerId + '/file/print', { method: 'POST', body: form });
    const data = await res.json();
    if(res.status === 409 && data.code === 'printer_mismatch'){
      showMismatchPopup(data, file, printerId, 'gprint');
      zone.classList.remove('uploading');
      return;
    }
    if(!res.ok){
      showToast(data.error || 'Fehler beim Senden des Druckauftrags.', 'err');
      zone.classList.remove('uploading');
      return;
    }
    // Drucker war beschaeftigt - Datei wurde automatisch in
    // die Warteschlange gelegt, statt sofort gedruckt zu werden.
    if(data.mode === 'queued'){
      showToast(queuedToastText(data, 'Datei'), 'ok');
      zone.classList.remove('uploading');
      refresh();
      return;
    }
    jobId = data.job_id;
  } catch(e){
    showToast('Netzwerkfehler beim Hochladen.', 'err');
    zone.classList.remove('uploading');
    return;
  }
  await pollUltimakerProgress(printerId, jobId, zone);
}

async function pollUltimakerProgress(printerId, jobId, zone){
  while(true){
    await new Promise(r => setTimeout(r, 400));
    let data;
    try{
      const res = await fetch('/api/printers/' + printerId + '/print/progress/' + jobId);
      if(!res.ok) break;
      data = await res.json();
    } catch(e){
      break;
    }
    if(data.phase === 'error'){
      showToast(data.error || 'Fehler beim Senden des Druckauftrags.', 'err');
      break;
    }
    if(data.phase === 'done'){
      showToast('Druckauftrag gesendet.', 'ok');
      break;
    }
  }
  zone.classList.remove('uploading');
}

function renderFormlabsCard(p){
  const online = p.connected;
  const pct = p.progress || 0;
  const labels = FL_LABELS[p.type] || FL_LABELS.formlabs;
  // Formlabs hat (anders als Bambu/OctoPrint/Creality/Ultimaker)
  // von Haus aus KEINE eigene Temperaturen-Zeile - wird nur eingeblendet,
  // wenn tatsaechlich mindestens ein MQTT-Extra-Sensor mit "display":
  // "temperature"/"humidity" an diesem Drucker haengt (sonst leere
  // Ueberschrift ohne Inhalt).
  const extraTemps = extraTempChips(p.id, p.extras);
  return `
    <div class="printer-card">
      <div class="card-head">
        <div>
          <span class="status-dot ${online ? 'online' : ''}"></span>
          <span class="name">${escapeHtmlP(p.name)}</span>
          <span class="ip">${p.ip}</span>
          <span class="type-badge">${labels.badge}</span>
        </div>
        <div class="head-right">
          <span class="state-badge ${stateClass(p.device_status)}">${escapeHtmlP(p.device_status || 'UNKNOWN')}</span>
          <div class="hist-icon" title="${t('tooltip_history')}" onclick="openHistoryModal('${p.id}')">${HIST_ICON}</div>
          <button type="button" class="maint-btn" title="${t('btn_maint_title')}" onclick="openLogFor('${p.id}')"><span class="emo">&#128295;</span> ${t('btn_maint')}</button>
        </div>
      </div>
      <div class="card-body single-col">
        <div>
          <div class="field-label">${labels.file}</div>
          <div class="file-name">${escapeHtmlP(p.file_name || '-')}</div>

          <div class="field-label">Fortschritt</div>
          <div class="progress-row">
            ${progressThumb(p)}
            <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
            <div class="progress-pct">${pct}%</div>
          </div>

          ${(p.remaining_min !== undefined && p.remaining_min !== null) ? `<div class="hint-text">${formatRemaining(p.remaining_min)}</div>` : ''}

          ${labels.showMaterial ? `
          <div class="field-label">Geladenes Harz / Material</div>
          <div class="file-name">${p.material || '-'}</div>
          ` : ''}

          ${extraTemps ? `
          <div class="field-label">Temperaturen</div>
          <div class="temps">${extraTemps}</div>
          ` : ''}

          ${p.error ? `<div class="error-hint">${p.error}</div>` : ''}
        </div>
      </div>
      ${renderPower(p.id)}
      ${renderExtras(p.id, p.extras)}
    </div>`;
}
