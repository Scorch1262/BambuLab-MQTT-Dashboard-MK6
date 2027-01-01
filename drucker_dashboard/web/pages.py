"""Web-Schnittstellen: pages."""

from flask import Blueprint
from flask import Response
from flask import jsonify
from flask import request
from flask import redirect
from flask import render_template
from flask import send_from_directory
import base64 as _b64
import json
import os
import urllib.parse

from drucker_dashboard.cameras import bambu_mjpeg_generator, bambu_rtsp_mjpeg_generator
from drucker_dashboard.constants import CREALITY_TYPES, LAN_TYPES, PRUSA_TYPES
from drucker_dashboard.paths import _find_ffmpeg_binary
from drucker_dashboard.printers import creality_webrtc
from drucker_dashboard.printers.ffmpeg_mjpeg import mjpeg_frames
from drucker_dashboard.printers.bambu.ftps import BAMBU_ADAPTIVE_CAMERA_FAMILIES, BAMBU_RTSPS_CAMERA_FAMILIES
from drucker_dashboard.state import dash
from drucker_dashboard.version import APP_VERSION
from drucker_dashboard.web import assets


bp = Blueprint("pages", __name__)


@bp.route("/camera/<printer_id>")
def camera_stream(printer_id):
    pcfg = dash.get_printer_cfg(printer_id)
    if not pcfg:
        return "Drucker nicht gefunden", 404
    ptype = pcfg.get("type", "bambu")

    if ptype == "bambu":
        bambu_family = pcfg.get("bambu_family", "x1")
        _conn_cam = dash.connections.get(printer_id)
        _rtsp_url_now = (_conn_cam.status.get("ipcam_rtsp_url") if _conn_cam else None) or ""
        # A2L - Kameraprotokoll nicht dokumentiert: meldet der Drucker eine rtsp(s)-URL,
        # wird RTSPS genutzt, sonst wie die A1-Serie das MJPEG-Protokoll (Port 6000).
        if bambu_family in BAMBU_RTSPS_CAMERA_FAMILIES or (
            bambu_family in BAMBU_ADAPTIVE_CAMERA_FAMILIES and str(_rtsp_url_now).startswith("rtsp")
        ):
            # X1/P1/P2/H2/X2 - RTSPS ueber FFmpeg, siehe
            # bambu_rtsp_mjpeg_generator() fuer die vollstaendige
            # Quellenlage/Begruendung der einzelnen Schritte unten.
            conn = dash.connections.get(printer_id)
            rtsp_status = conn.status.get("ipcam_rtsp_url") if conn else None
            if rtsp_status == "disable":
                return (
                    "Kamera-Livestream ist am Drucker nicht aktiviert. Bitte "
                    "zusaetzlich zum Developer Mode am Drucker-Display die "
                    'separate Einstellung "LAN Only Liveview" (teils auch '
                    '"LAN Mode Liveview" genannt) aktivieren - siehe README.'
                ), 409
            if rtsp_status is None:
                return (
                    "Kamera-Status noch nicht bekannt (noch kein vollstaendiger "
                    "MQTT-Report vom Drucker empfangen). Bitte kurz warten und "
                    "erneut versuchen."
                ), 503
            ffmpeg_path = _find_ffmpeg_binary()
            if not ffmpeg_path:
                return (
                    "FFmpeg wurde nicht gefunden (weder neben dem Programm noch "
                    "ueber PATH). Der Kamera-Stream dieser Druckerfamilie "
                    "braucht FFmpeg - siehe README."
                ), 500
            try:
                gen = bambu_rtsp_mjpeg_generator(pcfg["ip"], pcfg["access_code"], ffmpeg_path)
                # Boundary jetzt "frame" statt "ffserver" - der
                # Generator verpackt die Bilder seit v2.2.26 selbst im
                # selben Format wie bambu_mjpeg_generator() (A1-Kamera),
                # nicht mehr im (browserinkompatiblen) Rohformat von
                # FFmpegs "-f mpjpeg"-Muxer. Siehe ausfuehrliche Begruendung
                # in bambu_rtsp_mjpeg_generator().
                return Response(gen, mimetype="multipart/x-mixed-replace; boundary=frame")
            except Exception as e:
                return f"Kamera nicht erreichbar: {e}", 502
        try:
            gen = bambu_mjpeg_generator(pcfg["ip"], pcfg["access_code"], int(pcfg.get("camera_port", 6000)))
            return Response(gen, mimetype="multipart/x-mixed-replace; boundary=frame")
        except Exception as e:
            return f"Kamera nicht erreichbar: {e}", 502

    elif ptype == "octoprint":
        webcam_url = pcfg.get("webcam_url") or f"http://{pcfg['ip']}:8080/webcam/?action=stream"
        return redirect(webcam_url)

    elif ptype in LAN_TYPES:
        if pcfg.get("webcam_url"):
            return redirect(pcfg["webcam_url"])
        conn = dash.connections.get(printer_id)
        try:
            if ptype == "makerbot":
                return Response(conn.mjpeg_generator(), mimetype="multipart/x-mixed-replace; boundary=frame")
            if ptype == "anycubic_kobra":
                ffmpeg_path = _find_ffmpeg_binary()
                if not ffmpeg_path:
                    return "FFmpeg wurde nicht gefunden - die Anycubic-Kamera braucht FFmpeg.", 500
                return Response(conn.mjpeg_generator(ffmpeg_path), mimetype="multipart/x-mixed-replace; boundary=frame")
            if ptype == "elegoo_cc":
                url = conn.video_url()
                if not url.startswith("rtsp"):
                    return redirect(url)
                ffmpeg_path = _find_ffmpeg_binary()
                if not ffmpeg_path:
                    return "FFmpeg wurde nicht gefunden - diese Kamera braucht FFmpeg.", 500
                parts = urllib.parse.urlsplit(url)
                url = parts._replace(netloc=f"{pcfg['ip']}:{parts.port or 554}").geturl()
                frames = mjpeg_frames(ffmpeg_path, url, ("-rtsp_transport", "tcp"))
                return Response(frames, mimetype="multipart/x-mixed-replace; boundary=frame")
        except Exception as e:
            return f"Kamera nicht erreichbar: {e}", 502
        if ptype == "flashforge":
            return redirect(getattr(conn, "camera_url", "") or f"http://{pcfg['ip']}:8080/?action=stream")
        return "Fuer diesen Drucker ist keine Kamera bekannt - bitte eine Webcam-URL eintragen.", 404

    elif ptype.startswith("creality") and not pcfg.get("webcam_url"):
        url = creality_webrtc.mjpeg_url(pcfg["ip"])
        if url:
            return redirect(url)
        if creality_webrtc.has_webrtc(pcfg["ip"]):
            return "WEBRTC", 409  # Signal fuer das Frontend, siehe 05-cameras-history.js
        return "Kein Kamerastream gefunden - bitte eine Webcam-URL eintragen.", 502

    elif ptype == "snapmaker_u1" and not pcfg.get("webcam_url"):
        conn = dash.connections.get(printer_id)
        try:
            return Response(conn.monitor_generator(), mimetype="multipart/x-mixed-replace; boundary=frame")
        except Exception:
            # Erweiterte Firmware mit eigenem Webcam-Dienst
            return redirect(f"http://{pcfg['ip']}/webcam/?action=stream")

    elif ptype in CREALITY_TYPES:
        # Crowsnest (der bei Klipper/Moonraker-Setups uebliche Webcam-Dienst)
        # stellt seinen MJPEG-Stream typischerweise unter diesem Pfad bereit.
        webcam_url = pcfg.get("webcam_url") or f"http://{pcfg['ip']}/webcam/?action=stream"
        return redirect(webcam_url)

    elif ptype in PRUSA_TYPES:
        if pcfg.get("webcam_url"):
            return redirect(pcfg["webcam_url"])
        conn = dash.connections.get(printer_id)
        try:
            return Response(conn.mjpeg_generator(), mimetype="multipart/x-mixed-replace; boundary=frame")
        except Exception as e:
            return f"Kamera nicht erreichbar: {e}", 502

    elif ptype == "ultimaker":
        # Bei allen netzwerkfaehigen Ultimaker-Modellen mit eingebauter
        # Kamera (UM3, S-Serie) liefert der integrierte mjpg-streamer den
        # Stream ueblicherweise unter diesem Pfad.
        webcam_url = pcfg.get("webcam_url") or f"http://{pcfg['ip']}:8080/?action=stream"
        return redirect(webcam_url)

    else:
        return "Kamera-Funktion ist fuer diesen Druckertyp nicht verfuegbar.", 400


