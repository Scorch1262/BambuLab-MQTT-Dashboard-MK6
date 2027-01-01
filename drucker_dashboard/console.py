"""Konsolenausgabe und Protokollpuffer fuer die Log-Ansicht."""

from datetime import datetime
import collections
import re
import sys
import threading


# Nutzer-gemeldet: die eigens fuer Fehlerdiagnose eingebauten
# print()-Konsolenzeilen (u. a. "[MK6] Druckstart angefordert: ...", seit
# v2.2.7) erschienen im OpenWrt-Systemlog (logread) eines per procd-
# Autostart betriebenen Routers ueberhaupt nicht, obwohl Flasks eigene
# Zugriffs-Logzeilen (GET /api/status usw.) zuverlaessig ankamen. Ursache
# (Python-Standardverhalten, keine Vermutung): schreibt ein Python-
# Programm auf eine Standardausgabe, die KEIN Terminal ist (z. B. weil
# procd sie in eine Pipe/den Log-Daemon umleitet), puffert Python
# `sys.stdout` standardmaessig BLOCKWEISE (mehrere KB) statt zeilenweise
# - print()-Aufrufe koennen dadurch lange im Puffer haengen bleiben, statt
# sofort geschrieben zu werden. Flasks Zugriffs-Log laeuft dagegen ueber
# das `logging`-Modul auf `sys.stderr`, das von dieser Umstellung nicht
# betroffen war und deshalb schon vorher zuverlaessig ankam. Fix: direkt
# beim Programmstart `sys.stdout`/`sys.stderr` explizit auf zeilenweise
# Pufferung umgestellt (`reconfigure()`, seit Python 3.7 verfuegbar) -
# betrifft ALLE bestehenden und kuenftigen print()-Diagnosezeilen im
# gesamten Programm, nicht nur die neuen aus v2.2.7, und aendert am
# Verhalten sonst nichts (nur WANN eine Zeile geschrieben wird, nicht WAS).
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except (AttributeError, ValueError):
    # z. B. wenn stdout/stderr umgeleitet und kein TextIOWrapper mehr ist
    # (kommt bei manchen eingebetteten/eingefrorenen Umgebungen vor) -
    # dann lieber ohne Zeilenpufferung weiterlaufen als abzustuerzen.
    pass


_ACCESS_LOG_RE = re.compile(r'"(?:GET|POST|PUT|DELETE|HEAD|OPTIONS|PATCH) \S+ HTTP/[\d.]+" \d{3}')


class _LogBuffer:
    def __init__(self, maxlen=2000):
        self._lines = collections.deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._seq = 0

    def add(self, text):
        ts = datetime.now().strftime("%H:%M:%S")
        with self._lock:
            for ln in str(text).splitlines():
                if ln.strip() == "":
                    continue
                # werkzeug-Zugriffszeilen ("... "GET /api/... HTTP/1.1" 200 -")
                # kommen alle paar Sekunden vom Status-Poll und wuerden die
                # wichtigen Zeilen binnen Minuten aus dem Puffer druecken.
                if _ACCESS_LOG_RE.search(ln):
                    continue
                self._seq += 1
                self._lines.append((self._seq, ts, ln))

    def since(self, seq):
        with self._lock:
            return [{"n": n, "t": t, "text": x} for (n, t, x) in self._lines if n > seq], self._seq

    def clear(self):
        with self._lock:
            self._lines.clear()


LOG_BUFFER = _LogBuffer()


class _TeeStream:
    """Schreibt weiter in den Original-Stream (kann bei Fenster-EXE None
    sein) und zusaetzlich zeilenweise in LOG_BUFFER."""

    def __init__(self, orig):
        self._orig = orig
        self._part = ""

    def write(self, data):
        try:
            if self._orig is not None:
                self._orig.write(data)
        except Exception:
            pass
        try:
            self._part += data if isinstance(data, str) else data.decode("utf-8", "replace")
            if "\n" in self._part:
                done, self._part = self._part.rsplit("\n", 1)
                LOG_BUFFER.add(done)
        except Exception:
            pass
        return len(data)

    def flush(self):
        try:
            if self._orig is not None:
                self._orig.flush()
        except Exception:
            pass

    def __getattr__(self, name):
        return getattr(self._orig, name)


if not isinstance(sys.stdout, _TeeStream):
    sys.stdout = _TeeStream(sys.stdout)
    sys.stderr = _TeeStream(sys.stderr)
