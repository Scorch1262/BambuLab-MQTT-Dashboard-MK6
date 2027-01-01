
// ---------- aktuell im AMS eingelegte Rollen (aus /api/status) im Materiallager ----------
let matLoaded = {rows:[], sig:'', nPrn:0, nRolls:0}, matLoadedTimer = null;
function matNormName(x){ return String(x || '').toLowerCase().replace(/^bambu\s*(lab)?\s*/, '').replace(/[^a-z0-9+]+/g, ' ').trim(); }
function matRgb(h){ h = String(h || '').replace('#', ''); return /^[0-9a-fA-F]{6}/.test(h) ? [0,2,4].map(i => parseInt(h.substr(i, 2), 16)) : null; }
function matDist(a, b){ return Math.sqrt((a[0]-b[0])**2 + (a[1]-b[1])**2 + (a[2]-b[2])**2); }
function matFindLineFor(type, sub){
  const ls = matAllLines(), ns = matNormName(sub);
  if(ns){
    let l = ls.find(x => matNormName(x.id) === ns);
    if(l) return l;
    l = ls.find(x => { const n = matNormName(x.id); return n.length >= 5 && (ns.endsWith(n) || n.endsWith(ns)); });
    if(l) return l;
  }
  return null;
}
function matFindColorFor(l, hex){
  const rgb = matRgb(hex); if(!l || !rgb) return null;
  let best = null, bd = 1e9;
  l.colors.forEach(c => (c.hex || []).forEach(hx => { const r = matRgb(hx); if(!r) return; const d = matDist(rgb, r); if(d < bd){ bd = d; best = c; } }));
  return best && bd <= 36 ? best : null;
}
function matSlotLabel(slot){
  const pr = String(slot || '').split('-'), u = parseInt(pr[0], 10), k = parseInt(pr[1], 10);
  if(isNaN(u)) return String(slot || '');
  if(u >= 128) return t('mat_slot_ht');
  if(amsSpecialName(u)) return amsSpecialName(u) + ' · ' + (isNaN(k) ? 1 : k + 1);
  return t('mat_slot_ams', {u:u + 1, t:(isNaN(k) ? 1 : k + 1)});
}
function matBuildLoaded(list){
  const rows = {}, prn = new Set(); let nRolls = 0;
  (list || []).forEach(p => {
    if(!p || !p.connected || !Array.isArray(p.ams)) return;
    p.ams.forEach(sl => {
      if(!sl || sl.empty) return;
      const type = String(sl.type || '').trim(), sub = String(sl.sub_brand || '').trim();
      if(!type && !sub) return;
      const hex = fHex(sl.color, '#888888'), l = matFindLineFor(type, sub), c = l ? matFindColorFor(l, hex) : null;
      const key = (l ? 'L:' + l.id : 'U:' + (sub || type)) + '|' + (c ? c.name : hex.toLowerCase());
      const r = rows[key] = rows[key] || {line:l ? l.id : null, label:l ? matName(l) : (sub || type), family:l ? l.family : type, color:c ? c.name : null, hex:(c && c.hex && c.hex[0]) ? fHex(c.hex[0], hex) : hex, count:0, where:[]};
      r.count++; nRolls++; prn.add(p.id);
      r.where.push({name:p.name || p.id, slot:matSlotLabel(sl.slot), remain:(sl.remain != null && sl.remain >= 0) ? sl.remain : null});
    });
  });
  const out = Object.values(rows).sort((a, b) => b.count - a.count || a.label.localeCompare(b.label));
  return {rows:out, nPrn:prn.size, nRolls:nRolls, sig:JSON.stringify(out.map(r => [r.label, r.color, r.hex, r.count, r.where.map(w => [w.name, w.slot, w.remain])]))};
}
function matLoadedCount(lineId, colorName){
  let n = 0; matLoaded.rows.forEach(r => { if(r.line === lineId && r.color === colorName) n += r.count; }); return n;
}
function matLoadedWhere(lineId, colorName){
  const out = []; matLoaded.rows.forEach(r => { if(r.line === lineId && r.color === colorName) r.where.forEach(w => out.push(w.name + ' \u00b7 ' + w.slot + (w.remain != null ? ' \u00b7 ' + w.remain + ' %' : ''))); }); return out;
}
// Eingelegte Rollen ohne passenden Bestandseintrag: nur ein kleiner Hinweis (kein eigener Abschnitt)
function matLoadedExtra(){
  const rest = matLoaded.rows.filter(r => !(r.line && r.color && matItem(r.line, r.color)));
  if(!rest.length) return '';
  return '<div class="mt-note mt-extra">&#9881; ' + matEsc(t('mat_loaded_extra', {list:rest.map(r => r.label + (r.color ? ' ' + r.color : ' ' + r.hex.toUpperCase()) + (r.count > 1 ? ' \u00d7' + r.count : '')).join(', ')})) + '</div>';
}
function matLoadedHtml(){
  const L = matLoaded;
  let h = '<div class="mt-loaded" id="matLoaded"><div class="mt-loaded-h">&#9881; ' + matEsc(t('mat_loaded_h')) + '<span>' + matEsc(L.rows.length ? t('mat_loaded_sum', {n:L.nRolls, p:L.nPrn}) : '') + '</span></div>';
  if(!L.rows.length) return h + '<div class="mt-empty" style="padding:8px 0">' + matEsc(t('mat_loaded_none')) + '</div></div>';
  h += '<div class="mt-loaded-grid">';
  L.rows.forEach(r => {
    h += '<div class="mt-loaded-row"><span class="mt-sw" style="background:' + matEsc(r.hex) + '"></span><div class="mt-lr-main"><b>' + matEsc(r.label) + '</b>'
      + (r.color ? ' &middot; ' + matEsc(r.color) : ' &middot; <span style="color:var(--text-dim)">' + matEsc(r.hex.toUpperCase()) + (r.line ? '' : ' (' + matEsc(t('mat_loaded_unk')) + ')') + '</span>')
      + '<div class="mt-lr-where">' + r.where.map(w => '<span class="mt-chip">' + matEsc(w.name) + ' &middot; ' + matEsc(w.slot) + (w.remain != null ? ' &middot; ' + w.remain + ' %' : '') + '</span>').join('') + '</div></div>'
      + '<span class="mt-lr-n">' + r.count + '&times;</span></div>';
  });
  return h + '</div></div>';
}
async function matLoadedPoll(){
  if(document.getElementById('materialPanel').style.display !== 'block') return;
  try{
    const list = await fetch('/api/status').then(r => r.json());
    const nl = matBuildLoaded(list);
    if(nl.sig !== matLoaded.sig){
      matLoaded = nl;
      const a = document.activeElement;
      if(matView === 'stock' && !matForm && !(a && a.closest && a.closest('#materialPanel') && /INPUT|TEXTAREA|SELECT/.test(a.tagName))) renderMaterial();
    }
  }catch(e){ /* naechster Versuch */ }
}
function matLoadedStart(){ matLoadedStop(); matLoaded.sig = '\u0000'; matLoadedPoll(); matLoadedTimer = setInterval(matLoadedPoll, 5000); }
function matLoadedStop(){ if(matLoadedTimer){ clearInterval(matLoadedTimer); matLoadedTimer = null; } }
async function openMaterial(){
  document.getElementById('operatorControls').style.display = 'none';
  document.getElementById('tabPrinters').classList.remove('on');
  document.getElementById('tabMaterial').classList.add('on');
  document.getElementById('printerList').style.display = 'none';
  document.getElementById('farmbotPanel').style.display = 'none';
  document.getElementById('materialPanel').style.display = 'block';
  try{
    if(!matDb) matDb = await fetch('/api/materials/db').then(r => r.json());
    matStock = await fetch('/api/materials/stock').then(r => r.json());
  }catch(e){ /* Offline-Daten fehlen: leere Ansicht */ }
  if(!matDb) matDb = {lines:[]};
  matStock.custom_lines = matStock.custom_lines || [];
  renderMaterial();
  matLoadedStart();
}
function closeMaterial(){
  matLoadedStop();
  document.getElementById('operatorControls').style.display = 'flex';
  document.getElementById('tabPrinters').classList.add('on');
  document.getElementById('tabMaterial').classList.remove('on');
  document.getElementById('printerList').style.display = '';
  document.getElementById('farmbotPanel').style.display = '';
  document.getElementById('materialPanel').style.display = 'none';
  refresh();
}
function matSetView(v){
  matView = v; matForm = null; spForm = false; lgForm = null; renderMaterial();
  if(v === 'parts' || v === 'partsdb') spLoad(true).then(() => renderMaterial());
}
function matNeedsOrder(i){ return !!i.reorder || (i.min > 0 && (i.qty == null ? 1 : i.qty) < i.min); }
function matPriceSet(line, v){
  const text = String(v).trim().replace(',', '.'), n = Number(text);
  if(text && !(n >= 0 && n <= 100000)){ showToast(t('mat_price_invalid'), 'err'); renderMaterial(); return; }
  matStock.prices = matStock.prices || {};
  if(text) matStock.prices[line] = Math.round(n*100)/100; else delete matStock.prices[line];
  matSaveStock().then(renderMaterial);
}
// Aendern nur unter "Bestand bearbeiten" (editable), sonst reine Anzeige
function matPriceHtml(l, editable){
  const v = (matStock.prices || {})[l.id], unit = l.kind === 'resin' ? '€/l' : '€/kg';
  if(!editable){
    const shown = v == null ? matEsc(t('mat_price_list')) : v.toLocaleString(currentLang, {minimumFractionDigits:2}) + ' ' + unit;
    return '<div class="mt-price">' + matEsc(t('mat_price')) + ': <b>' + shown + '</b></div>';
  }
  return '<div class="mt-price"><label>' + matEsc(t('mat_price')) + ' <input type="text" inputmode="decimal" value="' + (v == null ? '' : String(v).replace('.', ',')) + '" placeholder="' + matEsc(t('mat_price_list')) + '" onchange="matPriceSet(' + matJa(l.id) + ',this.value)"> ' + unit + '</label></div>';
}
function matMinSet(line, color, v){
  const it = matItem(line, color); if(!it) return;
  const n = parseInt(v, 10); it.min = isNaN(n) ? 0 : Math.max(0, Math.min(9999, n));
  matSaveStock().then(renderMaterial);
}
function matQtySet(line, color, v){
  const it = matItem(line, color); if(!it) return;
  const n = parseInt(v, 10);
  it.qty = isNaN(n) ? 0 : Math.max(0, Math.min(9999, n));
  matSaveStock().then(renderMaterial);
}
function matDownload(name, text, mime){
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], {type:mime}));
  a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
}
function matExportJson(){
  const d = {format:'mk6-material-stock', version:1, exported:new Date().toISOString(),
    items:matStock.items, prices:matStock.prices || {}, fav_lines:matStock.fav_lines, line_order:matStock.line_order || [], custom_lines:matStock.custom_lines || []};
  matDownload('materiallager_' + new Date().toISOString().slice(0,10) + '.json', JSON.stringify(d, null, 1), 'application/json');
}
function matExportCsv(){
  const q = (v) => '"' + String(v == null ? '' : v).replace(/"/g,'""') + '"';
  const rows = [[t('mat_title'), t('mat_f_family'), t('mat_f_colname'), t('mat_code'), t('mat_qty'), t('mat_fav'), t('mat_reorder'), t('mat_custom'), t('mat_price')]];
  matStock.items.forEach(i => {
    const l = matLine(i.line); if(!l) return;
    const c = l.colors.find(x => x.name === i.color);
    rows.push([matName(l), l.family, i.color, c && c.code ? c.code : '', i.qty == null ? 1 : i.qty, i.fav ? 1 : 0, i.reorder ? 1 : 0, l.custom ? 1 : 0, String((matStock.prices || {})[l.id] ?? '').replace('.', ',')]);
  });
  matDownload('materiallager_' + new Date().toISOString().slice(0,10) + '.csv', '\ufeff' + rows.map(r => r.map(q).join(';')).join('\r\n'), 'text/csv;charset=utf-8');
}
function matLineOrder(){
  const present = Array.from(new Set(matStock.items.map(i => i.line).concat(matStock.fav_lines))).filter(id => matLine(id));
  const ord = (matStock.line_order || []).filter(id => present.includes(id));
  const rest = present.filter(id => !ord.includes(id)).sort((a,b) => (matStock.fav_lines.includes(b) - matStock.fav_lines.includes(a)) || a.localeCompare(b));
  return ord.concat(rest);
}
function matDiam(l){ return l && l.kind ? l.kind : (l && l.diam ? l.diam : 1.75); }  // v2.39.0: Formlabs Resin/Pulver ('resin'/'powder') statt Filamentdurchmesser
function matMoveLine(id, d){
  const o = matLineOrder(), i = o.indexOf(id);
  if(i < 0) return;
  let j = i + d;
  const dm = matDiam(matLine(id));
  while(j >= 0 && j < o.length && matDiam(matLine(o[j])) !== dm) j += d;
  if(j < 0 || j >= o.length) return;
  const tmp = o[i]; o[i] = o[j]; o[j] = tmp;
  matStock.line_order = o;
  matSaveStock().then(renderMaterial);
}
function matMoveItem(line, color, d){
  const idx = matStock.items.map((x,k) => x.line === line ? k : -1).filter(k => k >= 0);
  const pos = idx.findIndex(k => matStock.items[k].color === color), np = pos + d;
  if(pos < 0 || np < 0 || np >= idx.length) return;
  const a = idx[pos], b = idx[np], tmp = matStock.items[a];
  matStock.items[a] = matStock.items[b]; matStock.items[b] = tmp;
  matSaveStock().then(renderMaterial);
}
function matToggleLineFav(id){
  const f = matStock.fav_lines, i = f.indexOf(id);
  if(i >= 0) f.splice(i,1); else f.push(id);
  matSaveStock().then(renderMaterial);
}
function matToggleItem(line, color){
  const i = matStock.items.findIndex(x => x.line === line && x.color === color);
  if(i >= 0) matStock.items.splice(i,1); else matStock.items.push({line:line, color:color, fav:false, photo:null, qty:1, reorder:false});
  matSaveStock().then(renderMaterial);
}
function matToggleItemFav(line, color){
  const it = matItem(line, color);
  if(it){ it.fav = !it.fav; matSaveStock().then(renderMaterial); }
}
function matQty(line, color, d){
  const it = matItem(line, color);
  if(it){ it.qty = Math.max(0, Math.min(9999, (it.qty == null ? 1 : it.qty) + d)); matSaveStock().then(renderMaterial); }
}
function matToggleReorder(line, color){
  let it = matItem(line, color);
  if(!it){ it = {line:line, color:color, fav:false, photo:null, qty:0, reorder:true}; matStock.items.push(it); }
  else it.reorder = !it.reorder;
  matSaveStock().then(renderMaterial);
}
function matPhoto(line, color){
  const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'image/*';
  inp.onchange = () => {
    const f = inp.files[0]; if(!f) return;
    const img = new Image(), url = URL.createObjectURL(f);
    img.onload = () => {
      const m = 160, sc = Math.min(1, m / Math.max(img.width, img.height));
      const c = document.createElement('canvas'); c.width = Math.round(img.width*sc); c.height = Math.round(img.height*sc);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      const it = matItem(line, color);
      if(it){ it.photo = c.toDataURL('image/jpeg', 0.7); matSaveStock().then(renderMaterial); }
    };
    img.src = url;
  };
  inp.click();
}
function matPhotoRm(line, color){
  const it = matItem(line, color);
  if(it){ it.photo = null; matSaveStock().then(renderMaterial); }
}
function matSetCmp(slot, id){ matCmp[slot] = id || null; renderMaterial(); }
function matCmpFrom(slot, id){ matCmp[slot] = id; matView = 'cmp'; renderMaterial(); }
function matTagsHtml(l){ return l.tags.map(x => '<span class="mt-tag">' + matEsc(t('mat_tag_' + x)) + '</span>').join(''); }
function matColorTile(l, c, inStock, owned){
  const clear = /clear|transparent|translucent/i.test(c.name);
  const ja = matJa;
  const A = ja(l.id) + ',' + ja(c.name);
  const isZero = owned && owned.qty === 0, isLow = owned && owned.min > 0 && (owned.qty == null ? 1 : owned.qty) < owned.min;
  let h = '<div class="mt-col' + (inStock ? ' own' : '') + (isZero ? ' zero' : '') + (isLow ? ' low' : '') + '">';
  if(owned && owned.photo) h += '<img class="mt-photo" src="' + owned.photo + '" alt="">';
  else h += matSpoolSvg(c.hex, l.tags, clear, l.kind);
  h += '<div class="nm">' + matEsc(c.name) + '</div>';
  const nLd = matLoadedCount(l.id, c.name);
  if(nLd) h = h.replace('<div class="mt-col', '<div class="mt-col loaded') + '<span class="mt-inprn" title="' + matEsc(t('mat_loaded_h') + ':\n' + matLoadedWhere(l.id, c.name).join('\n')) + '"><svg viewBox="0 0 12 12" width="11" height="11"><rect x="1.5" y="1.5" width="9" height="9" rx="1.6" fill="none" stroke="currentColor" stroke-width="1.4"/><circle cx="6" cy="6.6" r="1.7" fill="currentColor"/></svg>' + (nLd > 1 ? nLd : '') + '</span>';
  const code = c.code ? (c.code + (c.variant ? ' · ' + c.variant : '')) : '–';
  h += '<div class="cd" title="' + matEsc(t('mat_code')) + '">' + matEsc(code) + '</div>';
  if(owned){
    h += '<div class="qty"><button class="btn-mini" onclick=\'matQty(' + A + ',-1)\'>−</button> <input type="number" min="0" max="9999" value="' + (owned.qty == null ? 1 : owned.qty) + '" title="' + matEsc(t('mat_qty')) + '" onchange=\'matQtySet(' + A + ',this.value)\'> <button class="btn-mini" onclick=\'matQty(' + A + ',1)\'>+</button> ' + (isZero ? '<div class="zl">' + matEsc(t('mat_zero')) + '</div>' : '') + '</div>';
    h += '<div class="minq">' + matEsc(t('mat_min')) + ' <input type="number" min="0" max="9999" value="' + (owned.min || 0) + '" title="' + matEsc(t('mat_min')) + '" onchange=\'matMinSet(' + A + ',this.value)\'></div>';
    h += '<div style="margin-bottom:2px"><button class="btn-mini" title="' + matEsc(t('mat_move_left')) + '" onclick=\'matMoveItem(' + A + ',-1)\'>&#9664;</button> <button class="btn-mini" title="' + matEsc(t('mat_move_right')) + '" onclick=\'matMoveItem(' + A + ',1)\'>&#9654;</button></div>';
    h += '<button class="mt-star fv' + (owned.fav ? ' on' : '') + '" title="' + matEsc(t('mat_fav')) + '" onclick=\'matToggleItemFav(' + A + ')\'>&#9733;</button>';
    h += '<button class="btn-mini" title="' + matEsc(t('mat_reorder')) + '" onclick=\'matToggleReorder(' + A + ')\'><span class="emo keep">&#128722;</span></button>';
    if(owned.photo) h += '<button class="btn-mini" title="' + matEsc(t('mat_photo_rm')) + '" onclick=\'matPhotoRm(' + A + ')\'>&#8856;</button>';
    h += '<button class="btn-mini" title="' + matEsc(t('mat_remove')) + '" onclick=\'matToggleItem(' + A + ')\'>&#10005;</button>';
  } else {
    h += '<button class="btn-mini" onclick=\'matToggleItem(' + A + ')\'>' + (inStock ? '&#10003; ' + matEsc(t('mat_in_stock')) : '+ ' + matEsc(t('mat_add'))) + '</button>';
    h += '<button class="btn-mini" title="' + matEsc(t('mat_reorder')) + '" onclick=\'matToggleReorder(' + A + ')\'><span class="emo keep">&#128722;</span></button>';
  }
  return h + '</div>';
}
function matPropsTable(l){
  let h = matTempBar(l) + '<table class="mt-props">';
  for(const [k,lab] of MAT_PROPS){
    if(MAT_PS_KEYS.includes(k)) continue;
    const v = matFmt(l,k); if(!v) continue;
    h += '<tr' + (['tm','hdt','vicat','tg'].includes(k) ? ' class="mt-hl"' : '') + '><th>' + matEsc(t(lab)) + '</th><td>' + matEsc(v) + '</td></tr>';
  }
  return h + '<tr><th>' + matEsc(t('mat_p_tags')) + '</th><td>' + (matTagsHtml(l) || '–') + '</td></tr></table>' + matPrintHtml(l);
}
// Empfohlene Druckeinstellungen (Duese/Bett/Trocknen/Gehaeuse aus den Materialdaten, Lueffer/Geschwindigkeit/Platte/Hinweis typisch je Materialfamilie)
const MAT_PS_KEYS = ['noz','bed','dry','hard','enc'];
const MAT_PS = {PLA:{fan:'100 %', sp:'norm', pl:'Textured PEI / Smooth PEI'}, PETG:{fan:'30–60 %', sp:'norm', pl:'Textured PEI', glue:1, n:'PETG'}, PET:{fan:'30–60 %', sp:'norm', pl:'Textured PEI', glue:1, n:'PETG'},
  CPE:{fan:'30–60 %', sp:'norm', pl:'Textured PEI', glue:1, n:'PETG'}, ABS:{fan:'0–20 %', sp:'norm', pl:'Engineering Plate / Smooth PEI', glue:1}, ASA:{fan:'0–20 %', sp:'norm', pl:'Engineering Plate / Smooth PEI', glue:1},
  PC:{fan:'0–20 %', sp:'norm', pl:'Engineering Plate', glue:1}, PA:{fan:'0–30 %', sp:'norm', pl:'Engineering Plate', glue:1}, PPA:{fan:'0–30 %', sp:'norm', pl:'Engineering Plate', glue:1, n:'PA'},
  TPU:{fan:'50–100 %', sp:'slow', pl:'Textured PEI'}, PVA:{fan:'100 %', sp:'slow', pl:'Textured PEI'}, PP:{fan:'0–30 %', sp:'norm', pl:'PP tape / Engineering Plate'}};
function matPrintHtml(l){
  const rows = [];
  MAT_PROPS.forEach(([k,lab]) => { if(!MAT_PS_KEYS.includes(k)) return; const v = matFmt(l,k); if(v) rows.push([t(lab), v]); });
  const f = MAT_PS[l.family];
  if(f){
    rows.push([t('mat_ps_fan'), f.fan]);
    rows.push([t('mat_ps_speed'), t('mat_ps_sp_' + f.sp)]);
    rows.push([t('mat_ps_plate'), f.pl + (f.glue ? ' ' + t('mat_ps_glue') : '')]);
    rows.push([t('mat_ps_note'), t('mat_ps_note_' + (f.n || l.family))]);
  }
  if(!rows.length) return '';
  return '<div class="mt-ps"><div class="mt-ttitle" style="font-size:12px;font-weight:600;color:var(--text)">' + matEsc(t('mat_ps_h')) + (f ? ' <span class="dim" style="font-weight:400">(' + matEsc(t('mat_ps_typ')) + ')</span>' : '') + '</div><table class="mt-props">'
    + rows.map(r => '<tr><th>' + matEsc(r[0]) + '</th><td>' + matEsc(r[1]) + '</td></tr>').join('') + '</table></div>';
}
function matCardHead(l, nShown){
  const fav = matStock.fav_lines.includes(l.id);
  const ja = matJa(l.id);
  let h = '<button class="mt-star' + (fav ? ' on' : '') + '" title="' + matEsc(t('mat_fav')) + '" onclick="event.preventDefault();event.stopPropagation();matToggleLineFav(' + ja + ')">&#9733;</button>'
    + '<span class="mt-name">' + matEsc(matName(l)) + '</span><span class="mt-fam">' + matEsc(l.family) + '</span>';
  if(l.custom) h += '<span class="mt-fam" style="color:var(--accent)">' + matEsc(t('mat_custom')) + '</span>';
  if(l.brand !== 'custom' && !l.custom){ const bn = MAT_BRANDS.find(b => b[0] === (l.brand || 'bambu')); if(bn) h += '<span class="mt-fam" style="color:var(--accent)">' + matEsc(bn[1]) + '</span>'; }
  h += '<span class="mt-fam">' + (l.kind ? matEsc(t('mat_kind_' + l.kind)) : String(matDiam(l)).replace('.', ',') + ' mm') + '</span>' + matTempBadges(l);
  h += '<span style="color:var(--text-dim);font-size:12px">' + matEsc(t('mat_colors_n', {n:(nShown == null ? l.colors.length : nShown)})) + '</span>';
  if(l.custom) h += '<button class="btn-mini" onclick="event.preventDefault();event.stopPropagation();matFormOpen(' + ja + ')">' + matEsc(t('mat_edit')) + '</button>'
    + '<button class="btn-mini" onclick="event.preventDefault();event.stopPropagation();matCustomDelete(' + ja + ')">' + matEsc(t('mat_delete')) + '</button>';
  return h;
}
function matRenderStock(){
  const byLine = {};
  matStock.items.forEach(i => { (byLine[i.line] = byLine[i.line] || []).push(i); });
  const allIds = matLineOrder();
  let rolls = 0; matStock.items.forEach(i => { rolls += (i.qty == null ? 1 : i.qty); });
  let h = '<div class="mt-note">' + matEsc(t('mat_total_rolls', {n:rolls})) + '</div>' + matLoadedExtra();
  if(!allIds.length) return h + '<div class="mt-empty">' + matEsc(t('mat_empty_stock')) + '</div>';
  [1.75, 2.85, 'resin', 'powder'].forEach(dm => {
  const all = allIds.filter(id => matDiam(matLine(id)) === dm);
  if(!all.length) return;
  let nd = 0; all.forEach(id => { (byLine[id] || []).forEach(i => { nd += (i.qty == null ? 1 : i.qty); }); });
  h += '<h3 class="mt-diam">' + matEsc(typeof dm === 'string' ? t('mat_kind_h', {k:t('mat_kind_' + dm), n:nd}) : t('mat_diam_h', {d:String(dm).replace('.', ','), n:nd})) + '</h3><div class="mt-cards">';
  all.forEach((id, n) => {
    const l = matLine(id);
    const items = byLine[id] || [];
    // Typen mit wenigen Farben stehen nebeneinander (mehrere Zeilen werden zusammengefasst)
    const small = items.length <= 5;
    h += '<div class="mt-card' + (small ? ' sm' : '') + '"' + (small ? ' style="--n:' + Math.max(2, items.length) + '"' : '') + '><div class="mt-head">' + matCardHead(l, items.length)
      + '<span style="margin-left:auto"><button class="btn-mini" title="' + matEsc(t('mat_move_up')) + '"' + (n === 0 ? ' disabled' : '') + ' onclick="matMoveLine(' + matJa(id) + ',-1)">&#9650;</button> <button class="btn-mini" title="' + matEsc(t('mat_move_down')) + '"' + (n === all.length - 1 ? ' disabled' : '') + ' onclick="matMoveLine(' + matJa(id) + ',1)">&#9660;</button></span></div><div class="mt-body">' + matPriceHtml(l, false) + '<div class="mt-grid">';
    for(const it of items){
      const c = l.colors.find(x => x.name === it.color) || {name:it.color, hex:[], code:null, variant:null};
      h += matColorTile(l, c, true, it);
    }
    h += '</div><details class="mt-par"><summary>' + matEsc(t('mat_param')) + '</summary>'
      + '<div style="margin-bottom:8px"><button class="btn-mini" onclick="matCmpFrom(0,' + matJa(l.id) + ')">' + matEsc(t('mat_cmp_set_a')) + '</button> <button class="btn-mini" onclick="matCmpFrom(1,' + matJa(l.id) + ')">' + matEsc(t('mat_cmp_set_b')) + '</button></div>'
      + matPropsTable(l) + '</details></div></div>';
  });
  h += '</div>';
  });
  return h;
}
function matRenderOrder(){
  const rows = [];
  matStock.items.filter(matNeedsOrder).forEach(i => {
    const l = matLine(i.line); if(!l) return;
    const c = l.colors.find(x => x.name === i.color) || {name:i.color, hex:[], code:null, variant:null};
    rows.push({l:l, c:c, it:i});
  });
  if(!rows.length) return '<div class="mt-empty">' + matEsc(t('mat_order_empty')) + '</div>';
  rows.sort((a,b) => a.l.id.localeCompare(b.l.id) || a.c.name.localeCompare(b.c.name));
  let h = '<div class="mt-bar"><button class="btn" onclick="matOrderCopy()">' + matEsc(t('mat_order_copy')) + '</button> <span class="mt-note" style="margin:8px 0">' + matEsc(t('mat_order_n', {n:rows.length})) + '</span></div>';
  h += '<table class="mt-props"><tr><th></th><th>' + matEsc(t('mat_title')) + '</th><th>' + matEsc(t('mat_code')) + '</th><th>' + matEsc(t('mat_qty')) + '</th><th></th></tr>';
  for(const r of rows){
    const A = matJa(r.l.id) + ',' + matJa(r.c.name);
    h += '<tr><td style="width:56px">' + (r.it.photo ? '<img class="mt-photo" style="width:44px;height:44px;border-radius:50%;object-fit:cover" src="' + r.it.photo + '" alt="">' : '<div style="width:44px">' + matSpoolSvg(r.c.hex, r.l.tags, /clear|transparent|translucent/i.test(r.c.name), r.l.kind) + '</div>') + '</td>'
      + '<td>' + matEsc(matName(r.l)) + ' – <b>' + matEsc(r.c.name) + '</b></td><td style="font-family:var(--mono)">' + matEsc(r.c.code || '–') + '</td><td>' + (r.it.qty == null ? 1 : r.it.qty) + (r.it.min > 0 ? ' / ' + matEsc(t('mat_min')) + ' ' + r.it.min : '') + '</td>'
      + '<td>' + (r.it.reorder ? '<button class="btn-mini" onclick=\'matToggleReorder(' + A + ')\'>' + matEsc(t('mat_order_unmark')) + '</button> ' : '') + (r.it.min > 0 && (r.it.qty == null ? 1 : r.it.qty) < r.it.min ? '<span class="mt-temp" style="--tc:#ff6b6b">' + matEsc(t('mat_order_auto')) + '</span>' : '') + '</td></tr>';
  }
  return h + '</table>';
}
function matOrderCopy(){
  const lines = [];
  matStock.items.filter(matNeedsOrder).forEach(i => {
    const l = matLine(i.line); if(!l) return;
    const c = l.colors.find(x => x.name === i.color);
    lines.push(matName(l) + ' – ' + i.color + (c && c.code ? ' (' + c.code + ')' : '') + ' – ' + t('mat_qty') + ': ' + (i.qty == null ? 1 : i.qty));
  });
  lines.sort();
  const txt = lines.join('\n');
  const done = () => alert(t('mat_order_copied'));
  if(navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(done, () => prompt('', txt));
  else prompt('', txt);
}
function matRenderDb(){
  const fams = Array.from(new Set(matAllLines().map(l => l.family)));
  return '<div class="mt-bar"><input type="search" value="' + matEsc(matQ) + '" placeholder="' + matEsc(t('mat_search')) + '" oninput="matQ=this.value;matRerenderList()">'
    + '<select onchange="matBrand=this.value;matRerenderList()"><option value="">' + matEsc(t('mat_brand_all')) + '</option>'
    + MAT_BRANDS.concat([['custom',t('mat_custom')]]).map(b => '<option value="' + b[0] + '"' + (b[0] === matBrand ? ' selected' : '') + '>' + matEsc(b[1]) + '</option>').join('') + '</select>'
    + '<select onchange="matFam=this.value;matRerenderList()"><option value="">' + matEsc(t('mat_all')) + '</option>'
    + fams.map(f => '<option' + (f === matFam ? ' selected' : '') + '>' + matEsc(f) + '</option>').join('') + '</select>'
    + '<button class="btn" onclick="matFormOpen(null)">+ ' + matEsc(t('mat_new')) + '</button></div><div id="matList"></div>';
}
function matRerenderList(){
  const q = matQ.trim().toLowerCase(), box = document.getElementById('matList');
  if(!box) return;
  let h = '';
  for(const l of matAllLines()){
    if(matFam && l.family !== matFam) continue;
    if(matBrand && (l.brand || (l.custom ? 'custom' : 'bambu')) !== matBrand) continue;
    const cols = q ? l.colors.filter(c => c.name.toLowerCase().includes(q) || (c.code || '').includes(q)) : l.colors;
    if(q && !cols.length && !matName(l).toLowerCase().includes(q)) continue;
    const shown = (q && cols.length) ? cols : l.colors;
    const ja = matJa(l.id);
    h += '<details class="mt-card"' + ((matOpen[l.id] || q) ? ' open' : '') + ' ontoggle="matOpen[' + ja + ']=this.open"><summary>' + matCardHead(l) + '</summary><div class="mt-body">'
      + matPriceHtml(l, true)
      + '<div style="margin-bottom:8px"><button class="btn-mini" onclick="matCmpFrom(0,' + ja + ')">' + matEsc(t('mat_cmp_set_a')) + '</button> <button class="btn-mini" onclick="matCmpFrom(1,' + ja + ')">' + matEsc(t('mat_cmp_set_b')) + '</button></div>'
      + matPropsTable(l) + '<div class="mt-grid">';
    if(matOpen[l.id] || q) for(const c of shown) h += matColorTile(l, c, matHas(l.id, c.name), matItem(l.id, c.name) || null);
    h += '</div></div></details>';
  }
  box.innerHTML = h || '<div class="mt-empty">–</div>';
  box.querySelectorAll('details.mt-card').forEach(d => {
    d.addEventListener('toggle', () => { if(d.open && !d.querySelector('.mt-col')) matRerenderList(); });
  });
}
function matRenderCmp(){
  const inSt = new Set(matStock.items.map(i => i.line)), all = matAllLines();
  const o1 = (l, sel) => '<option value="' + matEsc(l.id) + '"' + (l.id === sel ? ' selected' : '') + '>' + matEsc(matName(l)) + '</option>';
  const opts = (sel) => '<option value="">–</option>' + '<optgroup label="' + matEsc(t('mat_cmp_stock')) + '">' + all.filter(l => inSt.has(l.id)).map(l => o1(l, sel)).join('') + '</optgroup>'
    + '<optgroup label="' + matEsc(t('mat_cmp_other')) + '">' + all.filter(l => !inSt.has(l.id)).map(l => o1(l, sel)).join('') + '</optgroup>';
  let h = '<div class="mt-cmpsel"><span>' + matEsc(t('mat_cmp_a')) + '</span><select onchange="matSetCmp(0,this.value)">' + opts(matCmp[0]) + '</select>'
    + '<span>' + matEsc(t('mat_cmp_b')) + '</span><select onchange="matSetCmp(1,this.value)">' + opts(matCmp[1]) + '</select></div>';
  const a = matCmp[0] && matLine(matCmp[0]), b = matCmp[1] && matLine(matCmp[1]);
  if(!a || !b) return h + '<div class="mt-empty">' + matEsc(t('mat_cmp_pick')) + '</div>';
  h += '<table class="mt-props cmp"><tr><th></th><th>' + matEsc(matName(a)) + '</th><th>' + matEsc(matName(b)) + '</th></tr>';
  h += '<tr><th></th><td>' + matSpoolSvg((a.colors.find(c => c.hex.length) || {}).hex, a.tags, false, a.kind) + '</td><td>' + matSpoolSvg((b.colors.find(c => c.hex.length) || {}).hex, b.tags, false, b.kind) + '</td></tr>';
  h += '<tr><th>' + matEsc(t('mat_p_colors')) + '</th><td>' + a.colors.length + '</td><td>' + b.colors.length + '</td></tr>';
  for(const [k,lab,unit,better] of MAT_PROPS){
    const va = a.props[k], vb = b.props[k];
    if((va === undefined || va === null) && (vb === undefined || vb === null)) continue;
    let ca = '', cb = '';
    if(better === 'max' && typeof va === 'number' && typeof vb === 'number' && va !== vb){ if(va > vb) ca = 'best'; else cb = 'best'; }
    h += '<tr><th>' + matEsc(t(lab)) + '</th><td class="' + ca + '">' + matEsc(matFmt(a,k)) + '</td><td class="' + cb + '">' + matEsc(matFmt(b,k)) + '</td></tr>';
  }
  h += '<tr><th>' + matEsc(t('mat_p_tags')) + '</th><td>' + (matTagsHtml(a) || '–') + '</td><td>' + (matTagsHtml(b) || '–') + '</td></tr></table>';
  return h + '<div class="mt-note">' + matEsc(t('mat_best_note')) + '</div>';
}
// ---- Eigene Materialien ----
function matFormOpen(id){
  const src = id ? matLine(id) : null;
  matForm = src ? JSON.parse(JSON.stringify(src)) : {id:'', family:'', props:{}, tags:[], colors:[{name:'', hex:['808080'], code:''}]};
  matForm._orig = id || null;
  matView = 'db'; renderMaterial();
}
function matFormCancel(){ matForm = null; renderMaterial(); }
function matFormCollect(){
  const g = (i) => { const e = document.getElementById(i); return e ? e.value.trim() : ''; };
  const f = matForm; if(!f) return;
  f.id = g('mfName'); f.family = g('mfFam'); f.diam = parseFloat(g('mfDiam')) || 1.75;
  const props = {};
  for(const k of MAT_NUM_KEYS){ const v = g('mf_' + k); if(v !== '' && !isNaN(Number(v))) props[k] = Number(v); }
  for(const k of ['noz','bed','dry']){
    const a = g('mf_' + k + '0'), b = g('mf_' + k + '1');
    if(a !== '' && b !== '' && !isNaN(Number(a)) && !isNaN(Number(b))) props[k] = [Number(a), Number(b)];
  }
  const hd = g('mf_hard'); if(hd !== '') props.hard = Number(hd);
  const en = g('mf_enc'); if(en !== '') props.enc = Number(en);
  const sh = g('mf_shore'); if(sh) props.shore = sh;
  f.props = props;
  f.tags = MAT_TAGS.filter(x => { const e = document.getElementById('mft_' + x); return e && e.checked; });
  const cols = [];
  document.querySelectorAll('.mf-col').forEach(r => {
    cols.push({name:r.querySelector('.mfc-n').value.trim(), hex:[r.querySelector('.mfc-h').value.replace('#','').toUpperCase()], code:r.querySelector('.mfc-c').value.trim()});
  });
  f.colors = cols;
}
function matFormAddColor(){ matFormCollect(); matForm.colors.push({name:'', hex:['808080'], code:''}); renderMaterial(); }
function matFormRmColor(i){ matFormCollect(); matForm.colors.splice(i,1); renderMaterial(); }
function matFormSave(){
  matFormCollect();
  const f = matForm, err = document.getElementById('mfErr');
  const dup = matAllLines().some(l => l.id === f.id && l.id !== f._orig);
  if(!f.id || dup){ err.textContent = t('mat_f_err_name'); return; }
  const cl = {id:f.id, family:f.family || t('mat_custom'), props:f.props, tags:f.tags, custom:true, diam:f.diam || 1.75, brand:'custom',
    colors:f.colors.filter(c => c.name).map(c => ({name:c.name, hex:c.hex, code:c.code || null, variant:null}))};
  const list = matStock.custom_lines;
  if(f._orig){
    const i = list.findIndex(l => l.id === f._orig);
    if(i >= 0) list[i] = cl;
    if(f._orig !== cl.id){
      matStock.items.forEach(it => { if(it.line === f._orig) it.line = cl.id; });
      matStock.fav_lines = matStock.fav_lines.map(x => x === f._orig ? cl.id : x);
    }
  } else list.push(cl);
  matForm = null;
  matSaveStock().then(renderMaterial);
}
function matCustomDelete(id){
  if(!confirm(t('mat_del_confirm', {name:id}))) return;
  matStock.custom_lines = matStock.custom_lines.filter(l => l.id !== id);
  matStock.items = matStock.items.filter(i => i.line !== id);
  matStock.fav_lines = matStock.fav_lines.filter(x => x !== id);
  matSaveStock().then(renderMaterial);
}
function matRenderForm(){
  const f = matForm, inp = (id, v, w) => '<input id="' + id + '" value="' + matEsc(v == null ? '' : v) + '" style="width:' + (w || 90) + 'px">';
  const P = f.props;
  let h = '<div class="mt-card"><div class="mt-body" style="padding-top:16px"><div class="mt-form">';
  h += '<label>' + matEsc(t('mat_f_name')) + '</label>' + inp('mfName', f.id, 240)
     + '<label>' + matEsc(t('mat_f_family')) + '</label>' + inp('mfFam', f.family, 140)
     + '<label>' + matEsc(t('mat_f_diam')) + '</label><select id="mfDiam"><option value="1.75"' + (matDiam(f) === 1.75 ? ' selected' : '') + '>1,75 mm</option><option value="2.85"' + (matDiam(f) === 2.85 ? ' selected' : '') + '>2,85 mm</option></select>';
  for(const k of MAT_NUM_KEYS){
    const lab = MAT_PROPS.find(p => p[0] === k);
    h += '<label>' + matEsc(t(lab[1])) + ' (' + lab[2] + ')</label>' + inp('mf_' + k, P[k], 90);
  }
  for(const k of ['noz','bed','dry']){
    const lab = MAT_PROPS.find(p => p[0] === k), v = P[k] || ['',''];
    h += '<label>' + matEsc(t(lab[1])) + ' (' + (k === 'dry' ? '°C / h' : '°C') + ')</label><span>' + inp('mf_' + k + '0', v[0], 70) + ' – ' + inp('mf_' + k + '1', v[1], 70) + '</span>';
  }
  h += '<label>' + matEsc(t('mat_p_shore')) + '</label>' + inp('mf_shore', P.shore, 90);
  h += '<label>' + matEsc(t('mat_p_hard')) + '</label><select id="mf_hard"><option value="">–</option><option value="0"' + (P.hard === 0 ? ' selected' : '') + '>' + matEsc(t('mat_hard_0')) + '</option><option value="1"' + (P.hard === 1 ? ' selected' : '') + '>' + matEsc(t('mat_hard_1')) + '</option></select>';
  h += '<label>' + matEsc(t('mat_p_enc')) + '</label><select id="mf_enc"><option value="">–</option>' + [0,1,2].map(n => '<option value="' + n + '"' + (P.enc === n ? ' selected' : '') + '>' + matEsc(t('mat_enc_' + n)) + '</option>').join('') + '</select>';
  h += '</div><div style="margin:12px 0"><b>' + matEsc(t('mat_p_tags')) + '</b><br>'
     + MAT_TAGS.map(x => '<label class="mt-chk"><input type="checkbox" id="mft_' + x + '"' + (f.tags.includes(x) ? ' checked' : '') + '> ' + matEsc(t('mat_tag_' + x)) + '</label>').join('') + '</div>';
  h += '<div><b>' + matEsc(t('mat_f_colors')) + '</b></div>';
  f.colors.forEach((c, i) => {
    h += '<div class="mf-col"><input class="mfc-n" placeholder="' + matEsc(t('mat_f_colname')) + '" value="' + matEsc(c.name) + '"> <input class="mfc-h" type="color" value="#' + ((c.hex && c.hex[0]) || '808080') + '"> <input class="mfc-c" placeholder="' + matEsc(t('mat_f_code')) + '" value="' + matEsc(c.code || '') + '" style="width:130px"> <button class="btn-mini" onclick="matFormRmColor(' + i + ')">&#10005;</button></div>';
  });
  h += '<div style="margin:8px 0"><button class="btn-mini" onclick="matFormAddColor()">+ ' + matEsc(t('mat_f_addcolor')) + '</button></div>';
  h += '<div id="mfErr" style="color:var(--danger);min-height:18px;font-size:12px"></div>';
  h += '<button class="btn" onclick="matFormSave()">' + matEsc(t('mat_save')) + '</button> <button class="btn btn-ghost" onclick="matFormCancel()">' + matEsc(t('mat_cancel')) + '</button>';
  return h + '</div></div>';
}
