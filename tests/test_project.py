"""Pruefungen am Quellcode selbst (ohne Server)."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "drucker_dashboard" / "web" / "static" / "i18n"


def version_in(path):
    return re.search(r'APP_VERSION = "([\d.]+)"', (ROOT / path).read_text(encoding="utf-8")).group(1)


def test_version_is_consistent():
    version = version_in("app.py")
    assert version_in("drucker_dashboard/version.py") == version
    assert f'version = "{version}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_readme_download_links_match_version():
    version = version_in("app.py")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for platform in ("windows", "macos-arm64"):
        assert f"releases/latest/download/DruckerDashboard-v{version}-{platform}.zip" in readme


def test_all_languages_have_the_same_texts():
    texts = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in I18N.glob("*.json")}
    assert len(texts) == 7
    for language, values in texts.items():
        assert values.keys() == texts["de"].keys(), language
