#!/bin/sh
# Drucker-Dashboard auf einem GL.iNet Brume 2 (OpenWrt) installieren, aktualisieren, sichern.
#
#   sh install.sh                       installieren bzw. aktualisieren (mit Sicherung und Rueckspielen)
#   sh install.sh sichern               nur eine Sicherung anlegen
#   sh install.sh liste                 vorhandene Sicherungen anzeigen
#   sh install.sh wiederherstellen      Daten aus der neuesten Sicherung zurueckspielen
#   sh install.sh wiederherstellen ORDNER   ... aus einer bestimmten Sicherung
#
# Optional ueber Umgebungsvariablen:
#   ZIEL=/pfad         Programmordner (sonst automatisch gesucht, neu: /root/drucker-dashboard)
#   QUELLE=/pfad       neue Version aus diesem Ordner statt von GitHub
#   OFFLINE=1          nichts aus dem Internet nachinstallieren (setzt update.sh)
#   SICHERUNGEN=/pfad  Ablage der Sicherungen (Standard: /root/drucker-dashboard-sicherungen)
#   ERZWINGEN=1        auch eine aeltere Version installieren
#
# Das Skript aendert nur das Drucker-Dashboard: seinen Programmordner, seinen Autostart-Eintrag
# und den Befehl dashboard-update.
set -eu
umask 077   # Sicherungen enthalten Zugangscodes

REPO="Scorch1262/BambuLab-MQTT-Dashboard-MK6"
ZWEIG="${ZWEIG:-main}"
ZIEL="${ZIEL:-}"
QUELLE="${QUELLE:-}"
SICHERUNGEN="${SICHERUNGEN:-/root/drucker-dashboard-sicherungen}"
DIENSTE="${DIENSTE:-/etc/init.d}"
PYTHON="${PYTHON:-python3}"
ERZWINGEN="${ERZWINGEN:-0}"
OFFLINE="${OFFLINE:-0}"
BEFEHLE="${BEFEHLE:-/usr/bin}"   # hier entsteht der Befehl dashboard-update

PROGRAMM="app.py ftps_upload_helper.py drucker_dashboard config.example.json brume2"
DRUCKORDNER="print_history print_queue farmbot_queue standard_parts"

TMPD=""
DIENST=""
SICHERUNG=""
PHASE=""   # steuert, was beim Abbruch zurueckgenommen wird

info()    { echo "[Drucker-Dashboard] $*"; }
fehler()  { echo "[Drucker-Dashboard] FEHLER: $*" >&2; exit 1; }

aufraeumen() {
    code=$?
    set +e
    trap - EXIT
    if [ "$code" -ne 0 ]; then
        case "$PHASE" in
            gestoppt)
                info "Abbruch - das Dashboard wird unveraendert wieder gestartet."
                dienst start ;;
            rueckspielen)
                info "Abbruch - der Stand von vorher wird wieder eingespielt."
                daten_zurueck "$SICHERUNG"
                dienst start ;;
            installiert)
                info "Abbruch - die vorherige Version wird wiederhergestellt."
                dienst stop
                programm_entfernen
                tar -xzf "$SICHERUNG/programm.tar.gz" -C "$ZIEL"
                daten_zurueck "$SICHERUNG"
                dienst start
                info "Vorherige Version ist wieder aktiv. Sicherung: $SICHERUNG" ;;
        esac
    fi
    [ -n "$TMPD" ] && rm -rf "$TMPD"
    exit "$code"
}
trap aufraeumen EXIT
trap 'exit 1' INT TERM HUP

# ---------------------------------------------------------------- Installation finden
ist_dashboard() { [ -f "$1/app.py" ] && [ -f "$1/ftps_upload_helper.py" ]; }

# Alle Ordner, die ein Autostart-Eintrag nennt, der app.py startet - auch
# ueber Variablen wie DIR=/root/drucker-dashboard und $DIR/app.py
dienst_ordner() {
    zeilen=$(sed '/^[[:space:]]*#/d' "$1" 2>/dev/null)
    case "$zeilen" in
        *app.py*) printf '%s\n' "$zeilen" | grep -o "/[^ \"';=:]*" | sed 's|/app\.py$||; s|/$||' ;;
    esac
}

