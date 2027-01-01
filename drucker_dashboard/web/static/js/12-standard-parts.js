
// ---------- Standardteile ----------
const PARTS = {parts: [], groups: [], sel: new Set(), timer: null};
function escapeHtmlP(x){ return String(x == null ? '' : x).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
async function markStandardPart(kind, printerId, jobId){
  try{
    const res = await fetch('/api/standard-parts/mark', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({kind, printer_id: printerId, job_id: jobId})});
    const data = await res.json();
    if(!res.ok){ showToast(data.error || 'Fehler', 'err'); return; }
    showToast(data.already ? t('parts_already') : t('parts_marked_ok'), 'ok');
  } catch(e){ showToast('Netzwerkfehler', 'err'); }
}
async function openParts(){
  document.getElementById('operatorControls').style.display = 'none';
  document.getElementById('printerList').style.display = 'none';
  document.getElementById('farmbotPanel').style.display = 'none';
  document.getElementById('materialPanel').style.display = 'none';
  document.getElementById('farmPanel').style.display = 'none';
  document.getElementById('logPanel').style.display = 'none';
  document.getElementById('partsPanel').style.display = 'block';
  document.getElementById('tabPrinters').classList.remove('on');
  document.getElementById('tabMaterial').classList.remove('on');
  document.getElementById('tabFarm').classList.remove('on');
  document.getElementById('tabLog').classList.remove('on');
  document.getElementById('tabParts').classList.add('on');
  await partsLoad();
}
function closeParts(){
  document.getElementById('operatorControls').style.display = 'flex';
  document.getElementById('tabPrinters').classList.add('on');
  document.getElementById('tabParts').classList.remove('on');
  document.getElementById('printerList').style.display = '';
  document.getElementById('farmbotPanel').style.display = '';
  document.getElementById('partsPanel').style.display = 'none';
  refresh();
}
async function partsLoad(){
  try{
    const d = await fetch('/api/standard-parts').then(r => r.json());
    PARTS.parts = d.parts || []; PARTS.groups = d.groups || [];
    const ids = new Set(PARTS.parts.map(p => p.job_id));
    PARTS.sel.forEach(id => { if(!ids.has(id)) PARTS.sel.delete(id); });
  } catch(e){ showToast('Netzwerkfehler', 'err'); }
  partsRender();
}
function partsCompatPrinters(p){
  return (lastPrinterList || []).filter(x => (x.type || 'bambu') === (p.printer_type || 'bambu')
    && ((p.printer_type || 'bambu') !== 'bambu' || !p.bambu_family || x.bambu_family === p.bambu_family));
}
function partsCard(p){
  const thumb = p.has_image
    ? `<img class="pc-thumb" src="/api/standard-parts/${p.job_id}/thumbnail" alt="">`
    : `<div class="pc-ph">${FILE_ICON}</div>`;
  const dur = formatDuration(p.duration_sec);
  const meta = [p.source_printer_name ? t('parts_origin', {name: escapeHtmlP(p.source_printer_name)}) : '', dur ? ('~' + dur) : ''].filter(Boolean).join(' &middot; ');
  const comp = partsCompatPrinters(p);
  const qsel = comp.length
    ? `<select onchange="partsToQueue('${p.job_id}', this)"><option value="">${escapeHtmlP(t('parts_to_queue'))} &#9662;</option>${comp.map(x => `<option value="${x.id}">${escapeHtmlP(x.name)}</option>`).join('')}</select>`
    : `<span class="pc-meta">${escapeHtmlP(t('parts_no_printer'))}</span>`;
  const grp = p.group_id ? `<button class="btn-mini" onclick="partsSetGroup('${p.job_id}', null)">${escapeHtmlP(t('parts_remove_from_group'))}</button>` : '';
  return `<div class="parts-card${PARTS.sel.has(p.job_id) ? ' sel' : ''}">
    <input type="checkbox" class="pc-chk" ${PARTS.sel.has(p.job_id) ? 'checked' : ''} onchange="partsToggle('${p.job_id}', this.checked)">
    ${thumb}
    <div class="pc-name">${escapeHtmlP(p.filename)}</div>
    <div class="pc-meta">${meta}</div>${costHtml(p.cost)}
    <div class="pc-act">${qsel}${grp}<button class="btn-mini btn-delete" onclick="partsDelete('${p.job_id}')">${t('btn_delete')}</button></div>
  </div>`;
}
function partsRender(){
  const el = document.getElementById('partsPanel');
  if(!el) return;
  const nSel = PARTS.sel.size;
  const groupOpts = PARTS.groups.map(g => `<option value="${g.group_id}">${escapeHtmlP(g.name)}</option>`).join('');
  let h = `<div class="parts-head"><h2>${escapeHtmlP(t('parts_title'))}</h2>
    <div class="parts-toolbar">
      <button class="btn" ${nSel ? '' : 'disabled'} onclick="partsNameOpen('new')">${escapeHtmlP(t('parts_group_sel', {n: nSel}))}</button>
      ${PARTS.groups.length ? `<select ${nSel ? '' : 'disabled'} onchange="partsAddSelToGroup(this)"><option value="">${escapeHtmlP(t('parts_add_existing'))}</option>${groupOpts}</select>` : ''}
      ${nSel ? `<button class="btn btn-ghost" onclick="PARTS.sel.clear();partsRender()">${escapeHtmlP(t('btn_cancel'))}</button>` : ''}
    </div>
    <div class="parts-hint">${escapeHtmlP(t('parts_intro'))}</div></div>`;
  if(!PARTS.parts.length){
    el.innerHTML = h + `<div class="parts-empty">${escapeHtmlP(t('parts_empty'))}</div>`;
    return;
  }
  // Die Rahmen passen ihre Breite an Fensterbreite und Anzahl der Auftraege an: je Rahmen so viele
  // Spalten wie Auftraege vorhanden und im Fenster Platz haben; mehrere kleine Rahmen stehen nebeneinander.
  const availW = Math.max(240, ((el.clientWidth || window.innerWidth) - 48));
  const CARD_W = 210, GAP = 12, FRAME_PAD = 28;
  const maxCols = Math.max(1, Math.floor((availW - FRAME_PAD + GAP) / (CARD_W + GAP)));
  const frameW = n => { const c = Math.min(Math.max(n, 1), maxCols); return Math.min(availW, Math.max(c * CARD_W + (c - 1) * GAP + FRAME_PAD, 270)); };
  h += '<div class="parts-groups">';
  PARTS.groups.forEach(g => {
    const members = PARTS.parts.filter(p => p.group_id === g.group_id);
    h += `<section class="parts-group" style="--gc:${g.color || '#ff9442'};width:${frameW(members.length)}px">
      <div class="parts-group-h"><span class="pg-name"><span class="emo">&#128193;</span> ${escapeHtmlP(g.name)}</span><span class="pg-count">${escapeHtmlP(t('parts_count', {n: members.length}))}</span>${costSumHtml(members)}
        <span class="pg-act"><button class="btn-mini" onclick="partsNameOpen('rename','${g.group_id}')">${escapeHtmlP(t('parts_rename'))}</button>
        <button class="btn-mini btn-delete" onclick="partsGroupDelete('${g.group_id}')">${escapeHtmlP(t('parts_ungroup'))}</button></span></div>
      <div class="parts-row">${members.map(partsCard).join('') || ''}</div></section>`;
  });
  h += '</div>';
  const loose = PARTS.parts.filter(p => !p.group_id || !PARTS.groups.some(g => g.group_id === p.group_id));
  if(loose.length){
    h += (PARTS.groups.length ? `<div class="parts-loose-h">${escapeHtmlP(t('parts_loose'))}</div>` : '') + `<div class="parts-row">${loose.map(partsCard).join('')}</div>`;
  }
  el.innerHTML = h;
}
let partsResizeT = null;
window.addEventListener('resize', () => {
  clearTimeout(partsResizeT);
  partsResizeT = setTimeout(() => {
    const pe = document.getElementById('partsPanel');
    if(pe && pe.style.display !== 'none' && typeof PARTS !== 'undefined' && PARTS.parts && PARTS.parts.length) partsRender();
  }, 150);
});
function partsToggle(id, on){ if(on) PARTS.sel.add(id); else PARTS.sel.delete(id); partsRender(); }
async function partsApi(url, method, body){
  try{
    const res = await fetch(url, {method, headers:{'Content-Type':'application/json'}, body: body ? JSON.stringify(body) : undefined});
    const data = await res.json().catch(() => ({}));
    if(!res.ok){ showToast(data.error || 'Fehler', 'err'); return null; }
    return data;
  } catch(e){ showToast('Netzwerkfehler', 'err'); return null; }
}
async function partsToQueue(id, sel){
  const target = sel.value; sel.value = '';
  if(!target) return;
  const d = await partsApi('/api/standard-parts/' + id + '/queue', 'POST', {target_printer_id: target});
  if(d){
    const pr = (lastPrinterList || []).find(x => x.id === target);
    showToast(t('parts_queued', {name: pr ? pr.name : ''}), 'ok');
  }
}
async function partsDelete(id){
  const p = PARTS.parts.find(x => x.job_id === id);
  if(!confirm(t('parts_delete_confirm', {name: p ? p.filename : ''}))) return;
  if(await partsApi('/api/standard-parts/' + id, 'DELETE')) { PARTS.sel.delete(id); await partsLoad(); }
}
async function partsSetGroup(id, gid){
  if(await partsApi('/api/standard-parts/' + id + '/group', 'POST', {group_id: gid})) await partsLoad();
}
async function partsAddSelToGroup(sel){
  const gid = sel.value; sel.value = '';
  if(!gid) return;
  for(const id of Array.from(PARTS.sel)) await partsApi('/api/standard-parts/' + id + '/group', 'POST', {group_id: gid});
  PARTS.sel.clear(); await partsLoad();
}
async function partsGroupDelete(gid){
  const g = PARTS.groups.find(x => x.group_id === gid);
  if(!confirm(t('parts_ungroup_confirm', {name: g ? g.name : ''}))) return;
  if(await partsApi('/api/standard-parts/groups/' + gid, 'DELETE')) await partsLoad();
}
let partsNameMode = null, partsNameGid = null;
function partsNameOpen(mode, gid){
  partsNameMode = mode; partsNameGid = gid || null;
  const g = gid ? PARTS.groups.find(x => x.group_id === gid) : null;
  document.getElementById('partsNameTitle').textContent = mode === 'new' ? t('parts_group_sel', {n: PARTS.sel.size}) : t('parts_rename');
  const inp = document.getElementById('partsNameInput');
  inp.value = g ? g.name : '';
  document.getElementById('partsNameModal').classList.add('show');
  setTimeout(() => inp.focus(), 50);
}
function partsNameClose(){ document.getElementById('partsNameModal').classList.remove('show'); }
async function partsNameSave(){
  const name = document.getElementById('partsNameInput').value.trim();
  if(!name){ showToast(t('parts_project_label'), 'err'); return; }
  let ok;
  if(partsNameMode === 'new') ok = await partsApi('/api/standard-parts/groups', 'POST', {name, part_ids: Array.from(PARTS.sel)});
  else ok = await partsApi('/api/standard-parts/groups/' + partsNameGid, 'PUT', {name});
  if(ok){ PARTS.sel.clear(); partsNameClose(); await partsLoad(); }
}

function showMainTab(name){
  const open = id => document.getElementById(id).style.display === 'block';
  const matOpenNow = open('materialPanel'), farmOpenNow = open('farmPanel'), partsOpenNow = open('partsPanel'), logOpenNow = open('logPanel');
  if(settingsMode) exitSettingsMode();
  if(name === 'parts' || name === 'log'){
    if(matOpenNow) closeMaterial();
    if(farmOpenNow) closeFarm();
    if(name === 'parts'){ if(logOpenNow) closeLog(); if(!partsOpenNow) openParts(); }
    else { if(partsOpenNow) closeParts(); if(!logOpenNow) openLog(); }
    return;
  }
  if(partsOpenNow) closeParts();
  if(logOpenNow) closeLog();
  if(name === 'material'){
    if(farmOpenNow) closeFarm();
    if(!matOpenNow) openMaterial();
  } else if(name === 'farm'){
    if(matOpenNow) closeMaterial();
    if(!farmOpenNow) openFarm();
  } else {
    if(matOpenNow) closeMaterial();
    if(farmOpenNow) closeFarm();
  }
}
