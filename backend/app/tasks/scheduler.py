"""Persistent, single-step workflow execution with atomic claims."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from sqlalchemy import JSON, Column, DateTime, Integer, String, select, update
from sqlalchemy.exc import IntegrityError

from app.db.session import Base
from app.models.lead import Lead
from app.models.sequence import Workflow
from app.services.email.inbox import Reply
from app.services.email.preferences import DeliveryDenied, address
from app.services.email.transport import outgoing
from app.services.leads import _enrich, score_lead
from app.services.sequences import _render
from app.services.workflows.engine import _eval_condition


def utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Scheduled(Base):
    __tablename__ = "scheduled_workflows"
    key = Column(String(64), primary_key=True)
    workflow_id = Column(Integer, nullable=False)
    lead_id = Column(Integer, nullable=False)
    recipient = Column(String(254))
    created = Column(DateTime, nullable=False, default=utc)
    due = Column(DateTime, nullable=False, index=True)
    state = Column(String(20), nullable=False, default="queued", index=True)
    remaining = Column(JSON, nullable=False)
    history = Column(JSON, nullable=False, default=list)
    revision = Column(Integer, nullable=False, default=0)


def validate(steps, depth=0):
    if not isinstance(steps, list) or depth > 8:
        raise ValueError("Neplatná štruktúra krokov")
    count = len(steps)
    for step in steps:
        if not isinstance(step, dict) or step.get("type") not in (
                "condition", "score", "enrich", "log", "wait", "send_email"):
            raise ValueError("Nepodporovaný krok")
        if step["type"] == "wait":
            hours = step.get("hours", 24)
            if type(hours) is not int or not 0 <= hours <= 8760:
                raise ValueError("Čakanie musí byť od 0 do 8760 hodín")
        if step["type"] == "condition":
            if step.get("field", "score") not in ("score", "sector", "company_size", "company_name", "source", "enriched"):
                raise ValueError("Neplatné pole podmienky")
            if step.get("op", ">=") not in ("==", "!=", ">", "<", ">=", "<="):
                raise ValueError("Neplatný operátor")
            for branch in ("then", "else"):
                count += validate(step.get(branch, []), depth + 1)
        if step["type"] == "send_email":
            if not all(isinstance(step.get(k), str) and step[k].strip() for k in ("subject", "body")):
                raise ValueError("Vyplňte predmet aj telo správy")
    if count > 100:
        raise ValueError("Najviac 100 krokov")
    return count


def schedule(db, wid, lid, due):
    wf, lead = db.get(Workflow, wid), db.get(Lead, lid)
    if not wf or not lead:
        raise LookupError
    steps = wf.definition.get("steps")
    if not validate(steps):
        raise ValueError("Chýbajú kroky")
    due = due.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0)
    key = sha256(f"{wid}/{lid}/{due.isoformat()}".encode()).hexdigest()
    job = Scheduled(key=key, workflow_id=wid, lead_id=lid, recipient=lead.email,
                    remaining=steps, due=due)
    db.add(job)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(Scheduled, key) is None:
            raise
    return key


def advance(db, key, revision, now, allow_mail):
    job = db.get(Scheduled, key)
    if not job or job.state != "queued" or job.revision != revision or job.due > now:
        return False
    step, *tail = job.remaining
    kind = step["type"]
    mail = kind == "send_email"
    if mail and not allow_mail:
        return False
    # A sending claim survives process failure. A normal step rolls back with its transaction.
    claimed = db.execute(update(Scheduled).where(
        Scheduled.key == key, Scheduled.revision == revision, Scheduled.state == "queued",
        Scheduled.due <= now).values(revision=revision + 1, state="sending" if mail else "running"))
    if not claimed.rowcount:
        db.rollback()
        return False
    if mail:
        db.commit()
    try:
        lead = db.get(Lead, job.lead_id)
        state, due = "queued", now
        result = {"step": kind, "at": now.isoformat() + "Z"}
        if not lead:
            state = "missing_lead"
        elif kind == "wait":
            due += timedelta(hours=step.get("hours", 24))
        elif kind == "condition":
            branch = "then" if _eval_condition(getattr(lead, step.get("field", "score")), step.get("op", ">="),
                                                step.get("value", 0)) else "else"
            tail = step.get(branch, []) + tail
            result["branch"] = branch
        elif kind == "log":
            result["message"] = str(step.get("message", ""))[:500]
        elif kind == "score":
            lead.score = score_lead(lead)
            result["score"] = lead.score
        elif kind == "enrich":
            _enrich(lead)
            result["enriched"] = lead.enriched
        elif mail:
            recipient = address(lead.email)
            if recipient != address(job.recipient):
                state = "recipient_changed"
            elif db.scalar(select(Reply.key).where(Reply.sender == recipient,
                                                   Reply.imported_at >= job.created).limit(1)):
                state = "replied"
            else:
                sent = outgoing().send_email(recipient, _render(step["subject"], lead),
                                             _render(step["body"], lead), db=db)
                result["mode"] = sent["mode"]
                result["message_id"] = sent["message_id"]
        job.remaining = tail
        job.history = [*job.history, result]
        job.due = due
        job.state = "done" if not tail and state == "queued" else state
        db.commit()
    except Exception as exc:
        db.rollback()
        state = "blocked" if isinstance(exc, DeliveryDenied) else "uncertain" if mail else "failed"
        expected = "sending" if mail else "queued"
        db.execute(update(Scheduled).where(Scheduled.key == key, Scheduled.state == expected,
                                          Scheduled.revision == revision + int(mail)).values(state=state))
        db.commit()
    return True


def tick(db, allow_mail=False, now=None):
    now = now or utc()
    rows = db.execute(select(Scheduled.key, Scheduled.revision).where(
        Scheduled.state == "queued", Scheduled.due <= now).order_by(Scheduled.due, Scheduled.key)).all()
    processed = 0
    for key, revision in rows:
        if advance(db, key, revision, now, allow_mail):
            processed += 1
        if processed >= 100:
            break
    return processed
