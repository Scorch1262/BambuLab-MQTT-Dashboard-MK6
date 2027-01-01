"""Anbindung externer Dienste: preform."""

import os
import shutil
import socket
import subprocess
import threading
import urllib.parse

from drucker_dashboard.constants import DEFAULT_CONFIG, FORMLABS_TYPES
from drucker_dashboard.paths import program_dir


# ----------------------------------------------------------------------
# Zentrale Verwaltung aller Drucker-Verbindungen
# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
# PreFormServer vom Dashboard aus starten/stoppen
#
# Der PreFormServer ist Formlabs-Software, wird separat von PreForm geladen
# (Formlabs: "API downloads and release notes") und nennt in der Doku KEINE
# Weitergabebedingungen - er wird deshalb NICHT mitgeliefert, sondern hier nur
# gestartet. Dokumentierte Aufrufe (developer.formlabs.com):
#   Windows: C:\PreFormServer\PreFormServer.exe --port 44388
#   macOS:   /Applications/PreFormServer.app/Contents/MacOS/PreFormServer --port 44388
#   Docker:  formlabs/preform-server:release-latest (-p 127.0.0.1:44388:44388 --port 44388)
# "READY FOR INPUT" in der Ausgabe = bereit. Nur fuer localhost-Adressen.
# ----------------------------------------------------------------------
PREFORM_DOCKER_IMAGE = "formlabs/preform-server:release-latest"


PREFORM_DOCKER_NAME = "mk6-preformserver"


class PreFormServerManager:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self._lock = threading.Lock()
        self._proc = None
        self._mode = None
        self.state = "stopped"  # stopped | starting | ready | error | external
        self.message = ""
        self.log = []

    # --- Hilfen
    def _port_host(self):
        u = urllib.parse.urlparse(self.cfg.get("preform_server") or DEFAULT_CONFIG["preform_server"])
        return (u.hostname or "localhost"), (u.port or 44388)

    def _is_local(self):
        return self._port_host()[0] in ("localhost", "127.0.0.1", "::1")

    def _reachable(self):
        host, port = self._port_host()
        try:
            with socket.create_connection((host, port), timeout=0.6):
                return True
        except OSError:
            return False

    @staticmethod
    def bundled_exe():
        """Vom GitHub-Actions-Build mitgelieferter PreFormServer - liegt
        im selben Ordner wie die Dashboard-exe (wie ffmpeg/FtpsUploadHelper)."""
        b = program_dir()
        for rel in (
            ("PreFormServer.exe",),
            ("PreFormServer",),
            ("PreFormServer.app", "Contents", "MacOS", "PreFormServer"),
            ("PreFormServer", "PreFormServer.exe"),
            ("PreFormServer", "PreFormServer"),
        ):
            p = os.path.join(b, *rel)
            if os.path.isfile(p):
                return p
        return None

    def maybe_autostart(self):
        """Startet den Server automatisch, wenn (a) "enabled" gesetzt ist oder
        (b) ein mitgelieferter PreFormServer neben dem Programm liegt UND
        mindestens ein Formlabs-Drucker (nicht Wash/Cure-only ist egal - alle
        Formlabs-Typen) eingerichtet ist. Nichts zu tun fuer den Nutzer."""
        if os.environ.get("MK6_NO_PREFORM_AUTOSTART"):
            return False
        pa = self.cfg.get("preform_autostart") or {}
        has_fl = any(p.get("type") in FORMLABS_TYPES for p in self.cfg.get("printers", []))
        if pa.get("enabled") or (self.bundled_exe() and has_fl):
            if self._proc is None or self._proc.poll() is not None:
                return self.start()
            return True
        return False

    def detect_exe(self):
        cand = [
            (self.cfg.get("preform_autostart") or {}).get("exe", ""),
            self.bundled_exe() or "",
            os.environ.get("PREFORM", ""),
            r"C:\PreFormServer\PreFormServer.exe",
            "/Applications/PreFormServer.app/Contents/MacOS/PreFormServer",
        ]
        for c in cand:
            c = (c or "").strip().strip('"')
            if c and os.path.isfile(c):
                return c
        return None

    def info(self):
        if self.state in ("stopped", "error") and self._reachable():
            st = "external"
        else:
            st = self.state
        return {
            "state": st,
            "message": self.message,
            "mode": self._mode,
            "enabled": bool((self.cfg.get("preform_autostart") or {}).get("enabled")),
            "exe": (self.cfg.get("preform_autostart") or {}).get("exe", ""),
            "exe_found": self.detect_exe(),
            "bundled": bool(self.bundled_exe()),
            "docker": bool(shutil.which("docker")),
            "local": self._is_local(),
            "log": self.log[-15:],
        }

    # --- Start/Stopp
    def start(self):
        with self._lock:
            if not self._is_local():
                self.state, self.message = (
                    "error",
                    "preform_server zeigt nicht auf diesen Rechner (localhost) - Autostart nicht moeglich.",
                )
                return False
            if self._proc is not None and self._proc.poll() is None:
                return True
            if self._reachable():
                self.state, self.message = "external", "Ein PreFormServer laeuft bereits (extern gestartet)."
                return True
            _host, port = self._port_host()
            exe = self.detect_exe()
            if exe:
                cmd, self._mode = [exe, "--port", str(port)], "exe"
            elif shutil.which("docker"):
                cmd = [
                    "docker",
                    "run",
                    "--rm",
                    "--name",
                    PREFORM_DOCKER_NAME,
                    "-p",
                    "127.0.0.1:%d:%d" % (port, port),
                    PREFORM_DOCKER_IMAGE,
                    "--port",
                    str(port),
                ]
                self._mode = "docker"
            else:
                self.state = "error"
                self.message = (
                    "Weder PreFormServer (Pfad eintragen) noch Docker gefunden. "
                    "PreFormServer von Formlabs laden: developer.formlabs.com/resources/downloads"
                )
                return False
            self.log = []
            try:
                kw = {"start_new_session": True} if os.name != "nt" else {}
                self._proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", **kw
                )
            except Exception as e:
                self.state, self.message = "error", "Start fehlgeschlagen: %s" % e
                return False
            self.state, self.message = "starting", "PreFormServer startet ..."
            threading.Thread(target=self._reader, args=(self._proc,), daemon=True).start()
            return True

    def _reader(self, proc):
        try:
            for line in proc.stdout:
                line = line.rstrip()
                if not line:
                    continue
                self.log.append(line[:300])
                self.log = self.log[-60:]
                if "READY FOR INPUT" in line:
                    self.state, self.message = "ready", "PreFormServer laeuft."
        except Exception:
            pass
        rc = proc.wait()
        if self._proc is proc:
            self._proc = None
            if self.state != "stopped":
                self.state = "error" if rc else "stopped"
                self.message = "PreFormServer beendet (Code %s)." % rc

    def stop(self):
        with self._lock:
            proc, mode = self._proc, self._mode
            self.state, self.message = "stopped", ""
            if proc is not None and proc.poll() is None:
                try:
                    if mode == "docker":
                        subprocess.run(
                            ["docker", "stop", PREFORM_DOCKER_NAME],
                            timeout=20,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                    # ganzen Prozessbaum beenden (Kindprozesse des Servers)
                    if os.name == "nt":
                        subprocess.run(
                            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                            timeout=20,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                    else:
                        import signal

                        try:
                            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                        except Exception:
                            proc.terminate()
                    proc.wait(timeout=10)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            self._proc = None
