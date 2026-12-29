"""Single-profile Sheets/Docs consent on the fixed-origin web backend."""
import base64
import hashlib
import secrets
from contextlib import contextmanager
from threading import RLock
from urllib.error import HTTPError
from time import monotonic
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from app.api.auth import require_admin
from app.services.integrations import sheets_docs

router = APIRouter()
_cookie = "smk_export_session"
_path = "/api/export/callback"
_lock = RLock()
_pending = {}


@router.get("/status", dependencies=[Depends(require_admin)])
def status(response: Response):
    client = sheets_docs.get_client()
    response.headers["Cache-Control"] = "no-store"
    return {"configured": client.is_configured(), "mode": "reconnect" if client.needs_reconnect() else client.mode(),
            "reconnect": client.needs_reconnect()}


@router.get("/auth-url", dependencies=[Depends(require_admin)])
def auth_url(request: Request, response: Response):
    client = sheets_docs.get_client()
    if not client.is_configured():
        raise HTTPException(400, "Nastavte GOOGLE_CLIENT_ID a GOOGLE_CLIENT_SECRET.")
    redirect = urlsplit(client.redirect_uri)
    if (redirect.hostname != request.url.hostname or redirect.path != _path
            or redirect.query or redirect.fragment or redirect.username is not None
            or redirect.netloc != request.url.netloc or redirect.scheme != request.url.scheme
            or (redirect.scheme != "https" and redirect.hostname not in ("localhost", "127.0.0.1", "::1"))):
        raise HTTPException(400, "Otvorte backend na adrese z GOOGLE_REDIRECT_URI.")
    session = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    url, state = client.get_auth_url()
    with _lock:
        _pending.clear()
        _pending[state] = (session, monotonic() + 600, verifier)
    response.set_cookie(_cookie, session, max_age=600, path=_path, httponly=True,
                        secure=redirect.scheme == "https", samesite="lax")
    response.headers["Cache-Control"] = "no-store"
    return {"url": url + "&code_challenge_method=S256&code_challenge=" + challenge}


@router.get("/callback")
def callback(request: Request):
    # The browser redirect carries no application JWT. Never echo the query string.
    def result(status_code, detail):
        return JSONResponse({"ok": status_code == 200, "detail": detail}, status_code=status_code,
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

    params = request.query_params
    state = params.get("state", "")
    session = request.cookies.get(_cookie, "")
    with _lock:
        pending = _pending.get(state)
        if (not pending or len(params.getlist("state")) != 1 or not session.isascii()
                or not secrets.compare_digest(session, pending[0])):
            return result(400, "Neplatná požiadavka OAuth.")
        del _pending[state]
        if pending[1] <= monotonic() or "error" in params or not params.get("code") or len(params.getlist("code")) != 1:
            return result(400, "Súhlas bol odmietnutý alebo vypršal. Začnite znova.")
        try:
            sheets_docs.get_client().exchange_code(params["code"], verifier=pending[2])
        except (OSError, ValueError, TypeError, KeyError, RuntimeError):
            return result(502, "Autorizácia Google zlyhala. Skontrolujte obe oprávnenia a zopakujte pripojenie.")
    response = result(200, "Google Sheets a Docs sú pripojené. Toto okno môžete zavrieť.")
    response.delete_cookie(_cookie, path=_path)
    return response


@contextmanager
def authorized_write(client, selected):
    # Keep one account throughout both Docs requests, including concurrent reauthorization.
    with _lock:
        if client.needs_reconnect():
            raise HTTPException(409, "Pripojte účet Google znova.")
        if not selected and client.mode() == "live":
            raise HTTPException(422, "Vyberte údaje alebo potvrďte úplný export.")
        try:
            yield
        except HTTPError as exc:
            if exc.code == 401 or client.needs_reconnect():
                client.reconnect_required = True
                raise HTTPException(409, "Pripojte účet Google znova.") from exc
            raise HTTPException(502, "Google odmietol export. Skontrolujte prístup a cieľ.") from exc
        except (OSError, ValueError, RuntimeError, TypeError, KeyError) as exc:
            raise HTTPException(502, "Export zlyhal. Pred opakovaním skontrolujte cieľ.") from exc
