"""Grundfunktionen gegen ein laufendes Dashboard mit nachgebauten Druckern."""

import io
import json
import os
import time
import urllib.error
import urllib.request
import zipfile

import pytest
from conftest import wait_for

POWER = {"command_topic": "cmnd/a/POWER", "payload_on": "ON", "payload_off": "OFF", "state_topic": "stat/a/POWER"}


PATHS = [
    "/",
    "/static/app.js",
    "/static/app.css",
    "/api/status",
    "/api/settings",
    "/api/materials/db",
    "/api/materials/stock",
    "/api/spareparts",
    "/api/farm/layout",
    "/api/maintenance",
    "/api/maintstate",
    "/api/farmbots",
]


@pytest.mark.parametrize("path", PATHS)
def test_pages_and_apis_answer(dashboard, path):
    assert dashboard.call(path)[0] == 200


def test_no_power_button_without_configuration(dashboard):
    assert "power" not in dashboard.printer("b")
    assert dashboard.call("/api/printers/b/power", {"action": "on"})[0] == 404


def test_incomplete_power_configuration_is_rejected(dashboard):
    body = {"name": "A", "ip": "127.0.0.1", "power": {"command_topic": "x"}}
    assert dashboard.call("/api/printers/a", body, "PUT")[0] == 400


def test_power_switch(dashboard):
    assert dashboard.call("/api/printers/a", {"name": "A", "ip": "127.0.0.1", "power": POWER}, "PUT")[0] == 200
    assert dashboard.config()["printers"][0]["power"]["command_topic"] == "cmnd/a/POWER"
    wait_for(lambda: dashboard.call("/api/printers/a/power", {"action": "on"})[0] == 200)
    wait_for(lambda: ("cmnd/a/POWER", "ON") in dashboard.broker.msgs)
    dashboard.broker.publish("stat/a/POWER", "OFF", True)
    wait_for(lambda: dashboard.printer("a")["power"]["state"] == "off")
    # Bearbeiten ohne Schalterfeld laesst ihn bestehen, leeres Topic entfernt ihn
    dashboard.call("/api/printers/a", {"name": "A", "ip": "127.0.0.1"}, "PUT")
    assert "power" in dashboard.printer("a")
    dashboard.call("/api/printers/a", {"name": "A", "ip": "127.0.0.1", "power": {"command_topic": ""}}, "PUT")
    assert "power" not in dashboard.printer("a")


def test_switching_off_while_printing_needs_confirmation(dashboard):
    from fakes import STATE

    dashboard.call("/api/printers/a", {"name": "A", "ip": "127.0.0.1", "power": POWER}, "PUT")
    STATE["octo"] = "Printing"
    try:
        wait_for(lambda: dashboard.printer("a").get("gcode_state", "").upper() == "PRINTING")
        status, body = dashboard.call("/api/printers/a/power", {"action": "off"})
        assert (status, body["code"]) == (409, "printing")
        assert ("cmnd/a/POWER", "OFF") not in dashboard.broker.msgs
        assert dashboard.call("/api/printers/a/power", {"action": "off", "confirm": True})[0] == 200
        wait_for(lambda: ("cmnd/a/POWER", "OFF") in dashboard.broker.msgs)
    finally:
        STATE["octo"] = "Operational"


def test_standard_parts_follow_a_new_storage_location(dashboard, tmp_path):
    part = os.path.join(dashboard.folder, "standard_parts", "all")
    os.makedirs(part, exist_ok=True)
    with open(os.path.join(part, "index.json"), "w", encoding="utf-8") as f:
        json.dump([{"job_id": "x1", "filename": "teil.gcode", "file_ext": ".gcode"}], f)
    target = str(tmp_path / "usb")

    def move(path):
        status, _ = dashboard.call("/api/storage/apply", {"path": path, "move": True})
        assert status == 200
        wait_for(lambda: dashboard.call("/api/storage")[1]["status"]["state"] == "done")
        assert [p["job_id"] for p in dashboard.call("/api/standard-parts")[1]["parts"]] == ["x1"]

    move(target)
    assert os.path.isfile(os.path.join(target, "standard_parts", "all", "index.json"))
    move("")
    os.remove(os.path.join(part, "index.json"))


