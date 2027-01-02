
async function loadVersion(){
  try{
    const res = await fetch('/api/version');
    const data = await res.json();
    document.getElementById('verBadge').textContent = 'v' + data.version;
  } catch(e){ /* Version ist rein informativ - Fehler hier ignorieren */ }
}

// Update-Button. Beim Laden wird still geprueft (Button hebt sich
// hervor, wenn eine neuere Version im GitHub-Repo liegt); Klick = pruefen,
// bei neuer Version nach Rueckfrage installieren, danach warten bis das
// Dashboard neu gestartet ist und Seite neu laden.
let updateInfo = null;
function updReasonText(info){
  if(info.reason === 'release_pending') return t('upd_release_pending', {v: info.latest});
  if(info.reason === 'container') return t('upd_container', {v: info.latest});
  if(info.reason === 'platform') return t('upd_platform', {v: info.latest});
  return '';
}
async function checkUpdateSilent(){
  try{
    const res = await fetch('/api/update/check');
    if(!res.ok) return;
    updateInfo = await res.json();
    const btn = document.getElementById('updateBtn');
    if(btn) btn.classList.toggle('has-update', !!(updateInfo.available && updateInfo.can_update));
    const st = document.getElementById('updateStatusText');
    if(st) st.textContent = updateInfo.available ? t('upd_available', {latest: updateInfo.latest, cur: updateInfo.current}) : '';
  } catch(e){ /* offline/GitHub nicht erreichbar - ignorieren */ }
}
async function updateClick(){
  const btn = document.getElementById('updateBtn');
  btn.disabled = true;
  try{
    const res = await fetch('/api/update/check');
    const info = await res.json();
    if(!res.ok){ showToast(t('upd_check_failed') + ' ' + (info.error || ''), 'err'); return; }
    updateInfo = info;
    if(!info.available){ showToast(t('upd_up_to_date', {v: info.current}), 'ok'); return; }
    if(!info.can_update){ showToast(updReasonText(info), 'err'); return; }
    if(!confirm(t('upd_confirm', {cur: info.current, latest: info.latest}))) return;
    showToast(t('upd_installing'), 'ok');
    const r2 = await fetch('/api/update/apply', {method:'POST'});
    if(!r2.ok){ showToast(t('upd_failed'), 'err'); return; }
    // Status pollen (EXE-Download kann dauern), danach auf Neustart warten
    let tries = 0, newVer = info.latest, restarting = false;
    const wait = async () => {
      tries++;
      try{
        if(!restarting){
          const s = await fetch('/api/update/status', {cache:'no-store'});
          if(s.ok){
            const j = await s.json();
            if(j.state === 'error'){ showToast(t('upd_failed') + ' ' + (j.message || ''), 'err'); return; }
            if(j.state === 'restarting'){ restarting = true; if(j.version) newVer = j.version; showToast(t('upd_restarting', {v: newVer}), 'ok'); }
          }
        } else {
          const v = await fetch('/api/version', {cache:'no-store'});
          if(v.ok){ const j = await v.json(); if(j.version === newVer){ location.reload(); return; } }
        }
      } catch(e){ restarting = true; /* Server gerade weg = Neustart laeuft */ }
      if(tries < 400) setTimeout(wait, restarting ? 1500 : 2000);
      else showToast(t('upd_manual_restart'), 'err');
    };
    setTimeout(wait, 2000);
  } catch(e){
    showToast(t('upd_check_failed') + ' ' + e, 'err');
  } finally {
    btn.disabled = false;
  }
}

