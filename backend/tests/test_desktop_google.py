"""Exercise the installed-app return path without launching a real browser or sending data."""
import base64
import hashlib
import io
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import desktop_google as flow
from app.api import email, export
from app.services.email import gmail
from app.services.integrations import sheets_docs
from app.services.integrations.google_oauth import GOOGLE_TOKEN_ENDPOINT

PREFIX = "/" + "f" * 64
BASE = PREFIX + "/api/desktop/google"


@pytest.fixture
def desktop(tmp_path, monkeypatch, auth_headers):
    monkeypatch.setattr(gmail, "_client", None)
    monkeypatch.setattr(sheets_docs, "_client", None)
    opened = []
    monkeypatch.setattr(flow, "open_consent", opened.append)
    (tmp_path / "google-desktop.json").write_text(json.dumps({"installed": {
        "client_id": "test.apps.googleusercontent.com", "client_secret": "local-secret",
        "auth_uri": "https://invalid.example", "token_uri": "https://invalid.example",
    }}))

    def launch(port=49123):
        app = FastAPI()
        app.include_router(email.router)
        app.include_router(export.router)
        flow.install(app, tmp_path, port, PREFIX)
        return TestClient(app, base_url=f"http://127.0.0.1:{port}", headers=auth_headers)
    return launch, opened


def begin(client, opened, service):
    response = client.post(f"{BASE}/{service}/start")
    assert response.status_code == 200 and response.json()[service]["state"] == "pending"
    url = urlsplit(opened.pop())
    assert url.hostname == "accounts.google.com" and url.scheme == "https"
    assert PREFIX not in url.query and "local-secret" not in url.query
    args = parse_qs(url.query)
    assert args["redirect_uri"] == ["http://127.0.0.1:49123/"]
    assert args["code_challenge_method"] == ["S256"]
    assert "gmail" in args["scope"][0] if service == "gmail" else args["scope"] == [sheets_docs.SCOPES]
    assert args["state"][0] not in response.text
    return args


def test_connections_and_restart(desktop, monkeypatch, tmp_path):
    launch, opened = desktop
    writes = []
    def provider(req, timeout):
        if req.full_url == GOOGLE_TOKEN_ENDPOINT:
            data = parse_qs(req.data.decode())
            digest = hashlib.sha256(data["code_verifier"][0].encode()).digest()
            assert args["code_challenge"] == [base64.urlsafe_b64encode(digest).decode().rstrip("=")]
            assert args["redirect_uri"] == data["redirect_uri"]
            return io.BytesIO(json.dumps({"access_token": "private-" + service,
                                          "refresh_token": "refresh-" + service,
                                          "scope": args["scope"][0]}).encode())
        assert req.headers["Authorization"] == "Bearer private-export"
        writes.append(req.full_url)
        return io.BytesIO(b'{"documentId":"fake"}')
    monkeypatch.setattr("urllib.request.urlopen", provider)
    with launch() as c:
        service = "gmail"
        args = begin(c, opened, service)
        params = {"state": args["state"][0], "code": "private-code"}
        assert c.get("/", params=params, headers={"Host": "other.invalid"}).status_code == 404
        c.headers.pop("authorization")
        result = c.get("/", params=params)
        assert result.status_code == 200 and "private" not in result.text
        assert c.get("/", params=params).status_code == 404
    with launch() as c:
        service = "export"
        args = begin(c, opened, service)
        result = c.get("/", params={"state": args["state"][0], "code": "private-code"})
        assert result.status_code == 200
    files = list(tmp_path.glob(".desktop-*.enc"))
    assert len(files) == 2 and all(b"private-" not in f.read_bytes() for f in files)
    with launch(49222) as c:
        status = c.get(BASE)
        assert all(v["connected"] for v in status.json().values())
        assert c.post(BASE + "/import", content=(tmp_path / "google-desktop.json").read_bytes()).status_code == 409
        assert "private" not in status.text and "secret" not in status.text
        assert gmail.get_client().tokens.access_token == "private-gmail"
        assert c.get(PREFIX + "/api/email/status").json()["mode"] == "live"
        for path, body in [("google-sheets", {"spreadsheet_id": "x", "rows": [["test"]]}),
                           ("google-docs", {"title": "test", "content": "text"})]:
            assert c.post(PREFIX + "/api/export/" + path, json=body).json()["mode"] == "live"
        assert len(writes) == 3


