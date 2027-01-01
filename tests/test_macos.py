"""macOS-App: Ordner fuer Daten und Hilfsprogramme, Start im Terminal."""

import os
import sys
from types import SimpleNamespace

from drucker_dashboard import macos, paths


def _fake_app(monkeypatch, tmp_path, tty=False):
    exe = tmp_path / "ordner" / "DruckerDashboard.app" / "Contents" / "MacOS" / "DruckerDashboard"
    exe.parent.mkdir(parents=True)
    exe.write_text("")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: tty))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    return tmp_path / "ordner"


def test_data_outside_app_and_helpers_inside(monkeypatch, tmp_path):
    folder = _fake_app(monkeypatch, tmp_path)
    assert paths.program_dir() == os.path.join(str(folder), "DruckerDashboard.app", "Contents", "Resources")
    assert paths.base_dir().endswith("DruckerDashboard")
    assert "DruckerDashboard.app" not in paths.base_dir()
    (folder / "config.json").write_text("{}")
    assert paths.base_dir() == str(folder)


def test_double_click_opens_terminal(monkeypatch, tmp_path):
    _fake_app(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(macos.subprocess, "run", lambda cmd: calls.append(cmd) or SimpleNamespace(returncode=0))
    assert macos.relaunch_in_terminal([]) is True
    assert calls == [["open", "-a", "Terminal", sys.executable]]
    assert macos.relaunch_in_terminal(["--ftps-upload-worker"]) is False


def test_no_relaunch_in_terminal_or_outside_app(monkeypatch, tmp_path):
    assert macos.relaunch_in_terminal([]) is False
    _fake_app(monkeypatch, tmp_path, tty=True)
    assert macos.relaunch_in_terminal([]) is False
