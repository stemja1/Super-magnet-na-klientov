"""Leads API: CRUD, CSV import, LLM scoring. Auth required."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, status, UploadFile
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db.session import get_db
from app.models.lead import Lead, Opportunity
from app.models.user import User
from app.schemas_lead import LeadCreate, LeadOut, LeadUpdate
from app.services import leads as leads_svc
from app.services.enrichment import rpo, ruz

router = APIRouter(
    prefix="/api/leads",
    tags=["leads"],
    dependencies=[Depends(get_current_user)],
)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=LeadOut)
def create_lead(data: LeadCreate, db: Session = Depends(get_db)):
    return leads_svc.create_lead(db, data)


@router.get("", response_model=list[LeadOut])
def list_leads(
    db: Session = Depends(get_db),
    company_name: Optional[str] = None,
    sector: Optional[str] = None,
    ico: Optional[str] = None,
    source: Optional[str] = None,
    company_size: Optional[str] = None,
    min_score: Optional[float] = None,
    enriched: Optional[bool] = None,
    skip: int = 0,
    limit: int = 50,
):
    return leads_svc.list_leads(
        db,
        company_name=company_name,
        sector=sector,
        ico=ico, source=source, company_size=company_size,
        min_score=min_score,
        enriched=enriched,
        skip=skip,
        limit=limit,
    )


class Move(BaseModel):
    stage: Literal["new", "talk", "offer", "won", "lost"]
    revision: int = Field(ge=0, strict=True)


@router.get("/pipeline")
def pipeline(db: Session = Depends(get_db)):
    rows = db.query(Lead.id, Lead.company_name, Lead.sector, Lead.score,
                    func.coalesce(Opportunity.stage, "new").label("stage"),
                    func.coalesce(Opportunity.revision, 0).label("revision")
                    ).outerjoin(Opportunity, Lead.id == Opportunity.lead_id).order_by(Lead.id.desc())
    return [dict(row._mapping) for row in rows]


@router.put("/pipeline/{lead_id}")
def move(lead_id: int, change: Move, db: Session = Depends(get_db)):
    conflict = HTTPException(409, "Fáza sa už zmenila. Obnovte prehľad.")
    if not db.get(Lead, lead_id):
        raise HTTPException(404, "Kontakt sa nenašiel")
    if change.revision == 0:
        db.add(Opportunity(lead_id=lead_id, stage=change.stage, revision=1))
    else:
        result = db.execute(update(Opportunity).where(
            Opportunity.lead_id == lead_id, Opportunity.revision == change.revision
        ).values(stage=change.stage, revision=change.revision + 1))
        if not result.rowcount:
            raise conflict
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict
    return {"stage": change.stage, "revision": change.revision + 1}


@router.get("/overview")
def overview(db: Session = Depends(get_db)) -> dict[str, float | int]:
    total, scored, score_sum, enriched = db.query(
        func.count(Lead.id), func.count(Lead.score), func.sum(Lead.score),
        func.count(Lead.id).filter(Lead.enriched == 1),
    ).one()
    return dict(total=total, scored=scored, score_sum=score_sum or 0, enriched=enriched)


@router.get("/ruz/{ico}")
def lookup_company(ico: str):
    return _lookup(ruz, ico)


@router.get("/rpo/{ico}")
def lookup_rpo(ico: str):
    return _lookup(rpo, ico)


def _lookup(registry, ico):
    if len(ico) != 8 or not ico.isascii() or not ico.isdigit():
        raise HTTPException(422, "IČO musí mať osem číslic")
    try:
        return registry.lookup(ico)
    except KeyError:
        raise HTTPException(404, "IČO sa v registri nenašlo")
    except LookupError as exc:
        raise HTTPException(409, str(exc))
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            raise HTTPException(429, "Register obmedzil počet požiadaviek. Skúste neskôr.")
        raise HTTPException(502, "Register neodpovedal úspešne")
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Register nevrátil platný záznam")


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = leads_svc.get_lead(db, lead_id)
    if not lead:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kontakt sa nenašiel")
    return lead


@router.put("/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: int, data: LeadUpdate, db: Session = Depends(get_db)):
    if "company_name" in data.model_fields_set and not (data.company_name or "").strip():
        raise HTTPException(422, "Chýba názov firmy")
    lead = leads_svc.update_lead(db, lead_id, data)
    if not lead:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kontakt sa nenašiel")
    return lead


@router.delete("/{lead_id}", status_code=status.HTTP_200_OK)
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    if not leads_svc.delete_lead(db, lead_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kontakt sa nenašiel")
    return {"deleted": lead_id}


@router.post("/import", status_code=status.HTTP_202_ACCEPTED)
async def import_leads(merge_ico: bool = False, file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read(5 * 1024**2 + 1)
    if len(content) > 5 * 1024**2:
        raise HTTPException(413, "CSV presahuje 5 MiB")
    return leads_svc.import_csv(db, content, merge_ico=merge_ico)


@router.post("/{lead_id}/score")
def score_lead(lead_id: int, db: Session = Depends(get_db)):
    lead: Lead | None = leads_svc.get_lead(db, lead_id)
    if not lead:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Kontakt sa nenašiel")
    try:
        result = leads_svc.evaluate_lead(lead)
    except ValueError:
        raise HTTPException(422, "Model nevrátil platné skóre")
    lead.score = result["score"]
    db.commit()
    return {"lead_id": lead_id, **result}