ziel_finden() {
    ZIEL="${ZIEL%/}"
    if [ -z "$ZIEL" ]; then
        gefunden=""
        # 1. ueber den Autostart-Eintrag, 2. an den ueblichen Orten
        for datei in "$DIENSTE"/*; do
            [ -f "$datei" ] || continue
            while read -r ordner; do
                [ -n "$ordner" ] && ist_dashboard "$ordner" && gefunden="$gefunden $ordner"
            done <<EOF
$(dienst_ordner "$datei")
EOF
        done
        if [ -z "$gefunden" ]; then
            for ordner in /root/drucker-dashboard /root/BambuLab-MQTT-Dashboard-MK6 /opt/drucker-dashboard; do
                ist_dashboard "$ordner" && gefunden="$gefunden $ordner"
            done
        fi
        # shellcheck disable=SC2086
        gefunden=$(printf '%s\n' $gefunden | sort -u)
        if [ "$(printf '%s\n' "$gefunden" | grep -c .)" -gt 1 ]; then
            echo "$gefunden" >&2
            fehler "Mehrere Installationen gefunden. Bitte angeben: ZIEL=/pfad sh install.sh"
        fi
        ZIEL="${gefunden:-/root/drucker-dashboard}"
    fi
    DIENST=""
    for datei in "$DIENSTE"/*; do
        if [ -f "$datei" ] && dienst_ordner "$datei" | grep -qxF "$ZIEL"; then
            DIENST="$datei"
            break
        fi
    done
}

version_von() {
    sed -n 's/^APP_VERSION *= *"\([0-9.]*\)".*/\1/p' "$1/app.py" 2>/dev/null | head -n 1
}

# ---------------------------------------------------------------- Dienst
laeuft_noch() {
    for p in /proc/[0-9]*; do
        [ -r "$p/cmdline" ] || continue
        zeile=$(tr '\000' ' ' < "$p/cmdline" 2>/dev/null) || continue
        case "$zeile" in
            *python*app.py*) ;;
            *) continue ;;
        esac
        case "$zeile" in
            *"$ZIEL/app.py"*) return 0 ;;
        esac
        [ "$(readlink "$p/cwd" 2>/dev/null)" = "$ZIEL" ] && return 0
    done
    return 1
}

dienst() {
    [ -n "$DIENST" ] || return 0
    sh_befehl="$DIENST"
    [ -x "$sh_befehl" ] || chmod +x "$sh_befehl"
    "$sh_befehl" "$1"
}

anhalten() {
    info "Dashboard wird angehalten ..."
    dienst stop || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        laeuft_noch || return 0
        sleep 1
    done
    fehler "Das Dashboard laeuft noch (von Hand gestartet?). Bitte beenden und das Skript neu starten."
}

# ---------------------------------------------------------------- Sichern und zurueckspielen
speicherort() {
    # Frei gewaehlter Speicherort der Druckdateien aus der config.json (leer = Programmordner)
    [ -f "$1" ] || return 0
    "$PYTHON" -c 'import json,sys; print((json.load(open(sys.argv[1], encoding="utf-8")).get("storage_dir") or "").strip())' "$1"
}

ist_programm() {
    case "$1" in
        app.py|ftps_upload_helper.py|drucker_dashboard|config.example.json|brume2) return 0 ;;
    esac
    return 1
}

ist_entbehrlich() {
    # grosse Zusatzprogramme bleiben bei einem Update ohnehin liegen; *.bak sind alte Programmstaende
    case "$1" in
        ffmpeg|ffprobe|PreFormServer*|__pycache__|.pytest_cache|.ruff_cache|*.bak|drucker_dashboard.new) return 0 ;;
        vor_wiederherstellung|.wiederherstellung_neu) return 0 ;;
    esac
    return 1
}

