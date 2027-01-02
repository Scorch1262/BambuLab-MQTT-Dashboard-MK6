
// Drucker-Auswahl: erst der Hersteller, dann dessen Drucker.
// Eintrag: [Typ, Bezeichnung, i18n-Schluessel, Bambu-Familie]
const PRINTER_VENDORS = [
  ['Anycubic', [['anycubic_kobra', 'Kobra 3 / S1 / 4 / X (LAN)'], ['anycubic_rinkhals', 'Anycubic + Rinkhals (Klipper)']]],
  ['Bambu Lab', [['bambu', 'A1 / A1 mini', null, 'a1'], ['bambu', 'A2L', null, 'a2'],
    ['bambu', 'H2S / H2D / H2D Pro / H2C', null, 'h2'], ['bambu', 'H3C', null, 'h3'],
    ['bambu', 'P1P / P1S', null, 'p1'], ['bambu', 'P2S', null, 'p2'], ['bambu', 'P3C', null, 'p3'],
    ['bambu', 'X1C / X1E', null, 'x1'], ['bambu', 'X2D', null, 'x2']]],
  ['Creality', [['creality_k1', 'K1'], ['creality_k1c', 'K1C'], ['creality_k1max', 'K1 Max'], ['creality_k1se', 'K1 SE'],
    ['creality_other', 'Creality (sonstiger Klipper-Drucker)', 'type_creality_other']]],
  ['Elegoo', [['elegoo_cc', 'Centauri Carbon'], ['elegoo_neptune', 'Neptune / OrangeStorm (Klipper)']]],
  ['Flashforge', [['flashforge', 'Adventurer 5M / 5M Pro / AD5X / Creator 5']]],
  ['Formlabs', [['formlabs', 'Formlabs (Drucker)', 'type_formlabs'], ['formlabs_studio1', 'Form Studio 1'],
    ['formlabs_wash', 'Wash L'], ['formlabs_cure', 'Cure L'], ['formlabs_studio_wc', 'Form Studio Wash+Cure']]],
  ['Prusa', [['prusa_core_one', 'CORE One'], ['prusa_core_one_l', 'CORE One L'], ['prusa_mk4', 'MK4 / MK4S'],
    ['prusa_mk39', 'MK3.9 / MK3.9S'], ['prusa_mk35', 'MK3.5 / MK3.5S'], ['prusa_mk3', 'MK3 / MK3S'],
    ['prusa_mini', 'MINI / MINI+'], ['prusa_xl', 'XL'], ['prusa_sl1', 'SL1 / SL1S'],
    ['prusa_other', 'Prusa (sonstiger PrusaLink-Drucker)', 'type_prusa_other']]],
  ['QIDI', [['qidi', 'QIDI (Klipper)']]],
  ['Snapmaker', [['snapmaker2', '2.0 (A150 / A250 / A350)'], ['snapmaker_u1', 'U1']]],
  ['UltiMaker', [['ultimaker', 'Ultimaker'], ['makerbot', 'MakerBot (Method / Replicator+ / Sketch)']]],
  ['OctoPrint', [['octoprint', 'OctoPrint']]],
];
const modelKey = m => m[3] ? m[0] + ':' + m[3] : m[0];
function vendorModels(vendor){ return PRINTER_VENDORS.find(v => v[0] === vendor)[1]; }
function fillModelSelect(vendor){
  document.getElementById('f_model').innerHTML = vendorModels(vendor).map(m =>
    '<option value="' + modelKey(m) + '"' + (m[2] ? ' data-i18n="' + m[2] + '"' : '') + '>' + (m[2] ? t(m[2]) : m[1]) + '</option>').join('');
}
function onModelChange(){
  const [type, family] = document.getElementById('f_model').value.split(':');
  document.getElementById('f_type').value = type;
  document.getElementById('f_bambu_family').value = family || 'x1';
  toggleTypeFields();
}
function onVendorChange(){
  fillModelSelect(document.getElementById('f_vendor').value);
  onModelChange();
}
// Beide Auswahllisten auf einen vorhandenen Drucker (bzw. die Vorgabe) stellen
function setPrinterSelection(type, family){
  const key = type === 'bambu' ? 'bambu:' + (family || 'x1') : type;
  const vendor = (PRINTER_VENDORS.find(v => v[1].some(m => modelKey(m) === key)) || PRINTER_VENDORS[1])[0];
  const sel = document.getElementById('f_vendor');
  sel.innerHTML = PRINTER_VENDORS.map(v => '<option>' + v[0] + '</option>').join('');
  sel.value = vendor;
  fillModelSelect(vendor);
  document.getElementById('f_model').value = key;
  onModelChange();
}

