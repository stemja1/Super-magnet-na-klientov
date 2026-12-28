"""LLM API router — local prompt execution with mock fallback."""
from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, HTTPException, Depends
from app.api.auth import get_current_user

from app.config import settings
from app.schemas import LLMPromptRequest, LLMPromptResponse
from app.services.llm_orchestrator import orchestrator

router = APIRouter(tags=["llm"])


@router.post(
    "/llm/prompt",
    response_model=LLMPromptResponse,
    summary="Spusti lokálny LLM prompt",
)
def prompt(req: LLMPromptRequest, _=Depends(get_current_user)):
    """Odošle prompt do LLM Orchestratora.

    Použije reálny llama.cpp model, ak je dostupný; inak deterministický
    mock režim, takže API je vždy volateľné (CI, vývoj).
    """
    try:
        result = orchestrator.generate(
            req.prompt,
            model_hint=req.model_hint,
            top_k=req.top_k,
            max_tokens=req.max_tokens,
            temperature=req.temperature,
            use_rag=req.use_rag,
        )
        return LLMPromptResponse(**result)
    except ValueError:
        raise HTTPException(422, "Skontrolujte veľkosť kontextu a limit tokenov")
    except Exception:  # pragma: no cover - defensive
        raise HTTPException(status_code=500, detail="LLM generation failed")


@router.get("/llm/status", summary="Stav LLM Orchestratora")
def status():
    return {
        "backend": orchestrator.backend,
        "model": Path(orchestrator.model_path).name or "mock",
        "gpu_offload_supported": orchestrator.gpu_capable,
        "requested_gpu_layers": settings.LLM_GPU_LAYERS,
        "context": settings.LLM_CONTEXT,
        "threads": settings.LLM_THREADS,
        "model_loaded": orchestrator.backend != "mock",
    }
