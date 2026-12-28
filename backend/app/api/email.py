"""Email API: Gmail OAuth + send (auth required for send)."""
from __future__ import annotations

from typing import Literal, Optional
from app.services.email import preferences as prefs

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user, require_admin
from time import monotonic
from threading import Lock

_pending = {}
_lock = Lock()
from app.db.session import get_db
from app.models.user import User
from app.services.email.gmail import GmailConnector, get_client
from app.services.email.deliverability import DeliverabilityChecker

router = APIRouter(prefix="/api/email", tags=["email"])


class DeliverabilityRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    domain: str = Field(max_length=253, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9.-]*[a-zA-Z0-9]$")


@router.post("/deliverability")
def deliverability(req: DeliverabilityRequest, _: User = Depends(get_current_user)):
    return DeliverabilityChecker().check(req.domain)


@router.get("/status")
def status():
    client = get_client()
    return {"configured": client.is_configured(), "mode": client.mode()}


@router.get("/auth-url")
def auth_url(_=Depends(require_admin)):
    client = get_client()
    if not client.is_configured():
        raise HTTPException(
            http_status.HTTP_400_BAD_REQUEST,
            "Gmail OAuth nie je nakonfigurované (nastav GMAIL_CLIENT_ID/SECRET)",
        )
    url, state = client.get_auth_url()
    with _lock:
        _pending.clear()
        _pending[state] = monotonic() + 600
    return {"url": url}


@router.get("/callback")
def callback(code: str = Query(...), state: str = Query(...)):
    client = get_client()
    if not client.is_configured():
        raise HTTPException(http_status.HTTP_400_BAD_REQUEST, "Gmail OAuth nie je nakonfigurované")
    with _lock:
        expiry = _pending.pop(state, 0)
    if expiry <= monotonic():
        raise HTTPException(400, "Neplatný stav OAuth")
    client.exchange_code(code)
    return {"ok": True, "state": state}


class SendEmailRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    to: str
    subject: str
    body: str
    lead_id: Optional[int] = None


@router.post("/send")
def send_email(
    req: SendEmailRequest,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return GmailConnector().send_email(to=req.to, subject=req.subject, body=req.body, db=db)
    except prefs.DeliveryDenied as exc:
        if str(exc) == "invalid":
            raise HTTPException(422, "Zadajte jednu platnú e-mailovú adresu")
        raise HTTPException(403, "Kontaktovanie je zablokované alebo chýba právny základ")


class Recipient(BaseModel):
    email: str = Field(max_length=260)

    def key(self):
        try:
            return prefs.address(self.email)
        except prefs.DeliveryDenied:
            raise HTTPException(422, "Zadajte jednu platnú e-mailovú adresu")


class Preference(Recipient):
    action: Literal["unsubscribe", "refusal", "basis"]
    evidence: str = Field(default="", max_length=500)


@router.post("/preferences")
def save_preference(req: Preference, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if req.action == "basis":
        require_admin(user)
        if not req.evidence.strip():
            raise HTTPException(422, "Uveďte právny základ a odkaz na dôkaz")
    try:
        return prefs.record(db, req.key(), req.action, req.evidence.strip(), user.username)
    except prefs.DeliveryDenied:
        raise HTTPException(409, "Právny základ nemôže zrušiť zákaz kontaktovania")


@router.post("/preferences/lookup")
def lookup(req: Recipient, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    events = db.query(prefs.MailEvent).filter_by(email=req.key()).order_by(prefs.MailEvent.id.desc()).all()
    return {"blocked": any(e.action != "basis" for e in events), "events": events}
