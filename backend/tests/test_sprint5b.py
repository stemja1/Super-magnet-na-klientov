import pytest
import benchmark_ai
from app.services.calibration import calibrate


@pytest.mark.parametrize("notes,raw,expected", [
    ("Nemáme záujem.", 99, 20),
    ("Nekontaktujte nás. Požiadali sme o cenovú ponuku.", 97, 20),
    ("Pošlite cenovú ponuku", 30, 70),
    ("Klient požiadal o cenovú ponuku.", 100, 90),
    ("Nežiadame cenovú ponuku.", 23, 23),
    ("Zatiaľ nerozhodnutý", 62, 62),
    (None, 80, 50),
])
def test_sales_bounds(notes, raw, expected):
    result = calibrate(raw, notes)
    assert result["score"] == expected
    assert result["raw_score"] == raw


def test_vulkan_requires_actual_layers_and_buffers():
    log = ("load: using device Vulkan0 (AMD Radeon RX 7700 XT)\n"
           "load_tensors: Vulkan0 model buffer size = 4520.75 MiB\n")
    assert not benchmark_ai.acceleration(log)["vulkan_verified"]
    assert not benchmark_ai.acceleration(log + "offloaded 0/37 layers to GPU")["vulkan_verified"]
    result = benchmark_ai.acceleration(log + "offloaded 37/37 layers to GPU")
    assert result["vulkan_verified"] and result["gpu_layers"] == 37
    assert result["vulkan_model_mib"] == 4520.75


def test_prefer_8b(tmp_path, monkeypatch):
    from app.config import settings
    from app.services.llm_orchestrator import LLMOrchestrator
    generator = LLMOrchestrator()
    small = tmp_path / "Qwen3-0.6B-Q8_0.gguf"
    large = tmp_path / "Qwen3-8B-Q4_K_M.gguf"
    small.touch()
    large.touch()
    monkeypatch.delenv("LLM_DISABLED")
    monkeypatch.setattr(settings, "LLM_MODEL_PATH", str(tmp_path))
    assert generator._resolve_model_path() == str(large)
    monkeypatch.setattr(settings, "LLM_MODEL_PATH", str(small))
    assert generator._resolve_model_path() == str(small)


def test_vulkan_preflight(monkeypatch):
    import setup_vulkan
    monkeypatch.setattr(setup_vulkan.shutil, "which", lambda exe: exe)
    monkeypatch.setattr(setup_vulkan.subprocess, "check_output",
                        lambda *a, **k: "deviceName = AMD Radeon RX 7700 XT")
    setup_vulkan.prerequisites()
    monkeypatch.setattr(setup_vulkan.subprocess, "check_output",
                        lambda *a, **k: "deviceName = software")
    with pytest.raises(SystemExit, match="RX 7700 XT"):
        setup_vulkan.prerequisites()


def test_download_resume_and_verify(tmp_path, monkeypatch):
    import hashlib
    import io
    import importlib.util
    from pathlib import Path
    script = Path(__file__).resolve().parents[2] / "models" / "download_qwen8.py"
    spec = importlib.util.spec_from_file_location("download_qwen8", script)
    downloader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(downloader)
    downloader.SIZE = 8
    downloader.DIGEST = hashlib.sha256(b"abcdefgh").hexdigest()
    partial = (tmp_path / downloader.NAME).with_suffix(".part")
    partial.write_bytes(b"abc")

    def get(request, timeout):
        assert request.get_header("Range") == "bytes=3-7"
        response = io.BytesIO(b"defgh")
        response.headers = {"Content-Range": "bytes 3-7/8"}
        return response

    monkeypatch.setattr(downloader, "urlopen", get)
    target = downloader.download(tmp_path)
    assert target.read_bytes() == b"abcdefgh"
    assert not partial.exists()
    target.write_bytes(b"broken")
    with pytest.raises(ValueError):
        downloader.download(tmp_path)


def test_windows_wheel_needs_runtime_only(monkeypatch):
    import setup_vulkan as setup
    monkeypatch.setattr(setup.sys, "platform", "win32")
    monkeypatch.setattr(setup.shutil, "which", lambda x: x == "vulkaninfo")
    monkeypatch.setattr(setup.subprocess, "check_output", lambda *a, **k: "deviceName = RX 7700 XT")
    setup.prerequisites(True)
    with pytest.raises(SystemExit, match="glslc"):
        setup.prerequisites(False)
    monkeypatch.setattr(setup.subprocess, "check_output", lambda *a, **k: "deviceName = Other")
    with pytest.raises(SystemExit, match="7700"):
        setup.prerequisites(True)


def test_exact_offload():
    log = ("using device Vulkan0 (AMD Radeon RX 7700 XT)\n"
           "Vulkan0 model buffer size = 100 MiB\noffloaded 1/37 layers to GPU")
    assert not benchmark_ai.acceleration(log, -1)["vulkan_verified"]
    assert not benchmark_ai.acceleration(log, 18)["vulkan_verified"]
    assert benchmark_ai.acceleration(log, 1)["vulkan_verified"]
    assert not benchmark_ai.acceleration(log.replace("Vulkan0 model", "Vulkan1 model"), 1)["vulkan_verified"]
    assert benchmark_ai.acceleration(log.replace("1/37", "37/37"), -1)["vulkan_verified"]


def test_model_check_disposes_failed_database(monkeypatch):
    import verify_model
    from app.db.session import engine
    disposed = []

    def fail(app):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(verify_model, "_verify_api", fail)
    monkeypatch.setattr(engine, "dispose", lambda: disposed.append(True))
    with pytest.raises(RuntimeError, match="model unavailable"):
        verify_model.verify()
    assert disposed == [True]
