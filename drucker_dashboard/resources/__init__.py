"""Mitgelieferte Daten (Materialdatenbank, Ersatzteilbilder)."""

import json
import os


def load_json_resource(name: str):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), encoding="utf-8") as f:
        return json.load(f)
