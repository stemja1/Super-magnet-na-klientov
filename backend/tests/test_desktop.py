import json
import subprocess

from desktop_check import inspect_machine


def test_local_profile(tmp_path):
    (tmp_path / "Qwen3-8B-Q4_K_M.gguf").write_bytes(b"GGUF" + b"\x00" * 20)
    (tmp_path / "broken.gguf").write_bytes(b"oops")
    (tmp_path / ".env").write_text("private")

    def read(args):
        if "--summary" in args:
            return "GPU0:\n    deviceName = AMD Radeon RX 7700 XT\n"
        return json.dumps(dict(cpu="Ryzen", cores=6, ram_mib=16000, os="Windows", graphics=[]))

    result = inspect_machine(tmp_path, read)
    assert result["suggested"] == dict(LLM_CONTEXT=4096, LLM_GPU_LAYERS=-1, LLM_THREADS=6)
    assert [item["header"] for item in result["models"]] == [False, True]
    assert "private" not in json.dumps(result) and str(tmp_path) not in json.dumps(result)


def test_partial_detection(tmp_path):
    def read(args):
        if "--summary" in args:
            raise subprocess.TimeoutExpired(args, 1)
        return json.dumps(dict(cpu="Test", cores=2, ram_mib=8000))

    result = inspect_machine(tmp_path / "missing", read)
    assert result["models"] == []
    assert result["suggested"]["LLM_THREADS"] == 2
    assert result["suggested"]["LLM_GPU_LAYERS"] == 0
    assert result["warnings"]


def test_unknown_device(tmp_path):
    def read(args):
        if "--summary" in args:
            return "deviceName = Other GPU"
        return "invalid"

    result = inspect_machine(tmp_path, read)
    assert result["vulkan"] == ["Other GPU"]
    assert result["suggested"]["LLM_GPU_LAYERS"] == 0
    assert result["warnings"]
