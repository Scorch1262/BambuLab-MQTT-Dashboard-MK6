
// native-script Namen fuer den Sprachwaehler (auch fuer das Erststart-
// Fenster, siehe showFirstRunLanguagePicker() - dort DARF nicht uebersetzt
// werden, da die Zielsprache beim ersten Aufruf noch unbekannt ist).
const LANGUAGE_NAMES = {
  de: "Deutsch",
  en: "English",
  fr: "Francais",
  es: "Espanol",
  zh: "中文",
  ja: "日本語",
  tr: "Turkce"
};

function t(key, vars){
  let entry = (I18N[currentLang] && I18N[currentLang][key]);
  if(entry === undefined) entry = (I18N.de && I18N.de[key]);
  if(entry === undefined) return key;
  if(vars){
    for(const k in vars){
      entry = entry.split('{' + k + '}').join(vars[k]);
    }
  }
  return entry;
}

// Wendet die aktuelle Sprache auf alle statisch im HTML vorhandenen,
// mit data-i18n(-placeholder|-title) markierten Elemente an. Dynamisch
// per JS erzeugte Inhalte (Kacheln, Modals mit generierten Listen) nutzen
// stattdessen direkt t() im jeweiligen Template-String und muessen daher
// nicht hier erfasst werden - sie werden beim naechsten Neuaufbau (z. B.
// naechster refresh()-Zyklus) automatisch in der neuen Sprache gezeichnet.
function applyTranslations(){
  document.documentElement.setAttribute('lang', currentLang);
  document.querySelectorAll('[data-i18n]').forEach(el => {
    el.textContent = t(el.getAttribute('data-i18n'));
  });
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    el.setAttribute('placeholder', t(el.getAttribute('data-i18n-placeholder')));
  });
  document.querySelectorAll('[data-i18n-title]').forEach(el => {
    el.setAttribute('title', t(el.getAttribute('data-i18n-title')));
  });
}

async function changeLanguage(lang, skipSave){
  if(!I18N[lang]) return;
  currentLang = lang;
  applyTranslations();
  // Alle bereits gezeichneten dynamischen Bereiche neu aufbauen,
  // damit die per t() erzeugten Texte sofort in der neuen Sprache
  // erscheinen, statt erst beim naechsten periodischen refresh().
  try{ refresh(); }catch(e){}
  try{ const vis = id => document.getElementById(id).style.display === 'block';
       if(vis('materialPanel') || vis('partsPanel')) renderMaterial(); if(vis('logPanel')) lgRefresh(); }catch(e){}
  try{ if(typeof refreshPrinterManageList === 'function' && lastPrinterList) refreshPrinterManageList(lastPrinterList, lastGroupList); }catch(e){}
  try{ if(typeof refreshGroupsManageList === 'function' && lastGroupList) refreshGroupsManageList(lastGroupList); }catch(e){}
  try{ if(typeof refreshCamerasManageList === 'function' && lastCamsList) refreshCamerasManageList(lastCamsList); }catch(e){}
  try{ if(typeof refreshFarmbotManageList === 'function' && lastFarmbotList) refreshFarmbotManageList(lastFarmbotList); }catch(e){}
  if(!skipSave){
    try{
      await fetch('/api/settings', {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({language: lang})
      });
    }catch(e){}
  }
}

function populateLanguageSelect(){
  const sel = document.getElementById('languageSelect');
  if(!sel) return;
  sel.innerHTML = Object.keys(LANGUAGE_NAMES).map(code =>
    `<option value="${code}" ${code === currentLang ? 'selected' : ''}>${LANGUAGE_NAMES[code]}</option>`
  ).join('');
}

// Erststart-Sprachauswahl - erscheint als allererstes, bevor
// irgendetwas anderes auf der Seite geladen wird, wenn beim Programmstart
// noch keine config.json existierte (siehe CONFIG_WAS_FRESH/first_run im
// Python-Teil). Nutzt bewusst NUR die nativen Sprachnamen (LANGUAGE_NAMES)
// statt uebersetzter Button-Texte, da die Zielsprache hier per Definition
// noch nicht feststeht.
function showFirstRunLanguagePicker(){
  const overlay = document.createElement('div');
  overlay.id = 'firstRunLangOverlay';
  overlay.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:9999;display:flex;align-items:center;justify-content:center;';
  const box = document.createElement('div');
  box.style.cssText = 'background:var(--bg-card,#1e1e24);color:var(--text,#eee);border-radius:12px;padding:28px 32px;max-width:360px;text-align:center;box-shadow:0 10px 40px rgba(0,0,0,0.5);';
  box.innerHTML = '<div style="font-size:15px;margin-bottom:16px;">Sprache / Language / Langue / Idioma / 语言 / 言語 / Dil</div>';
  const list = document.createElement('div');
  list.style.cssText = 'display:flex;flex-direction:column;gap:8px;';
  Object.keys(LANGUAGE_NAMES).forEach(code => {
    const btn = document.createElement('button');
    btn.className = 'btn';
    btn.style.width = '100%';
    btn.textContent = LANGUAGE_NAMES[code];
    btn.onclick = async () => {
      overlay.remove();
      await changeLanguage(code);
    };
    list.appendChild(btn);
  });
  box.appendChild(list);
  overlay.appendChild(box);
  document.body.appendChild(overlay);
}

const CAM_ICON = `<svg viewBox="0 0 24 24"><path d="M4 7h3l1.5-2h7L17 7h3a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2zm8 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8z"/></svg>`;
const HIST_ICON = `<svg viewBox="0 0 24 24"><path d="M13 3a9 9 0 1 0 8.94 10h-2.02A7 7 0 1 1 13 5v4l5-4-5-4z"/><path d="M12 8v5l4 2-.75 1.3L11 14V8z"/></svg>`;
const FILE_ICON = `<svg viewBox="0 0 24 24"><path d="M6 2h9l5 5v15H6zm8 1.5V8h4.5z"/></svg>`;
// Warteschlangen-Symbol (Listen-Icon) fuer die Kachel.
const QUEUE_ICON = `<svg viewBox="0 0 24 24"><path d="M3 5h18v2H3zm0 6h18v2H3zm0 6h12v2H3z"/></svg>`;
