import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest
from fakes import Broker, http

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Dashboard:
    """Laufendes Dashboard in einem eigenen Ordner (beruehrt keine echten Daten)."""

    def __init__(self, folder, port, broker):
        self.folder, self.base, self.broker = folder, f"http://127.0.0.1:{port}", broker

    def call(self, path, body=None, method=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                raw, status = res.read(), res.status
        except urllib.error.HTTPError as err:
            raw, status = err.read(), err.code
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, raw.decode(errors="replace")

    def printer(self, printer_id):
        return next(p for p in self.call("/api/status")[1] if p["id"] == printer_id)

    def config(self):
        with open(os.path.join(self.folder, "config.json"), encoding="utf-8") as f:
            return json.load(f)


def wait_for(check, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(0.2)
    raise AssertionError("Zeitueberschreitung")


@pytest.fixture(scope="session")
def dashboard(tmp_path_factory):
    folder = str(tmp_path_factory.mktemp("dashboard"))
    for name in ("app.py", "ftps_upload_helper.py"):
        shutil.copy(os.path.join(ROOT, name), folder)
    shutil.copytree(os.path.join(ROOT, "drucker_dashboard"), os.path.join(folder, "drucker_dashboard"))
    printer_port, mqtt_port, port = free_port(), free_port(), free_port()
    http(printer_port)
    broker = Broker(mqtt_port)
    common = {"type": "octoprint", "ip": "127.0.0.1", "port": printer_port, "api_key": "k"}
    config = {
        "server": {"host": "127.0.0.1", "port": port},
        "printers": [dict(common, id="a", name="A", order=0), dict(common, id="b", name="B", order=1)],
        "extras_mqtt": {"enabled": True, "host": "127.0.0.1", "port": mqtt_port},
    }
    with open(os.path.join(folder, "config.json"), "w", encoding="utf-8") as f:
        json.dump(config, f)
    with open(os.path.join(folder, "server.log"), "w") as log:
        process = subprocess.Popen([sys.executable, "app.py"], cwd=folder, stdout=log, stderr=log)
        app = Dashboard(folder, port, broker)
        try:
            wait_for(lambda: app.printer("a").get("connected"))
            yield app
        finally:
            process.terminate()
            process.wait(timeout=10)
