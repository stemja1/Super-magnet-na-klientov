"""Installed-app OAuth. Only the exact loopback return is outside the private API."""
import base64
import hashlib
import json
import os
import re
import secrets
from threading import RLock
from time import monotonic
from typing import Literal

from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse, Response
from starlette.concurrency import run_in_threadpool

from app.api.auth import require_admin
from app.private import write_private
from app.api import google_export
from app.services.email import gmail
from app.services.integrations import sheets_docs
from app.services.integrations.google_oauth import GoogleOAuthClient

Service = Literal["gmail", "export"]


def open_consent(url):
    os.startfile(url)  # Windows default browser, never the embedded WebView


def install(app, home, port, prefix):
    host = f"127.0.0.1:{port}"
    redirect = f"http://{host}/"
    clients = {}
    config = home / "google-desktop.json"
    problem = "missing"
    def prepare(raw):
        data = json.loads(raw.decode("utf-8-sig"))["installed"]
        client_id, secret = data["client_id"], data["client_secret"]
        if not (isinstance(client_id, str)
                and re.fullmatch(r"[a-zA-Z0-9_-]{1,256}\.apps\.googleusercontent\.com", client_id)
                and isinstance(secret, str) and re.fullmatch(r"[!-~]{1,512}", secret)):
            raise ValueError("Invalid installed credentials")
        key = hashlib.sha256(client_id.encode()).hexdigest()[:16]
        ready = {
            name: GoogleOAuthClient(client_id, secret, redirect, module.SCOPES,
                                    str(home / f".desktop-{name}-{key}.enc"))
            for name, module in (("gmail", gmail), ("export", sheets_docs))
        }
        return ready, {"installed": {"client_id": client_id, "client_secret": secret}}

    def activate(ready):
        clients.update(ready)
        gmail._client = clients["gmail"]
        sheets_docs._client = clients["export"]

    if config.is_file():
        try:
            activate(prepare(config.read_bytes())[0])
        except (OSError, ValueError, KeyError, TypeError, InvalidToken, RecursionError):
            problem = "invalid"
    router = APIRouter(prefix="/api/desktop/google", dependencies=[Depends(require_admin)])
    lock = RLock()
    pending = {}
    outcomes = {}

    def expire():
        for name, (_, deadline, _) in list(pending.items()):
            if deadline <= monotonic():
                del pending[name]
                outcomes[name] = "expired"

    @router.get("")
    def status():
        with lock:
            expire()
            def describe(name):
                client = clients.get(name)
                connected = bool(client and client.mode() == "live" and not client.needs_reconnect())
                state = "pending" if name in pending else outcomes.get(name, "idle" if client else problem)
                if state in ("idle", "success") and client and client.needs_reconnect():
                    state = "reconnect"
                return {"state": state, "connected": connected}
            return {name: describe(name) for name in ("gmail", "export")}

    def save(raw):
        with lock, google_export._lock:
            expire()
            if pending or any(item["connected"] for item in status().values()):
                raise HTTPException(409, "Najprv ukončite pripájanie alebo odpojte účty Google.")
            try:
                ready, clean = prepare(raw)
            except (InvalidToken, OSError):
                raise HTTPException(400, "Skontrolujte uložené tokeny a prístup k profilu.")
            except (ValueError, KeyError, TypeError, RecursionError):
                raise HTTPException(400, "Vyberte platný JSON klienta typu Desktop app z Google Cloud.")
            try:
                write_private(config, json.dumps(clean).encode())
            except OSError:
                raise HTTPException(500, "Konfiguráciu sa nepodarilo uložiť.")
            activate(ready)
            outcomes.clear()
            return status()

    @router.post("/import")
    async def import_config(request: Request):
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > 65536:
                raise HTTPException(413, "Súbor môže mať najviac 64 KiB.")
            raw.extend(chunk)
        return await run_in_threadpool(save, raw)

    @router.post("/{service}/start")
    def start(service: Service):
        with lock:
            expire()
            if service not in clients:
                raise HTTPException(409, "Skontrolujte google-desktop.json a reštartujte aplikáciu.")
            if service in pending:
                raise HTTPException(409, "Pripojenie už prebieha.")
            verifier = secrets.token_urlsafe(48)
            digest = hashlib.sha256(verifier.encode()).digest()
            challenge = base64.urlsafe_b64encode(digest).decode().rstrip("=")
            url, state = clients[service].get_auth_url()
            pending[service] = (state, monotonic() + 600, verifier)
            try:
                open_consent(url + "&code_challenge_method=S256&code_challenge=" + challenge)
            except OSError:
                del pending[service]
                raise HTTPException(503, "Systémový prehliadač sa nepodarilo otvoriť.")
            return status()

    @router.post("/{service}/cancel")
    def cancel(service: Service):
        with lock:
            if pending.pop(service, None):
                outcomes[service] = "cancelled"
            return status()

    def finish(params):
        def message(text, code):
            return PlainTextResponse(text, status_code=code, headers={
                "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
            })

        with lock:
            expire()
            state = params.get("state", "")
            if not state.isascii() or len(params.getlist("state")) != 1:
                return Response(status_code=404)
            name = next((k for k, v in pending.items() if secrets.compare_digest(v[0], state)), None)
            if not name:
                return Response(status_code=404)
            _, _, verifier = pending.pop(name)
            if "error" in params or len(params.getlist("code")) != 1 or not params.get("code"):
                outcomes[name] = "denied"
                return message("Pripojenie nebolo schválené. Vráťte sa do aplikácie.", 400)
            try:
                with google_export._lock:
                    clients[name].exchange_code(params["code"], verifier=verifier)
            except (OSError, ValueError, TypeError, KeyError, RuntimeError):
                outcomes[name] = "failed"
                return message("Pripojenie zlyhalo. Skontrolujte oprávnenia a skúste znova.", 502)
            outcomes[name] = "success"
            return message("Pripojenie je hotové. Zatvorte túto kartu a vráťte sa do aplikácie.", 200)

    @app.middleware("http")
    async def private(request, call_next):
        path = request.scope["path"]
        if path == "/" and request.method == "GET" and request.headers.get("host") == host:
            return await run_in_threadpool(finish, request.query_params)
        if not path.startswith(prefix + "/"):
            return Response(status_code=404)
        path = path[len(prefix):]
        if path.rstrip("/") in {"/api/" + group + "/" + action for group in ("email", "export")
                                for action in ("auth-url", "callback")}:
            return Response(status_code=404)
        request.scope["path"] = path
        return await call_next(request)

    app.include_router(router)