def test_privacy_and_admin(desktop, client, auth_headers):
    launch, opened = desktop
    user = {"username": "member", "password": "member-password", "role": "user"}
    client.post("/api/auth/register", json=user, headers=auth_headers).raise_for_status()
    member = client.post("/api/auth/login", json=user).json()["access_token"]
    with launch() as c:
        for path in ("/", "/health", "/api/desktop/google", PREFIX + "/api/email/auth-url",
                     PREFIX + "/api/export/auth-url", PREFIX + "/api/email/callback"):
            assert c.get(path).status_code == 404
        c.headers.pop("authorization")
        assert c.get(BASE).status_code in (401, 403)
        c.headers["Authorization"] = "Bearer " + member
        assert c.post(BASE + "/gmail/start").status_code == 403
        assert c.post(BASE + "/export/start").status_code == 403
        assert not opened


def test_cancel_denial_expiry_and_failure(desktop, monkeypatch):
    launch, opened = desktop
    with launch() as c:
        def finish(args, **kw):
            return c.get("/", params={"state": args["state"][0], **kw})
        a = begin(c, opened, "gmail")
        assert c.post(BASE + "/gmail/start").status_code == 409
        assert c.get("/?state=unknown&code=bad").status_code == 404
        c.post(BASE + "/gmail/cancel").raise_for_status()
        assert finish(a, code="bad").status_code == 404
        b = begin(c, opened, "export")
        assert finish(b, error="access_denied").status_code == 400
        assert c.get(BASE).json()["export"]["state"] == "denied"
        a = begin(c, opened, "gmail")
        monkeypatch.setattr(flow, "monotonic", lambda: 10**12)
        assert finish(a, code="bad").status_code == 404
        assert c.get(BASE).json()["gmail"]["state"] == "expired"
        def fail(*args, **kwargs):
            raise OSError("private")
        monkeypatch.setattr("urllib.request.urlopen", fail)
        b = begin(c, opened, "export")
        result = finish(b, code="private")
        assert result.status_code == 502 and "private" not in result.text
        monkeypatch.setattr(flow, "open_consent", fail)
        assert c.post(BASE + "/gmail/start").status_code == 503


def test_missing_or_invalid(desktop, tmp_path):
    launch, opened = desktop
    path = tmp_path / "google-desktop.json"
    path.unlink()
    for expected in ("missing", "invalid"):
        with launch() as c:
            assert c.get(BASE).json()["gmail"]["state"] == expected
            assert c.post(BASE + "/gmail/start").status_code == 409
            assert not opened
        path.write_text('{"web":{}}')


def test_import_and_restart(desktop, tmp_path):
    launch, opened = desktop
    path = tmp_path / "google-desktop.json"
    raw = path.read_bytes()
    path.unlink()
    with launch() as c:
        url = BASE + "/import"
        assert c.post(url, content=raw, headers={"Authorization": ""}).status_code in (401, 403)
        assert not path.exists()
        result = c.post(url, content=raw)
        assert result.status_code == 200 and "local-secret" not in result.text
        assert "auth_uri" not in path.read_text()
        assert result.json()["export"]["state"] == "idle"
        begin(c, opened, "gmail")
        assert c.post(url, content=raw).status_code == 409
    with launch(49124) as c:
        assert c.get(BASE).json()["gmail"]["state"] == "idle"


def test_invalid_import_preserves_profile(desktop, tmp_path, monkeypatch):
    launch, opened = desktop
    path = tmp_path / "google-desktop.json"
    raw = path.read_bytes()
    with launch() as c:
        for bad in (b"", b"{", b'{"web":{}}', raw.replace(b"test.", b"bad id."), b"x" * 65537):
            result = c.post(BASE + "/import", content=bad)
            assert result.status_code == (413 if len(bad) > 65536 else 400)
            assert "local-secret" not in result.text
            assert path.read_bytes() == raw
        def fail(*args):
            raise PermissionError()
        with monkeypatch.context() as m:
            m.setattr(flow.os, "replace", fail)
            assert c.post(BASE + "/import", content=raw.replace(b"test.", b"new.")).status_code == 500
        assert path.read_bytes() == raw
        assert begin(c, opened, "gmail")["client_id"] == ["test.apps.googleusercontent.com"]
