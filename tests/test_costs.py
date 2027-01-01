import json
import zipfile

from drucker_dashboard import costs
from drucker_dashboard.state import dash
from drucker_dashboard.web.app import app

SETTINGS = {"energy_price_kwh": 0.4, "material_prices": {}, "power_watts": {}}


def test_orca_gcode_weight_and_energy(tmp_path):
    f = tmp_path / "a.gcode"
    f.write_text(
        "G1 X1\n; filament used [g] = 100.0, 0.00\n; filament_type = PETG;PLA\n"
        "; estimated printing time (normal mode) = 2h 0m 0s\n"
    )
    cost = costs.job_cost(str(f), f.name, {"id": "p", "type": "elegoo_cc"}, SETTINGS)
    assert cost["amount"] == 100.0
    assert cost["material_eur"] == 1.40
    assert cost["energy_eur"] == round(150 * 2 / 1000 * 0.4, 2)
    assert not cost["assumed"]


def test_ultimaker_griffin_volume(tmp_path):
    f = tmp_path / "u.gcode"
    f.write_text(";START_OF_HEADER\n;EXTRUDER_TRAIN.0.MATERIAL.VOLUME_USED:10000\n;PRINT.TIME:3600\n;END_OF_HEADER\n")
    cost = costs.job_cost(str(f), f.name, {"id": "p", "type": "ultimaker"}, SETTINGS)
    assert cost["amount"] == 12.4
    assert cost["seconds"] == 3600
    assert cost["assumed"]  # Material unbekannt


def test_bambu_slice_info_and_own_price(tmp_path):
    f = tmp_path / "b.gcode.3mf"
    with zipfile.ZipFile(f, "w") as zf:
        zf.writestr(
            "Metadata/slice_info.config",
            '<config><plate><metadata key="prediction" value="1800"/>'
            '<filament id="1" type="PLA" used_g="50"/></plate></config>',
        )
    settings = dict(SETTINGS, material_prices={"bambu/PLA": 10.0}, power_watts={"p": 1000})
    cost = costs.job_cost(str(f), f.name, {"id": "p", "type": "bambu"}, settings, seconds=3600)
    assert cost["material_eur"] == 0.5
    assert cost["energy_eur"] == 0.4


def test_makerbot_meta(tmp_path):
    f = tmp_path / "m.makerbot"
    with zipfile.ZipFile(f, "w") as zf:
        zf.writestr("meta.json", json.dumps({"extrusion_mass_g": 20, "material": "pla", "duration_s": 600}))
    cost = costs.job_cost(str(f), f.name, {"id": "p", "type": "makerbot"}, SETTINGS)
    assert cost["amount"] == 20.0 and cost["seconds"] == 600


def test_broken_or_empty_files_give_no_cost(tmp_path):
    f = tmp_path / "x.gcode.3mf"
    f.write_bytes(b"no zip")
    assert costs.job_cost(str(f), f.name, {"id": "p"}, SETTINGS) is None
    assert costs.job_cost(str(tmp_path / "missing"), "missing", {"id": "p"}, SETTINGS) is None


def test_settings_endpoint_validates_and_stores(monkeypatch):
    # nichts in die echte config.json schreiben
    monkeypatch.setattr("drucker_dashboard.dashboard.costs.save_config", lambda cfg: None)
    monkeypatch.setattr(dash, "cfg", dict(dash.cfg))
    client = app.test_client()
    assert client.put("/api/costs/settings", json={"energy_price_kwh": "-1"}).status_code == 400
    assert client.put("/api/costs/settings", json={"energy_price_kwh": "nan"}).status_code == 400
    res = client.put(
        "/api/costs/settings",
        json={"energy_price_kwh": "0,35", "material_prices": {"bambu/PLA": "17", "x/y": "1"}},
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["energy_price_kwh"] == 0.35
    assert next(m for m in data["materials"] if m["key"] == "bambu/PLA")["price"] == 17.0


def test_stock_price_has_priority_and_is_saved(tmp_path, monkeypatch):
    from drucker_dashboard.web import materials

    monkeypatch.setattr(materials, "MATERIAL_STOCK_PATH", str(tmp_path / "stock.json"))
    body = {"items": [], "prices": {"PLA Basic": "12,5", "kaputt": "x"}}
    saved = app.test_client().put("/api/materials/stock", json=body).get_json()
    assert saved["prices"] == {"PLA Basic": 12.5}
    stock = costs.stock_prices(saved, materials.MATERIAL_DB["lines"])
    assert costs.price_for("bambu", "PLA", {"bambu/PLA": 30.0}, stock) == (12.5, False)
    assert costs.price_for("prusa", "PLA", {}, stock)[0] == 29.99  # Listenpreis des Herstellers bleibt
    assert costs.price_for("generic", "PLA", {}, stock) == (12.5, False)
