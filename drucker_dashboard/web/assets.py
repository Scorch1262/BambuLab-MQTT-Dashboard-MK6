"""Setzt die JavaScript- und CSS-Quelldateien zu je einer Datei zusammen."""

import json
import re
import os
from functools import lru_cache

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
_I18N_AFTER = "00-state.js"


def _read(*parts: str) -> str:
    with open(os.path.join(STATIC_DIR, *parts), encoding="utf-8") as f:
        return f.read()


def _translations() -> str:
    languages = ("de", "en", "fr", "es", "zh", "ja", "tr")
    table = {lang: json.loads(_read("i18n", f"{lang}.json")) for lang in languages}
    return "const I18N = " + json.dumps(table, ensure_ascii=False) + ";\n"


@lru_cache(maxsize=None)
def javascript() -> str:
    """Alle Skripte in Dateinamen-Reihenfolge; die Uebersetzungen folgen auf 00-state.js."""
    out = []
    for name in sorted(os.listdir(os.path.join(STATIC_DIR, "js"))):
        if name.endswith(".js"):
            out.append(_read("js", name))
            if name == _I18N_AFTER:
                out.append(_translations())
    return "".join(out)


@lru_cache(maxsize=None)
def stylesheet() -> str:
    names = sorted(os.listdir(os.path.join(STATIC_DIR, "css")))
    return "".join(_read("css", n) for n in names if n.endswith(".css"))


# Feste Farben der bisherigen Stylesheets -> Farbvariablen aus design.css (nur Design v2)
_V2_COLORS = {
    "#0d1014": "var(--bg2)", "#0c1015": "var(--bg2)", "#0d1117": "var(--bg2)", "#0a0c0f": "var(--bg)",
    "#1b2027": "var(--bg2)", "#1c2128": "var(--panel2)", "#1a2028": "var(--panel2)", "#20252c": "var(--line)",
    "#2d333b": "var(--line2)", "#232a33": "var(--line)", "#3a4250": "var(--line2)", "#8b949e": "var(--dim)",
    "#9aa4b2": "var(--dim)", "#c9d1d9": "var(--txt)", "#58a6ff": "var(--teal)", "#3fb950": "var(--green)",
    "#3ddc97": "var(--green)", "#e3b341": "var(--amber)", "#e8b23d": "var(--amber)", "#ffc107": "var(--amber)",
    "#ff9142": "var(--amber)", "#ff9c3d": "var(--amber)", "#ff9442": "var(--amber)", "#ff8a1f": "var(--amber)",
    "#ffb454": "var(--amber2)", "#ff5d5d": "var(--red)", "#e5534b": "var(--red)", "#ff6b6b": "var(--red)",
    "#ff7b7b": "var(--red2)", "#c792ea": "var(--violet)", "#12100c": "var(--on-amber)",
}  # fmt: skip


def stylesheet_v2():
    """Bisheriges Stylesheet (Aufbau) in den Farben des Designs v2, dazu design.css und die Anpassungen."""

    def token(match):
        color = _V2_COLORS.get(match[1].lower())
        if color is None:
            return match[0]
        return "var(--line2)" if match[2] else color  # halbtransparente Rahmen werden neutral

    base = re.sub(r"(#[0-9a-fA-F]{6})([0-9a-fA-F]{2})?(?![0-9a-fA-F])", token, stylesheet())
    return base + _read("design", "design.css") + _read("design", "v2.css")
