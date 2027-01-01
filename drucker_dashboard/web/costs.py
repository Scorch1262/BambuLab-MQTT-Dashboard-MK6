"""Web-Schnittstellen: Kosteneinstellungen."""

from flask import Blueprint
from flask import jsonify
from flask import request

from drucker_dashboard.state import dash

bp = Blueprint("costs", __name__)


@bp.route("/api/costs/settings", methods=["GET"])
def api_cost_settings():
    return jsonify(dash.cost_settings())


@bp.route("/api/costs/settings", methods=["PUT"])
def api_cost_settings_save():
    ok, err = dash.update_cost_settings(request.get_json(silent=True) or {})
    if not ok:
        return jsonify({"error": err}), 400
    return jsonify(dash.cost_settings())
