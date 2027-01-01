// Design-Umschalter und die Zusaetze des Dashboard-Designs v2.1.0 (nur bei <body class="v2">).
async function changeDesign(design){
  try{
    const res = await fetch('/api/settings', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({design})});
    if(!res.ok) throw new Error((await res.json().catch(() => ({}))).error || res.status);
    location.reload();
  } catch(e){ showToast(String(e), 'err'); }
}

const V2 = document.body.classList.contains('v2');

// Stoerung: Geraet antwortet nicht oder Vorgang fehlgeschlagen. Bewusst ausgeschaltet ist keine Stoerung.
function v2State(p){
  const s = String(p.gcode_state || p.device_status || '').toUpperCase();
  if(p.power && p.power.state === 'off') return '';
  if(!p.connected || p.error || ['FAILED', 'ERROR'].includes(s)) return 'fault';
  if(['PAUSE', 'PAUSED'].includes(s)) return 'pause';
  if(['FINISH', 'FINISHED', 'COMPLETE', 'COMPLETED'].includes(s)) return 'done';
  return stateClass(s) === 'running' ? 'run' : 'idle';
}

function v2Card(p, html){
  const state = v2State(p);
  if(!state) return html;
  const word = t('v2_state_' + state);
  let out = html.replace('class="printer-card"', `class="printer-card v2-${state}" data-printer="${p.id}"`)
    .replace(/(<span class="state-badge[^>]*>)[^<]*(<\/span>)/, (m, a, b) => a + escapeHtmlP(word) + b);
  if(state !== 'fault') return out;
  // p.error kommt vom Server teils als Text mit Sonderzeichen - hier immer maskieren
  const cause = p.error || (p.connected ? t('v2_cause_failed') : t('v2_cause_offline'));
  const card = `<section class="meldet" role="alert"><div class="kreis">${escapeHtmlP(t('v2_printer'))}</div><div class="t">
    <div class="u">${escapeHtmlP(t('v2_reports'))}</div><h2>${escapeHtmlP(cause)}</h2>
    ${p.connected ? '' : `<small>${escapeHtmlP(t('v2_retry'))}</small>`}</div></section>`;
  return out.replace('<div class="card-body', () => card + '<div class="card-body');
}

function v2Header(){
  const list = lastPrinterList || [];
  const faults = list.filter(p => v2State(p) === 'fault');
  const online = list.filter(p => p.connected).length;
  const alarm = document.getElementById('v2Alarm');
  alarm.hidden = !faults.length;
  alarm.textContent = t(faults.length === 1 ? 'v2_fault_one' : 'v2_fault_many', {n: faults.length});
  document.getElementById('v2Conn').textContent = t('v2_connected', {n: online, total: list.length});
  document.getElementById('v2Dot').className = 'v2-dot ' + (list.length && online === list.length ? 'ok' : 'warn');
  document.getElementById('v2Clock').textContent = new Date().toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit'});
}

if(V2){
  const classicCard = cardForPrinter;
  cardForPrinter = p => v2Card(p, classicCard(p));
  document.getElementById('v2Alarm').onclick = () => {
    exitSettingsMode();
    showMainTab('printers');
    const card = document.querySelector('.printer-card.v2-fault');
    if(card) card.scrollIntoView({block: 'center'});
  };
  setInterval(v2Header, 1000);
}