// Speicherort der Druckdateien
let storInfo = null, storBrowsePath = '', storBrowseParent = null, storPollTimer = null;
async function storageRefresh(){
  try{ storInfo = await fetch('/api/storage', {cache:'no-store'}).then(r => r.json()); }catch(e){ return; }
  const inp = document.getElementById('storDirInput');
  if(inp && document.activeElement !== inp) inp.value = storInfo.effective || '';
  if(inp) inp.placeholder = storInfo.default || '';
  const info = document.getElementById('storInfo');
  if(info) info.textContent = t('stor_current') + ' ' + storInfo.effective + (storInfo.is_default ? ' (' + t('stor_default_tag') + ')' : '')
    + ' \u2013 ' + t('stor_size', {n: storInfo.files, s: formatBytes(storInfo.bytes)});
  const st = storInfo.status || {};
  if(st.state === 'running') storageShowProgress(st);
}
function storageShowProgress(st){
  const bar = document.getElementById('storBar'), fill = document.getElementById('storBarFill'), txt = document.getElementById('storStatus');
  const b = document.getElementById('storApplyBtn');
  if(b) b.disabled = true;
  bar.style.display = '';
  const pct = st.total_bytes ? Math.min(99, Math.round(100 * st.done_bytes / st.total_bytes)) : 50;
  fill.style.width = pct + '%';
  txt.textContent = st.phase === 'finish' ? t('stor_finishing')
    : t('stor_moving', {a: st.done_files, b: st.total_files, s: formatBytes(st.done_bytes), p: formatBytes(st.total_bytes)});
  if(!storPollTimer) storPollTimer = setInterval(storagePoll, 1000);
}
async function storagePoll(){
  let d;
  try{ d = await fetch('/api/storage', {cache:'no-store'}).then(r => r.json()); }catch(e){ return; }
  const st = d.status || {};
  if(st.state === 'running'){ storageShowProgress(st); return; }
  clearInterval(storPollTimer); storPollTimer = null;
  const b = document.getElementById('storApplyBtn'); if(b) b.disabled = false;
  document.getElementById('storBar').style.display = 'none';
  const txt = document.getElementById('storStatus');
  if(st.state === 'error'){
    txt.textContent = '';
    showToast((st.message || t('stor_failed')) + (st.errors && st.errors.length ? ' ' + st.errors[0] : ''), 'err');
  } else if(st.state === 'done'){
    txt.textContent = t('stor_done');
    showToast(t('stor_done'), 'ok');
  }
  storageRefresh();
}
function storageReset(){
  document.getElementById('storDirInput').value = (storInfo && storInfo.default) || '';
}
async function storageApply(){
  const inp = document.getElementById('storDirInput');
  const path = inp.value.trim();
  const move = document.getElementById('storMove').checked;
  if(!path){ showToast(t('stor_need_path'), 'err'); return; }
  if(storInfo && path === storInfo.effective){ showToast(t('stor_same'), 'err'); return; }
  if(!confirm(t(move ? 'stor_confirm_move' : 'stor_confirm_switch', {p: path}))) return;
  let res, data;
  try{
    res = await fetch('/api/storage/apply', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({path, move})});
    data = await res.json().catch(() => ({}));
  }catch(e){ showToast(t('stor_failed'), 'err'); return; }
  if(!res.ok){ showToast(data.error || t('stor_failed'), 'err'); return; }
  if(move){ storageShowProgress(data.status || {state:'running', phase:'copy', done_files:0, total_files:0, done_bytes:0, total_bytes:0}); }
  else { showToast(t('stor_switched'), 'ok'); storageRefresh(); }
}
function storageBrowseOpen(){
  document.getElementById('storModal').classList.add('show');
  storageBrowse(document.getElementById('storDirInput').value.trim());
}
async function storageBrowse(path){
  const err = document.getElementById('storModalError');
  err.style.display = 'none';
  let res, d;
  try{
    res = await fetch('/api/storage/browse?path=' + encodeURIComponent(path || ''));
    d = await res.json();
  }catch(e){ err.textContent = t('stor_failed'); err.style.display = 'block'; return; }
  if(!res.ok){ err.textContent = d.error || t('stor_failed'); err.style.display = 'block'; return; }
  storBrowsePath = d.path; storBrowseParent = d.parent;
  document.getElementById('storPathInput').value = d.path;
  document.getElementById('storUpBtn').disabled = !d.parent;
  document.getElementById('storWritable').textContent = d.writable ? '' : t('stor_not_writable');
  const roots = document.getElementById('storRoots'); roots.innerHTML = '';
  (d.roots || []).forEach(r => {
    const b = document.createElement('button'); b.className = 'btn btn-ghost'; b.textContent = r;
    b.onclick = () => storageBrowse(r); roots.appendChild(b);
  });
  const list = document.getElementById('storDirList'); list.innerHTML = '';
  if(!d.dirs.length){ const e = document.createElement('div'); e.className = 'stor-empty'; e.textContent = t('stor_empty'); list.appendChild(e); }
  d.dirs.forEach(n => {
    const el = document.createElement('div'); el.className = 'stor-item'; el.textContent = '\uD83D\uDCC1 ' + n;
    el.onclick = () => storageBrowse(d.path.replace(/[\\/]+$/, '') + d.sep + n);
    list.appendChild(el);
  });
}
function storageBrowseUp(){ if(storBrowseParent) storageBrowse(storBrowseParent); }
async function storageMkdir(){
  const name = prompt(t('stor_newfolder_prompt'));
  if(!name) return;
  let res, d;
  try{
    res = await fetch('/api/storage/mkdir', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({parent: storBrowsePath, name})});
    d = await res.json().catch(() => ({}));
  }catch(e){ showToast(t('stor_failed'), 'err'); return; }
  if(!res.ok){ showToast(d.error || t('stor_failed'), 'err'); return; }
  storageBrowse(d.path);
}
function storagePick(){
  document.getElementById('storDirInput').value = storBrowsePath;
  document.getElementById('storModal').classList.remove('show');
}

