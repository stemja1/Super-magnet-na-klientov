"""Sequence business logic: create, enroll, A/B variants, run due steps."""
from __future__ import annotations

import random
from sqlalchemy import update, select
from sqlalchemy.exc import IntegrityError
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.lead import Lead
from app.models.sequence import CampaignDelivery, Sequence, SequenceEnrollment
from app.services.email.gmail import GmailConnector
from app.services.email.transport import SMTPConnector, outgoing
from app.services.email.preferences import DeliveryDenied, check


def create_sequence(
    db: Session,
    name: str,
    steps: Optional[List[dict]] = None,
    ab_enabled: bool = False,
    variants: Optional[Dict[str, List[dict]]] = None,
) -> Sequence:
    seq = Sequence(
        name=name,
        steps=steps or [],
        ab_enabled=ab_enabled,
        variants=variants,
    )
    db.add(seq)
    db.commit()
    db.refresh(seq)
    return seq


def list_sequences(db: Session) -> List[Sequence]:
    return db.query(Sequence).order_by(Sequence.id.desc()).all()


def get_sequence(db: Session, sid: int) -> Optional[Sequence]:
    return db.get(Sequence, sid)


def enroll(db: Session, sid: int, lead_ids: List[int]) -> dict:
    # Serialize enrollments for this campaign, including repeated API requests.
    db.execute(update(Sequence).where(Sequence.id == sid).values(name=Sequence.name))
    seq = db.get(Sequence, sid)
    if not seq:
        db.rollback()
        return {"enrolled": 0}
    count = 0
    for lid in dict.fromkeys(lead_ids):
        if db.query(SequenceEnrollment.id).filter_by(sequence_id=sid, lead_id=lid).filter(
                SequenceEnrollment.status != "waiting_basis").first():
            continue
        lead = db.get(Lead, lid)
        if lead is None:
            continue
        waiting = db.query(SequenceEnrollment).filter_by(
            sequence_id=sid, lead_id=lid, status="waiting_basis").first()
        if waiting and not lead.email:
            continue
        if lead.email:
            try:
                check(db, lead.email, live=waiting is not None)
            except DeliveryDenied:
                continue
        if waiting:
            waiting.status = "active"
            count += 1
            continue
        variant = (
            random.choice(["A", "B"]) if seq.ab_enabled else "A"
        )
        db.add(
            SequenceEnrollment(
                sequence_id=sid,
                lead_id=lid,
                step_index=0,
                status="active",
                variant=variant,
                next_run_at=datetime.now(timezone.utc),
            )
        )
        count += 1
    db.commit()
    return {"enrolled": count, "ab_enabled": seq.ab_enabled}


def _variant_steps(seq: Sequence, variant: str) -> List[dict]:
    if seq.ab_enabled and seq.variants:
        return seq.variants.get(variant, seq.steps) or []
    return seq.steps or []


def _render(template: str, lead: Lead) -> str:
    return re.sub(r"\{(company_name|contact_name|email)\}",
                  lambda match: getattr(lead, match[1]) or "", template)


def run_due(
    db: Session,
    now: Optional[datetime] = None,
    connector=None,
    sequence_id: Optional[int] = None,
) -> dict:
    now = now or datetime.now(timezone.utc)
    connector = connector or outgoing()
    q = db.query(SequenceEnrollment).filter(
        SequenceEnrollment.status == "active", SequenceEnrollment.next_run_at <= now
    )
    if sequence_id is not None:
        q = q.filter(SequenceEnrollment.sequence_id == sequence_id)
    due = q.with_entities(SequenceEnrollment.id, SequenceEnrollment.step_index).all()
    processed = sent = uncertain = 0
    for eid, index in due:
        claim = db.execute(update(SequenceEnrollment).where(
            SequenceEnrollment.id == eid, SequenceEnrollment.status == "active",
            SequenceEnrollment.step_index == index, SequenceEnrollment.next_run_at <= now
        ).values(status="sending"))
        db.commit()
        if claim.rowcount != 1:
            continue
        processed += 1
        enr = db.get(SequenceEnrollment, eid)
        if not enr or enr.status != "sending":
            continue
        seq = db.get(Sequence, enr.sequence_id)
        lead = db.get(Lead, enr.lead_id)
        steps = _variant_steps(seq, enr.variant) if seq else []
        result = {"status": "done"}
        if lead and lead.email and index < len(steps):
            step = steps[index]
            subject = _render(step.get("subject", ""), lead)
            body = _render(step.get("body", ""), lead)
            try:
                recipient = check(db, lead.email)
            except DeliveryDenied:
                enr.status = "stopped"
                db.commit()
                continue
            reservation = CampaignDelivery(sequence_id=seq.id, recipient=recipient, step_index=index)
            db.add(reservation)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                if not db.get(CampaignDelivery, (seq.id, recipient, index)):
                    raise
                db.execute(update(SequenceEnrollment).where(
                    SequenceEnrollment.id == eid, SequenceEnrollment.status == "sending"
                ).values(status="duplicate"))
                db.commit()
                continue
            if enr.status != "sending" or (lead.email or "").strip().lower() != recipient:
                db.execute(update(SequenceEnrollment).where(
                    SequenceEnrollment.id == eid, SequenceEnrollment.status == "sending"
                ).values(status="stopped"))
                db.delete(reservation)
                db.commit()
                continue
            try:
                if isinstance(connector, (GmailConnector, SMTPConnector)):
                    connector.send_email(to=recipient, subject=subject, body=body, db=db)
                else:
                    connector.send_email(to=check(db, recipient, live=True), subject=subject, body=body)
            except DeliveryDenied as exc:
                db.delete(reservation)
                result["status"] = "waiting_basis" if str(exc) == "missing_basis" else "stopped"
            except Exception:
                # The server may have accepted the message before the connection failed.
                db.rollback()
                result["status"] = "uncertain"
                uncertain += 1
            else:
                sent += 1
                result["step_index"] = index + 1
                if index + 1 < len(steps):
                    delay = int(steps[index + 1].get("delay_hours", 24))
                    result.update(status="active", next_run_at=now + timedelta(hours=delay))
        db.execute(update(SequenceEnrollment).where(
            SequenceEnrollment.id == eid, SequenceEnrollment.status == "sending",
            SequenceEnrollment.step_index == index).values(**result))
        db.commit()
    return {"processed": processed, "sent": sent, "uncertain": uncertain}


def ab_report(db: Session, sid: int) -> dict:
    enrollments = (
        db.query(SequenceEnrollment)
        .filter(SequenceEnrollment.sequence_id == sid)
        .all()
    )
    counts = {"A": 0, "B": 0, "total": len(enrollments)}
    for e in enrollments:
        if e.variant in counts:
            counts[e.variant] += 1
    return counts
