"""Admin management for scheduled workflows."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.db.session import get_db
from app.tasks.scheduler import Scheduled, schedule

router = APIRouter(prefix="/api/schedules", tags=["schedules"], dependencies=[Depends(require_admin)])


class Request(BaseModel):
    workflow_id: int
    lead_id: int
    due: AwareDatetime


@router.post("")
def create(data: Request, db: Session = Depends(get_db)):
    try:
        return {"key": schedule(db, data.workflow_id, data.lead_id, data.due)}
    except LookupError:
        raise HTTPException(404, "Workflow alebo kontakt sa nenašiel")
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("")
def jobs(offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    rows = db.query(Scheduled).order_by(Scheduled.created.desc(), Scheduled.key).offset(offset).limit(50)
    return [{"key": j.key, "workflow_id": j.workflow_id, "lead_id": j.lead_id,
             "state": j.state, "due": j.due.isoformat() + "Z", "history": j.history,
             "next": j.remaining[0]["type"] if j.remaining and j.state == "queued" else None} for j in rows]


@router.post("/{key}/cancel")
def cancel(key: str, db: Session = Depends(get_db)):
    changed = db.execute(update(Scheduled).where(Scheduled.key == key, Scheduled.state == "queued")
                         .values(state="cancelled"))
    db.commit()
    if not changed.rowcount:
        raise HTTPException(409, "Zrušiť možno iba čakajúcu úlohu")
    return {"cancelled": True}
