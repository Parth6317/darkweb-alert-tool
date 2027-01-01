"""Copy a monitor database via SQLite without replacing existing files."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

import db


def snapshot(source, destination):
    uri = source.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as original:
        original.execute("SELECT id, site, keyword, timestamp FROM alerts LIMIT 1")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.touch(mode=0o600, exist_ok=False)
        try:
            with closing(sqlite3.connect(destination)) as target:
                original.backup(target)
                if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Database integrity check failed")
                if target.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Broken database references")
        except BaseException:
            destination.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("backup").add_argument("destination", type=Path)
    restore = commands.add_parser("restore")
    restore.add_argument("source", type=Path)
    restore.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        snapshot(getattr(args, "source", db.DB_FILE), args.destination)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.error(str(exc))
    print("Verified database copy:", args.destination)