// Dienst neu starten - wartet, bis der Server mit anderer Boot-ID wieder antwortet, und laedt die Seite neu.
async function restartClick(){
  if(!confirm(t('restart_confirm'))) return;
  const btn = document.getElementById('restartBtn'), st = document.getElementById('restartStatusText');
  btn.disabled = true;
  let boot = null;
  try{ const v = await fetch('/api/version', {cache:'no-store'}).then(r => r.json()); boot = v.boot; }catch(e){}
  try{
    const r = await fetch('/api/restart', {method:'POST'});
    if(!r.ok){ showToast(t('restart_failed'), 'err'); btn.disabled = false; return; }
  }catch(e){ showToast(t('restart_failed'), 'err'); btn.disabled = false; return; }
  showToast(t('restart_running'), 'ok'); if(st) st.textContent = t('restart_running');
  waitForRestart(boot, btn, st);
}

// Wartet, bis der Server mit neuer Boot-ID antwortet, und laedt dann die Seite neu.
function waitForRestart(boot, btn, st){
  let tries = 0, down = false;
  const wait = async () => {
    tries++;
    try{
      const v = await fetch('/api/version', {cache:'no-store'});
      if(v.ok){ const j = await v.json(); if((boot && j.boot !== boot) || (!boot && down)){ location.reload(); return; } }
    }catch(e){ down = true; }
    if(tries < 200) setTimeout(wait, 1500);
    else { showToast(t('upd_manual_restart'), 'err'); btn.disabled = false; if(st) st.textContent = ''; }
  };
  setTimeout(wait, 2500);
}

// Log-Anzeige (Einstellungen). Pollt /api/log nur, solange der
// Einstellungen-Modus offen ist.
let logLast = 0, logTimer = null;
async function pollLog(){
  try{
    const res = await fetch('/api/log?since=' + logLast, {cache:'no-store'});
    if(!res.ok) return;
    const d = await res.json();
    const box = document.getElementById('logBox');
    if(d.last < logLast){ box.textContent = ''; }   // Server neu gestartet/geleert
    if(d.lines.length){
      box.textContent += (box.textContent ? '\n' : '') + d.lines.map(l => l.t + '  ' + l.text).join('\n');
      const all = box.textContent.split('\n');
      if(all.length > 1500) box.textContent = all.slice(-1500).join('\n');
      const as = document.getElementById('logAutoScroll');
      if(as && as.checked) box.scrollTop = box.scrollHeight;
    }
    logLast = d.last;
  } catch(e){}
}
function startLogPolling(){ if(logTimer) return; pollLog(); logTimer = setInterval(pollLog, 2000); }
function stopLogPolling(){ if(logTimer){ clearInterval(logTimer); logTimer = null; } }
async function clearLog(){
  try{ await fetch('/api/log/clear', {method:'POST'}); } catch(e){}
  document.getElementById('logBox').textContent = '';
  logLast = 0;
}
async function copyLog(){
  const txt = document.getElementById('logBox').textContent;
  try{ await navigator.clipboard.writeText(txt); showToast(t('log_copied'), 'ok'); }
  catch(e){
    const r = document.createRange(); r.selectNodeContents(document.getElementById('logBox'));
    const sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
    showToast(t('log_copy_select'), 'ok');
  }
}

