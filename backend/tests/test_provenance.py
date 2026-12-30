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
    audit["coverage"](files, set(members))
    wheel = runpy.run_path(str(ROOT / "backend/setup_vulkan.py"))["WHEEL"]
    row = sources[wheel.split("#")[0].split("/")[-1]]
    assert row["url"] + "#sha256=" + row["sha256"] == wheel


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
