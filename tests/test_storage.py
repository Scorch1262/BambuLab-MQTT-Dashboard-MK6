"""Standardteile und der Speicherort der Druckdateien."""

import json

import pytest

from drucker_dashboard.paths import STORAGE_SUBDIRS
from drucker_dashboard.storage_files import recover_standard_parts


def write(root, name, data):
    path = root / "standard_parts" / "all" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data))


def read(root, name):
    return json.loads((root / "standard_parts" / "all" / name).read_text())


def test_standard_parts_move_with_the_storage_location():
    assert "standard_parts" in STORAGE_SUBDIRS


def test_left_behind_parts_are_merged_with_newer_ones(tmp_path):
    old, new = tmp_path / "program", tmp_path / "usb"
    write(old, "index.json", [{"job_id": "alt"}])
    write(old, "groups.json", [{"group_id": "g1", "name": "Alt"}])
    write(old, "alt.gcode", "G28")
    write(new, "index.json", [{"job_id": "neu"}])
    write(new, "groups.json", [{"group_id": "g2", "name": "Neu"}])
    assert recover_standard_parts(str(old), str(new)) == 3
    assert {e["job_id"] for e in read(new, "index.json")} == {"alt", "neu"}
    assert {g["group_id"] for g in read(new, "groups.json")} == {"g1", "g2"}
    assert (new / "standard_parts" / "all" / "alt.gcode").read_text() == "G28"
    assert not (old / "standard_parts").exists()


def test_damaged_list_keeps_the_originals(tmp_path):
    old, new = tmp_path / "program", tmp_path / "usb"
    write(old, "index.json", "kaputt")
    with pytest.raises(ValueError):
        recover_standard_parts(str(old), str(new))
    assert (old / "standard_parts" / "all" / "index.json").read_text() == "kaputt"
