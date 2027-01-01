"""Kleine HTTP-Helfer (Multipart, Digest-Anmeldung)."""

import hashlib
import json
import re
import secrets
import urllib.parse
import uuid


def _post_gcode(url, fields, local_path, filename, headers, label, on_progress=None) -> dict:
    boundary = uuid.uuid4().hex
    with open(local_path, "rb") as f:
        content = f.read()
    body = _build_multipart_body(boundary, fields=fields, files=[("file", filename, content)])
    headers = dict(headers, **{"Content-Type": "multipart/form-data; boundary=" + boundary})
    req = urllib.request.Request(url, data=body, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{label} lehnte den Upload ab (HTTP {e.code}).") from e
    if on_progress:
        on_progress(len(content), len(content))
    try:
        reply = json.loads(raw.decode("utf-8", errors="ignore"))
    except ValueError:
        return {}
    return reply if isinstance(reply, dict) else {}


# ----------------------------------------------------------------------
# Ultimaker (S-Serie, UM3) ueber die offizielle lokale Drucker-API
# ----------------------------------------------------------------------


def _parse_digest_challenge(header_value: str) -> dict:
    """Parst einen "WWW-Authenticate: Digest ..."-Header (RFC 2617) in
    ein Dict aus Schluessel/Wert-Paaren (u. a. realm, nonce, qop,
    opaque, algorithm). Keine externe Bibliothek noetig - reines
    Parsen einer kommagetrennten "schluessel=wert"-Liste, bei der Werte
    optional in Anfuehrungszeichen stehen."""
    parts = {}
    body = header_value.split(" ", 1)[1] if " " in header_value else header_value
    for match in re.finditer(r'(\w+)=("(?:[^"\\]|\\.)*"|[^,]*)', body):
        key, val = match.group(1), match.group(2)
        parts[key] = val.strip('"')
    return parts


def _build_digest_authorization(challenge: dict, username: str, password: str, method: str, uri: str) -> str:
    """Baut den Wert des Authorization-Headers (RFC 2617, MD5, optional
    qop=auth) fuer eine Digest-authentifizierte Anfrage - anhand einer
    zuvor per _parse_digest_challenge() erhaltenen Challenge. Reine
    Python-Standardbibliothek (hashlib/secrets), keine externe
    Digest-Auth-Bibliothek noetig."""
    realm = challenge.get("realm", "")
    nonce = challenge.get("nonce", "")
    qop = challenge.get("qop", "")
    opaque = challenge.get("opaque")
    algorithm = challenge.get("algorithm") or "MD5"

    ha1 = hashlib.md5(f"{username}:{realm}:{password}".encode()).hexdigest()
    ha2 = hashlib.md5(f"{method}:{uri}".encode()).hexdigest()
    nc = "00000001"
    cnonce = secrets.token_hex(8)

    if qop:
        # RFC 2617 qop=auth: response haengt zusaetzlich von nc/cnonce ab,
        # um Replay-Angriffe zu erschweren.
        response = hashlib.md5(f"{ha1}:{nonce}:{nc}:{cnonce}:{qop}:{ha2}".encode()).hexdigest()
    else:
        response = hashlib.md5(f"{ha1}:{nonce}:{ha2}".encode()).hexdigest()

    fields = [
        f'username="{username}"',
        f'realm="{realm}"',
        f'nonce="{nonce}"',
        f'uri="{uri}"',
        f'response="{response}"',
    ]
    if qop:
        fields += [f"qop={qop}", f"nc={nc}", f'cnonce="{cnonce}"']
    if opaque:
        fields.append(f'opaque="{opaque}"')
    if algorithm:
        fields.append(f"algorithm={algorithm}")
    return "Digest " + ", ".join(fields)


def _build_multipart_body(boundary: str, fields: list, files: list) -> bytes:
    """Baut den Rohkoerper einer multipart/form-data-Anfrage (RFC 7578)
    von Hand zusammen - urllib (im Gegensatz zu z. B. der externen
    requests-Bibliothek) hat dafuer keine eingebaute Unterstuetzung, und
    fuer dieses eine Formular (ein Textfeld + eine Datei) lohnt sich
    keine zusaetzliche Abhaengigkeit.
    fields: Liste von (name, wert)-Tupeln (einfache Textfelder).
    files: Liste von (name, dateiname, inhalt_bytes)-Tupeln."""
    parts = []
    for name, value in fields:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    for name, filename, content in files:
        parts.append(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; '
                f'filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'
            ).encode()
        )
        parts.append(content)
        parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts)
