import pytest
from app.db.session import SessionLocal
from app.models.sequence import SequenceEnrollment

PREF = "/api/email/preferences"
SEND = "/api/email/send"


def message(email):
    return {"to": email, "subject": "Test", "body": "Simulácia"}


@pytest.mark.parametrize("event", ["unsubscribe", "refusal"])
def test_stop_all_paths(client, auth_headers, event):
    address = event + "@example.org"
    client.headers.update(auth_headers)
    lead = client.post("/api/leads", json={"company_name": "A", "email": address}).json()
    seq = client.post("/api/sequences", json={"name": "A", "steps": [
        {"delay_hours": 0, "subject": "Test", "body": "Hi"}]}).json()
    path = "/api/sequences/" + str(seq["id"])
    enrollment = {"lead_ids": [lead["id"]]}
    assert client.post(path + "/enroll", json=enrollment).json()["enrolled"] == 1
    assert client.post(PREF, json={"email": " " + address.upper() + " ", "action": event}).status_code == 200
    assert client.post(PREF, json={"email": address, "action": "basis", "evidence": "test"}).status_code == 409
    assert client.post(SEND, json=message(address)).status_code == 403
    assert client.post(path + "/enroll", json=enrollment).json()["enrolled"] == 0
    with SessionLocal() as db:
        item = db.query(SequenceEnrollment).filter_by(sequence_id=seq["id"]).one()
        assert item.status == "stopped"
        item.status = "active"
        db.commit()
    assert client.post(path + "/run").json()["sent"] == 0
    wf = client.post("/api/workflows", json={"name": "Test", "definition": {"steps": [
        {"type": "send_email", "body": "test", "subject": "test"}]}}).json()
    result = client.post("/api/workflows/execute", json={
        "workflow_id": wf["id"], "lead_id": lead["id"]}).json()
    assert result["steps"][0]["skipped"] == "blocked"


def test_live_requires_evidence_and_respects_later_refusal(client, auth_headers, monkeypatch):
    address = "basis@example.org"
    assert client.post(PREF, json={"email": address, "action": "unsubscribe"}).status_code in (401, 403)
    client.headers.update(auth_headers)
    calls = []

    class Fake:
        def mode(self):
            return "live"

        def api_call(self, *args):
            calls.append(args)
            return {"id": "simulated"}

    monkeypatch.setattr("app.services.email.gmail.get_client", lambda: Fake())
    assert client.post(SEND, json=message(address)).status_code == 403
    basis = {"email": address, "action": "basis", "evidence": "  "}
    assert client.post(PREF, json=basis).status_code == 422
    basis["evidence"] = "Syntetický súhlas, záznam 42"
    assert client.post(PREF, json=basis).status_code == 200
    assert client.post(SEND, json=message(address)).json()["message_id"] == "simulated"
    assert client.post(PREF, json={"email": address, "action": "refusal"}).status_code == 200
    assert client.post(SEND, json=message(address)).status_code == 403
    assert len(calls) == 1
    history = client.post(PREF + "/lookup", json={"email": address}).json()
    assert history["blocked"] and len(history["events"]) == 2


@pytest.mark.parametrize("address", ["not-an-email", "a@b.sk,b@c.sk", "a@b.sk\nCc:b@c.sk", "A <a@b.sk>"])
def test_bad_destination(client, auth_headers, address):
    assert client.post(SEND, json=message(address), headers=auth_headers).status_code == 422


def test_regular_user_can_stop_but_not_approve(client, auth_headers):
    user = {"username": "sales7", "password": "test-password"}
    client.post("/api/auth/register", headers=auth_headers, json=user).raise_for_status()
    token = client.post("/api/auth/login", json=user).json()["access_token"]
    client.headers["Authorization"] = "Bearer " + token
    req = {"email": "stop@example.org", "action": "basis", "evidence": "test"}
    assert client.post(PREF, json=req).status_code == 403
    assert client.post(PREF + "/lookup", json=req).status_code == 403
    assert client.post(PREF, json=dict(req, action="unsubscribe")).status_code == 200


def test_resume_same_step_after_basis(client, auth_headers, monkeypatch):
    address = "resume@example.org"
    client.headers.update(auth_headers)
    lead = client.post("/api/leads", json={"company_name": "A", "email": address}).json()
    steps = [{"delay_hours": 0, "subject": s, "body": "Hello"} for s in ["First", "Second"]]
    seq = client.post("/api/sequences", json={"name": "B", "steps": steps}).json()
    path = "/api/sequences/" + str(seq["id"])
    enrollment = {"lead_ids": [lead["id"]]}
    assert client.post(path + "/enroll", json=enrollment).json()["enrolled"] == 1
    assert client.post(path + "/run").json()["sent"] == 1

    class Fake:
        def mode(self):
            return "live"

        def api_call(self, *args):
            import base64
            assert b"Subject: Second" in base64.urlsafe_b64decode(args[-1]["raw"])
            return {"id": "test"}

    monkeypatch.setattr("app.services.email.gmail.get_client", lambda: Fake())
    assert client.post(path + "/run").json()["sent"] == 0
    assert client.post(path + "/enroll", json=enrollment).json()["enrolled"] == 0
    basis = {"email": address, "action": "basis", "evidence": "synthetic"}
    assert client.post(PREF, json=basis).status_code == 200
    assert client.post(path + "/run").json()["sent"] == 0
    assert client.post(path + "/enroll", json=enrollment).json()["enrolled"] == 1
    assert client.post(path + "/run").json()["sent"] == 1
