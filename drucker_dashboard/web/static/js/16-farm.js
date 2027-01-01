
// ======================================================================
// DruckerFarm - virtuelle Werkstatt (isometrisches SVG)
// Regale, Arbeitsplatten, stilisierte Bambu-Lab-/UltiMaker-Drucker und AMS,
// frei platzierbar; Drucker/AMS werden realen Druckern zugewiesen und zeigen
// deren Status (Animation: Druckt / Leerlauf / Offline / Fehler).
// Die Modelle sind stilisierte Nachbauten (keine Fotos/CAD-Daten).
// ======================================================================
// Frontale Ansicht (schiefe Parallelprojektion): x -> rechts, z -> hoch, Tiefe y nur leicht nach oben/rechts versetzt
const FARM_BT = 5, FARM_RAD = 8, FARM_TW = 30, FARM_KX = 5, FARM_KY = 6, FARM_ZS = 1.5, FARM_MAXW = 60, FARM_MAXD = 30;
// Raumgroesse passt sich automatisch an die Objekte an (farmAutoSize); Grenzen siehe FARM_MAXW/FARM_MAXD
let FARM_W = 22, FARM_D = 12;
const FARM_MODELS = {
  // fw/fd = Gehaeuse in Zellen (1 Zelle = 20 cm); Farben/Aufbau nach Herstellerfotos; h in cm
  bambu_x1c:   {brand:'bambu', name:'Bambu Lab X1 Carbon', w:2, d:2, fw:1.95, fd:1.95, h:46, style:'enc', body:'#b4b8be', lid:'#b4b8be', top:'glass', screen:'raised', bh:4, th:8, glassA:0.74, txt:'X1-Carbon', txtU:0.72},
  bambu_x1e:   {brand:'bambu', name:'Bambu Lab X1E', w:2, d:2, fw:1.95, fd:1.95, h:46, style:'enc', body:'#b4b8be', lid:'#b4b8be', top:'glass', screen:'raised', bh:4, th:8, glassA:0.74, txt:'X1E', txtU:0.72},
  bambu_p1s:   {brand:'bambu', name:'Bambu Lab P1S', w:2, d:2, fw:1.95, fd:1.95, h:46, style:'enc', body:'#34373c', lid:'#3a3d42', top:'solid', screen:'flat', logoCol:'#26282c', bh:4, th:7, glassA:0.7, txt:'P1S', txtCol:'#9aa0a8', txtU:0.74},
  bambu_p2s:   {brand:'bambu', name:'Bambu Lab P2S', w:2, d:2, fw:1.96, fd:2.03, h:48, style:'enc', body:'#8e939a', lid:'#8e939a', top:'solid', screen:'raised', logoCol:'#1c1e21', bh:4, th:8, glassA:0.7, txt:'P2S', txtCol:'#2a2c30', txtU:0.74},
  bambu_p1p:   {brand:'bambu', name:'Bambu Lab P1P', w:2, d:2, fw:1.95, fd:1.95, h:40, style:'frame', body:'#3a3d42', lid:'#2a2d31', bh:6},
  bambu_x2d:   {brand:'bambu', name:'Bambu Lab X2D (Maße geschätzt)', w:2, d:2, fw:1.98, fd:2.0, h:50, style:'enc', body:'#43474d', lid:'#43474d', sideCol:'#43474d', side:'glass', top:'glass', screen:'raised', bh:4, th:8, glassA:0.76, txt:'X2D', txtCol:'#c9ced5', txtU:0.7},
  bambu_a1:    {brand:'bambu', name:'Bambu Lab A1', w:2, d:2, fw:1.92, fd:2.05, h:43, style:'slinger', body:'#d6d8dc', lid:'#a5aab1', bh:6, cols:2, txt:'A1'},
  bambu_a1mini:{brand:'bambu', name:'Bambu Lab A1 mini', w:2, d:2, fw:1.74, fd:1.58, h:36, style:'slinger', body:'#d6d8dc', lid:'#a5aab1', bh:6, cols:1},
  bambu_a2l:   {brand:'bambu', name:'Bambu Lab A2L (Maße geschätzt)', w:3, d:3, fw:2.5, fd:2.6, h:56, style:'slinger', body:'#dcdee1', lid:'#a5aab1', bh:7, cols:2, txt:'A2L'},
  bambu_h2d:   {brand:'bambu', name:'Bambu Lab H2D', w:3, d:3, fw:2.57, fd:2.46, h:63, style:'enc', body:'#222427', lid:'#222427', sideCol:'#b9bdc2', pillar:'#c9ccd0', side:'glass', top:'glass', screen:'raised', bh:4, th:9, heads:2, glassA:0.74, txt:'H2D', txtCol:'#d9dce0', txtU:0.78},
  bambu_h2s:   {brand:'bambu', name:'Bambu Lab H2S (Maße geschätzt)', w:2, d:2, fw:1.98, fd:1.96, h:52, style:'enc', body:'#222427', lid:'#222427', sideCol:'#b9bdc2', pillar:'#c9ccd0', top:'glass', screen:'raised', logoCol:'#17191c', bh:4, th:8, heads:2, glassA:0.74, txt:'H2S', txtCol:'#d9dce0', txtU:0.78},
  bambu_h2c:   {brand:'bambu', name:'Bambu Lab H2C (Maße geschätzt)', w:3, d:3, fw:2.57, fd:2.46, h:63, style:'enc', body:'#1d1f22', lid:'#1d1f22', sideCol:'#2a2c30', side:'glass', top:'glass', screen:'raised', bh:4, th:9, heads:2, glassA:0.74, txt:'H2C', txtCol:'#d9dce0', txtU:0.78},
  um_s7:       {brand:'ultimaker', name:'UltiMaker S7', w:3, d:3, fw:2.48, fd:2.3, h:52, style:'ums', body:'#e3e6e9', lid:'#eceef0', light:true, doors:1},
  um_s5:       {brand:'ultimaker', name:'UltiMaker S5', w:3, d:3, fw:2.48, fd:2.3, h:52, style:'ums', body:'#e3e6e9', lid:'#eceef0', light:true, doors:2},
  um_s3:       {brand:'ultimaker', name:'UltiMaker S3', w:2, d:2, fw:1.97, fd:1.75, h:38, style:'ums', body:'#e3e6e9', lid:'#eceef0', light:true, doors:1},
  um_3:        {brand:'ultimaker', name:'Ultimaker 3', w:2, d:2, fw:1.71, fd:1.9, h:40, style:'ums', body:'#26282c', lid:'#2e3136', doors:1},
  um_2plus:    {brand:'ultimaker', name:'Ultimaker 2+', w:2, d:2, fw:1.79, fd:1.71, h:39, style:'umopen', body:'#ececee', lid:'#ececee'}
};
// Weitere Hersteller (Nachbauten nach Herstellerfotos; Masse geschaetzt, nicht aus CAD-Daten)
const FARM_BRANDS = [['bambu','Bambu Lab'],['ultimaker','UltiMaker'],['creality','Creality'],['snapmaker','Snapmaker'],['anycubic','Anycubic'],['elegoo','Elegoo'],['qidi','QIDI'],['flashforge','Flashforge'],['makerbot','MakerBot'],['prusa','Prusa'],['formlabs','Formlabs'],['phrozen','Phrozen'],['asiga','Asiga']];
// Welche echten Drucker-Typen (Typ in den Einstellungen) zu welchem Hersteller im Farm-Modell passen
const FARM_BRAND_TYPES = {bambu:['bambu'], ultimaker:['ultimaker'], creality:['creality_k1','creality_k1c','creality_k1max','creality_k1se','creality_other','octoprint'], formlabs:['formlabs','formlabs_studio1','formlabs_wash','formlabs_cure','formlabs_studio_wc'],
  snapmaker:['snapmaker2','snapmaker_u1','octoprint'], anycubic:['anycubic_kobra','anycubic_rinkhals','octoprint'], qidi:['qidi','octoprint'], makerbot:['makerbot'], elegoo:['elegoo_cc','elegoo_neptune','octoprint'], flashforge:['flashforge','octoprint'], prusa:['prusa_core_one','prusa_core_one_l','prusa_mk4','prusa_mk39','prusa_mk35','prusa_mk3','prusa_mini','prusa_xl','prusa_sl1','prusa_other','octoprint'], phrozen:['octoprint'], asiga:['octoprint']};
