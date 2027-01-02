
// ----------------------------------------------------------------------
// MQTT-Sensoren & Schalter komplett ueber die Web-Oberflaeche
// verwalten (Broker-Einstellungen + je Drucker Sensor-/Schalter-
// Eintraege) - vorher nur per manueller config.json-Bearbeitung
// moeglich. mqttEditState haelt fest, ob das Formular gerade einen
// bestehenden Eintrag bearbeitet (dann PUT statt POST beim Absenden).
// ----------------------------------------------------------------------
let mqttEditState = null; // { printerId, extraId } oder null (= "neu anlegen")

function toggleMqttKindFields(){
  const kind = document.getElementById('mq_kind').value;
  document.getElementById('mqttSensorFields').style.display = (kind === 'sensor') ? 'block' : 'none';
  document.getElementById('mqttSwitchFields').style.display = (kind === 'switch') ? 'block' : 'none';
}

function populateMqttPrinterSelect(selectedId){
  const sel = document.getElementById('mq_printer');
  // Zusaetzliche Option fuer einen Sensor/Schalter OHNE
  // Druckerzuordnung (leerer Wert) - behebt den Fehler, dass sich ohne
  // mindestens einen bestehenden Drucker ueberhaupt kein Sensor/Schalter
  // anlegen liess (siehe submitMqttExtra()).
  sel.innerHTML = '<option value="">Kein Drucker (eigenstaendig)</option>' +
    lastPrinterList.map(p => `<option value="${p.id}">${escapeHtmlP(p.name)}</option>`).join('');
  sel.value = selectedId || '';
}

async function renderMqttExtrasList(){
  const list = document.getElementById('mqttExtrasList');
  const rows = [];
  lastPrinterList.forEach(p => {
    (p.extras || []).forEach(e => {
      const displayLabel = { generic: 'Sensoren-Bereich', temperature: 'Temperaturen-Bereich', humidity: 'Feuchte-Bereich' }[e.display] || 'Sensoren-Bereich';
      const sub = (e.kind === 'switch')
        ? `Schalter &middot; Befehls-Topic: ${escapeHtmlP(e.command_topic)}`
        : `Sensor &middot; Topic: ${escapeHtmlP(e.topic)}${e.unit ? ' &middot; Einheit: ' + e.unit : ''} &middot; Anzeige: ${escapeHtmlP(displayLabel)}`;
      rows.push(`<div class="mqtt-extra-row">
        <div class="mqtt-extra-info">
          <div><b>${escapeHtmlP(e.label)}</b> (${escapeHtmlP(p.name)})</div>
          <div class="mqtt-extra-sub">${sub}</div>
        </div>
        <div>
          <button class="btn-mini" onclick="startEditMqttExtra('${p.id}','${e.id}')">${t('btn_edit')}</button>
          <button class="btn-mini btn-delete" onclick="deleteMqttExtra('${p.id}','${e.id}')">${t('btn_delete')}</button>
        </div>
      </div>`);
    });
  });
  // Eigenstaendige (druckerunabhaengige) Eintraege - frisch vom
  // Server geladen (nicht aus lastStandaloneExtrasList, damit die Liste
  // auch direkt nach dem Anlegen/Bearbeiten/Loeschen sofort aktuell ist,
  // ohne auf den naechsten regulaeren refresh()-Zyklus zu warten).
  try{
    const res = await fetch('/api/standalone_extras');
    lastStandaloneExtrasList = await res.json();
  } catch(e){ /* Liste bleibt auf dem letzten bekannten Stand */ }
  lastStandaloneExtrasList.forEach(e => {
    const displayLabel = { generic: 'Sensoren-Bereich', temperature: 'Temperaturen-Bereich', humidity: 'Feuchte-Bereich' }[e.display] || 'Sensoren-Bereich';
    const sub = (e.kind === 'switch')
      ? `Schalter &middot; Befehls-Topic: ${escapeHtmlP(e.command_topic)}`
      : `Sensor &middot; Topic: ${escapeHtmlP(e.topic)}${e.unit ? ' &middot; Einheit: ' + e.unit : ''} &middot; Anzeige: ${escapeHtmlP(displayLabel)}`;
    // Eigenstaendige Eintraege koennen, analog zu Druckern und
    // externen Kameras, einem Raum zugewiesen werden, damit sie sich im
    // Bedien-Modus sinnvoll einsortieren - ueber ein Dropdown direkt in
    // dieser Zeile (lastGroupList ist bereits ueber refreshSettingsPanel()
    // befuellt, bevor dieser Dialog aus dem Einstellungen-Modus heraus
    // geoeffnet werden kann).
    const groupOptions = '<option value="">Ohne Raum</option>' + lastGroupList.map(g =>
      `<option value="${g.id}" ${e.group_id === g.id ? 'selected' : ''}>${escapeHtmlP(g.name)}</option>`).join('');
    rows.push(`<div class="mqtt-extra-row">
      <div class="mqtt-extra-info">
        <div><b>${escapeHtmlP(e.label)}</b> (kein Drucker)</div>
        <div class="mqtt-extra-sub">${sub}</div>
      </div>
      <div>
        <select onchange="assignStandaloneExtraGroup('${e.id}', this.value)">${groupOptions}</select>
        <button class="btn-mini" onclick="startEditMqttExtra('','${e.id}')">${t('btn_edit')}</button>
        <button class="btn-mini btn-delete" onclick="deleteMqttExtra('','${e.id}')">${t('btn_delete')}</button>
      </div>
    </div>`);
  });
  list.innerHTML = rows.length ? rows.join('') : 'Noch keine Sensoren/Schalter angelegt.';
}

