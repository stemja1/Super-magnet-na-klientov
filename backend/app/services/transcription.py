"""Transcription service (spec §3): whisper.cpp wrapper with sandbox fallback.

Tries the local `whisper-cli` (whisper.cpp) when configured. Only an unset model enables a
simulated transcript so the pipeline is runnable offline. Call insights are
produced by the LLM Orchestrator using the call-summarization prompt template.
"""
from __future__ import annotations

import os
import subprocess
import tempfile

from app.llm_orchestrator.prompts import CALL_SUMMARIZATION_TEMPLATE
from app.services.llm_orchestrator import orchestrator


class TranscriptionError(RuntimeError):
    pass


class TranscriptionService:
    def transcribe(self, audio_path: str) -> dict:
        cli = os.getenv("WHISPER_CLI", "whisper-cli")
        model = os.getenv("WHISPER_MODEL", "")
        language = os.getenv("WHISPER_LANGUAGE", "auto").strip().lower() or "auto"
        if model:
            if language != "auto" and language != "sk":
                raise TranscriptionError("WHISPER_LANGUAGE musí byť auto alebo sk.")
            if not os.path.isfile(model):
                raise TranscriptionError("Model prepisu nie je dostupný.")
            try:
                with tempfile.TemporaryDirectory() as directory:
                    prefix = os.path.join(directory, "out")
                    subprocess.run(
                        [cli, "-f", audio_path, "-m", model, "-l", language, "-otxt", "-of", prefix],
                        capture_output=True, check=True, timeout=300,
                    )
                    with open(prefix + ".txt", encoding="utf-8") as f:
                        text = f.read().strip()
                    if not text:
                        raise TranscriptionError("Zo zvuku sa nepodarilo rozpoznať reč.")
                    return {"text": text, "mode": "live"}
            except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
                raise TranscriptionError("Lokálny prepis zlyhal. Skontrolujte zvuk a nastavenie Whisperu.") from exc
        return {
            "text": "[SANDBOX] Simulovaný prepis obchodného hovoru: zákazník má záujem o produkt, čaká na cenovú ponuku.",
            "mode": "sandbox",
        }

    def insights(self, transcript: str) -> dict:
        prompt = CALL_SUMMARIZATION_TEMPLATE.format(transcript=transcript)
        if orchestrator.backend == "mock":
            return {
                "summary": "[SANDBOX] Hlavný záujem: cenová ponuka. Ďalší krok: zaslať ponuku do 2 dní. Odhad konverzie: 70%.",
                "mode": "mock",
            }
        res = orchestrator.generate(prompt, model_hint="7b", max_tokens=150, temperature=0)
        return {"summary": res.get("text", ""), "mode": "llm"}
