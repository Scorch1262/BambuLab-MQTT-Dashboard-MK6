"""Ablauf von brume2/install.sh in einem Wegwerf-Ordner (nur Linux)."""

import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "brume2" / "install.sh"

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Skript laeuft auf OpenWrt/Linux")

# Ersatz fuer den procd-Dienst: startet und beendet das Dashboard direkt
SERVICE = """#!/bin/sh
# startet {target}/app.py
case "$1" in
  start) cd {target} && nohup {python} {target}/app.py > {log} 2>&1 & echo $! > {pid} ;;
  stop) [ -f {pid} ] && kill "$(cat {pid})" 2>/dev/null; rm -f {pid} ;;
esac
exit 0
"""


@pytest.fixture
def box(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    target, services, external = tmp_path / "dashboard", tmp_path / "init.d", tmp_path / "usb"
    services.mkdir()
    service = services / "dashboard-test"
    service.write_text(SERVICE.format(target=target, python=sys.executable, log=tmp_path / "log", pid=tmp_path / "pid"))
    service.chmod(0o755)
    env = dict(
        os.environ,
        ZIEL=str(target),
        DIENSTE=str(services),
        SICHERUNGEN=str(tmp_path / "backups"),
        PYTHON=sys.executable,
        QUELLE=str(ROOT),
    )

    def run(*args, **extra):
        return subprocess.run(
            ["sh", str(SCRIPT), *args], env=dict(env, **extra), capture_output=True, text=True, timeout=180
        )

    target.mkdir()
    (external / "print_history" / "p1").mkdir(parents=True)
    (external / "print_history" / "p1" / "job.gcode").write_text("G28")
    config = {"server": {"host": "127.0.0.1", "port": port}, "printers": [], "storage_dir": str(external)}
    # alte Installation in Einzeldatei-Form mit Nutzerdaten
    (target / "app.py").write_text('APP_VERSION = "3.11.0"\n')
    (target / "ftps_upload_helper.py").write_text("# alt\n")
    (target / "config.json").write_text(json.dumps(config))
    (target / "maintenance_log.json").write_text('["eintrag"]')
    (target / "spare_photos").mkdir()
    (target / "spare_photos" / "foto 1.jpg").write_bytes(b"bild")
    yield run, target, external, tmp_path / "backups", config
    subprocess.run(["sh", str(service), "stop"])


def backups(path):
    return sorted(p for p in path.iterdir() if p.is_dir())


def test_update_keeps_data_and_backup_can_be_restored(box):
    run, target, external, store, config = box
    result = run()
    assert result.returncode == 0, result.stdout + result.stderr
    assert (target / "drucker_dashboard" / "version.py").is_file()
    assert json.loads((target / "config.json").read_text())["storage_dir"] == config["storage_dir"]
    assert (target / "spare_photos" / "foto 1.jpg").read_bytes() == b"bild"
    assert len(backups(store)) == 1

    (target / "maintenance_log.json").write_text("[]")
    (external / "print_history" / "p1" / "job.gcode").unlink()
    result = run("wiederherstellen", str(backups(store)[0]))
    assert result.returncode == 0, result.stdout + result.stderr
    assert (target / "maintenance_log.json").read_text() == '["eintrag"]'
    assert (external / "print_history" / "p1" / "job.gcode").read_text() == "G28"


def test_broken_new_version_is_rolled_back(box, tmp_path):
    run, target, _external, _store, _config = box
    broken = tmp_path / "broken"
    shutil.copytree(ROOT / "drucker_dashboard", broken / "drucker_dashboard")
    shutil.copy(ROOT / "ftps_upload_helper.py", broken)
    (broken / "app.py").write_text('APP_VERSION = "9.0.0"\nraise SystemExit(1)\n')
    result = run(QUELLE=str(broken))
    assert result.returncode != 0
    assert (target / "app.py").read_text() == 'APP_VERSION = "3.11.0"\n'
    assert not (target / "drucker_dashboard").exists()
    assert (target / "maintenance_log.json").read_text() == '["eintrag"]'


def test_older_version_is_refused(box):
    run, target, _external, store, _config = box
    (target / "app.py").write_text('APP_VERSION = "99.0.0"\n')
    assert run().returncode != 0
    assert not store.exists()


def test_port_used_by_another_program_changes_nothing(box):
    run, target, _external, store, config = box
    with socket.socket() as other:
        other.bind(("127.0.0.1", config["server"]["port"]))
        other.listen()
        result = run()
    assert result.returncode != 0
    assert "Port" in result.stderr
    assert not (target / "drucker_dashboard").exists()
    assert not store.exists()


# Autostart wie auf dem Brume: eigener Name, Pfad nur ueber Variablen
VARIABLE_SERVICE = """#!/bin/sh
DIR={target}
PROG={python}
case "$1" in
  start) cd / && nohup $PROG $DIR/app.py > {log} 2>&1 & echo $! > {pid} ;;
  stop) [ -f {pid} ] && kill "$(cat {pid})" 2>/dev/null; rm -f {pid} ;;
esac
exit 0
"""


def test_running_service_with_variable_path_is_stopped(box, tmp_path):
    run, target, _external, _store, _config = box
    service = tmp_path / "init.d" / "dashboard-test"
    service.write_text(
        VARIABLE_SERVICE.format(target=target, python=sys.executable, log=tmp_path / "log", pid=tmp_path / "pid")
    )
    (target / "app.py").write_text('APP_VERSION = "3.11.0"\nimport time\ntime.sleep(120)\n')
    subprocess.run(["sh", str(service), "start"], check=True)
    result = run(ZIEL="")  # Ordner muss aus dem Autostart-Eintrag kommen
    assert result.returncode == 0, result.stdout + result.stderr
    assert str(target) in result.stdout
    assert [p.name for p in (tmp_path / "init.d").iterdir()] == ["dashboard-test"]
