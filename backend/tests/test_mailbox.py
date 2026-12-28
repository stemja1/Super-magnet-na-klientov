import base64
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.db.session import SessionLocal
from app.models.lead import Lead
from app.models.sequence import SequenceEnrollment
from app.services import sequences
from app.services.email import inbox, transport
from app.services.email.deliverability import DeliverabilityChecker

RAW = (b"From: Demo <reply@example.org>\r\nSubject: Re: Ponuka\r\n"
       b"In-Reply-To: <test@example.org>\r\nMessage-ID: <one@example.org>\r\n\r\nDakujem.")


def test_mailbox_auth_and_configuration(client, auth_headers):
    assert client.get("/api/email/replies").status_code in (401, 403)
    client.headers.update(auth_headers)
    for source in ["gmail", "imap"]:
        assert client.post("/api/email/sync", json={"source": source}).status_code == 409
    assert client.post("/api/email/sync", json={"source": "other"}).status_code == 422


def test_gmail_replay_and_contact_match(client, auth_headers, monkeypatch):
    client.headers.update(auth_headers)
    lead = client.post("/api/leads", json={"company_name": "A", "email": "Reply@example.org"}).json()
    seq = client.post("/api/sequences", json={"name": "mail", "steps": [{"body": "Hello"}]}).json()
    path = "/api/sequences/" + str(seq["id"])
    client.post(path + "/enroll", json={"lead_ids": [lead["id"]]}).raise_for_status()

    def call(method, url):
        assert method == "GET"
        if "maxResults" in url:
            assert "pageToken=abc%2Fdef" in url
            return {"messages": [{"id": "test1"}], "nextPageToken": "more"}
        assert url.endswith("/test1?format=raw")
        return {"raw": base64.urlsafe_b64encode(RAW).decode().rstrip("=")}

    monkeypatch.setattr(inbox, "get_client", lambda: SimpleNamespace(mode=lambda: "live", api_call=call))
    for field in ("imported", "duplicate"):
        result = client.post("/api/email/sync", json={"source": "gmail", "cursor": "abc/def"}).json()
        assert result[field] == 1 and result["next_cursor"] == "more"
    replies = client.get("/api/email/replies").json()
    assert any(r["sender"] == "reply@example.org" and r["body"] == "Dakujem." for r in replies)
    with SessionLocal() as db:
        assert db.query(SequenceEnrollment).filter_by(sequence_id=seq["id"]).one().status == "replied"
        for raw in [RAW.replace(b"reply@", b"other@"), RAW.replace(b"In-Reply-To:", b"Other:"),
                    b"x" * (inbox.LIMIT + 1), b""]:
            assert inbox.ingest(db, raw, "imap") == "skipped"
    assert client.post(path + "/run").json()["sent"] == 0
    assert client.post(path + "/enroll", json={"lead_ids": [lead["id"]]}).json()["enrolled"] == 0


class FakeSession:
    def __init__(self, host, port, **kwargs):
        assert host == "example.org"
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def login(self, user, password):
        assert user == "sender@example.org" and password == "fake"
        self.calls.append("login")


def configure(monkeypatch, protocol):
    for k, v in {"HOST": "example.org", "USER": "sender@example.org", "PASSWORD": "fake"}.items():
        monkeypatch.setenv(protocol + "_" + k, v)


def test_imap_cursor_readonly(monkeypatch):
    class Session(FakeSession):
        def select(self, folder, readonly):
            assert readonly and folder == "INBOX"
            return "OK", []

        def uid(self, command, *args):
            if command == "search":
                return "OK", [b" ".join(str(x).encode() for x in range(1, 28))]
            assert "BODY.PEEK" in args[1]
            return "OK", [(b"", RAW)]

    configure(monkeypatch, "IMAP")
    monkeypatch.setattr(inbox.imaplib, "IMAP4_SSL", Session)
    batch, cursor = inbox.imap_batch(None)
    assert len(batch) == 25 and cursor == "3"
    assert inbox.imap_batch(cursor) == ([RAW, RAW], None)
    with pytest.raises(transport.MailUnavailable):
        inbox.imap_batch("invalid")