async function refreshMqttDiscovered(){
  const list = document.getElementById('mqttDiscoveredList');
  try{
    const res = await fetch('/api/extras_mqtt/discovered');
    const topics = await res.json();
    if(!topics || topics.length === 0){
      list.innerHTML = 'Noch keine Nachrichten vom Broker empfangen.';
      return;
    }
    list.innerHTML = topics.map(t =>
      `<div class="mqtt-discovered-row" data-topic="${escapeHtmlP(t.topic)}" onclick="useDiscoveredTopic(this.dataset.topic)">
        <span>${escapeHtmlP(t.topic)}</span><span>${escapeHtmlP(t.value)}</span>
      </div>`
    ).join('');
  } catch(e){
    list.innerHTML = 'Themenliste konnte nicht geladen werden.';
  }
}

function useDiscoveredTopic(topic){
  // Nur beim Sensor sinnvoll (Schalter-Topics werden von diesem
  // Dashboard selbst veroeffentlicht, nicht empfangen) - schaltet bei
  // Bedarf automatisch auf "Sensor" um, damit das richtige Feld sichtbar ist.
  document.getElementById('mq_kind').value = 'sensor';
  toggleMqttKindFields();
  document.getElementById('mq_topic').value = topic;
}

// Laedt die Broker-Einstellungen in die jetzt INLINE im
// "MQTT-Geraete"-Abschnitt sitzenden Felder und baut die Eintragsliste
// auf - wird von refreshSettingsPanel() aufgerufen (wie
// refreshPrinterManageList()/refreshGroupsManageList()/
// refreshCamerasManageList()), nicht mehr erst beim Oeffnen eines
// eigenen Modals (das gab es vor v2.5.1 nur fuer den MQTT-Bereich, als
// einzigen Abschnitt mit abweichendem Bedienkonzept).
async function refreshMqttSettingsSection(){
  renderMqttExtrasList();
  try{
    const res = await fetch('/api/extras_mqtt');
    const cfg = await res.json();
    document.getElementById('mq_enabled').checked = !!cfg.enabled;
    document.getElementById('mq_host').value = cfg.host || '';
    document.getElementById('mq_port').value = cfg.port || 1883;
    document.getElementById('mq_user').value = cfg.username || '';
    document.getElementById('mq_pass').value = '';
    document.getElementById('mq_tls').checked = !!cfg.tls;
  } catch(e){
    // Broker-Einstellungen konnten nicht geladen werden - Formular
    // bleibt leer, Sensor-/Schalter-Verwaltung funktioniert trotzdem.
  }
}

