"""Kamera neuerer Creality-Firmware (K1C/K1 Max 2025, K2-Reihe u. a.): WebRTC statt MJPEG.

Signalisierung wie in AlexxIT/go2rtc (internal/webrtc/client_creality.go). Das Dashboard reicht
nur Angebot und Antwort weiter; das Video laeuft direkt vom Drucker zum Browser.
"""

import base64
import json
import socket
import urllib.request

SIGNAL_PORT = 8000


def mjpeg_url(ip: str):
    """Erste erreichbare MJPEG-Adresse eines Klipper-Webcamdienstes oder None."""
    for url in (f"http://{ip}/webcam/?action=stream", f"http://{ip}:8080/?action=stream"):
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if "multipart" in resp.headers.get("Content-Type", ""):
                    return url
        except OSError:
            continue
    return None


def has_webrtc(ip: str) -> bool:
    try:
        with socket.create_connection((ip, SIGNAL_PORT), timeout=2):
            return True
    except OSError:
        return False


def fix_answer(sdp: str) -> str:
    """Die Antwort des Druckers enthaelt einen ungueltigen ersten Codec-Eintrag und x-google-Parameter."""
    lines = sdp.split("\r\n")
    bad = None
    for i, line in enumerate(lines):
        if line.startswith("m=video"):
            parts = line.split(" ")
            if len(parts) > 4:
                bad = parts.pop(3)
                lines[i] = " ".join(parts)
            break
    skip = (f"a=rtpmap:{bad} ", f"a=fmtp:{bad} ", f"a=rtcp-fb:{bad} ") if bad else ()
    kept = [x for x in lines if not x.startswith(skip) and not (x.startswith("a=fmtp:") and "x-google" in x)]
    return "\r\n".join(kept)


def exchange(ip: str, offer_sdp: str) -> str:
    body = base64.b64encode(json.dumps({"type": "offer", "sdp": offer_sdp}).encode())
    req = urllib.request.Request(
        f"http://{ip}:{SIGNAL_PORT}/call/webrtc_local", data=body, headers={"Content-Type": "plain/text"}
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        answer = json.loads(base64.b64decode(resp.read(1_000_000)))
    return fix_answer(answer["sdp"])
