import threading
import time
import unittest
from unittest.mock import Mock, patch

from desktop_worker import Monitor
import main


class DesktopTest(unittest.TestCase):
    def wait_idle(self, monitor):
        end = time.monotonic() + 2
        while monitor.status()["active"] and time.monotonic() < end:
            time.sleep(0.01)
        self.assertFalse(monitor.status()["active"])

    def test_repeated_start_and_stop(self):
        ready = threading.Event()
        def scan(cancel):
            ready.set()
            cancel.wait(2)
            return 0
        monitor = Monitor(scan)
        self.assertFalse(monitor.status()["active"])
        self.assertTrue(monitor.start(30))
        self.assertTrue(ready.wait(1))
        self.assertFalse(monitor.start())
        self.assertEqual(monitor.status()["interval"], 30)
        monitor.stop()
        self.wait_idle(monitor)
        self.assertEqual(monitor.status()["message"], "Paused")

    def test_single_and_error(self):
        scan = Mock(side_effect=[RuntimeError("private"), 2])
        monitor = Monitor(scan)
        with self.assertRaises(ValueError):
            monitor.start(-5)
        monitor.start()
        self.wait_idle(monitor)
        self.assertNotIn("private", monitor.status()["message"])
        monitor.start()
        self.wait_idle(monitor)
        self.assertIn("2 failed", monitor.status()["message"])
        self.assertEqual(scan.call_count, 2)

    def test_interrupt_interval_wait(self):
        done = threading.Event()
        monitor = Monitor(lambda cancel: done.set())
        monitor.start(60)
        self.assertTrue(done.wait(1))
        monitor.stop()
        self.wait_idle(monitor)

    @patch("main.preferences", return_value=(True,True))
    @patch("main.ONION_SITES", ["https://first.invalid","https://second.invalid"])
    @patch("main.record_check")
    @patch("main.fetch_onion")
    def test_stop_during_fetch(self, fetch, save, preferences):
        cancel = threading.Event()
        fetch.side_effect = lambda _: cancel.set()
        main.run(cancel)
        fetch.assert_called_once()
        save.assert_not_called()



@unittest.skipUnless(__import__("sys").platform=="win32", "Windows launcher")
class DesktopConfigTest(unittest.TestCase):
    def test_settings_create_and_preserve(self):
        import tempfile
        from pathlib import Path
        from desktop import load_settings
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"shadowwatch.json"
            self.assertEqual(load_settings(path)["sources"], ["https://example.com"])
            path.write_text('{"sources":["https://fixture.invalid"],"keywords":[]}')
            self.assertEqual(load_settings(path)["keywords"], [])
            path.write_text('{"sources":["file:///test"],"keywords":[]}')
            with self.assertRaises(ValueError):
                load_settings(path)