function toggleTypeFields(){
  const type = document.getElementById('f_type').value;
  document.getElementById('bambuFields').style.display = (type === 'bambu') ? 'block' : 'none';
  document.getElementById('octoprintFields').style.display = (type === 'octoprint') ? 'block' : 'none';
  document.getElementById('crealityFields').style.display = CREALITY_TYPES.includes(type) ? 'block' : 'none';
  document.getElementById('ultimakerFields').style.display = (type === 'ultimaker') ? 'block' : 'none';
  document.getElementById('prusaFields').style.display = PRUSA_TYPES.includes(type) ? 'block' : 'none';
  document.getElementById('lanFields').style.display = LAN_TYPES.includes(type) ? 'block' : 'none';
  if(LAN_TYPES.includes(type)){
    document.getElementById('lanHint').textContent = t('hint_lan_' + type);
    document.getElementById('lanCredentials').style.display = type === 'flashforge' ? 'block' : 'none';
    document.getElementById('f_lan_port').placeholder = LAN_PORTS[type];
  }
  document.getElementById('formlabsHint').style.display =
    FL_TYPES.includes(type) ? 'block' : 'none';
  document.getElementById('gcodeModelFields').style.display =
    ['octoprint','creality_other','prusa_other'].includes(type) ? 'block' : 'none';
}

// Netzschalter-Felder im Drucker-Formular: Konfigurationsschluessel -> Element-ID
const POWER_FIELDS = {command_topic:'f_power_topic', payload_on:'f_power_on', payload_off:'f_power_off',
  state_topic:'f_power_state_topic', state_on:'f_power_state_on', state_off:'f_power_state_off',
  repeat:'f_power_repeat', interval_ms:'f_power_interval'};
function fillPowerFields(power){
  Object.entries(POWER_FIELDS).forEach(([key, id]) => { document.getElementById(id).value = (power || {})[key] || ''; });
  document.getElementById('powerFields').open = !!(power && power.command_topic);
  document.getElementById('f_power_links').replaceChildren();
  ((power || {}).links || []).forEach(addPowerLink);
}
function readPowerFields(){
  const out = Object.fromEntries(Object.entries(POWER_FIELDS).map(([key, id]) => [key, document.getElementById(id).value.trim()]));
  out.links = [...document.querySelectorAll('#f_power_links .power-link')].map(row =>
    Object.fromEntries([...row.querySelectorAll('input')].map(i => [i.dataset.key, i.value.trim()])));
  return out;
}
// Eine weitere Nachricht, die beim Schalten mitgesendet wird
function addPowerLink(link){
  const row = document.createElement('div');
  row.className = 'power-link';
  [['topic', 'power_link_topic'], ['payload_on', 'power_on'], ['payload_off', 'power_off']].forEach(([key, text]) => {
    const label = document.createElement('label');
    label.dataset.i18n = text;
    label.textContent = t(text);
    const input = document.createElement('input');
    input.dataset.key = key;
    input.value = (link || {})[key] || '';
    row.append(label, input);
  });
  const remove = document.createElement('button');
  remove.type = 'button';
  remove.className = 'btn-mini';
  remove.dataset.i18n = 'power_link_remove';
  remove.textContent = t('power_link_remove');
  remove.onclick = () => row.remove();
  row.append(remove);
  document.getElementById('f_power_links').append(row);
}

function fillProgressFields(d){
  const topic = (d || {}).progress_topic || '';
  document.getElementById('f_progress_topic').value = topic;
  document.getElementById('f_progress_retain').checked = !d || d.progress_retain !== false;
  document.getElementById('f_progress_offline').value = (d || {}).progress_offline || '';
  document.getElementById('progressFields').open = !!topic;
}

