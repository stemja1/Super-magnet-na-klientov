"""Export API: CSV (backend), Google Sheets / Docs (OAuth, sandbox fallback)."""
from __future__ import annotations

import csv
import tempfile
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session

from app.api.auth import get_current_user, require_admin
from app.api import google_export
from app.db.session import get_db
from app.models.lead import Lead
from app.services.integrations.sheets_docs import SheetsDocsConnector

router = APIRouter(
    prefix="/api/export",
    tags=["export"],
)
router.include_router(google_export.router)

_FIELDS = ["id", "company_name", "ico", "contact_name", "email", "phone", "sector", "company_size", "score", "enriched", "source"]


def _csv_value(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@router.get("/leads.csv", dependencies=[Depends(get_current_user)])
def export_leads_csv(db: Session = Depends(get_db)):
    def chunks():
        rows = db.query(*(getattr(Lead, field) for field in _FIELDS)).order_by(Lead.id)
        # Finish the SELECT before yielding so slow clients cannot hold a SQLite read lock.
        with tempfile.SpooledTemporaryFile(max_size=512 * 1024, mode="w+t",
                                           encoding="utf-8", newline="") as buf:
            writer = csv.writer(buf)
            writer.writerow(_FIELDS)
            for row in rows.yield_per(500):
                writer.writerow([_csv_value(value) for value in row])
            buf.seek(0)
            while chunk := buf.read(16384):
                yield chunk

    return StreamingResponse(
        chunks(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=leads.csv"},
    )


class SheetsExportRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    all_leads: StrictBool = False
    spreadsheet_id: str
    rows: Optional[List[List[str]]] = None
    range: str = "Sheet1"


class DocsExportRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    all_leads: StrictBool = False
    title: str
    content: Optional[str] = None


def _lead_rows(db: Session) -> List[List[str]]:
    leads = db.query(Lead).order_by(Lead.id).all()
    rows = [["id", "company_name", "ico", "email", "sector", "score"]]
    for l in leads:
        rows.append([str(l.id), l.company_name, l.ico or "", l.email or "", l.sector or "", str(l.score or "")])
    return rows


@router.post("/google-sheets", dependencies=[Depends(require_admin)])
def to_sheets(req: SheetsExportRequest, db: Session = Depends(get_db)):
    connector = SheetsDocsConnector()
    if "rows" in req.model_fields_set and (req.all_leads or not req.rows):
        raise HTTPException(422, "Zadajte neprázdne riadky alebo potvrďte úplný export.")
    with google_export.authorized_write(connector.client, req.all_leads or bool(req.rows)):
        rows = _lead_rows(db) if req.all_leads else req.rows or []
        return connector.append_rows(req.spreadsheet_id, rows, req.range)


@router.post("/google-docs", dependencies=[Depends(require_admin)])
def to_docs(req: DocsExportRequest, db: Session = Depends(get_db)):
    connector = SheetsDocsConnector()
    text = req.content or ""
    if "content" in req.model_fields_set and (req.all_leads or not text.strip()):
        raise HTTPException(422, "Zadajte neprázdny text alebo potvrďte úplný export.")
    with google_export.authorized_write(connector.client, req.all_leads or bool(text.strip())):
        if req.all_leads:
            leads = db.query(Lead).order_by(Lead.id).all()
            text = "\n".join(f"- {l.company_name} ({l.email or '?'})" for l in leads)
        return connector.create_doc(req.title, text)
