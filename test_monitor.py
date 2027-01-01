import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests
import db
import main
from app import app


class MonitorTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        database = patch.object(db, "DB_FILE", Path(folder.name) / "test.db")
        database.start()
        self.addCleanup(database.stop)
        self.client = app.test_client()
        with self.client.session_transaction() as sess:
            sess.update(signed_in=True, csrf="test")

    def test_auth(self):
        client = app.test_client()
        self.assertEqual(client.get("/").status_code, 302)
        self.assertEqual(client.get("/api/alerts").status_code, 401)
        client.get("/login")
        with client.session_transaction() as sess:
            token = sess["csrf"]
        with patch.dict(app.config, PASSWORD="example"):
            for password, code in [("wrong", 401), ("example", 200)]:
                client.post("/login", data=dict(password=password, csrf=token))
                self.assertEqual(client.get("/api/alerts").status_code, code)

    def test_review(self):
        db.init_db()
        db.record_check("source", ["test"])
        url = "/api/alerts/1"
        data = dict(status="Resolved", severity="High")
        self.assertEqual(self.client.post(url, data=data).status_code, 403)
        data["csrf"] = "test"
        self.assertEqual(self.client.post(url, data=data).status_code, 204)
        data["severity"] = "invalid"
        self.assertEqual(self.client.post(url, data=data).status_code, 400)
        result = self.client.get("/api/alerts").json[0]
        self.assertEqual((result["status"], result["severity"]), ("Resolved", "High"))

    def test_fresh_dashboard(self):
        self.assertIn(b"No checks recorded", self.client.get("/").data)
        self.assertEqual(self.client.get("/api/alerts").json, [])

    def test_repeat_failure_and_reappearance(self):
        db.init_db()
        for matches, expected in [(["Test", "Test"], 1), (None, 0), (["test"], 0),
                                  ([], 0), (["test"], 1)]:
            self.assertEqual(len(db.record_check("demo", matches)), expected)
        self.assertEqual(len(self.client.get("/api/alerts").json), 2)

    @patch("main.ONION_SITES", ["https://example.invalid"])
    @patch("main.KEYWORDS", ["private"])
    @patch("main.send_alert")
    @patch("main.fetch_onion", return_value="<p>PRIVATE</p>")
    def test_notification(self, fetch, send):
        main.run()
        main.run()
        send.assert_called_once()
        self.assertNotIn("private", str(send.call_args))
        self.assertIn(b"Matches found", self.client.get("/").data)

    @patch("scraper.requests.get")
    def test_http_failure(self, get):
        get.return_value.raise_for_status.side_effect = requests.HTTPError()
        self.assertIsNone(main.fetch_onion("https://example.invalid"))

    def test_history(self):
        db.init_db()
        db.record_check("demo", ["test"])
        self.assertFalse(db.review(2, "Resolved", "High"))
        db.review(1, "Investigating", "High")
        db.review(1, "Investigating", "High")
        db.review(1, "Resolved", "Low")
        events = self.client.get("/api/alerts/1/history").json
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["old_severity"], "High")
        self.assertEqual(events[1]["old_status"], "Open")

    def test_download(self):
        import csv
        self.assertEqual(app.test_client().get("/reports/alerts.csv").status_code, 302)
        db.init_db()
        db.record_check("a,b", ["=1+1"])
        response = self.client.get("/reports/alerts.csv")
        rows = list(csv.reader(response.text.splitlines()))
        self.assertEqual(rows[1][2:4], ["a,b", "'=1+1"])

    @patch("main.ONION_SITES", ["source1", "source2"])
    @patch("main.KEYWORDS", ["sample"])
    @patch("main.fetch_onion", side_effect=["sample", None])
    @patch("main.send_alert")
    def test_preferences(self, send, fetch):
        self.assertEqual(db.preferences(), (1, 0))
        self.assertEqual(self.client.post("/notifications").status_code, 403)
        self.client.post("/notifications", data={"csrf": "test", "failures": "on"})
        self.assertEqual(db.preferences(), (0, 1))
        main.run()
        send.assert_called_once()
        self.assertIn("failed", send.call_args.args[0])
        self.assertEqual(len(db.dashboard()[0]), 1)

    @patch("main.run")
    @patch("main.time.sleep", side_effect=[None, KeyboardInterrupt])
    def test_schedule(self, sleep, run):
        with self.assertRaises(KeyboardInterrupt):
            main.schedule(15)
        self.assertEqual(run.call_count, 2)
        sleep.assert_called_with(900)

    def test_health(self):
        client = app.test_client()
        with patch.dict(app.config, PASSWORD="local"):
            self.assertEqual(client.get("/healthz").json, {"status": "ok"})
            with patch.object(db, "DB_FILE", db.DB_FILE.parent):
                self.assertEqual(client.get("/healthz").status_code, 503)
        with patch.dict(app.config, PASSWORD=None):
            self.assertEqual(client.get("/healthz").status_code, 503)

    def test_backup_and_recovery(self):
        from maintenance import snapshot
        db.init_db()
        db.record_check("sample", ["alpha"])
        db.review(1, "Resolved", "High")
        db.set_preferences(False, True)
        copy = db.DB_FILE.with_name("copy.db")
        recovered = db.DB_FILE.with_name("restored.db")
        snapshot(db.DB_FILE, copy)
        db.record_check("second", ["beta"])
        with self.assertRaises(FileExistsError):
            snapshot(copy, db.DB_FILE)
        self.assertEqual(len(db.dashboard()[0]), 2)
        snapshot(copy, recovered)
        with patch.object(db, "DB_FILE", recovered):
            rows, _ = db.dashboard()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["status"], "Resolved")
            self.assertEqual(db.history(1)[0]["severity"], "High")
            self.assertEqual(db.preferences(), (0, 1))
            self.assertEqual(db.record_check("sample", ["alpha"]), [])

    def test_invalid_backup(self):
        import sqlite3
        from maintenance import snapshot
        db.DB_FILE.write_bytes(b"not a database")
        output = db.DB_FILE.with_name("restore.db")
        with self.assertRaises(sqlite3.DatabaseError):
            snapshot(db.DB_FILE, output)
        self.assertFalse(output.exists())
