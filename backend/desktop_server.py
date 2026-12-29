"""Private Windows sidecar. All persistent state lives outside the installation."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import sys
import threading
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.private import write_private
from desktop_check import inspect_machine

VERSION = "0.10.0"
RELEASES = "https://api.github.com/repos/stemja1/Super-magnet-na-klientov/releases/latest"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate(path, *, migration=False):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Chybná databáza")
        if migration:
            return
        db.execute("SELECT id, company_name FROM leads LIMIT 1")
        if not db.execute("SELECT id FROM users WHERE role='admin' LIMIT 1").fetchone():
            raise ValueError("Chýba správca")


def snapshot(home, *, migration=False):
    folder = home / "backups"
    folder.mkdir(exist_ok=True)
    name = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f") + ".db"
    target = folder / name
    temp = target.with_suffix(".partial")
    with closing(sqlite3.connect((home / "app.db").as_uri()+"?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(temp)) as dst:
            src.backup(dst)
    validate(temp, migration=migration)
    temp.replace(target)
    return name


def files(folder, pattern):
    return {f.name: f for f in folder.glob(pattern) if f.is_file() and not f.is_symlink()}


def queue_restore(home, name):
    source = files(home / "backups", "*.db").get(name)
    if not source:
        raise ValueError("Neznáma záloha")
    validate(source)
    write_private(home / "restore.json", json.dumps([name, digest(source)]).encode())


def restore(home):
    pending = home / "restore.json"
    if not pending.exists():
        return
    # Claim once before any database write. A crash must never repeat an old request.
    claimed = home / "restore.claimed"
    pending.replace(claimed)
    name, expected = json.loads(claimed.read_bytes())
    source = files(home / "backups", "*.db")[name]
    if digest(source) != expected:
        raise ValueError("Záloha sa zmenila")
    validate(source)
    snapshot(home)
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(home / "app.db")) as dst:
            src.backup(dst)
    claimed.unlink()


class Profile(BaseModel):
    model: str = ""
    vulkan: bool = False
    threads: int = 4


def model_path(home, profile):
    if not 1 <= profile.threads <= 256:
        raise ValueError("Počet vlákien")
    if not profile.model:
        return ""
    path = files(home / "models", "*.gguf").get(profile.model)
    if not path:
        raise ValueError("Neznámy model")
    with path.open("rb") as stream:
        if stream.read(4) != b"GGUF":
            raise ValueError("Neplatná hlavička")
    return str(path)


def release(fetch):
    response = fetch(RELEASES, timeout=8)
    if response.status_code == 404:
        return {"message": "Vydanie sa nenašlo alebo nie je verejne dostupné."}
    response.raise_for_status()
    version = response.json()["tag_name"].removeprefix("v")
    parts = version.split(".")
    if len(parts) != 3 or not all(p.isascii() and p.isdigit() for p in parts):
        raise ValueError("Neznámy formát verzie")
    newer = tuple(map(int, parts)) > tuple(map(int, VERSION.split(".")))
    return {"message": "Dostupná verzia " + version if newer else "Novšia verzia sa nenašla."}


def routes(home, profile, warning):
    from app.api.auth import require_admin
    import httpx

    router = APIRouter(prefix="/api/desktop", dependencies=[Depends(require_admin)])

    @router.get("")
    def status():
        return dict(version=VERSION, profile=profile, configured=(home/"profile.json").exists(),
                    check=inspect_machine(home / "models"), warning=warning,
                    backups=sorted(files(home/"backups", "*.db"), reverse=True),
                    pending=(home/"restore.json").exists())

    @router.post("/profile")
    def save(data: Profile):
        try:
            model_path(home, data)
        except (OSError, ValueError):
            raise HTTPException(422, "Skontrolujte model a počet vlákien.")
        write_private(home / "profile.json", data.model_dump_json().encode())
        (home / "model.loading").unlink(missing_ok=True)
        return {"message": "Nastavenie sa použije po reštarte aplikácie."}

    @router.post("/backup")
    def backup():
        return {"message": "Uložená záloha · " + snapshot(home)}

    @router.post("/restore")
    def prepare(name: str):
        try:
            queue_restore(home, name)
        except (ValueError, sqlite3.Error, OSError):
            raise HTTPException(422, "Záloha neprešla kontrolou.")
        return {"message": "Pri ďalšom spustení sa vytvorí bezpečnostná kópia a obnoví databáza."}

    @router.post("/cancel")
    def cancel():
        (home / "restore.json").unlink(missing_ok=True)
        return {"message": "Obnova zrušená."}

    @router.post("/updates")
    def updates():
        try:
            return release(httpx.get)
        except (httpx.HTTPError, KeyError, ValueError):
            raise HTTPException(503, "Verziu sa nepodarilo overiť.")

    return router


def serve(home):
    import msvcrt
    import uvicorn

    home.mkdir(parents=True, exist_ok=True)
    os.chdir(home)
    lock = (home / "instance.lock").open("a+b")
    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    (home / "models").mkdir(exist_ok=True)
    warning = "Predchádzajúca obnova bola prerušená. Skontrolujte údaje pred ďalšou obnovou." if (home/"restore.claimed").exists() else ""
    try:
        restore(home)
    except (OSError, ValueError, KeyError, sqlite3.Error):
        warning = "Obnovu sa nepodarilo potvrdiť. Skontrolujte údaje a zálohu."
    version = home / "schema.version"
    if (home/"app.db").exists() and (not version.exists() or version.read_text() != VERSION):
        snapshot(home, migration=True)
    settings = home / "profile.json"
    try:
        profile = Profile.model_validate_json(settings.read_bytes()) if settings.exists() else Profile()
        path = model_path(home, profile)
    except (OSError, ValueError):
        profile, path = Profile(), ""
        warning += " Model chýba alebo má neplatný formát."
    guard = home / "model.loading"
    if guard.exists():
        path = ""
        warning += " Predošlé načítanie modelu bolo prerušené. Uložte bezpečnú konfiguráciu."
    if path:
        write_private(guard, b"loading")
    os.environ.update(DATABASE_URL="sqlite:///./app.db", JWT_SECRET=secrets.token_urlsafe(48),
                      ENCRYPTION_KEY_FILE=".enc_key", LLM_MODEL_PATH=path,
                      LLM_DISABLED="0" if path else "1", LLM_THREADS=str(profile.threads),
                      LLM_GPU_LAYERS="-1" if profile.vulkan else "0", LLM_CONTEXT="4096",
                      CORS_ORIGINS="https://tauri.localhost,http://tauri.localhost,tauri://localhost")
    from app.main import app
    from app.db.session import init_db
    init_db()
    if path:
        guard.unlink()
    write_private(version, VERSION.encode())
    app.include_router(routes(home, profile, warning))
    prefix = "/" + secrets.token_hex(32)

    @app.middleware("http")
    async def private(request, call_next):
        if not request.scope["path"].startswith(prefix + "/"):
            from fastapi.responses import Response
            return Response(status_code=404)
        request.scope["path"] = request.scope["path"][len(prefix):]
        return await call_next(request)

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, lifespan="off",
                                                loop="asyncio", http="h11", ws="none"))

        def supervise():
            while not server.started:
                time.sleep(.05)
            print("READY http://127.0.0.1:" + str(sock.getsockname()[1]) + prefix, flush=True)
            sys.stdin.readline()
            server.should_exit = True

        threading.Thread(target=supervise, daemon=True).start()
        server.run(sockets=[sock])


if __name__ == "__main__":
    serve(Path(os.environ["LOCALAPPDATA"]) / "SuperMagnet")
