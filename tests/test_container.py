"""Betrieb im Container: Daten getrennt vom Programm, kein Selbst-Update."""

import os
from pathlib import Path

from drucker_dashboard import paths, updater

ROOT = Path(__file__).resolve().parent.parent


def test_data_directory_is_separate_from_program(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_DATA_DIR", str(tmp_path / "data"))
    assert paths.base_dir() == str(tmp_path / "data")
    assert os.path.isdir(paths.base_dir())
    assert os.path.isfile(os.path.join(paths.program_dir(), "app.py"))


def test_no_self_update_in_container(monkeypatch):
    monkeypatch.setenv("DASHBOARD_CONTAINER", "1")
    ok, message, _version = updater.update_apply()
    assert not ok and "docker compose" in message


def test_compose_file_keeps_data_in_volume():
    assert "dashboard-data:/data" in (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "DASHBOARD_DATA_DIR=/data" in (ROOT / "Dockerfile").read_text(encoding="utf-8")
