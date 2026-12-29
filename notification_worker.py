"""SmartDesk worker. Run from the project root, next to helpdesk.db.

python notification_worker.py --once         # one preview scan
python notification_worker.py                # preview every 60 seconds
python notification_worker.py --test-self    # one real test to SMTP_FROM only
python notification_worker.py --send         # live queue, requires SMTP mode
"""
import argparse
from collections import Counter
from contextlib import closing
from email.message import EmailMessage
import os
from pathlib import Path
import time

import database
import email_service as mail


def scan_sla(db):
    """Queue each alert once per ticket, deadline, event and recipient."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            UPDATE email_notifications SET delivery_status='cancelled'
            WHERE event_type IN ('sla_due_soon','sla_overdue')
              AND delivery_status='pending'
              AND NOT EXISTS (
                SELECT 1 FROM tickets t JOIN users u ON u.id=email_notifications.recipient_id
                WHERE t.id=email_notifications.ticket_id
                  AND t.status IN ('Open','In Progress')
                  AND t.due_at=email_notifications.event_key
                  AND ((t.assigned_to=u.id AND u.role='IT Support')
                       OR (u.role='Admin' AND email_notifications.event_type='sla_overdue'))
                  AND ((email_notifications.event_type='sla_due_soon'
                        AND t.due_at BETWEEN CURRENT_TIMESTAMP AND datetime('now','+1 hour'))
                       OR (email_notifications.event_type='sla_overdue' AND t.due_at<CURRENT_TIMESTAMP))
              )
        """)
        added = db.execute("""
            INSERT INTO email_notifications(ticket_id,recipient_id,event_type,event_key)
            SELECT t.id, u.id,
                   CASE WHEN t.due_at < CURRENT_TIMESTAMP
                        THEN 'sla_overdue' ELSE 'sla_due_soon' END, t.due_at
            FROM tickets t JOIN users u
              ON (u.role='IT Support' AND u.id=t.assigned_to)
              OR (u.role='Admin' AND t.due_at<CURRENT_TIMESTAMP)
            WHERE t.status IN ('Open','In Progress')
              AND t.due_at <= datetime('now','+1 hour')
              AND datetime(t.due_at) IS NOT NULL
            ON CONFLICT(ticket_id,event_type,event_key,recipient_id) DO NOTHING
        """).rowcount
    return added


def run_once():
    counts = Counter()
    with closing(database.get_connection()) as db:
        counts["new_sla"] = scan_sla(db)
        ids = [r[0] for r in db.execute("""
            SELECT id FROM email_notifications
            WHERE delivery_status='pending' ORDER BY id
        """)]
    for key in ids:
        try:
            result = mail.deliver_notification(key)
        except ValueError:
            counts["invalid"] += 1
            continue
        if isinstance(result, EmailMessage):
            counts["preview"] += 1
        elif result == "cancelled" and os.environ["SMARTDESK_EMAIL_MODE"] == "preview":
            counts["ineligible"] += 1
        else:
            counts[result] += 1
    return counts


def test_self():
    """Isolated connectivity test. Does not touch the ticket database."""
    settings = mail._settings()
    sender = os.environ["SMTP_FROM"]
    if sender != os.environ["SMTP_USERNAME"]:
        raise ValueError("For the self-test, SMTP_FROM must equal SMTP_USERNAME.")
    message = EmailMessage()
    message["From"] = mail.mailbox(sender)
    message["To"] = mail.mailbox(sender)
    message["Subject"] = "SmartDesk SMTP test"
    message.set_content("SmartDesk SMTP test only. No ticket information is included.")
    mail._send(message, *settings)
    print("SMTP accepted the self-test. Check your inbox and spam folder.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--send", action="store_true", help="Send all eligible pending notifications")
    modes.add_argument("--test-self", action="store_true", help="Send one real email to your own account")
    args = parser.parse_args()
    if args.test_self:
        test_self()
        return
    if args.send:
        if os.getenv("SMARTDESK_EMAIL_MODE", "").strip().lower() != "smtp":
            parser.error("--send requires SMARTDESK_EMAIL_MODE=smtp")
        mail._settings()
        os.environ["SMARTDESK_EMAIL_MODE"] = "smtp"
    else:
        os.environ["SMARTDESK_EMAIL_MODE"] = "preview"
    if not Path(database.DB_NAME).is_file():
        parser.error("Run python database.py from the SmartDesk project folder first.")
    print("Mode:", os.environ["SMARTDESK_EMAIL_MODE"], flush=True)
    while True:
        print(dict(run_once()), flush=True)
        if args.once:
            return
        time.sleep(60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Worker stopped.")
    except (ValueError, OSError) as exc:
        raise SystemExit(f"{type(exc).__name__}: check SMTP settings and connection.") from None