def test_download_contains_configuration_and_data(dashboard, tmp_path):
    target = str(tmp_path / "usb")

    def move(path):
        assert dashboard.call("/api/storage/apply", {"path": path, "move": True})[0] == 200
        wait_for(lambda: dashboard.call("/api/storage")[1]["status"]["state"] == "done")

    move(target)
    job = os.path.join(target, "print_history", "a", "gross.gcode")
    os.makedirs(os.path.dirname(job), exist_ok=True)
    data = os.urandom(3 * 1024 * 1024)
    with open(job, "wb") as f:
        f.write(data)
    assert dashboard.call("/api/backup")[1]["ok"]
    with urllib.request.urlopen(dashboard.base + "/api/backup/download", timeout=30) as res:
        assert "attachment" in res.headers["Content-Disposition"]
        archive = zipfile.ZipFile(io.BytesIO(res.read()))
    assert archive.testzip() is None
    assert json.loads(archive.read("config.json")) == dashboard.config()
    assert archive.read("print_history/a/gross.gcode") == data
    assert "LIESMICH.txt" in archive.namelist()
    os.remove(job)
    move("")


def test_downloaded_backup_can_be_restored(dashboard):
    def upload(data, origin=None):
        headers = {"Content-Type": "application/zip"}
        if origin:
            headers["Origin"] = origin
        req = urllib.request.Request(dashboard.base + "/api/backup/restore", data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.status, json.loads(res.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read())

    before = dashboard.config()
    with urllib.request.urlopen(dashboard.base + "/api/backup/download", timeout=30) as res:
        saved = res.read()
    assert upload(b"kein zip") == (400, {"error": "not_zip"})
    assert upload(saved, origin="http://fremde.seite")[0] == 403

    boot = dashboard.call("/api/version")[1]["boot"]
    assert dashboard.call("/api/printers/b", method="DELETE")[0] == 200
    assert [p["id"] for p in dashboard.config()["printers"]] == ["a"]
    status, answer = upload(saved)
    assert status == 200 and answer["ok"]
    wait_for(lambda: dashboard.call("/api/version")[1]["boot"] != boot, timeout=30)
    assert [p["id"] for p in dashboard.config()["printers"]] == [p["id"] for p in before["printers"]]
    wait_for(lambda: dashboard.printer("b")["name"] == "B")


def test_switch_message_can_be_sent_repeatedly(dashboard):
    power = dict(POWER, repeat="3", interval_ms="100")
    assert dashboard.call("/api/printers/a", {"name": "A", "ip": "127.0.0.1", "power": power}, "PUT")[0] == 200
    assert dashboard.config()["printers"][0]["power"]["repeat"] == 3
    del dashboard.broker.msgs[:]
    wait_for(lambda: dashboard.call("/api/printers/a/power", {"action": "on"})[0] == 200)
    wait_for(lambda: dashboard.broker.msgs.count(("cmnd/a/POWER", "ON")) == 3)

    # eigener MQTT-Schalter; "Aus" beendet die ausstehenden "Ein"-Wiederholungen
    switch = {"kind": "switch", "label": "L", "command_topic": "cmnd/l", "payload_on": "1", "payload_off": "0"}
    status, entry = dashboard.call("/api/standalone_extras", dict(switch, repeat=20, interval_ms=200))
    assert (status, entry["repeat"]) == (201, 20)
    url = f"/api/standalone_extras/{entry['id']}/command"
    dashboard.call(url, {"action": "on"})
    dashboard.call(url, {"action": "off"})
    wait_for(lambda: dashboard.broker.msgs.count(("cmnd/l", "0")) >= 3)
    assert dashboard.broker.msgs.count(("cmnd/l", "1")) <= 2
    assert dashboard.call(f"/api/standalone_extras/{entry['id']}", method="DELETE")[0] == 200


def test_print_progress_is_sent_to_the_broker(dashboard):
    from fakes import STATE

    body = {"name": "A", "ip": "127.0.0.1"}
    assert dashboard.call("/api/printers/a", dict(body, progress_topic="x/#"), "PUT")[0] == 400
    assert dashboard.call("/api/printers/a", dict(body, progress_topic="haus/a/fortschritt"), "PUT")[0] == 200
    assert dashboard.call("/api/printers/a/config")[1]["progress_topic"] == "haus/a/fortschritt"
    try:
        STATE["completion"] = 42.7
        wait_for(lambda: dashboard.broker.retained.get("haus/a/fortschritt") == "42")
        STATE["completion"] = 100.0
        wait_for(lambda: dashboard.broker.retained.get("haus/a/fortschritt") == "100")
        # unveraendert: keine weitere Nachricht
        count = dashboard.broker.msgs.count(("haus/a/fortschritt", "100"))
        time.sleep(2.5)
        assert dashboard.broker.msgs.count(("haus/a/fortschritt", "100")) == count == 1
        # Bearbeiten ohne das Feld laesst das Topic bestehen, ein leeres entfernt es
        dashboard.call("/api/printers/a", body, "PUT")
        assert dashboard.config()["printers"][0]["progress_topic"] == "haus/a/fortschritt"
        dashboard.call("/api/printers/a", dict(body, progress_topic=""), "PUT")
        assert "progress_topic" not in dashboard.config()["printers"][0]
    finally:
        STATE["completion"] = None


def test_power_button_switches_additional_topics(dashboard):
    links = [{"topic": "licht/a", "payload_on": "1", "payload_off": "0"}, {"topic": "luefter/a", "payload_off": "aus"}]
    body = {"name": "A", "ip": "127.0.0.1", "power": dict(POWER, state_topic="", links=links)}
    assert dashboard.call("/api/printers/a", body, "PUT")[0] == 200
    assert dashboard.call("/api/printers/a/config")[1]["power"]["links"][1]["topic"] == "luefter/a"
    bad = dict(POWER, links=[{"topic": "x"}])
    assert dashboard.call("/api/printers/a", dict(body, power=bad), "PUT")[0] == 400

    del dashboard.broker.msgs[:]
    wait_for(lambda: dashboard.call("/api/printers/a/power", {"action": "on"})[0] == 200)
    wait_for(lambda: ("licht/a", "1") in dashboard.broker.msgs)
    assert not any(topic == "luefter/a" for topic, _ in dashboard.broker.msgs)  # ohne Nachricht fuer Ein
    # ohne Status-Topic folgt die Farbe dem Topic zum Schalten, auch wenn jemand anderes schaltet
    wait_for(lambda: dashboard.printer("a")["power"]["state"] == "on")
    dashboard.broker.publish("cmnd/a/POWER", "OFF")
    wait_for(lambda: dashboard.printer("a")["power"]["state"] == "off")
    assert dashboard.call("/api/printers/a/power", {"action": "off"})[0] == 200
    wait_for(lambda: ("luefter/a", "aus") in dashboard.broker.msgs and ("licht/a", "0") in dashboard.broker.msgs)
    dashboard.call("/api/printers/a", {"name": "A", "ip": "127.0.0.1", "power": {"command_topic": ""}}, "PUT")


def test_progress_retain_and_offline_message(dashboard):
    from fakes import STATE

    body = {"name": "A", "ip": "127.0.0.1", "progress_topic": "haus/a/p", "progress_retain": False}
    try:
        STATE["completion"] = 7
        del dashboard.broker.msgs[:]
        assert dashboard.call("/api/printers/a", dict(body, progress_offline="weg"), "PUT")[0] == 200
        wait_for(lambda: ("haus/a/p", "7") in dashboard.broker.msgs)
        assert "haus/a/p" not in dashboard.broker.retained
        assert dashboard.call("/api/printers/a/config")[1]["progress_retain"] is False
        # Port 1: dort antwortet kein Drucker
        assert dashboard.call("/api/printers/a", dict(body, port=1), "PUT")[0] == 200
        wait_for(lambda: ("haus/a/p", "weg") in dashboard.broker.msgs, timeout=30)
        assert dashboard.broker.msgs.count(("haus/a/p", "weg")) == 1
    finally:
        STATE["completion"] = None
        port = dashboard.config()["printers"][1]["port"]
        dashboard.call("/api/printers/a", {"name": "A", "ip": "127.0.0.1", "port": port, "progress_topic": ""}, "PUT")
        wait_for(lambda: dashboard.printer("a").get("connected"))
    assert "progress_offline" not in dashboard.config()["printers"][0]
