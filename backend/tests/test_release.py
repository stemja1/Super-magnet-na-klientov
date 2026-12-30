import asyncio
import csv
import io
import json
from pathlib import Path
import tomllib

from app.api.export import export_leads_csv
from app.db.session import SessionLocal
from app.models.lead import Lead
from desktop_server import VERSION


def test_release_versions(client):
    root = Path(__file__).resolve().parents[2] / "frontend"
    assert VERSION == "1.0.0-rc.1" == client.get("/health").json()["version"]
    assert client.get("/openapi.json").json()["info"]["version"] == VERSION
    for name in ("package.json", "package-lock.json"):
        assert json.loads((root/name).read_bytes())["version"] == VERSION
    desktop = json.loads((root/"src-tauri/tauri.conf.json").read_bytes())
    assert desktop["version"] == VERSION
    assert desktop["mainBinaryName"] == desktop["productName"] == "Super magnet na klientov"
    assert desktop["identifier"] == "sk.supermagnet.desktop"
    assert desktop["bundle"]["windows"]["nsis"]["installMode"] == "currentUser"
    assert tomllib.loads((root/"src-tauri/Cargo.toml").read_text())["package"]["version"] == VERSION


def test_csv_batches():
    async def consume(response):
        return [chunk async for chunk in response.body_iterator]

    with SessionLocal() as db:
        data = [dict(company_name=f'=Firma "{i}", Žilina\nSlovensko') for i in range(1201)]
        db.bulk_insert_mappings(Lead, data)
        db.flush()
        chunks = asyncio.run(consume(export_leads_csv(db)))
        assert len(chunks) >= 3
        assert all(0 < len(c) <= 16384 for c in chunks)
        rows = list(csv.reader(io.StringIO("".join(chunks))))
        assert rows[0][1] == "company_name"
        assert [r[1] for r in rows[-len(data):]] == ["'" + r["company_name"] for r in data]
        db.rollback()


def test_paused_export_does_not_block_commit(tmp_path):
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    engine = create_engine(f"sqlite:///{tmp_path / 'export.db'}", connect_args={"timeout": 0.3})
    Lead.__table__.create(engine)

    async def pause(response):
        first = await anext(response.body_iterator)
        assert first
        with engine.begin() as writer:
            writer.execute(text("UPDATE leads SET sector='IT' WHERE id=1"))
        tail = [part async for part in response.body_iterator]
        assert tail and ",IT," not in "".join(tail)

    try:
        with Session(engine) as db:
            db.bulk_insert_mappings(Lead, [{"company_name": "Test"} for _ in range(1500)])
            db.commit()
            asyncio.run(pause(export_leads_csv(db)))
    finally:
        engine.dispose()


def test_nsis_marker_only(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from check_nsis import matches

    build = b"before__TAURI_BUNDLE_TYPE_VAR_UNKafter"
    packaged = b"before__TAURI_BUNDLE_TYPE_VAR_NSSafter"
    assert matches(build, packaged)
    assert not matches(build, packaged + b"x")
    assert not matches(build, b"X" + packaged[1:])
    assert not matches(build, build)
    assert not matches(build * 2, packaged + build)


def test_upgrade_cleanup_scope():
    root = Path(__file__).resolve().parents[2] / "frontend/src-tauri"
    config = json.loads((root / "tauri.conf.json").read_bytes())
    hook = config["bundle"]["windows"]["nsis"]["installerHooks"]
    lines = [line.strip() for line in (root / hook).read_text().splitlines()]
    assert 'StrCmp $0 "0.10.0" smk_known' in lines
    assert 'StrCmp $SmkLegacyUpgrade 1 0 smk_done' in lines
    assert r'StrCpy $0 "$INSTDIR\server\_internal\cryptography-46.0.7.dist-info"' in lines
    files = ("INSTALLER", "METADATA", "RECORD", "REQUESTED", "WHEEL",
             r"licenses\LICENSE", r"licenses\LICENSE.APACHE", r"licenses\LICENSE.BSD")
    deletes = [line for line in lines if line.lower().startswith(("delete ", "rmdir "))]
    import hashlib
    assert hashlib.sha256("\n".join(deletes[:-10]).encode()).hexdigest() == "acfe48ca1b930dbc5d7b9c193a9317ca9285a9298adc2d77e090c4360479c57b"
    assert deletes[-10:] == [rf'Delete "$0\{name}"' for name in files] + [r'RMDir "$0\licenses"', 'RMDir "$0"']


def test_rc_license_inventory():
    from collections import Counter

    root = Path(__file__).resolve().parents[2]
    inv = json.loads((root / "docs/license-inventory.json").read_bytes())
    assert inv["version"] == VERSION
    rows = inv["packages"]
    assert all(name and version and license_id for _, name, version, license_id, _ in rows)
    npm = json.loads((root / "frontend/package-lock.json").read_bytes())["packages"]
    assert Counter((k.split("node_modules/")[-1], v["version"], v["license"])
                   for k, v in npm.items() if k) == Counter(
        (name, version, license_id) for scope, name, version, license_id, _ in rows
        if scope.startswith("npm"))
    rust = tomllib.loads((root / "frontend/src-tauri/Cargo.lock").read_text())["package"]
    assert Counter((p["name"], p["version"]) for p in rust if "source" in p) == Counter(
        (name, version) for scope, name, version, _, _ in rows if scope.startswith("cargo-"))
    ms = {Path(k).name for k in inv["server_files"] if Path(k).name.lower().startswith(
        ("api-ms-win-", "ucrtbase", "vcruntime", "msvcp", "vcomp"))}
    assert not ms
    assert len([r for r in rows if r[1].lower() == "numpy"]) == 1
    assert not any(word in str(inv).lower() for word in ("libquadmath", "openblas", "windows-runtime"))
    assert "THIRD-PARTY-NOTICES.txt" in inv["server_files"]
    assert all(len(value) == 64 for value in inv["server_files"].values())
    assert not any(path.lower().endswith((".gguf", ".db", ".key", ".pfx", ".env"))
                   for path in inv["server_files"])


def test_runtime_filter():
    import runpy
    import pytest

    validate = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/redistribution.py"))["validate"]
    validate([Path("server/_internal/python312.dll")])
    for name in ("MSvcp140.DLL", "ucrtbase.dll", "libquadmath-0.dll", "libOpenBLAS.dll", "VCOMP140.dll"):
        with pytest.raises(ValueError):
            validate([Path("server/nested") / name])