function farmBrandTypes(b){ return FARM_BRAND_TYPES[b] || [b]; }
(function(){
  const E = ' (Maße geschätzt)', add = (id, brand, name, w, d, fw, fd, h, style, o) => { FARM_MODELS[id] = Object.assign({brand:brand, name:name + E, w:w, d:d, fw:fw, fd:fd, h:h, style:style}, o); };
  const enc = {bh:4, th:8, glassA:0.72, screen:'raised'};
  // Bambu Lab (weitere)
  add('bambu_h2dpro','bambu','Bambu Lab H2D Pro',3,3,2.57,2.46,63,'enc',Object.assign({}, FARM_MODELS.bambu_h2d, {txt:'H2D Pro'}));
  add('bambu_h3c','bambu','Bambu Lab H3C',3,3,2.57,2.46,63,'enc',Object.assign({}, FARM_MODELS.bambu_h2c, {txt:'H3C'}));
  add('bambu_p3c','bambu','Bambu Lab P3C',2,2,1.96,2.03,48,'enc',Object.assign({}, FARM_MODELS.bambu_p2s, {txt:'P3C'}));
  add('um_s5pro','ultimaker','UltiMaker S5 Pro',3,3,2.48,2.3,52,'ums',Object.assign({}, FARM_MODELS.um_s5));
  // Creality
  const cr = Object.assign({}, enc, {mk:'Creality', logo:false, frameLine:'#7a828c'});
  add('cr_k1c','creality','Creality K1C',2,2,1.78,1.7,43,'enc',Object.assign({}, cr, {body:'#3a3d42', lid:'#3a3d42', top:'solid', txt:'K1C', txtCol:'#9aa0a8', txtU:0.74}));
  add('cr_k1max','creality','Creality K1 Max',3,3,2.2,2.1,52,'enc',Object.assign({}, cr, {body:'#3a3d42', lid:'#3a3d42', top:'glass', txt:'K1 Max', txtCol:'#9aa0a8', txtU:0.72}));
  add('cr_k2','creality','Creality K2',2,2,1.9,1.95,50,'enc',Object.assign({}, cr, {body:'#2d3035', lid:'#2d3035', top:'glass', txt:'K2', txtCol:'#c9ced5', txtU:0.74}));
  add('cr_k2pro','creality','Creality K2 Pro',2,2,2.0,2.05,52,'enc',Object.assign({}, cr, {body:'#2d3035', lid:'#2d3035', top:'glass', txt:'K2 Pro', txtCol:'#c9ced5', txtU:0.72}));
  add('cr_k2plus','creality','Creality K2 Plus',3,3,2.6,2.5,62,'enc',Object.assign({}, cr, {body:'#2d3035', lid:'#2d3035', top:'glass', txt:'K2 Plus', txtCol:'#c9ced5', txtU:0.7, heads:1}));
  add('cr_k2se','creality','Creality K2 SE',2,2,1.9,1.9,48,'enc',Object.assign({}, cr, {body:'#e1e3e6', lid:'#e1e3e6', top:'solid', txt:'K2 SE', txtCol:'#4e555c', txtU:0.72}));
  add('cr_k3','creality','Creality K3',2,2,1.85,1.8,47,'enc',Object.assign({}, cr, {body:'#e1e3e6', lid:'#e1e3e6', top:'solid', txt:'K3', txtCol:'#4e555c', txtU:0.74}));
  add('cr_sparkx','creality','Creality SPARKX i7',2,2,1.7,1.7,42,'enc',Object.assign({}, cr, {body:'#e8892f', lid:'#e8892f', top:'solid', txt:'SPARKX i7', txtCol:'#2a2c30', txtU:0.7}));
  add('cr_e3v3neo','creality','Creality Ender-3 V3 Neo',2,2,1.75,1.85,48,'slinger',{body:'#2d3035', lid:'#4a4f57', bh:6, cols:1, mk:'Creality', txt:'Ender-3 V3 Neo'});
  add('cr_e3v3se','creality','Creality Ender-3 V3 SE',2,2,1.75,1.85,48,'slinger',{body:'#2d3035', lid:'#4a4f57', bh:6, cols:1, mk:'Creality', txt:'Ender-3 V3 SE'});
  add('cr_e3v3ke','creality','Creality Ender-3 V3 KE',2,2,1.75,1.85,48,'slinger',{body:'#2d3035', lid:'#e8892f', bh:6, cols:1, mk:'Creality', txt:'Ender-3 V3 KE'});
  add('cr_e3v3mega','creality','Creality Ender-3 V3 Mega',3,3,2.2,2.3,56,'slinger',{body:'#2d3035', lid:'#4a4f57', bh:7, cols:2, mk:'Creality', txt:'Ender-3 V3 Mega'});
  add('cr_e5max','creality','Creality Ender-5 Max',3,3,2.4,2.5,70,'slinger',{body:'#2d3035', lid:'#4a4f57', bh:7, cols:2, mk:'Creality', txt:'Ender-5 Max'});
  // Snapmaker, Anycubic, Elegoo, Flashforge, Prusa
  add('sm_u1','snapmaker','Snapmaker U1',2,2,2.0,2.0,50,'enc',Object.assign({}, enc, {mk:'Snapmaker', logo:false, body:'#e4e6e9', lid:'#e4e6e9', top:'glass', heads:2, txt:'U1', txtCol:'#3d4147', txtU:0.74}));
  add('ac_kobra2max','anycubic','Anycubic Kobra 2 Max',3,3,2.8,2.7,66,'slinger',{body:'#3a3d42', lid:'#5a606a', bh:7, cols:2, mk:'Anycubic', txt:'Kobra 2 Max'});
  add('ac_kobra3c','anycubic','Anycubic Kobra 3 Combo',3,3,2.2,2.4,48,'slinger',{body:'#3a3d42', lid:'#5a606a', bh:6, cols:1, mk:'Anycubic', txt:'Kobra 3'});
  add('el_cc2','elegoo','Elegoo Centauri Carbon 2',2,2,2.0,2.05,46,'enc',Object.assign({}, enc, {mk:'Elegoo', logo:false, body:'#2b2e33', lid:'#2b2e33', top:'glass', txt:'Centauri Carbon 2', txtCol:'#c9ced5', txtU:0.6}));
  add('el_giga','elegoo','Elegoo OrangeStorm Giga',6,6,5.4,5.4,140,'frame',{body:'#2b2e33', lid:'#e8892f', bh:10, txt:'OrangeStorm Giga'});
  add('ff_5mpro','flashforge','Flashforge Adventurer 5M Pro',3,3,2.35,2.5,49,'enc',Object.assign({}, enc, {mk:'Flashforge', logo:false, body:'#e4e6e9', lid:'#e4e6e9', top:'glass', txt:'5M Pro', txtCol:'#3d4147', txtU:0.72}));
  add('pr_mk4s','prusa','Prusa MK4S',2,2,1.9,2.1,40,'slinger',{body:'#2a2a2d', lid:'#f2762e', bh:6, cols:1, mk:'Prusa', txt:'MK4S'});
  const pr = {bh:6, cols:1, mk:'Prusa'};
  add('pr_mk39s','prusa','Prusa MK3.9S',2,2,1.9,2.1,40,'slinger',Object.assign({}, pr, {body:'#2a2a2d', lid:'#f2762e', txt:'MK3.9S'}));
  add('pr_mk35s','prusa','Prusa MK3.5S',2,2,1.9,2.1,40,'slinger',Object.assign({}, pr, {body:'#2a2a2d', lid:'#f2762e', txt:'MK3.5S'}));
  add('pr_mini','prusa','Prusa MINI+',2,2,1.5,1.6,36,'slinger',Object.assign({}, pr, {body:'#2a2a2d', lid:'#f2762e', txt:'MINI+'}));
  add('pr_coreone','prusa','Prusa CORE One',2,2,1.9,2.0,50,'enc',Object.assign({}, enc, {mk:'Prusa', logo:false, body:'#2a2a2d', lid:'#f2762e', top:'glass', txt:'CORE One', txtCol:'#c9ced5', txtU:0.72}));
  add('pr_xl','prusa','Prusa XL',3,3,2.6,2.7,80,'frame',{body:'#2a2a2d', lid:'#f2762e', bh:8, txt:'Prusa XL'});
  // Weitere Modelle der unterstuetzten Hersteller
  const enclosed = (mk, body, txt, extra) => Object.assign({}, enc, {mk:mk, logo:false, body:body, lid:body, top:'glass', txt:txt, txtCol: body > '#8' ? '#3d4147' : '#c9ced5', txtU:0.68}, extra || {});
  const bed = (mk, body, lid, txt, cols) => ({body:body, lid:lid, bh:6, cols:cols || 1, mk:mk, txt:txt});
  add('sm_a250t','snapmaker','Snapmaker 2.0 A250T',2,2,1.9,2.0,45,'frame',{body:'#3a3d42', lid:'#8a9099', bh:8, txt:'A250T'});
  add('sm_a350t','snapmaker','Snapmaker 2.0 A350T',3,3,2.4,2.5,55,'frame',{body:'#3a3d42', lid:'#8a9099', bh:8, txt:'A350T'});
  add('ac_kobra2pro','anycubic','Anycubic Kobra 2 Pro',2,2,1.9,2.0,48,'slinger',bed('Anycubic','#3a3d42','#5a606a','Kobra 2 Pro'));
  add('ac_kobra3v2','anycubic','Anycubic Kobra 3 V2',2,2,2.0,2.0,48,'slinger',bed('Anycubic','#3a3d42','#5a606a','Kobra 3 V2'));
  add('ac_kobra3max','anycubic','Anycubic Kobra 3 Max',3,3,2.8,2.7,66,'slinger',bed('Anycubic','#3a3d42','#5a606a','Kobra 3 Max',2));
  add('ac_kobras1','anycubic','Anycubic Kobra S1',2,2,2.0,2.05,48,'enc',enclosed('Anycubic','#2d3035','Kobra S1'));
  add('ac_kobras1max','anycubic','Anycubic Kobra S1 Max',3,3,2.6,2.6,60,'enc',enclosed('Anycubic','#2d3035','S1 Max'));
  add('ac_kobrax','anycubic','Anycubic Kobra X',2,2,2.0,2.0,46,'slinger',bed('Anycubic','#e4e6e9','#5a606a','Kobra X'));
  add('ac_photonm7','anycubic','Anycubic Photon Mono M7',2,2,1.4,1.4,47,'resin',{body:'#2d3035', bh:13, cover:'#ff9f3a', mk:'Anycubic', txt:'Mono M7'});
  add('el_cc','elegoo','Elegoo Centauri Carbon',2,2,2.0,2.05,46,'enc',enclosed('Elegoo','#2b2e33','Centauri Carbon'));
  add('el_neptune4pro','elegoo','Elegoo Neptune 4 Pro',2,2,1.9,2.0,48,'slinger',bed('Elegoo','#2b2e33','#e8892f','Neptune 4 Pro'));
  add('el_neptune4max','elegoo','Elegoo Neptune 4 Max',3,3,2.7,2.7,68,'slinger',bed('Elegoo','#2b2e33','#e8892f','Neptune 4 Max',2));
  add('qd_q1pro','qidi','QIDI Q1 Pro',2,2,2.0,2.0,49,'enc',enclosed('QIDI','#2b2e33','Q1 Pro'));
  add('qd_q2','qidi','QIDI Q2',2,2,2.0,2.0,50,'enc',enclosed('QIDI','#2b2e33','Q2'));
  add('qd_plus4','qidi','QIDI X-Plus 4',3,3,2.3,2.3,56,'enc',enclosed('QIDI','#2b2e33','Plus4'));
  add('qd_xmax3','qidi','QIDI X-Max 3',3,3,2.6,2.5,58,'enc',enclosed('QIDI','#2b2e33','X-Max 3'));
  add('ff_5m','flashforge','Flashforge Adventurer 5M',2,2,2.0,2.1,47,'frame',{body:'#2d3035', lid:'#8a9099', bh:8, txt:'5M'});
  add('ff_ad5x','flashforge','Flashforge AD5X',2,2,2.0,2.1,48,'slinger',bed('Flashforge','#2d3035','#5a606a','AD5X'));
  add('ff_guider3','flashforge','Flashforge Guider 3',3,3,2.7,2.6,80,'enc',enclosed('Flashforge','#2b2e33','Guider 3'));
  add('mb_methodx','makerbot','MakerBot Method X',3,3,2.3,2.2,65,'enc',enclosed('MakerBot','#1d1f22','Method X', {heads:2}));
  add('mb_replicator','makerbot','MakerBot Replicator+',3,3,2.6,2.2,54,'enc',enclosed('MakerBot','#1d1f22','Replicator+'));
  add('mb_sketch','makerbot','MakerBot Sketch',2,2,2.0,2.0,48,'enc',enclosed('MakerBot','#e4e6e9','Sketch'));
  // Resin: Formlabs, Phrozen, Asiga, Flashforge
  add('fl_form4','formlabs','Formlabs Form 4',2,2,1.75,1.8,53,'resin',{body:'#e9ebee', bh:14, cover:'#3a3f48', mk:'Formlabs', mkCol:'#5a6069', txt:'Form 4'});
  add('fl_form4b','formlabs','Formlabs Form 4B',2,2,1.75,1.8,53,'resin',{body:'#e9ebee', bh:14, cover:'#3a3f48', mk:'Formlabs', mkCol:'#5a6069', txt:'Form 4B'});
  add('fl_form4l','formlabs','Formlabs Form 4L',4,3,3.2,2.7,75,'resin',{body:'#e9ebee', bh:18, cover:'#3a3f48', mk:'Formlabs', mkCol:'#5a6069', txt:'Form 4L'});
  add('fl_form4bl','formlabs','Formlabs Form 4BL',4,3,3.2,2.7,75,'resin',{body:'#e9ebee', bh:18, cover:'#3a3f48', mk:'Formlabs', mkCol:'#5a6069', txt:'Form 4BL'});
  add('fl_studio1','formlabs','Formlabs Studio 1',2,2,1.6,1.7,50,'resin',{body:'#e9ebee', bh:14, cover:'#3a3f48', mk:'Formlabs', mkCol:'#5a6069', txt:'Studio 1'});
  add('fl_studio_wc','formlabs','Formlabs Form Studio Wash+Cure',1,1,1.2,1.2,32,'resin',{body:'#e9ebee', bh:12, cover:'#3a3f48', mk:'Formlabs', mkCol:'#5a6069', txt:'Wash+Cure'});
  add('ph_mini8k','phrozen','Phrozen Sonic Mini 8K',2,2,1.2,1.2,40,'resin',{body:'#2d3035', bh:12, cover:'#ff9f3a', mk:'Phrozen', txt:'Sonic Mini 8K'});
  add('ph_mighty4k','phrozen','Phrozen Sonic Mighty 4K',2,2,1.5,1.4,46,'resin',{body:'#2d3035', bh:13, cover:'#ff9f3a', mk:'Phrozen', txt:'Sonic Mighty 4K'});
  add('as_ultra50','asiga','Asiga Ultra 50',2,2,1.6,1.8,56,'resin',{body:'#2d3035', bh:16, cover:'#ff9f3a', mk:'Asiga', mkCol:'#e8892f', txt:'Ultra 50'});
  add('ff_foto133','flashforge','Flashforge LCD Foto 13.3',2,2,1.9,1.9,56,'resin',{body:'#e4e6e9', bh:15, cover:'#ff9f3a', mk:'Flashforge', mkCol:'#4e555c', txt:'Foto 13.3'});
})();
const FARM_AMS_MODELS = {
  ams:     {name:'AMS', w:2, d:2, h:30, slots:4, style:'cover', body:'#3d4046'},
  ams2pro: {name:'AMS 2 Pro', w:2, d:2, h:30, slots:4, style:'cover', body:'#2a2c30'},
  amslite: {name:'AMS lite', w:2, d:2, h:36, slots:4, style:'lite', body:'#8a9099'},
  amsht:   {name:'AMS HT', w:1, d:2, h:30, slots:1, style:'cover', body:'#2a2c30'}
};
let FARM = {mode:'build', zoom:1, layout:{objects:[]}, edit:false, sel:null, status:{}, printers:[], sig:{}, timer:null, saveT:null, drag:null, grid:true, loaded:false, multi:[], marq:null};
function fP(x,y,z){ return [x*FARM_TW - y*FARM_KX, y*FARM_KY - z*FARM_ZS]; }
function fPts(a){ return a.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' '); }
function fShade(hex, f){
  hex = hex.replace('#','');
  const c = [0,2,4].map(i => parseInt(hex.substr(i,2),16));
  return '#' + c.map(v => Math.max(0, Math.min(255, Math.round(f >= 1 ? v + (255-v)*(f-1) : v*f))).toString(16).padStart(2,'0')).join('');
}
function fPoly(pts, fill, extra){ return '<polygon points="' + fPts(pts) + '" fill="' + fill + '" ' + (extra || '') + '/>'; }
function fRound(wpx, hpx){ return Math.max(0.7, Math.min(FARM_RAD, Math.min(wpx, hpx)*0.3)); }
function fRoundPoly(pts, fill, e, rr){
  // abgerundete Kanten: Flaeche mit gleichfarbigem, rund verbundenem Rand
  const sk = ((e && e.indexOf('stroke') >= 0) || String(fill).indexOf('rgba') === 0) ? '' : ' stroke="' + fill + '" stroke-width="' + (rr*1.1).toFixed(1) + '" stroke-linejoin="round"';
  return fPoly(pts, fill, (e || '') + sk);
}
function fBox(x,y,z,w,d,h,col,extra){
  const top = fShade(col,1.22), l = fShade(col,0.82), r = fShade(col,0.58), e = extra || '';
  const a = fP(x,y+d,z+h), b = fP(x+w,y+d,z), rr = fRound(Math.abs(b[0]-a[0]), Math.abs(b[1]-a[1]));
  return fRoundPoly([fP(x,y,z+h),fP(x+w,y,z+h),fP(x+w,y+d,z+h),fP(x,y+d,z+h)], top, e, rr)
       + fRoundPoly([fP(x+w,y,z),fP(x+w,y+d,z),fP(x+w,y+d,z+h),fP(x+w,y,z+h)], r, e, rr)
       + fFrontRect(a, b, rr*1.35, l, e);
}
// Frontflaeche mit duenner Kontur und weichem Glanz (Stil: Zeichnung statt flacher Block)
function fFrontRect(a, b, rx, fill, e){
  const ww = Math.max(0.1, b[0]-a[0]), hh = Math.max(0.1, b[1]-a[1]);
  const st = (e && e.indexOf('stroke') >= 0) ? '' : ' stroke="rgba(8,10,14,.55)" stroke-width=".7"';
  let r = '<rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + hh.toFixed(1) + '" rx="' + rx.toFixed(1) + '" fill="' + fill + '" ' + (e || '') + st + '/>';
  if(ww > 14 && hh > 6 && String(fill).indexOf('rgba') !== 0) r += '<rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + hh.toFixed(1) + '" rx="' + rx.toFixed(1) + '" fill="url(#pfSheen)" pointer-events="none"/>';
  return r;
}
// Flaeche auf der vorderen linken (L: y=y+d) bzw. rechten (R: x=x+w) Seite; u 0..1, v in cm ueber z
function fFq(face,x,y,z,w,d,u0,u1,v0,v1,fill,extra){
  const pt = (u,v) => face === 'L' ? fP(x+u*w, y+d, z+v) : fP(x+w, y+u*d, z+v);
  if(face === 'L'){
    const a = pt(u0,v1), b = pt(u1,v0), ww = Math.abs(b[0]-a[0]), hh = Math.abs(b[1]-a[1]);
    const rxx = (extra && extra.indexOf('data-sharp') >= 0) ? 0.8 : fRound(ww, hh)*1.5;
    if(String(fill).indexOf('rgba') === 0) return '<rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + Math.max(0.1, ww).toFixed(1) + '" height="' + Math.max(0.1, hh).toFixed(1) + '" rx="' + rxx.toFixed(1) + '" fill="' + fill + '" ' + (extra || '') + '/>';
    return fFrontRect(a, b, rxx, fill, extra || '');
  }
  return fRoundPoly([pt(u0,v0),pt(u1,v0),pt(u1,v1),pt(u0,v1)], fill, extra, 2.2);
}
// Innenwand: 'Y' = Wand bei y (zeigt nach vorn), 'X' = Wand bei x
function fWall(kind,x,y,z,w,d,v0,v1,fill){
  const pt = kind === 'Y' ? (u,v) => fP(x+u*w, y, z+v) : (u,v) => fP(x, y+u*d, z+v);
  return fPoly([pt(0,v0),pt(1,v0),pt(1,v1),pt(0,v1)], fill);
}
function fAnim(period){ const p = period; return 'animation-duration:' + p + 's;animation-delay:-' + ((performance.now()/1000) % p).toFixed(2) + 's;'; }
function fVec(kind, cells){ // Screen-Vektor fuer Verschiebung entlang x oder y
  return kind === 'x' ? [cells*FARM_TW, 0] : [-cells*FARM_KX, cells*FARM_KY];
}
function fHex(h, dflt){ if(!h) return dflt; h = String(h).replace('#',''); return /^[0-9a-fA-F]{6}/.test(h) ? '#' + h.slice(0,6) : dflt; }

// ---------- Zustand eines realen Druckers ----------
function farmState(st){
  if(!st || !st.connected) return 'offline';
  const g = String(st.gcode_state || '').toUpperCase();
  if(['FAILED','ERROR','FAULT'].includes(g) || (st.error && g !== 'IDLE')) return 'error';
  const sc = stateClass(g);
  if(sc === 'running') return 'printing';
  if(sc === 'paused') return 'paused';
  return 'idle';
}
function farmStateText(s){ return t('farm_state_' + s); }
function farmProg(st){ const v = Number(st && st.progress); return (isFinite(v) ? Math.max(0, Math.min(100, v)) : 0) / 100; }
function farmAmsSlots(o){
  const st = FARM.status[o.printer_id]; if(!st || !Array.isArray(st.ams)) return null;
  const n = (FARM_AMS_MODELS[o.model] || FARM_AMS_MODELS.ams).slots, u = String(o.ams_unit || 0);
  const mine = st.ams.filter(s => String(s.slot || '').split('-')[0] === u);
  const out = [];
  for(let k = 0; k < n; k++){
    const s = mine.find(m => String(m.slot).split('-')[1] === String(k)) || mine[k] || null;
    out.push(s);
  }
  return out;
}

// ---------- Layout / Stuetzen ----------
function farmDims(o){
  if(o.type === 'room') return farmRoomDims(o);
  if(o.type === 'printer'){ const m = FARM_MODELS[o.model] || FARM_MODELS.bambu_x1c; return {w:m.w, d:m.d, h:m.h}; }
  if(o.type === 'ams'){ const m = FARM_AMS_MODELS[o.model] || FARM_AMS_MODELS.ams; return {w:m.w, d:m.d, h:m.h}; }
  if(o.type === 'shelf') return {w:o.w, d:o.d, h:farmShelfTop(o)};
  if(o.type === 'text') return {w:Math.max(1, Math.ceil(String(o.text || '').length*farmTextPx(o)*0.6/FARM_TW)), d:1, h:0};
  if(o.type === 'wall'){ const L = o.len || 6, th = 0.3, hh = o.h || 290; return o.orient === 'y' ? {w:th, d:L, h:hh} : {w:L, d:th, h:hh}; }
  return {w:o.w, d:o.d, h:75};
}
function farmBoardZ(sh, k){ const b = sh && Array.isArray(sh.bz) ? sh.bz[k] : null; return (typeof b === 'number' && isFinite(b)) ? b : 10 + 85*k; }
function farmEnsureBz(sh){ const L = 5; if(!Array.isArray(sh.bz)) sh.bz = []; for(let k = 0; k < L; k++) if(typeof sh.bz[k] !== 'number') sh.bz[k] = 10 + 85*k; return sh.bz; }
function farmShelfTop(sh){ let m = 0; for(let k = 0; k < (sh.levels || 3); k++) m = Math.max(m, farmBoardZ(sh, k)); return m + FARM_BT; }
function farmSetBoard(k, v){
  const o = FARM.sel && farmObj(FARM.sel); if(!o || o.type !== 'shelf') return;
  farmEnsureBz(o)[k] = Math.max(0, Math.min(270, Math.round((parseInt(v, 10) || 0)/5)*5));
  farmRedraw(); farmRenderSide(); farmSave();
}
function farmSupportOf(o){
  if(o.type !== 'printer' && o.type !== 'ams') return null;
  const dm = farmDims(o), cx = o.x + dm.w/2, cy = o.y + dm.d/2;
  return FARM.layout.objects.find(f => (f.type === 'shelf' || f.type === 'bench') && cx >= f.x && cx < f.x + f.w && cy >= f.y && cy < f.y + f.d) || null;
}
function farmPrinterUnder(o){
  if(o.type !== 'ams') return null;
  const dm = farmDims(o), cx = o.x + dm.w/2, cy = o.y + dm.d/2, so = (farmSupportOf(o) || {}).id || '';
  // Nur wenn AMS und Drucker auf demselben Regalboden/derselben Platte stehen - ein anderer Boden (z. B. direkt
  // ueber dem Drucker) gilt als eigener Stellplatz, das AMS springt dann nicht mehr auf den Drucker.
  return FARM.layout.objects.find(p => p.type === 'printer' && cx >= p.x && cx < p.x + farmDims(p).w && cy >= p.y && cy < p.y + farmDims(p).d
    && ((farmSupportOf(p) || {}).id || '') === so && (p.level || 0) === (o.level || 0)) || null;
}
function farmZ(o){
  if(o.type === 'room') return o.z || 0;
  const pu = farmPrinterUnder(o); if(pu) return farmZ(pu) + farmDims(pu).h;
  const s = farmSupportOf(o); if(!s) return 0;
  if(s.type === 'bench') return 75;
  const k = Math.max(0, Math.min((s.levels || 3) - 1, o.level || 0));
  return farmBoardZ(s, k) + FARM_BT;
}
function farmObj(id){ return FARM.layout.objects.find(o => o.id === id); }
function farmClamp(o){
  const dm = farmDims(o);
  if(o.type === 'room'){ o.y = 0; o.x = Math.max(0, Math.min(FARM_MAXW - dm.w, Math.round((o.x || 0)*2)/2)); o.z = Math.max(0, Math.min(FARM_WALLH - dm.h, Math.round((o.z || 0)/5)*5)); return; }
  o.x = Math.max(0, Math.min(FARM_MAXW - dm.w, Math.round(o.x)));
  o.y = Math.max(0, Math.min(FARM_MAXD - dm.d, Math.round(o.y)));
}
// Raumgroesse = Umriss aller Objekte + 2 Zellen Rand (gerade Schritte); beim Ziehen waechst der Raum nur, geschrumpft wird beim Loslassen
function farmAutoSize(){
  let mx = 0, my = 0;
  FARM.layout.objects.forEach(o => { const dm = farmDims(o); mx = Math.max(mx, o.x + dm.w); if(o.type !== 'room') my = Math.max(my, o.y + dm.d); });
  let W = Math.max(12, Math.ceil(mx + 2)), D = Math.max(7, Math.ceil(my + 2));
  W += W % 2; D += D % 2;
  W = Math.min(W, FARM_MAXW); D = Math.min(D, FARM_MAXD);
  if(FARM.drag){ W = Math.max(W, FARM_W); D = Math.max(D, FARM_D); }
  FARM_W = W; FARM_D = D;
}
// Raumhoehe (nur Darstellung): hoechstes Objekt + 35 cm, mindestens 215 cm, hoechstens 290 cm
function farmRoomH(){
  let m = 0;
  FARM.layout.objects.forEach(o => { if(o.type === 'wall') return; const dm = farmDims(o); m = Math.max(m, (o.type === 'room' ? (o.z || 0) : farmZ(o)) + dm.h); });
  return Math.max(215, Math.min(FARM_WALLH, Math.ceil((m + 35)/5)*5));
}
function farmSave(){
  clearTimeout(FARM.saveT);
  FARM.saveT = setTimeout(() => {
    fetch('/api/farm/layout', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(FARM.layout)}).catch(() => {});
  }, 400);
}

// ---------- Moebel ----------
function farmBenchSvg(o){
  const z0 = 0, w = o.w, d = o.d, lt = 0.18;
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-furn">';
  [[0,0],[w-lt,0],[0,d-lt],[w-lt,d-lt]].forEach(c => { s += fBox(o.x+c[0], o.y+c[1], 0, lt, lt, 69, '#6a727c'); });
  s += fBox(o.x+0.05, o.y+0.05, 36, w-0.1, d-0.1, 2, '#6d757e');
  s += fBox(o.x, o.y, 69, w, d, 6, '#b9792f') + fRect(o.x, o.y + d, 69, w, 0.004, 0.996, 5.1, 5.8, 'rgba(255,255,255,.35)', 0.5);
  return s + farmHit(o, w, d, 75) + '</g>';
}
// Trennwand (halbtransparent); orient 'x' = quer, 'y' = in die Tiefe; optional Tuer (4 Zellen ~ 80 cm Luecke, Sturz darueber)
// Textfeld (Beschriftung in der Werkstatt), steht aufrecht auf dem Boden
function farmTextPx(o){ return 9 + (o.size || 2)*4; }
function farmTextSvg(o){
  const fs = farmTextPx(o), dm = farmDims(o), a = fP(o.x, o.y + 0.9, 0), wpx = dm.w*FARM_TW;
  return '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-furn"><text x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" font-size="' + fs + '" fill="' + (o.color || '#e6edf3') + '" font-weight="' + (o.bold ? 700 : 500)
    + '" stroke="#0b0f14" stroke-width="3" paint-order="stroke" stroke-linejoin="round" font-family="inherit" style="pointer-events:none">' + matEsc(o.text || '') + '</text>'
    + '<polygon class="pf-hit" points="' + [a[0], a[1] - fs, a[0] + wpx, a[1] - fs, a[0] + wpx, a[1] + 5, a[0], a[1] + 5].map(v => v.toFixed(1)).join(' ') + '"/></g>';
}
function farmWallSvg(o){
  const L = o.len || 6, th = 0.3, hh = Math.min(o.h || 290, farmRoomH()), col = '#8793a3', X = o.orient !== 'y';
  const box = (a, b, z0, h) => X ? fBox(o.x + a, o.y, z0, b - a, th, h, col) : fBox(o.x, o.y + a, z0, th, b - a, h, col);
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-furn"><g opacity=".5">';
  if(o.door && L >= 6 && hh > 205){
    const g0 = Math.floor((L - 4)/2), g1 = g0 + 4;
    s += box(0, g0, 0, hh) + box(g1, L, 0, hh) + box(g0, g1, 200, hh - 200);
  } else s += box(0, L, 0, hh);
  s += '</g>';
  const dm = farmDims(o);
  return s + farmHit(o, dm.w, dm.d, hh) + '</g>';
}
function farmShelfParts(o){
  const w = o.w, d = o.d, L = o.levels || 3, pt = 0.18, top = farmDims(o).h;
  const a = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-furn">' + farmHit(o, w, d, top) + fBox(o.x, o.y, 0, pt, pt, top, '#4a515b');
  let b = fBox(o.x + w - pt, o.y, 0, pt, pt, top, '#4a515b') + fBox(o.x, o.y + d - pt, 0, pt, pt, top, '#79818b')
          + fBox(o.x + w - pt, o.y + d - pt, 0, pt, pt, top, '#79818b');
  // Schrauben an den vorderen Pfosten (je Boden eine, dazu Lochreihe unten)
  const fy = o.y + d;
  for(let k = 0; k < L; k++) [o.x + pt/2, o.x + w - pt/2].forEach(xx => { b += fCircF(xx, fy, 0, 1, 0, farmBoardZ(o,k) - 4, 1.0, '#6a727b', 'stroke="#2b3036" stroke-width=".5"'); });
  [o.x + pt/2, o.x + w - pt/2].forEach(xx => { [3, 8].forEach(zz => { b += fCircF(xx, fy, 0, 1, 0, zz, 0.9, '#1f2327'); }); });
  const boards = [];
  for(let k = 0; k < L; k++){
    const bz = farmBoardZ(o,k);
    boards.push('<g class="pf-board" data-board="' + k + '">' + fBox(o.x, o.y, bz, w, d, FARM_BT, '#b9792f')
      + fRect(o.x, fy, bz, w, 0.004, 0.996, FARM_BT - 0.9, FARM_BT - 0.2, 'rgba(255,255,255,.35)', 0.5)
      + fRect(o.x, fy, bz, w, 0.004, 0.996, 0.0, 0.7, 'rgba(0,0,0,.25)', 0.5) + '</g>');
  }
  return {head:a, boards:boards, front:b + '</g>'};
}
function farmHit(o, w, d, h){
  const x = o.x, y = o.y, z = farmZ(o);
  return '<polygon class="pf-hit" points="' + fPts([fP(x,y,z+h),fP(x+w,y,z+h),fP(x+w,y,z),fP(x+w,y+d,z),fP(x,y+d,z),fP(x,y+d,z+h)]) + '"/>';
}

