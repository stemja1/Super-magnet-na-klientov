"""Exercise the local HTTP routes and real encrypted storage without contacting Google."""
import base64
import hashlib
import io
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from app.api import google_export as flow
from app.services.integrations import sheets_docs as google
from app.services.integrations.google_oauth import GOOGLE_TOKEN_ENDPOINT

BASE = "/api/export/"
CALLBACK = BASE + "callback"


@pytest.fixture
def oauth(client, tmp_path, monkeypatch):
    client.base_url = "http://localhost:8000"
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("GOOGLE_REDIRECT_URI", "http://localhost:8000" + CALLBACK)
    monkeypatch.setenv("GOOGLE_TOKEN_PATH", str(tmp_path / "encrypted"))
    obj = google._make_client()
    monkeypatch.setattr(google, "_client", obj)
    monkeypatch.setattr(flow, "_pending", {})
    return obj


def begin(client, headers):
    response = client.get(BASE + "auth-url", headers=headers)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert "httponly" in response.headers["set-cookie"].lower()
    url = urlsplit(response.json()["url"])
    assert url.hostname == "accounts.google.com" and "test-secret" not in response.text
    query = parse_qs(url.query)
    assert query["scope"] == [google.SCOPES]
    assert query["code_challenge_method"] == ["S256"]
    return query["state"][0], query["code_challenge"][0]


def test_admin_only(client, auth_headers, oauth):
    account = dict(username="reader", password="member-password", role="user")
    assert client.post("/api/auth/register", json=account, headers=auth_headers).status_code == 201
    token = client.post("/api/auth/login", json=account).json()["access_token"]
    member = {"Authorization": "Bearer " + token}
    for path in ("auth-url", "status"):
        assert client.get(BASE + path).status_code in (401, 403)
        assert client.get(BASE + path, headers=member).status_code == 403
    for path, body in [("google-sheets", {"spreadsheet_id": "id"}), ("google-docs", {"title": "test"})]:
        assert client.post(BASE + path, headers=member, json=body).status_code == 403
    assert client.get(BASE + "leads.csv").status_code in (401, 403)
    assert client.get(BASE + "leads.csv", headers=member).status_code == 200
    oauth.client_secret = ""
    assert client.get(BASE + "auth-url", headers=auth_headers).status_code == 400


def test_browser_state_and_denial(client, auth_headers, oauth, monkeypatch):
    calls = []
    monkeypatch.setattr(oauth, "exchange_code", lambda *a, **k: calls.append(True))

    def callback(state, **extra):
        return client.get(CALLBACK, params={"state": state, "code": "private", **extra})
    state, _ = begin(client, auth_headers)
    assert callback("wrong").status_code == 400
    client.cookies.clear()
    assert callback(state).status_code == 400
    state, _ = begin(client, auth_headers)
    assert callback(state, error="access_denied").status_code == 400
    assert callback(state).status_code == 400
    state, _ = begin(client, auth_headers)
    monkeypatch.setattr(flow, "monotonic", lambda: 10**12)
    assert callback(state).status_code == 400
    assert not calls
    oauth.redirect_uri = "http://127.0.0.1:8000" + CALLBACK
    assert client.get(BASE + "auth-url", headers=auth_headers).status_code == 400


