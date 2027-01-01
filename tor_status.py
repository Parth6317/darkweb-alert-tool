"""Local proxy diagnostics and opt-in Windows portable client supervision."""
import hashlib
import os
from pathlib import Path
import re
import socket
import subprocess
import threading
from urllib.parse import urlsplit

import page_search

DEFAULT = "socks5h://127.0.0.1:9050"
# This project's verified Windows x64 Tor Expert Bundle 16.0.4.
EXPECTED = "67a4e82af0ff88e04d0cda06d185ce9f140001f182d485295f6e0442925abf43"
location = Path(__file__).with_name(".tor-home")
home = Path(location.read_text(encoding="utf-8-sig").strip()) if location.is_file() else None
managed = False
notice = ""


def proxy():
    return os.getenv("TOR_PROXY") or page_search.TOR_PROXY


def listening():
    try:
        address = urlsplit(proxy())
        if address.scheme != "socks5h" or not address.hostname or not address.port:
            return False
        with socket.create_connection((address.hostname, address.port), timeout=1) as sock:
            sock.sendall(bytes([5, 1, 2 if address.username else 0]))
            return sock.recv(2) in (bytes([5, 0]), bytes([5, 2]))
    except (OSError, ValueError):
        return False


def status():
    online = listening()
    progress = None
    if online and home and proxy() == DEFAULT:
        try:
            with (home / "tor.log").open("rb") as log:
                log.seek(max(0, log.seek(0, 2) - 65536))
                values = re.findall(rb"Bootstrapped (\d+)%", log.read())
                if values:
                    progress = int(values[-1])
        except OSError:
            pass
    return dict(online=online, progress=progress, managed=managed, notice=notice)


def supervise():
    global notice
    child = None
    while True:
        try:
            if not listening() and (child is None or child.poll() is not None):
                exe = home / "tor" / "tor.exe"
                if hashlib.sha256(exe.read_bytes()).hexdigest() != EXPECTED:
                    notice = "Portable client changed. Verify the installation before restarting."
                    return
                with (home / "tor.log").open("wb") as log:
                    child = subprocess.Popen(
                        [str(exe), "--DataDirectory", "state", "--SocksPort",
                         "127.0.0.1:9050", "--GeoIPFile", "data/geoip",
                         "--GeoIPv6File", "data/geoip6"],
                        cwd=home, stdout=log, stderr=subprocess.STDOUT,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                notice = ""
        except OSError:
            notice = "Portable client could not start. Check the local installation."
        threading.Event().wait(30)


def start():
    global managed
    if os.name == "nt" and home and proxy() == DEFAULT and not managed:
        managed = True
        threading.Thread(target=supervise, daemon=True).start()
