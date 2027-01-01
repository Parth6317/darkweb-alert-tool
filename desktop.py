"""ShadowWatch portable Windows launcher."""
import ctypes
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import webbrowser
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler

from flask import abort, jsonify, request
from PIL import Image
import pystray
from pystray._util import win32
from waitress import create_server

from desktop_worker import Monitor

ROOT = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
URL = "http://127.0.0.1:5050/"
SAMPLE = {"sources": ["https://example.com"], "keywords": ["example domain"]}


def load_settings(file):
    if not file.exists():
        with file.open("x", encoding="utf8") as stream:
            json.dump(SAMPLE, stream, indent=2)
    data = json.loads(file.read_text(encoding="utf-8-sig"))
    for key in ("sources", "keywords"):
        values = data[key]
        if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError(key)
    if not data["sources"]:
        raise ValueError("sources")
    for url in data["sources"]:
        parts = urlsplit(url)
        if (parts.scheme not in ("http", "https") or not parts.hostname
                or parts.username is not None or parts.password is not None):
            raise ValueError("sources")
    return data


def dialog(message):
    ctypes.windll.user32.MessageBoxW(None, message, "ShadowWatch", 0x10)


def launch(folder, testing):
    import app as dashboard
    import db
    import main
    import page_search
    import tor_status

    file = folder / "shadowwatch.json"
    try:
        settings = load_settings(file)
    except (ValueError, KeyError, TypeError, OSError):
        if testing:
            raise
        dialog("Check shadowwatch.json and folder write access. Use sources and keywords arrays.")
        return 1
    db.DB_FILE = folder / "alerts.db"
    main.ONION_SITES = page_search.ONION_SITES = settings["sources"]
    main.KEYWORDS = settings["keywords"]
    tor_file = folder / ".tor-home"
    if tor_file.is_file() and not testing:
        tor_status.home = Path(tor_file.read_text(encoding="utf-8-sig").strip())
    db.init_db()
    app = dashboard.app
    app.config.update(DESKTOP=True, DESKTOP_SITES=settings["sources"],
                      SESSION_COOKIE_NAME="shadowwatch_desktop")
    worker = Monitor(main.run)

    @app.route("/api/desktop", methods=["GET", "POST"])
    def desktop_status():
        if request.method == "POST":
            action = request.form.get("action")
            if action == "stop":
                worker.stop()
            elif action == "once":
                worker.start()
            elif action == "start" and request.form.get("minutes") in ("15","30","60","120"):
                worker.start(int(request.form["minutes"]))
            else:
                abort(400)
        return jsonify(worker.status())

    server = create_server(app, host="127.0.0.1", port=0 if testing else 5050)
    origin = f"http://127.0.0.1:{server.effective_port}/"
    threading.Thread(target=server.run, daemon=True).start()
    if not testing:
        tor_status.start()

    def open_dashboard():
        webbrowser.open(origin)

    def quit_desktop(icon):
        worker.stop()
        icon.stop()

    item = pystray.MenuItem
    menu = pystray.Menu(
        item("Open dashboard", open_dashboard, default=True),
        item("View reports", lambda: webbrowser.open(origin+"#reports")),
        pystray.Menu.SEPARATOR,
        item(lambda _: worker.status()["message"], None, enabled=False),
        item("Scan once", lambda: worker.start(), enabled=lambda _: not worker.status()["active"]),
        item("Start every 30 minutes", lambda: worker.start(30),
             enabled=lambda _: not worker.status()["active"]),
        item("Stop monitoring", worker.stop, enabled=lambda _: worker.status()["active"]),
        item("Open settings file", lambda: os.startfile("notepad.exe", arguments=f'"{file}"')),
        pystray.Menu.SEPARATOR,
        item("Quit ShadowWatch", quit_desktop),
    )
    icon_file = Path(__file__).with_name("shadowwatch.ico")
    image = Image.open(icon_file).convert("RGBA")
    class Tray(pystray.Icon):
        def _on_notify(self, wparam, lparam):
            if lparam == win32.WM_RBUTTONUP:
                self.update_menu()
            return super()._on_notify(wparam, lparam)

    tray = Tray("ShadowWatch", image, "ShadowWatch", menu)
    success = threading.Event()

    def setup(icon):
        icon.visible = True
        if not testing:
            open_dashboard()
            return
        try:
            client = build_opener(ProxyHandler({}))
            for path, expected in [("", b"DESKTOP MONITOR"), ("static/desktop.js", b"worker-status"),
                                   ("reports/weekly.pdf", b"%PDF"), ("demo", b"demo-0"),
                                   ("api/desktop", b"Paused")]:
                with client.open(origin+path, timeout=8) as response:
                    if expected not in response.read():
                        raise RuntimeError(path)
            success.set()
        finally:
            icon.stop()

    try:
        tray.run(setup=setup)
    finally:
        worker.stop()
        server.task_dispatcher.shutdown()
        server.close()
    return int(testing and not success.is_set())


def entry():
    testing = "--self-test" in sys.argv
    if testing:
        with tempfile.TemporaryDirectory() as temp:
            return launch(Path(temp), True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(None, False, "Local\\ShadowWatchDesktop5050")
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        webbrowser.open(URL)
        return 0
    try:
        return launch(ROOT, False)
    except OSError:
        dialog("Cannot start. Check folder permissions and that local port 5050 is free.")
        return 1
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


if __name__ == "__main__":
    sys.exit(entry())
