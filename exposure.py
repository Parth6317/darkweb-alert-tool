"""Local personal identifier monitoring and separate, opt-in HIBP lookups."""
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from urllib.parse import quote, urlsplit

import requests

import db

LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
DOMAIN = re.compile(rf"(?:{LABEL}\.)+[a-z]{{2,63}}")


def validate(kind, value):
    value = value.strip().lower()
    if kind == "domain" and len(value) <= 253 and DOMAIN.fullmatch(value):
        return value
    if kind == "email" and len(value) <= 254:
        name, _, host = value.partition("@")
        if (DOMAIN.fullmatch(host) and re.fullmatch(r"[\w.+%-]{1,64}", name, re.ASCII)
                and not name.startswith(".") and not name.endswith(".") and ".." not in name):
            return value
    if kind == "username" and re.fullmatch(r"[\w.-]{2,64}", value):
        return value
    raise ValueError("Enter a valid email, bare domain, or username (2–64 letters, digits, dots, underscores or hyphens).")


def add(kind, value):
    value = validate(kind, value)
    db.init_db()
    with closing(sqlite3.connect(db.DB_FILE)) as conn, conn:
        conn.execute("INSERT INTO watchlist(kind,value) VALUES(?,?)", (kind, value))


def remove(item_id):
    db.init_db()
    with closing(sqlite3.connect(db.DB_FILE)) as conn, conn:
        conn.execute("PRAGMA foreign_keys=ON")
        return conn.execute("DELETE FROM watchlist WHERE id=?", (item_id,)).rowcount


def summary():
    db.init_db()
    with closing(sqlite3.connect(db.DB_FILE)) as conn:
        rows = conn.execute("""
            SELECT w.id,w.kind,w.value,max(s.checked),max(s.seen),sum(s.present)
            FROM watchlist w LEFT JOIN sightings s ON w.id=s.watch_id
            GROUP BY w.id ORDER BY w.id DESC
        """).fetchall()
        items = []
        for key, kind, value, checked, seen, present in rows:
            name, _, host = value.partition("@")
            masked = name[:1] + "***" + ("@" + host if host else name[-1:])
            origins = conn.execute("""
                SELECT source,seen FROM sightings WHERE watch_id=? AND seen IS NOT NULL
                ORDER BY seen DESC LIMIT 3
            """, (key,)).fetchall()
            items.append(dict(id=key, kind=kind, label=masked, checked=checked,
                              seen=seen, present=present or 0,
                              origins=[(urlsplit(url).hostname or "Local source", date)
                                       for url, date in origins]))
        return items


def check_local(source, text):
    """Called after scanner initialization. Failures never clear earlier hits."""
    if not text.strip():
        return 0
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    fresh = 0
    with closing(sqlite3.connect(db.DB_FILE)) as conn, conn:
        conn.execute("PRAGMA foreign_keys=ON")
        items = conn.execute("SELECT id,kind,value FROM watchlist").fetchall()
        for key, kind, value in items:
            left = {"email": r"[\w.+%-]", "domain": r"[\w-]", "username": r"[\w-]"}[kind]
            pattern = rf"(?<!{left}){re.escape(value)}(?![\w-]|\.\w)"
            found = bool(re.search(pattern, text, re.IGNORECASE))
            conn.execute("""
                INSERT OR IGNORE INTO sightings
                SELECT id,?,?,NULL,0 FROM watchlist WHERE id=?
            """, (source, now, key))
            previous = conn.execute(
                "SELECT present FROM sightings WHERE watch_id=? AND source=?", (key, source)
            ).fetchone()
            if not previous:
                continue
            conn.execute("""
                INSERT INTO watch_days(day,watch_id,matched) VALUES(?,?,?)
                ON CONFLICT(day,watch_id) DO UPDATE SET matched=max(matched,excluded.matched)
            """, (now[:10], key, found))
            if found and not previous[0]:
                fresh += 1
            conn.execute("""
                UPDATE sightings SET checked=?,present=?,seen=COALESCE(?,seen)
                WHERE watch_id=? AND source=?
            """, (now, found, now if found else None, key, source))
    return fresh


class LookupFailure(Exception):
    pass


def configured():
    return bool(os.getenv("HIBP_API_KEY", "").strip())


def lookup(address):
    if not configured():
        raise LookupFailure("Set HIBP_API_KEY and restart the dashboard.")
    url = "https://haveibeenpwned.com/api/v3/breachedaccount/" + quote(address, safe="")
    try:
        response = requests.get(
            url, params={"truncateResponse": "false", "includeUnverified": "false"},
            headers={"hibp-api-key": os.environ["HIBP_API_KEY"].strip(),
                     "User-Agent": "ShadowWatch-Local/2.5"},
            timeout=15, allow_redirects=False,
        )
        if response.status_code == 404:
            return []
        if response.status_code == 429:
            raise LookupFailure("Rate limit reached. Wait before retrying.")
        if response.status_code in (401, 403):
            raise LookupFailure("HIBP denied access. Check your subscription and API key.")
        if response.status_code != 200:
            raise LookupFailure("HIBP is unavailable. Try again later.")
        payload = response.json()
        if not isinstance(payload, list):
            raise TypeError
        results = []
        for entry in payload:
            classes = entry["DataClasses"]
            if not isinstance(classes, list) or not all(isinstance(c, str) for c in classes):
                raise TypeError
            results.append(dict(name=str(entry["Title"]), date=str(entry["BreachDate"]),
                                classes=classes))
        return sorted(results, key=lambda item: item["date"], reverse=True)
    except (requests.RequestException, KeyError, ValueError, TypeError):
        raise LookupFailure("The breach check could not be completed. Try again later.") from None
