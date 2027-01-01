// ---- Ersatzteile + Wartungsbuch (Materiallager) -----------------
let spData = null, spFilter = {q:'', fam:'', cat:'', onlyStock:false}, spForm = false;
let lgData = null, lgPrinter = '', lgForm = null, lgMatch = true, lgFormParts = [], lgModel = '';
const SP_MODELS = [['h3c','H3C','H3'],['p3c','P3C','P3'],['a1m','A1 mini','A1'],['a1','A1','A1'],['a2l','A2L','A2'],['p1p','P1P','P1'],['p1s','P1S','P1'],['x1c','X1 / X1C','X1'],['x1e','X1E','X1'],['p2s','P2S','P2'],['x2d','X2D','X2'],['h2d','H2D','H2'],['h2s','H2S','H2'],['h2c','H2C','H2'],['ams','AMS','AMS'],['amslite','AMS lite','AMS'],['ams2pro','AMS 2 Pro','AMS'],['amsht','AMS HT','AMS']];
const SP_FAMS = SP_MODELS.map(m => m[0]);
const SP_FAM_LABEL = {}; SP_MODELS.forEach(m => { SP_FAM_LABEL[m[0]] = m[1]; });
const SP_SERIES = ['A1','A2','P1','P2','P3','X1','X2','H2','H3','AMS'];
// Druckerfamilie (Konfiguration) -> Modelle
const SP_FAM_MODELS = {x1:['x1c','x1e'], p1:['p1p','p1s'], a1:['a1m','a1'], h2:['h2d','h2s','h2c'], p2:['p2s'], x2:['x2d'], a2:['a2l'], h3:['h3c'], p3:['p3c']};
function spModelSel(cur, onchange){
  let o = '';
  for(const s of SP_SERIES){
    const ms = SP_MODELS.filter(m => m[2] === s);
    o += '<optgroup label="' + s + (s === 'AMS' ? '' : '-' + matEsc(t('sp_series'))) + '"><option value="s:' + s + '"' + (cur === 's:' + s ? ' selected' : '') + '>' + matEsc(t('sp_series_all', {s:s})) + '</option>'
      + ms.map(m => '<option value="' + m[0] + '"' + (cur === m[0] ? ' selected' : '') + '>' + matEsc(m[1]) + '</option>').join('') + '</optgroup>';
  }
  return '<select onchange="' + onchange + '"><option value="">' + matEsc(t('sp_all_fams')) + '</option>' + o + '</select>';
}
function spFamHit(p, key){
  if(!key) return true;
  if(key.indexOf('s:') === 0){ const s = key.slice(2); return p.fams.some(m => (SP_MODELS.find(x => x[0] === m) || [])[2] === s); }
  return p.fams.indexOf(key) >= 0;
}
// Gerenderte Teilebilder vom Server (siehe _spare_img / _SPARE_IMG_B64)
const SP_ICON_KEYS = ['plate', 'glass', 'nozzle', 'hotend', 'heater', 'sock', 'sensor', 'tube', 'fitting', 'extruder', 'gear', 'motor', 'cutter', 'toolhead', 'cable', 'board', 'wiper', 'fan', 'duct', 'belt', 'rod', 'foot', 'psu', 'socket', 'screen', 'camera', 'led', 'heatbed', 'housing', 'door', 'spool', 'ams', 'filter', 'glue', 'grease', 'oil', 'scraper', 'kit', 'screws', 'laser', 'goggles'];
function spPic(p){
  const n = (p.catName || p.name || '').toLowerCase(), m = p.icon === 'nozzle' ? n.match(/(0\.[2468]) ?mm/) : null;
  const img = p.img || (SP_ICON_KEYS.indexOf(p.icon) >= 0 ? ({plate:'plate_textured', nozzle:'nozzle_hs'}[p.icon] || p.icon) : 'kit');
  const own = spData && spData.photos && spData.photos[p.id];
  const src = own ? '/api/spareparts/photo/' + encodeURIComponent(p.id) + '?v=' + own : '/api/spareparts/img/' + img + '.webp?v=380';
  return '<div class="sp-pic' + (own ? ' own' : '') + '"><img src="' + src + '" alt="" loading="lazy" decoding="async">' + (m ? '<span class="sp-size">' + m[1] + ' mm</span>' : '')
    + (matView === 'partsdb' ? '<button type="button" class="sp-photobtn" title="' + matEsc(t('sp_photo')) + '" onclick="spPhotoOpen(\'' + p.id + '\')"><span class="emo keep">&#128247;</span></button>' : '') + '</div>';
}
async function spLoad(force){
  if(spData && !force) return;
  spData = await fetch('/api/spareparts').then(r => r.json());
}
// Anzeigename in der Oberflaechensprache (Store-Schreibweise), sonst englischer Store- bzw. Katalogname
function spName(p){
  const n = p.names || {};
  let v = n[currentLang] || n.en || p.name;
  if(currentLang !== 'de') v = v.replace('(älteres Modell)', '(older model)').replace('(rechts)', '(right)');
  return v;
}
function spAllParts(){ return spData ? spData.db.map(p => Object.assign({}, p, {name:spName(p), catName:p.name, note:(p.notes && p.notes[currentLang]) || p.note})).concat(spData.stock.custom) : []; }
function spStockOf(id){ return spData.stock.items.find(i => i.id === id); }
function spSave(){
  return fetch('/api/spareparts/stock', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(spData.stock)})
    .then(r => r.json()).then(s => { if(s && s.items){ spData.stock = s; } });
}
function spEnsure(id){
  let it = spStockOf(id);
  if(!it){ it = {id:id, qty:0, min:0, reorder:false, note:''}; spData.stock.items.push(it); }
  return it;
}
function spListed(id){ const it = spStockOf(id); return !!(it && it.listed); }
function spMatches(p){
  const f = spFilter;
  if(matView === 'parts' && !spListed(p.id)) return false;
  if(f.fam && !spFamHit(p, f.fam)) return false;
  if(f.cat && p.cat !== f.cat) return false;
  if(matView === 'partsdb' && f.onlyStock && !spListed(p.id)) return false;
  if(f.q){ const q = f.q.toLowerCase(); if((p.name + ' ' + (p.catName||'') + ' ' + (p.sku||'') + ' ' + t('sp_cat_' + p.cat)).toLowerCase().indexOf(q) < 0) return false; }
  return true;
}
function spLow(it){ return it && it.min > 0 && it.qty < it.min; }
function spEur(v){ try{ return v.toLocaleString(currentLang === 'zh' ? 'zh-CN' : currentLang, {style:'currency', currency:'EUR'}); }catch(e){ return v.toFixed(2) + ' €'; } }
function spPrice(p){
  const it = spStockOf(p.id);
  if(it && it.price != null) return {v:it.price, own:true, from:false};
  if(p.price != null) return {v:p.price, own:false, from:!!p.price_from};
  return null;
}
function spPriceHtml(p, it){
  const pr = spPrice(p);
  return '<div class="sp-price" title="' + matEsc(t('sp_price_hint')) + '">' + matEsc(t('sp_price')) + ' <input type="number" min="0" step="0.01" value="' + (it.price == null ? '' : it.price) + '" placeholder="' + (p.price == null ? '–' : p.price.toFixed(2)) + '" onchange="spSetPrice(\'' + p.id + '\',this.value)"> €'
    + (pr && !pr.own ? '<span class="sp-pnote">' + matEsc((pr.from ? t('sp_from') + ' ' : '') + spEur(pr.v)) + '</span>' : '') + '</div>';
}
function spCard(p){
  const it = spStockOf(p.id) || {qty:0, min:0, reorder:false, listed:false};
  const db = matView === 'partsdb';
  const low = !db && spLow(it);
  const fams = p.fams.map(f => '<span class="sp-fam">' + SP_FAM_LABEL[f] + '</span>').join('');
  let ctl;
  if(db){
    ctl = '<div class="sp-ctl">' + (it.listed
      ? '<button class="btn-mini on" onclick="spListSet(\'' + p.id + '\',false)">&#10003; ' + matEsc(t('sp_in_stock')) + '</button>'
      : '<button class="btn-mini" onclick="spListSet(\'' + p.id + '\',true)">+ ' + matEsc(t('sp_add_stock')) + '</button>')
      + (p.custom ? '<button class="btn-mini" title="' + matEsc(t('sp_delete')) + '" onclick="spDelCustom(\'' + p.id + '\')">&#10005;</button>' : '') + spPriceHtml(p, it) + '</div>';
  } else {
    ctl = '<div class="sp-ctl"><button class="btn-mini" onclick="spQty(\'' + p.id + '\',-1)">−</button>'
      + '<input type="number" min="0" max="9999" value="' + it.qty + '" title="' + matEsc(t('sp_qty')) + '" onchange="spSet(\'' + p.id + '\',\'qty\',this.value)">'
      + '<button class="btn-mini" onclick="spQty(\'' + p.id + '\',1)">+</button>'
      + spPriceHtml(p, it)
      + '<label class="sp-min">' + matEsc(t('sp_min')) + ' <input type="number" min="0" max="9999" value="' + it.min + '" onchange="spSet(\'' + p.id + '\',\'min\',this.value)"></label>'
      + '<button class="btn-mini' + ((it.reorder || low) ? ' on' : '') + '" title="' + matEsc(t('sp_order_mark')) + '" onclick="spToggleOrder(\'' + p.id + '\')"><span class="emo keep">&#128722;</span></button>'
      + '<button class="btn-mini" title="' + matEsc(t('sp_remove_stock')) + '" onclick="spListSet(\'' + p.id + '\',false)">&#10005;</button></div>';
  }
  return '<div class="sp-card' + (low ? ' low' : '') + (!db || it.listed ? (it.qty > 0 ? ' have' : '') : '') + '">'
    + spPic(p)
    + '<div class="sp-name">' + matEsc(p.name) + '</div>'
    + '<div class="sp-fams">' + fams + (p.sku ? '<span class="sp-sku">' + matEsc(p.sku) + '</span>' : '') + (p.custom ? '<span class="sp-sku">' + matEsc(t(p.legacy ? 'sp_legacy_tag' : 'sp_custom_tag')) + '</span>' : '')
    + (p.unverified ? '<span class="sp-warn" title="' + matEsc(t('sp_check_fit_hint')) + '">&#9888; ' + matEsc(t('sp_check_fit')) + '</span>' : '') + '</div>'
    + (p.note ? '<div class="sp-pnote2">' + matEsc(p.note) + '</div>' : '')
    + (p.legacy ? '<div class="sp-pnote2">' + matEsc(t('sp_legacy_hint')) + '</div>' : '')
    + ctl + '</div>';
}
let spPhotoId = null;
function spPhotoOpen(id){
  const p = spAllParts().find(x => x.id === id); if(!p) return;
  spPhotoClose(); spPhotoId = id;
  const q = 'https://www.google.com/search?tbm=isch&q=' + encodeURIComponent('Bambu Lab ' + ((p.names && p.names.en) || p.name));
  const o = document.createElement('div'); o.id = 'spPhotoBox'; o.className = 'sp-photobox';
  o.onclick = ev => { if(ev.target === o) spPhotoClose(); };
  o.innerHTML = '<div class="sp-photodlg"><b>' + matEsc(t('sp_photo')) + ' – ' + matEsc(p.name) + '</b>'
    + '<div class="mt-note">' + matEsc(t('sp_photo_hint')) + '</div>'
    + '<a href="' + matEsc(q) + '" target="_blank" rel="noopener">' + matEsc(t('sp_photo_search')) + ' &#8599;</a>'
    + '<div class="sp-paste" contenteditable="true" spellcheck="false">' + matEsc(t('sp_photo_paste')) + '</div>'
    + '<input type="file" accept="image/*" onchange="spPhotoUse(this.files[0])">'
    + '<div class="ms-tools">' + (spData.photos && spData.photos[id] ? '<button class="btn-mini" onclick="spPhotoRemove()">' + matEsc(t('sp_photo_remove')) + '</button>' : '')
    + '<button class="btn-mini" onclick="spPhotoClose()">' + matEsc(t('btn_cancel')) + '</button></div></div>';
  document.body.appendChild(o);
  const area = o.querySelector('.sp-paste');
  area.addEventListener('beforeinput', ev => ev.preventDefault());
}
function spPhotoClose(){ const o = document.getElementById('spPhotoBox'); if(o) o.remove(); spPhotoId = null; }
document.addEventListener('paste', ev => {
  if(!spPhotoId) return;
  const it = [...((ev.clipboardData && ev.clipboardData.items) || [])].find(i => i.type.startsWith('image/'));
  ev.preventDefault();
  if(it) spPhotoUse(it.getAsFile()); else showToast(t('sp_photo_bad'), 'err');
});
// Bild im Browser auf 480x360 (4:3, weisser Rand) verkleinern und als JPEG speichern
async function spPhotoUse(file){
  const id = spPhotoId; if(!id || !file) return;
  const url = URL.createObjectURL(file);
  try{
    const img = new Image(); img.src = url; await img.decode();
    const c = document.createElement('canvas'); c.width = 480; c.height = 360;
    const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 480, 360);
    const k = Math.min(480 / img.naturalWidth, 360 / img.naturalHeight), w = img.naturalWidth * k, h = img.naturalHeight * k;
    g.drawImage(img, (480 - w) / 2, (360 - h) / 2, w, h);
    await spPhotoSend(id, 'PUT', {image:c.toDataURL('image/jpeg', 0.86)});
  }catch(e){ showToast(t('sp_photo_bad'), 'err'); }
  finally{ URL.revokeObjectURL(url); }
}
async function spPhotoSend(id, method, body){
  const r = await fetch('/api/spareparts/photo/' + encodeURIComponent(id), {method:method, headers:{'Content-Type':'application/json'}, body:body ? JSON.stringify(body) : undefined});
  const d = await r.json().catch(() => ({}));
  if(!r.ok){ showToast(d.error || t('sp_photo_bad'), 'err'); return; }
  spData.photos = d.photos; spPhotoClose(); spRenderList();
}
function spPhotoRemove(){ if(spPhotoId) spPhotoSend(spPhotoId, 'DELETE'); }
function spRenderValue(){
  const el = document.getElementById('spValue'); if(!el) return;
  let sum = 0, nUnknown = 0;
  for(const p of spAllParts()){ const it = spStockOf(p.id); if(!it || !it.listed || !(it.qty > 0)) continue; const pr = spPrice(p); if(pr) sum += pr.v * it.qty; else nUnknown++; }
  el.textContent = t('sp_value', {v:spEur(sum)}) + (nUnknown ? ' (' + t('sp_value_unknown', {n:nUnknown}) + ')' : '');
}
function spRenderList(){
  const box = document.getElementById('spList'); if(!box) return;
  const parts = spAllParts().filter(spMatches);
  let h = '';
  for(const c of spData.cats){
    const ps = parts.filter(p => p.cat === c); if(!ps.length) continue;
    h += '<h3 class="sp-h">' + matEsc(t('sp_cat_' + c)) + ' <span class="mt-fam">' + ps.length + '</span></h3><div class="sp-grid">' + ps.map(spCard).join('') + '</div>';
  }
  const emptyKey = (matView === 'parts' && !spAllParts().some(p => spListed(p.id))) ? 'sp_stock_empty' : 'sp_empty';
  box.innerHTML = h || '<div class="mt-empty">' + matEsc(t(emptyKey)) + '</div>';
  const n = document.getElementById('spCount'); if(n) n.textContent = t('sp_n_parts', {n:parts.length});
  spRenderValue();
}
function spRender(){
  if(!spData) return '<div class="mt-empty">…</div>';
  const f = spFilter, db = matView === 'partsdb';
  const nOrd = spAllParts().filter(p => { const it = spStockOf(p.id); return it && it.listed && (it.reorder || spLow(it)); }).length;
  let h = '<div class="sp-bar"><input id="spQ" type="search" placeholder="' + matEsc(t('sp_search')) + '" value="' + matEsc(f.q) + '" oninput="spFilter.q=this.value;spRenderList()">'
    + spModelSel(f.fam, 'spFilter.fam=this.value;spRenderList()')
    + '<select onchange="spFilter.cat=this.value;spRenderList()"><option value="">' + matEsc(t('sp_all_cats')) + '</option>' + spData.cats.map(x => '<option value="' + x + '"' + (f.cat === x ? ' selected' : '') + '>' + matEsc(t('sp_cat_' + x)) + '</option>').join('') + '</select>'
    + (db ? '<label class="sp-chk"><input type="checkbox"' + (f.onlyStock ? ' checked' : '') + ' onchange="spFilter.onlyStock=this.checked;spRenderList()"> ' + matEsc(t('sp_only_stock')) + '</label>' : '')
    + '<span id="spCount" class="mt-note" style="margin:0"></span><span style="flex:1"></span>'
    + (db ? '' : '<span id="spValue" class="mt-note" style="margin:0"></span>')
    + (!db && nOrd ? '<span class="mt-note" style="margin:0"><span class="emo keep">&#128722;</span> ' + matEsc(t('sp_n_order', {n:nOrd})) + '</span>' : '')
    + (db ? '<button class="btn" onclick="spCustomOpen()">+ ' + matEsc(t('sp_add_custom')) + '</button>' : '') + '</div>';
  if(spForm && db){
    h += '<div class="sp-form"><b>' + matEsc(t('sp_add_custom')) + '</b><div class="sp-bar">'
      + '<input id="spcName" placeholder="' + matEsc(t('sp_name')) + '"><input id="spcSku" placeholder="' + matEsc(t('sp_sku')) + '">'
      + '<select id="spcCat">' + spData.cats.map(x => '<option value="' + x + '">' + matEsc(t('sp_cat_' + x)) + '</option>').join('') + '</select>'
      + '<select id="spcIcon">' + SP_ICON_KEYS.map(k => '<option value="' + k + '">' + k + '</option>').join('') + '</select></div>'
      + '<div class="sp-bar">' + SP_FAMS.map(x => '<label class="sp-chk"><input type="checkbox" class="spcFam" value="' + x + '"> ' + SP_FAM_LABEL[x] + '</label>').join('')
      + '<span style="flex:1"></span><button class="btn" onclick="spCustomSave()">' + matEsc(t('mat_save')) + '</button><button class="btn btn-ghost" onclick="spForm=false;renderMaterial()">' + matEsc(t('mat_cancel')) + '</button></div></div>';
  }
  h += '<div id="spList"></div><div class="mt-note">' + matEsc(t('sp_hint')) + '</div><div class="mt-note">' + matEsc(t('sp_price_note')) + '</div>';
  return h;
}
function spQty(id, d){ const it = spEnsure(id); it.listed = true; it.qty = Math.max(0, it.qty + d); spSave().then(spRenderList); spRenderList(); }
function spSet(id, k, v){ const it = spEnsure(id); it.listed = true; it[k] = Math.max(0, Math.min(9999, parseInt(v, 10) || 0)); spSave().then(spRenderList); }
function spSetPrice(id, v){ const it = spEnsure(id); it.price = (v === '' ? null : Math.max(0, parseFloat(v) || 0)); spSave().then(() => { spRenderList(); spRenderValue(); }); }
function spToggleOrder(id){ const it = spEnsure(id); it.reorder = !it.reorder; spSave().then(spRenderList); spRenderList(); }
function spListSet(id, on){
  const it = spEnsure(id); it.listed = !!on;
  if(!on){ it.qty = 0; it.min = 0; it.reorder = false; }
  spSave().then(spRenderList); spRenderList();
}
function spCustomOpen(){ spForm = true; renderMaterial(); }
function spCustomSave(){
  const name = (document.getElementById('spcName').value || '').trim(); if(!name) return;
  const id = 'custom-' + Date.now().toString(36);
  spData.stock.custom.push({id:id, name:name, sku:document.getElementById('spcSku').value, cat:document.getElementById('spcCat').value,
    icon:document.getElementById('spcIcon').value, fams:Array.from(document.querySelectorAll('.spcFam:checked')).map(x => x.value)});
  spEnsure(id).listed = true;
  spForm = false; spSave().then(() => renderMaterial());
}
function spDelCustom(id){
  if(!confirm(t('sp_del_confirm'))) return;
  spData.stock.custom = spData.stock.custom.filter(c => c.id !== id);
  spData.stock.items = spData.stock.items.filter(i => i.id !== id);
  spSave().then(() => renderMaterial());
}
