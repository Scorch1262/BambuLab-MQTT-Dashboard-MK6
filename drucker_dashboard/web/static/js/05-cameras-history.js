
function openCam(id){
  openCamUrl('/camera/' + id + '?_=' + Date.now(), id);
}

// Aus openCam(id) herausgezogen, damit dasselbe Anzeige-Modal
// (inkl. Klartext-Fehleranzeige, siehe Kommentar unten) auch fuer die neuen,
// vom Drucker unabhaengigen externen RTSP-Kameras genutzt werden kann
// (siehe openExternalCam()) - reiner Code-Reuse, Verhalten fuer openCam(id)
// selbst unveraendert.
let camPeer = null;   // WebRTC-Verbindung (neuere Creality-Kameras)
function openCamUrl(url, printerId){
  const img = document.getElementById('camImg');
  const errBox = document.getElementById('camError');
  errBox.style.display = 'none';
  errBox.textContent = '';
  img.style.display = '';
  // Bei Fehlern (z. B. "LAN Only Liveview" am Drucker nicht
  // aktiviert, FFmpeg fehlt, ...) liefert /camera/<id> seit der RTSPS-
  // Unterstuetzung fuer X1/P1/P2/H2/X2 einen kurzen Klartext-Fehler statt
  // eines Bildes - der bricht das <img> mit "onerror" ab. Statt nur ein
  // kaputtes Bild-Icon zu zeigen, wird derselbe Pfad dann noch einmal per
  // fetch() als Text abgerufen (schnelle, kurze Fehlerantwort - kein
  // zweiter Dauerstream) und die eigentliche, konkrete Fehlermeldung
  // angezeigt.
  img.onerror = function(){
    img.style.display = 'none';
    fetch(url).then(function(r){
      return r.text().then(function(t){ return {status: r.status, text: t}; });
    }).then(function(res){
      if(res.text === 'WEBRTC' && printerId){ startWebRtcCam(printerId); return; }
      errBox.textContent = res.text || ('Kamera-Stream konnte nicht geladen werden (HTTP ' + res.status + ').');
      errBox.style.display = '';
    }).catch(function(){
      errBox.textContent = 'Kamera-Stream konnte nicht geladen werden.';
      errBox.style.display = '';
    });
  };
  img.src = url;
  document.getElementById('camModal').classList.add('show');
}
async function startWebRtcCam(printerId){
  const video = document.getElementById('camVideo');
  const errBox = document.getElementById('camError');
  const peer = camPeer = new RTCPeerConnection();
  try{
    peer.addTransceiver('video', {direction:'recvonly'});
    peer.ontrack = e => { video.srcObject = e.streams[0] || new MediaStream([e.track]); video.style.display = ''; };
    await peer.setLocalDescription(await peer.createOffer());
    // Die Kamera erwartet ein vollstaendiges Angebot: kurz auf die ICE-Kandidaten warten
    await new Promise(done => {
      if(peer.iceGatheringState === 'complete') return done();
      peer.onicegatheringstatechange = () => { if(peer.iceGatheringState === 'complete') done(); };
      setTimeout(done, 2000);
    });
    const res = await fetch('/camera/' + printerId + '/webrtc', {method:'POST',
      headers:{'Content-Type':'application/json'}, body: JSON.stringify({sdp: peer.localDescription.sdp})});
    const data = await res.json();
    if(!res.ok) throw new Error(data.error);
    if(camPeer === peer) await peer.setRemoteDescription({type:'answer', sdp: data.sdp});
  } catch(e){
    if(camPeer !== peer) return;
    errBox.textContent = String(e.message || e);
    errBox.style.display = '';
  }
}
function closeCam(){
  const video = document.getElementById('camVideo');
  if(camPeer){ camPeer.close(); camPeer = null; }
  video.srcObject = null;
  video.style.display = 'none';
  const img = document.getElementById('camImg');
  document.getElementById('camModal').classList.remove('show');
  img.onerror = null;
  img.src = '';
  document.getElementById('camError').style.display = 'none';
}

// MK6: Druckauftrags-Verlauf (Untermenue je Drucker-Kachel) -----------
let historyModalPrinterId = null;
// 'date' (Backend liefert bereits neueste zuerst) oder 'alpha'
// (Dateiname A-Z) - rein clientseitig, kein erneuter Server-Request noetig.
let historySortMode = 'date';
let lastHistoryEntries = [];

async function openHistoryModal(printerId){
  historyModalPrinterId = printerId;
  historySortMode = 'date';
  document.getElementById('historyModalBody').innerHTML = '<div class="history-empty">Wird geladen ...</div>';
  document.getElementById('historyModal').classList.add('show');
  await refreshHistoryModal();
}

function closeHistoryModal(){
  document.getElementById('historyModal').classList.remove('show');
  document.getElementById('historyModalBody').innerHTML = '';
  historyModalPrinterId = null;
}

async function refreshHistoryModal(){
  const printerId = historyModalPrinterId;
  if(!printerId) return;
  const body = document.getElementById('historyModalBody');
  let entries;
  try{
    const res = await fetch('/api/printers/' + printerId + '/history');
    entries = await res.json();
  } catch(e){
    body.innerHTML = '<div class="history-empty">Verlauf konnte nicht geladen werden.</div>';
    return;
  }
  if(historyModalPrinterId !== printerId) return; // Modal wurde inzwischen geschlossen/gewechselt
  lastHistoryEntries = entries || [];
  renderHistoryEntries();
}

