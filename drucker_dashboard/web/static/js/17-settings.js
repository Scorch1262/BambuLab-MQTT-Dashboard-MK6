
function enterSettingsMode(){
  checkUpdateSilent();
  startLogPolling();
  settingsMode = true;
  document.getElementById('operatorControls').style.display = 'none';
  document.getElementById('settingsModeControls').style.display = 'flex';
  document.getElementById('printerList').style.display = 'none';
  // FarmBot-Feld(er) gehoeren zum Bedien-Modus, nicht zur
  // Einstellungen-Verwaltung (dafuer gibt es den eigenen Abschnitt
  // "FarmBot" im Einstellungen-Modus) - siehe #farmbotPanel.
  document.getElementById('farmbotPanel').style.display = 'none';
  document.getElementById('settingsPanel').style.display = 'block';
  refreshSettingsPanel();
}
function exitSettingsMode(){
  stopLogPolling();
  settingsMode = false;
  document.getElementById('operatorControls').style.display = 'flex';
  document.getElementById('settingsModeControls').style.display = 'none';
  document.getElementById('printerList').style.display = '';
  document.getElementById('farmbotPanel').style.display = '';
  document.getElementById('settingsPanel').style.display = 'none';
  refresh();
}

async function refreshSettingsPanel(){
  let printers, groups, cams, settings;
  try{
    [printers, groups, cams, settings] = await Promise.all([
      fetch('/api/status').then(r => r.json()),
      fetch('/api/groups').then(r => r.json()),
      fetch('/api/rtsp-cameras').then(r => r.json()),
      fetch('/api/settings').then(r => r.json()),
    ]);
  } catch(e){
    showToast('Einstellungen konnten nicht geladen werden.', 'err');
    return;
  }
  lastPrinterList = printers;
  lastGroupList = groups;
  refreshPrinterManageList(printers, groups);
  refreshGlobalQueueSection();
  refreshGroupsManageList(groups);
  refreshCamerasManageList(cams, groups);
  // FarmBot-Verwaltung - eigener Abruf, unabhaengig von den
  // obigen Listen (siehe refreshFarmbotManageList()).
  fetch('/api/farmbots').then(r => r.json()).then(refreshFarmbotManageList)
    .catch(() => showToast('FarmBot-Liste konnte nicht geladen werden.', 'err'));
  // MQTT-Bereich jetzt inline statt in einem eigenen Modal - wird
  // hier wie die anderen Verwaltungslisten mit aktualisiert (lastGroupList
  // ist zu diesem Zeitpunkt bereits befuellt, siehe renderMqttExtrasList()
  // fuer die dortige Raum-Zuweisung eigenstaendiger Eintraege).
  refreshMqttSettingsSection();
  pfsRefresh();
  loadCostSettings();
  const flcId = document.getElementById('flcClientId');
  if(flcId && settings.formlabs_cloud){
    flcId.value = settings.formlabs_cloud.client_id || '';
    document.getElementById('flcSecret').placeholder = settings.formlabs_cloud.has_secret ? '\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022' : '';
  }
  const histInput = document.getElementById('historyMaxJobsInput');
  histInput.value = (settings.history_max_jobs === null || settings.history_max_jobs === undefined)
    ? '' : settings.history_max_jobs;
  // Sprachauswahl im Einstellungsbereich immer passend zur
  // aktuell aktiven Sprache anzeigen (falls z. B. ueber eine andere
  // Sitzung/Geraet geaendert).
  if(settings.language && settings.language !== currentLang){
    currentLang = settings.language;
    applyTranslations();
  }
  populateLanguageSelect();
  storageRefresh();
}