def test_authorize_reload_refresh_and_export(client, auth_headers, oauth, monkeypatch, tmp_path):
    state, challenge = begin(client, auth_headers)
    calls = []

    def provider(req, timeout):
        if req.full_url == GOOGLE_TOKEN_ENDPOINT:
            data = parse_qs(req.data.decode())
            if data["grant_type"] == ["authorization_code"]:
                verifier = data["code_verifier"][0]
                digest = hashlib.sha256(verifier.encode()).digest()
                assert base64.urlsafe_b64encode(digest).decode().rstrip("=") == challenge
                assert data["code"] == ["private"]
                return io.BytesIO(b'{"access_token":"sensitive","refresh_token":"renew","expires_in":10}')
            assert data["refresh_token"] == ["renew"]
            return io.BytesIO(b'{"access_token":"fresh"}')
        assert req.headers["Authorization"] == "Bearer fresh"
        calls.append((req.full_url, json.loads(req.data)))
        return io.BytesIO(b'{"documentId":"doc1"}')

    monkeypatch.setattr("urllib.request.urlopen", provider)
    params = {"state": state, "code": "private"}
    result = client.get(CALLBACK, params=params)
    assert result.status_code == 200 and result.json()["ok"]
    assert not any(word in result.text for word in ("private", "sensitive", state))
    assert client.get(CALLBACK, params=params).status_code == 400
    assert b"sensitive" not in (tmp_path / "encrypted").read_bytes()
    monkeypatch.setattr(google, "_client", google._make_client())
    assert client.get(BASE + "status", headers=auth_headers).json()["mode"] == "live"
    payload = {"spreadsheet_id": "sheet1", "range": "Môj list!A1", "rows": [["test"]]}
    for path, body in [("google-sheets", payload), ("google-docs", {"title": "Demo", "content": "Text"})]:
        result = client.post(BASE + path, headers=auth_headers, json=body)
        assert result.status_code == 200 and result.json()["mode"] == "live"
    assert len(calls) == 3 and "M%C3%B4j%20list%21A1" in calls[0][0]
    assert calls[0][1]["values"] == [["test"]]
    assert calls[1][1] == {"title": "Demo"} and calls[2][0].endswith("doc1:batchUpdate")
    assert google._make_client().tokens.refresh_token == "renew"


@pytest.mark.parametrize("failure", ["scope", "empty", "write", "offline"])
def test_failed_exchange_preserves_previous_tokens(client, auth_headers, oauth, monkeypatch, failure):
    state, _ = begin(client, auth_headers)
    oauth.tokens.access_token = "previous"
    def fail(*args, **kwargs):
        raise OSError("private")
    token = {"access_token": "new"}
    if failure == "scope":
        token["scope"] = google.SCOPES.split()[0]
    if failure == "empty":
        token.clear()
    if failure == "write":
        monkeypatch.setattr(oauth, "_save", fail)
    monkeypatch.setattr("urllib.request.urlopen", fail if failure == "offline" else
                        lambda *a, **k: io.BytesIO(json.dumps(token).encode()))
    result = client.get(CALLBACK, params={"state": state, "code": "private"})
    assert result.status_code == 502 and "private" not in result.text
    assert oauth.tokens.access_token == "previous"


def test_no_implicit_export_and_expiry(client, auth_headers, oauth, monkeypatch):
    oauth.tokens.access_token = "test"
    oauth.tokens.expires_at = 10**12
    calls = []
    def write(method, url, body):
        calls.append(body)
        return {"documentId": "fake"}
    monkeypatch.setattr(oauth, "api_call", write)
    client.post("/api/leads", headers=auth_headers, json={"company_name": "OnlyExplicit"}).raise_for_status()
    for path, target, key, empty in [
        ("google-sheets", {"spreadsheet_id": "id"}, "rows", []),
        ("google-docs", {"title": "Title"}, "content", ""),
    ]:
        for extra in ({}, {key: empty}, {key: None}, {"all_leads": True, key: empty}, {"all_leads": "yes"}):
            assert client.post(BASE + path, headers=auth_headers, json={**target, **extra}).status_code == 422
        assert not calls
        body = {**target, "all_leads": True}
        assert client.post(BASE + path, headers=auth_headers, json=body).status_code == 200
        assert "OnlyExplicit" in str(calls)
        calls.clear()
        oauth.tokens.expires_at = 1
        assert client.get(BASE + "status", headers=auth_headers).json()["mode"] == "reconnect"
        assert client.post(BASE + path, headers=auth_headers, json=body).status_code == 409
        assert not calls
        oauth.tokens.expires_at = 10**12


def test_revoked_refresh(client, auth_headers, oauth, monkeypatch):
    from urllib.error import HTTPError
    oauth.tokens.access_token = "expired"
    oauth.tokens.refresh_token = "revoked"
    def revoked(*args, **kwargs):
        raise HTTPError(GOOGLE_TOKEN_ENDPOINT, 400, "sensitive", {}, None)
    monkeypatch.setattr("urllib.request.urlopen", revoked)
    r = client.post(BASE + "google-docs", headers=auth_headers, json={"title": "a", "content": "b"})
    assert r.status_code == 409 and "sensitive" not in r.text
    assert client.get(BASE + "status", headers=auth_headers).json()["reconnect"]
