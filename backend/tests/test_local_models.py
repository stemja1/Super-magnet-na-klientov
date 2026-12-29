"""Opt-in integration tests. Only local models and the public JFK fixture."""
import os
from pathlib import Path

import pytest


@pytest.mark.skipif(not os.getenv("SMK_TEST_MINILM"), reason="Local MiniLM required")
def test_slovenian_search_after_restart(tmp_path, monkeypatch):
    from app.services.embeddings import LocalEmbedder, VectorStore

    monkeypatch.setenv("EMBEDDINGS_DISABLED", "0")
    monkeypatch.setenv("EMBEDDING_MODEL", str(Path(os.environ["SMK_TEST_MINILM"]).resolve(strict=True)))
    encoder = LocalEmbedder()
    assert encoder.dim == 384 and encoder._st
    path = tmp_path / "test.npz"
    store = VectorStore(path)
    texts = ["Objednávka kancelárskeho nábytku", "Zákazník žiada cenovú ponuku"]
    a, b, q = encoder.embed([*texts, "Klient sa pýta na cenu"])
    store.upsert(a, "1", texts[0], {})
    store.upsert(b, "2", texts[1], {})
    restored = VectorStore(path)
    assert restored._index is not None
    results = restored.search(q)
    assert [row["id"] for row in results] == ["2", "1"]
    restored._index = None
    assert [row["score"] for row in restored.search(q)] == pytest.approx(
        [row["score"] for row in results], abs=1e-5
    )


@pytest.mark.skipif(not os.getenv("SMK_TEST_WHISPER"), reason="Local whisper.cpp required")
def test_whisper_jfk(client, auth_headers, monkeypatch):
    monkeypatch.setenv("WHISPER_CLI", os.environ["SMK_TEST_WHISPER"])
    monkeypatch.setenv("WHISPER_MODEL", os.environ["SMK_TEST_MODEL"])
    audio = Path(os.environ["SMK_TEST_AUDIO"]).read_bytes()
    response = client.post("/api/transcription/transcribe", headers=auth_headers,
                           files={"file": ("jfk.wav", audio, "audio/wav")})
    assert response.status_code == 200
    assert response.json()["mode"] == "live"
    assert "country" in response.json()["text"].lower()
