// Mehrsprachige Oberflaeche (de/en/fr/es/zh/ja/tr) - siehe
// SUPPORTED_LANGUAGES im Python-Teil. Es wird NUR die Oberflaeche
// (Labels, Schaltflaechen, Hinweistexte) uebersetzt; Fehlermeldungen vom
// Server (jsonify({"error": ...})) bleiben unabhaengig von dieser
// Einstellung auf Deutsch (siehe README, Abschnitt "Mehrsprachigkeit").
// t(key, vars) liefert den uebersetzten Text fuer die aktuell aktive
// Sprache (currentLang, siehe changeLanguage()); vars erlaubt einfache
// {platzhalter}-Ersetzung fuer Texte mit eingebetteten Werten (siehe
// z. B. farmbot_sub_bambu). Fehlt ein Key in der Zielsprache, wird auf
// Deutsch zurueckgefallen (und, falls auch das fehlt, der Key selbst
// angezeigt) - so bleibt die Oberflaeche auch bei einer unvollstaendigen
// Uebersetzung benutzbar.
let currentLang = 'de';

