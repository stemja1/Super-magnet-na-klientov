"""Opt-in smoke test for local GGUF inference, isolated from CRM data."""
import os
from pathlib import Path
import tempfile
import time

from fastapi.testclient import TestClient


def verify():
    from app.main import app
    from app.db.session import engine

    try:
        _verify_api(app)
    finally:
        engine.dispose()


def _verify_api(app):
    with TestClient(app) as client:
        user = {"username": "demo", "password": "local-test-password"}
        client.post("/api/auth/register", json=user).raise_for_status()
        token = client.post("/api/auth/login", json=user).json()["access_token"]
        client.headers["Authorization"] = "Bearer " + token

        def post(path, body):
            start = time.monotonic()
            response = client.post("/api/" + path, json=body)
            response.raise_for_status()
            print(path, round(time.monotonic() - start, 2), "s", response.json())
            return response.json()

        if not client.get("/api/llm/status").json()["model_loaded"]:
            raise RuntimeError("No local model loaded")
        query = {"prompt": "Odpovedz jedným slovom. Hlavné mesto Slovenska?",
                 "max_tokens": 55, "temperature": 0}
        assert "Bratislava" in post("llm/prompt", query)["text"]
        assert post("llm/prompt", query)["cached"]
        post("embeddings/upsert", {"doc_id": "ref", "text": "Projekt Lipka má kód ZELENA47."})
        result = post("llm/prompt", dict(query, prompt="Aký kód má projekt Lipka?", use_rag=True))
        assert "ZELENA47" in result["text"]
        lead = post("leads", {"company_name": "Firma Žilina", "sector": "IT",
                              "notes": "Zákazník požiadal o cenovú ponuku."})
        score = post(f"leads/{lead['id']}/score", {})
        assert score["mode"] == "llama_cpp" and 0 <= score["score"] <= 100
        summary = post("transcription/insights", {
            "transcript": "Klient má záujem o web. Zajtra mu pošleme cenovú ponuku."})
        assert summary["mode"] == "llm" and summary["summary"]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        os.environ.update(DATABASE_URL=f"sqlite:///{root / 'demo.db'}",
                          JWT_KEY_FILE=str(root / "demo.key"), ORSR_MOCK="1",
                          EMBEDDINGS_PATH=str(root / "demo.npz"))
        verify()
