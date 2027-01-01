
// Formatiert die vom Backend gelieferten Rohsekunden
// ("duration_sec", siehe _extract_print_duration_seconds() in app.py)
// als kurze "Xh Ymin"-Anzeige fuer Verlaufs-/Warteschlangeneintraege.
// Liefert eine leere Zeichenkette, wenn keine Dauer bekannt ist (aeltere
// Eintraege ohne "duration_sec", oder wenn sich aus der Datei keine
// Schaetzung extrahieren liess) - der Aufrufer zeigt dann einfach keinen
// Zeit-Hinweis an, statt "unbekannt" o. ae. anzuzeigen.
function formatDuration(sec){
  if(sec === undefined || sec === null || isNaN(sec)) return '';
  const totalMin = Math.max(0, Math.round(sec / 60));
  const h = Math.floor(totalMin / 60);
  const m = totalMin % 60;
  return h > 0 ? `${h}h ${m}min` : `${m}min`;
}

// Nur fuer Bambu/Ultimaker relevant (nur diese unterstuetzen
// Druckauftraege per Dashboard-Upload, siehe PrintQueueStore-Kommentar) -
// die anderen Kartentypen bekommen bewusst KEIN Warteschlangen-Symbol.
function renderQueueIcon(p){
  const badge = p.queue_count ? `<span class="queue-badge">${p.queue_count}</span>` : '';
  return `<div class="queue-icon" title="Warteschlange" onclick="openQueueModal('${p.id}')">${QUEUE_ICON}${badge}</div>`;
}

const FL_LABELS = {
  formlabs:      { badge: 'Formlabs Drucker', file: 'Aktueller Druckauftrag', showMaterial: true  },
  formlabs_wash: { badge: 'Formlabs Wash L',  file: 'Aktueller Waschzyklus',  showMaterial: false },
  formlabs_cure: { badge: 'Formlabs Cure L',  file: 'Aktueller Haertezyklus', showMaterial: false },
  formlabs_studio1:   { badge: 'Formlabs Form Studio 1', file: 'Aktueller Druckauftrag', showMaterial: true  },
  formlabs_studio_wc: { badge: 'Formlabs Studio Wash+Cure', file: 'Aktueller Zyklus', showMaterial: false }
};
const FL_TYPES = ['formlabs', 'formlabs_wash', 'formlabs_cure', 'formlabs_studio1', 'formlabs_studio_wc'];

const CREALITY_TYPES = ['creality_k1', 'creality_k1c', 'creality_k1max', 'creality_k1se', 'creality_other'];
const CREALITY_LABELS = {
  creality_k1:    'Creality K1',
  creality_k1c:   'Creality K1C',
  creality_k1max: 'Creality K1 Max',
  creality_k1se:  'Creality K1 SE',
  creality_other: 'Creality (Klipper)',
  // weitere Klipper/Moonraker-Drucker (gleiche Anbindung)
  qidi:           'QIDI',
  snapmaker_u1:   'Snapmaker U1',
  elegoo_neptune: 'Elegoo Neptune/OrangeStorm',
  anycubic_rinkhals: 'Anycubic (Rinkhals/Klipper)'
};
CREALITY_TYPES.push('qidi', 'snapmaker_u1', 'elegoo_neptune', 'anycubic_rinkhals');
// Drucker mit eigenem LAN-Protokoll
const LAN_LABELS = {elegoo_cc:'Elegoo Centauri Carbon', flashforge:'Flashforge', snapmaker2:'Snapmaker 2.0', makerbot:'MakerBot', anycubic_kobra:'Anycubic Kobra'};
const LAN_TYPES = Object.keys(LAN_LABELS);
const LAN_PORTS = {elegoo_cc:3030, flashforge:8898, snapmaker2:8080, makerbot:9999, anycubic_kobra:18910};

// Druckertypen, fuer die das Dashboard einen laufenden Druck
// abbrechen kann (siehe DashboardApp.abort_print() im Python-Teil fuer
// die Begruendung, warum Formlabs bewusst aussen vor bleibt).
// Prusa ueber PrusaLink
const PRUSA_LABELS = {prusa_core_one:'Prusa CORE One', prusa_core_one_l:'Prusa CORE One L', prusa_mk4:'Prusa MK4/S',
  prusa_mk39:'Prusa MK3.9/S', prusa_mk35:'Prusa MK3.5/S', prusa_mk3:'Prusa MK3/S', prusa_mini:'Prusa MINI/+',
  prusa_xl:'Prusa XL', prusa_sl1:'Prusa SL1/SL1S', prusa_other:'Prusa'};
const PRUSA_TYPES = Object.keys(PRUSA_LABELS);
const ABORT_SUPPORTED_TYPES = ['bambu', 'octoprint', 'ultimaker', ...CREALITY_TYPES, ...PRUSA_TYPES, ...LAN_TYPES];

// Abbrechen-Knopf: nur fuer unterstuetzte Druckertypen UND nur, wenn
// aktuell wirklich etwas laeuft/pausiert ist (siehe stateClass()) -
// sonst wuerde ein Klick nur eine fuer den Nutzer verwirrende
// Fehlermeldung des Druckers ("kein Druckauftrag aktiv") ausloesen.
function abortButtonHtml(p){
  if(!ABORT_SUPPORTED_TYPES.includes(p.type)) return '';
  if(PRUSA_TYPES.includes(p.type) && p.job_id == null) return '';
  if(!['running', 'paused'].includes(stateClass(p.gcode_state))) return '';
  if(p.type === 'octoprint' && String(p.gcode_state).toUpperCase() === 'OPERATIONAL') return '';  // = Leerlauf
  return `<button class="btn-mini btn-delete" onclick="abortPrint('${p.id}')">${t('btn_abort_print')}</button>`;
}

async function abortPrint(printerId){
  if(!confirm(t('confirm_abort_print'))) return;
  try{
    const res = await fetch('/api/printers/' + printerId + '/print/abort', { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if(!res.ok){
      showToast(data.error || t('toast_abort_failed'), 'err');
      return;
    }
    showToast(t('toast_abort_sent'), 'ok');
    refresh();
  }catch(e){
    showToast(t('toast_abort_network_error'), 'err');
  }
}
