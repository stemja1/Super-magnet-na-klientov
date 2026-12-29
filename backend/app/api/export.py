"""Export API: CSV (backend), Google Sheets / Docs (OAuth, sandbox fallback)."""
from __future__ import annotations

import csv
import tempfile
from typing import List, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db.session import get_db
from app.models.lead import Lead
from app.models.user import User
from app.services.integrations.sheets_docs import SheetsDocsConnector

router = APIRouter(
    prefix="/api/export",
    tags=["export"],
    dependencies=[Depends(get_current_user)],
)

_FIELDS = ["id", "company_name", "ico", "contact_name", "email", "phone", "sector", "company_size", "score", "enriched", "source"]


def _csv_value(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@router.get("/leads.csv")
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
    spreadsheet_id: str
    rows: Optional[List[List[str]]] = None
    range: str = "Sheet1"


class DocsExportRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    title: str
    content: Optional[str] = None


def _lead_rows(db: Session) -> List[List[str]]:
    leads = db.query(Lead).order_by(Lead.id).all()
    rows = [["id", "company_name", "ico", "email", "sector", "score"]]
    for l in leads:
        rows.append([str(l.id), l.company_name, l.ico or "", l.email or "", l.sector or "", str(l.score or "")])
    return rows


@router.post("/google-sheets")
def to_sheets(req: SheetsExportRequest, db: Session = Depends(get_db)):
    rows = req.rows or _lead_rows(db)
    return SheetsDocsConnector().append_rows(req.spreadsheet_id, rows, req.range)


@router.post("/google-docs")
def to_docs(req: DocsExportRequest, db: Session = Depends(get_db)):
    text = req.content or ""
    if not text:
        leads = db.query(Lead).order_by(Lead.id).all()
        text = "\n".join(f"- {l.company_name} ({l.email or '?'})" for l in leads)
    return SheetsDocsConnector().create_doc(req.title, text)