@bp.route("/camera/<printer_id>/webrtc", methods=["POST"])
def camera_webrtc(printer_id):
    pcfg = dash.get_printer_cfg(printer_id)
    if not pcfg or not pcfg.get("type", "").startswith("creality"):
        return jsonify({"error": "Kein Creality-Drucker mit dieser ID."}), 404
    sdp = str((request.get_json(silent=True) or {}).get("sdp") or "")
    if not sdp.startswith("v=0") or len(sdp) > 50_000:
        return jsonify({"error": "Ungueltiges WebRTC-Angebot."}), 400
    try:
        return jsonify({"sdp": creality_webrtc.exchange(pcfg["ip"], sdp)})
    except (OSError, ValueError, KeyError) as e:
        return jsonify({"error": f"Kamera nicht erreichbar: {e}"}), 502


_APP_ICONS = {
    180: _b64.b64decode(
        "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"
    ),
    192: _b64.b64decode(
        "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"
    ),
    512: _b64.b64decode(
        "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"
    ),
    32: _b64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAADtElEQVR42uVWTWhcVRT+zrl33nvzXt781dSfJKIppRZxISoo+BtQEJXgygouXLpSuxBc+EM3LroURLsRQRGkFYqlNSQpqAREaqnZKMQqdpFFUpMmmUwy782757iYTJqfmc6E0pVnd3+/e+455/sO3Tl4L26lMW6x3XIA22mBaG8XqXYA0F0rBBAhybTTmTavAXxLqtCuHhDgFPWGDhSs5Y2ZGz0cAOAEsyuZb8nQTgzb9sAnL/S/+lDR9PxLojj528rb31/t4oFhXFuXIw/Erz1ZufDH6p8LDd+QdEuSxOlwJffK4+Uf/1n/4tJKJWQnnWKglDkZiI0oPjj/79hMLQ5au4lALf8JUECl+aZqXUYOROOH+wYLxolAeeudbbIoUzDgVK8HgMi4hDVrTaiQdcaHanPsVA2QaW9pygRkevy5/uWnxDIpmLL15f4HFw6+xJICEPYrf50tzf2qNk+QTDT2GU6ZegMgANCcocCyIYC5kab3PzZy2zOjrrYGwITh4lQ6e+pnm4sgapk8pk75ti0GqlBVEUWO3zo3f36mFgUMNrWFxWN3zb35yNrS0jKAoujXF+fe/fRKVF6BuFpdnhgOfzo6LAJtWfdKjj2O81zwmdhIQOU4KsVhtboKoFyIyoUo9KkcGBU1hNjnPXORKJxCFJmI9fyJyckz58ZFRFXPjk2OjY2bnJeJbG7bMxddRxIJw3BqaurM6dPfnDrpef7Lo6OlSiUMQxHpWoxtYqCtweZ/qmoQBHGp9NmJE8aYuFjM5/NZljUrf/PTdeuZ3j3YKI4sC4Ng+uIlQMMgaN5+U3S92+psuC8HoO7Ec+7m9YCYmZmbJCype/idp4ODtwNI/r46fXyCLBPABGZQZ/VoE4OmdiRJvbZayzmjQDWRFw/1fc6XMXNZAbJ4427z7e/Vos8AVusuqTers/c6EBkYHDpEruCRAmsNuedA9N1s3qUCwHg8NBwcdqthjgmopjpwB3eStF0AxOxSREMffflx3tvwjwm1VJNMNoRU9XlLxzxu3knAeqaYOEruCoi7AKiqsUay2vQvU/OJzbWol4m2cpkopEm3hIbQPl+ebVSNaSPA26ZEYUlnFoWThcEf3kuXnGfoxspMhNTpYNGY+0oz18SQyvYY0L79AzuoNHX64cj+1x+tRAzS7qKshDXBVxcW35+ct7soeydAszhrqZTzxnKvouxEF9ddlOPd6dpeD4o+J5nWVXptW4iKPjvtrS/aVM09tH2qmeyxknWzh/m/N7//AZRI/v24r9hIAAAAAElFTkSuQmCC"
    ),
}


