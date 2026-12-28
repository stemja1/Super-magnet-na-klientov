"""Authenticated company catalog and auditable data imports."""
import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.api.auth import get_current_user
from app.api.leads import lookup_company, lookup_rpo
from app.db.session import get_db
from app.models.company import Company, CompanyChange
from app.models.lead import Lead
from app.services.companies import Record, change, normalize, save
from app.services.enrichment.orsr import orsr
from app.services.leads import _matching_ico, evaluate_lead

router = APIRouter(prefix="/api/companies", tags=["companies"],
                   dependencies=[Depends(get_current_user)])


def identity(value):
    try:
        return normalize(value)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


def persist(db, record, source, ref=None):
    try:
        status = save(db, record, source, ref)
        db.commit()
        return {"ico": record.ico, "status": status}
    except (IntegrityError, StaleDataError):
        db.rollback()
        raise HTTPException(409, "Súbežná zmena firmy. Obnovte údaje.")


@router.get("")
def companies(q: str = "", city: str = "", sector: str = "", source: str = "",
              company_size: str = "", min_score: int | None = Query(None, ge=0, le=100),
              contact: bool = False, offset: int = Query(0, ge=0),
              limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    query = select(Company)
    if q.strip():
        query = query.where(or_(Company.name.icontains(q.strip(), autoescape=True),
                                Company.ico.startswith("".join(q.split()), autoescape=True)))
    for column, value in [(Company.city, city), (Company.sector, sector),
                          (Company.source, source), (Company.company_size, company_size)]:
        if value.strip():
            query = query.where(column == value.strip())
    if contact:
        query = query.where(or_(Company.email.is_not(None), Company.phone.is_not(None)))
    if min_score is not None:
        query = query.where(Company.score >= min_score)
    return db.scalars(query.order_by(Company.name, Company.ico).offset(offset).limit(limit)).all()


@router.post("")
def manual(record: Record, source: Literal["manual", "zrsr"] = "manual",
           db: Session = Depends(get_db)):
    return persist(db, record, source, "https://www.zrsr.sk/" if source == "zrsr" else None)


@router.post("/import")
def batch(file: UploadFile = File(...), source: Literal["csv", "finstat", "zrsr"] = "csv",
          licensed: bool = False, db: Session = Depends(get_db)):
    if source == "finstat" and not licensed:
        raise HTTPException(422, "Potvrďte oprávnenie na použitie exportu FinStat.")
    content = file.file.read(5 * 1024**2 + 1)
    if len(content) > 5 * 1024**2:
        raise HTTPException(413, "CSV presahuje 5 MiB")
    aliases = {"ičo": "ico", "company_name": "name", "názov": "name", "nazov": "name",
               "mesto": "city", "obec": "city", "odvetvie": "sector", "telefón": "phone",
               "e-mail": "email", "veľkosť": "company_size", "poznámka": "notes"}
    counts = dict(created=0, updated=0, unchanged=0)
    try:
        text = content.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text, newline=""),
                            delimiter=";" if ";" in text.partition("\n")[0] else ",", strict=True)
        headers = [x.strip().casefold() for x in next(reader, [])]
        keys = [aliases.get(k, k) for k in headers]
        if not {"ico", "name"} <= set(keys) or len(keys) != len(set(keys)):
            raise HTTPException(422, "Vyžadujú sa jedinečné hlavičky vrátane IČO a názvu.")
        seen = {}
        for i, values in enumerate(reader, 2):
            if not values:
                continue
            if i > 5001:
                raise HTTPException(413, "Najviac 5 000 riadkov")
            try:
                fields = {k: v for k, v in zip(keys, values, strict=True)
                          if k in Record.model_fields and v.strip()}
                record = Record(**fields)
            except ValueError:
                raise HTTPException(422, f"Neplatný záznam {i}. Import nebol uložený.")
            if record.ico in seen and seen[record.ico] != record:
                raise HTTPException(422, f"Rozdielne záznamy pre IČO {record.ico} v jednej dávke.")
            seen[record.ico] = record
            counts[save(db, record, source, f"CSV #{i}")] += 1
        db.commit()
    except (UnicodeError, csv.Error):
        db.rollback()
        raise HTTPException(422, "Neplatné CSV v UTF-8")
    except (IntegrityError, StaleDataError):
        db.rollback()
        raise HTTPException(409, "Konflikt pri importe")
    except HTTPException:
        db.rollback()
        raise
    return counts


@router.post("/{ico}/refresh")
def refresh(ico: str, source: Literal["rpo", "ruz", "orsr"], db: Session = Depends(get_db)):
    key = identity(ico)
    if source == "orsr":
        if orsr.mock:
            raise HTTPException(503, "Demo ORSR sa neukladá")
        item = orsr.get_by_ico(key)
        if item.status != "Načítané z ORSR" or item.ico != key:
            raise HTTPException(502, "ORSR nevrátil overiteľný výsledok")
        data = {"ico": key, "company_name": item.name,
                "source": f"https://www.orsr.sk/hladaj_ico.asp?ICO={key}"}
    else:
        data = lookup_rpo(key) if source == "rpo" else lookup_company(key)
    if data["ico"] != key:
        raise HTTPException(502, "Nesúhlasí IČO")
    try:
        record = Record(ico=key, name=data["company_name"], city=data.get("city"),
                        sector=data.get("sk_nace"))
    except ValidationError:
        raise HTTPException(502, "Neplatný záznam registra")
    return persist(db, record, source, data["source"])


def existing(db, ico):
    row = db.get(Company, identity(ico))
    if not row:
        raise HTTPException(404, "Firma sa nenašla")
    return row


@router.get("/{ico}")
def detail(ico: str, db: Session = Depends(get_db)):
    row = existing(db, ico)
    history = db.scalars(select(CompanyChange).where(CompanyChange.ico == row.ico)
                         .order_by(CompanyChange.id.desc())).all()
    contacts = db.scalars(select(Lead).where(_matching_ico(row.ico))).all()
    return {"company": row, "history": history, "contacts": contacts}


@router.post("/{ico}/score")
def score(ico: str, db: Session = Depends(get_db)):
    row = existing(db, ico)
    try:
        result = evaluate_lead(Lead(company_name=row.name, ico=row.ico, sector=row.sector,
                                    company_size=row.company_size, notes=row.notes))
        if result["score"] != row.score:
            change(db, row, {"score": result["score"]}, result["mode"], result["reason"][:500])
        db.commit()
    except ValueError:
        raise HTTPException(422, "Neplatné skóre modelu")
    except StaleDataError:
        db.rollback()
        raise HTTPException(409, "Firma sa zmenila, opakujte hodnotenie")
    return result