async function saveExtrasMqttSettings(){
  const body = {
    enabled: document.getElementById('mq_enabled').checked,
    host: document.getElementById('mq_host').value.trim(),
    port: document.getElementById('mq_port').value.trim() || 1883,
    username: document.getElementById('mq_user').value.trim(),
    tls: document.getElementById('mq_tls').checked,
  };
  const pass = document.getElementById('mq_pass').value;
  if(pass !== '') body.password = pass; // leer gelassen = Passwort unveraendert (siehe Backend)

  let data;
  try{
    const res = await fetch('/api/extras_mqtt', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
    });
    data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Speichern der Broker-Einstellungen.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Speichern der Broker-Einstellungen.', 'err');
    return;
  }
  document.getElementById('mq_pass').value = '';
  document.getElementById('mqttStatusHint').textContent =
    'Gespeichert - Verbindung wird neu aufgebaut. Empfangene Topics erscheinen nach kurzer Zeit im Anlegen-Dialog.';
}

function resetMqttExtraForm(){
  document.getElementById('mq_kind').value = 'sensor';
  document.getElementById('mq_label').value = '';
  document.getElementById('mq_topic').value = '';
  document.getElementById('mq_unit').value = '';
  document.getElementById('mq_display').value = 'generic';
  document.getElementById('mq_cmd_topic').value = '';
  document.getElementById('mq_payload_on').value = '';
  document.getElementById('mq_payload_off').value = '';
  document.getElementById('mq_repeat').value = '';
  document.getElementById('mq_interval').value = '';
  document.getElementById('mq_kind').disabled = false;
  document.getElementById('mq_printer').disabled = false;
  toggleMqttKindFields();
}

// Oeffnet das Modal fuer einen NEUEN Eintrag - Gegenstueck zu
// startEditMqttExtra() weiter unten (Bearbeiten). Ersetzt das bisherige
// openMqttModal(), das zusaetzlich noch die Broker-Einstellungen und die
// komplette Liste geladen hat - beides sitzt seit v2.5.1 bereits inline
// im Einstellungen-Modus (siehe refreshMqttSettingsSection()).
function openAddMqttExtraModal(){
  mqttEditState = null;
  document.getElementById('mqttError').style.display = 'none';
  document.getElementById('mqttExtraModalTitle').textContent = 'Sensor/Schalter hinzufuegen';
  document.getElementById('mqttSubmitBtn').textContent = 'Hinzufuegen';
  resetMqttExtraForm();
  populateMqttPrinterSelect();
  refreshMqttDiscovered();
  document.getElementById('mqttExtraModal').classList.add('show');
}

function closeMqttExtraModal(){
  document.getElementById('mqttExtraModal').classList.remove('show');
  mqttEditState = null;
}

function startEditMqttExtra(printerId, extraId){
  // printerId === '' bedeutet "eigenstaendiger Eintrag ohne
  // Drucker" - dann wird in lastStandaloneExtrasList statt in einem
  // bestimmten Drucker nachgeschlagen (siehe renderMqttExtrasList()).
  let e;
  if(printerId){
    const p = lastPrinterList.find(x => x.id === printerId);
    e = p && (p.extras || []).find(x => x.id === extraId);
  } else {
    e = lastStandaloneExtrasList.find(x => x.id === extraId);
  }
  if(!e) return;
  mqttEditState = { printerId, extraId };
  document.getElementById('mqttError').style.display = 'none';
  resetMqttExtraForm();
  populateMqttPrinterSelect(printerId);
  document.getElementById('mq_printer').disabled = true; // Zuordnung zum Drucker aendert sich beim Bearbeiten nicht
  document.getElementById('mq_kind').value = e.kind;
  document.getElementById('mq_kind').disabled = true; // Art (Sensor/Schalter) laesst sich nachtraeglich nicht wechseln
  toggleMqttKindFields();
  document.getElementById('mq_label').value = e.label || '';
  if(e.kind === 'switch'){
    document.getElementById('mq_cmd_topic').value = e.command_topic || '';
    document.getElementById('mq_payload_on').value = e.payload_on || '';
    document.getElementById('mq_payload_off').value = e.payload_off || '';
    document.getElementById('mq_repeat').value = e.repeat || '';
    document.getElementById('mq_interval').value = e.interval_ms || '';
  } else {
    document.getElementById('mq_topic').value = e.topic || '';
    document.getElementById('mq_unit').value = e.unit || '';
    document.getElementById('mq_display').value = e.display || 'generic';
  }
  document.getElementById('mqttExtraModalTitle').textContent = 'Eintrag bearbeiten';
  document.getElementById('mqttSubmitBtn').textContent = 'Aktualisieren';
  refreshMqttDiscovered();
  document.getElementById('mqttExtraModal').classList.add('show');
}

