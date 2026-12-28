from datetime import datetime, timedelta, timezone

import pytest

from app.db.session import SessionLocal
from app.services.email.inbox import Reply, recommendation
from app.tasks import scheduler as jobs
import worker

URL = "/api/schedules"
START = datetime(2026, 1, 1, tzinfo=timezone.utc)
NOW = START.replace(tzinfo=None)
MAIL = {"type": "send_email", "subject": "Hello", "body": "Hello {company_name}"}


def setup(client, auth, steps, email="job@example.org"):
    client.headers.update(auth)
    lead = client.post("/api/leads", json={"company_name": "Acme", "email": email, "sector": "IT"}).json()
    wf = client.post("/api/workflows", json={"name": "Test", "definition": {"steps": steps}}).json()
    return dict(lead_id=lead["id"], workflow_id=wf["id"], due=START.isoformat())


def advance(key, now=NOW, allow_mail=False):
    with SessionLocal() as db:
        row = db.get(jobs.Scheduled, key)
        return jobs.advance(db, key, row.revision, now, allow_mail)


def test_persistent_wait_and_condition(client, auth_headers):
    payload = setup(client, auth_headers, [
        {"type": "condition", "field": "sector", "op": "==", "value": "IT",
         "then": [{"type": "wait", "hours": 3}], "else": []},
        {"type": "log", "message": "done"}])
    key = client.post(URL, json=payload).json()["key"]
    assert client.post(URL, json=payload).json()["key"] == key
    assert advance(key)
    assert advance(key)
    assert not advance(key, NOW + timedelta(hours=2))
    assert advance(key, NOW + timedelta(hours=3))
    assert not advance(key, NOW + timedelta(hours=4))
    row = next(r for r in client.get(URL).json() if r["key"] == key)
    assert row["state"] == "done" and row["history"][0]["branch"] == "then"
    assert row["history"][-1]["message"] == "done"


def test_invalid_or_cancelled(client, auth_headers):
    assert client.get(URL).status_code in (401, 403)
    payload = setup(client, auth_headers, [{"type": "wait", "hours": -1}])
    assert client.post(URL, json=payload).status_code == 422
    payload = setup(client, auth_headers, [{"type": "score"}])
    assert client.post(URL, json=dict(payload, due=NOW.isoformat())).status_code == 422
    key = client.post(URL, json=payload).json()["key"]
    assert client.post(f"{URL}/{key}/cancel").status_code == 200
    assert client.post(f"{URL}/{key}/cancel").status_code == 409
    assert not advance(key)


def test_ambiguous_never_retried(client, auth_headers, monkeypatch):
    payload = setup(client, auth_headers, [MAIL])
    key = client.post(URL, json=payload).json()["key"]
    assert not advance(key)
    calls = []

    class Timeout:
        def send_email(self, *args, **kwargs):
            calls.append(args)
            with SessionLocal() as db:
                assert db.get(jobs.Scheduled, key).state == "sending"
                assert not jobs.advance(db, key, 0, NOW, True)
            raise TimeoutError

    monkeypatch.setattr(jobs, "outgoing", Timeout)
    assert advance(key, allow_mail=True)
    assert not advance(key, allow_mail=True)
    assert len(calls) == 1
    with SessionLocal() as db:
        assert db.get(jobs.Scheduled, key).state == "uncertain"


@pytest.mark.parametrize("event", ["refusal", "reply", "changed", "normal"])
def test_worker_guard(client, auth_headers, event):
    email = f"worker-{event}@example.org"
    payload = setup(client, auth_headers, [MAIL], email)
    key = client.post(URL, json=payload).json()["key"]
    if event == "refusal":
        client.post("/api/email/preferences", json={"email": email, "action": "refusal"}).raise_for_status()
    if event == "reply":
        with SessionLocal() as db:
            db.add(Reply(key="worker", source="gmail", sender=email, subject="Re", body="test"))
            db.commit()
    if event == "changed":
        client.put("/api/leads/" + str(payload["lead_id"]), json={"email": "new@example.org"}).raise_for_status()
    assert advance(key, allow_mail=True)
    states = {"refusal": "blocked", "reply": "replied", "changed": "recipient_changed", "normal": "done"}
    with SessionLocal() as db:
        row = db.get(jobs.Scheduled, key)
        assert row.state == states[event]
        if event == "normal":
            assert row.history[0]["mode"] == "sandbox"


