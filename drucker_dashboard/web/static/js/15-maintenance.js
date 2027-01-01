// ---- Wartungsbuch ----
function lgRefresh(){
  const box = document.getElementById('logPanel'); if(!box) return;
  box.innerHTML = '<div class="lg-head">' + matEsc(t('mat_tab_log')) + '</div><div id="msBox">' + msRender() + '</div>' + lgRender();
}
async function openLog(){
  ['operatorControls','printerList','farmbotPanel','materialPanel','farmPanel','partsPanel'].forEach(id => { const e = document.getElementById(id); if(e) e.style.display = 'none'; });
  document.getElementById('logPanel').style.display = 'block';
  ['tabPrinters','tabMaterial','tabFarm','tabParts'].forEach(id => document.getElementById(id).classList.remove('on'));
  document.getElementById('tabLog').classList.add('on');
  lgRefresh();
  await Promise.all([spLoad(), lgLoad(), msLoad()]); lgRefresh();
}
function closeLog(){
  document.getElementById('operatorControls').style.display = 'flex';
  document.getElementById('tabPrinters').classList.add('on');
  document.getElementById('tabLog').classList.remove('on');
  document.getElementById('printerList').style.display = '';
  document.getElementById('farmbotPanel').style.display = '';
  document.getElementById('logPanel').style.display = 'none';
  refresh();
}
function openLogFor(printerId){
  if(lgPrinter !== printerId) lgModel = '';
  lgPrinter = printerId; lgForm = null;
  msOpen[printerId] = true;
  if(document.getElementById('logPanel').style.display === 'block'){ Promise.all([lgLoad(), msLoad()]).then(lgRefresh); return; }
  showMainTab('log');
}
// ---- Wartungszustand je Drucker ----
let msData = null, msOpen = {}, msEdit = null;   // msEdit = {pid, key, mode:'done'|'interval'}
async function msLoad(){ try{ msData = await fetch('/api/maintstate').then(r => r.json()); }catch(e){} }
// Stufenloser Verlauf - 100 % Restzeit = gruen, ueber gelb/orange bis 0 % = rot
function msColor(pct){
  if(pct == null) return '#59616d';
  const p = Math.min(Math.max(pct, 0), 100) / 100;
  return 'hsl(' + Math.round(3 + 122 * p) + ', 70%, 50%)';
}
// Balken fuellt sich mit der Zeit (pct = Restzeit, angezeigt wird der verbrauchte Anteil)
function msUsed(pct){ return pct == null ? 0 : 100 - Math.min(Math.max(pct, 0), 100); }
function msBar(pct){
  return '<div class="ms-track"><div class="ms-fill" style="width:' + msUsed(pct) + '%;background:' + msColor(pct) + '"></div></div>';
}
function msName(x){ return x.custom ? x.name : t('mt_' + x.key); }
function msLeft(x){
  const n = Math.ceil(Math.abs(x.remaining));
  if(x.unit === 'd') return x.remaining > 0 ? t('ms_left_d', {n:n}) : x.remaining === 0 ? t('ms_due') : t('ms_over_d', {n:n});
  return x.remaining > 0 ? t('ms_left_h', {n:n}) : t('ms_over_h', {n:n});
}
function msHoursText(p){
  return p.hours_source === 'printer' ? t('ms_hours_printer') : p.hours_source === 'start' ? t('ms_hours_start') : t('ms_hours_counted', {d:p.since});
}
function msRender(){
  if(!msData || !msData.printers.length) return '';
  let h = '<div class="ms-box"><div class="ms-title">' + matEsc(t('ms_title')) + '</div><div class="mt-note">' + matEsc(t('ms_hint')) + '</div>';
  for(const p of msData.printers){
    const next = p.tasks[0];
    h += '<div class="ms-printer"><div class="ms-row"><div class="ms-name"><b>' + matEsc(p.name) + '</b><span>' + matEsc(next ? t('ms_next', {t:msName(next)}) + ' · ' + msLeft(next) : t('ms_none')) + '</span></div>'
      + msBar(p.pct) + '<div class="ms-pct" style="color:' + msColor(p.pct) + '">' + (p.pct == null ? '–' : msUsed(p.pct) + ' %') + '</div>'
      + '<div class="ms-hours"><b>' + matEsc(String(Math.round(p.hours * 10) / 10)) + ' h</b><span>' + matEsc(msHoursText(p)) + '</span></div></div>'
      + '<details ' + (msOpen[p.id] ? 'open' : '') + ' ontoggle="msOpen[\'' + p.id + '\']=this.open"><summary>' + matEsc(t('ms_tasks', {n:p.tasks.length})) + '</summary>' + msDetails(p) + '</details></div>';
  }
  return h + '</div>';
}
function msDetails(p){
  const id = p.id;
  let h = '<div class="ms-tools"><label>' + matEsc(t('ms_profile')) + ' <select onchange="msPut(\'' + id + '\',{profile:this.value})"><option value="auto">' + matEsc(t('ms_auto')) + '</option>'
    + msData.profiles.map(x => '<option value="' + x.id + '"' + (x.id === p.profile ? ' selected' : '') + '>' + matEsc(x.label || '–') + '</option>').join('') + '</select></label>';
  if(p.hours_source !== 'printer') h += '<label>' + matEsc(t('ms_set_hours')) + ' <input id="msH-' + id + '" type="number" min="0" step="1" style="width:90px"></label>'
    + '<button class="btn-mini" onclick="msSaveHours(\'' + id + '\')">' + matEsc(t('ms_save')) + '</button>';
  h += '</div>';
  if(!p.tasks.length) h += '<div class="mt-note">' + matEsc(t('ms_none')) + '</div>';
  for(const x of p.tasks){
    const every = t('ms_every_h', {n:x.interval});
    const last = x.assumed ? t('ms_assumed', {d:x.date}) : t('ms_last', {d:x.date});
    const args = '\'' + id + '\',\'' + x.key + '\'';
    h += '<div class="ms-row ms-task"><div class="ms-name"><b>' + matEsc(msName(x)) + '</b><span>' + matEsc(every + (x.changed ? ' · ' + t('ms_changed') : '') + ' · ' + last) + '</span></div>'
      + msBar(x.pct) + '<div class="ms-left" style="color:' + msColor(x.pct) + '">' + matEsc(msLeft(x)) + '</div>'
      + '<div class="ms-btns"><button class="btn-mini" onclick="msDone(' + args + ',this)">&#10003; ' + matEsc(t('ms_done')) + '</button>'
      + '<button class="btn-mini" title="' + matEsc(t('ms_interval')) + '" onclick="msStart(' + args + ',\'interval\')">&#9998;</button>'
      + (x.custom ? '<button class="btn-mini" onclick="msDelete(' + args + ')">&#10005;</button>' : '') + '</div></div>';
    if(msEdit && msEdit.pid === id && msEdit.key === x.key){
      h += '<div class="ms-tools ms-editor"><input id="msIv" type="number" min="1" step="1" value="' + x.interval + '" style="width:90px"> <span class="mt-note" style="margin:0">' + matEsc(t('ms_unit_h') + (x.custom ? '' : ' · ' + t('ms_reset_interval'))) + '</span>'
        + '<button class="btn" onclick="msApply()">' + matEsc(t('ms_save')) + '</button><button class="btn-mini" onclick="msEdit=null;msRedraw()">' + matEsc(t('btn_cancel')) + '</button></div>';
    }
  }
  h += '<div class="ms-tools"><b>' + matEsc(t('ms_add')) + '</b><input id="msN-' + id + '" maxlength="80" placeholder="' + matEsc(t('ms_name')) + '"><input id="msV-' + id + '" type="number" min="1" style="width:90px">'
    + '<span class="mt-note" style="margin:0">' + matEsc(t('ms_unit_h')) + '</span>'
    + '<button class="btn-mini" onclick="msAdd(\'' + id + '\')">+</button></div>';
  if(p.src) h += '<div class="mt-note">' + matEsc(t('ms_source')) + ': <a href="' + matEsc(p.src) + '" target="_blank" rel="noopener">' + matEsc(p.profile_label) + '</a>' + (p.secondary ? ' · ' + matEsc(t('ms_secondary')) : '') + '</div>';
  return h;
}
function msRedraw(){ const b = document.getElementById('msBox'); if(b) b.innerHTML = msRender(); }
function msStart(pid, key, mode){ msEdit = {pid:pid, key:key, mode:mode}; msRedraw(); }
async function msSend(url, method, body){
  const r = await fetch(url, {method:method, headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  if(!r.ok){ const d = await r.json().catch(() => ({})); showToast(d.error || 'Fehler', 'err'); return false; }
  await msLoad(); msRedraw(); return true;
}
function msPut(pid, body){ return msSend('/api/maintstate/' + encodeURIComponent(pid), 'PUT', body); }
function msSaveHours(pid){ const v = document.getElementById('msH-' + pid).value; if(v !== '') msPut(pid, {hours:v}); }
function msTask(pid, body){ return msSend('/api/maintstate/' + encodeURIComponent(pid) + '/task', 'POST', body); }
function msAdd(pid){
  msTask(pid, {action:'add', name:document.getElementById('msN-' + pid).value, value:document.getElementById('msV-' + pid).value});
}
function msDelete(pid, key){ if(confirm(t('ms_del_confirm'))) msTask(pid, {action:'delete', key:key}); }
async function msApply(){
  const e = msEdit; if(!e) return;
  const v = document.getElementById('msIv').value; msEdit = null;
  await msTask(e.pid, {action:'interval', key:e.key, value:v});
}
let msBusy = false;
// Ein Klick: heute erledigt + Eintrag im Wartungsbuch
async function msDone(pid, key, btn){
  const p = msData && msData.printers.find(x => x.id === pid), task = p && p.tasks.find(x => x.key === key);
  if(!task || msBusy) return;
  msBusy = true; btn.disabled = true;
  try{
    if(await msTask(pid, {action:'done', key:key, date:lgToday(), log:true, title:msName(task)})){
      showToast(t('ms_logged', {t:msName(task)}), 'ok');
      await lgLoad(); lgRefresh();
    }
  } finally { msBusy = false; btn.disabled = false; }
}
setInterval(() => {   // Balken aktuell halten, ohne Eingaben zu stoeren
  const b = document.getElementById('msBox');
  if(!b || document.getElementById('logPanel').style.display !== 'block' || msEdit || b.contains(document.activeElement) && /INPUT|SELECT/.test(document.activeElement.tagName)) return;
  if([...b.querySelectorAll('input[type=number],input[maxlength]')].some(i => i.value)) return;
  msLoad().then(msRedraw);
}, 30000);
async function lgLoad(){ lgData = await fetch('/api/maintenance').then(r => r.json()); }
function lgToday(){ const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0'); }
function lgPrinterList(){
  const ids = Object.keys(lgData.printers);
  return ids.map(id => Object.assign({id:id}, lgData.printers[id])).sort((a,b) => (a.deleted?1:0) - (b.deleted?1:0) || a.name.localeCompare(b.name));
}
function lgEntries(){
  return lgData.entries.filter(e => e.printer_id === lgPrinter)
    .sort((a,b) => (b.date + (b.created||'')).localeCompare(a.date + (a.created||'')));
}
function lgPartName(id){ const p = spAllParts().find(x => x.id === id); return p ? p.name : ''; }
function lgRender(){
  if(!lgData) return '<div class="mt-empty">…</div>';
  const pl = lgPrinterList();
  if(!pl.length) return '<div class="mt-empty">' + matEsc(t('lg_no_printers')) + '</div>';
  if(!lgPrinter || !lgData.printers[lgPrinter]) lgPrinter = pl[0].id;
  const pr = lgData.printers[lgPrinter];
  const ents = lgEntries();
  const maxH = ents.reduce((m,e) => (e.hours != null && e.hours > m) ? e.hours : m, 0);
  const cost = ents.reduce((s,e) => s + (e.cost || 0), 0);
  let h = '<div class="sp-bar"><b>' + matEsc(t('lg_printer')) + '</b><select id="lgSel" onchange="lgPrinter=this.value;lgModel=\'\';lgForm=null;lgRefresh()">'
    + pl.map(p => '<option value="' + matEsc(p.id) + '"' + (p.id === lgPrinter ? ' selected' : '') + '>' + matEsc(p.name) + (p.deleted ? ' (' + matEsc(t('lg_deleted')) + ')' : '') + '</option>').join('') + '</select>'
    + '<span class="mt-note" style="margin:0">' + matEsc(t('lg_n_entries', {n:ents.length})) + (maxH ? ' · ' + matEsc(t('lg_last_hours', {h:maxH})) : '') + (cost ? ' · ' + matEsc(t('lg_total_cost', {c:cost.toFixed(2)})) : '') + '</span>'
    + '<span style="flex:1"></span><button class="btn" onclick="lgNew()">+ ' + matEsc(t('lg_new')) + '</button></div>';
  if(lgForm) h += lgRenderForm(pr, maxH);
  if(!ents.length) return h + '<div class="mt-empty">' + matEsc(t('lg_empty')) + '</div>';
  h += '<table class="mt-props lg-tab"><tr><th>' + matEsc(t('lg_date')) + '</th><th>' + matEsc(t('lg_hours')) + '</th><th>' + matEsc(t('lg_kind')) + '</th><th>' + matEsc(t('lg_title')) + '</th><th></th></tr>';
  for(const e of ents){
    const parts = (e.parts || []).map(p => '<span class="sp-fam">' + (p.qty > 1 ? p.qty + '× ' : '') + matEsc(p.name) + '</span>').join(' ');
    h += '<tr><td style="white-space:nowrap">' + matEsc(e.date) + '</td><td style="white-space:nowrap;font-family:var(--mono)">' + (e.hours != null ? matEsc(String(e.hours)) + ' h' : '–') + '</td>'
      + '<td><span class="lg-kind lg-' + e.kind + '">' + matEsc(t('lg_kind_' + e.kind)) + '</span></td>'
      + '<td><b>' + matEsc(e.title) + '</b>' + (e.note ? '<div class="lg-note">' + matEsc(e.note) + '</div>' : '') + (parts ? '<div style="margin-top:4px">' + parts + '</div>' : '')
      + (e.cost != null ? '<div class="lg-note">' + matEsc(t('lg_cost')) + ': ' + e.cost.toFixed(2) + '</div>' : '') + '</td>'
      + '<td style="white-space:nowrap"><button class="btn-mini" onclick="lgEdit(\'' + e.id + '\')">&#9998;</button> <button class="btn-mini" onclick="lgDel(\'' + e.id + '\')">&#10005;</button></td></tr>';
  }
  return h + '</table>';
}
function lgPartOptions(pr){
  const fam = (pr && pr.type === 'bambu' && pr.family) ? pr.family : '';
  const ms = (SP_FAM_MODELS[fam] || []).filter(m => !lgModel || m === lgModel);
  let h = '';
  for(const c of spData.cats){
    const ps = spAllParts().filter(p => p.cat === c && (!lgMatch || !fam || ms.some(m => p.fams.indexOf(m) >= 0) || c === 'ams' && p.fams.some(m => /^ams/.test(m)) || p.custom));
    if(!ps.length) continue;
    h += '<optgroup label="' + matEsc(t('sp_cat_' + c)) + '">' + ps.map(p => '<option value="' + p.id + '">' + matEsc(p.name) + '</option>').join('') + '</optgroup>';
  }
  return '<option value="">' + matEsc(t('lg_pick_part')) + '</option>' + h;
}
function lgRenderForm(pr, maxH){
  const f = lgForm;
  const kinds = ['maintenance','repair','upgrade','part_change','calibration','error','solution','delivery','pickup','status','note','other'];
  let h = '<div class="sp-form"><b>' + matEsc(t(f.id ? 'lg_edit' : 'lg_new')) + ' – ' + matEsc(pr.name) + '</b>'
    + '<div class="lg-grid">'
    + '<label>' + matEsc(t('lg_date')) + '<input id="lgDate" type="date" value="' + matEsc(f.date) + '"></label>'
    + '<label>' + matEsc(t('lg_hours')) + '<input id="lgHours" type="number" min="0" step="0.1" value="' + (f.hours == null ? '' : matEsc(String(f.hours))) + '" placeholder="' + (maxH ? matEsc(t('lg_last_hours', {h:maxH})) : '') + '"></label>'
    + '<label>' + matEsc(t('lg_kind')) + '<select id="lgKind">' + kinds.map(k => '<option value="' + k + '"' + (f.kind === k ? ' selected' : '') + '>' + matEsc(t('lg_kind_' + k)) + '</option>').join('') + '</select></label>'
    + '<label>' + matEsc(t('lg_cost')) + '<input id="lgCost" type="number" min="0" step="0.01" value="' + (f.cost == null ? '' : matEsc(String(f.cost))) + '"></label></div>'
    + '<label class="lg-wide">' + matEsc(t('lg_title')) + '<input id="lgTitle" maxlength="160" value="' + matEsc(f.title) + '"></label>'
    + '<label class="lg-wide">' + matEsc(t('lg_note')) + '<textarea id="lgNote" rows="3">' + matEsc(f.note) + '</textarea></label>'
    + '<div class="lg-wide"><b>' + matEsc(t('lg_parts')) + '</b><div class="sp-bar">'
    + '<select id="lgPartSel">' + lgPartOptions(pr).replace('value="' + matEsc(f.pick || '') + '">', 'value="' + matEsc(f.pick || '') + '"' + (f.pick ? ' selected' : '') + '>') + '</select><input id="lgPartQty" type="number" min="1" max="999" value="' + matEsc(String(f.pickQty || 1)) + '" style="width:70px">'
    + '<button class="btn-mini" onclick="lgAddPart()">+ ' + matEsc(t('lg_add_part')) + '</button>'
    + '<label class="sp-chk"><input type="checkbox"' + (lgMatch ? ' checked' : '') + ' onchange="lgMatch=this.checked;lgSyncFields();lgRefresh()"> ' + matEsc(t('lg_only_matching')) + '</label>'
    + ((SP_FAM_MODELS[pr.family] || []).length > 1 ? '<select title="' + matEsc(t('lg_model')) + '" onchange="lgModel=this.value;lgSyncFields();lgRefresh()"><option value="">' + matEsc(t('lg_model_all')) + '</option>' + SP_FAM_MODELS[pr.family].map(m => '<option value="' + m + '"' + (lgModel === m ? ' selected' : '') + '>' + SP_FAM_LABEL[m] + '</option>').join('') + '</select>' : '') + '</div>'
    + '<div class="sp-bar"><input id="lgFree" placeholder="' + matEsc(t('lg_free_part')) + '"><button class="btn-mini" onclick="lgAddFree()">+</button></div>'
    + '<div id="lgPartChips">' + lgChips() + '</div></div>'
    + '<label class="sp-chk"><input id="lgDeduct" type="checkbox"' + (f.deduct ? ' checked' : '') + '> ' + matEsc(t('lg_deduct')) + '</label>'
    + '<div id="lgErr" style="color:var(--danger);min-height:18px;font-size:12px"></div>'
    + '<button class="btn" onclick="lgSave()">' + matEsc(t('mat_save')) + '</button> <button class="btn btn-ghost" onclick="lgForm=null;lgRefresh()">' + matEsc(t('mat_cancel')) + '</button></div>';
  return h;
}
function lgChips(){
  return lgFormParts.map((p,i) => '<span class="sp-fam">' + (p.qty > 1 ? p.qty + '× ' : '') + matEsc(p.name) + ' <a href="#" onclick="lgRmPart(' + i + ');return false">&#10005;</a></span>').join(' ');
}
function lgSyncFields(){
  if(!lgForm) return;
  const g = id => document.getElementById(id);
  if(g('lgDate')) Object.assign(lgForm, {date:g('lgDate').value, hours:g('lgHours').value, kind:g('lgKind').value, cost:g('lgCost').value, title:g('lgTitle').value, note:g('lgNote').value, deduct:g('lgDeduct').checked, pick:g('lgPartSel').value, pickQty:g('lgPartQty').value});
}
function lgNew(){ lgForm = {id:null, date:lgToday(), hours:null, kind:'maintenance', cost:null, title:'', note:'', deduct:false}; lgFormParts = []; lgRefresh(); }
function lgEdit(id){
  const e = lgData.entries.find(x => x.id === id); if(!e) return;
  lgForm = {id:id, date:e.date, hours:e.hours, kind:e.kind, cost:e.cost, title:e.title, note:e.note || '', deduct:!!(e.deducted && Object.keys(e.deducted).length)};
  lgFormParts = (e.parts || []).map(p => Object.assign({}, p)); lgRefresh();
}
function lgAddPart(){
  const id = document.getElementById('lgPartSel').value; if(!id) return;
  const q = Math.max(1, parseInt(document.getElementById('lgPartQty').value, 10) || 1);
  lgSyncFields();
  const ex = lgFormParts.find(p => p.id === id);
  if(ex) ex.qty += q; else lgFormParts.push({id:id, name:lgPartName(id), qty:q});
  lgForm.pick = ''; lgForm.pickQty = 1;
  lgRefresh();
}
function lgAddFree(){
  const n = (document.getElementById('lgFree').value || '').trim(); if(!n) return;
  lgSyncFields(); lgFormParts.push({id:'free', name:n, qty:1}); lgRefresh();
}
function lgRmPart(i){ lgSyncFields(); lgFormParts.splice(i, 1); lgRefresh(); }
async function lgSave(){
  lgSyncFields();
  const f = lgForm;
  // ausgewaehltes, aber nicht per "+" hinzugefuegtes Teil beim Speichern mitnehmen
  if(f.pick){
    const q = Math.max(1, parseInt(f.pickQty, 10) || 1);
    const ex = lgFormParts.find(p => p.id === f.pick);
    if(ex) ex.qty += q; else lgFormParts.push({id:f.pick, name:lgPartName(f.pick), qty:q});
    f.pick = ''; f.pickQty = 1;
  }
  const body = {date:f.date, hours:f.hours === '' ? null : f.hours, kind:f.kind, cost:f.cost === '' ? null : f.cost, title:f.title, note:f.note, parts:lgFormParts, deduct:!!f.deduct};
  const url = '/api/maintenance/' + encodeURIComponent(lgPrinter) + (f.id ? '/' + f.id : '');
  const r = await fetch(url, {method:f.id ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  if(!r.ok){ const el = document.getElementById('lgErr'); if(el) el.textContent = j.error || t('lg_err_save'); return; }
  lgForm = null; await lgLoad(); if(body.deduct){ await spLoad(true); } lgRefresh();
  if(j.short && j.short.length) showToast(t('lg_stock_short', {names: j.short.join(', ')}), 'err');
}
async function lgDel(id){
  if(!confirm(t('lg_del_confirm'))) return;
  await fetch('/api/maintenance/' + encodeURIComponent(lgPrinter) + '/' + id, {method:'DELETE'});
  await lgLoad(); lgRefresh();
}
function renderMaterial(){
  const box = document.getElementById('materialPanel'); if(!box) return;
  const tab = (v, key) => '<button class="mt-tab' + (matView === v ? ' on' : '') + '" onclick="matSetView(\'' + v + '\')">' + matEsc(t(key)) + '</button>';
  const nOrd = matStock.items.filter(i => matNeedsOrder(i) && matLine(i.line)).length;
  const editing = matView === 'db' || matView === 'partsdb' || !!matForm;
  let h = '<div class="mt-tabs">';
  if(editing) h += '<span style="font-weight:700">' + matEsc(t('mat_edit_stock')) + '</span><button class="btn" onclick="matSetView(\'' + (matView === 'partsdb' ? 'parts' : 'stock') + '\')">&#10003; ' + matEsc(t('mat_done')) + '</button>';
  else h += tab('stock','mat_tab_stock') + tab('cmp','mat_tab_cmp') + tab('order','mat_tab_order') + (nOrd ? '<span class="mt-fam">' + nOrd + '</span>' : '') + tab('parts','mat_tab_parts')
    + '<span style="flex:1"></span><button class="btn" onclick="matSetView(\'' + (matView === 'parts' ? 'partsdb' : 'db') + '\')">&#9998; ' + matEsc(t('mat_edit_stock')) + '</button>'
    + (matView === 'parts' ? '' : '<button class="btn btn-ghost" onclick="matExportJson()">&#8681; ' + matEsc(t('mat_export_json')) + '</button><button class="btn btn-ghost" onclick="matExportCsv()">&#8681; ' + matEsc(t('mat_export_csv')) + '</button>');
  h += '</div>';
  if(matForm) h += matRenderForm();
  else if(matView === 'stock') h += matRenderStock();
  else if(matView === 'db') h += matRenderDb();
  else if(matView === 'order') h += matRenderOrder();
  else if(matView === 'parts' || matView === 'partsdb') h += spRender();
  else h += matRenderCmp();
  h += '<div class="mt-note">' + matEsc(t('mat_src_note')) + '</div>';
  box.innerHTML = h;
  if(matView === 'db' && !matForm) matRerenderList();
  if((matView === 'parts' || matView === 'partsdb') && spData) spRenderList();
  if(!box.__matAlign){ box.__matAlign = true; box.addEventListener('toggle', () => matAlignRows(), true); window.addEventListener('resize', () => { clearTimeout(matAlignRows.t); matAlignRows.t = setTimeout(matAlignRows, 80); }); }
  matAlignRows(); requestAnimationFrame(matAlignRows); setTimeout(matAlignRows, 300);
  if(document.fonts && document.fonts.ready) document.fonts.ready.then(matAlignRows);
}
// Karten einer Zeile bekommen gleich hohe Kopfzeilen und Kachelbereiche, damit alle Kacheln auf einer Linie liegen
function matAlignRows(){
  const box = document.getElementById('materialPanel'); if(!box || box.offsetParent === null) return;
  box.querySelectorAll('.mt-cards').forEach(cs => {
    const cards = Array.from(cs.children).filter(c => c.classList.contains('mt-card'));
    const head = (c) => c.querySelector(':scope > .mt-head'), grid = (c) => c.querySelector('.mt-grid');
    cards.forEach(c => { const hd = head(c), gr = grid(c); if(hd) hd.style.minHeight = ''; if(gr) gr.style.minHeight = ''; });
    const rows = new Map();
    cards.forEach(c => { const k = Math.round(c.offsetTop/4); if(!rows.has(k)) rows.set(k, []); rows.get(k).push(c); });
    rows.forEach(list => {
      if(list.length < 2) return;
      let mh = 0; list.forEach(c => { const hd = head(c); if(hd) mh = Math.max(mh, hd.offsetHeight); });
      list.forEach(c => { const hd = head(c); if(hd) hd.style.minHeight = mh + 'px'; });
      let gh = 0; list.forEach(c => { const gr = grid(c); if(gr) gh = Math.max(gh, gr.offsetHeight); });
      list.forEach(c => { const gr = grid(c); if(gr) gr.style.minHeight = gh + 'px'; });
    });
  });
}
