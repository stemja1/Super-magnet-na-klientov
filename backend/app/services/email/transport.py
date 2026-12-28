"""Mail transport selection. Credentials are read only from the server environment."""
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

from app.services.email.gmail import GmailConnector
from app.services.email.preferences import address, check


class MailUnavailable(Exception):
    pass


def config(protocol, port):
    host, username, password = [os.getenv(f"{protocol}_{key}") for key in ("HOST", "USER", "PASSWORD")]
    if not all((host, username, password)):
        raise MailUnavailable("Chýba konfigurácia " + protocol)
    return host, int(os.getenv(protocol + "_PORT", str(port))), username, password


class SMTPConnector:
    def send_email(self, to, subject, body, *, db):
        recipient = check(db, to, live=True)
        host, port, user, password = config("SMTP", 465)
        message = EmailMessage()
        message["From"] = address(os.getenv("SMTP_FROM") or user)
        message["To"] = recipient
        message["Subject"] = subject
        message["Message-ID"] = make_msgid(domain=message["From"].addresses[0].domain)
        message.set_content(body)
        context = ssl.create_default_context()
        options = dict(timeout=20)
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, context=context, **options)
        else:
            server = smtplib.SMTP(host, port, **options)
        with server:
            if port != 465:
                server.starttls(context=context)
            server.login(user, password)
            check(db, recipient, live=True)
            if server.send_message(message):
                raise MailUnavailable("SMTP odmietol príjemcu")
        return {"message_id": str(message["Message-ID"]), "mode": "live"}


def outgoing():
    mode = os.getenv("MAIL_TRANSPORT", "gmail").lower().strip()
    if mode == "smtp":
        return SMTPConnector()
    if mode != "gmail":
        raise MailUnavailable("Neznámy spôsob odosielania")
    return GmailConnector()