def _icon_response(size):
    resp = Response(_APP_ICONS[size], mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@bp.route("/apple-touch-icon.png")
@bp.route("/apple-touch-icon-precomposed.png")
def app_icon_apple():
    return _icon_response(180)


@bp.route("/icon-192.png")
def app_icon_192():
    return _icon_response(192)


@bp.route("/icon-512.png")
def app_icon_512():
    return _icon_response(512)


@bp.route("/favicon.ico")
@bp.route("/favicon.png")
def app_icon_favicon():
    return _icon_response(32)


@bp.route("/manifest.webmanifest")
def app_manifest():
    """Web-App-Manifest (Android/Chrome-Installation; iOS nutzt zusaetzlich
    die apple-*-Meta-Tags im <head>)."""
    data = {
        "name": "Drucker Dashboard",
        "short_name": "Drucker",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#0a0c0f",
        "theme_color": "#0a0c0f",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    return Response(json.dumps(data), mimetype="application/manifest+json")


@bp.route("/")
def index():
    return render_template("index.html", version=APP_VERSION, design=dash.design())


@bp.route("/static/app.js")
def app_javascript():
    return Response(assets.javascript(), mimetype="text/javascript", headers={"Cache-Control": "no-cache"})


@bp.route("/static/app.css")
def app_stylesheet():
    css = assets.stylesheet_v2() if request.args.get("design") == "v2" else assets.stylesheet()
    return Response(css, mimetype="text/css", headers={"Cache-Control": "no-cache"})


@bp.route("/static/schriften/<name>")
def app_font(name):
    """Mitgelieferte Schriften fuer das Design v2 (ohne Internet)."""
    return send_from_directory(os.path.join(assets.STATIC_DIR, "design", "schriften"), name)
