"""Umschalten zwischen bisherigem Design und Dashboard-Design v2.1.0."""

from drucker_dashboard.state import dash
from drucker_dashboard.web.app import app


def test_design_switch(monkeypatch):
    monkeypatch.setitem(dash.cfg, "design", "classic")
    monkeypatch.setattr("drucker_dashboard.dashboard.settings.save_config", lambda cfg: None)
    client = app.test_client()
    assert 'class="classic"' in client.get("/").get_data(as_text=True)
    assert client.put("/api/settings", json={"design": "v2"}).get_json()["design"] == "v2"
    page = client.get("/").get_data(as_text=True)
    assert 'class="v2"' in page
    assert "design=v2" in page
    assert client.put("/api/settings", json={"design": "bunt"}).status_code == 400


def test_design_stylesheets_and_fonts():
    client = app.test_client()
    classic = client.get("/static/app.css").get_data(as_text=True)
    v2 = client.get("/static/app.css?design=v2").get_data(as_text=True)
    assert "body.v2" not in classic
    assert "body.v2" in v2
    assert "#ff9142" not in v2
    for name in ("inter-latin-400-normal.woff2", "jetbrains-mono-latin-600-normal.woff2"):
        assert client.get(f"/static/schriften/{name}").data[:4] == b"wOF2"
