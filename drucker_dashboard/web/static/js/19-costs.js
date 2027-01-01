// Kostenangaben (Material + Strom) und deren Einstellungen
function formatEuro(value){
  if(value === undefined || value === null) return '';
  return value.toLocaleString(currentLang, {style:'currency', currency:'EUR'});
}

// Eine Zeile "Material ... · Strom ... · Summe ..."; leer, wenn nichts berechnet werden konnte
function costHtml(cost){
  if(!cost) return '';
  const parts = [];
  if(cost.material_eur !== null){
    parts.push(escapeHtmlP(t('cost_material')) + ' ' + cost.amount.toLocaleString(currentLang) + ' ' + cost.unit + ': ' + formatEuro(cost.material_eur));
  }
  if(cost.energy_eur !== null) parts.push(escapeHtmlP(t('cost_energy')) + ': ' + formatEuro(cost.energy_eur));
  else if(cost.kwh !== null) parts.push(escapeHtmlP(t('cost_energy_missing')));
  const total = (cost.material_eur || 0) + (cost.energy_eur || 0);
  if(cost.material_eur !== null && cost.energy_eur !== null) parts.push('<b>' + escapeHtmlP(t('cost_total')) + ': ' + formatEuro(total) + '</b>');
  if(!parts.length) return '';
  const hint = cost.assumed ? ` title="${escapeHtmlP(t('cost_assumed'))}"` : '';
  return `<div class="cost-line"${hint}>${cost.assumed ? '&asymp; ' : ''}${parts.join(' &middot; ')}</div>`;
}

// Summe aller Standardteile eines Projekts
function costSumHtml(entries){
  let sum = 0, known = 0, missing = 0;
  entries.forEach(e => {
    const c = e.cost;
    if(c && (c.material_eur !== null || c.energy_eur !== null)){ sum += (c.material_eur || 0) + (c.energy_eur || 0); known++; }
    if(!c || c.material_eur === null) missing++;
  });
  if(!known) return '';
  return `<span class="pg-count">${escapeHtmlP(t('cost_total'))}: ${formatEuro(sum)}${missing ? ' (' + escapeHtmlP(t('cost_incomplete', {n: missing})) + ')' : ''}</span>`;
}

async function loadCostSettings(){
  const box = document.getElementById('costSettingsBody');
  if(!box) return;
  try{
    const d = await fetch('/api/costs/settings').then(r => r.json());
    renderCostSettings(d);
  } catch(e){ showToast(t('cost_load_error'), 'err'); }
}

function renderCostSettings(d){
  const val = v => (v === null || v === undefined) ? '' : v;
  document.getElementById('energyPriceInput').value = val(d.energy_price_kwh);
  const printers = d.printers.map(p => `<tr><td>${escapeHtmlP(p.name)}</td>
    <td><input class="cost-input" data-watts="${escapeHtmlP(p.id)}" inputmode="decimal" placeholder="${p.default}" value="${val(p.watts)}"></td></tr>`).join('');
  const materials = d.materials.map(m => `<tr><td>${escapeHtmlP(m.vendor)}</td><td>${escapeHtmlP(m.material === 'RESIN' ? 'Resin (l)' : m.material + ' (kg)')}</td>
    <td><input class="cost-input" data-price="${escapeHtmlP(m.key)}" inputmode="decimal" placeholder="${m.default}" value="${val(m.price)}"></td>
    <td>${m.source ? `<a href="${escapeHtmlP(m.source)}" target="_blank" rel="noopener noreferrer">${escapeHtmlP(t('cost_source'))}</a> ` : ''}${m.note ? escapeHtmlP(t('cost_note_' + m.note)) : ''}</td></tr>`).join('');
  document.getElementById('costSettingsBody').innerHTML =
    (printers ? `<h3>${escapeHtmlP(t('cost_watts_title'))}</h3><table class="cost-table">${printers}</table>` : '') +
    `<details><summary>${escapeHtmlP(t('cost_prices_title', {date: d.stand}))}</summary><table class="cost-table">${materials}</table></details>`;
}

async function saveCostSettings(){
  const power_watts = {}, material_prices = {};
  document.querySelectorAll('[data-watts]').forEach(i => { power_watts[i.dataset.watts] = i.value.trim(); });
  document.querySelectorAll('[data-price]').forEach(i => { material_prices[i.dataset.price] = i.value.trim(); });
  const energy_price_kwh = document.getElementById('energyPriceInput').value.trim();
  try{
    const res = await fetch('/api/costs/settings', {method:'PUT', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({energy_price_kwh, power_watts, material_prices})});
    const data = await res.json();
    if(!res.ok){ showToast(data.error || 'Fehler', 'err'); return; }
    renderCostSettings(data);
    showToast(t('cost_saved'), 'ok');
  } catch(e){ showToast('Netzwerkfehler', 'err'); }
}
