
// Sprache muss vor dem ersten refresh()/applyTranslations()-Lauf
// feststehen, da sonst Kacheln kurz in der falschen Sprache aufblitzen
// wuerden. Bei frischer Installation (noch keine config.json beim
// Programmstart, siehe CONFIG_WAS_FRESH/first_run) wird stattdessen
// zunaechst die Sprachauswahl gezeigt - erst danach startet der normale
// Seitenaufbau (inkl. periodischem refresh()).
async function initLanguageAndStart(){
  let settings = {};
  try{
    settings = await fetch('/api/settings').then(r => r.json());
  }catch(e){}
  if(settings && settings.language && I18N[settings.language]){
    currentLang = settings.language;
  }
  applyTranslations();
  populateLanguageSelect();
  setLayoutCols(getLayoutCols());
  loadVersion();
  checkUpdateSilent();
  if(settings && settings.first_run){
    showFirstRunLanguagePicker();
  }
  refresh();
  setInterval(refresh, 2500);
}
initLanguageAndStart();