@pytest.mark.parametrize("port", [465, 587])
def test_smtp_policy_and_tls(client, auth_headers, monkeypatch, port):
    calls = []

    class Session(FakeSession):
        def starttls(self, context):
            assert context.check_hostname
            self.calls.append("tls")

        def send_message(self, message):
            calls.append(self.calls)
            assert message["Subject"] == "Hi"
            return {}

    configure(monkeypatch, "SMTP")
    monkeypatch.setenv("MAIL_TRANSPORT", "smtp")
    monkeypatch.setenv("SMTP_PORT", str(port))
    monkeypatch.setattr(transport.smtplib, "SMTP_SSL", Session)
    monkeypatch.setattr(transport.smtplib, "SMTP", Session)
    client.headers.update(auth_headers)
    email = f"synthetic{port}@example.org"
    req = {"to": email, "subject": "Hi", "body": "Test"}
    assert client.post("/api/email/send", json=req).status_code == 403
    client.post("/api/email/preferences", json={"email": email, "action": "basis",
                                                 "evidence": "synthetic"}).raise_for_status()
    assert client.post("/api/email/send", json=req).json()["mode"] == "live"
    client.post("/api/email/preferences", json={"email": email, "action": "refusal"}).raise_for_status()
    assert client.post("/api/email/send", json=req).status_code == 403
    assert calls == [["login"] if port == 465 else ["tls", "login"]]


def test_txt_states(monkeypatch):
    values = {"a.sk": ["v=spf1 -all"], "_dmarc.a.sk": ["v=DMARC1; p=reject"],
              "s._domainkey.a.sk": ["v=DKIM1; p=QUJD"]}
    checker = DeliverabilityChecker()
    monkeypatch.setattr(checker, "_txt", values.get)
    assert checker.check("a.sk", "s")["score"] == 100
    values["a.sk"] *= 2
    assert checker.check("a.sk", "s")["spf"] is False
    values["s._domainkey.a.sk"] = ["v=DKIM1; p="]
    assert not checker.check("a.sk", "s")["dkim_found"]
    assert checker.check("a.sk")["mode"] == "partial"
    assert checker.check("b.sk")["score"] is None


def test_campaign_followup(client, auth_headers):
    client.headers.update(auth_headers)
    lid = client.post("/api/leads", json={"company_name": "Demo", "email": "timer@example.org"}).json()["id"]
    steps = [{"subject": "Hi", "body": "First"}, {"subject": "Re", "body": "Next", "delay_hours": 3}]
    sid = client.post("/api/sequences", json={"name": "timer", "steps": steps}).json()["id"]
    with SessionLocal() as db:
        lead = db.get(Lead, lid)
        assert sequences._render("{company_name} {email} {other}", lead) == "Demo timer@example.org {other}"
        sequences.enroll(db, sid, [lid])
        now = datetime.now(timezone.utc)
        for hours, sent in [(0, 1), (2, 0), (3, 1), (4, 0)]:
            assert sequences.run_due(db, now + timedelta(hours=hours), sequence_id=sid)["sent"] == sent


def test_interrupted_batch_is_not_replayed(client, auth_headers, monkeypatch):
    client.headers.update(auth_headers)
    ids = [client.post("/api/leads", json={"company_name": "A", "email": f"batch{i}@example.org"}).json()["id"]
           for i in range(2)]
    sid = client.post("/api/sequences", json={"name": "safe", "steps": [{"body": "Hello"}]}).json()["id"]
    calls = []

    def simulate(self, to, **kwargs):
        calls.append(to)
        if len(calls) == 2:
            raise TimeoutError("unknown delivery")
        return {"message_id": "simulated"}

    monkeypatch.setattr(sequences.GmailConnector, "send_email", simulate)
    with SessionLocal() as db:
        sequences.enroll(db, sid, ids)
        result = sequences.run_due(db, sequence_id=sid)
        assert result["sent"] == 1 and result["uncertain"] == 1
    with SessionLocal() as db:
        assert sequences.run_due(db, sequence_id=sid)["sent"] == 0
        assert sequences.enroll(db, sid, ids)["enrolled"] == 0
    assert len(calls) == 2
