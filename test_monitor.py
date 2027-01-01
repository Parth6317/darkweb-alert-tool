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

    @patch("app.dashboard", side_effect=AssertionError("Demo read live alerts"))
    @patch("page_search.sources", side_effect=AssertionError("Demo read sources"))
    def test_demo_isolation(self, sources, dashboard):
        response = self.client.get("/demo")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'data-id="demo-0"', response.data)
        self.assertIn(b"Atlas Labs", response.data)
        self.assertIn(b'data-value="Critical"', response.data)
        self.assertNotIn(b'/reports/alerts.csv', response.data)
        self.assertNotIn(b'page-search', response.data)
        self.assertFalse(db.DB_FILE.exists())

    def test_live_view_excludes_samples(self):
        response = self.client.get("/")
        self.assertNotIn(b'data-id="demo-', response.data)
        self.assertIn(b'data-key="analytics"', response.data)
        self.assertIn(b'data-key="settings"', response.data)

    @patch("main.send_alert")
    @patch("main.ONION_SITES", ["https://fixture.invalid"])
    @patch("main.KEYWORDS", [])
    @patch("main.fetch_onion", side_effect=["someone@example.org", "someone@example.org",
                                          None, "no mention", "someone@example.org"])
    def test_watchlist_lifecycle(self, fetch, send):
        import exposure
        data = dict(kind="email", value="Someone@Example.org", csrf="test")
        self.assertEqual(self.client.post("/api/watchlist", data=data).status_code, 201)
        self.assertEqual(self.client.post("/api/watchlist", data=data).status_code, 409)
        for expected in [1, 1, 1, 0, 1]:
            main.run()
            self.assertEqual(exposure.summary()[0]["present"], expected)
        self.assertEqual(send.call_count, 2)
        self.assertNotIn("someone", str(send.call_args_list))
        page = self.client.get("/exposure")
        self.assertNotIn(b"someone@", page.data)
        self.assertIn(b"s***@example.org", page.data)
        self.assertEqual(self.client.get("/api/alerts").json, [])
        path = "/api/watchlist/1/remove"
        self.assertEqual(self.client.post(path).status_code, 403)
        self.assertEqual(self.client.post(path, data={"csrf":"test"}).status_code, 204)
        self.assertEqual(exposure.summary(), [])
        exposure.add("email", "someone@example.org")
        self.assertIsNone(exposure.summary()[0]["seen"])

    def test_identifier_boundaries(self):
        import exposure
        exposure.add("domain", "example.org")
        exposure.add("username", "atlas")
        self.assertEqual(exposure.check_local("source", "notexample.org example.org.io atlas2"), 0)
        self.assertEqual(exposure.check_local("source", "support.example.org and @Atlas."), 2)
        for value in ["http://test.org", "example", "x..com"]:
            with self.assertRaises(ValueError):
                exposure.validate("domain", value)

    @patch("exposure.requests.get")
    def test_consent_and_key_required(self, get):
        import os
        body = dict(csrf="test", email="demo@example.org")
        with patch.dict(os.environ, HIBP_API_KEY=""):
            self.assertEqual(self.client.post("/api/exposure",data=body).status_code,400)
            body["consent"]="yes"
            self.assertEqual(self.client.post("/api/exposure",data=body).status_code,502)
        get.assert_not_called()

    @patch("exposure.requests.get")
    def test_lookup_status_and_privacy(self, get):
        import os
        data = dict(csrf="test", email="name+tag@example.org", consent="yes")
        with patch.dict(os.environ, HIBP_API_KEY="test-secret"):
            get.return_value.status_code = 200
            get.return_value.json.return_value = [dict(Title="Fixture", BreachDate="2020-01-01",
                                                       DataClasses=["Passwords"], Description="private")]
            response = self.client.post("/api/exposure",data=data)
            self.assertEqual(response.json["breaches"][0]["name"], "Fixture")
            self.assertNotIn(b"private", response.data)
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            self.assertIn("name%2Btag%40",get.call_args.args[0])
            get.return_value.status_code = 404
            self.assertEqual(self.client.post("/api/exposure",data=data).json["breaches"], [])
            for code in [401,403,429,503]:
                get.return_value.status_code = code
                self.assertEqual(self.client.post("/api/exposure",data=data).status_code,502)
            get.side_effect = requests.Timeout("test-secret")
            self.assertNotIn(b"test-secret",self.client.post("/api/exposure",data=data).data)
        self.assertFalse(db.DB_FILE.exists())

    def test_weekly_windows(self):
        from datetime import date
        import sqlite3
        import weekly
        db.init_db()
        with sqlite3.connect(db.DB_FILE) as conn:
            conn.executemany("INSERT INTO alerts(keyword,site,timestamp) VALUES('test','local',?)",
                             [(f"2027-01-{d:02} 23:59:59",) for d in (1,7,8,14,15)])
        conn.close()
        db.review(3, "Resolved", "High")
        db.review(4, "Investigating", "Critical")
        data = weekly.summary(today=date(2027,1,14))
        self.assertEqual((data["total"],data["previous"],data["urgent"],data["active"]), (2,2,1,1))
        self.assertEqual(data["levels"]["High"],1)
        self.assertEqual(len(data["days"]),7)
        self.assertEqual(weekly.summary(1,date(2027,1,14))["end"],"2027-01-07")

    def test_weekly_watch_history(self):
        import exposure
        import weekly
        exposure.add("email","private@example.org")
        self.assertEqual(weekly.summary()["coverage"],0)
        for text in ["private@example.org", "no matches", "other"]:
            exposure.check_local("source",text)
        data = weekly.summary()
        self.assertEqual((data["coverage"],data["checked"],data["matched"]), (1,1,1))
        self.assertNotIn("private@",str(data))
        exposure.remove(1)
        self.assertEqual(weekly.summary()["coverage"],0)

    def test_weekly_download(self):
        for value in ["-1","12","abc"]:
            self.assertEqual(self.client.get("/reports/weekly.pdf?week="+value).status_code,400)
        pdf = self.client.get("/reports/weekly.pdf")
        self.assertEqual(pdf.mimetype, "application/pdf")
        self.assertTrue(pdf.data.startswith(b"%PDF"))
        self.assertIn("attachment",pdf.headers["Content-Disposition"])
        self.assertEqual(self.client.get("/reports/weekly.json").json["total"],0)
        self.assertNotIn(b'reports.js', self.client.get('/demo').data)
