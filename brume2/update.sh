#!/bin/sh
# drucker-dashboard-update
# Offline-Update des Drucker-Dashboards aus einer ZIP-Datei (GL.iNet Brume 2).
#
#   dashboard-update                 neueste passende ZIP aus /tmp installieren
#   dashboard-update /pfad/neu.zip   eine bestimmte ZIP installieren
#
# Entpackt die ZIP und startet deren brume2/install.sh: Sicherung, Austausch des
# Programms, Zurueckspielen der Daten, Neustart. Es wird nichts aus dem Internet geladen.
set -eu
umask 077

ABLAGE="${ABLAGE:-/tmp}"
PYTHON="${PYTHON:-python3}"

fehler() { echo "[Drucker-Dashboard] FEHLER: $*" >&2; exit 1; }

case "${1:-}" in
    hilfe|-h|--help) sed -n '3,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
esac
command -v "$PYTHON" >/dev/null 2>&1 || fehler "python3 fehlt."

ORDNER=$(mktemp -d "$ABLAGE/dashboard-update.XXXXXX")
trap 'rm -rf "$ORDNER"' EXIT
trap 'exit 1' INT TERM HUP

# Passende ZIP suchen, pruefen und entpacken; gibt den Projektordner aus
QUELLE=$("$PYTHON" - "$ORDNER" "$ABLAGE" "${1:-}" <<'PY'
import glob, os, sys, zipfile

target, inbox, wanted = sys.argv[1:4]


def fail(text):
    sys.exit("[Drucker-Dashboard] FEHLER: " + text)


def project_root(path):
    """Ordner in der ZIP, der das Projekt enthaelt ("" oder z. B. "repo-main/"), sonst None."""
    try:
        with zipfile.ZipFile(path) as zf:
            names = set(zf.namelist())
    except (OSError, zipfile.BadZipFile):
        return None
    for name in sorted(names, key=len):
        if name.endswith("drucker_dashboard/version.py"):
            root = name[: -len("drucker_dashboard/version.py")]
            if root + "app.py" in names and root + "brume2/install.sh" in names:
                return root
    return None


if wanted:
    if not os.path.isfile(wanted):
        fail("Datei nicht gefunden: " + wanted)
    candidates = [wanted]
else:
    candidates = sorted(glob.glob(os.path.join(glob.escape(inbox), "*.zip")), key=os.path.getmtime, reverse=True)
    if not candidates:
        fail("Keine ZIP-Datei in %s gefunden." % inbox)

for path in candidates:
    root = project_root(path)
    if root is None:
        continue
    try:
        with zipfile.ZipFile(path) as zf:
            if zf.testzip():
                fail(path + " ist beschaedigt - bitte neu kopieren.")
            zf.extractall(target)
    except (OSError, zipfile.BadZipFile) as error:
        fail("%s laesst sich nicht entpacken (%s)." % (path, error))
    print("[Drucker-Dashboard] Update aus " + path, file=sys.stderr)
    print(os.path.normpath(os.path.join(target, root)))
    break
else:
    fail("Keine vollstaendige Drucker-Dashboard-ZIP gefunden (unvollstaendig kopiert?).")
PY
) || exit 1

QUELLE="$QUELLE" OFFLINE=1 sh "$QUELLE/brume2/install.sh"