// ---------- Spulen (AMS) ----------
function farmSpoolR(xk, y, z, ucm, vcm, r, color, remain, empty){
  const o = fP(xk, y, z);
  let s = '<g transform="matrix(-1.1,0.55,0,-1.1,' + o[0].toFixed(1) + ',' + o[1].toFixed(1) + ')">';
  if(empty){
    return s + '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + r + '" fill="none" stroke="#6b727c" stroke-width="0.8" stroke-dasharray="2 2"/></g>';
  }
  const hub = 3.4, rf = hub + (r - 1.5 - hub) * Math.max(0.12, Math.min(1, remain == null || remain < 0 ? 1 : remain/100));
  s += '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + r + '" fill="#e8eaee" fill-opacity=".92" stroke="#8a919b" stroke-width=".6"/>';
  s += '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + rf.toFixed(1) + '" fill="' + color + '"/>';
  s += '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + (rf*0.62).toFixed(1) + '" fill="' + fShade(color, 0.8) + '" fill-opacity=".55"/>';
  s += '<circle cx="' + ucm + '" cy="' + vcm + '" r="' + hub + '" fill="#2a2d33"/></g>';
  return s;
}
// ---------- Drucker (frontale Ansicht, viele Details nach Herstellerfotos) ----------
// Frontebene = Ebene y konstant: dort bleiben Rechtecke/Kreise/Text unverzerrt.
function fRect(x, y, z, w, u0, u1, v0, v1, fill, rx, ex){
  const a = fP(x + u0*w, y, z + v1), b = fP(x + u1*w, y, z + v0);
  return '<rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + Math.max(0.1, b[0] - a[0]).toFixed(1) + '" height="' + Math.max(0.1, b[1] - a[1]).toFixed(1) + '" rx="' + (rx || 0) + '" fill="' + fill + '" ' + (ex || '') + '/>';
}
function fCircF(x, y, z, w, u, v, r, fill, ex){
  const c = fP(x + u*w, y, z + v);
  return '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + (r*FARM_ZS).toFixed(1) + '" fill="' + fill + '" ' + (ex || '') + '/>';
}
function fTxt(x, y, z, w, u, v, txt, size, fill, anchor, ex){
  const c = fP(x + u*w, y, z + v);
  return '<text class="pf-txt" x="' + c[0].toFixed(1) + '" y="' + c[1].toFixed(1) + '" font-size="' + (size*FARM_ZS).toFixed(1) + '" fill="' + fill + '" text-anchor="' + (anchor || 'middle') + '" ' + (ex || '') + '>' + txt + '</text>';
}
function farmTube(x1, y1, z1, x2, y2, z2, lift, col, sw){
  const a = fP(x1, y1, z1), b = fP(x2, y2, z2), cx = (a[0] + b[0])/2, cy = Math.min(a[1], b[1]) - lift;
  return '<path d="M' + a[0].toFixed(1) + ',' + a[1].toFixed(1) + ' Q' + cx.toFixed(1) + ',' + cy.toFixed(1) + ' ' + b[0].toFixed(1) + ',' + b[1].toFixed(1) + '" fill="none" stroke="' + (col || '#f1f3f5') + '" stroke-width="' + (sw || 1.7) + '" stroke-linecap="round"/>';
}
// geneigtes Display (vorn oben): UI mit Punktereihe, Wahlrad und Tasten
function farmScreenUI(x0, x1, yf, z, on){
  const bl = fP(x0, yf, z), br = fP(x1, yf, z), tl = fP(x0, yf - 0.55, z + 5), tr = fP(x1, yf - 0.55, z + 5);
  const Q = (u, v) => [bl[0] + u*(br[0] - bl[0]) + v*(tl[0] - bl[0]), bl[1] + u*(br[1] - bl[1]) + v*(tl[1] - bl[1])];
  const hpx = Math.abs(bl[1] - tl[1]), wpx = Math.abs(br[0] - bl[0]);
  let s = fPoly([bl, br, tr, tl], '#1b1d21', 'stroke="#3a3e45" stroke-width=".8"');
  const inner = [Q(0.04,0.1), Q(0.96,0.1), Q(0.96,0.9), Q(0.04,0.9)];
  s += fPoly(inner, on ? '#0d1115' : '#090b0d');
  if(!on) return s;
  for(let k = 0; k < 4; k++){ const c = Q(0.09, 0.22 + k*0.17); s += '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + Math.max(0.7, hpx*0.055).toFixed(1) + '" fill="' + (k === 0 ? '#3fb950' : '#5b6670') + '"/>'; }
  const dc = Q(0.44, 0.5), dr = Math.max(2, Math.min(hpx*0.32, wpx*0.16));
  s += '<circle cx="' + dc[0].toFixed(1) + '" cy="' + dc[1].toFixed(1) + '" r="' + dr.toFixed(1) + '" fill="#16221a" stroke="#3fb950" stroke-width=".6"/><circle cx="' + dc[0].toFixed(1) + '" cy="' + dc[1].toFixed(1) + '" r="' + (dr*0.35).toFixed(1) + '" fill="#3fb950"/>';
  for(let k = 0; k < 3; k++) s += fPoly([Q(0.70, 0.2 + k*0.22), Q(0.92, 0.2 + k*0.22), Q(0.92, 0.33 + k*0.22), Q(0.70, 0.33 + k*0.22)], '#46505a');
  return s;
}
// Kern: Druckbett, Teil, Portal, Druckkopf
function farmCore(c){
  const x = c.x, y = c.y, w = c.w, d = c.d, objCol = '#ff9142';
  let s = '';
  const part = (bedTop, objH) => {
    let r = '';
    if(objH > 0){ const o1 = objH*0.55, o2 = objH - o1;
      r += fBox(x + w*0.33, y + d*0.33, bedTop, w*0.34, d*0.34, o1, objCol);
      if(o2 > 0.3) r += fBox(x + w*0.4, y + d*0.4, bedTop + o1, w*0.2, d*0.2, o2, fShade(objCol, 1.12)); }
    return r;
  };
  const headFront = (hx, hy, hz, hw, fan) => fBox(hx, hy, hz, hw, 0.44, 5.0, c.headCol || '#bfc3c9')
      + (fan ? fCircF(hx, hy + 0.44, hz, 1, 0.5, 2.9, 1.7, '#14161a', 'stroke="#5b6168" stroke-width=".7"') : '')
      + fBox(hx + hw*0.3, hy + 0.1, hz - 1.7, hw*0.4, 0.2, 1.7, objCol);
  if(c.kind === 'corexy'){
    const objMax = Math.max(1, c.nzZ - c.bedLow - 2), objH = c.active ? Math.max(0.6, c.prog * objMax) : 0;
    const bedTop = c.active ? c.nzZ - 0.6 - objH : c.bedLow + 1.6;
    s += fBox(x + w*0.46, y + d*0.46, c.bedBase, 0.4, 0.4, bedTop - 1.6 - c.bedBase, '#5a6068');
    s += fBox(x + w*0.1, y + d*0.1, bedTop - 1.6, w*0.8, d*0.8, 1.6, '#5d646d');
    s += fBox(x + w*0.12, y + d*0.12, bedTop - 0.5, w*0.76, d*0.76, 0.5, c.bedPlate || '#aeb4bd');
    if(c.strip) s += fBox(x + w*0.14, y + d*0.9, bedTop - 1.2, w*0.72, 0.08, 0.7, c.strip);
    s += fRect(x, y + d*0.9 + 0.08, bedTop - 1.6, w, 0.16, 0.84, 0.15, 1.35, 'rgba(255,255,255,.28)', 0);
    s += part(bedTop, objH);
    s += fBox(x + 0.05, y + 0.05, c.nzZ + 0.4, 0.14, d - 0.1, 1.2, '#7d848e') + fBox(x + w - 0.19, y + 0.05, c.nzZ + 0.4, 0.14, d - 0.1, 1.2, '#7d848e');
    const hx = fVec('x', w*0.52), hy = fVec('y', d*0.46);
    s += '<g class="pf-heady" style="--tx:' + hy[0] + 'px;--ty:' + hy[1] + 'px;' + fAnim(2.6) + '">'
       + fBox(x + 0.1, y + d*0.2, c.nzZ + 0.5, w - 0.2, 0.16, 1.6, '#9aa1ab')
       + '<g class="pf-headx" style="--tx:' + hx[0] + 'px;--ty:' + hx[1] + 'px;' + fAnim(1.8) + '">'
       + headFront(x + w*0.2, y + d*0.17, c.nzZ - 3.6, 0.55, !c.noFan)
       + (c.heads > 1 ? fBox(x + w*0.2 + 0.3, y + d*0.17 + 0.18, c.nzZ - 5.2, 0.16, 0.16, 1.8, '#ffd23f') : '')
       + '</g></g>';
  } else { // slinger: Bett faehrt in y, Portal steigt mit dem Teil
    const objMax = Math.max(1, c.maxZ - c.bedTop - 6), objH = c.active ? Math.max(0.6, c.prog * objMax) : 0;
    const nz = c.bedTop + objH + 1.2, bv = fVec('y', d*0.24), hx = fVec('x', w*0.5), ry = y + d*0.3;
    s += '<g class="pf-bedy" style="--tx:' + bv[0] + 'px;--ty:' + bv[1] + 'px;' + fAnim(3.4) + '">'
       + fBox(x + w*0.1, y + d*0.1, c.bedTop - 1.6, w*0.8, d*0.8, 1.6, '#6b7179')
       + fBox(x + w*0.12, y + d*0.12, c.bedTop - 0.5, w*0.76, d*0.76, 0.5, c.bedPlate || '#202226')
       + fRect(x, y + d*0.9 + 0.1, c.bedTop - 0.5, w, 0.2, 0.8, 0.0, 0.5, 'rgba(255,255,255,.25)', 0)
       + part(c.bedTop, objH) + '</g>';
    c.cols.forEach(cx => { s += fBox(cx, ry, c.z + c.bh, 0.3, 0.34, c.maxZ - c.z - c.bh, c.colCol); s += fBox(cx - 0.03, ry - 0.03, c.maxZ - 2.0, 0.36, 0.4, 2.0, '#6b7077'); });
    if(c.topBeam) s += fBox(c.cols[0], ry, c.maxZ - 2.6, c.cols[c.cols.length - 1] + 0.3 - c.cols[0], 0.34, 2.6, c.colCol);
    s += fBox(x + 0.05, ry, nz + 0.4, w - 0.1, 0.36, 2.6, c.railCol || '#8d939b');
    let dots = ''; for(let k = 0; k < 9; k++) dots += fCircF(x + 0.1, ry + 0.36, nz + 0.4, w - 0.2, 0.08 + k*0.105, 1.3, 0.28, '#4d535b');
    s += dots;
    s += fBox(x + 0.0, ry - 0.1, nz - 3.2, 0.22, 0.4, 3.4, '#2f3238') + fBox(x + 0.02, ry + 0.3, nz - 2.4, 0.18, 0.08, 1.0, '#c0392b');
    s += '<g class="pf-headx" style="--tx:' + hx[0] + 'px;--ty:' + hx[1] + 'px;' + fAnim(1.8) + '">'
       + fBox(x + w*0.2, ry - 0.06, nz - 3.4, 0.56, 0.5, 5.4, '#d9dce0')
       + fCircF(x + w*0.2, ry + 0.44, nz - 3.4, 0.56, 0.5, 3.4, 1.5, '#17191c', 'stroke="#e3b341" stroke-width="1"')
       + fBox(x + w*0.2 + 0.08, ry + 0.04, nz - 5.0, 0.16, 0.16, 1.7, objCol)
       + farmTube(x + w*0.2 + 0.2, ry + 0.2, nz + 2.4, x + w*0.9, ry, nz + 5, 22, '#3b4048', 1.3)
       + farmTube(x + w*0.2 + 0.28, ry + 0.2, nz + 2.4, x + w*0.9, ry, nz + 2, 16, '#8fa3a8', 1.1) + '</g>';
  }
  return s;
}
// Fortschrittsbalken auf der Vorderkante des Regalbodens: Fuellstand = Druckfortschritt, Text = Restzeit bzw. Zustand
function farmBarTime(st){
  const m = Number(st && st.remaining_min);
  return (isFinite(m) && m >= 0) ? Math.floor(m/60) + ':' + String(Math.round(m % 60)).padStart(2, '0') : '';
}
function farmBar(o, m, st, state, prog){
  const sp = farmSupportOf(o); if(!sp) return '';
  const zb = sp.type === 'bench' ? 69 : farmBoardZ(sp, Math.max(0, Math.min((sp.levels || 3) - 1, o.level || 0))), hb = sp.type === 'bench' ? 6 : FARM_BT;
  const fy = sp.y + sp.d, u0 = (o.x - sp.x)/1 , w = m.w, pad = w*0.08;
  const col = {printing:'#ff9142', paused:'#e3b341', error:'#f85149', idle:'#3fb950', offline:'#6e7681'}[state] || '#6e7681';
  const frac = state === 'printing' || state === 'paused' ? Math.max(0.08, prog) : 1;
  const txt = state === 'printing' ? (farmBarTime(st) || Math.round(prog*100) + ' %') : (state === 'paused' ? 'II ' + farmBarTime(st) : t('farm_bar_' + state));
  const a = fP(o.x + pad, fy, zb + hb - 0.8), b = fP(o.x + w - pad, fy, zb + 0.8), ww = b[0] - a[0], hh = b[1] - a[1];
  if(ww < 8 || hh < 3) return '';
  const rx = hh/2;
  let r = '<g class="pf-bar" pointer-events="none"><rect x="' + a[0].toFixed(1) + '" y="' + a[1].toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + hh.toFixed(1) + '" rx="' + rx.toFixed(1) + '" fill="#11151a" stroke="rgba(0,0,0,.6)" stroke-width=".5"/>';
  r += '<rect x="' + (a[0] + 0.4).toFixed(1) + '" y="' + (a[1] + 0.4).toFixed(1) + '" width="' + Math.max(hh - 0.8, (ww - 0.8)*frac).toFixed(1) + '" height="' + (hh - 0.8).toFixed(1) + '" rx="' + (rx - 0.4).toFixed(1) + '" fill="' + col + '" opacity="' + (state === 'offline' ? '.55' : '1') + '"/>';
  r += '<text x="' + (a[0] + ww/2).toFixed(1) + '" y="' + (a[1] + hh*0.5 + hh*0.24).toFixed(1) + '" text-anchor="middle" font-size="' + (hh*0.62).toFixed(1) + '" font-weight="700" fill="#fff" stroke="rgba(0,0,0,.55)" stroke-width=".35" paint-order="stroke">' + matEsc(txt) + '</text></g>';
  return r;
}
function farmPrinterSvg(o){
  const m = FARM_MODELS[o.model] || FARM_MODELS.bambu_x1c, st = FARM.status[o.printer_id];
  const state = o.printer_id ? farmState(st) : 'offline';
  const active = state === 'printing' || state === 'paused', prog = active ? farmProg(st) : 0;
  const z = farmZ(o), fw = m.fw || m.w, fd = m.fd || m.d, h = m.h;
  const x = o.x + (m.w - fw)/2, y = o.y + (m.d - fd)/2, w = fw, d = fd, fy = y + d;
  const online = state !== 'offline';
  const bh = m.bh || 4, th = m.th || 7, bodyR = fShade(m.sideCol || m.body, m.sideCol ? 0.78 : 0.62);
  const F = (u0, u1, v0, v1, fill, ex) => fFq('L', x, y, z, w, d, u0, u1, v0, v1, fill, ex || '');
  const midV = (bh + h - th)/2;
  const lightPoly = zz => '<g class="pf-light">' + fPoly([fP(x+0.1,y+0.1,z+zz),fP(x+w-0.1,y+0.1,z+zz),fP(x+w-0.1,y+d-0.1,z+zz),fP(x+0.1,y+d-0.1,z+zz)], 'rgba(255,250,235,.5)') + '</g>';
  const topPoly = (col, extra) => fRoundPoly([fP(x,y,z+h),fP(x+w,y,z+h),fP(x+w,y+d,z+h),fP(x,y+d,z+h)], col, extra || '', 3.2);
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" data-state="' + state + '" class="pf-g">';
  { const sc = fP(x + w/2, y + d*0.72, z); s += '<ellipse cx="' + sc[0].toFixed(1) + '" cy="' + (sc[1] + 0.5).toFixed(1) + '" rx="' + (w*FARM_TW*0.62).toFixed(1) + '" ry="' + (Math.max(3, d*FARM_KY*0.55)).toFixed(1) + '" fill="url(#pfShadow)" pointer-events="none"/>'; }
  if(m.style === 'enc'){
    const inner = h - th - bh;
    s += fBox(x, y, z, w, d, bh, m.body);
    s += fWall('Y', x, y, z, w, d, bh, h - th, '#15171a') + fWall('X', x, y, z, w, d, bh, h - th, '#101215');
    s += fBox(x + 0.2, y + 0.25, z + bh, 0.07, 0.07, inner, '#838992') + fBox(x + 0.42, y + 0.25, z + bh, 0.07, 0.07, inner, '#838992');
    s += fBox(x + w*0.6, y + 0.14, z + bh + inner*0.3, w*0.26, 0.52, inner*0.55, '#0e1012');
    s += farmCore({kind:'corexy', x:x, y:y, w:w, d:d, z:z, nzZ:z + h - th - 9, bedLow:z + bh + 3, bedBase:z + bh, prog:prog, active:active, heads:m.heads || 1, strip:m.strip});
    s += lightPoly(h - th - 0.4);
    s += fFq('R', x, y, z, w, d, 0, 1, bh, h - th, bodyR);
    if(m.side === 'glass') s += fFq('R', x, y, z, w, d, 0.08, 0.92, bh + 5, h - th - 4, 'rgba(22,26,32,.72)', 'stroke="#545b65" stroke-width=".8"');
    else if(m.logo !== false){
      s += fFq('R', x, y, z, w, d, 0.40, 0.62, midV - 7, midV + 9, m.logoCol || '#17191c');
      s += fFq('R', x, y, z, w, d, 0.40, 0.62, midV + 1.5, midV + 2.5, bodyR);
    }
    // Frontscheibe + Rahmen
    s += F(0.035, 0.965, bh, h - th, 'rgba(14,18,23,' + (m.glassA || 0.7) + ')', 'stroke="' + (m.frameLine || '#6b727c') + '" stroke-width="1" data-sharp="1"');
    s += F(0.07, 0.19, bh + 2, h - th - 2, 'rgba(255,255,255,.05)', 'data-sharp="1"') + F(0.2, 0.25, bh + 2, h - th - 2, 'rgba(255,255,255,.04)', 'data-sharp="1"');
    if(m.pillar) s += F(0, 0.04, bh, h, m.pillar);
    [[0.075, h - th - 2.4], [0.12, h - th - 2.4], [0.075, bh + 2.4], [0.12, bh + 2.4]].forEach(c => { s += fCircF(x, fy, z, w, c[0], c[1], 0.75, '#1b1d21', 'stroke="#4a4f57" stroke-width=".5"'); });
    // Griff
    s += fRect(x, fy, z, w, 0.915, 0.965, midV - 4.2, midV + 4.2, '#d9dde2', 2.2, 'stroke="#8f959d" stroke-width=".5"');
    s += fTxt(x, fy, z, w, 0.94, midV - 0.6, m.mk || 'Bambu Lab', 1.3, '#6c727a', 'middle', 'transform="rotate(-90 ' + fP(x + 0.94*w, fy, z + midV)[0].toFixed(1) + ' ' + fP(x + 0.94*w, fy, z + midV)[1].toFixed(1) + ')"');
    // Kopfband
    s += F(0, 1, h - th, h, fShade(m.lid, 0.84)) + fFq('R', x, y, z, w, d, 0, 1, h - th, h, fShade(m.sideCol || m.lid, 0.7));
    s += F(0.0, 1, h - th, h - th + 0.5, 'rgba(0,0,0,.28)');
    if(m.txt) s += fTxt(x, fy, z, w, m.txtU || 0.8, h - th*0.5 - 0.9, m.txt, th*0.42, m.txtCol || '#3d4147', 'middle', 'font-weight="600"');
    if(m.top === 'glass'){
      s += topPoly(fShade(m.lid, 1.15));
      s += fPoly([fP(x+w*0.05,y+d*0.06,z+h),fP(x+w*0.95,y+d*0.06,z+h),fP(x+w*0.95,y+d*0.94,z+h),fP(x+w*0.05,y+d*0.94,z+h)], 'rgba(20,24,29,.66)');
    } else s += topPoly(fShade(m.lid, 1.12)) + fPoly([fP(x+w*0.2,y+d*0.2,z+h),fP(x+w*0.8,y+d*0.2,z+h),fP(x+w*0.8,y+d*0.25,z+h),fP(x+w*0.2,y+d*0.25,z+h)], fShade(m.lid, 0.8));
    // Display
    if(m.screen === 'raised') s += farmScreenUI(x + w*0.03, x + w*0.41, fy - 0.05, z + h, online);
    else if(m.screen === 'flat'){
      const px = x + w*0.04, pw = w*0.36;
      s += fBox(px, fy - 0.42, z + h, pw, 0.4, 1.8, '#26282c');
      s += fRect(px, fy - 0.02, z + h, pw, 0.06, 0.58, 0.3, 1.5, online ? '#a9c2a2' : '#242a24', 0.6, 'stroke="#0d0f11" stroke-width=".5"');
      s += fCircF(px, fy - 0.02, z + h, pw, 0.8, 0.9, 0.8, '#6a6f78', 'stroke="#2a2c30" stroke-width=".4"');
    }
  } else if(m.style === 'frame'){ // P1P: offene Front/Oberseite
    s += fBox(x, y, z, w, d, bh, m.body);
    s += fWall('Y', x, y, z, w, d, bh, h - 3, '#2a2d31') + fWall('X', x, y, z, w, d, bh, h - 3, '#1d1f23');
    s += farmCore({kind:'corexy', x:x, y:y, w:w, d:d, z:z, nzZ:z + h - 12, bedLow:z + bh + 3, bedBase:z + bh, prog:prog, active:active, heads:1});
    s += fFq('R', x, y, z, w, d, 0, 1, bh, h - 3, bodyR);
    [[0,d-0.16],[w-0.16,d-0.16]].forEach(c => { s += fBox(x + c[0], y + c[1], z + bh, 0.16, 0.16, h - bh - 3, '#2b2e33'); });
    s += fBox(x, y, z + h - 3, w, 0.2, 3, m.lid) + fBox(x, y + d - 0.2, z + h - 3, w, 0.2, 3, m.lid);
    s += fRect(x, fy, z, w, 0.06, 0.38, 1.2, bh - 1.2, online ? '#a9c2a2' : '#242a24', 0.6) + fCircF(x, fy, z, w, 0.5, bh/2, 1.1, '#6a6f78');
    s += fTxt(x, fy, z, w, 0.78, h - 1.6, m.txt || 'P1P', 2.2, '#9aa0a8', 'middle', 'font-weight="600"');
  } else if(m.style === 'slinger'){ // A1 / A1 mini / A2L
    const cols = m.cols === 1 ? [x + w - 0.42] : [x + 0.08, x + w - 0.4];
    s += fBox(x, y, z, w, d, bh, m.body);
    s += fBox(x + 0.05, y + 0.05, z + bh, w - 0.1, d - 0.1, 0.5, fShade(m.body, 1.08));
    s += farmCore({kind:'slinger', x:x, y:y, w:w, d:d, z:z, bh:bh, bedTop:z + bh + 3.2, maxZ:z + h, prog:prog, active:active, cols:cols, colCol:m.lid, topBeam:m.cols !== 1, railCol:'#9aa0a8'});
    // Display vorn rechts (geneigt) + Beschriftung
    s += farmScreenUI(x + w*0.6, x + w*0.9, fy - 0.04, z + bh, online);
    s += fTxt(x, fy, z, w, 0.25, bh*0.45, m.mk || 'Bambu Lab', 1.6, '#6b7077', 'middle', 'font-weight="600"');
    s += fTxt(x, fy, z, w, 0.88, h - 1.4, m.txt || (m.cols === 1 ? 'A1 mini' : 'A1'), 1.6, '#e7e9ec', 'middle', 'font-weight="600"');
  } else if(m.style === 'resin'){ // v2.34.0: Resin-/SLA-/LCD-Drucker: Gehaeuse + getoentete Haube
    const bz = m.bh || 12, cov = m.cover || '#ff9f3a', ca = active ? 0.62 : 0.48;
    s += fBox(x, y, z, w, d, bz, m.body);
    s += fRect(x, fy, z, w, 0.06, 0.4, 2.2, bz - 2.2, online ? '#0e1216' : '#1a1d21', 0.8, 'stroke="#555b63" stroke-width=".5"');
    if(online) s += fRect(x, fy, z, w, 0.1, 0.2, 3.4, 4.6, '#58a6ff', 0.3) + fRect(x, fy, z, w, 0.22, 0.34, 3.4, 4.0, '#9aa7b6', 0.3);
    s += fBox(x + 0.04, y + 0.04, z + bz, w - 0.08, d - 0.08, h - bz - 5, fShade(m.body, 0.9));
    s += fWall('Y', x, y, z, w, d, bz, h - 5, 'rgba(14,16,20,.5)') + fWall('X', x, y, z, w, d, bz, h - 5, 'rgba(10,12,16,.5)');
    s += '<g class="pf-light">' + fPoly([fP(x+0.15,y+0.15,z+bz+1),fP(x+w-0.15,y+0.15,z+bz+1),fP(x+w-0.15,y+d-0.15,z+bz+1),fP(x+0.15,y+d-0.15,z+bz+1)], 'rgba(160,110,255,.45)') + '</g>';
    s += fFq('R', x, y, z, w, d, 0, 1, bz, h - 5, 'rgba(255,255,255,.04)');
    s += F(0.03, 0.97, bz, h - 5, fShade(cov, 0.6) + '', 'fill-opacity="' + ca + '" stroke="' + fShade(cov, 1.15) + '" stroke-width="1" data-sharp="1"');
    s += F(0.08, 0.2, bz + 3, h - 8, 'rgba(255,255,255,.18)', 'data-sharp="1"');
    s += fBox(x, y, z + h - 5, w, d, 5, fShade(m.body, 1.05));
    s += fTxt(x, fy, z, w, 0.5, h - 3.4, m.mk || '', 1.9, m.mkCol || '#cfd4da', 'middle', 'font-weight="700"');
    if(m.txt) s += fTxt(x, fy, z, w, 0.5, bz*0.45, m.txt, 1.7, '#9aa0a8', 'middle', 'font-weight="600"');
    if(active) s += fRect(x, fy, z, w, 0.15, 0.85, bz + 2, bz + 2 + (h - bz - 10)*prog, 'rgba(255,255,255,.12)', 0.4);
  } else if(m.style === 'ums'){ // UltiMaker S-Serie / UM3
    const lt = !!m.light, dh = 8, glassCol = lt ? 'rgba(135,190,222,.42)' : 'rgba(60,85,105,.34)', hm = dh + (h - 4 - dh)*0.5;
    s += fBox(x, y, z, w, d, dh, m.body);
    s += fWall('Y', x, y, z, w, d, dh, h - 4, lt ? '#a9c9da' : '#14161a') + fWall('X', x, y, z, w, d, dh, h - 4, lt ? '#8db0c3' : '#0e1013');
    s += fBox(x + w*0.08, y + 0.3, z + dh, 0.12, 0.12, h - 4 - dh, '#4a525a') + fBox(x + w*0.9, y + 0.3, z + dh, 0.12, 0.12, h - 4 - dh, '#4a525a') + fBox(x + w*0.5 - 0.03, y + 0.3, z + dh, 0.06, 0.06, h - 4 - dh, '#6b747c');
    s += farmCore({kind:'corexy', x:x, y:y, w:w, d:d, z:z, nzZ:z + h - 15, bedLow:z + dh + 3, bedBase:z + dh, prog:prog, active:active, heads:2, bedPlate:lt ? '#6f8a98' : '#aeb4bd', headCol:'#f1f3f5', noFan:false});
    s += lightPoly(h - 4.4);
    s += fFq('R', x, y, z, w, d, 0, 1, dh, h - 4, bodyR);
    s += F(0.03, 0.97, dh, h - 4, glassCol, 'stroke="' + (lt ? '#c9ced3' : '#3a4048') + '" stroke-width="1"');
    s += F(0.1, 0.24, dh + 2, h - 6, 'rgba(255,255,255,.12)');
    if(m.doors === 2) s += F(0.497, 0.503, dh, h - 4, lt ? '#dfe3e6' : '#14161a');
    const hv = lt ? '#2f6372' : '#c9ced5';
    s += fRect(x, fy, z, w, 0.04, 0.066, hm - 7, hm + 7, hv, 1.2) + fRect(x, fy, z, w, 0.934, 0.96, hm - 7, hm + 7, hv, 1.2);
    // Display unten mit Text, USB-Port, Schrauben
    s += fRect(x, fy, z, w, 0.36, 0.64, 1.3, dh - 1.5, '#0c0e11', 1, 'stroke="#2a2d31" stroke-width=".6"');
    if(online){ s += fRect(x, fy, z, w, 0.40, 0.60, dh*0.48, dh*0.48 + 0.7, '#9fd4ff', 0.3) + fRect(x, fy, z, w, 0.43, 0.57, dh*0.28, dh*0.28 + 0.5, '#57606a', 0.3); }
    s += fRect(x, fy, z, w, 0.12, 0.17, 2.6, 3.8, '#2a2d31', 0.4);
    [[0.03, 2.2], [0.97, 2.2], [0.03, h - 2.2], [0.97, h - 2.2]].forEach(c => { s += fCircF(x, fy, z, w, c[0], c[1], 0.45, lt ? '#9aa1a8' : '#555b63'); });
    s += fBox(x, y, z + h - 4, w, d, 4, m.lid);
    s += fTxt(x, fy, z, w, 0.5, h - 2.7, 'Ultimaker', 2.0, lt ? '#4e555c' : '#c9ced5', 'middle', 'font-weight="700"');
    s += farmTube(x + w*0.48, y + d*0.5, z + h, x + w*0.3, y + 0.1, z + h - 2, 22, '#f4f6f8', 1.4) + farmTube(x + w*0.52, y + d*0.5, z + h, x + w*0.7, y + 0.1, z + h - 2, 20, '#f4f6f8', 1.4);
  } else { // umopen: Ultimaker 2+ (weisser Rahmen, offene Front, Display + Drehknopf unten)
    const bw = 8, wh = '#ecedef';
    s += fBox(x, y, z, w, d, bw, wh);
    s += fWall('Y', x, y, z, w, d, bw, h - 5, '#e4e6e9') + fWall('X', x, y, z, w, d, bw, h - 5, '#d3d6da');
    s += fBox(x + w*0.28, y + 0.2, z + bw, 0.1, 0.1, h - bw - 6, '#9aa0a8') + fBox(x + w*0.62, y + 0.2, z + bw, 0.1, 0.1, h - bw - 6, '#9aa0a8');
    s += fBox(x + w*0.28 - 0.05, y + 0.12, z + bw + 7, w*0.34 + 0.2, 0.3, 1.4, '#6b7078');
    s += farmCore({kind:'corexy', x:x, y:y, w:w, d:d, z:z, nzZ:z + h - 11, bedLow:z + bw + 3, bedBase:z + bw, prog:prog, active:active, heads:1, bedPlate:'#9fc0c8', headCol:'#2f3238', noFan:true});
    s += fFq('R', x, y, z, w, d, 0, 1, bw, h - 5, fShade(wh, 0.66));
    s += F(0, 0.075, bw, h, wh) + F(0.925, 1, bw, h, wh) + F(0, 1, h - 6.5, h, wh);
    s += F(0.075, 0.925, bw, bw + 0.8, '#d7dadd');
    s += fTxt(x, fy, z, w, 0.5, h - 4.4, 'Ultimaker', 2.6, '#2d3035', 'middle', 'font-weight="700" font-style="italic"') + fTxt(x, fy, z, w, 0.73, h - 2.6, '2', 1.5, '#2d3035', 'middle');
    s += fRect(x, fy, z, w, 0.10, 0.19, 2.4, 3.8, '#2a2d31', 0.4) + fRect(x, fy, z, w, 0.115, 0.175, 3.0, 3.3, '#3b82d4', 0.2);
    s += fRect(x, fy, z, w, 0.28, 0.52, 2.0, bw - 2.0, online ? '#d9433f' : '#3a1d1d', 0.5, 'stroke="#222" stroke-width=".6"');
    if(online) s += fRect(x, fy, z, w, 0.31, 0.49, 3.6, 4.2, '#ffd9d7', 0.2) + fRect(x, fy, z, w, 0.31, 0.43, 5.0, 5.5, '#ffb3ae', 0.2);
    s += fCircF(x, fy, z, w, 0.68, bw/2, 3.2, '#f7f7f8', 'stroke="#c3c6ca" stroke-width=".8"') + fCircF(x, fy, z, w, 0.68, bw/2, 2.0, '#ebecee', 'stroke="#d0d3d6" stroke-width=".5"');
    [[0.03, 2.2], [0.97, 2.2], [0.03, h - 3], [0.97, h - 3]].forEach(c => { s += fCircF(x, fy, z, w, c[0], c[1], 0.5, '#8d9298'); });
    s += topPoly('rgba(52,56,62,.22)', 'stroke="#aeb3b9" stroke-width=".8"');
    [[0, 0], [w - 0.3, 0], [0, d - 0.3], [w - 0.3, d - 0.3]].forEach(c => { s += fBox(x + c[0], y + c[1], z + h - 1.6, 0.3, 0.3, 1.6, '#2c2f34'); });
    s += fBox(x + 0.3, y + 0.05, z + h - 0.9, w - 0.6, 0.12, 0.9, '#8d9298') + fBox(x + 0.3, y + d - 0.17, z + h - 0.9, w - 0.6, 0.12, 0.9, '#8d9298');
    s += farmTube(x + w*0.26, y + d*0.45, z + h, x + w*0.3, y + 0.1, z + h - 2, 34, '#f4f6f8', 1.5) + farmTube(x + w*0.27, y + d*0.45, z + h, x + w*0.31, y + 0.1, z + h - 3, 30, '#26282c', 2.6);
  }
  const lampPos = fP(x + w, y + d, z + h - 3);
  s += '<circle class="pf-lamp" cx="' + lampPos[0].toFixed(1) + '" cy="' + lampPos[1].toFixed(1) + '" r="2.2" style="' + fAnim(1.4) + '"/>';
  const wp = fP(x + w/2, y + d/2, z + h + 26);
  s += '<g class="pf-warn" transform="translate(' + wp[0].toFixed(1) + ',' + wp[1].toFixed(1) + ')" style="' + fAnim(0.9) + '"><polygon points="0,-11 11,9 -11,9" fill="#ff5d5d" stroke="#fff" stroke-width="1.2"/><text y="6" text-anchor="middle" font-size="13" font-weight="700" fill="#fff">!</text></g>';
  s += farmBar(o, m, st, state, prog);
  let lp = fP(o.x + m.w/2, o.y + m.d, z);
  { const sp = farmSupportOf(o); if(sp){ const zb = sp.type === 'bench' ? 69 : farmBoardZ(sp, Math.max(0, Math.min((sp.levels || 3) - 1, o.level || 0))); lp = fP(o.x + m.w/2, sp.y + sp.d, zb); lp[1] -= 5; } }
  const nm = (farmPrinterName(o) || '').slice(0, 18);
  if(nm) s += '<text class="pf-label" x="' + lp[0].toFixed(1) + '" y="' + (lp[1] + 14).toFixed(1) + '" text-anchor="middle">' + matEsc(nm) + '</text>';
  return s + farmHit(o, m.w, m.d, h) + '</g>';
}
// ---------- AMS: dunkle Box, Feeder-Kegel, Haube, Rollen in echter Farbe ----------
function farmAmsRoll(x, yr, z, w, u0, u1, v0, R, color, remain, empty, noData){
  // Rolle von vorn: Filament-Zylinder (Hoehe = Durchmesser) + durchscheinende Flansche
  const vc = v0 + R, hub = 3.2;
  let s = '';
  if(!empty){
    const rem = (remain == null || remain < 0) ? 100 : remain, rf = hub + (R - 1.2 - hub)*Math.max(0.12, Math.min(1, rem/100));
    const c = noData ? '#8c939c' : color, uu0 = u0 + (u1 - u0)*0.14, uu1 = u1 - (u1 - u0)*0.14, rr = Math.max(hub + 0.5, rf);
    s += fRect(x, yr, z, w, uu0, uu1, vc - rr, vc + rr, c, 1.2);
    s += fRect(x, yr, z, w, uu0, uu1, vc + rr*0.45, vc + rr, 'rgba(255,255,255,.22)', 1.2);
    s += fRect(x, yr, z, w, uu0, uu1, vc - rr, vc - rr*0.5, 'rgba(0,0,0,.28)', 1.2);
  }
  const fl = (u0 + (u1 - u0)*0.02), fl2 = (u0 + (u1 - u0)*0.14), fr1 = (u1 - (u1 - u0)*0.14), fr2 = (u1 - (u1 - u0)*0.02);
  s += fRect(x, yr, z, w, fl, fl2, v0, v0 + 2*R, 'rgba(235,240,245,.50)', 1.5, 'stroke="#aab3bd" stroke-width=".5"');
  s += fRect(x, yr, z, w, fr1, fr2, v0, v0 + 2*R, 'rgba(235,240,245,.50)', 1.5, 'stroke="#aab3bd" stroke-width=".5"');
  return s;
}
function farmAmsSvg(o){
  const m = FARM_AMS_MODELS[o.model] || FARM_AMS_MODELS.ams, z = farmZ(o), x = o.x, h = m.h, w = m.w;
  const onPr = !!farmPrinterUnder(o), y = o.y + (onPr ? 0.4 : 0), d = m.d - (onPr ? 0.4 : 0), fy = y + d;
  const slots = farmAmsSlots(o), n = m.slots, R = 9.5;
  const slotData = k => { const sl = slots ? slots[k] : null; const empty = !!slots && (!sl || !!sl.empty); return {sl:sl, empty:empty, color:sl && !empty ? fHex(sl.color, '#888888') : '#888888', remain:sl ? sl.remain : null}; };
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-g pf-ams">';
  if(m.style === 'lite'){
    const yr = y + d*0.6, yb = y + d*0.3;
    s += fBox(x + 0.1, y + d*0.2, z, w - 0.2, d*0.6, 2.4, '#7a8089');
    s += fBox(x + w*0.46, y + d*0.4, z + 2.4, w*0.08, 0.3, 28, '#c6c9ce');
    for(let k = 3; k >= 0; k--){
      const row = k < 2 ? 0 : 1, u0 = row ? 0.5 + (k - 2)*0.25 : k*0.25, v0 = row ? 13 : 3, sd = slotData(k);
      s += farmAmsRoll(x, row ? yb : yr, z, w, u0 + 0.01, u0 + 0.24, v0, R, sd.color, sd.remain, sd.empty, !slots);
      s += fRect(x, row ? yb : yr, z, w, u0 + 0.06, u0 + 0.19, v0 + 2*R + 0.2, v0 + 2*R + 3.6, '#2f3238', 1.2) + fCircF(x, row ? yb : yr, z, w, u0 + 0.125, v0 + 2*R + 2.0, 0.7, '#e0a53a');
    }
    s += farmTube(x + w*0.2, yb, z + 34, x - 0.4, yb, z + 24, 16, '#3b4048', 1.2) + farmTube(x + w*0.32, yb, z + 34, x - 0.4, yb, z + 20, 12, '#8fa3a8', 1.0);
    return s + farmHit(o, w, d, h) + '</g>';
  }
  const bh = 11, yr = y + d*0.5, ams2 = o.model !== 'ams';
  s += fBox(x, y, z, w, d, bh, m.body);
  for(let k = 0; k < n; k++){
    const uc = (k + 0.5)/n, cb = 0.30/n, ct = 0.24/n;
    s += fPoly([fP(x + (uc - cb)*w, fy, z + 1.2), fP(x + (uc + cb)*w, fy, z + 1.2), fP(x + (uc + ct)*w, fy, z + bh - 2.2), fP(x + (uc - ct)*w, fy, z + bh - 2.2)], ams2 ? '#212326' : '#d4d6da', 'stroke="' + (ams2 ? '#3a3d42' : '#9aa0a8') + '" stroke-width=".5"');
    s += fRect(x, fy, z, w, uc - 0.11/n, uc + 0.11/n, bh - 2.2, bh - 0.6, '#e0a53a', 0.5) + fRect(x, fy, z, w, uc - 0.06/n, uc + 0.06/n, bh - 1.8, bh - 1.0, '#7a5a1c', 0.3);
  }
  s += fFq('L', x, y, z, w, d, 0, 1, 0, bh, 'rgba(24,26,30,.38)');
  for(let k = 0; k < n; k++){ const sd = slotData(k); s += farmAmsRoll(x, yr, z, w, k/n + 0.003, (k + 1)/n - 0.003, bh, R, sd.color, sd.remain, sd.empty, !slots); }
  s += fFq('R', x, y, z, w, d, 0, 1, 0, bh, fShade(m.body, 0.7)) + fFq('R', x, y, z, w, d, 0.02, 0.98, bh, h, 'rgba(200,220,235,.10)');
  s += fPoly([fP(x,fy,z+bh),fP(x+w,fy,z+bh),fP(x+w,fy,z+h-4),fP(x+w*0.965,fy,z+h),fP(x+w*0.035,fy,z+h),fP(x,fy,z+h-4)], 'rgba(200,220,235,.12)', 'stroke="#9aa4ae" stroke-width=".7"');
  s += fPoly([fP(x,y,z+h),fP(x+w,y,z+h),fP(x+w,fy,z+h),fP(x,fy,z+h)], 'rgba(200,220,235,.20)', 'stroke="#9aa4ae" stroke-width=".6"');
  s += fRect(x, fy, z, w, 0, 1, bh - 0.5, bh + 0.4, fShade(m.body, 1.3), 0);
  s += fTxt(x, fy, z, w, 0.07, bh - 3.0, o.model === 'amsht' ? 'AMS HT' : (ams2 ? 'AMS 2 Pro' : 'AMS'), 2.6, 'rgba(235,238,242,.85)', 'start', 'font-weight="700"');
  s += fCircF(x, fy, z, w, 0.94, bh - 2.0, 0.6, '#3fb950');
  return s + farmHit(o, w, d, h) + '</g>';
}
function farmPrinterName(o){
  if(o.type === 'ams'){ const p = FARM.printers.find(p => p.id === o.printer_id); return p ? 'AMS ' + ((o.ams_unit || 0) + 1) + ' · ' + p.name : (FARM_AMS_MODELS[o.model] || {}).name; }
  const p = FARM.printers.find(p => p.id === o.printer_id); return p ? p.name : '';
}

// ---------- Raum-Objekte an der Rueckwand: Abluft, Sensor-Anzeige, Kamera, Leuchte ----------
const FARM_ROOM = {fan:{w:2, h:40}, lamp:{w:1.2, h:14}, camera:{w:0.9, h:20}};
const FARM_WALLH = 290;
FARM.vals = {}; FARM.sw = {}; FARM.hist = {}; FARM.sig2 = {extras:[], cameras:[], topics:[]};
function farmRoomDims(o){
  if(o.kind === 'sensor'){ const n = o.topic2 ? 2 : 1; return {w:Math.max(2, Math.min(6, o.w || 4)), d:0.2, h:(n*38 + 8)/FARM_ZS}; }
  const m = FARM_ROOM[o.kind] || FARM_ROOM.fan; return {w:m.w, d:0.2, h:m.h};
}
function farmNum(v){
  if(v == null) return NaN;
  const s = String(v).replace(',', '.'), n = parseFloat(s);
  if(isFinite(n)) return n;
  const m = s.match(/-?\d+(\.\d+)?/); return m ? parseFloat(m[0]) : NaN;
}
function farmOn(o){
  const v = o.topic ? FARM.vals[o.topic] : null;
  if(v != null){
    const list = String(o.on_vals || 'on,1,true,ein,an').toLowerCase().split(',').map(x => x.trim()).filter(Boolean);
    return list.includes(String(v).trim().toLowerCase());
  }
  return FARM.sw[o.id] === 'on';
}
function farmFanSvg(o, x, z, w, h){
  const on = farmOn(o), c = fP(x + w/2, 0, z + h/2), r = h*0.42*FARM_ZS, top = z + h, ceil = FARM_WALLH - 6;
  let s = '';
  if(top + 14 < ceil){ // Abluftkanal bis zur Decke
    s += fRect(x, 0, top - 2, w, 0.22, 0.78, 0, ceil - top + 2, '#2b323b', 0, 'stroke="#1b2128" stroke-width=".7"');
    for(let zz = top + 8; zz < ceil - 6; zz += 14) s += fRect(x, 0, zz, w, 0.2, 0.8, 0, 2, '#3b444f', 0);
    s += fRect(x, 0, ceil, w, 0.14, 0.86, 0, 6, '#3b444f', 1, 'stroke="#1b2128" stroke-width=".6"');
    if(on){ const p = fP(x + w/2, 0, top + 10), run = Math.max(10, (ceil - top - 16)*FARM_ZS);
      for(let k = 0; k < 3; k++) s += '<path class="pf-air" d="M' + (p[0] - 4).toFixed(1) + ',' + p[1].toFixed(1) + ' l4,-5 l4,5" fill="none" stroke="#9fd0ff" stroke-width="1.4" stroke-linecap="round" style="--air:' + run.toFixed(0) + 'px;animation-delay:-' + (k*0.55).toFixed(2) + 's"/>'; }
  }
  s += fRect(x, 0, z, w, 0, 1, 0, h, '#3a424c', 4, 'stroke="#1c2229" stroke-width="1"');
  s += fRect(x, 0, z, w, 0.04, 0.96, 2, h - 2, '#2c333c', 3);
  s += '<circle cx="' + c[0].toFixed(1) + '" cy="' + c[1].toFixed(1) + '" r="' + (r*1.08).toFixed(1) + '" fill="#0d1115" stroke="#59626d" stroke-width="1.2"/>';
  let bl = ''; for(let k = 0; k < 5; k++) bl += '<path transform="rotate(' + (k*72) + ')" d="M0,0 C' + (r*0.15).toFixed(1) + ',' + (-r*0.5).toFixed(1) + ' ' + (r*0.75).toFixed(1) + ',' + (-r*0.8).toFixed(1) + ' ' + (r*0.92).toFixed(1) + ',' + (-r*0.15).toFixed(1) + ' C' + (r*0.6).toFixed(1) + ',' + (-r*0.1).toFixed(1) + ' ' + (r*0.3).toFixed(1) + ',0 0,0Z" fill="#7d8792" stroke="#4a525c" stroke-width=".5"/>';
  s += '<g transform="translate(' + c[0].toFixed(1) + ',' + c[1].toFixed(1) + ')"><g class="pf-spin' + (on ? ' on' : '') + '">' + bl + '<circle r="' + (r*0.16).toFixed(1) + '" fill="#4a525c"/></g>'
     + '<circle r="' + r.toFixed(1) + '" fill="none" stroke="#59626d" stroke-width=".8" stroke-dasharray="1.5 2.5"/><path d="M' + (-r).toFixed(1) + ',0 H' + r.toFixed(1) + ' M0,' + (-r).toFixed(1) + ' V' + r.toFixed(1) + '" stroke="#59626d" stroke-width=".6" opacity=".7"/></g>';
  const led = fP(x + w*0.88, 0, z + 4);
  s += '<circle cx="' + led[0].toFixed(1) + '" cy="' + led[1].toFixed(1) + '" r="1.8" fill="' + (on ? '#3fb950' : '#6e7681') + '"/>';
  return s;
}
function farmLampSvg(o, x, z, w, h){
  const on = farmOn(o); let s = '';
  if(on){
    const lo = Math.max(0, z - 70);
    s += fPoly([fP(x + 0.1, 0.2, z), fP(x + w - 0.1, 0.2, z), fP(x + w + 1.8, 0.2, lo), fP(x - 1.8, 0.2, lo)], 'rgba(255,226,140,.15)', 'pointer-events="none"');
    const g = fP(x + w/2, 0, z + h*0.3); s += '<circle cx="' + g[0].toFixed(1) + '" cy="' + g[1].toFixed(1) + '" r="' + (h*1.1*FARM_ZS).toFixed(1) + '" fill="rgba(255,226,140,.16)" pointer-events="none"/>';
  }
  s += fRect(x, 0, z + h - 3, w, 0.35, 0.65, 0, 3, '#4a525c', 1);
  s += fRect(x, 0, z, w, 0, 1, 0, h*0.8, on ? '#ffe9a8' : '#59626d', 3, 'stroke="#1c2229" stroke-width=".8"');
  s += fRect(x, 0, z, w, 0.08, 0.92, h*0.15, h*0.35, on ? '#fff6d6' : '#6a737e', 2);
  return s;
}
function farmCamSvg(o, x, z, w, h){
  // Kamera in Seitenansicht (blickt nach rechts bzw. links), Wandhalter oben, Blende ueber dem Objektiv
  const R = o.dir !== 'l', bl = w*0.78, bx = R ? x : x + w - bl, lx = R ? x + bl : x + w - bl - w*0.2, lw = w*0.2;
  let s = fBox(bx + bl*0.4, 0, z + 12, 0.2, 0.16, 8, '#6a727c');
  s += fBox(bx + bl*0.4 - 0.05, 0.08, z + 11, 0.3, 0.3, 2, '#59626d');
  s += fBox(bx, 0.1, z + 3, bl, 0.75, 8.5, '#dfe3e8');
  s += fBox(R ? bx + bl*0.1 : bx - 0.02, 0.08, z + 11.4, bl*0.95 + (R ? lw*0.9 : 0.02), 0.8, 1.2, '#b9bec6');
  s += fBox(lx, 0.14, z + 3.8, lw, 0.6, 7, '#2a2f36');
  const ge = R ? lx + lw - 0.012 : lx - 0.012;
  s += fBox(ge, 0.18, z + 4.6, 0.03, 0.5, 5.4, '#0d1218') + fBox(ge, 0.3, z + 6.4, 0.035, 0.12, 1.6, '#3b6fa8');
  if(o.cam) s += fBox(R ? bx + 0.05 : bx + bl - 0.1, 0.5, z + 11.4, 0.1, 0.12, 0.9, '#ff4d4d');
  return s;
}
function farmSensorSvg(o){
  const dm = farmRoomDims(o), pw = dm.w*FARM_TW, n = o.topic2 ? 2 : 1, ph = n*38 + 8, a = fP(o.x, 0, (o.z || 0) + dm.h);
  let s = '<g transform="translate(' + a[0].toFixed(1) + ',' + a[1].toFixed(1) + ')">';
  s += '<rect width="' + pw + '" height="' + ph + '" rx="4" fill="#10161d" stroke="#3a424c" stroke-width="1.2"/><rect x="1.5" y="1.5" width="' + (pw - 3) + '" height="' + (ph - 3) + '" rx="3" fill="url(#pfSheen)" pointer-events="none"/>';
  for(let c = 0; c < n; c++){
    const suf = c ? '2' : '', tp = o['topic' + suf], nm = o[c ? 'name2' : 'name1'] || '', un = o['unit' + suf] || '', kd = o[c ? 'k2' : 'k1'] || 'other';
    const col = {temp:'#ff9142', hum:'#58a6ff', other:'#3fb950'}[kd] || '#3fb950', y0 = 4 + c*38, v = tp ? FARM.vals[tp] : null, num = farmNum(v);
    const txt = !tp ? '' : (v == null ? '–' : (isFinite(num) ? String(Math.round(num*10)/10) : String(v).slice(0, 8)));
    s += '<text class="pf-txt" x="6" y="' + (y0 + 9) + '" font-size="7.5" fill="#8b98a6">' + matEsc(nm) + '</text>';
    s += '<text class="pf-txt" x="6" y="' + (y0 + 29) + '" font-size="' + (pw >= 110 ? 17 : 14) + '" font-weight="700" fill="#e6edf3" text-anchor="start">' + matEsc(txt) + '<tspan font-size="8.5" font-weight="400" fill="' + col + '" dx="2">' + matEsc(un) + '</tspan></text>';
    const hs = (tp && FARM.hist[tp]) || [], gx = pw*0.5, gw = pw - gx - 6, gy = y0 + 6, gh = 26;
    if(hs.length >= 2){
      const mn = Math.min.apply(null, hs), mx = Math.max.apply(null, hs), rg = (mx - mn) || 1;
      const pts = hs.map((val, i) => (gx + gw*i/(hs.length - 1)).toFixed(1) + ',' + (gy + gh - 2 - (gh - 4)*(val - mn)/rg).toFixed(1)).join(' ');
      s += '<polyline points="' + pts + '" fill="none" stroke="' + col + '" stroke-width="1.3" stroke-linejoin="round" stroke-linecap="round"/>';
    } else if(tp) s += '<line x1="' + gx + '" y1="' + (gy + gh/2) + '" x2="' + (gx + gw) + '" y2="' + (gy + gh/2) + '" stroke="#3a424c" stroke-dasharray="2 2"/>';
    if(c < n - 1) s += '<line x1="5" y1="' + (y0 + 35) + '" x2="' + (pw - 5) + '" y2="' + (y0 + 35) + '" stroke="#232a33"/>';
  }
  return s + '</g>';
}
function farmRoomSvg(o){
  const dm = farmRoomDims(o), z = o.z || 0, x = o.x, w = dm.w, h = dm.h;
  let s = '<g id="o-' + o.id + '" data-oid="' + o.id + '" class="pf-g pf-room" data-kind="' + o.kind + '">';
  s += '<polygon class="pf-hit" points="' + fPts([fP(x - 0.1, 0, z - 3), fP(x + w + 0.1, 0, z - 3), fP(x + w + 0.1, 0, z + h + 3), fP(x - 0.1, 0, z + h + 3)]) + '"/>';
  if(o.kind === 'fan') s += farmFanSvg(o, x, z, w, h);
  else if(o.kind === 'lamp') s += farmLampSvg(o, x, z, w, h);
  else if(o.kind === 'camera') s += farmCamSvg(o, x, z, w, h);
  else s += farmSensorSvg(o);
  if(o.label) s += fTxt(x, 0, z, w, 0.5, -8, matEsc(o.label), 6.5, '#9aa7b4');
  return s + '</g>';
}
function farmRoomSig(o){
  if(o.kind === 'fan' || o.kind === 'lamp') return (farmOn(o) ? 1 : 0) + '|' + (o.topic || '') + '|' + (o.label || '');
  if(o.kind === 'sensor') return [o.topic, o.topic2].map(tp => tp ? (FARM.vals[tp] + ':' + (FARM.hist[tp] || []).join(',')) : '-').join('|');
  return String(o.cam || '');
}
function farmRoomTip(o){
  let h = '<b>' + matEsc(o.label || t('farm_' + o.kind)) + '</b>';
  if(o.kind === 'fan' || o.kind === 'lamp'){
    const known = (o.topic && FARM.vals[o.topic] != null) || FARM.sw[o.id], on = farmOn(o);
    h += '<br><span class="pf-st pf-st-' + (on ? 'idle' : 'offline') + '">' + matEsc(t(on ? 'farm_tip_on' : 'farm_tip_off')) + '</span>' + (known ? '' : ' <span class="dim">(' + matEsc(t('farm_tip_unknown')) + ')</span>');
    if(o.ref) h += '<br><span class="dim">' + matEsc(t('farm_tip_click_toggle')) + '</span>';
  } else if(o.kind === 'sensor'){
    [['topic','name1','unit'], ['topic2','name2','unit2']].forEach(f => {
      if(!o[f[0]]) return;
      const v = FARM.vals[o[f[0]]];
      h += '<br>' + matEsc(o[f[1]] || o[f[0]]) + ': ' + (v == null ? '–' : matEsc(String(v)) + ' ' + matEsc(o[f[2]] || ''));
    });
  } else {
    const nm = farmCamName(o.cam);
    h += '<br>' + (nm ? matEsc(nm) + '<br><span class="dim">' + matEsc(t('farm_tip_click_cam')) + '</span>' : '<span class="dim">' + matEsc(t('farm_tip_unassigned')) + '</span>');
  }
  return h;
}
function farmCamName(ref){
  if(!ref) return '';
  if(ref.startsWith('p:')){ const p = FARM.printers.find(q => q.id === ref.slice(2)); return p ? p.name : ''; }
  const c = (FARM.sig2.cameras || []).find(q => q.ref === ref); return c ? c.name : '';
}
function farmSvgPt(ev){
  const svg = document.getElementById('farmSvg'), pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
  return pt.matrixTransform(svg.querySelector('g').getScreenCTM().inverse());
}
function farmNewRoom(kind, id){
  const dm = farmRoomDims({kind:kind, w:4, topic2:''}), z = {fan:200, lamp:150, camera:200, sensor:120}[kind] || 150;
  let x = 0.5;
  const occ = (xx) => FARM.layout.objects.some(q => q.type === 'room' && Math.abs((q.z || 0) - z) < 60 && xx < q.x + farmRoomDims(q).w && xx + dm.w > q.x);
  for(let xx = 0.5; xx + dm.w <= FARM_W; xx += 0.5){ if(!occ(xx)){ x = xx; break; } }
  const o = {id:id, type:'room', kind:kind, x:x, y:0, z:z, level:0, label:''};
  if(kind === 'sensor'){ o.w = 4; o.k1 = 'temp'; o.unit = '°C'; o.k2 = 'hum'; o.unit2 = '%'; }
  return o;
}
function farmSetRoom(k, v){
  const o = FARM.sel && farmObj(FARM.sel); if(!o || o.type !== 'room') return;
  if(['x','z','w'].includes(k)){ v = parseFloat(String(v).replace(',', '.')); if(!isFinite(v)) return; }
  else v = String(v).trim();
  o[k] = v; farmClamp(o); farmRedraw(); farmRenderSide(); farmSave();
}
function farmPickSensor(ch, ref){
  const o = FARM.sel && farmObj(FARM.sel); if(!o || o.type !== 'room') return;
  const e = (FARM.sig2.extras || []).find(q => q.ref === ref); if(!e) return;
  const suf = ch === 2 ? '2' : '';
  o['topic' + suf] = e.topic; o['unit' + suf] = e.unit || ''; o[ch === 2 ? 'name2' : 'name1'] = e.name;
  o[ch === 2 ? 'k2' : 'k1'] = e.display === 'temperature' ? 'temp' : (e.display === 'humidity' ? 'hum' : 'other');
  farmClamp(o); farmRedraw(); farmRenderSide(); farmSave();
}
async function farmToggle(o){
  if(!o.ref) return;
  const to = farmOn(o) ? 'off' : 'on';
  FARM.sw[o.id] = to; farmRefreshDynamic();
  try{
    const r = await fetch('/api/farm/switch', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ref:o.ref, action:to})});
    if(!r.ok){ delete FARM.sw[o.id]; const j = await r.json().catch(() => ({})); showToast(j.error || 'Fehler beim Schalten.', 'err'); farmRefreshDynamic(); }
  }catch(e){ delete FARM.sw[o.id]; farmRefreshDynamic(); }
}
// G-Code-Datei auf einen Drucker der Werkstatt ziehen = wie Ablegen auf dem Hochlade-Feld der Drucker-Karte
function farmDropTarget(ev){
  const g = ev.target.closest ? ev.target.closest('[data-oid]') : null, o = g ? farmObj(g.getAttribute('data-oid')) : null;
  return (o && (o.type === 'printer' || o.type === 'ams')) ? {o:o, g:g} : null;
}
function farmDropClear(){ document.querySelectorAll('.pf-dropover').forEach(e => e.classList.remove('pf-dropover')); }
function farmDragOver(ev){
  if(!ev.dataTransfer || !Array.from(ev.dataTransfer.types || []).includes('Files')) return;
  ev.preventDefault(); farmDropClear();
  const d = farmDropTarget(ev); if(d) d.g.classList.add('pf-dropover');
}
function farmDragLeave(ev){ if(!ev.relatedTarget || !ev.currentTarget.contains(ev.relatedTarget)) farmDropClear(); }
async function farmDrop(ev){
  if(!ev.dataTransfer || !ev.dataTransfer.files || !ev.dataTransfer.files.length) return;
  ev.preventDefault(); farmDropClear();
  const d = farmDropTarget(ev);
  if(!d){ showToast(t('farm_drop_none'), 'err'); return; }
  const pid = d.o.printer_id;
  if(!pid){ showToast(t('farm_drop_unassigned'), 'err'); return; }
  const st = FARM.status[pid], type = (st && st.type) || ((FARM.printers.find(q => q.id === pid) || {}).type);
  const zone = document.getElementById('dz-' + pid) || document.createElement('div');
  const fake = {preventDefault(){}, currentTarget:zone, dataTransfer:ev.dataTransfer};
  if(type === 'bambu') await dzDrop(fake, pid);
  else if(GCODE_TYPES_JS.includes(type)) await dzDropUltimaker(fake, pid);
  else showToast(t('farm_drop_unsupported'), 'err');
}
function farmClick(ev){
  if(FARM.edit) return;
  const g = ev.target.closest ? ev.target.closest('[data-oid]') : null; if(!g) return;
  const o = farmObj(g.getAttribute('data-oid')); if(!o || o.type !== 'room') return;
  if(o.kind === 'fan' || o.kind === 'lamp') farmToggle(o);
  else if(o.kind === 'camera' && o.cam){ if(o.cam.startsWith('p:')) openCam(o.cam.slice(2)); else if(o.cam.startsWith('c:')) openExternalCam(o.cam.slice(2)); }
}
function farmRoomProps(o){
  const E = (v) => matEsc(v == null ? '' : String(v));
  const txt = (k, lab) => '<label>' + E(t(lab)) + '</label><input type="text" value="' + E(o[k]) + '" onchange="farmSetRoom(\'' + k + '\',this.value)">';
  const nu = (k, lab, min, max, step) => '<label>' + E(t(lab)) + '</label><input type="number" min="' + min + '" max="' + max + '" step="' + step + '" value="' + (o[k] == null ? 0 : o[k]) + '" onchange="farmSetRoom(\'' + k + '\',this.value)">';
  const ex = FARM.sig2.extras || [];
  const sel = (k, lab, opts, cur) => '<label>' + E(t(lab)) + '</label><select onchange="farmSetRoom(\'' + k + '\',this.value)"><option value="">' + E(t('farm_pick')) + '</option>'
    + opts.map(p => '<option value="' + E(p[0]) + '"' + (p[0] === cur ? ' selected' : '') + '>' + E(p[1]) + '</option>').join('') + '</select>';
  let h = '<div><b>' + E(t('farm_' + o.kind)) + '</b></div>' + txt('label', 'farm_label') + nu('x', 'farm_xpos', 0, 22, 0.5) + nu('z', 'farm_height', 0, 280, 5);
  const dl = '<datalist id="farmTopics">' + (FARM.sig2.topics || []).map(tp => '<option value="' + E(tp) + '">').join('') + '</datalist>';
  if(o.kind === 'fan' || o.kind === 'lamp'){
    h += sel('ref', 'farm_switch_src', ex.filter(e => e.kind === 'switch').map(e => [e.ref, (e.owner ? e.owner + ' · ' : '') + e.name]), o.ref);
    h += '<label>' + E(t('farm_state_src')) + '</label><select onchange="farmSetRoom(\'topic\',this.value)"><option value="">' + E(t('farm_pick')) + '</option>'
      + ex.filter(e => e.kind === 'sensor' && e.topic).map(e => '<option value="' + E(e.topic) + '"' + (e.topic === o.topic ? ' selected' : '') + '>' + E((e.owner ? e.owner + ' · ' : '') + e.name) + '</option>').join('') + '</select>';
    h += '<label>' + E(t('farm_topic')) + '</label><input type="text" list="farmTopics" value="' + E(o.topic) + '" onchange="farmSetRoom(\'topic\',this.value)">' + dl;
    h += txt('on_vals', 'farm_on_vals');
  } else if(o.kind === 'sensor'){
    h += '<label>' + E(t('farm_width')) + '</label><select onchange="farmSetRoom(\'w\',this.value)">' + [2,3,4,5,6].map(n => '<option value="' + n + '"' + (n === (o.w || 4) ? ' selected' : '') + '>' + n + '</option>').join('') + '</select>';
    [1, 2].forEach(ch => {
      const suf = ch === 2 ? '2' : '', kk = ch === 2 ? 'k2' : 'k1', nn = ch === 2 ? 'name2' : 'name1';
      h += '<div style="margin-top:10px"><b>' + E(t('farm_channel', {n:ch})) + '</b></div>';
      h += '<label>' + E(t('farm_pick_sensor')) + '</label><select onchange="farmPickSensor(' + ch + ',this.value)"><option value="">' + E(t('farm_pick')) + '</option>'
        + ex.filter(e => e.kind === 'sensor').map(e => '<option value="' + E(e.ref) + '"' + (e.topic && e.topic === o['topic' + suf] ? ' selected' : '') + '>' + E((e.owner ? e.owner + ' · ' : '') + e.name) + '</option>').join('') + '</select>';
      h += '<label>' + E(t('farm_topic')) + '</label><input type="text" list="farmTopics" value="' + E(o['topic' + suf]) + '" onchange="farmSetRoom(\'topic' + suf + '\',this.value)">' + (ch === 1 ? dl : '');
      h += txt(nn, 'farm_label') + txt('unit' + suf, 'farm_unit');
      h += '<label>' + E(t('farm_kind')) + '</label><select onchange="farmSetRoom(\'' + kk + '\',this.value)">' + ['temp','hum','other'].map(k => '<option value="' + k + '"' + (k === (o[kk] || 'other') ? ' selected' : '') + '>' + E(t('farm_k_' + k)) + '</option>').join('') + '</select>';
    });
    h += '<div class="dim" style="font-size:11px;margin-top:6px">' + E(t('farm_hist_hint')) + '</div>';
  } else {
    h += '<label>' + E(t('farm_cam_dir')) + '</label><select onchange="farmSetRoom(\'dir\',this.value)"><option value="r"' + (o.dir !== 'l' ? ' selected' : '') + '>' + E(t('farm_cam_dir_r')) + '</option><option value="l"' + (o.dir === 'l' ? ' selected' : '') + '>' + E(t('farm_cam_dir_l')) + '</option></select>';
    h += '<label>' + E(t('farm_cam_src')) + '</label><select onchange="farmSetRoom(\'cam\',this.value)"><option value="">' + E(t('farm_pick')) + '</option>'
      + '<optgroup label="' + E(t('farm_cam_rtsp')) + '">' + (FARM.sig2.cameras || []).map(c => '<option value="' + E(c.ref) + '"' + (o.cam === c.ref ? ' selected' : '') + '>' + E(c.name) + '</option>').join('') + '</optgroup>'
      + '<optgroup label="' + E(t('farm_cam_printer')) + '">' + FARM.printers.filter(p => !FL_TYPES.includes(p.type)).map(p => '<option value="p:' + E(p.id) + '"' + (o.cam === 'p:' + p.id ? ' selected' : '') + '>' + E(p.name) + '</option>').join('') + '</optgroup></select>'
      + ((FARM.sig2.cameras || []).length ? '' : '<div class="dim" style="font-size:11px;margin-top:4px">' + E(t('farm_cam_none')) + '</div>');
  }
  return h + '<div class="dim" style="font-size:11px;margin-top:6px">' + E(t('farm_room_hint')) + '</div>';
}

