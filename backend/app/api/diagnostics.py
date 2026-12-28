"""Authenticated local checks. Never contact an external service or return secrets."""
import os
import shutil
from importlib.util import find_spec
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.auth import get_current_user
from app.db.session import engine
from app.services.email import gmail
from app.services.enrichment.orsr import orsr
from app.services.integrations import sheets_docs
from app.services.llm_orchestrator import orchestrator
from app.services.embeddings import store, embedder

router = APIRouter()


def oauth_mode(factory):
    try:
        return "configured" if factory().mode() == "live" else "sandbox"
    except Exception:
        return "error"


@router.get("/api/diagnostics", dependencies=[Depends(get_current_user)])
def diagnostics():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM users LIMIT 1"))
        database = "ok"
    except SQLAlchemyError:
        database = "error"
    whisper = shutil.which(os.getenv("WHISPER_CLI", "whisper-cli"))
    model = Path(os.getenv("WHISPER_MODEL", ""))
    google = oauth_mode(sheets_docs.get_client)
    return {
        "API / JWT": "ok",
        engine.dialect.name: database,
        "LLM / hodnotenie / analýza": orchestrator.backend,
        "Model": Path(orchestrator.model_path).name or "mock",
        "Podpora GPU v llama.cpp": "configured" if orchestrator.gpu_capable else "unavailable",
        "Embeddings": "hash" if embedder._st is False else "local",
        "Index": "FAISS" if store._index is not None else "NumPy",
        "Gmail": oauth_mode(gmail.get_client),
        "Google Sheets": google,
        "Google Docs": google,
        "ORSR": "mock" if orsr.mock else "unchecked",
        "DNS": "configured" if shutil.which("dig") or find_spec("dns") else "unavailable",
        "Whisper": "configured" if whisper and model.is_file() else "sandbox",
        "Sekvencie / workflow": "manual",
        "Redis / Celery": "unused",
    }