function toggleHistorySort(){
  historySortMode = (historySortMode === 'date') ? 'alpha' : 'date';
  renderHistoryEntries();
}

function renderHistoryEntries(){
  const printerId = historyModalPrinterId;
  const body = document.getElementById('historyModalBody');
  const sortBtn = document.getElementById('historySortBtn');
  if(sortBtn){
    sortBtn.textContent = (historySortMode === 'date') ? t('sort_newest_first') : t('sort_alpha');
  }
  if(!lastHistoryEntries.length){
    body.innerHTML = `<div class="history-empty">${t('history_empty')}</div>`;
    return;
  }
  // 'date': Backend liefert bereits neueste zuerst - unveraendert uebernehmen.
  // 'alpha': Kopie sortieren, damit lastHistoryEntries (Backend-Reihenfolge)
  // beim naechsten Umschalten zurueck auf 'date' erhalten bleibt.
  const entries = (historySortMode === 'alpha')
    ? [...lastHistoryEntries].sort((a, b) => a.filename.localeCompare(b.filename, 'de'))
    : lastHistoryEntries;
  body.innerHTML = entries.map(e => {
    const thumb = e.has_image
      ? `<img class="history-thumb" src="/api/printers/${printerId}/history/${e.job_id}/thumbnail" alt="">`
      : `<div class="history-thumb-placeholder">${FILE_ICON}</div>`;
    const durText = formatDuration(e.duration_sec);
    const durHtml = durText ? ` &middot; Druckzeit ca. ${durText}` : '';
    return `
      <div class="history-item">
        ${thumb}
        <div class="history-body">
          <div class="history-filename">${escapeHtmlP(e.filename)}</div>
          <div class="history-date">${e.sent_at}${durHtml}</div>${costHtml(e.cost)}
        </div>
        <div class="history-actions">
          <button class="btn-mini" onclick="reprintHistoryEntry('${printerId}','${e.job_id}')">Erneut drucken</button>
          <button class="btn-mini" onclick="addHistoryEntryToQueue('${printerId}','${e.job_id}')">In Warteschlange</button>
          <button class="btn-mini" title="${t('parts_mark_btn')}" onclick="markStandardPart('history','${printerId}','${e.job_id}')">&#9734; ${t('parts_mark_short')}</button>
          <button class="btn-mini" onclick="openAssignModal('history','${printerId}','${e.job_id}')">${t('btn_assign')}</button>
          <button class="btn-mini btn-delete" onclick="deleteHistoryEntry('${printerId}','${e.job_id}')">${t('btn_delete')}</button>
        </div>
      </div>`;
  }).join('');
}

async function deleteHistoryEntry(printerId, jobId){
  if(!confirm('Diesen Druckauftrag wirklich aus dem Verlauf entfernen?')) return;
  try{
    const res = await fetch('/api/printers/' + printerId + '/history/' + jobId, { method:'DELETE' });
    if(!res.ok){
      const data = await res.json().catch(() => ({}));
      showToast(data.error || 'Fehler beim Loeschen.', 'err');
      return;
    }
  } catch(e){
    showToast('Netzwerkfehler beim Loeschen.', 'err');
    return;
  }
  await refreshHistoryModal();
}

async function reprintHistoryEntry(printerId, jobId){
  try{
    const res = await fetch('/api/printers/' + printerId + '/history/' + jobId + '/reprint', { method: 'POST' });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim erneuten Senden.', 'err');
      return;
    }
    // Drucker war beschaeftigt - Auftrag wurde in die
    // Warteschlange gelegt, statt sofort erneut gesendet zu werden.
    if(data.mode === 'queued'){
      closeHistoryModal();
      showToast(queuedToastText(data, 'Auftrag'), 'ok');
      return;
    }
    if(data.mode === 'ultimaker'){
      closeHistoryModal();
      showToast('Druckauftrag wird erneut gesendet ...', 'ok');
      // Kein echtes DOM-Element noetig - pollUltimakerProgress() will
      // darauf am Ende nur die 'uploading'-Klasse entfernen.
      await pollUltimakerProgress(printerId, data.job_id, { classList: { add(){}, remove(){} } });
    } else {
      closeHistoryModal();
      openAmsModal(printerId, data);
    }
  } catch(e){
    showToast('Netzwerkfehler beim erneuten Senden.', 'err');
  }
}

async function addHistoryEntryToQueue(printerId, jobId){
  try{
    const res = await fetch('/api/printers/' + printerId + '/history/' + jobId + '/queue', {
      method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({})
    });
    const data = await res.json();
    if(!res.ok){
      showToast(data.error || 'Fehler beim Hinzufuegen zur Warteschlange.', 'err');
      return;
    }
    showToast('In die Warteschlange gelegt.', 'ok');
  } catch(e){
    showToast('Netzwerkfehler beim Hinzufuegen zur Warteschlange.', 'err');
  }
}

// Warteschlange (Untermenue je Drucker-Kachel) ------------
let queueModalPrinterId = null;
let queueModalHasEntries = false;  // v2.0.1: fuer updateQueueSendButtonState()
