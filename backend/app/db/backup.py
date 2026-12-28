"""Run python -m app.db.backup DEST from backend to snapshot SQLite."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from app.db.session import engine


def backup(destination: Path):
    if engine.dialect.name != "sqlite" or not Path(engine.url.database).is_file():
        raise ValueError("An existing SQLite database is required")
    os.close(os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    try:
        with closing(sqlite3.connect(engine.url.database)) as src, closing(sqlite3.connect(destination)) as dst:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("Backup integrity check failed")
    except Exception:
        destination.unlink()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    backup(parser.parse_args().destination)
