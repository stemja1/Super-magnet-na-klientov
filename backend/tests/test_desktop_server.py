from contextlib import closing
import sqlite3

import httpx
import pytest

from desktop_server import Profile, model_path, queue_restore, release, restore, snapshot


def setup_db(home):
    with closing(sqlite3.connect(home / "app.db")) as db:
        db.executescript("""
        CREATE TABLE leads (id INTEGER, company_name TEXT);
        INSERT INTO leads VALUES (1,'Pred');
        CREATE TABLE users (id INTEGER, role TEXT);
        INSERT INTO users VALUES (1,'admin');
        """)
    name = snapshot(home)
    with closing(sqlite3.connect(home / "app.db")) as db:
        db.execute("UPDATE leads SET company_name='Po'")
        db.commit()
    return name


def read(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT company_name FROM leads").fetchone()[0]


def test_restore_and_reversal(tmp_path):
    name = setup_db(tmp_path)
    queue_restore(tmp_path, name)
    restore(tmp_path)
    restore(tmp_path)
    assert read(tmp_path / "app.db") == "Pred"
    other, = [f for f in (tmp_path / "backups").iterdir() if f.name != name]
    assert read(other) == "Po"


def test_invalid_backup_keeps_current(tmp_path):
    name = setup_db(tmp_path)
    with pytest.raises(ValueError):
        queue_restore(tmp_path, "../app.db")
    queue_restore(tmp_path, name)
    (tmp_path / "backups" / name).write_bytes(b"broken")
    with pytest.raises(ValueError):
        restore(tmp_path)
    assert read(tmp_path / "app.db") == "Po"


def test_only_local_models(tmp_path):
    folder = tmp_path / "models"
    folder.mkdir()
    for path in [tmp_path/"outside.gguf", folder/"local.gguf"]:
        path.write_bytes(b"GGUF")
    assert model_path(tmp_path, Profile(model="local.gguf")) == str(folder/"local.gguf")
    for profile in [Profile(model="../outside.gguf"), Profile(threads=0), Profile(model="missing.gguf")]:
        with pytest.raises(ValueError):
            model_path(tmp_path, profile)


@pytest.mark.parametrize("tag,expected", [("v0.9.9","Novšia"), ("v1.0.0","Dostupná"), ("1.0.1","Dostupná"), (None,"Vydanie")])
def test_version(tag, expected):
    def fetch(url, timeout):
        return httpx.Response(200 if tag else 404, json={"tag_name": tag}, request=httpx.Request("GET", url))
    assert release(fetch)["message"].startswith(expected)


def test_upgrade_before_registration(tmp_path):
    setup_db(tmp_path)
    with closing(sqlite3.connect(tmp_path/"app.db")) as db:
        db.execute("DELETE FROM users")
        db.commit()
    name = snapshot(tmp_path, migration=True)
    assert read(tmp_path/"backups"/name) == "Po"
    with pytest.raises(ValueError):
        queue_restore(tmp_path, name)


def test_failed_cleanup_cannot_replay(tmp_path, monkeypatch):
    from pathlib import Path
    name = setup_db(tmp_path)
    queue_restore(tmp_path, name)
    original = Path.unlink

    def busy(path, *args, **kwargs):
        if path.name.startswith("restore"):
            raise PermissionError
        return original(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", busy)
        with pytest.raises(PermissionError):
            restore(tmp_path)
    with closing(sqlite3.connect(tmp_path/"app.db")) as db:
        db.execute("UPDATE leads SET company_name='Nové'")
        db.commit()
    restore(tmp_path)
    assert read(tmp_path/"app.db") == "Nové"
