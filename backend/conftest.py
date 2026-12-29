"""Pytest configuration: isolated temp DB, ORSR mock mode, auth helper."""
import os
import pathlib
import tempfile

# Configure environment BEFORE importing the app (engine is built at import).
_PID = os.getpid()
_DB = pathlib.Path(tempfile.gettempdir()) / f"smk_test_{_PID}.db"
_EMB = pathlib.Path(tempfile.gettempdir()) / f"smk_emb_{_PID}.npz"
for f in (_DB, _EMB):
    if f.exists():
        f.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_DB}"
os.environ["MAIL_TRANSPORT"] = "gmail"
for protocol in ("SMTP", "IMAP"):
    for variable in ("HOST", "USER", "PASSWORD", "FROM", "PORT"):
        os.environ.pop(protocol + "_" + variable, None)
os.environ["ORSR_MOCK"] = "1"
os.environ["JWT_SECRET"] = "test-secret-" * 4
os.environ["EMBEDDINGS_PATH"] = str(_EMB)

os.environ["ENCRYPTION_KEY_FILE"] = str(_DB) + ".key"
for name in ("GMAIL", "GOOGLE"):
    os.environ[name + "_TOKEN_PATH"] = str(_DB) + name
    os.environ[name + "_CLIENT_ID"] = ""
os.environ["WHISPER_MODEL"] = ""
os.environ.pop("WHISPER_LANGUAGE", None)
os.environ["LLM_MODEL_PATH"] = ""
os.environ["LLM_DISABLED"] = "1"
os.environ["EMBEDDINGS_DISABLED"] = "1"
import sys

sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient  # noqa: E402

from app.db.session import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402

init_db()


def _make_user(client: TestClient) -> dict:
    import uuid

    username = f"user_{uuid.uuid4().hex[:10]}"
    password = "password123"
    r = client.post(
        "/api/auth/register",
        json={"username": username, "password": password, "role": "admin"},
    )
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


import pytest  # noqa: E402


@pytest.fixture
def client():
    from app.models.user import User
    with SessionLocal() as session:
        session.query(User).delete()
        session.commit()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def auth_headers(client):
    return _make_user(client)
