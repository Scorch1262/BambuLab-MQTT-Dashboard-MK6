"""Flask-Anwendung mit Herkunftspruefung und Sicherheits-Headern."""

from flask import Flask
from flask import jsonify
from flask import request
import os
import urllib.parse

from drucker_dashboard.web import (
    costs,
    extras,
    farm,
    farmbot,
    history_queue,
    maintenance,
    materials,
    organisation,
    pages,
    printers,
    printing,
    settings,
    spare_parts,
    system,
    updates,
)


app = Flask(__name__, static_folder=None)


# ----------------------------------------------------------------------
# Schutz der Schreib-Aufrufe und Sicherheits-Header.
# Das Dashboard hat keinen Login (Heimnetz-Werkzeug). Ohne Herkunftspruefung koennte aber jede
# beliebige Webseite im Browser des Nutzers per POST/PUT/DELETE an http://<dashboard>/api/... senden
# (Cross-Site-Request-Forgery, z. B. Drucker loeschen/starten, Einstellungen aendern, Update ausloesen).
# Browser senden bei solchen Anfragen immer einen Origin-Header; stimmt dessen Host nicht mit dem
# Host der Anfrage ueberein, wird abgelehnt. Anfragen ohne Origin (curl, Skripte, Aelteres) bleiben
# erlaubt. Abschaltbar mit Umgebungsvariable MK6_ALLOW_CROSS_ORIGIN=1 (z. B. fuer exotische Proxys).
# ----------------------------------------------------------------------
_MAX_JSON_BYTES = 8 * 1024 * 1024


@app.before_request
def _mk6_guard_requests():
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        origin = request.headers.get("Origin")
        if origin and os.environ.get("MK6_ALLOW_CROSS_ORIGIN") != "1":
            try:
                o_host = urllib.parse.urlsplit(origin).netloc.lower()
            except ValueError:
                o_host = ""
            if o_host != (request.host or "").lower():
                return jsonify({"error": "Anfrage von fremder Herkunft abgelehnt."}), 403
        ctype = (request.content_type or "").lower()
        if ctype.startswith("application/json") and (request.content_length or 0) > _MAX_JSON_BYTES:
            return jsonify({"error": "Anfrage zu gross."}), 413
    return None


@app.after_request
def _mk6_security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    return resp


for _module in (
    costs,
    extras,
    farm,
    farmbot,
    history_queue,
    maintenance,
    materials,
    organisation,
    pages,
    printers,
    printing,
    settings,
    spare_parts,
    system,
    updates,
):
    app.register_blueprint(_module.bp)
