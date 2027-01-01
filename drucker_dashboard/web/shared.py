"""Gemeinsame Helfer der Web-Schicht."""

from flask import jsonify
from flask import request
import os
import shutil

from drucker_dashboard.state import dash


def _mismatch_response(printer_id, tmp_path, filename):
    """409 mit Alternativen, wenn die Datei fuer ein anderes Modell erzeugt wurde (force=1 uebergeht das)."""
    if request.form.get("force") == "1":
        return None
    mismatch = dash.check_upload_target(printer_id, tmp_path)
    if not mismatch:
        return None
    shutil.rmtree(os.path.dirname(tmp_path), ignore_errors=True)
    mismatch["error"] = "Die Datei wurde fuer einen anderen Druckertyp erzeugt."
    mismatch["filename"] = filename
    return jsonify(mismatch), 409
