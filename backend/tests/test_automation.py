import pytest
import worker
from app.db.session import SessionLocal
from app.models.lead import Lead
from app.services import sequences
from app.services.email import inbox, preferences


def test_large_mailbox(monkeypatch):
    order = []

    def page(db, source, cursor):
        n = int(cursor or 0)
        order.append(n)
        return {"next_cursor": str(n + 1) if n < 101 else None}

    monkeypatch.setattr(worker, "sync", page)
    monkeypatch.setattr(worker, "tick", lambda *args: order.append("tick"))
    monkeypatch.setattr(worker, "run_due", lambda db: order.append("mail"))
    worker.cycle(True, "gmail")
    assert order == [*range(102), "tick", "mail"]


@pytest.mark.parametrize("body,action", [
    ("Odhláste ma!\n> Ponuka", "unsubscribe"),
    ("Nemám záujem.", "refusal"),
    ("> unsubscribe", None),
    ("Nemám záujem o tento termín", None),
    ("Nechcem sa odhlásiť", None),
])
def test_decision(client, body, action):
    with SessionLocal() as db:
        email = f"answer{abs(hash(body))}@example.org"
        db.add(Lead(company_name="Test", email=email))
        db.commit()
        raw = f"From: {email}\nReferences: <x>\nContent-Type: text/plain; charset=utf-8\n\n{body}".encode()
        assert inbox.ingest(db, raw, "imap") == "imported"
        assert inbox.ingest(db, raw, "gmail") == "duplicate"
        events = db.query(preferences.MailEvent).filter_by(email=email).all()
        assert [e.action for e in events] == ([action] if action else [])
        if action:
            with pytest.raises(preferences.DeliveryDenied):
                preferences.check(db, email)


def test_same_address_after_edit(client):
    sent = []

    class Mock:
        def send_email(self, **kw):
            sent.append(kw["to"])

    with SessionLocal() as db:
        email = "duplicate8@example.org"
        preferences.record(db, email, "basis", "test", "admin")
        a, b = [Lead(company_name="Test", email=x) for x in (email, "other@example.org")]
        db.add_all([a, b])
        db.commit()
        sid = sequences.create_sequence(db, "test", [{"body": "test"}]).id
        sequences.enroll(db, sid, [a.id, b.id])
        b.email = email.upper()
        db.commit()
        sequences.run_due(db, connector=Mock(), sequence_id=sid)
    assert sent == [email]


def test_standalone_and_legacy(client):
    with SessionLocal() as db:
        email = "legacy@example.org"
        lead = Lead(company_name="Legacy", email=email)
        db.add(lead)
        db.add(inbox.Reply(key="old", sender=email, subject="Re", source="gmail", body="unsubscribe"))
        db.add(Lead(company_name="Test", email="solo@example.org"))
        db.commit()
        for _ in range(2):
            inbox.reconcile(db)
        assert db.query(preferences.MailEvent).filter_by(email=email).one().evidence == "reply:old"
        sid = sequences.create_sequence(db, "blocked", [{"body": "Hello"}]).id
        assert sequences.enroll(db, sid, [lead.id])["enrolled"] == 0
        raw = b"From: solo@example.org\n\n"
        assert inbox.ingest(db, raw + b"hello", "imap") == "skipped"
        assert inbox.ingest(db, raw + b"unsubscribe", "imap") == "imported"
        with pytest.raises(preferences.DeliveryDenied):
            preferences.check(db, "solo@example.org")
