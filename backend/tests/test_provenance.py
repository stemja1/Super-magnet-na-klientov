import hashlib
import json
from pathlib import Path
import runpy
import tomllib

import pytest

ROOT = Path(__file__).resolve().parents[2]
audit = runpy.run_path(str(ROOT / "scripts/provenance.py"))
sources = json.loads(audit["LOCK"].read_bytes())


def test_changed_binary_and_archive_rejected(tmp_path):
    path = tmp_path / "sample.dll"
    path.write_bytes(b"original")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    audit["checked"](path, digest)
    audit["compare"](path, b"original")
    path.write_bytes(b"modified")
    with pytest.raises(ValueError, match="Archive mismatch"):
        audit["checked"](path, digest)
    with pytest.raises(ValueError, match="Binary mismatch"):
        audit["compare"](path, b"original")
    for files in (set(), {"a", "unknown.dll"}):
        with pytest.raises(ValueError, match="Unexpected or missing"):
            audit["coverage"](files, {"a"})


def test_locked_native_inventory():
    inventory = json.loads((ROOT / "docs/license-inventory.json").read_bytes())
    files = {f.removeprefix("_internal/") for f in inventory["server_files"]
             if f.endswith((".dll", ".pyd", ".lib")) and not f.startswith("_internal/numpy/")}
    numpy = {f.removeprefix("_internal/") for f in inventory["server_files"]
             if f.startswith("_internal/numpy/") and f.endswith(".pyd")}
    audit["coverage"](numpy, set(audit["NUMPY_EXTENSIONS"]))
    with pytest.raises(ValueError, match="Unexpected or missing"):
        audit["coverage"](set(audit["NUMPY_EXTENSIONS"][1:]), numpy)
    files -= {"vulkan-1.dll", "llama_cpp/lib/vulkan-1.dll"}
    members = [member for row in sources.values() for member in row.get("members", [])]
    assert len(set(members)) == len(members)
    llama = runpy.run_path(str(ROOT / "scripts/build_llama.py"))
    audit["coverage"](files, set(members) | llama["MEMBERS"])
    assert not any(name.startswith("llama_cpp_python") for name in sources)
    assert "llama_cpp/lib/ggml-vulkan.dll" in llama["MEMBERS"]
    assert "llama_cpp/lib/ggml-cpu.dll" in llama["MEMBERS"]


def test_source_correspondence():
    crates = tomllib.loads((ROOT / "frontend/src-tauri/Cargo.lock").read_text())["package"]
    expected = {f"{c['name']}-{c['version']}.crate": c.get("checksum") for c in crates}
    for name, row in sources.items():
        assert row["url"].startswith(("https://github.com/", "https://files.pythonhosted.org/",
                                      "https://www.python.org/", "https://static.crates.io/"))
        assert len(bytes.fromhex(row["sha256"])) == 32
        if name.endswith(".crate"):
            assert row["sha256"] == expected[name]
    assert sum(k.endswith((".crate", ".tar.gz")) for k in sources) == 6


def test_nsis_rejects_changed_cache(tmp_path):
    name = "nsis-3.13.zip"
    (tmp_path / name).write_bytes(b"unexpected NSIS archive")
    with pytest.raises(ValueError, match="Archive mismatch"):
        audit["archive"](tmp_path, name, sources[name])


def test_llama_rejects_replaced_vulkan(tmp_path):
    import zipfile
    llama = runpy.run_path(str(ROOT / "scripts/build_llama.py"))
    wheel = tmp_path / "sample.whl"
    (tmp_path / "llama_cpp/lib").mkdir(parents=True)
    with zipfile.ZipFile(wheel, "w") as z:
        for member in llama["MEMBERS"]:
            z.writestr(member, b"expected")
            (tmp_path / member).write_bytes(b"expected")
    llama["compare_members"](wheel, tmp_path)
    (tmp_path / "llama_cpp/lib/ggml-vulkan.dll").write_bytes(b"replacement")
    with pytest.raises(ValueError, match="ggml-vulkan"):
        llama["compare_members"](wheel, tmp_path)


def test_sdk_version_and_hash_gate(tmp_path, monkeypatch):
    llama = runpy.run_path(str(ROOT / "scripts/build_llama.py"))
    sdk = tmp_path / llama["SDK_VERSION"]
    monkeypatch.setenv("VULKAN_SDK", str(tmp_path / "old"))
    with pytest.raises(ValueError, match="Expected Vulkan SDK"):
        llama["sdk_root"]()
    monkeypatch.setenv("VULKAN_SDK", str(sdk))
    with pytest.raises(FileNotFoundError):
        llama["sdk_root"]()
    for name in [*llama["SDK_FILES"], "Include/vulkan/vulkan.h"]:
        file = sdk / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("#define VK_HEADER_VERSION 370")
    with pytest.raises(ValueError, match="Vulkan SDK mismatch"):
        llama["sdk_root"]()
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert llama["SDK_SHA"] in workflow and llama["SDK_VERSION"] in workflow


def test_reuse_rejects_foreign_build(monkeypatch, tmp_path):
    llama = runpy.run_path(str(ROOT / "scripts/build_llama.py"))
    wheel = tmp_path / "llama_cpp_python-0.3.38-py3-none-win_amd64.whl"
    wheel.write_bytes(b"fixture")
    record = llama["metadata"](wheel)
    record["sdk"] = "other"
    (tmp_path / "build.json").write_text(json.dumps(record))
    monkeypatch.setitem(llama["verify"].__globals__, "sdk_root", lambda: tmp_path)
    monkeypatch.setitem(llama["verify"].__globals__, "root", lambda: tmp_path)
    with pytest.raises(ValueError, match="Unexpected llama build record"):
        llama["verify"](tmp_path)


def test_source_archive_rejection(monkeypatch, tmp_path):
    llama = runpy.run_path(str(ROOT / "scripts/build_llama.py"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".cache").mkdir()
    (tmp_path / ".cache/llama.tar.gz").write_bytes(b"wrong source")
    with pytest.raises(ValueError, match="Invalid archive"):
        llama["source"]()


def test_duplicate_llama_dll_cleanup(tmp_path):
    llama = runpy.run_path(str(ROOT / "scripts/build_llama.py"))
    original = tmp_path / "llama_cpp/lib/ggml-vulkan.dll"
    original.parent.mkdir(parents=True)
    original.write_bytes(b"expected")
    copy = tmp_path / original.name
    copy.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="Conflicting"):
        llama["deduplicate"](tmp_path)
    assert copy.is_file()
    copy.write_bytes(original.read_bytes())
    llama["deduplicate"](tmp_path)
    assert not copy.exists() and original.read_bytes() == b"expected"
