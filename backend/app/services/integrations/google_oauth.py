"""Minimal Google OAuth 2.0 client using only the standard library.

No google-* SDK dependency: token exchange and API calls go through urllib.
In sandbox mode (no client credentials) connectors simulate calls so the whole
pipeline is runnable offline / in CI.
"""
from __future__ import annotations

import json
import os
import secrets
import time
from threading import RLock
import urllib.parse
from urllib.error import HTTPError
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, Optional

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"


@dataclass
class GoogleTokens:
    access_token: str = ""
    refresh_token: str = ""
    expires_at: float = 0.0
    scopes: str = ""


class GoogleOAuthClient:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        scopes: str,
        token_path: Optional[str] = None,
    ) -> None:
        self.client_id = client_id or ""
        self.client_secret = client_secret or ""
        self.redirect_uri = redirect_uri or ""
        self.scopes = scopes
        self.token_path = token_path or os.getenv("GOOGLE_TOKEN_PATH", ".google_tokens.json")
        self._lock = RLock()
        self.reconnect_required = False
        self.tokens = self._load()

    # ---- config ----
    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret and self.redirect_uri)

    def needs_reconnect(self):
        return self.reconnect_required or bool(
            self.tokens.access_token and not self.tokens.refresh_token
            and self.tokens.expires_at <= time.time() + 60
        )

    def mode(self) -> str:
        return "live" if (self.is_configured() and self.tokens.access_token) else "sandbox"

    # ---- OAuth flow ----
    def get_auth_url(self, state: Optional[str] = None) -> tuple[str, str]:
        state = state or secrets.token_urlsafe(16)
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": self.scopes,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        return GOOGLE_AUTH_ENDPOINT + "?" + urllib.parse.urlencode(params), state

    def exchange_code(self, code: str, *, verifier: Optional[str] = None) -> GoogleTokens:
        data = {
            "code": code,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code",
        }
        if verifier:
            data["code_verifier"] = verifier
        req = urllib.request.Request(
            GOOGLE_TOKEN_ENDPOINT,
            data=urllib.parse.urlencode(data).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            tok = json.loads(r.read())
        return self._store_response(tok, refresh=False)

    def _store_response(self, tok, *, refresh):
        if not isinstance(tok, dict) or not isinstance(tok.get("access_token"), str) or not tok["access_token"].strip():
            raise ValueError("Invalid OAuth token")
        scopes = tok.get("scope", self.scopes)
        if not isinstance(scopes, str) or not set(self.scopes.split()).issubset(scopes.split()):
            raise ValueError("Missing OAuth scopes")
        ttl = tok.get("expires_in", 3600)
        if type(ttl) is not int or ttl <= 0:
            raise ValueError("Invalid OAuth expiry")
        refresh_token = tok.get("refresh_token", self.tokens.refresh_token if refresh else "")
        if not isinstance(refresh_token, str):
            raise ValueError("Invalid refresh token")
        candidate = GoogleTokens(tok["access_token"], refresh_token, time.time() + ttl, scopes)
        with self._lock:
            self._save(candidate)
            self.tokens = candidate
            self.reconnect_required = False
        return candidate

    # ---- authenticated API calls ----
    def _ensure_access_token(self) -> str:
        if self.tokens.access_token and self.tokens.expires_at > time.time() + 60:
            return self.tokens.access_token
        if self.tokens.refresh_token:
            self._refresh()
            return self.tokens.access_token
        raise RuntimeError("No valid Google access token; complete the OAuth flow first.")

    def _refresh(self) -> None:
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": self.tokens.refresh_token,
            "grant_type": "refresh_token",
        }
        req = urllib.request.Request(
            GOOGLE_TOKEN_ENDPOINT,
            data=urllib.parse.urlencode(data).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                tok = json.loads(r.read())
        except HTTPError as exc:
            if exc.code in (400, 401):
                self.reconnect_required = True
            raise
        self._store_response(tok, refresh=True)

    def api_call(
        self,
        method: str,
        url: str,
        body: Optional[Any] = None,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        with self._lock:
            token = self._ensure_access_token()
        headers = {"Authorization": f"Bearer {token}"}
        if extra_headers:
            headers.update(extra_headers)
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read() or b"{}")

    # ---- token persistence (local file) ----
    def _cipher(self):
        from cryptography.fernet import Fernet
        from app.config import settings
        from app.private import key
        return Fernet(key(settings.ENCRYPTION_KEY_FILE, Fernet.generate_key))

    def _load(self) -> GoogleTokens:
        from pathlib import Path
        path = Path(self.token_path)
        if not path.exists():
            return GoogleTokens()
        data = path.read_bytes()
        if data.lstrip().startswith(b"{"):
            self.tokens = GoogleTokens(**json.loads(data))
            self._save()
            return self.tokens
        return GoogleTokens(**json.loads(self._cipher().decrypt(data)))

    def _save(self, candidate=None) -> None:
        from app.private import write_private
        data = json.dumps((candidate or self.tokens).__dict__).encode()
        write_private(self.token_path, self._cipher().encrypt(data))
