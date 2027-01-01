import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

DB_FILE = Path(os.getenv("ALERTS_DB") or Path(__file__).with_name("alerts.db"))


def init_db():
    with closing(sqlite3.connect(DB_FILE)) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                site TEXT, keyword TEXT, timestamp TEXT
            );
            CREATE TABLE IF NOT EXISTS reviews (
                alert_id INTEGER PRIMARY KEY REFERENCES alerts(id),
                status TEXT NOT NULL, severity TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY, alert_id INTEGER NOT NULL,
                old_status TEXT, old_severity TEXT, status TEXT, severity TEXT,
                changed TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE INDEX IF NOT EXISTS audit_by_alert ON audit(alert_id,id);
            CREATE TABLE IF NOT EXISTS preferences (
                id INTEGER PRIMARY KEY CHECK(id=1), matches INTEGER, failures INTEGER
            );
            INSERT OR IGNORE INTO preferences VALUES(1,1,0);
            CREATE TABLE IF NOT EXISTS watchlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL, value TEXT NOT NULL UNIQUE
            );
            CREATE TABLE IF NOT EXISTS sightings (
                watch_id INTEGER REFERENCES watchlist(id) ON DELETE CASCADE,
                source TEXT, checked TEXT NOT NULL, seen TEXT, present INTEGER NOT NULL,
                PRIMARY KEY(watch_id,source)
            );
            CREATE TABLE IF NOT EXISTS watch_days (
                watch_id INTEGER REFERENCES watchlist(id) ON DELETE CASCADE,
                day TEXT NOT NULL, matched INTEGER NOT NULL,
                PRIMARY KEY(day,watch_id)
            );
            CREATE TABLE IF NOT EXISTS checks (
                site TEXT PRIMARY KEY, status TEXT, timestamp TEXT
            );
            CREATE TABLE IF NOT EXISTS active_matches (
                site TEXT, keyword TEXT, PRIMARY KEY(site, keyword)
            );
        """)


def record_check(site, matches):
    """None indicates failure. Only successful checks can clear active matches."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with closing(sqlite3.connect(DB_FILE)) as db, db:
        status = "Failed" if matches is None else ("Matches found" if matches else "No matches")
        db.execute("INSERT OR REPLACE INTO checks VALUES (?, ?, ?)", (site, status, now))
        if matches is None:
            return []
        active = {r[0] for r in db.execute(
            "SELECT keyword FROM active_matches WHERE site=?", (site,)
        )}
        current = {word.casefold(): word for word in matches}
        new = [word for key, word in current.items() if key not in active]
        db.execute("DELETE FROM active_matches WHERE site=?", (site,))
        db.executemany("INSERT INTO active_matches VALUES (?, ?)",
                       [(site, key) for key in current])
        db.executemany("INSERT INTO alerts(site,keyword,timestamp) VALUES (?,?,?)",
                       [(site, word, now) for word in new])
        return new


def dashboard():
    init_db()
    with closing(sqlite3.connect(DB_FILE)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT a.*, COALESCE(r.status, 'Open') AS status,
                   COALESCE(r.severity, 'Unrated') AS severity
            FROM alerts a LEFT JOIN reviews r ON a.id=r.alert_id
            ORDER BY a.id DESC
        """).fetchall()
        last = db.execute("SELECT * FROM checks ORDER BY rowid DESC LIMIT 1").fetchone()
        return rows, last


def review(alert_id, status, severity):
    init_db()
    with closing(sqlite3.connect(DB_FILE)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("""
            SELECT COALESCE(r.status,'Open'), COALESCE(r.severity,'Unrated')
            FROM alerts a LEFT JOIN reviews r ON a.id=r.alert_id WHERE a.id=?
        """, (alert_id,)).fetchone()
        if old is None:
            return False
        if old == (status, severity):
            return True
        db.execute("""
            INSERT INTO audit(alert_id,old_status,old_severity,status,severity)
            VALUES(?,?,?,?,?)
        """, (alert_id, *old, status, severity))
        return db.execute("""
            INSERT OR REPLACE INTO reviews(alert_id,status,severity)
            SELECT id, ?, ? FROM alerts WHERE id=?
        """, (status, severity, alert_id)).rowcount


def history(alert_id):
    init_db()
    with closing(sqlite3.connect(DB_FILE)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(
            "SELECT * FROM audit WHERE alert_id=? ORDER BY id DESC", (alert_id,)
        )]


def preferences():
    init_db()
    with closing(sqlite3.connect(DB_FILE)) as db:
        return db.execute("SELECT matches, failures FROM preferences WHERE id=1").fetchone()


def set_preferences(matches, failures):
    init_db()
    with closing(sqlite3.connect(DB_FILE)) as db, db:
        db.execute("UPDATE preferences SET matches=?, failures=? WHERE id=1",
                   (matches, failures))
