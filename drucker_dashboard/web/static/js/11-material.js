

// ======================================================================
// Material-Reiter (Bestand / Datenbank / Vergleich)
// Eigene Materialien, Rollen-Lagerbestand, Nachbestellliste
// Datenquellen: siehe MATERIAL_DB im Backend. Vorschaubilder sind
// generierte Spulen-Illustrationen (matSpoolSvg), keine Produktfotos.
// ======================================================================
let matDb = null, matStock = {items:[], fav_lines:[], custom_lines:[]}, matView = 'stock';
let matCmp = [null, null], matQ = '', matFam = '', matBrand = '', matGid = 0, matOpen = {}, matForm = null;
const MAT_BRANDS = [['bambu','Bambu Lab'],['ultimaker','UltiMaker'],['creality','Creality'],['recreus','Recreus'],['esun','eSUN'],['polymaker','Polymaker'],['sunlu','SUNLU'],['primaselect','PrimaCreator PrimaSelect'],['kexcelled','KEXCELLED'],['formlabs','Formlabs']];
// Temperaturen sichtbar machen: Farbe nach Temperatur (kalt = blau ... heiss = rot), Skala 0-400 °C
function matTempCol(c){ const k = Math.max(0, Math.min(1, (c - 150)/190)); return 'hsl(' + Math.round(205 - 205*k) + ',78%,52%)'; }
// Temperaturstabilitaet des fertigen Teils. Fehlen HDT/Vicat im Datenblatt, wird ein typischer Wert der Materialfamilie ergaenzt (als "typisch" gekennzeichnet)
const MAT_TYP = {PLA:{hdt:55, vicat:58}, PETG:{hdt:70, vicat:80}, PET:{hdt:70, vicat:80}, ABS:{hdt:90, vicat:100}, ASA:{hdt:95, vicat:100}, PC:{hdt:125, vicat:145}, PA:{hdt:70}, PP:{hdt:60, vicat:90}, CPE:{hdt:70, vicat:90}, PPS:{hdt:260}};
function matVals(l){
  const pr = l.props || {}, ty = MAT_TYP[l.family] || {}, out = {};
  ['hdt','vicat','tg','tm'].forEach(k => { if(pr[k]) out[k] = {v:pr[k], typ:false}; else if(ty[k]) out[k] = {v:ty[k], typ:true}; });
  return out;
}
function matStab(l){
  const v = matVals(l), k = ['hdt','vicat','tg','tm'].find(q => v[q]); return k ? {v:v[k].v, k:k, typ:v[k].typ} : null;
}
function matTempBadges(l){
  const st = matStab(l);
  if(!st) return '';
  return '<span class="mt-temp" style="--tc:' + matTempCol(st.v + 60) + '" title="' + matEsc(t('mat_p_' + st.k) + (st.typ ? ' (' + t('mat_typ') + ')' : '')) + '">' + matEsc(t('mat_badge_stab', {v:(st.typ ? '~' : '') + st.v})) + '</span>';
}
function matTempBar(l){
  const v = matVals(l), st = matStab(l), MAX = 300;
  if(!st) return '';
  const pc = x => (Math.max(0, Math.min(MAX, x))/MAX*100).toFixed(1) + '%';
  const marks = [['hdt','mt-thdt'],['vicat','mt-tvic'],['tg','mt-ttg'],['tm','mt-ttm']].filter(m => v[m[0]]);
  let h = '<div class="mt-tbar"><div class="mt-ttitle">' + matEsc(t('mat_t_stab')) + '</div><div class="mt-tscale">';
  h += '<span class="mt-tband mt-tnoz" style="left:0;width:' + (st.v/MAX*100).toFixed(1) + '%;background:linear-gradient(90deg,' + matTempCol(150) + ',' + matTempCol(st.v + 60) + ')"></span>';
  marks.forEach(m => { h += '<span class="mt-tmark ' + m[1] + '" style="left:' + pc(v[m[0]].v) + '" title="' + matEsc(t('mat_p_' + m[0]) + ' ' + v[m[0]].v + ' °C') + '"></span>'; });
  h += '</div><div class="mt-tticks">' + [0,100,200,300].map(x => '<span style="left:' + pc(x) + '">' + x + '</span>').join('') + '</div><div class="mt-tleg">';
  marks.forEach(m => { const q = v[m[0]], b = m[0] === st.k; h += '<span><i class="' + m[1] + '"></i>' + (b ? '<b>' : '') + matEsc(t('mat_p_' + m[0])) + ' ' + (q.typ ? '~' : '') + q.v + ' °C' + (q.typ ? ' (' + matEsc(t('mat_typ')) + ')' : '') + (b ? '</b>' : '') + '</span>'; });
  if(!v.tm) h += '<span class="dim">' + matEsc(t('mat_t_amorph')) + '</span>';
  return h + '</div></div>';
}
const MAT_PROPS = [
  ['tm','mat_p_tm','°C',null],['tg','mat_p_tg','°C',null],['vicat','mat_p_vicat','°C','max'],
  ['hdt','mat_p_hdt','°C','max'],['dens','mat_p_dens','g/cm³',null],['shore','mat_p_shore','',null],
  ['ts','mat_p_ts','MPa','max'],
  ['el','mat_p_el','%','max'],['em','mat_p_em','MPa','max'],['fs','mat_p_fs','MPa','max'],
  ['imp','mat_p_imp','kJ/m²','max'],['noz','mat_p_noz','°C',null],['bed','mat_p_bed','°C',null],
  ['dry','mat_p_dry','',null],['hard','mat_p_hard','',null],['enc','mat_p_enc','',null]
];
const MAT_NUM_KEYS = ['tm','tg','vicat','hdt','dens','ts','el','em','fs','imp'];
const MAT_TAGS = ['matte','silk','multicolor','tough','metal','sparkle','marble','foaming','wood','glow','translucent','cf','gf','abrasive','solvent','uv','hightemp','flame','flex','hygro','soluble','support'];
function matEsc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function matJa(s){ return JSON.stringify(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
function matAllLines(){ return (matDb ? matDb.lines : []).concat(matStock.custom_lines || []); }
function matHas(line, color){ return matStock.items.some(i => i.line === line && i.color === color); }
function matItem(line, color){ return matStock.items.find(i => i.line === line && i.color === color); }
function matLine(id){ return matAllLines().find(l => l.id === id); }
// Bambu-Sorten tragen den Hersteller nicht im Namen - in Listen ohne Hersteller-Schild voranstellen
function matName(l){ return l && !l.custom && (l.brand || 'bambu') === 'bambu' ? 'Bambu Lab ' + l.id : (l ? l.id : ''); }
function matFmt(l, k){
  const v = l.props[k];
  if(v === undefined || v === null || v === '') return '';
  if(k === 'noz' || k === 'bed') return v[0] + ' – ' + v[1] + ' °C';
  if(k === 'dry') return v[0] + ' °C / ' + v[1] + ' h';
  if(k === 'hard') return t('mat_hard_' + v);
  if(k === 'enc') return t('mat_enc_' + v);
  const unit = MAT_PROPS.find(p => p[0] === k)[2];
  return (v + ' ' + unit).trim();
}
// Resin = Flasche mit Fluessigkeit + Tropfen, Pulver = Dose mit Pulverhaufen (statt Filamentspule)
function matKindSvg(kind, hexes, tags, isClear){
  const id = 'mg' + (++matGid);
  const hx = (hexes && hexes.length) ? hexes.map(h => '#' + h) : null;
  const col = hx ? hx[0] : '#6b7380';
  const clear = (tags || []).includes('translucent') || isClear;
  const op = clear ? ' fill-opacity=".6"' : '';
  let s = '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="' + id + 's" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity=".45"/><stop offset=".35" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".3"/></linearGradient></defs>';
  s += '<circle cx="32" cy="32" r="30" fill="#20252c" stroke="#3a4250" stroke-width="1.5"/>';
  if(kind === 'resin'){
    s += '<rect x="26" y="9" width="12" height="7" rx="2" fill="#2b313a" stroke="#4a5362"/>';
    s += '<path d="M27 16h10v5c0 2 7 4 7 9v22a3 3 0 0 1-3 3H23a3 3 0 0 1-3-3V30c0-5 7-7 7-9z" fill="#161a20" stroke="#4a5362" stroke-width="1.4"/>';
    s += '<path d="M21.5 36h21v16a1.8 1.8 0 0 1-1.8 1.8H23.3A1.8 1.8 0 0 1 21.5 52z" fill="' + col + '"' + op + '/>';
    s += '<path d="M21.5 36h21v16a1.8 1.8 0 0 1-1.8 1.8H23.3A1.8 1.8 0 0 1 21.5 52z" fill="url(#' + id + 's)"/>';
    s += '<path d="M32 40c-3 3.5-4.2 5.4-4.2 7.2a4.2 4.2 0 0 0 8.4 0c0-1.8-1.2-3.7-4.2-7.2z" fill="#fff" fill-opacity=".28"/>';
  } else {
    s += '<rect x="15" y="14" width="34" height="8" rx="2.5" fill="#2b313a" stroke="#4a5362"/>';
    s += '<path d="M17 22h30v28a4 4 0 0 1-4 4H21a4 4 0 0 1-4-4z" fill="#161a20" stroke="#4a5362" stroke-width="1.4"/>';
    s += '<path d="M18.5 38c4-5 8-8 13.5-8s9.5 3 13.5 8v12a2.5 2.5 0 0 1-2.5 2.5h-22A2.5 2.5 0 0 1 18.5 50z" fill="' + col + '"' + op + '/>';
    s += '<path d="M18.5 38c4-5 8-8 13.5-8s9.5 3 13.5 8v12a2.5 2.5 0 0 1-2.5 2.5h-22A2.5 2.5 0 0 1 18.5 50z" fill="url(#' + id + 's)"/>';
    s += '<g fill="#fff" fill-opacity=".55"><circle cx="26" cy="38" r=".9"/><circle cx="33" cy="35" r=".9"/><circle cx="39" cy="40" r=".9"/><circle cx="29" cy="45" r=".9"/><circle cx="37" cy="47" r=".9"/><circle cx="23" cy="48" r=".9"/></g>';
  }
  return s + '</svg>';
}
function matSpoolSvg(hexes, tags, isClear, kind){
  if(kind) return matKindSvg(kind, hexes, tags, isClear);
  const id = 'mg' + (++matGid);
  const hx = (hexes && hexes.length) ? hexes.map(h => '#' + h) : null;
  let fill;
  if(!hx) fill = '#3a4250';
  else if(hx.length === 1) fill = hx[0];
  else fill = 'url(#' + id + 'g)';
  const stops = hx && hx.length > 1 ? hx.map((h,i) => '<stop offset="' + Math.round(i*100/(hx.length-1)) + '%" stop-color="' + h + '"/>').join('') : '';
  const shiny = tags.some(x => ['silk','metal','sparkle','marble'].includes(x));
  const clear = tags.includes('translucent') || isClear;
  const glow = tags.includes('glow');
  let s = '<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">';
  s += '<defs>' + (stops ? '<linearGradient id="' + id + 'g" x1="0" y1="0" x2="1" y2="1">' + stops + '</linearGradient>' : '')
     + '<linearGradient id="' + id + 's" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".45" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".25"/></linearGradient></defs>';
  s += '<circle cx="32" cy="32" r="30" fill="#20252c" stroke="' + (glow ? '#7dff9a' : '#3a4250') + '" stroke-width="' + (glow ? 2.5 : 1.5) + '"/>';
  s += '<circle cx="32" cy="32" r="24" fill="' + fill + '"' + (clear ? ' fill-opacity=".55"' : '') + '/>';
  if(shiny) s += '<circle cx="32" cy="32" r="24" fill="url(#' + id + 's)"/>';
  if(tags.includes('sparkle')) s += '<g fill="#fff" fill-opacity=".8"><circle cx="20" cy="22" r="1"/><circle cx="40" cy="16" r="1.2"/><circle cx="46" cy="38" r="1"/><circle cx="26" cy="44" r="1.1"/><circle cx="36" cy="30" r=".8"/></g>';
  s += '<circle cx="32" cy="32" r="9" fill="#12151a" stroke="#3a4250"/><circle cx="32" cy="32" r="3" fill="#0a0c0f"/>';
  if(!hx) s += '<text x="32" y="38" text-anchor="middle" font-size="18" fill="#8891a0">?</text>';
  return s + '</svg>';
}
function matSaveStock(){
  return fetch('/api/materials/stock', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(matStock)})
    .then(r => r.json()).then(d => { if(d && d.items) matStock = d; }).catch(() => {});
}
