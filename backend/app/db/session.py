"""Database session & declarative base (SQLite for MVP, Postgres-ready)."""
from __future__ import annotations

from typing import Iterator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.config import settings

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)
if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def sqlite_settings(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def init_db() -> None:
    """Create tables and apply lightweight migrations for new columns."""
    import app.services.email.inbox  # noqa: F401
    import app.tasks.scheduler  # noqa: F401
    import app.models.company  # noqa: F401
    import app.models.lead  # noqa: F401
    import app.models.sequence  # noqa: F401
    import app.models.user  # noqa: F401
    import app.models.workflow  # noqa: F401

    if engine.dialect.name == "sqlite" and engine.url.database not in (None, "", ":memory:"):
        import os
        fd = os.open(engine.url.database, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        os.chmod(engine.url.database, 0o600)
    Base.metadata.create_all(bind=engine)
    _migrate()
    with SessionLocal() as db:
        app.services.email.inbox.reconcile(db)


def _migrate() -> None:
    """Add columns introduced after the initial schema (SQLite ALTER)."""
    inspector = inspect(engine)
    with engine.begin() as conn:
        if "sequences" in inspector.get_table_names():
            cols = [c["name"] for c in inspector.get_columns("sequences")]
            if "ab_enabled" not in cols:
                conn.execute(text("ALTER TABLE sequences ADD COLUMN ab_enabled INTEGER DEFAULT 0"))
            if "variants" not in cols:
                conn.execute(text("ALTER TABLE sequences ADD COLUMN variants JSON"))
        if "sequence_enrollments" in inspector.get_table_names():
            ecols = [c["name"] for c in inspector.get_columns("sequence_enrollments")]
            if "variant" not in ecols:
                conn.execute(
                    text("ALTER TABLE sequence_enrollments ADD COLUMN variant VARCHAR(10) DEFAULT 'A'")
                )


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
