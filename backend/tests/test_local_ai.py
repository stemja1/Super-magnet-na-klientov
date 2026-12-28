from app.services.embeddings import VectorStore, embedder
from app.services.llm_orchestrator import LLMOrchestrator


def test_upsert_reload_and_retrieve(tmp_path, monkeypatch):
    from app.services import embeddings
    from app.services.llm_orchestrator import _retrieve
    path = tmp_path / "store.npz"
    store = VectorStore(path)
    for text in ["pôvodný dokument", "Projekt Lipka"]:
        store.upsert(embedder.embed([text])[0], "one", text, {})
    restored = VectorStore(path)
    assert restored.ids == ["one"]
    monkeypatch.setattr(embeddings, "store", restored)
    assert _retrieve("Lipka") == ["Projekt Lipka"]


def test_model_path(tmp_path, monkeypatch):
    from app.config import settings
    generator = LLMOrchestrator()
    monkeypatch.delenv("LLM_DISABLED")
    monkeypatch.setattr(settings, "LLM_MODEL_PATH", str(tmp_path))
    assert not generator._resolve_model_path()
    model = tmp_path / "sample.gguf"
    model.touch()
    assert generator._resolve_model_path() == str(model)


def test_chat_template_and_cache():
    class Model:
        metadata = {"tokenizer.chat_template": "chat", "general.architecture": "qwen3"}

        def create_chat_completion(self, messages, **options):
            assert messages[0]["content"].endswith("/no_think")
            return {"choices": [{"message": {"content": "<think></think> Test"}}]}

    generator = LLMOrchestrator()
    generator.model = Model()
    generator.backend = "llama_cpp"
    assert generator.generate("abc")["text"] == "Test"
    assert generator.generate("abc")["cached"]


def test_invalid_score_does_not_replace_previous_value(client, auth_headers, monkeypatch):
    from app.services.leads import orchestrator
    lead = client.post("/api/leads", headers=auth_headers, json={"company_name": "Test"}).json()
    path = f"/api/leads/{lead['id']}"
    previous = client.post(path + "/score", headers=auth_headers).json()
    assert previous["mode"] == "heuristic"
    monkeypatch.setattr(orchestrator, "backend", "llama_cpp")
    monkeypatch.setattr(orchestrator, "generate", lambda *args, **kwargs: {"text": "rok 2026"})
    assert client.post(path + "/score", headers=auth_headers).status_code == 422
    assert client.get(path, headers=auth_headers).json()["score"] == previous["score"]