// ---------- Gesamtszene ----------
function farmSig(o){
  if(o.type === 'room') return farmRoomSig(o);
  if(o.type === 'printer'){ const st = FARM.status[o.printer_id]; return farmState(st) + '|' + Math.round(farmProg(st)*100) + '|' + (o.printer_id || '') + '|' + (st ? st.remaining_min : ''); }
  if(o.type === 'ams'){ const sl = farmAmsSlots(o); return (sl || []).map(s => s ? (s.color + ':' + s.remain + ':' + (s.empty ? 1 : 0)) : '-').join(',') + '|' + (FARM.status[o.printer_id] ? 1 : 0); }
  return '';
}
function farmObjSvg(o){
  if(o.type === 'room') return farmRoomSvg(o);
  if(o.type === 'printer') return farmPrinterSvg(o);
  if(o.type === 'ams') return farmAmsSvg(o);
  if(o.type === 'bench') return farmBenchSvg(o);
  if(o.type === 'wall') return farmWallSvg(o);
  if(o.type === 'text') return farmTextSvg(o);
  return '';
}
function farmSceneSvg(){
  farmAutoSize();
  const objs = FARM.layout.objects, W = FARM_W, D = FARM_D, wallH = farmRoomH();
  const ox = D*FARM_KX + 10, oy = wallH*FARM_ZS + 6, vw = W*FARM_TW + D*FARM_KX + 20, vh = oy + D*FARM_KY + 12;
  let s = '<svg id="farmSvg" class="' + (FARM.edit ? 'edit m-' + FARM.mode : '') + '" style="width:' + Math.round(FARM.zoom*100) + '%;height:calc(var(--farmH, 70vh) * ' + FARM.zoom + ')" viewBox="0 0 ' + vw + ' ' + vh + '" preserveAspectRatio="xMidYMid meet"><g transform="translate(' + ox + ',' + oy + ')">';
  s += '<defs><linearGradient id="pfWall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f2630"/><stop offset="1" stop-color="#151b22"/></linearGradient>'
    + '<linearGradient id="pfSide" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#181e26"/><stop offset="1" stop-color="#11161c"/></linearGradient>'
    + '<linearGradient id="pfFloor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#141a21"/><stop offset="1" stop-color="#0e1318"/></linearGradient>'
    + '<linearGradient id="pfSheen" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".35" stop-color="#fff" stop-opacity=".02"/><stop offset="1" stop-color="#000" stop-opacity=".16"/></linearGradient>'
    + '<linearGradient id="pfCone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe0f0" stop-opacity=".13"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
    + '<radialGradient id="pfShadow"><stop offset="0" stop-color="#000" stop-opacity=".42"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient></defs>';
  s += fPoly([fP(0,0,0),fP(0,D,0),fP(0,D,wallH),fP(0,0,wallH)], 'url(#pfSide)', 'stroke="#232a35"');
  s += fPoly([fP(0,0,0),fP(W,0,0),fP(W,0,wallH),fP(0,0,wallH)], 'url(#pfWall)', 'stroke="#232a35"');
  s += fPoly([fP(0,0,0),fP(W,0,0),fP(W,D,0),fP(0,D,0)], 'url(#pfFloor)', 'stroke="#2a323d" id="farmFloor"');
  // Deckenlampen mit Lichtkegel ueber jedem Regal (nur wenn unter der Decke Platz ist)
  objs.filter(f => f.type === 'shelf').forEach(f => {
    const top = farmDims(f).h, lz = wallH - 22, cx = f.x + f.w/2, hw = Math.min(f.w*0.32, 3.2);
    if(top + 18 > lz) return;
    const ly = Math.max(0.3, Math.min(f.y + 0.3, 1.2));
    s += fPoly([fP(cx - hw*0.9, ly, lz), fP(cx + hw*0.9, ly, lz), fP(cx + hw*1.9, ly, 0), fP(cx - hw*1.9, ly, 0)], 'url(#pfCone)', 'pointer-events="none"');
    s += '<path d="M' + fP(cx - hw*0.7, ly, lz).join(',') + ' L' + fP(cx - hw*0.7, ly, wallH).join(',') + ' M' + fP(cx + hw*0.7, ly, lz).join(',') + ' L' + fP(cx + hw*0.7, ly, wallH).join(',') + '" stroke="#2a323d" stroke-width="1"/>';
    s += fPoly([fP(cx - hw, ly, lz), fP(cx + hw, ly, lz), fP(cx + hw, ly, lz - 3), fP(cx - hw, ly, lz - 3)], '#6c757e', 'stroke="#2f363c" stroke-width=".7"');
    s += fPoly([fP(cx - hw*0.88, ly, lz - 3), fP(cx + hw*0.88, ly, lz - 3), fP(cx + hw*0.88, ly, lz - 4.2), fP(cx - hw*0.88, ly, lz - 4.2)], '#dfe9f2', 'pointer-events="none"');
  });
  if(FARM.grid){
    let g = '';
    for(let i = 1; i < W; i++){ const a = fP(i,0,0), b = fP(i,D,0); g += '<line x1="' + a[0] + '" y1="' + a[1] + '" x2="' + b[0] + '" y2="' + b[1] + '"/>'; }
    for(let j = 1; j < D; j++){ const a = fP(0,j,0), b = fP(W,j,0); g += '<line x1="' + a[0] + '" y1="' + a[1] + '" x2="' + b[0] + '" y2="' + b[1] + '"/>'; }
    s += '<g class="pf-grid">' + g + '</g>';
  }
  objs.filter(o => o.type === 'room').forEach(o => { s += farmRoomSvg(o); });
  // Sortierung: Einheiten (Moebel + getragene Objekte) nach Mitteltiefe
  const furn = objs.filter(o => o.type === 'shelf' || o.type === 'bench');
  const walls = objs.filter(o => o.type === 'wall' || o.type === 'text');
  const items = objs.filter(o => o.type === 'printer' || o.type === 'ams');
  const carried = new Map(furn.map(f => [f.id, []])), floor = [];
  items.forEach(it => { const sp = farmSupportOf(it); if(sp) carried.get(sp.id).push(it); else floor.push(it); });
  const units = [];
  // Reihenfolge hinten -> vorne (Tiefe der Vorderkante y+d), bei Gleichstand links -> rechts, AMS nach dem Drucker
  const dkey = (it) => { const dm = farmDims(it); return (it.y + dm.d + (it.type === 'ams' ? 0.05 : 0))*100 + it.x*0.01; };
  furn.forEach(f => units.push({key:(f.y + f.d)*100 + f.x*0.01 - 0.5, f:f}));
  floor.forEach(it => units.push({key:dkey(it), it:it}));
  walls.forEach(w => { const dm = farmDims(w); units.push({key:(w.y + dm.d)*100 + w.x*0.01 - (w.type === 'text' ? 99.9 : 0.4), it:w}); });
  units.sort((a,b) => a.key - b.key);
  units.forEach(u => {
    if(u.it){ s += farmObjSvg(u.it); return; }
    const f = u.f, list = carried.get(f.id).slice().sort((a,b) => dkey(a) - dkey(b));
    if(f.type === 'bench'){ s += farmBenchSvg(f); list.forEach(it => { s += farmObjSvg(it); }); return; }
    const parts = farmShelfParts(f);
    s += parts.head;
    const order = Array.from({length:(f.levels || 3)}, (_, k) => k).sort((a, b) => farmBoardZ(f, a) - farmBoardZ(f, b));
    for(const k of order){
      s += parts.boards[k];
      list.filter(it => Math.max(0, Math.min((f.levels || 3) - 1, it.level || 0)) === k).forEach(it => { s += farmObjSvg(it); });
    }
    s += parts.front;
  });
  const sel = FARM.sel && farmObj(FARM.sel);
  if(FARM.edit && FARM.multi.length > 1) FARM.multi.forEach(id => {
    const q = farmObj(id); if(!q) return; const dm = farmDims(q), z = q.type === 'room' ? (q.z || 0) : farmZ(q);
    s += q.type === 'room' ? '<polygon class="pf-sel" points="' + fPts([fP(q.x - 0.1,0,z - 3),fP(q.x + dm.w + 0.1,0,z - 3),fP(q.x + dm.w + 0.1,0,z + dm.h + 3),fP(q.x - 0.1,0,z + dm.h + 3)]) + '"/>'
      : '<polygon class="pf-sel" points="' + fPts([fP(q.x,q.y,z),fP(q.x+dm.w,q.y,z),fP(q.x+dm.w,q.y+dm.d,z),fP(q.x,q.y+dm.d,z)]) + '"/>';
  });
  if(FARM.edit && sel && sel.type === 'room'){
    const dm = farmDims(sel), z = sel.z || 0;
    s += '<polygon class="pf-sel" points="' + fPts([fP(sel.x - 0.1,0,z - 3),fP(sel.x + dm.w + 0.1,0,z - 3),fP(sel.x + dm.w + 0.1,0,z + dm.h + 3),fP(sel.x - 0.1,0,z + dm.h + 3)]) + '"/>';
  } else if(FARM.edit && sel){
    const dm = farmDims(sel), z = farmZ(sel);
    s += '<polygon class="pf-sel" points="' + fPts([fP(sel.x,sel.y,z),fP(sel.x+dm.w,sel.y,z),fP(sel.x+dm.w,sel.y+dm.d,z),fP(sel.x,sel.y+dm.d,z)]) + '"/>';
  }
  return s + '</g></svg>';
}
function farmRedraw(){
  const box = document.getElementById('farmScene'); if(!box) return;
  box.innerHTML = farmSceneSvg();
  FARM.sig = {};
  FARM.layout.objects.forEach(o => { FARM.sig[o.id] = farmSig(o); });
}
function farmRefreshDynamic(){
  FARM.layout.objects.forEach(o => {
    if(o.type !== 'printer' && o.type !== 'ams' && o.type !== 'room') return;
    const sg = farmSig(o);
    if(FARM.sig[o.id] === sg) return;
    FARM.sig[o.id] = sg;
    const el = document.getElementById('o-' + o.id);
    if(el) el.outerHTML = farmObjSvg(o);
  });
}
// ---------- Tooltip ----------
function farmTipHtml(o){
  if(o.type === 'room') return farmRoomTip(o);
  let h = '';
  if(o.type === 'shelf' || o.type === 'bench') return '<b>' + matEsc(t(o.type === 'shelf' ? 'farm_shelf' : 'farm_bench')) + '</b>';
  const m = o.type === 'printer' ? FARM_MODELS[o.model] : FARM_AMS_MODELS[o.model];
  const p = FARM.printers.find(p => p.id === o.printer_id), st = FARM.status[o.printer_id];
  h += '<b>' + matEsc(m ? m.name : '') + '</b>';
  if(!p) return h + '<br><span class="dim">' + matEsc(t('farm_tip_unassigned')) + '</span>';
  h += '<br>' + matEsc(p.name);
  if(o.type === 'printer'){
    const state = farmState(st);
    h += '<br><span class="pf-st pf-st-' + state + '">' + matEsc(farmStateText(state)) + '</span>';
    if(st && st.connected){
      if(state === 'printing' || state === 'paused'){
        h += '<br>' + matEsc(t('farm_tip_file')) + ': ' + matEsc(st.file_name || '-');
        h += '<br>' + matEsc(t('farm_tip_progress')) + ': ' + Math.round(Number(st.progress) || 0) + ' %';
        if(st.remaining_min != null) h += ' · ' + matEsc(formatRemaining(st.remaining_min));
      }
      if(st.nozzle_temp != null) h += '<br>' + matEsc(t('farm_tip_nozzle')) + ': ' + formatTemp(st.nozzle_temp) + ' °C';
      if(st.bed_temp != null) h += '<br>' + matEsc(t('farm_tip_bed')) + ': ' + formatTemp(st.bed_temp) + ' °C';
      if(st.chamber_temp != null) h += '<br>' + matEsc(t('farm_tip_chamber')) + ': ' + formatTemp(st.chamber_temp) + (st.chamber_target_temp != null ? ' / ' + formatTemp(st.chamber_target_temp) : '') + ' °C';
    }
    if(st && (st.type === 'bambu' || GCODE_TYPES_JS.includes(st.type))) h += '<br><span class="dim">' + matEsc(t('farm_tip_drop')) + '</span>';
  } else {
    const sl = farmAmsSlots(o);
    if(!sl) h += '<br><span class="dim">' + matEsc(t('farm_state_offline')) + '</span>';
    else sl.forEach((s, k) => {
      h += '<br><span class="pf-dot" style="background:' + (s && !s.empty ? fHex(s.color, '#888') : 'transparent') + '"></span> ' + (k + 1) + ': '
        + (s && !s.empty ? matEsc((s.sub_brand || s.type || '') + (s.remain >= 0 ? ' · ' + s.remain + ' %' : '')) : matEsc(t('farm_empty_slot')));
    });
    // Temperatur und Feuchte der AMS-Einheit
    const un = st && Array.isArray(st.ams_units) ? st.ams_units.find(u => String(u.id) === String(o.ams_unit || 0)) : null;
    if(un){
      if(un.temp != null) h += '<br>' + matEsc(t('farm_tip_ams_temp')) + ': ' + formatTemp(un.temp) + ' °C';
      if(un.humidity_raw != null) h += '<br>' + matEsc(t('farm_tip_ams_hum')) + ': ' + matEsc(String(un.humidity_raw)) + ' %';
      else if(un.humidity != null){ const lv = HUMIDITY_LEVELS[un.humidity]; h += '<br>' + matEsc(t('farm_tip_ams_hum')) + ': ' + matEsc(t('farm_tip_level', {n:un.humidity})) + (lv ? ' (' + matEsc(lv.label) + ')' : ''); }
    }
  }
  return h;
}
function farmTipHide(tip){ clearTimeout(FARM.camT); if(tip.style.display !== 'none'){ tip.style.display = 'none'; tip.innerHTML = ''; tip.removeAttribute('data-k'); } }
function farmTip(ev){
  const tip = document.getElementById('farmTip'); if(!tip) return;
  const g = ev.target.closest ? ev.target.closest('[data-oid]') : null;
  if(!g || FARM.drag){ farmTipHide(tip); return; }
  const o = farmObj(g.getAttribute('data-oid')); if(!o){ farmTipHide(tip); return; }
  const isCam = o.type === 'room' && o.kind === 'camera' && o.cam, key = o.id + '|' + (o.cam || '') + '|' + (isCam ? '' : farmTipHtml(o).length);
  if(tip.getAttribute('data-k') !== key || tip.style.display === 'none'){
    tip.innerHTML = farmTipHtml(o) + (isCam ? '<div class="farm-camprev"><img alt="" style="display:none" onload="this.style.display=\'block\'"></div>' : ''); tip.setAttribute('data-k', key);
    if(isCam){
      const url = o.cam.startsWith('c:') ? '/camera/rtsp/' + o.cam.slice(2) : '/camera/' + o.cam.slice(2);
      clearTimeout(FARM.camT); FARM.camT = setTimeout(() => { const im = tip.querySelector('.farm-camprev img'); if(im && tip.getAttribute('data-k') === key) im.src = url + '?_=' + Date.now(); }, 400);
    }
  }
  tip.style.display = 'block';
  const r = document.getElementById('farmWrap').getBoundingClientRect();
  tip.style.left = Math.min(r.width - 310, ev.clientX - r.left + 14) + 'px'; tip.style.top = (ev.clientY - r.top + 14) + 'px';
}
// ---------- Interaktion ----------
function farmFloorPt(ev){
  const svg = document.getElementById('farmSvg'); if(!svg) return null;
  const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
  const g = svg.querySelector('g'), m = g.getScreenCTM(); if(!m) return null;
  const p = pt.matrixTransform(m.inverse());
  const fy = p.y/FARM_KY;
  return {x:(p.x + fy*FARM_KX)/FARM_TW, y:fy};
}
function farmDown(ev){
  if(!FARM.edit) return;
  const g = ev.target.closest ? ev.target.closest('[data-oid]') : null;
  if(!g){
    // Rahmen aufziehen (Mehrfachauswahl); Umschalt = zur Auswahl hinzufuegen
    const q = farmSvgPt(ev), keep = ev.shiftKey ? farmSelIds() : [];
    FARM.sel = null; FARM.multi = []; FARM.marq = {x0:q.x, y0:q.y, x1:q.x, y1:q.y, keep:keep, moved:false};
    farmRedraw(); farmRenderSide(); ev.preventDefault(); return;
  }
  const o = farmObj(g.getAttribute('data-oid')); if(!o) return;
  if(ev.shiftKey && (farmIsFurn(o) === (FARM.mode === 'build')) && !(o.type === 'room' && FARM.mode === 'build')){
    const ids = farmSelIds(), i = ids.indexOf(o.id); if(i >= 0) ids.splice(i, 1); else ids.push(o.id);
    FARM.multi = ids; FARM.sel = ids.length === 1 ? ids[0] : null; if(ids.length < 2) FARM.multi = [];
    farmRedraw(); farmRenderSide(); ev.preventDefault(); return;
  }
  if(FARM.multi.length > 1 && FARM.multi.includes(o.id)){
    const fp = farmFloorPt(ev), mem = farmMultiMembers();
    FARM.drag = {kind:'multi', fx:fp ? fp.x : 0, fy:fp ? fp.y : 0, mem:mem.map(m => ({o:m, ox:m.x, oy:m.y})), moved:false};
    ev.preventDefault(); return;
  }
  if(FARM.multi.length) FARM.multi = [];
  const bd = ev.target.closest ? ev.target.closest('[data-board]') : null;
  if(bd && o.type === 'shelf' && FARM.mode === 'build' && !ev.shiftKey){
    const k = parseInt(bd.getAttribute('data-board'), 10), svg = document.getElementById('farmSvg'), pt = svg.createSVGPoint();
    pt.x = ev.clientX; pt.y = ev.clientY;
    const sy = pt.matrixTransform(svg.querySelector('g').getScreenCTM().inverse()).y;
    FARM.sel = o.id; farmEnsureBz(o);
    FARM.drag = {kind:'board', id:o.id, k:k, sy:sy, z0:farmBoardZ(o, k), moved:false};
    farmRenderSide(); ev.preventDefault(); return;
  }
  if(farmIsFurn(o) !== (FARM.mode === 'build')){ FARM.sel = null; farmRedraw(); farmRenderSide(); return; }
  if(o.type === 'room'){
    const q = farmSvgPt(ev); FARM.sel = o.id;
    FARM.drag = {id:o.id, kind:'wall', gx:q.x/FARM_TW, gz:-q.y/FARM_ZS, ox:o.x, oz:o.z || 0, moved:false};
    farmRedraw(); farmRenderSide(); ev.preventDefault(); return;
  }
  FARM.sel = o.id;
  const fp = farmFloorPt(ev);
  FARM.drag = {id:o.id, fx:fp ? fp.x : 0, fy:fp ? fp.y : 0, ox:o.x, oy:o.y, moved:false, items:farmCarried(o).map(c => ({o:c, ox:c.x, oy:c.y}))};
  farmRedraw(); farmRenderSide();
  ev.preventDefault();
}
function farmSelIds(){ return FARM.multi.length > 1 ? FARM.multi.slice() : (FARM.sel ? [FARM.sel] : []); }
// Mitglieder einer Mehrfachauswahl inkl. der Dinge, die auf ausgewaehlten Moebeln stehen (ohne Doppelte)
function farmMultiMembers(){
  const out = [], seen = new Set();
  FARM.multi.forEach(id => { const o = farmObj(id); if(!o) return; [o].concat(farmCarried(o)).forEach(m => { if(!seen.has(m.id)){ seen.add(m.id); out.push(m); } }); });
  return out;
}
function farmMarqUpdate(){
  const m = FARM.marq, g = document.querySelector('#farmSvg g'); if(!m || !g) return;
  let r = document.getElementById('farmMarq');
  if(!r){ r = document.createElementNS('http://www.w3.org/2000/svg', 'rect'); r.id = 'farmMarq'; r.setAttribute('class', 'pf-marq'); g.appendChild(r); }
  r.setAttribute('x', Math.min(m.x0, m.x1)); r.setAttribute('y', Math.min(m.y0, m.y1)); r.setAttribute('width', Math.abs(m.x1 - m.x0)); r.setAttribute('height', Math.abs(m.y1 - m.y0));
}
function farmMarqFinish(){
  const m = FARM.marq; FARM.marq = null;
  const x0 = Math.min(m.x0, m.x1), x1 = Math.max(m.x0, m.x1), y0 = Math.min(m.y0, m.y1), y1 = Math.max(m.y0, m.y1);
  const build = FARM.mode === 'build', ids = m.keep.slice();
  if(m.moved) FARM.layout.objects.forEach(o => {
    if(build ? !farmIsFurn(o) : (farmIsFurn(o))) return;
    const dm = farmDims(o), z = o.type === 'room' ? (o.z || 0) : farmZ(o);
    const c = o.type === 'room' ? fP(o.x + dm.w/2, 0, z + dm.h/2) : fP(o.x + dm.w/2, o.y + dm.d/2, z + Math.min(dm.h, 40)/2);
    if(c[0] >= x0 && c[0] <= x1 && c[1] >= y0 && c[1] <= y1 && !ids.includes(o.id)) ids.push(o.id);
  });
  FARM.multi = ids.length > 1 ? ids : []; FARM.sel = ids.length === 1 ? ids[0] : null;
  farmRedraw(); farmRenderSide();
}
function farmMove(ev){
  if(FARM.marq){
    const q = farmSvgPt(ev); FARM.marq.x1 = q.x; FARM.marq.y1 = q.y;
    if(Math.abs(q.x - FARM.marq.x0) + Math.abs(q.y - FARM.marq.y0) > 4) FARM.marq.moved = true;
    farmMarqUpdate(); return;
  }
  if(FARM.drag && FARM.drag.kind === 'multi'){
    const fp = farmFloorPt(ev); if(!fp) return;
    let dx = Math.round(fp.x - FARM.drag.fx), dy = Math.round(fp.y - FARM.drag.fy);
    FARM.drag.mem.forEach(m => {
      const dm = farmDims(m.o), roomO = m.o.type === 'room';
      dx = Math.max(-m.ox, Math.min(FARM_MAXW - dm.w - m.ox, dx));
      if(!roomO) dy = Math.max(-m.oy, Math.min(FARM_MAXD - dm.d - m.oy, dy));
    });
    FARM.drag.mem.forEach(m => { m.o.x = m.ox + dx; if(m.o.type !== 'room') m.o.y = m.oy + dy; });
    if(dx || dy) FARM.drag.moved = true;
    farmRedraw(); return;
  }
  if(FARM.drag && FARM.drag.kind === 'board'){
    const o = farmObj(FARM.drag.id), svg = document.getElementById('farmSvg'); if(!o || !svg) return;
    const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
    const p = pt.matrixTransform(svg.querySelector('g').getScreenCTM().inverse());
    const z = Math.max(0, Math.min(270, Math.round((FARM.drag.z0 - (p.y - FARM.drag.sy)/FARM_ZS)/5)*5));
    if(z !== farmBoardZ(o, FARM.drag.k)){ farmEnsureBz(o)[FARM.drag.k] = z; FARM.drag.moved = true; farmRedraw(); }
    return;
  }
  if(FARM.drag && FARM.drag.kind === 'wall'){
    const o = farmObj(FARM.drag.id); if(!o) return;
    const q = farmSvgPt(ev);
    o.x = FARM.drag.ox + (q.x/FARM_TW - FARM.drag.gx); o.z = FARM.drag.oz + (-q.y/FARM_ZS - FARM.drag.gz);
    farmClamp(o); FARM.drag.moved = true; farmRedraw();
    return;
  }
  if(FARM.drag){
    const o = farmObj(FARM.drag.id), fp = farmFloorPt(ev); if(!o || !fp) return;
    o.x = FARM.drag.ox + (fp.x - FARM.drag.fx); o.y = FARM.drag.oy + (fp.y - FARM.drag.fy);
    farmClamp(o); farmCarryMove(o, FARM.drag.items || [], o.x - FARM.drag.ox, o.y - FARM.drag.oy); FARM.drag.moved = true; farmRedraw();
    return;
  }
  farmTip(ev);
}
function farmAutoAms(o){
  if(!o || o.type !== 'ams') return;
  // Beim Ablegen ueber einem Drucker (Footprint) auf dessen Boden: AMS kommt auf den Drucker (Ebene des Druckers).
  const cx = o.x + farmDims(o).w/2, cy = o.y + farmDims(o).d/2;
  const hit = FARM.layout.objects.find(q => q.type === 'printer' && cx >= q.x && cx < q.x + farmDims(q).w && cy >= q.y && cy < q.y + farmDims(q).d && ((farmSupportOf(q) || {}).id || '') === ((farmSupportOf(o) || {}).id || ''));
  if(hit && !o.manual_level) o.level = hit.level || 0;
  const p = farmPrinterUnder(o);
  if(p){ o.level = p.level || 0; if(!o.printer_id && p.printer_id && (FARM.printers.find(q => q.id === p.printer_id) || {}).type === 'bambu') o.printer_id = p.printer_id; }
}
function farmUp(){
  if(FARM.marq){ farmMarqFinish(); return; }
  if(FARM.drag && FARM.drag.kind === 'multi'){
    const moved = FARM.drag.moved, mem = FARM.drag.mem; FARM.drag = null;
    if(moved){ mem.forEach(m => { if(m.o.type === 'ams') farmAutoAms(m.o); }); farmRedraw(); farmSave(); }
    return;
  }
  if(FARM.drag){ const moved = FARM.drag.moved, o = farmObj(FARM.drag.id), kind = FARM.drag.kind; FARM.drag = null; if(moved){ if(kind !== 'board') farmAutoAms(o); farmRedraw(); farmSave(); farmRenderSide(); } }
}
function farmKey(ev){
  if(!FARM.edit || !(FARM.sel || FARM.multi.length > 1) || document.getElementById('farmPanel').style.display !== 'block') return;
  if(['INPUT','SELECT','TEXTAREA'].includes((ev.target.tagName || ''))) return;
  if(FARM.multi.length > 1){
    const mv = {ArrowLeft:[-1,1], ArrowRight:[1,-1], ArrowUp:[-1,-1], ArrowDown:[1,1]}[ev.key];
    if(mv){
      const mem = farmMultiMembers(); let dx = mv[0], dy = mv[1];
      mem.forEach(m => { const dm = farmDims(m), r = m.type === 'room'; dx = Math.max(-m.x, Math.min(FARM_MAXW - dm.w - m.x, dx)); if(!r) dy = Math.max(-m.y, Math.min(FARM_MAXD - dm.d - m.y, dy)); });
      mem.forEach(m => { m.x += dx; if(m.type !== 'room') m.y += dy; });
      farmRedraw(); farmSave(); ev.preventDefault();
    } else if(ev.key === 'Delete') farmDeleteMulti();
    return;
  }
  const o = farmObj(FARM.sel); if(!o) return;
  if(o.type === 'room'){
    const rm = {ArrowLeft:[-0.5,0], ArrowRight:[0.5,0], ArrowUp:[0,5], ArrowDown:[0,-5]}[ev.key];
    if(rm){ o.x += rm[0]; o.z = (o.z || 0) + rm[1]; farmClamp(o); farmRedraw(); farmSave(); farmRenderSide(); ev.preventDefault(); return; }
    if(ev.key === 'Delete') farmDelete();
    return;
  }
  const mv = {ArrowLeft:[-1,1], ArrowRight:[1,-1], ArrowUp:[-1,-1], ArrowDown:[1,1]}[ev.key];
  if(mv){ const car = farmCarried(o).map(c => ({o:c, ox:c.x, oy:c.y})), px = o.x, py = o.y; o.x += mv[0]; o.y += mv[1]; farmClamp(o); farmCarryMove(o, car, o.x - px, o.y - py); farmRedraw(); farmSave(); farmRenderSide(); ev.preventDefault(); }
  else if(ev.key === 'Delete'){ farmDelete(); }
}
function farmFindSpot(w, d, isItem){
  const objs = FARM.layout.objects, occ = (x, y, o) => { const dm = farmDims(o); return x < o.x + dm.w && x + w > o.x && y < o.y + dm.d && y + d > o.y; };
  const cat = (o) => (o.type === 'shelf' || o.type === 'bench') === !isItem ? [o] : [];
  const same = objs.filter(o => o.type !== 'room' && o.type !== 'wall' && o.type !== 'text' && ((o.type === 'shelf' || o.type === 'bench') !== isItem));
  if(isItem){
    const sup = objs.filter(o => o.type === 'bench' || o.type === 'shelf');
    for(const s of sup) for(let y = s.y; y + d <= s.y + s.d; y++) for(let x = s.x; x + w <= s.x + s.w; x++){
      if(!same.some(o => { const sp = farmSupportOf(o); return sp && sp.id === s.id && (s.type === 'bench' || (o.level || 0) === 0) && occ(x, y, o); })) return {x:x, y:y, onSup:s};
    }
  }
  // Erst im aktuellen Raum suchen, sonst darf der Raum (automatisch) wachsen
  for(const ext of [0, 6]) for(let y = 1; y + d <= Math.min(FARM_MAXD, FARM_D + ext); y++) for(let x = 1; x + w <= Math.min(FARM_MAXW, FARM_W + ext); x++){
    if(!same.some(o => occ(x, y, o)) && !(isItem && farmSupportOf({type:'printer', model:'bambu_x1c', x:x, y:y, level:0}))) return {x:x, y:y};
  }
  return {x:0, y:0};
}
function farmAdd(kind, model){
  const id = 'f' + Date.now().toString(36) + Math.floor(Math.random()*1000).toString(36);
  let o;
  if(kind === 'shelf'){ const sp = farmFindSpot(7, 3, false); o = {id:id, type:'shelf', x:sp.x, y:sp.y, w:7, d:3, levels:3, level:0}; }
  else if(kind === 'bench'){ const sp = farmFindSpot(7, 3, false); o = {id:id, type:'bench', x:sp.x, y:sp.y, w:7, d:3, level:0}; }
  else if(kind === 'text'){ o = {id:id, type:'text', x:1, y:Math.max(0, FARM_D - 2), text:t('farm_text'), size:2, color:'#e6edf3', bold:true, level:0}; }
  else if(kind === 'wall'){ const X = model === 'x'; o = {id:id, type:'wall', x:X ? 0 : Math.round(FARM_W/2), y:X ? Math.round(FARM_D/2) : 0, orient:model, len:X ? Math.max(4, FARM_W - 2) : Math.max(4, FARM_D - 2), h:290, door:true, level:0}; }
  else if(kind === 'room'){ o = farmNewRoom(model, id); }
  else {
    const m = kind === 'printer' ? FARM_MODELS[model] : FARM_AMS_MODELS[model], sp = farmFindSpot(m.w, m.d, true);
    o = {id:id, type:kind, x:sp.x, y:sp.y, level:0, model:model, printer_id:''};
    if(kind === 'ams') o.ams_unit = 0;
  }
  FARM.layout.objects.push(o); FARM.sel = id; farmRedraw(); farmRenderSide(); farmSave();
}
function farmDelete(){
  FARM.layout.objects = FARM.layout.objects.filter(o => o.id !== FARM.sel); FARM.sel = null;
  farmRedraw(); farmRenderSide(); farmSave();
}
function farmDeleteMulti(){
  const del = new Set(FARM.multi); FARM.layout.objects = FARM.layout.objects.filter(o => !del.has(o.id)); FARM.multi = []; FARM.sel = null;
  farmRedraw(); farmRenderSide(); farmSave();
}
function farmClear(){
  if(!confirm(t('farm_clear_confirm'))) return;
  FARM.layout.objects = []; FARM.sel = null; farmRedraw(); farmRenderSide(); farmSave();
}
function farmSetProp(k, v){
  const o = farmObj(FARM.sel); if(!o) return;
  if(['x','y','w','d','levels','level','ams_unit','len','h','size'].includes(k)) v = parseInt(v, 10) || 0;
  if(k === 'size') v = Math.max(1, Math.min(5, v)); if(k === 'text'){ v = String(v).trim().slice(0, 60) || 'Text'; }
  if(k === 'len') v = Math.max(1, Math.min(60, v)); if(k === 'h') v = Math.max(50, Math.min(290, v));
  if(k === 'w') v = Math.max(1, Math.min(20, v)); if(k === 'd') v = Math.max(1, Math.min(12, v)); if(k === 'levels') v = Math.max(1, Math.min(5, v));
  o[k] = v;
  if(k === 'level' && o.type === 'ams') o.manual_level = true;
  if(k === 'model' && o.type === 'printer'){ const pr = FARM.printers.find(p => p.id === o.printer_id); if(pr && FARM_MODELS[v] && !farmBrandTypes(FARM_MODELS[v].brand).includes(pr.type)) o.printer_id = ''; }
  farmClamp(o); farmRedraw(); farmRenderSide(); farmSave();
}
function farmHasDevices(){ return FARM.layout.objects.some(o => o.type === 'printer' || o.type === 'ams'); }
function farmToggleEdit(){ FARM.edit = !FARM.edit; FARM.sel = null; FARM.multi = []; if(FARM.edit) FARM.mode = farmHasDevices() ? 'dev' : 'build'; farmRenderAll(); }
function farmSetMode(m){ FARM.mode = m; FARM.sel = null; FARM.multi = []; farmRedraw(); farmRenderSide(); }
function farmIsFurn(o){ return !!o && (o.type === 'shelf' || o.type === 'bench' || o.type === 'wall' || o.type === 'text'); }
// Dinge, die auf einem Moebelstueck stehen (werden beim Verschieben des Regals mitgenommen)
function farmCarried(f){ return farmIsFurn(f) ? FARM.layout.objects.filter(i => (i.type === 'printer' || i.type === 'ams') && (farmSupportOf(i) || {}).id === f.id) : []; }
function farmCarryMove(f, items, dx, dy){ items.forEach(c => { c.o.x = c.ox + dx; c.o.y = c.oy + dy; farmClamp(c.o); }); }
function farmDup(){
  const o = FARM.sel && farmObj(FARM.sel); if(!farmIsFurn(o)) return;
  const id = 'f' + Date.now().toString(36) + Math.floor(Math.random()*1000).toString(36);
  if(o.type === 'text'){ const c = {id:id, type:'text', x:o.x, y:Math.min(FARM_MAXD - 1, o.y + 1), text:o.text, size:o.size, color:o.color, bold:o.bold, level:0}; farmClamp(c); FARM.layout.objects.push(c); FARM.sel = id; farmRedraw(); farmRenderSide(); farmSave(); return; }
  if(o.type === 'wall'){ const c = {id:id, type:'wall', x:Math.min(FARM_MAXW - 1, o.x + 2), y:o.y, orient:o.orient, len:o.len, h:o.h, door:o.door, level:0}; farmClamp(c); FARM.layout.objects.push(c); FARM.sel = id; farmRedraw(); farmRenderSide(); farmSave(); return; }
  const sp = farmFindSpot(o.w, o.d, false);
  const c = {id:id, type:o.type, x:sp.x, y:sp.y, w:o.w, d:o.d, level:0}; if(o.type === 'shelf'){ c.levels = o.levels || 3; if(Array.isArray(o.bz)) c.bz = o.bz.slice(); }
  FARM.layout.objects.push(c); FARM.sel = id; farmRedraw(); farmRenderSide(); farmSave();
}
function farmToggleGrid(v){ FARM.grid = !!v; farmRedraw(); }
function farmRenderSide(){
  const box = document.getElementById('farmSide'); if(!box) return;
  if(!FARM.edit){ box.style.display = 'none'; return; }
  box.style.display = 'block';
  const btn = (kind, model, label) => '<button class="btn-mini" onclick="farmAdd(\'' + kind + '\',\'' + model + '\')">+ ' + matEsc(label) + '</button> ';
  const build = FARM.mode === 'build', nF = FARM.layout.objects.filter(farmIsFurn).length;
  let h = '<div class="farm-modes"><button class="mt-tab' + (build ? ' on' : '') + '" onclick="farmSetMode(\'build\')">1 &middot; ' + matEsc(t('farm_mode_build')) + '</button><button class="mt-tab' + (build ? '' : ' on') + '" onclick="farmSetMode(\'dev\')">2 &middot; ' + matEsc(t('farm_mode_dev')) + '</button></div>';
  h += '<div class="dim" style="margin:6px 0 8px;font-size:11.5px">' + matEsc(t(build ? 'farm_build_hint' : 'farm_dev_hint')) + (!build && !nF ? ' ' + matEsc(t('farm_dev_nofurn')) : '') + '</div>';
  h += '<h3>' + matEsc(t('farm_add')) + '</h3>';
  if(build) h += '<div class="farm-pal"><b>' + matEsc(t('farm_furniture')) + '</b><br>' + btn('shelf','', t('farm_shelf')) + btn('bench','', t('farm_bench')) + btn('wall','y', t('farm_wall') + ' |') + btn('wall','x', t('farm_wall') + ' —') + btn('text','', t('farm_text')) + '</div>';
  else h += FARM_BRANDS.map(b => '<div class="farm-pal"><b>' + matEsc(b[1]) + '</b><br>' + Object.keys(FARM_MODELS).filter(k => FARM_MODELS[k].brand === b[0]).map(k => btn('printer', k, FARM_MODELS[k].name.replace(/^(Bambu Lab|UltiMaker|Ultimaker|Creality|Snapmaker|Anycubic|Elegoo|QIDI|MakerBot|Flashforge|Prusa|Formlabs|Phrozen|Asiga) /, '').replace(' (Maße geschätzt)', '*'))).join('') + '</div>').join('');
  if(!build) h += '<div class="dim" style="font-size:11px;margin-bottom:6px">* ' + matEsc(t('farm_est_dims')) + '</div>'
    + '<div class="farm-pal"><b>AMS</b><br>' + Object.keys(FARM_AMS_MODELS).map(k => btn('ams', k, FARM_AMS_MODELS[k].name)).join('') + '</div>'
    + '<div class="farm-pal"><b>' + matEsc(t('farm_room')) + '</b><br>' + ['fan','sensor','camera','lamp'].map(k => btn('room', k, t('farm_' + k))).join('') + '</div>';
  h += '<h3>' + matEsc(t('farm_sel')) + '</h3>';
  const o = FARM.sel && farmObj(FARM.sel);
  if(FARM.multi.length > 1) h += '<div class="farm-props"><div><b>' + matEsc(t('farm_multi_sel', {n:FARM.multi.length})) + '</b></div><div class="dim" style="font-size:11px">' + matEsc(t('farm_multi_hint')) + '</div><div style="margin-top:10px"><button class="btn-mini danger" onclick="farmDeleteMulti()">' + matEsc(t('farm_delete')) + '</button></div></div>';
  else if(!o) h += '<div class="dim">' + matEsc(t('farm_none_sel')) + '</div>';
  else {
    const num = (k, lab, min, max) => '<label>' + matEsc(t(lab)) + '</label><input type="number" min="' + min + '" max="' + max + '" value="' + (o[k] == null ? 0 : o[k]) + '" onchange="farmSetProp(\'' + k + '\',this.value)">';
    h += '<div class="farm-props">';
    if(o.type === 'text'){
      h += '<div><b>' + matEsc(t('farm_text')) + '</b></div><label>' + matEsc(t('farm_text_val')) + '</label><input type="text" maxlength="60" value="' + matEsc(o.text || '') + '" onchange="farmSetProp(\'text\',this.value)">'
        + num('size','farm_text_size',1,5) + '<label>' + matEsc(t('farm_text_col')) + '</label><input type="color" value="' + (o.color || '#e6edf3') + '" onchange="farmSetProp(\'color\',this.value)">'
        + '<label class="mt-chk"><input type="checkbox"' + (o.bold ? ' checked' : '') + ' onchange="farmSetProp(\'bold\',this.checked)"> ' + matEsc(t('farm_text_bold')) + '</label>';
    }
    if(o.type === 'wall'){
      h += '<div><b>' + matEsc(t('farm_wall')) + '</b></div><label>' + matEsc(t('farm_wall_orient')) + '</label><select onchange="farmSetProp(\'orient\',this.value)"><option value="x"' + (o.orient !== 'y' ? ' selected' : '') + '>' + matEsc(t('farm_wall_ox')) + '</option><option value="y"' + (o.orient === 'y' ? ' selected' : '') + '>' + matEsc(t('farm_wall_oy')) + '</option></select>'
        + num('len','farm_wall_len',1,60) + num('h','farm_wall_h',50,290)
        + '<label class="mt-chk"><input type="checkbox"' + (o.door ? ' checked' : '') + ' onchange="farmSetProp(\'door\',this.checked)"> ' + matEsc(t('farm_wall_door')) + '</label>';
    }
    if(o.type === 'shelf' || o.type === 'bench'){
      h += '<div><b>' + matEsc(t(o.type === 'shelf' ? 'farm_shelf' : 'farm_bench')) + '</b></div>' + num('w','farm_w',1,20) + num('d','farm_d',1,12);
      if(o.type === 'shelf'){
        h += num('levels','farm_levels',1,5);
        for(let k = 0; k < (o.levels || 3); k++) h += '<label>' + matEsc(t('farm_board_h', {n:k + 1})) + '</label><input type="number" min="0" max="270" step="5" value="' + farmBoardZ(o, k) + '" onchange="farmSetBoard(' + k + ',this.value)">';
        h += '<div class="dim" style="font-size:11px;margin-top:4px">' + matEsc(t('farm_board_hint')) + '</div>';
      }
    } else if(o.type === 'printer'){
      const list = Object.keys(FARM_MODELS);
      h += '<label>' + matEsc(t('farm_model')) + '</label><select onchange="farmSetProp(\'model\',this.value)">' + list.map(k => '<option value="' + k + '"' + (k === o.model ? ' selected' : '') + '>' + matEsc(FARM_MODELS[k].name) + '</option>').join('') + '</select>';
      const bts = farmBrandTypes(FARM_MODELS[o.model].brand), cands = FARM.printers.filter(p => bts.includes(p.type));
      h += '<label>' + matEsc(t('farm_real')) + '</label><select onchange="farmSetProp(\'printer_id\',this.value)"><option value="">' + matEsc(t('farm_unassigned')) + '</option>'
        + cands.map(p => '<option value="' + matEsc(p.id) + '"' + (p.id === o.printer_id ? ' selected' : '') + '>' + matEsc(p.name) + (FARM.layout.objects.some(x => x.type === 'printer' && x.id !== o.id && x.printer_id === p.id) ? ' ✓' : '') + '</option>').join('') + '</select>';
    } else if(o.type === 'room'){
      h += farmRoomProps(o);
    } else {
      h += '<label>' + matEsc(t('farm_model')) + '</label><select onchange="farmSetProp(\'model\',this.value)">' + Object.keys(FARM_AMS_MODELS).map(k => '<option value="' + k + '"' + (k === o.model ? ' selected' : '') + '>' + matEsc(FARM_AMS_MODELS[k].name) + '</option>').join('') + '</select>';
      h += '<label>' + matEsc(t('farm_ams_printer')) + '</label><select onchange="farmSetProp(\'printer_id\',this.value)"><option value="">' + matEsc(t('farm_unassigned')) + '</option>'
        + FARM.printers.filter(p => p.type === 'bambu').map(p => '<option value="' + matEsc(p.id) + '"' + (p.id === o.printer_id ? ' selected' : '') + '>' + matEsc(p.name) + '</option>').join('') + '</select>';
      h += '<label>' + matEsc(t('farm_ams_unit')) + '</label><select onchange="farmSetProp(\'ams_unit\',this.value)">' + [0,1,2,3].map(n => '<option value="' + n + '"' + (n === (o.ams_unit || 0) ? ' selected' : '') + '>' + (n + 1) + '</option>').join('') + '</select>';
    }
    if(o.type === 'printer' || o.type === 'ams'){
      const sp = farmSupportOf(o);
      if(sp && sp.type === 'shelf'){
        if(o.type === 'ams') h += '<div class="dim" style="font-size:11px;margin:6px 0 2px">' + matEsc(t('farm_ams_hint')) + '</div>';
        h += '<label>' + matEsc(t('farm_level')) + '</label><select onchange="farmSetProp(\'level\',this.value)">' + Array.from({length:sp.levels || 3}, (_, k) => '<option value="' + k + '"' + (k === (o.level || 0) ? ' selected' : '') + '>' + (k + 1) + '</option>').join('') + '</select>';
      }
    }
    h += '<div style="margin-top:10px">' + (farmIsFurn(o) ? '<button class="btn-mini" onclick="farmDup()">' + matEsc(t('farm_dup')) + '</button> ' : '') + '<button class="btn-mini danger" onclick="farmDelete()">' + matEsc(t('farm_delete')) + '</button></div></div>';
  }
  h += '<h3>' + matEsc(t('farm_workshop')) + '</h3><label class="mt-chk"><input type="checkbox"' + (FARM.grid ? ' checked' : '') + ' onchange="farmToggleGrid(this.checked)"> ' + matEsc(t('farm_grid')) + '</label><div style="margin-top:8px"><button class="btn-mini danger" onclick="farmClear()">' + matEsc(t('farm_clear')) + '</button></div>';
  h += '<div class="dim" style="margin-top:12px;font-size:11px">' + matEsc(t('farm_help')) + ' ' + matEsc(t('farm_help2')) + '</div>';
  box.innerHTML = h;
}
function farmFit(){
  const sc = document.getElementById('farmScroll'); if(!sc) return;
  const top = sc.getBoundingClientRect().top + (window.scrollY || 0);
  document.documentElement.style.setProperty('--farmH', Math.max(420, Math.floor(window.innerHeight - top - 40)) + 'px');
}
if(!window.__farmFitBound){ window.__farmFitBound = true; window.addEventListener('resize', () => { if(document.getElementById('farmScroll')) farmFit(); }); }
function farmDownload(blob, name){
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1500);
}
// Statische SVG-Datei der Werkstatt (ohne Bearbeitungs-Elemente, mit Druckernamen, Stil eingebettet)
function farmExportSvg(scale){
  const se = FARM.edit, ss = FARM.sel, sz = FARM.zoom;
  FARM.edit = false; FARM.sel = null; FARM.zoom = 1;
  let svg; try{ svg = farmSceneSvg(); } finally { FARM.edit = se; FARM.sel = ss; FARM.zoom = sz; }
  const vb = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/), vw = parseFloat(vb[1]), vh = parseFloat(vb[2]);
  let css = '';
  for(const sh of document.styleSheets){
    let rules; try{ rules = sh.cssRules; }catch(e){ continue; }
    for(const r of rules){ const tx = r.cssText || ''; if(/\.pf-|farmSvg|pfMove|pfBlink|pfBreath|pfSpin|pfAir/.test(tx)) css += tx + '\n'; }
  }
  css = css.replace(/var\(--sans\)/g, 'Arial, Helvetica, sans-serif') + '.pf-label{opacity:1 !important}';
  svg = svg.replace(/^<svg id="farmSvg"[^>]*? viewBox/, '<svg xmlns="http://www.w3.org/2000/svg" font-family="Arial, Helvetica, sans-serif" id="farmSvg" width="' + Math.round(vw*scale) + '" height="' + Math.round(vh*scale) + '" viewBox');
  svg = svg.replace('<g transform', '<style>' + css.replace(/</g, '&lt;') + '</style><rect x="0" y="0" width="' + vw + '" height="' + vh + '" fill="#0c1015"/><g transform');
  return {svg:svg, w:Math.round(vw*scale), h:Math.round(vh*scale)};
}
function farmExport(kind){
  const stamp = new Date().toISOString().slice(0, 10), e = farmExportSvg(kind === 'svg' ? 1 : 2.5);
  if(kind === 'svg'){ farmDownload(new Blob([e.svg], {type:'image/svg+xml'}), 'Werkstatt-' + stamp + '.svg'); return; }
  const url = URL.createObjectURL(new Blob([e.svg], {type:'image/svg+xml;charset=utf-8'})), img = new Image();
  img.onload = () => {
    const cv = document.createElement('canvas'); cv.width = e.w; cv.height = e.h;
    const cx = cv.getContext('2d'); cx.drawImage(img, 0, 0, e.w, e.h); URL.revokeObjectURL(url);
    cv.toBlob(b => { if(b) farmDownload(b, 'Werkstatt-' + stamp + '.png'); }, 'image/png');
  };
  img.onerror = () => { URL.revokeObjectURL(url); };
  img.src = url;
}
function farmZoomBy(d){ FARM.zoom = Math.max(1, Math.min(4, Math.round((FARM.zoom + d)*4)/4)); farmRedraw(); const z = document.getElementById('farmZoomLbl'); if(z) z.textContent = Math.round(FARM.zoom*100) + ' %'; }
function farmRenderAll(){
  const box = document.getElementById('farmPanel'); if(!box) return;
  box.innerHTML = '<div class="mt-tabs"><span style="font-weight:700">' + matEsc(t('tab_farm')) + '</span><span style="flex:1"></span>'
    + '<span class="farm-zoom" title="' + matEsc(t('farm_export')) + '">' + matEsc(t('farm_export')) + ': <button class="btn-mini" onclick="farmExport(\'png\')">PNG</button> <button class="btn-mini" onclick="farmExport(\'svg\')">SVG</button></span> '
    + '<span class="farm-zoom" title="' + matEsc(t('farm_zoom')) + '"><button class="btn-mini" onclick="farmZoomBy(-0.5)">&minus;</button> <span id="farmZoomLbl">' + Math.round(FARM.zoom*100) + ' %</span> <button class="btn-mini" onclick="farmZoomBy(0.5)">+</button></span> '
    + '<button class="btn' + (FARM.edit ? '' : ' btn-ghost') + '" onclick="farmToggleEdit()">' + (FARM.edit ? '&#10003; ' + matEsc(t('mat_done')) : '&#9881; ' + matEsc(t('farm_settings'))) + '</button></div>'
    + '<div class="farm-layout"><div id="farmSide" class="farm-side"></div><div id="farmWrap" class="farm-wrap"><div id="farmScroll" class="farm-scroll"><div id="farmScene"></div></div><div id="farmTip" class="farm-tip"></div></div></div>';
  const wrap = document.getElementById('farmWrap');
  wrap.onpointerdown = farmDown; wrap.onpointermove = farmMove; wrap.onclick = farmClick; wrap.ondragover = farmDragOver; wrap.ondragleave = farmDragLeave; wrap.ondrop = farmDrop; wrap.onmouseleave = () => { const tp = document.getElementById('farmTip'); if(tp) farmTipHide(tp); };
  farmFit(); farmRedraw(); farmRenderSide();
}
async function farmPoll(){
  try{
    const list = await fetch('/api/status').then(r => r.json());
    FARM.status = {}; list.forEach(p => { FARM.status[p.id] = p; });
    FARM.printers = list.map(p => ({id:p.id, name:p.name, type:p.type || 'bambu'}));
    if(FARM.layout.objects.some(o => o.type === 'room') || FARM.edit){
      try{
        const tps = new Set(); FARM.layout.objects.forEach(o => { if(o.type === 'room') [o.topic, o.topic2].forEach(x => { if(x) tps.add(x); }); });
        const q = Array.from(tps).map(x => 't=' + encodeURIComponent(x)).concat(FARM.edit ? ['disc=1'] : []).join('&');
        const sg = await fetch('/api/farm/signals' + (q ? '?' + q : '')).then(r => r.json());
        FARM.sig2.extras = sg.extras || []; FARM.sig2.cameras = sg.cameras || []; if(sg.topics) FARM.sig2.topics = sg.topics;
        FARM.vals = sg.values || {}; FARM.hist = sg.hist || {};
      }catch(e){ /* Signale optional */ }
    }
    farmRefreshDynamic();
    if(FARM.edit && !FARM.drag && !document.activeElement.closest('#farmSide')) farmRenderSide();
  }catch(e){ /* naechster Versuch */ }
}
async function openFarm(){
  document.getElementById('operatorControls').style.display = 'none';
  document.getElementById('printerList').style.display = 'none';
  document.getElementById('farmbotPanel').style.display = 'none';
  document.getElementById('materialPanel').style.display = 'none';
  document.getElementById('farmPanel').style.display = 'block';
  document.getElementById('tabPrinters').classList.remove('on');
  document.getElementById('tabMaterial').classList.remove('on');
  document.getElementById('tabFarm').classList.add('on');
  if(!FARM.loaded){
    try{ FARM.layout = await fetch('/api/farm/layout').then(r => r.json()); FARM.loaded = true; }catch(e){}
    if(!FARM.layout || !Array.isArray(FARM.layout.objects)) FARM.layout = {objects:[]};
    FARM.layout.objects.forEach(farmClamp);
  }
  await farmPoll();
  farmRenderAll();
  clearInterval(FARM.timer); FARM.timer = setInterval(farmPoll, 3000);
}
function closeFarm(){
  clearInterval(FARM.timer); FARM.timer = null;
  document.getElementById('farmPanel').style.display = 'none';
  document.getElementById('tabFarm').classList.remove('on');
  document.getElementById('operatorControls').style.display = 'flex';
  document.getElementById('tabPrinters').classList.add('on');
  document.getElementById('printerList').style.display = '';
  document.getElementById('farmbotPanel').style.display = '';
  refresh();
}
document.addEventListener('keydown', farmKey);
document.addEventListener('pointerup', farmUp);