function refreshPrinterManageList(printers, groups){
  const el = document.getElementById('printerManageList');
  if(!printers.length){
    el.innerHTML = `<div class="hint-text">${t('empty_no_printers')}</div>`;
    return;
  }
  const sorted = printers.slice().sort((a,b) => (a.order||0) - (b.order||0));
  const groupOptions = currentGroupId => groups.map(gr =>
    `<option value="${gr.id}" ${currentGroupId === gr.id ? 'selected' : ''}>${escapeHtmlP(gr.name)}</option>`).join('');
  el.innerHTML = sorted.map((p, i) => `
    <div class="manage-row">
      <div class="queue-order-btns">
        <button class="btn-mini" ${i === 0 ? 'disabled' : ''} title="Nach oben" onclick="movePrinterOrder('${p.id}',-1)">&uarr;</button>
        <button class="btn-mini" ${i === sorted.length - 1 ? 'disabled' : ''} title="Nach unten" onclick="movePrinterOrder('${p.id}',1)">&darr;</button>
      </div>
      <div class="manage-info">
        ${escapeHtmlP(p.name)}
        <div class="manage-sub">${p.ip} &middot; ${escapeHtmlP(p.type)}</div>
      </div>
      <div class="manage-actions">
        <select onchange="assignPrinterGroup('${p.id}', this.value)">
          <option value="">Kein Raum</option>
          ${groupOptions(p.group_id)}
        </select>
        <button class="btn-mini" title="${t('btn_edit')}" onclick="openEditModal('${p.id}')">${t('btn_edit')}</button>
        <button class="btn-mini btn-delete" title="${t('btn_remove')}" onclick="deletePrinter('${p.id}')">&times;</button>
      </div>
    </div>`).join('');
}

