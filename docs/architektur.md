# Aufbau des Programms

```
app.py                      Start; laedt beim Update von 3.x das Paket nach
ftps_upload_helper.py       eigenstaendiger FTPS-Upload (eigene Programmdatei)
brume2/install.sh           Installation, Update, Sicherung, Wiederherstellung auf dem Brume 2
drucker_dashboard/
  server.py, state.py       Start des Webservers, gemeinsame DashboardApp-Instanz
  config.py, paths.py       config.json und Speicherorte
  printers/                 je Hersteller eine Verbindung; bambu/ fuer MQTT, FTPS, Druck
  integrations/             zweiter MQTT-Broker, PreFormServer
  stores/                   Verlauf, Warteschlangen, Standardteile
  inventory/                Material, Ersatzteile, Wartung, Farm
  dashboard/                Ablauflogik (DashboardApp, nach Themen in Mixins)
  web/                      Flask-Blueprints, templates/, static/ (css, js, i18n)
  power.py                  Netzschalter
  backup.py                 Konfiguration und Daten als Zip (neue Datendateien hier eintragen)
  restore.py                Zip pruefen und beim naechsten Start einspielen
  updater.py                Programm-Update
  resources/                Materialdatenbank und Teilebilder
tests/                      pytest mit nachgebauten Druckern und MQTT-Broker
```

Kosten: `costs.py` (Berechnung aus der Druckdatei, Preise in `resources/material_prices.json`), `dashboard/costs.py`, `web/costs.py`, `static/js/19-costs.js`.

**Abhaengigkeiten:** `web` → `dashboard` → `printers` / `stores` / `inventory` → `config`, `paths`, `constants`.

**Oberflaeche:** Die Dateien in `web/static/js/` werden in Namensreihenfolge zu einem Skript zusammengefuegt
(`web/assets.py`); neue Dateien bekommen eine passende Nummer. Texte stehen in `web/static/i18n/`, alle sieben
Sprachen muessen dieselben Schluessel haben.

**Daten** liegen neben `app.py` bzw. der Programmdatei, nicht im Paket. Formate aendern heisst: alte Daten weiter lesen koennen.

**Wichtig:** Bambu-FTPS- und MQTT-Besonderheiten in `printers/bambu/` nicht ohne Test an echter Hardware aendern
(siehe [historie.md](historie.md)).
