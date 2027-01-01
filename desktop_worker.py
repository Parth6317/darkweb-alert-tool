"""Single background worker shared by dashboard controls and Windows tray."""
from datetime import datetime, timedelta
import threading


class Monitor:
    def __init__(self, scan):
        self.scan = scan
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.thread = None
        self.interval = 0
        self.message = "Paused"

    def status(self):
        with self.lock:
            busy = self.thread is not None
            return {"active": busy, "interval": self.interval,
                    "message": "Stopping after current request" if busy and self.cancel.is_set()
                    else self.message}

    def start(self, minutes=0):
        if minutes not in (0, 15, 30, 60, 120):
            raise ValueError("Unsupported interval")
        with self.lock:
            if self.thread:
                return False
            self.cancel.clear()
            self.interval = minutes
            self.message = "Starting"
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
            return True

    def stop(self):
        self.cancel.set()

    def _run(self):
        result = "Paused"
        try:
            while not self.cancel.is_set():
                with self.lock:
                    self.message = "Checking sources"
                failures = self.scan(self.cancel)
                result = f"Finished at {datetime.now():%H:%M} / {failures or 0} failed"
                if not self.interval:
                    break
                due = datetime.now() + timedelta(minutes=self.interval)
                with self.lock:
                    self.message = f"{result} / Next check {due:%H:%M}"
                self.cancel.wait(self.interval * 60)
        except Exception:
            result = "Scan stopped. Check the configuration and database."
        finally:
            with self.lock:
                self.message = "Paused" if self.cancel.is_set() else result
                self.interval = 0
                self.thread = None
