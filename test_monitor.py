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
            sess["csrf"] = "test"

    def test_direct_access(self):
        client = app.test_client()
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Alert overview", response.data)
        self.assertEqual(client.get("/api/alerts").status_code, 200)
        with client.session_transaction() as sess:
            token = sess["csrf"]
        self.assertEqual(client.post("/notifications", data={"csrf": token}).status_code, 302)
        self.assertEqual(client.get("/", base_url="http://outside.invalid").status_code, 400)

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
        self.assertEqual(app.test_client().get("/reports/alerts.csv").status_code, 200)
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
        self.assertEqual(client.get("/healthz").json, {"status": "ok"})
        with patch.object(db, "DB_FILE", db.DB_FILE.parent):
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

    @patch("page_search.ONION_SITES", ["http://fixture.onion/"])
    @patch("page_search.requests.Session.get")
    def test_page_search(self, get):
        response = get.return_value.__enter__.return_value
        response.status_code = 200
        response.headers = {"Content-Type": "text/html"}
        response.iter_content.return_value = [b"<script>a.b</script><p>A.B aXb a.b</p>"]
        data = dict(csrf="test", source="http://fixture.onion/", query="a.b")
        result = self.client.post("/api/search", data=data)
        self.assertEqual(result.json["count"], 2)
        self.assertEqual(get.call_args.args, (data["source"],))
        self.assertFalse(get.call_args.kwargs["allow_redirects"])
        self.assertTrue(get.call_args.kwargs["proxies"]["http"].startswith("socks5h://"))
        self.assertFalse(db.DB_FILE.exists())
        data["query"] = "other"
        self.assertEqual(self.client.post("/api/search", data=data).json["count"], 0)
        response.status_code = 302
        self.assertEqual(self.client.post("/api/search", data=data).status_code, 502)
        get.side_effect = requests.Timeout()
        self.assertEqual(self.client.post("/api/search", data=data).status_code, 502)

    @patch("page_search.ONION_SITES", ["http://fixture.onion/"])
    @patch("page_search.requests.Session.get")
    def test_search_rejects_invalid_input(self, get):
        data = dict(source="http://fixture.onion/", query="sample")
        self.assertEqual(self.client.post("/api/search", data=data).status_code, 403)
        data["csrf"] = "test"
        for value in ["", "  ", "a"*161]:
            self.assertEqual(self.client.post("/api/search", data=dict(data, query=value)).status_code, 400)
        for url in ["http://other.onion/", "https://example.org/.onion"]:
            self.assertEqual(self.client.post("/api/search", data=dict(data, source=url)).status_code, 400)
        get.assert_not_called()

    @patch("page_search.requests.Session.get")
    def test_phrase_boundaries(self, get):
        from page_search import search_page
        response = get.return_value.__enter__.return_value
        response.status_code = 200
        response.headers = {"Content-Type": "text/plain"}
        response.encoding = "utf8"
        response.iter_content.return_value = [b"monitor TOR tor-browser"]
        url = "http://fixture.onion/"
        self.assertEqual(search_page(url, "tor")["count"], 3)
        result = search_page(url, "tor", "exact")
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["excerpts"][0]["hit"], "TOR")

    @patch("tor_status.listening", return_value=False)
    def test_proxy_offline(self, listening):
        status = self.client.get("/api/tor").json
        self.assertFalse(status["online"])
        self.assertIsNone(status["progress"])

    @patch("tor_status.socket.create_connection")
    def test_proxy_protocol(self, connect):
        import tor_status
        sock = connect.return_value.__enter__.return_value
        sock.recv.return_value = b"HT"
        self.assertFalse(tor_status.listening())
        sock.recv.return_value = bytes([5, 0])
        self.assertTrue(tor_status.listening())
