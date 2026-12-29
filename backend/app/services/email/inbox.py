"""Read bounded inbox batches without setting Seen. Persist only linked replies."""
import base64
import hashlib
import imaplib
import ssl
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from urllib.parse import quote

from sqlalchemy import Column, DateTime, String, Text, func, select
from sqlalchemy.exc import IntegrityError

from app.db.session import Base
from app.models.lead import Lead
from app.models.sequence import SequenceEnrollment
from app.services.email.gmail import get_client
from app.services.email.preferences import DeliveryDenied, MailEvent, address
from app.services.email.transport import MailUnavailable, config

LIMIT = 2 * 1024 * 1024
API = "https://gmail.googleapis.com/gmail/v1/users/me/messages"


class Reply(Base):
    __tablename__ = "mail_replies"
    key = Column(String(64), primary_key=True)
    sender = Column(String(254), index=True, nullable=False)
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    source = Column(String(10), nullable=False)
    imported_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


def gmail_batch(cursor):
    client = get_client()
    if client.mode() != "live":
        raise MailUnavailable("Gmail nie je pripojený")
    url = API + "?labelIds=INBOX&maxResults=25"
    if cursor:
        url += "&pageToken=" + quote(cursor, safe="")
    page = client.api_call("GET", url)
    raw = []
    for item in page.get("messages", []):
        data = client.api_call("GET", API + "/" + quote(item["id"], safe="") + "?format=raw")
        encoded = data["raw"]
        raw.append(base64.urlsafe_b64decode(encoded + "===") if len(encoded) <= LIMIT * 1.34 else b"")
    return raw, page.get("nextPageToken")


def imap_batch(cursor):
    host, port, user, password = config("IMAP", 993)
    if cursor and (not cursor.isascii() or not cursor.isdigit() or len(cursor) > 10):
        raise MailUnavailable("Neplatný kurzor IMAP")
    with imaplib.IMAP4_SSL(host, port, ssl_context=ssl.create_default_context(), timeout=20) as mailbox:
        mailbox.login(user, password)
        if mailbox.select("INBOX", readonly=True)[0] != "OK":
            raise MailUnavailable("INBOX nie je dostupný")
        status, data = mailbox.uid("search", None, "ALL")
        if status != "OK":
            raise MailUnavailable("IMAP vyhľadávanie zlyhalo")
        ids = sorted((int(x) for x in data[0].split() if not cursor or int(x) < int(cursor)), reverse=True)
        raw = []
        for uid in ids[:25]:
            status, records = mailbox.uid("fetch", str(uid), f"(BODY.PEEK[]<0.{LIMIT + 1}>)")
            if status != "OK":
                raise MailUnavailable("IMAP čítanie zlyhalo")
            raw.append(next((r[1] for r in records if isinstance(r, tuple)), b""))
        return raw, str(ids[24]) if len(ids) > 25 else None


def decision(body):
    """Only explicit standalone commands before quoted lines or signature."""
    lines = []
    for line in body.strip().splitlines():
        if line.lstrip().startswith(">") or line.strip() == "--":
            break
        lines.append(line)
    text = " ".join(" ".join(lines).casefold().split()).rstrip(".!")
    if text in {"unsubscribe", "odhlásiť", "odhláste ma", "stop", "stop sending"}:
        return "unsubscribe"
    if text in {"nekontaktujte ma", "nekontaktujte nás", "nemám záujem", "nemáme záujem"}:
        return "refusal"
    return None


def reconcile(db):
    """Recover decisions from pre-automation inboxes, including messages since deleted."""
    if db.get_bind().dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    blocked = select(MailEvent.email).where(MailEvent.action.in_(("unsubscribe", "refusal")))
    rows = select(Reply).where(Reply.sender.not_in(blocked)).execution_options(yield_per=100)
    for reply in db.scalars(rows):
        action = decision(reply.body)
        if action:
            db.add(MailEvent(email=reply.sender, action=action, evidence="reply:" + reply.key,
                             actor="inbox"))
    db.commit()


def ingest(db, raw, source):
    if not raw or len(raw) > LIMIT:
        return "skipped"
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    if len(msg.get_all("From", [])) != 1 or len(msg["From"].addresses) != 1:
        return "skipped"
    try:
        sender = address(msg["From"].addresses[0].addr_spec)
    except DeliveryDenied:
        return "skipped"
    leads = select(Lead.id).where(func.lower(func.trim(Lead.email)) == sender)
    if db.scalar(leads.limit(1)) is None:
        return "skipped"
    part = msg.get_body(preferencelist=("plain",))
    body = ""
    if part:
        try:
            body = part.get_content(errors="replace")[:8000]
        except LookupError:
            body = (part.get_payload(decode=True) or b"").decode(errors="replace")[:8000]
    action = decision(body)
    if not (action or msg.get("In-Reply-To") or msg.get("References")):
        return "skipped"
    digest = hashlib.sha256()
    digest.update(sender.encode())
    digest.update(b"\0")
    digest.update(str(msg["Message-ID"]).encode() if msg.get("Message-ID") else raw)
    key = digest.hexdigest()
    if db.get(Reply, key):
        return "duplicate"
    db.add(Reply(key=key, sender=sender, subject=str(msg.get("Subject", ""))[:500],
                 body=body.replace("\x00", ""), source=source))
    try:
        if action:
            db.add(MailEvent(email=sender, action=action, evidence="reply:" + key, actor="inbox"))
        db.flush()
        db.query(SequenceEnrollment).filter(
            SequenceEnrollment.lead_id.in_(leads),
            SequenceEnrollment.status.in_(["active", "waiting_basis", "sending"])
        ).update({"status": "replied"}, synchronize_session=False)
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(Reply, key):
            return "duplicate"
        raise
    return "imported"


def sync(db, source, cursor):
    raw, next_cursor = (gmail_batch if source == "gmail" else imap_batch)(cursor)
    counts = dict(imported=0, duplicate=0, skipped=0)
    for data in raw:
        counts[ingest(db, data, source)] += 1
    return {**counts, "next_cursor": next_cursor}

def recommendation(body):
    """Local, conservative suggestions. Never grant permission from a message."""
    if decision(body):
        return "Overte odmietnutie v pravidlách kontaktovania. Kontakt ďalej neoslovujte."
    text = body.split("\n>")[0].strip().casefold()
    if any(signal in text for signal in ("nekontaktujte", "odhlásiť", "odhláste", "nemáme záujem",
                                          "nemám záujem", "unsubscribe", "stop sending")):
        return "Skontrolujte odmietnutie a zaevidujte zákaz kontaktovania."
    if any(signal in text for signal in ("cenov", "ponuku", "rozpočet")):
        return "Pripravte cenovú ponuku a skontrolujte požiadavky."
    if any(signal in text for signal in ("stretnutie", "termín", "telefonát")):
        return "Overte termín a dohodnite ďalší rozhovor."
    return "Prečítajte odpoveď a rozhodnite o ďalšom kroku."
