"""LLM Orchestrator.

Wraps a local llama.cpp (GGUF) model with a graceful **mock fallback** so the
service is fully runnable *before* any model weights are downloaded — ideal for
CI, code review, and development on constrained hardware.

Design rules (spec §8):
  * Prefer a local 7B quantized model; fall back to 3B when RAM/VRAM is tight.
  * CPU inference (llama.cpp) when no GPU is available.
  * RAG: prepend retrieved context (max 2-3 docs) when ``use_rag`` is set.
  * Cache identical (prompt + params) generations to avoid repeat work.
"""
from __future__ import annotations

import hashlib
import logging
from threading import Lock
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import BASE_DIR, settings

logger = logging.getLogger("llm_orchestrator")

VALID_HINTS = ("7b", "3b")

# --- In-memory RAG corpus (placeholder for FAISS, wired in Sprint 1) ------
_RAG_CORPUS: List[Dict[str, str]] = []


def register_rag_documents(docs: List[Dict[str, str]]) -> None:
    """Seed the RAG corpus. Replaced by FAISS ``upsert`` in Sprint 1."""
    _RAG_CORPUS.extend(docs)


def _retrieve(query: str, top_k: int = 3) -> List[str]:
    """Use the persisted index or a legacy in-memory corpus."""
    from app.services.embeddings import store, embedder
    if store.ids:
        vector = embedder.embed([query])[0]
        hits = store.search(vector, top_k)
        return [store.texts[hit["id"]][:900] for hit in hits if hit["score"] > 0]
    q_tokens = set(query.lower().split())
    scored = []
    for doc in _RAG_CORPUS:
        text = doc.get("text", "")
        overlap = len(q_tokens & set(text.lower().split()))
        if overlap:
            scored.append((overlap, text))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [text for _, text in scored[:top_k]]


@dataclass
class GenerationResult:
    text: str
    backend: str
    model: str
    model_hint: Optional[str]
    tokens_used: Optional[int]
    finish_reason: Optional[str]
    cached: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "backend": self.backend,
            "model": self.model,
            "model_hint": self.model_hint,
            "tokens_used": self.tokens_used,
            "finish_reason": self.finish_reason,
            "cached": self.cached,
        }