def test_worker_tick(client, auth_headers):
    key = client.post(URL, json=setup(client, auth_headers, [{"type": "score"}, {"type": "enrich"}])).json()["key"]
    for _ in range(2):
        result = worker.cycle()
        assert "campaigns" not in result
    with SessionLocal() as db:
        job = db.get(jobs.Scheduled, key)
        assert job.state == "done" and "score" in job.history[0]
    assert "odmietnutie" in recommendation("Nekontaktujte ma")
    assert "ponuku" in recommendation("Pošlite ponuku")
    assert "termín" in recommendation("Stretnutie")
    assert "Prečítajte" in recommendation("Ďakujem")


def test_sync_all_pages_before_delivery(monkeypatch):
    order = []

    def sync(db, mailbox, cursor):
        order.append(cursor)
        return {"next_cursor": "older" if cursor is None else None}

    monkeypatch.setattr(worker, "sync", sync)
    monkeypatch.setattr(worker, "tick", lambda *a: order.append("workflow"))
    monkeypatch.setattr(worker, "run_due", lambda *a: order.append("sequence"))
    worker.cycle(True, "imap")
    assert order == [None, "older", "workflow", "sequence"]
    order.clear()
    monkeypatch.setattr(worker, "sync", lambda *a: {"next_cursor": "cycle"})
    with pytest.raises(RuntimeError):
        worker.cycle(True, "gmail")
    assert order == []


def test_default_condition_matches_manual_engine(client, auth_headers):
    payload = setup(client, auth_headers, [{"type": "condition", "field": "score", "value": 70,
                                           "then": [{"type": "log", "message": "yes"}]}])
    with SessionLocal() as db:
        db.get(jobs.Lead, payload["lead_id"]).score = 80
        db.commit()
    key = client.post(URL, json=payload).json()["key"]
    assert advance(key)
    with SessionLocal() as db:
        assert db.get(jobs.Scheduled, key).history[0]["branch"] == "then"


def test_process_restart(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys
    import sqlite3

    path = tmp_path / "restart.db"
    env = dict(os.environ, DATABASE_URL=f"sqlite:///{path}", LLM_DISABLED="1", EMBEDDINGS_DISABLED="1")
    root = Path(__file__).resolve().parents[1]
    command = [sys.executable, "worker.py", "--once"]
    subprocess.run(command, cwd=root, env=env, check=True, timeout=60)
    with sqlite3.connect(path) as con:
        con.execute("INSERT INTO leads (id,company_name) VALUES(1,'Demo')")
        con.execute("""INSERT INTO scheduled_workflows
            (key,workflow_id,lead_id,created,due,state,remaining,history,revision)
            VALUES('restart',1,1,CURRENT_TIMESTAMP,'2020-01-01','queued',?,'[]',0)""",
                    ('[{"type":"wait","hours":0},{"type":"log","message":"done"}]',))
    con.close()
    for expected in [("queued", 1), ("done", 2), ("done", 2)]:
        subprocess.run(command, cwd=root, env=env, check=True, timeout=60)
        with sqlite3.connect(path) as con:
            assert con.execute("SELECT state,revision FROM scheduled_workflows").fetchone() == expected
        con.close()


def test_second_page_stops_due_mail(client, auth_headers, monkeypatch):
    from app.services.email import inbox
    email = "page2@example.org"
    payload = setup(client, auth_headers, [MAIL], email)
    key = client.post(URL, json=payload).json()["key"]
    raw = b"From: page2@example.org\r\nIn-Reply-To: <x>\r\nSubject: Re\r\n\r\nDakujem"
    monkeypatch.setattr(inbox, "imap_batch", lambda c: ([raw], None) if c else ([b""] * 25, "2"))
    monkeypatch.setattr(worker, "run_due", lambda db: {})
    monkeypatch.setattr(jobs, "outgoing", lambda: pytest.fail("mail must be suppressed"))
    worker.cycle(True, "imap")
    with SessionLocal() as db:
        assert db.get(jobs.Scheduled, key).state == "replied"