sichern() {
    alt=$(version_von "$ZIEL")
    SICHERUNG="$SICHERUNGEN/$(date +%Y%m%d-%H%M%S)-v${alt:-unbekannt}"
    nr=1
    while [ -e "$SICHERUNG" ]; do
        nr=$((nr + 1))
        SICHERUNG="${SICHERUNG%_*}_$nr"
    done
    mkdir -p "$SICHERUNG"
    extern=$(speicherort "$ZIEL/config.json") || fehler "config.json ist nicht lesbar - bitte zuerst pruefen."
    [ "$extern" = "$ZIEL" ] && extern=""

    brauche=$(du -sk "$ZIEL" | awk '{print $1}')
    if [ -n "$extern" ]; then
        [ -d "$extern" ] || fehler "Speicherort der Druckdateien nicht erreichbar: $extern (USB-Stick eingesteckt?)"
        for o in $DRUCKORDNER; do
            [ -d "$extern/$o" ] && brauche=$((brauche + $(du -sk "$extern/$o" | awk '{print $1}')))
        done
    fi
    frei=$(df -Pk "$SICHERUNGEN" | awk 'NR==2 {print $4}')
    [ "$frei" -gt $((brauche + 10240)) ] ||
        fehler "Zu wenig Platz fuer die Sicherung (${frei} kB frei, bis zu ${brauche} kB noetig). Anderen Ort mit SICHERUNGEN=/pfad angeben."

    info "Sicherung wird angelegt: $SICHERUNG"
    cd "$ZIEL"
    # Daten: alles im Programmordner, was nicht zum Programm gehoert
    set --
    for e in * .[!.]*; do
        [ -e "$e" ] || continue
        ist_programm "$e" && continue
        ist_entbehrlich "$e" && continue
        set -- "$@" "./$e"
    done
    if [ $# -gt 0 ]; then
        tar -czf "$SICHERUNG/daten.tar.gz" "$@"
        tar -tzf "$SICHERUNG/daten.tar.gz" >/dev/null
    fi
    set --
    for e in $PROGRAMM; do
        [ -e "$e" ] && set -- "$@" "./$e"
    done
    tar -czf "$SICHERUNG/programm.tar.gz" "$@"
    tar -tzf "$SICHERUNG/programm.tar.gz" >/dev/null
    if [ -n "$extern" ]; then
        cd "$extern"
        set --
        for o in $DRUCKORDNER; do
            [ -d "$o" ] && set -- "$@" "./$o"
        done
        if [ $# -gt 0 ]; then
            tar -czf "$SICHERUNG/extern.tar.gz" "$@"
            tar -tzf "$SICHERUNG/extern.tar.gz" >/dev/null
            printf '%s\n' "$extern" > "$SICHERUNG/speicherort.txt"
        fi
    fi
    cd /
    printf 'Version: %s\nOrdner: %s\nDatum: %s\n' "${alt:-unbekannt}" "$ZIEL" "$(date)" > "$SICHERUNG/info.txt"
}

daten_zurueck() {
    if [ -f "$1/daten.tar.gz" ]; then
        tar -xzf "$1/daten.tar.gz" -C "$ZIEL"
    fi
    if [ -f "$1/extern.tar.gz" ]; then
        ort=$(cat "$1/speicherort.txt")
        mkdir -p "$ort"
        tar -xzf "$1/extern.tar.gz" -C "$ort"
    fi
}

neueste_sicherung() {
    ls -1d "$SICHERUNGEN"/*/ 2>/dev/null | sort | tail -n 1 | sed 's:/$::'
}

# ---------------------------------------------------------------- Neue Version und Voraussetzungen
nur_mit_internet() {
    [ "$OFFLINE" != 1 ] || fehler "$1 fehlt und kann offline nicht installiert werden - es wurde nichts geaendert."
}

python_pruefen() {
    if ! command -v "$PYTHON" >/dev/null 2>&1; then
        nur_mit_internet "python3"
        command -v opkg >/dev/null 2>&1 || fehler "python3 fehlt."
        info "Python wird installiert ..."
        opkg update
        opkg install python3 python3-pip
    fi
    "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 9))' || fehler "Python 3.9 oder neuer ist noetig."
    if ! "$PYTHON" -c 'import flask, paho.mqtt.client' 2>/dev/null; then
        nur_mit_internet "flask/paho-mqtt"
        if ! "$PYTHON" -m pip --version >/dev/null 2>&1 && command -v opkg >/dev/null 2>&1; then
            opkg update
            opkg install python3-pip
        fi
        info "flask und paho-mqtt werden installiert ..."
        "$PYTHON" -m pip install flask paho-mqtt
        "$PYTHON" -c 'import flask, paho.mqtt.client' || fehler "flask/paho-mqtt konnten nicht installiert werden."
    fi
}

laden() {
    if command -v wget >/dev/null 2>&1; then
        wget -q -O "$2" "$1"
    else
        curl -fsSL -o "$2" "$1"
    fi
}

quelle_holen() {
    if [ -z "$QUELLE" ]; then
        # Liegt das Skript in einer kopierten Version des Projekts, diese verwenden
        oben=$(cd "$(dirname "$0")/.." 2>/dev/null && pwd) || oben=""
        if [ -n "$oben" ] && [ "$oben" != "$ZIEL" ] && [ -f "$oben/app.py" ] && [ -d "$oben/drucker_dashboard" ]; then
            QUELLE="$oben"
        fi
    fi
    if [ -z "$QUELLE" ]; then
        info "Neue Version wird von GitHub geladen ($REPO, Zweig $ZWEIG) ..."
        laden "https://codeload.github.com/$REPO/tar.gz/refs/heads/$ZWEIG" "$TMPD/neu.tar.gz" ||
            fehler "Download fehlgeschlagen. Internetverbindung pruefen oder QUELLE=/ordner angeben."
        mkdir "$TMPD/neu"
        tar -xzf "$TMPD/neu.tar.gz" -C "$TMPD/neu"
        QUELLE=$(echo "$TMPD"/neu/*)
    fi
    [ -f "$QUELLE/app.py" ] && [ -f "$QUELLE/ftps_upload_helper.py" ] && [ -f "$QUELLE/drucker_dashboard/version.py" ] ||
        fehler "In $QUELLE liegt keine vollstaendige Version ab 4.0 (drucker_dashboard fehlt)."
    PYTHONDONTWRITEBYTECODE=1 "$PYTHON" -c '
import os, sys
root = sys.argv[1]
files = [os.path.join(root, "app.py"), os.path.join(root, "ftps_upload_helper.py")]
for base, _, names in os.walk(os.path.join(root, "drucker_dashboard")):
    files += [os.path.join(base, n) for n in names if n.endswith(".py")]
for f in files:
    compile(open(f, "rb").read(), f, "exec")
' "$QUELLE" || fehler "Die neue Version ist fehlerhaft - es wurde nichts geaendert."
}

aelter_als() {
    "$PYTHON" -c 'import sys; v=lambda s: tuple(int(x) for x in s.split(".")); sys.exit(not v(sys.argv[1]) < v(sys.argv[2]))' "$1" "$2"
}

# ---------------------------------------------------------------- Installieren
programm_entfernen() {
    rm -rf "${ZIEL:?}/drucker_dashboard" "${ZIEL:?}/drucker_dashboard.new"
    rm -f "${ZIEL:?}/app.py" "${ZIEL:?}/ftps_upload_helper.py"
}

programm_kopieren() {
    mkdir -p "$ZIEL/brume2"
    programm_entfernen
    cp -R "$QUELLE/drucker_dashboard" "$ZIEL/"
    cp "$QUELLE/app.py" "$QUELLE/ftps_upload_helper.py" "$ZIEL/"
    [ -f "$QUELLE/config.example.json" ] && cp "$QUELLE/config.example.json" "$ZIEL/"
    [ -f "$QUELLE/brume2/install.sh" ] && cp "$QUELLE/brume2/install.sh" "$ZIEL/brume2/"
    [ -f "$QUELLE/brume2/update.sh" ] && cp "$QUELLE/brume2/update.sh" "$ZIEL/brume2/"
    find "$ZIEL/drucker_dashboard" -name __pycache__ -type d -exec rm -rf {} +
}

autostart_anlegen() {
    if [ -z "$DIENST" ]; then
        DIENST="$DIENSTE/drucker-dashboard"
        [ -e "$DIENST" ] && fehler "$DIENST existiert bereits, startet aber nicht $ZIEL/app.py. Bitte pruefen."
        info "Autostart wird eingerichtet: $DIENST"
        cat > "$DIENST" <<EOF
#!/bin/sh /etc/rc.common

START=95
USE_PROCD=1

start_service() {
    procd_open_instance
    procd_set_param command $(command -v "$PYTHON") $ZIEL/app.py
    procd_set_param respawn
    procd_set_param stdout 1
    procd_set_param stderr 1
    procd_close_instance
}
EOF
        chmod 755 "$DIENST"
    fi
    dienst enable
}

port_frei() {
    # sonst wuerde ein fremdes Programm auf dem Port spaeter wie ein erfolgreicher Start aussehen
    "$PYTHON" -c '
import json, socket, sys
try:
    server = json.load(open(sys.argv[1], encoding="utf-8"))["server"]
except Exception:
    server = {}
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    s.bind((server.get("host") or "0.0.0.0", int(server.get("port") or 8000)))
except OSError:
    sys.exit(1)
' "$ZIEL/config.json"
}

erreichbar() {
    "$PYTHON" -c '
import json, sys, time, urllib.request
try:
    server = json.load(open(sys.argv[1], encoding="utf-8"))["server"]
except Exception:
    server = {}
port = int(server.get("port") or 8000)
host = server.get("host") or "0.0.0.0"
host = "127.0.0.1" if host == "0.0.0.0" else host
for _ in range(60):
    try:
        urllib.request.urlopen("http://%s:%d/" % (host, port), timeout=5).read()
        sys.exit(0)
    except Exception:
        time.sleep(1)
sys.exit(1)
' "$ZIEL/config.json"
}

installieren() {
    python_pruefen
    TMPD=$(mktemp -d /tmp/drucker-dashboard.XXXXXX)
    quelle_holen
    neu=$(version_von "$QUELLE")
    [ -n "$neu" ] || fehler "Versionsnummer der neuen Version nicht gefunden."

    if ist_dashboard "$ZIEL"; then
        alt=$(version_von "$ZIEL")
        info "Vorhanden: v${alt:-unbekannt} in $ZIEL - neu: v$neu"
        if [ -n "$alt" ] && [ "$ERZWINGEN" != 1 ] && aelter_als "$neu" "$alt"; then
            fehler "Die Quelle ist aelter als die installierte Version. Mit ERZWINGEN=1 trotzdem installieren."
        fi
        anhalten
        PHASE=gestoppt
        port_frei || fehler "Der Port des Dashboards ist durch ein anderes Programm belegt - es wurde nichts geaendert."
        sichern
        PHASE=installiert
        programm_kopieren
        info "Daten werden wieder eingespielt ..."
        daten_zurueck "$SICHERUNG"
    else
        info "Neuinstallation von v$neu nach $ZIEL"
        mkdir -p "$ZIEL"
        port_frei || fehler "Port 8000 (bzw. der in config.json) ist durch ein anderes Programm belegt."
        programm_kopieren
    fi

    autostart_anlegen
    dienst start
    info "Warte auf den Start ..."
    { erreichbar && sleep 3 && laeuft_noch; } || fehler "v$neu startet nicht richtig (Meldungen: logread | grep -i mk6)."
    PHASE=""
    info "Fertig: v$neu laeuft."
    befehl_anlegen
    [ -n "$SICHERUNG" ] && info "Sicherung: $SICHERUNG (bitte gelegentlich auf den PC kopieren)"
    return 0
}

befehl_anlegen() {
    neu_befehl="$BEFEHLE/dashboard-update"
    [ -f "$ZIEL/brume2/update.sh" ] && [ -d "$BEFEHLE" ] || return 0
    if [ -e "$neu_befehl" ] && ! grep -q '^# drucker-dashboard-update$' "$neu_befehl"; then
        info "Hinweis: $neu_befehl gehoert zu einem anderen Programm und bleibt unveraendert."
        return 0
    fi
    # erst daneben schreiben, dann umbenennen: ein gerade laufender Aufruf bleibt unberuehrt
    { cp "$ZIEL/brume2/update.sh" "$neu_befehl.neu" && chmod 755 "$neu_befehl.neu" && mv "$neu_befehl.neu" "$neu_befehl"; } ||
        { info "Hinweis: $neu_befehl konnte nicht angelegt werden."; return 0; }
    info "Naechstes Offline-Update: ZIP nach /tmp kopieren und 'dashboard-update' aufrufen."
}

# ---------------------------------------------------------------- Befehle
befehl="${1:-installieren}"
case "$befehl" in
    installieren|aktualisieren)
        ziel_finden
        installieren ;;
    sichern)
        ziel_finden
        ist_dashboard "$ZIEL" || fehler "Keine Installation in $ZIEL gefunden."
        anhalten
        PHASE=gestoppt
        sichern
        PHASE=""
        dienst start
        info "Sicherung fertig: $SICHERUNG" ;;
    liste)
        ls -1d "$SICHERUNGEN"/*/ 2>/dev/null || info "Noch keine Sicherungen in $SICHERUNGEN." ;;
    wiederherstellen)
        ziel_finden
        ist_dashboard "$ZIEL" || fehler "Zuerst installieren (sh install.sh), dann wiederherstellen."
        quelle_sicherung="${2:-$(neueste_sicherung)}"
        [ -n "$quelle_sicherung" ] && [ -f "$quelle_sicherung/info.txt" ] || fehler "Keine gueltige Sicherung: $quelle_sicherung"
        quelle_sicherung=$(cd "$quelle_sicherung" && pwd)
        for archiv in "$quelle_sicherung"/*.tar.gz; do
            tar -tzf "$archiv" >/dev/null || fehler "Sicherung beschaedigt: $archiv"
        done
        anhalten
        PHASE=gestoppt
        sichern   # aktuellen Stand vorher festhalten
        info "Daten aus $quelle_sicherung werden zurueckgespielt ..."
        PHASE=rueckspielen
        daten_zurueck "$quelle_sicherung"
        PHASE=""
        dienst start
        info "Fertig. Der Stand von vorher liegt in $SICHERUNG" ;;
    hilfe|-h|--help)
        sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//' ;;
    *)
        fehler "Unbekannter Befehl: $befehl (sh install.sh hilfe)" ;;
esac