// Globale Warteschlange (Einstellungen)
async function refreshGlobalQueueSection(){
  const cb = document.getElementById('globalQueueToggle');
  const why = document.getElementById('globalQueueReason');
  if(!cb) return;
  try{
    const d = await fetch('/api/global_queue', {cache:'no-store'}).then(r => r.json());
    cb.checked = !!d.enabled;
    cb.disabled = !d.eligible;                       // ausgegraut, wenn nicht moeglich
    cb.parentElement.style.opacity = d.eligible ? '1' : '0.5';
    why.textContent = d.eligible ? '' : t('gq_reason_' + d.reason);
  } catch(e){}
}
async function toggleGlobalQueue(cb){
  try{
    const res = await fetch('/api/global_queue', {method:'POST', headers:{'Content-Type':'application/json'},
                                                   body: JSON.stringify({enabled: cb.checked})});
    const d = await res.json();
    if(!res.ok){ showToast(d.error || t('upd_failed'), 'err'); }
    else showToast(t(d.enabled ? 'gq_enabled_toast' : 'gq_disabled_toast'), 'ok');
  } catch(e){ showToast(String(e), 'err'); }
  refreshGlobalQueueSection();
  refresh();
}

// MK6: Kartenlayout 1/2/3/4-spaltig (4 seit v2.4.0), Auswahl wird lokal im
// Browser gemerkt (localStorage) - reine Anzeige-Praeferenz, kein Server-/
// config.json-Zustand, da jeder Nutzer/Browser sein eigenes Layout haben kann.
function getLayoutCols(){
  try{
    const v = parseInt(localStorage.getItem('dashboardLayoutCols'), 10);
    return [1,2,3,4].includes(v) ? v : 1;
  } catch(e){ return 1; }
}
function setLayoutCols(cols){
  const list = document.getElementById('printerList');
  list.classList.remove('cols-2','cols-3','cols-4');
  if(cols === 2) list.classList.add('cols-2');
  if(cols === 3) list.classList.add('cols-3');
  if(cols === 4) list.classList.add('cols-4');
  document.querySelectorAll('.layout-btn').forEach(b=>{
    b.classList.toggle('active', parseInt(b.dataset.cols,10) === cols);
  });
  try{ localStorage.setItem('dashboardLayoutCols', String(cols)); } catch(e){ /* z.B. privater Modus - Auswahl bleibt dann nur fuer diese Sitzung aktiv */ }
}

// Kein gemeinsames Kameras-Modal mehr - externe RTSP-Kameras
// erscheinen als eigene Kachel (siehe cardForCamera()); die Anzeige selbst
// laeuft weiterhin ueber dasselbe Kamera-Modal wie die Drucker-Kamera
// (openCamUrl()).
function openExternalCam(camId){
  openCamUrl('/camera/rtsp/' + camId + '?_=' + Date.now());
}

// ----------------------------------------------------------------------
// Einstellungen-Modus - Drucker-/Raum-/Kamera-Verwaltung sowie
// Verlaufs-Einstellung. Siehe #settingsPanel-Markup sowie die Backend-
// Routen /api/groups, /api/rtsp-cameras, /api/printers/reorder,
// /api/printers/<id>/group, /api/settings.
// ----------------------------------------------------------------------
let settingsMode = false;