let editPrinterId = null;   // v2.16.0: gesetzt = Modal bearbeitet einen bestehenden Drucker
function setAddModalMode(editing){
  document.getElementById('addModalTitle').textContent = t(editing ? 'modal_edit_printer_title' : 'modal_add_printer_title');
  document.getElementById('addSubmitBtn').textContent = t(editing ? 'btn_save' : 'btn_add');
  // Der Typ ist nach dem Anlegen nicht aenderbar; bei Bambu Lab bleibt das Modell (Familie) waehlbar
  document.getElementById('f_vendor').disabled = !!editing;
  document.getElementById('f_model').disabled = false;
  const keep = editing ? t('hint_keep_secret') : '';
  ['f_code','f_apikey','f_creality_apikey','f_lan_code'].forEach(id => { document.getElementById(id).placeholder = keep; });
}
async function openEditModal(id){
  let d;
  try{
    const res = await fetch('/api/printers/' + id + '/config');
    d = await res.json();
    if(!res.ok){ showToast(d.error || t('upd_check_failed'), 'err'); return; }
  } catch(e){ showToast(String(e), 'err'); return; }
  openAddModal();
  editPrinterId = id;
  setAddModalMode(true);
  setPrinterSelection(d.type, d.bambu_family);
  document.getElementById('f_model').disabled = d.type !== 'bambu';
  document.getElementById('f_name').value = d.name || '';
  document.getElementById('f_ip').value = d.ip || '';
  document.getElementById('f_gcode_model').value = d.gcode_model || '';
  fillPowerFields(d.power);
  fillProgressFields(d);
  if(d.type === 'bambu'){
    document.getElementById('f_serial').value = d.serial || '';
  } else if(d.type === 'octoprint'){
    document.getElementById('f_port').value = d.port || '';
    document.getElementById('f_https').checked = !!d.https;
    document.getElementById('f_webcam').value = d.webcam_url || '';
  } else if(CREALITY_TYPES.includes(d.type)){
    document.getElementById('f_creality_port').value = d.port || '';
    document.getElementById('f_creality_webcam').value = d.webcam_url || '';
  } else if(PRUSA_TYPES.includes(d.type)){
    document.getElementById('f_prusa_user').value = d.username || '';
    document.getElementById('f_prusa_port').value = d.port || '';
    document.getElementById('f_prusa_webcam').value = d.webcam_url || '';
  } else if(LAN_TYPES.includes(d.type)){
    document.getElementById('f_lan_serial').value = d.serial || '';
    document.getElementById('f_lan_port').value = d.port || '';
    document.getElementById('f_lan_webcam').value = d.webcam_url || '';
  } else if(d.type === 'ultimaker'){
    document.getElementById('f_ultimaker_port').value = d.port || '';
    document.getElementById('f_ultimaker_webcam').value = d.webcam_url || '';
  }
}
function openAddModal(){
  editPrinterId = null;
  setAddModalMode(false);
  document.getElementById('addError').style.display='none';
  ['f_name','f_ip','f_code','f_serial','f_apikey','f_port','f_webcam',
   'f_creality_apikey','f_creality_port','f_creality_webcam',
   'f_ultimaker_port','f_ultimaker_webcam',
   'f_lan_serial','f_lan_code','f_lan_port','f_lan_webcam','f_prusa_user','f_prusa_password','f_prusa_port','f_prusa_webcam','f_gcode_model'].forEach(id => document.getElementById(id).value='');
  document.getElementById('f_https').checked = false;
  fillPowerFields(null);
  fillProgressFields(null);
  setPrinterSelection('bambu', 'x1');
  document.getElementById('addModal').classList.add('show');
}
function closeAddModal(){ document.getElementById('addModal').classList.remove('show'); }

async function submitAdd(){
  const type = document.getElementById('f_type').value;
  const body = {
    type: type,
    name: document.getElementById('f_name').value.trim(),
    ip: document.getElementById('f_ip').value.trim(),
  };
  if(type === 'bambu'){
    body.access_code = document.getElementById('f_code').value.trim();
    body.serial = document.getElementById('f_serial').value.trim();
    body.bambu_family = document.getElementById('f_bambu_family').value;
  } else if(type === 'octoprint'){
    body.api_key = document.getElementById('f_apikey').value.trim();
    body.port = document.getElementById('f_port').value.trim() || 80;
    body.https = document.getElementById('f_https').checked;
    body.webcam_url = document.getElementById('f_webcam').value.trim();
  } else if(CREALITY_TYPES.includes(type)){
    body.api_key = document.getElementById('f_creality_apikey').value.trim();
    body.port = document.getElementById('f_creality_port').value.trim() || 7125;
    body.webcam_url = document.getElementById('f_creality_webcam').value.trim();
  } else if(PRUSA_TYPES.includes(type)){
    body.username = document.getElementById('f_prusa_user').value.trim();
    body.password = document.getElementById('f_prusa_password').value.trim();
    body.port = document.getElementById('f_prusa_port').value.trim() || 80;
    body.webcam_url = document.getElementById('f_prusa_webcam').value.trim();
  } else if(LAN_TYPES.includes(type)){
    body.serial = document.getElementById('f_lan_serial').value.trim();
    body.access_code = document.getElementById('f_lan_code').value.trim();
    body.port = document.getElementById('f_lan_port').value.trim() || LAN_PORTS[type];
    body.webcam_url = document.getElementById('f_lan_webcam').value.trim();
  } else if(type === 'ultimaker'){
    body.port = document.getElementById('f_ultimaker_port').value.trim() || 80;
    body.webcam_url = document.getElementById('f_ultimaker_webcam').value.trim();
  }

  if(['octoprint','creality_other','prusa_other'].includes(type)) body.gcode_model = document.getElementById('f_gcode_model').value.trim();
  body.power = readPowerFields();
  body.progress_topic = document.getElementById('f_progress_topic').value.trim();
  body.progress_retain = document.getElementById('f_progress_retain').checked;
  body.progress_offline = document.getElementById('f_progress_offline').value.trim();

  const res = await fetch(editPrinterId ? '/api/printers/' + editPrinterId : '/api/printers', {
    method: editPrinterId ? 'PUT' : 'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
  });
  const data = await res.json();
  if(!res.ok){
    const err = document.getElementById('addError');
    err.textContent = data.error || 'Fehler beim Hinzufuegen.';
    err.style.display='block';
    return;
  }
  if(editPrinterId) showToast(t('printer_saved'), 'ok');
  closeAddModal();
  // Die "+ Drucker hinzufuegen"-Schaltflaeche ist jetzt nur noch
  // im Einstellungen-Modus erreichbar - dort muss die Verwaltungsliste
  // selbst aktualisiert werden, refresh() allein wuerde nur die (dort
  // ausgeblendete) Bedienansicht aktualisieren.
  if(settingsMode) refreshSettingsPanel();
  else refresh();
}
