"""Check an actual pair of Windows sidecars with a disposable profile."""
from pathlib import Path
import secrets
import sys
import tempfile

from test_sidecar import login, running


def upgrade(previous, current):
    account = {"username": "upgrade", "password": secrets.token_urlsafe(24)}
    with tempfile.TemporaryDirectory() as folder:
        with running(previous, folder) as api:
            api.post("api/auth/register", json=account).raise_for_status()
            login(api, account)
            assert api.get("api/desktop").raise_for_status().json()["version"] == "0.10.0"
            contact = api.post("api/leads", json={"company_name":"Žilina, test"}).raise_for_status().json()
            api.put("api/leads/pipeline/" + str(contact["id"]),
                    json={"stage":"offer", "revision":0}).raise_for_status()
            api.post("api/desktop/profile", json={"threads":3}).raise_for_status()
            api.post("api/desktop/backup").raise_for_status()
            old, = api.get("api/desktop").raise_for_status().json()["backups"]
            old_token = api.headers["Authorization"]
        with running(current, folder) as api:
            assert api.get("health").json()["version"] == "1.0.0-rc.1"
            assert api.get("api/leads", headers={"Authorization":old_token}).status_code == 401
            login(api, account)
            state = api.get("api/desktop").raise_for_status().json()
            assert state["version"] == "1.0.0-rc.1" and state["profile"]["threads"] == 3
            assert len(state["backups"]) == 2 and old in state["backups"]
            assert api.get("api/leads/pipeline").json()[0]["stage"] == "offer"
            api.post("api/leads", json={"company_name":"Po aktualizácii"}).raise_for_status()
            api.post("api/desktop/restore", params={"name":old}).raise_for_status()
        for _ in range(2):
            with running(current, folder) as api:
                login(api, account)
                rows = api.get("api/leads/pipeline").raise_for_status().json()
                assert len(rows) == 1 and rows[0]["company_name"] == "Žilina, test"
                assert rows[0]["stage"] == "offer" and rows[0]["revision"] == 1
                assert len(api.get("api/desktop").json()["backups"]) == 3
    print("PASS 0.10.0 to 1.0.0-rc.1, session rotation, account, profile, Kanban, backup and restart")


if __name__ == "__main__":
    upgrade(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