class LLMOrchestrator:
    def __init__(self) -> None:
        self._lock = Lock()
        self.gpu_capable = False
        self.model = None
        self.backend = "mock"
        self.model_path = ""
        self._cache: Dict[str, GenerationResult] = {}
        self._load_model()

    # ---- model loading / fallback -------------------------------------
    def _resolve_model_path(self) -> str:
        if os.getenv("LLM_DISABLED") == "1":
            return ""
        if settings.LLM_MODEL_PATH:
            location = Path(settings.LLM_MODEL_PATH).expanduser()
            if location.is_file():
                return str(location)
            folders = [location]
        else:
            folders = [BASE_DIR.parent / "models" / "gguf", BASE_DIR]
        for folder in folders:
            preferred = folder / "Qwen3-8B-Q4_K_M.gguf"
            if preferred.is_file():
                return str(preferred)
            for candidate in sorted(folder.glob("*.gguf")):
                if candidate.is_file():
                    return str(candidate)
        return ""

    def _load_model(self) -> None:
        path = self._resolve_model_path()
        if path and os.path.exists(path):
            try:
                from llama_cpp import Llama, llama_supports_gpu_offload
                self.gpu_capable = bool(llama_supports_gpu_offload())

                self.model = Llama(
                    model_path=path,
                    n_gpu_layers=settings.LLM_GPU_LAYERS,
                    n_ctx=settings.LLM_CONTEXT,
                    n_threads=settings.LLM_THREADS,
                    n_threads_batch=settings.LLM_THREADS,
                    verbose=os.getenv("LLM_VERBOSE") == "1",
                )
                self.backend = "llama_cpp"
                self.model_path = path
                logger.info("LLM Orchestrator: loaded llama.cpp model from %s", path)
                return
            except Exception as exc:  # pragma: no cover - optional dependency
                logger.warning("LLM Orchestrator: llama.cpp load failed (%s); mock active", exc)
        else:
            logger.info("LLM Orchestrator: no GGUF model found -> mock backend active")

    # ---- helpers ------------------------------------------------------
    @staticmethod
    def _build_rag_prompt(query: str, contexts: List[str]) -> str:
        context_block = "\n\n".join(
            f"[Dokument {i+1}]\n{c}" for i, c in enumerate(contexts[:3])
        )
        return (
            "Nasledujúce dokumenty sú kontextom úlohy.\n\n"
            f"{context_block}\n\n"
            f"Otázka: {query}\n\n"
            "Odpovedaj na základe poskytnutého kontextu."
        )

    def _cache_key(self, prompt: str, **params: Any) -> str:
        payload = prompt + "|" + "|".join(f"{k}={v}" for k, v in sorted(params.items()))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _mock_generate(self, prompt: str, model_hint: str) -> GenerationResult:
        """Deterministic, dependency-free stand-in for a real model."""
        snippet = prompt.strip().replace("\n", " ")[:140]
        text = (
            "[MOCK] Lokálny LLM model zatiaľ nie je načítaný. Tento režim slúži na "
            "vývoj a testovanie bez GPU/veľkých súborov. Po stiahnutí GGUF modelu "
            "(pozri models/download_and_quantize.sh) sa odpoveď generuje cez llama.cpp.\n\n"
            f"Prijatý prompt ({model_hint}): {snippet}"
        )
        return GenerationResult(
            text=text,
            backend="mock",
            model="mock-0",
            model_hint=model_hint,
            tokens_used=len(text.split()),
            finish_reason="stop",
        )

    # ---- public API ---------------------------------------------------
    def generate(self, prompt, **options):
        # llama.cpp contexts and the response cache are shared within a process.
        with self._lock:
            return self._generate(prompt, **options)

    def _generate(
        self,
        prompt: str,
        *,
        model_hint: str = "7b",
        top_k: int = 40,
        max_tokens: int = 256,
        temperature: float = 0.7,
        use_rag: bool = False,
        score_output: bool = False,
    ) -> Dict[str, Any]:
        model_hint = model_hint if model_hint in VALID_HINTS else settings.LLM_DEFAULT_HINT

        if use_rag:
            rag_context = _retrieve(prompt, top_k=3)
            if rag_context:
                prompt = self._build_rag_prompt(prompt, rag_context)

        cache_key = self._cache_key(
            prompt,
            model_hint=model_hint,
            top_k=top_k,
            max_tokens=max_tokens,
            temperature=temperature, score_output=score_output,
        )
        if cache_key in self._cache:
            logger.debug("LLM cache hit")
            cached = self._cache[cache_key]
            return {**cached.to_dict(), "cached": True}

        if self.backend == "llama_cpp" and self.model is not None:
            start = time.time()
            options = dict(max_tokens=max_tokens, top_k=top_k, temperature=temperature)
            metadata = getattr(self.model, "metadata", {})
            if score_output:
                from llama_cpp import LlamaGrammar
                prefix = ""
                if metadata.get("tokenizer.chat_template") and metadata.get("general.architecture") == "qwen3":
                    prefix = r'"<think>\n\n</think>\n\n" '
                options["grammar"] = LlamaGrammar.from_string(
                    'root ::= ' + prefix + '("100" | [1-9] [0-9]? | "0")', verbose=False
                )
            if metadata.get("tokenizer.chat_template"):
                if metadata.get("general.architecture") == "qwen3":
                    prompt += " /no_think"
                out = self.model.create_chat_completion(
                    messages=[{"role": "user", "content": prompt}], **options
                )
                content = out["choices"][0]["message"]["content"] or ""
                if content.lstrip().startswith("<think>") and "</think>" not in content:
                    raise ValueError("Insufficient token budget")
                answer = content.split("</think>")[-1].strip()
            else:
                out = self.model(prompt, **options)
                answer = out["choices"][0]["text"]
            elapsed = time.time() - start
            result = GenerationResult(
                text=answer,
                backend=self.backend,
                model=os.path.basename(self.model_path),
                model_hint=model_hint,
                tokens_used=int(out.get("usage", {}).get("completion_tokens", 0)),
                finish_reason=out["choices"][0].get("finish_reason"),
            )
            logger.info("llama_cpp generated %d tokens in %.2fs", result.tokens_used, elapsed)
        else:
            result = self._mock_generate(prompt, model_hint)

        if len(self._cache) >= 128:
            self._cache.pop(next(iter(self._cache)))
        self._cache[cache_key] = result
        return result.to_dict()


# Module-level singleton (reloaded per worker in production).
orchestrator = LLMOrchestrator()