async function submitMqttExtra(){
  const kind = document.getElementById('mq_kind').value;
  const body = {
    kind: kind,
    label: document.getElementById('mq_label').value.trim(),
  };
  if(kind === 'sensor'){
    body.topic = document.getElementById('mq_topic').value.trim();
    body.unit = document.getElementById('mq_unit').value.trim();
    body.display = document.getElementById('mq_display').value;
  } else {
    body.command_topic = document.getElementById('mq_cmd_topic').value.trim();
    body.payload_on = document.getElementById('mq_payload_on').value.trim();
    body.payload_off = document.getElementById('mq_payload_off').value.trim();
    body.repeat = document.getElementById('mq_repeat').value;
    body.interval_ms = document.getElementById('mq_interval').value;
  }

  const err = document.getElementById('mqttError');
  let res;
  // Ein leerer printerId-Wert ("Kein Drucker (eigenstaendig)")
  // fuehrt jetzt zum neuen, druckerunabhaengigen Endpunkt statt zu einer
  // wortlosen Fehlermeldung - behebt den gemeldeten Fehler, dass sich
  // ohne Drucker-Zuordnung gar kein Sensor/Schalter anlegen liess.
  if(mqttEditState){
    res = mqttEditState.printerId
      ? await fetch('/api/printers/' + mqttEditState.printerId + '/extras/' + mqttEditState.extraId, {
          method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
        })
      : await fetch('/api/standalone_extras/' + mqttEditState.extraId, {
          method:'PUT', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
        });
  } else {
    const printerId = document.getElementById('mq_printer').value;
    res = printerId
      ? await fetch('/api/printers/' + printerId + '/extras', {
          method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
        })
      : await fetch('/api/standalone_extras', {
          method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)
        });
  }
  const data = await res.json();
  if(!res.ok){
    err.textContent = data.error || 'Fehler beim Speichern.';
    err.style.display = 'block';
    return;
  }
  err.style.display = 'none';
  closeMqttExtraModal();
  await refresh();
  renderMqttExtrasList();
}

async function deleteMqttExtra(printerId, extraId){
  if(!confirm('Diesen Eintrag wirklich loeschen?')) return;
  if(printerId){
    await fetch('/api/printers/' + printerId + '/extras/' + extraId, { method:'DELETE' });
  } else {
    await fetch('/api/standalone_extras/' + extraId, { method:'DELETE' });
  }
  if(mqttEditState && mqttEditState.printerId === printerId && mqttEditState.extraId === extraId){
    closeMqttExtraModal();
  }
  await refresh();
  renderMqttExtrasList();
}

// Raum-Zuweisung eines eigenstaendigen Sensors/Schalters - siehe
// renderMqttExtrasList() fuer das Dropdown, das dies aufruft.
async function assignStandaloneExtraGroup(extraId, groupId){
  await fetch('/api/standalone_extras/' + extraId + '/group', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({ group_id: groupId || null })
  });
  await refresh();
  renderMqttExtrasList();
}

async function deletePrinter(id){
  if(!confirm('Diesen Drucker wirklich entfernen?')) return;
  await fetch('/api/printers/' + id, { method:'DELETE' });
  // Wird jetzt nur noch aus dem Einstellungen-Modus heraus
  // aufgerufen (siehe refreshPrinterManageList()) - dort muss die
  // Verwaltungsliste selbst aktualisiert werden, refresh() allein wuerde
  // nur die (dort ausgeblendete) Bedienansicht aktualisieren.
  if(settingsMode) refreshSettingsPanel();
  else refresh();
}
