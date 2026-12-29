"""Exercise the packaged Windows server on disposable data only."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
from contextlib import contextmanager

import httpx


@contextmanager
def running(exe, folder):
    env = dict(os.environ, LOCALAPPDATA=folder, PYTHONUTF8="1")
    with subprocess.Popen([exe], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, cwd=folder) as child:
        try:
            line = child.stdout.readline()
            if not line.startswith(b"READY "):
                raise RuntimeError(child.stderr.read().decode(errors="replace")[-1400:])
            url = line.decode().strip().split()[1]
            assert httpx.get(url.rsplit("/", 1)[0]+"/health", trust_env=False).status_code == 404
            with httpx.Client(base_url=url+"/", timeout=45, trust_env=False) as api:
                yield api
        finally:
            child.stdin.close()
            try:
                child.wait(10)
            except subprocess.TimeoutExpired:
                child.kill()
                raise


def login(api, user):
    token = api.post("api/auth/login", json=user).raise_for_status().json()["access_token"]
    api.headers["Authorization"] = "Bearer " + token


def test(exe):
    user = {"username":"demo", "password":secrets.token_urlsafe(20)}
    with tempfile.TemporaryDirectory() as folder:
        with running(exe, folder) as api:
            assert api.get("api/desktop").status_code in (401, 403)
            api.post("api/auth/register", json=user).raise_for_status()
            login(api, user)
            api.post("api/leads", json={"company_name":"Pred"}).raise_for_status()
            api.post("api/desktop/backup").raise_for_status()
            api.post("api/leads", json={"company_name":"Po"}).raise_for_status()
            name = api.get("api/desktop").raise_for_status().json()["backups"][0]
            assert api.post("api/desktop/profile", json={"model":"../test.gguf"}).status_code == 422
            api.post("api/desktop/profile", json={"threads": 2}).raise_for_status()
            api.post("api/desktop/restore", params={"name":name}).raise_for_status()
            api.post("api/desktop/cancel").raise_for_status()
            api.post("api/desktop/restore", params={"name":name}).raise_for_status()
        with running(exe, folder) as api:
            login(api, user)
            assert [r["company_name"] for r in api.get("api/leads").json()] == ["Pred"]
            status = api.get("api/desktop").raise_for_status().json()
            assert len(status["backups"]) == 2 and not status["pending"]
            assert status["profile"]["threads"] == 2
    print("PASS packaged server, access, profile, restart, backup and recovery")


if __name__ == "__main__":
    test(Path(sys.argv[1]).resolve())