async function movePrinterOrder(printerId, direction){
  const ids = lastPrinterList.slice().sort((a,b) => (a.order||0) - (b.order||0)).map(p => p.id);
  const idx = ids.indexOf(printerId);
  const newIdx = idx + direction;
  if(idx < 0 || newIdx < 0 || newIdx >= ids.length) return;
  [ids[idx], ids[newIdx]] = [ids[newIdx], ids[idx]];
  try{
    const res = await fetch('/api/printers/reorder', {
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
  refreshSettingsPanel();
}

async function assignPrinterGroup(printerId, groupId){
  try{
    const res = await fetch('/api/printers/' + printerId + '/group', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({group_id: groupId || null})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Raum konnte nicht zugewiesen werden.', 'err');
    }
  } catch(e){
    showToast('Netzwerkfehler bei der Raum-Zuweisung.', 'err');
  }
  refreshSettingsPanel();
}

function refreshGroupsManageList(groups){
  const el = document.getElementById('groupsManageList');
  if(!groups.length){
    el.innerHTML = '<div class="hint-text">Noch keine Raeume angelegt.</div>';
    return;
  }
  const sorted = groups.slice().sort((a,b) => (a.order||0) - (b.order||0));
  el.innerHTML = sorted.map((g, i) => `
    <div class="manage-row">
      <div class="queue-order-btns">
        <button class="btn-mini" ${i === 0 ? 'disabled' : ''} title="Nach oben" onclick="moveGroupOrder('${g.id}',-1)">&uarr;</button>
        <button class="btn-mini" ${i === sorted.length - 1 ? 'disabled' : ''} title="Nach unten" onclick="moveGroupOrder('${g.id}',1)">&darr;</button>
      </div>
      <div class="manage-info">${escapeHtmlP(g.name)}</div>
      <div class="manage-actions">
        <button class="btn-mini" title="Umbenennen" onclick="renameGroup('${g.id}')">Umbenennen</button>
        <button class="btn-mini btn-delete" title="${t('btn_remove')}" onclick="deleteGroup('${g.id}')">&times;</button>
      </div>
    </div>`).join('');
}

async function createGroup(){
  const input = document.getElementById('newGroupName');
  const name = input.value.trim();
  if(!name){ showToast('Bitte einen Namen fuer den Raum eingeben.', 'err'); return; }
  try{
    const res = await fetch('/api/groups', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Raum konnte nicht angelegt werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Anlegen des Raums.', 'err');
    return;
  }
  input.value = '';
  refreshSettingsPanel();
}

async function renameGroup(groupId){
  const current = lastGroupList.find(g => g.id === groupId);
  const name = window.prompt('Neuer Name fuer den Raum:', current ? current.name : '');
  if(name === null) return;
  const trimmed = name.trim();
  if(!trimmed) return;
  try{
    const res = await fetch('/api/groups/' + groupId, {
      method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name: trimmed})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Raum konnte nicht umbenannt werden.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Umbenennen.', 'err');
    return;
  }
  refreshSettingsPanel();
}

async function deleteGroup(groupId){
  if(!window.confirm('Diesen Raum wirklich entfernen? Zugewiesene Drucker werden NICHT geloescht, ' +
                      'nur die Raum-Zuordnung wird entfernt (erscheinen danach unter "Ohne Raum").')) return;
  try{
    await fetch('/api/groups/' + groupId, { method:'DELETE' });
  } catch(e){
    showToast('Netzwerkfehler beim Entfernen des Raums.', 'err');
  }
  refreshSettingsPanel();
}

async function moveGroupOrder(groupId, direction){
  const ids = lastGroupList.slice().sort((a,b) => (a.order||0) - (b.order||0)).map(g => g.id);
  const idx = ids.indexOf(groupId);
  const newIdx = idx + direction;
  if(idx < 0 || newIdx < 0 || newIdx >= ids.length) return;
  [ids[idx], ids[newIdx]] = [ids[newIdx], ids[idx]];
  try{
    const res = await fetch('/api/groups/reorder', {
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
  refreshSettingsPanel();
}

function refreshCamerasManageList(cams, groups){
  lastCamsList = cams;
  const el = document.getElementById('camerasManageList');
  if(!cams.length){
    el.innerHTML = '<div class="hint-text">Noch keine externen Kameras hinterlegt.</div>';
    return;
  }
  const groupOptions = currentGroupId => groups.map(gr =>
    `<option value="${gr.id}" ${currentGroupId === gr.id ? 'selected' : ''}>${escapeHtmlP(gr.name)}</option>`).join('');
  el.innerHTML = cams.slice().sort((a,b) => (a.order||0) - (b.order||0)).map(c => `
    <div class="manage-row">
      <div class="manage-info">
        ${escapeHtmlP(c.name)}
        <div class="manage-sub">${escapeHtmlP(c.url)}${c.username ? ' &middot; Anmeldung hinterlegt' : ''}</div>
      </div>
      <div class="manage-actions">
        <select onchange="assignCameraGroup('${c.id}', this.value)">
          <option value="">Kein Raum</option>
          ${groupOptions(c.group_id)}
        </select>
        <button class="btn-mini" title="${t('btn_show')}" onclick="openExternalCam('${c.id}')">${t('btn_show')}</button>
        <button class="btn-mini" title="${t('btn_edit')}" onclick="openCameraModal('${c.id}')">${t('btn_edit')}</button>
        <button class="btn-mini btn-delete" title="${t('btn_remove')}" onclick="deleteRtspCamera('${c.id}')">&times;</button>
      </div>
    </div>`).join('');
}

async function assignCameraGroup(camId, groupId){
  try{
    const res = await fetch('/api/rtsp-cameras/' + camId + '/group', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({group_id: groupId || null})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Raum konnte nicht zugewiesen werden.', 'err');
    }
  } catch(e){
    showToast('Netzwerkfehler bei der Raum-Zuweisung.', 'err');
  }
  refreshSettingsPanel();
}

// EIN Modal fuer Anlegen UND Bearbeiten einer externen RTSP-
// Kamera (statt der vorherigen window.prompt()-Kette) - noetig, weil seit
// v2.4.0 zusaetzlich Benutzername/Passwort UND eine Raum-Auswahl erfasst
// werden sollen, was per prompt() nicht mehr vernuenftig bedienbar waere.
// camId gesetzt = Bearbeiten (Felder vorausgefuellt aus lastCamsList),
// sonst Anlegen.
let cameraModalEditId = null;

function openCameraModal(camId){
  cameraModalEditId = camId || null;
  const cam = camId ? lastCamsList.find(c => c.id === camId) : null;
  document.getElementById('cameraModalTitle').textContent = cam ? 'Kamera bearbeiten' : 'Kamera hinzufuegen';
  document.getElementById('cameraModalError').style.display = 'none';
  document.getElementById('cam_name').value = cam ? cam.name : '';
  document.getElementById('cam_url').value = cam ? cam.url : '';
  document.getElementById('cam_username').value = cam ? (cam.username || '') : '';
  document.getElementById('cam_password').value = cam ? (cam.password || '') : '';
  const groupSelect = document.getElementById('cam_group');
  groupSelect.innerHTML = '<option value="">Kein Raum</option>' +
    lastGroupList.map(g => `<option value="${g.id}" ${cam && cam.group_id === g.id ? 'selected' : ''}>${escapeHtmlP(g.name)}</option>`).join('');
  document.getElementById('cameraModal').classList.add('show');
}
function closeCameraModal(){
  document.getElementById('cameraModal').classList.remove('show');
  cameraModalEditId = null;
}

async function submitCameraModal(){
  const name = document.getElementById('cam_name').value.trim();
  const url = document.getElementById('cam_url').value.trim();
  const username = document.getElementById('cam_username').value.trim();
  const password = document.getElementById('cam_password').value;
  const groupId = document.getElementById('cam_group').value;
  const errBox = document.getElementById('cameraModalError');
  errBox.style.display = 'none';
  if(!name || !url){
    errBox.textContent = 'Name und RTSP(S)-URL sind Pflichtfelder.';
    errBox.style.display = 'block';
    return;
  }
  const isEdit = !!cameraModalEditId;
  // Beim Anlegen nimmt POST /api/rtsp-cameras group_id direkt
  // entgegen (ein Request genuegt); PUT (Bearbeiten) aendert die Raum-
  // Zuordnung bewusst NICHT mit, um ein versehentliches Leeren beim
  // Weglassen des Felds auszuschliessen - dafuer dort die eigene Route
  // (wie bei Druckern/assignPrinterGroup), daher der zweite Aufruf unten.
  const body = isEdit ? { name, url, username, password } : { name, url, username, password, group_id: groupId || null };
  const endpoint = isEdit ? '/api/rtsp-cameras/' + cameraModalEditId : '/api/rtsp-cameras';
  let res, data;
  try{
    res = await fetch(endpoint, {
      method: isEdit ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
    });
    data = await res.json().catch(() => ({}));
  } catch(e){
    errBox.textContent = 'Netzwerkfehler beim Speichern der Kamera.';
    errBox.style.display = 'block';
    return;
  }
  if(!res.ok){
    errBox.textContent = data.error || 'Kamera konnte nicht gespeichert werden.';
    errBox.style.display = 'block';
    return;
  }
  if(isEdit){
    await fetch('/api/rtsp-cameras/' + cameraModalEditId + '/group', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({group_id: groupId || null})
    });
  }
  closeCameraModal();
  refreshSettingsPanel();
}

async function deleteRtspCamera(camId){
  if(!window.confirm('Diese Kamera wirklich entfernen?')) return;
  try{
    await fetch('/api/rtsp-cameras/' + camId, { method:'DELETE' });
  } catch(e){
    showToast('Netzwerkfehler beim Entfernen der Kamera.', 'err');
  }
  refreshSettingsPanel();
}

// PreFormServer-Verwaltung (Einstellungen)
function pfsRender(d){
  const el = document.getElementById('pfsStatus');
  if(!el) return;
  const names = {stopped:'pfs_st_stopped', starting:'pfs_st_starting', ready:'pfs_st_ready', error:'pfs_st_error', external:'pfs_st_external'};
  let txt = t(names[d.state] || 'pfs_st_stopped');
  if(d.message) txt += ' - ' + d.message;
  if(d.state === 'stopped' || d.state === 'error'){
    txt += ' ' + (d.exe_found ? t('pfs_found') + ' ' + d.exe_found : (d.docker ? t('pfs_docker') : t('pfs_none')));
  }
  el.textContent = txt;
  const cb = document.getElementById('pfsEnabled');
  if(cb && !el.dataset.init){ cb.checked = !!d.enabled; document.getElementById('pfsExe').value = d.exe || ''; el.dataset.init = '1'; }
}
async function pfsRefresh(){
  try{ pfsRender(await (await fetch('/api/preformserver')).json()); } catch(e){}
}
async function pfsSave(){
  const res = await fetch('/api/preformserver', {method:'PUT', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({enabled: document.getElementById('pfsEnabled').checked, exe: document.getElementById('pfsExe').value})});
  if(res.ok){ showToast(t('pfs_saved'), 'ok'); pfsRender(await res.json()); }
}
async function pfsAction(a){
  await pfsSave();
  const res = await fetch('/api/preformserver/' + a, {method:'POST'});
  if(res.ok) pfsRender(await res.json());
  if(a === 'start'){ for(let i = 0; i < 20; i++){ await new Promise(r => setTimeout(r, 1500)); await pfsRefresh(); const s = document.getElementById('pfsStatus'); if(!s || !/\.\.\./.test(s.textContent)) break; } }
}

// Formlabs-Cloud-Zugangsdaten speichern und per Abruf testen
async function saveFormlabsCloud(){
  const out = document.getElementById('flcResult');
  out.textContent = '...';
  try{
    const res = await fetch('/api/formlabs-cloud', {
      method:'PUT', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({client_id: document.getElementById('flcClientId').value,
                            client_secret: document.getElementById('flcSecret').value})
    });
    if(!res.ok){ out.textContent = t('flc_failed'); return; }
    document.getElementById('flcSecret').value = '';
    const cfg = await res.json();
    if(!cfg.client_id){ out.textContent = ''; showToast(t('flc_off'), 'ok'); return; }
    const tr = await fetch('/api/formlabs-cloud/test', {method:'POST'});
    const d = await tr.json().catch(() => ({}));
    if(!tr.ok){ out.textContent = d.error || t('flc_failed'); return; }
    const list = (d.printers || []).map(p => (p.alias || '-') + ' (' + (p.serial || '-') + (p.status ? ', ' + p.status : '') + ')');
    out.textContent = list.length ? (t('flc_ok') + ' ' + list.join('; ')) : t('flc_none');
  } catch(e){ out.textContent = t('flc_failed'); }
}

async function saveHistorySettings(){
  const raw = document.getElementById('historyMaxJobsInput').value.trim();
  let value = null;
  if(raw !== ''){
    const n = parseInt(raw, 10);
    if(isNaN(n) || n < 0){
      showToast("Bitte eine positive ganze Zahl oder leer lassen (unbegrenzt).", 'err');
      return;
    }
    value = n;
  }
  try{
    const res = await fetch('/api/settings', {
      method:'PUT', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({history_max_jobs: value})
    });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Einstellung konnte nicht gespeichert werden.', 'err');
      return;
    }
    showToast('Einstellung gespeichert.', 'ok');
  } catch(e){
    showToast('Netzwerkfehler beim Speichern.', 'err');
  }
}

// Gesamte Konfiguration und alle Daten als Zip herunterladen
async function backupDownload(){
  const btn = document.getElementById('backupBtn');
  const text = document.getElementById('backupStatusText');
  btn.disabled = true;
  text.textContent = t('backup_checking');
  try{
    const res = await fetch('/api/backup');
    const info = await res.json();
    if(!res.ok || !info.ok){
      text.textContent = t(info.reason === 'storage' ? 'backup_no_storage' : info.reason === 'moving' ? 'backup_moving' : 'backup_failed');
      return;
    }
    text.textContent = t('backup_started', {n: info.files, s: formatBytes(info.bytes)});
    const link = document.createElement('a');
    link.href = '/api/backup/download';
    link.download = '';
    document.body.appendChild(link);
    link.click();
    link.remove();
  }catch(e){
    text.textContent = t('backup_failed');
  }finally{
    btn.disabled = false;
  }
}

// Sicherung wieder einspielen: Zip hochladen, der Server startet danach neu
async function restoreUpload(input){
  const file = input.files[0];
  input.value = '';
  if(!file || !confirm(t('restore_confirm', {f: file.name}))) return;
  const btn = document.getElementById('restoreBtn');
  const text = document.getElementById('backupStatusText');
  btn.disabled = true;
  text.textContent = t('restore_uploading');
  try{
    const version = await fetch('/api/version', {cache:'no-store'}).then(r => r.json());
    const res = await fetch('/api/backup/restore', {method:'POST', headers:{'Content-Type':'application/zip'}, body:file});
    const data = await res.json();
    if(!res.ok){
      const known = ['not_zip', 'not_backup', 'newer', 'no_space', 'storage', 'moving', 'busy'];
      text.textContent = t('restore_err_' + (known.includes(data.error) ? data.error : 'failed'));
      btn.disabled = false;
      return;
    }
    text.textContent = t('restore_restarting');
    waitForRestart(version.boot, btn, text);
  }catch(e){
    text.textContent = t('restore_err_failed');
    btn.disabled = false;
  }
}
