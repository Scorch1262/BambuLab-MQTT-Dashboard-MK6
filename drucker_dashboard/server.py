"""Startet den Webserver mit allen Hintergrunddiensten."""

from drucker_dashboard import console  # noqa: F401  (Protokollpuffer zuerst einrichten)
from drucker_dashboard.state import dash
from drucker_dashboard.updater import _cleanup_old_binaries
from drucker_dashboard.web.app import app


def run() -> None:
    _cleanup_old_binaries()
    host = dash.cfg["server"].get("host", "0.0.0.0")
    port = int(dash.cfg["server"].get("port", 8000))
    print(f"Dashboard laeuft auf http://{host}:{port}  (im lokalen Netz erreichbar ueber die IP dieses PCs)")
    app.run(host=host, port=port, debug=False, threaded=True)
