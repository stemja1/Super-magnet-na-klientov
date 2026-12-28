"""Append-only mail decisions. A recorded refusal takes precedence over any basis."""
from datetime import datetime, timezone
import re

from sqlalchemy import Column, DateTime, Integer, String, select

from app.db.session import Base
from app.models.lead import Lead
from app.models.sequence import SequenceEnrollment


class MailEvent(Base):
    __tablename__ = "mail_events"
    id = Column(Integer, primary_key=True)
    email = Column(String(254), index=True, nullable=False)
    action = Column(String(20), nullable=False)
    evidence = Column(String(500), nullable=False)
    actor = Column(String(64), nullable=False)
    at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class DeliveryDenied(Exception):
    pass


def address(value):
    if not isinstance(value, str) or not value.isascii():
        raise DeliveryDenied("invalid")
    value = value.strip(" ").lower()
    if (len(value) > 254 or ".." in value or not re.fullmatch(
            r"[a-z0-9_+%-][a-z0-9._+%-]{0,63}@[a-z0-9-]+(?:\.[a-z0-9-]+)+", value)):
        raise DeliveryDenied("invalid")
    local, domain = value.split("@")
    if local.endswith(".") or any(len(x) > 63 or x.startswith("-") or x.endswith("-")
                                  for x in domain.split(".")):
        raise DeliveryDenied("invalid")
    return value


def check(db, email, live=False):
    key = address(email)
    actions = set(db.scalars(select(MailEvent.action).where(MailEvent.email == key).distinct()))
    if actions & {"refusal", "unsubscribe"}:
        raise DeliveryDenied("blocked")
    if live and "basis" not in actions:
        raise DeliveryDenied("missing_basis")
    return key


def record(db, key, action, evidence, actor):
    if action == "basis":
        check(db, key)
    db.add(MailEvent(email=key, action=action, evidence=evidence, actor=actor))
    stopped = 0
    if action != "basis":
        active = select(SequenceEnrollment, Lead.email).join(
            Lead, SequenceEnrollment.lead_id == Lead.id).where(SequenceEnrollment.status.in_(["active", "waiting_basis", "sending"]))
        for enrollment, email in db.execute(active):
            if email and email.strip().lower() == key:
                enrollment.status = "stopped"
                stopped += 1
    db.commit()
    return {"stopped": stopped, "blocked": action != "basis"}
