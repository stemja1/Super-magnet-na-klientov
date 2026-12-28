"""Run from backend with the same DATABASE_URL as the API."""
import argparse
import logging
import time

from app.db.session import SessionLocal, init_db
from app.services.email.inbox import sync
from app.services.sequences import run_due
from app.tasks.scheduler import tick


def cycle(allow_mail=False, mailbox=None):
    with SessionLocal() as db:
        if mailbox:
            cursor, seen = None, set()
            for _ in range(100):
                cursor = sync(db, mailbox, cursor)["next_cursor"]
                if not cursor:
                    break
                if cursor in seen:
                    raise RuntimeError("Mailbox cursor repeated. Delivery suspended.")
                seen.add(cursor)
            else:
                raise RuntimeError("Incomplete mailbox scan. Delivery suspended.")
        result = {"workflow_steps": tick(db, allow_mail)}
        if allow_mail:
            result["campaigns"] = run_due(db)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--allow-mail", action="store_true", help="Enable configured outbound delivery")
    parser.add_argument("--mailbox", choices=["imap", "gmail"])
    parser.add_argument("--interval", type=int, default=60)
    args = parser.parse_args()
    if args.interval < 5:
        parser.error("Minimum interval is 5 seconds")
    init_db()
    while True:
        try:
            print(cycle(args.allow_mail, args.mailbox), flush=True)
        except Exception as error:
            logging.error("Worker cycle failed (%s)", type(error).__name__)
            if args.once:
                raise SystemExit(1)
        if args.once:
            break
        time.sleep(args.interval)
