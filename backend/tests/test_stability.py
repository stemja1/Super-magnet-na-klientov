import sqlite3
import pytest
from app.db.backup import backup
from app.db.session import init_db
from app.services.integrations.google_oauth import GoogleOAuthClient


def test_access(client, auth_headers):
    data = dict(username="member", password="member-password", role="user")
    assert client.post("/api/auth/register", json=data).status_code == 401
    assert client.post("/api/auth/register", json=data, headers=auth_headers).status_code == 201
    token = client.post("/api/auth/login", json=data).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/auth/register", json=dict(data, role="admin"), headers=headers).status_code == 403
    assert client.get("/api/email/auth-url", headers=headers).status_code == 403
    assert client.post("/api/llm/prompt", json={"prompt": "Hi"}).status_code in (401, 403)
    assert client.get("/api/diagnostics").status_code in (401, 403)
    result = client.get("/api/diagnostics", headers=headers).json()
    assert result["sqlite"] == "ok" and result["Gmail"] == "sandbox"


def test_backup(tmp_path, auth_headers):
    init_db()
    path = tmp_path / "snapshot.db"
    backup(path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    with pytest.raises(FileExistsError):
        backup(path)


def test_token_migration(tmp_path, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "ENCRYPTION_KEY_FILE", str(tmp_path / "key"))
    path = tmp_path / "oauth"
    path.write_text('{"access_token":"sensitive-data"}')
    for _ in range(2):
        oauth = GoogleOAuthClient("", "", "", "", str(path))
        assert oauth.tokens.access_token == "sensitive-data"
        assert b"sensitive-data" not in path.read_bytes()


def test_oauth_state(client, auth_headers, monkeypatch):
    from app.services.email.gmail import get_client
    from urllib.parse import urlparse, parse_qs
    oauth = get_client()
    monkeypatch.setattr(oauth, "client_id", "client")
    monkeypatch.setattr(oauth, "client_secret", "secret")
    calls = []
    monkeypatch.setattr(oauth, "exchange_code", calls.append)
    url = client.get("/api/email/auth-url", headers=auth_headers).json()["url"]
    state = parse_qs(urlparse(url).query)["state"][0]
    for value, status in [("wrong", 400), (state, 200), (state, 400)]:
        assert client.get("/api/email/callback", params={"state": value, "code": "code"}).status_code == status
    assert calls == ["code"]


def test_whisper_output_cleanup(monkeypatch, tmp_path):
    from pathlib import Path
    from app.services.transcription import TranscriptionService
    model = tmp_path / "model.bin"
    model.touch()
    monkeypatch.setenv("WHISPER_MODEL", str(model))
    outputs = []
    monkeypatch.setenv("WHISPER_LANGUAGE", "sk")

    def run(args, **kwargs):
        assert args[args.index("-l") + 1] == "sk"
        output = Path(args[args.index("-of") + 1] + ".txt")
        output.write_text("Test")
        outputs.append(output)

    monkeypatch.setattr("subprocess.run", run)
    assert TranscriptionService().transcribe("test.wav")["text"] == "Test"
    assert not outputs[0].exists()


def test_csv_and_update(client, auth_headers):
    lead = client.post("/api/leads", headers=auth_headers, json={"company_name": "=1+2"}).json()
    assert client.put(f"/api/leads/{lead['id']}", headers=auth_headers, json={"company_name": None}).status_code == 422
    assert "'=1+2" in client.get("/api/export/leads.csv", headers=auth_headers).text
