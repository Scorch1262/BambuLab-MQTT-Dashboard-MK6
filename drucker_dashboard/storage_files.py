"""Verschieben der Druckdateien an einen anderen Speicherort."""

import json
import os
import shutil

from drucker_dashboard.paths import STORAGE_SUBDIRS

# Listen, die am Ziel nicht ueberschrieben, sondern ueber diesen Schluessel zusammengefuehrt werden
MERGE_KEYS = {"index.json": "job_id", "groups.json": "group_id"}


# ----------------------------------------------------------------------
# Speicherort der Druckdateien - Hilfsfunktionen zum Scannen,
# Kopieren, Zusammenfuehren der index.json und Aufraeumen.
# ----------------------------------------------------------------------
def _storage_scan(root: str) -> list:
    """Liste (relativer Pfad, Groesse) aller Dateien in den drei
    Druckdatei-Ordnern unterhalb von root."""
    out = []
    for sub in STORAGE_SUBDIRS:
        base = os.path.join(root, sub)
        for dp, _dn, fn in os.walk(base):
            for f in fn:
                full = os.path.join(dp, f)
                try:
                    out.append((os.path.relpath(full, root), os.path.getsize(full)))
                except OSError:
                    pass
    return out


def _storage_merge_list(src_file: str, dst_file: str) -> None:
    """index.json bzw. groups.json zusammenfuehren: vorhandene Eintraege des Ziels
    bleiben, fehlende aus der Quelle werden angehaengt. Eine unlesbare Quelle ist
    ein Fehler - sie darf danach nicht geloescht werden."""
    key = MERGE_KEYS[os.path.basename(src_file)]
    with open(src_file, "r", encoding="utf-8") as f:
        src = json.load(f)
    try:
        with open(dst_file, "r", encoding="utf-8") as f:
            dst = json.load(f)
    except FileNotFoundError:
        dst = []
    seen = {e.get(key) for e in dst if isinstance(e, dict)}
    for e in src:
        if isinstance(e, dict) and e.get(key) not in seen:
            dst.append(e)
            seen.add(e.get(key))
    os.makedirs(os.path.dirname(dst_file), exist_ok=True)
    tmp = dst_file + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dst, f, indent=2, ensure_ascii=False)
    os.replace(tmp, dst_file)


def _storage_copy_one(src_root: str, dst_root: str, rel: str) -> bool:
    """Kopiert eine Datei (ueber eine .part-Datei, damit nie halbe Dateien
    im Ziel liegen). True, wenn kopiert wurde."""
    srcf = os.path.join(src_root, rel)
    dstf = os.path.join(dst_root, rel)
    if not os.path.exists(srcf):
        return False
    if os.path.exists(dstf) and os.path.getsize(dstf) == os.path.getsize(srcf):
        return False
    os.makedirs(os.path.dirname(dstf), exist_ok=True)
    tmp = dstf + ".part"
    shutil.copyfile(srcf, tmp)
    os.replace(tmp, dstf)
    return True


def _storage_prune_empty(root: str) -> None:
    for sub in STORAGE_SUBDIRS:
        base = os.path.join(root, sub)
        if not os.path.isdir(base):
            continue
        for dp, _dn, _fn in os.walk(base, topdown=False):
            try:
                os.rmdir(dp)  # schlaegt bei nicht leeren Ordnern fehl (gewollt)
            except OSError:
                pass


def recover_standard_parts(old_root: str, new_root: str) -> int:
    """Bis v4.1.0 blieben die Standardteile beim Wechsel des Speicherorts im
    Programmordner zurueck. Holt sie nach und gibt die Zahl der Dateien zurueck.
    Geloescht wird erst, wenn alles am Ziel angekommen ist."""
    base = os.path.join(old_root, "standard_parts")
    files = [os.path.relpath(os.path.join(dp, f), old_root) for dp, _dn, fn in os.walk(base) for f in fn]
    files = [rel for rel in files if not rel.endswith((".tmp", ".part"))]
    for rel in files:
        if os.path.basename(rel) in MERGE_KEYS:
            _storage_merge_list(os.path.join(old_root, rel), os.path.join(new_root, rel))
        else:
            _storage_copy_one(old_root, new_root, rel)
    for rel in files:
        os.remove(os.path.join(old_root, rel))
    for dp, _dn, _fn in os.walk(base, topdown=False):
        try:
            os.rmdir(dp)
        except OSError:
            pass
    return len(files)
