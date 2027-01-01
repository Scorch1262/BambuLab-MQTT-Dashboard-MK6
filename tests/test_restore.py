"""Pruefen und Einspielen einer Sicherung."""

import json
import zipfile

import pytest

from drucker_dashboard import paths, restore
from drucker_dashboard.version import APP_VERSION

CONFIG = {"server": {"port": 9999}, "storage_dir": "/anderer/rechner", "printers": [{"id": "neu"}]}


def make_zip(path, extra=None, version=APP_VERSION, config=CONFIG):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("LIESMICH.txt", f"Sicherung des Drucker-Dashboards v{version} vom 01.01.2027 10:00\n")
        z.writestr("config.json", json.dumps(config))
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return str(path)


@pytest.fixture
def program(tmp_path, monkeypatch):
    folder = tmp_path / "programm"
    folder.mkdir()
    monkeypatch.setattr(restore, "base_dir", lambda: str(folder))
    (folder / "config.json").write_text('{"printers": []}')
    (folder / "farm_layout.json").write_text('"alt"')
    (folder / "print_history" / "a").mkdir(parents=True)
    (folder / "print_history" / "a" / "alt.gcode").write_text("alt")
    assert paths.STORAGE_SUBDIRS  # Druckdateien liegen hier im Programmordner
    return folder


def test_restore_replaces_data_and_keeps_the_previous_state(program, tmp_path):
    archive = make_zip(tmp_path / "s.zip", {"print_history/a/neu.gcode": "neu"})
    current = {"server": {"port": 8000}, "storage_dir": ""}
    assert restore.prepare_restore(archive, current, str(program)) == 2
    assert (program / "farm_layout.json").read_text() == '"alt"'  # noch nichts veraendert

    restore.apply_pending_restore()
    config = json.loads((program / "config.json").read_text())
    assert config["printers"] == [{"id": "neu"}]
    assert config["server"] == {"port": 8000} and config["storage_dir"] == ""  # Geraeteeinstellungen bleiben
    assert (program / "print_history" / "a" / "neu.gcode").read_text() == "neu"
    assert not (program / "print_history" / "a" / "alt.gcode").exists()
    assert not (program / "farm_layout.json").exists()  # war nicht in der Sicherung
    aside = program / restore.ASIDE_DIR
    assert (aside / "farm_layout.json").read_text() == '"alt"'
    assert (aside / "print_history" / "a" / "alt.gcode").read_text() == "alt"
    assert not (program / restore.STAGE_DIR).exists()


def test_interrupted_restore_can_run_again(program, tmp_path, monkeypatch):
    archive = make_zip(tmp_path / "s.zip", {"print_history/a/neu.gcode": "neu"})
    restore.prepare_restore(archive, {}, str(program))
    real, calls = restore.os.replace, []

    def fail_third(a, b):
        calls.append(a)
        if len(calls) == 3:
            raise OSError("Strom weg")
        real(a, b)

    monkeypatch.setattr(restore.os, "replace", fail_third)
    restore.apply_pending_restore()
    monkeypatch.setattr(restore.os, "replace", real)
    restore.apply_pending_restore()
    assert json.loads((program / "config.json").read_text())["printers"] == [{"id": "neu"}]
    assert (program / "print_history" / "a" / "neu.gcode").read_text() == "neu"
    assert (program / restore.ASIDE_DIR / "print_history" / "a" / "alt.gcode").read_text() == "alt"


@pytest.mark.parametrize(
    "kwargs, code",
    [
        ({"extra": {"../boese.py": "x"}}, "not_backup"),
        ({"extra": {"print_history/../../boese": "x"}}, "not_backup"),
        ({"extra": {"app.py": "x"}}, "not_backup"),
        ({"extra": {"farm_layout.json": "kaputt"}}, "not_backup"),
        ({"config": {"printers": "keine Liste"}}, "not_backup"),
        ({"version": "99.0.0"}, "newer"),
    ],
)
def test_unsuitable_files_change_nothing(program, tmp_path, kwargs, code):
    with pytest.raises(restore.RestoreError) as error:
        restore.prepare_restore(make_zip(tmp_path / "s.zip", **kwargs), {}, str(program))
    assert error.value.code == code
    restore.apply_pending_restore()
    assert (program / "farm_layout.json").read_text() == '"alt"'
    assert not (program / restore.STAGE_DIR).exists()


def test_random_file_is_rejected(program, tmp_path):
    (tmp_path / "s.zip").write_bytes(b"kein zip")
    with pytest.raises(restore.RestoreError) as error:
        restore.prepare_restore(str(tmp_path / "s.zip"), {}, str(program))
    assert error.value.code == "not_zip"
