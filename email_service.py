"""SmartDesk email delivery. Running this file ONLY previews a fictional email.

deliver_notification(id) previews by default. Live delivery requires
SMARTDESK_EMAIL_MODE=smtp and explicit SMTP settings in the environment.
Only pending rows are eligible. Do not automatically retry 'sending' rows:
the provider may already have accepted them.
"""

from contextlib import closing
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from jinja2 import Environment, FileSystemLoader, StrictUndefined
import os
# Load SmartDesk settings before reading configuration.
from pathlib import Path as _SmartDeskPath
from dotenv import load_dotenv as _load_smartdesk_env

_load_smartdesk_env(_SmartDeskPath(__file__).with_name(".env"), override=False, interpolate=False)
import smtplib
import ssl

import database


EVENTS = {
    "ticket_created": "Ticket created",
    "ticket_assigned": "Ticket assigned to you",
    "status_changed": "Ticket status updated",
    "ticket_resolved": "Ticket resolved",
    "new_comment": "New comment",
    "sla_due_soon": "Resolution deadline approaching",
    "sla_overdue": "Resolution deadline missed",
}


def mailbox(value):
    """Accept one bare, ASCII mailbox, never a list or display name."""
    if not value or not value.isascii() or any(ord(c) < 33 or ord(c) == 127 for c in value):
        raise ValueError("Invalid email address")
    try:
        address = Address(addr_spec=value)
    except (ValueError, HeaderParseError, TypeError, LookupError) as exc:
        raise ValueError("Invalid email address") from exc
    if not address.username or not address.domain or address.addr_spec != value:
        raise ValueError("Invalid email address")
    return address


TEMPLATES = Environment(
    loader=FileSystemLoader(str(_SmartDeskPath(__file__).resolve().parent / "templates")),
    autoescape=True, undefined=StrictUndefined,
)

SUMMARIES = {
    "ticket_created": "We received your support request. You can follow its progress in SmartDesk.",
    "ticket_assigned": "Please review the request and check its resolution deadline.",
    "status_changed": "Your support request has a new status.",
    "ticket_resolved": "Your request was marked as resolved. Please check that the issue is fixed.",
    "new_comment": "Someone added a comment to this ticket. Open the conversation to read it.",
    "sla_due_soon": "This ticket is due within the next hour. Check progress and update the requester.",
    "sla_overdue": "This ticket is past its resolution deadline. Review the next action with the support team.",
}


def build_message(row, sender):
    """Render matching text and HTML versions without private ticket content."""
    event = row["event_type"]
    number = int(row["ticket_id"])
    heading = EVENTS[event]
    subject = f"SmartDesk #{number} - {heading}"
    status = row["status_snapshot"] if event in (
        "ticket_created", "status_changed", "ticket_resolved"
    ) else None
    accent = {"ticket_resolved": "#166534", "sla_due_soon": "#92400e",
              "sla_overdue": "#991b1b"}.get(event, "#1d4ed8")
    summary = SUMMARIES[event]
    text = f"Ticket #{number}: {heading}. {summary}"
    if status:
        text += f" Status at this update: {status}."
    instruction = f"Sign in to SmartDesk and open ticket #{number} to see the latest details."
    html = TEMPLATES.get_template("email_template.html").render(
        ticket_id=number, heading=heading, status=status, summary=summary, accent=accent
    )
    msg = EmailMessage()
    msg["From"] = mailbox(sender)
    msg["To"] = mailbox(row["email"])
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = make_msgid(domain=msg["From"].addresses[0].domain)
    msg.set_content(f"{text}\n\n{instruction}")
    msg.add_alternative(html, subtype="html")
    return msg


def _eligible(row):
    owner = row["recipient_id"] == row["user_id"]
    assigned = row["role"] == "IT Support" and row["recipient_id"] == row["assigned_to"]
    event = row["event_type"]
    if event == "ticket_assigned":
        return assigned
    if event == "new_comment":
        return owner or assigned
    if event in ("sla_due_soon", "sla_overdue"):
        if row["status"] == "Resolved" or row["remaining"] is None:
            return False
        if event == "sla_due_soon":
            return assigned and 0 <= row["remaining"] <= 3600
        return (assigned or row["role"] == "Admin") and row["remaining"] < 0
    return owner and event in ("ticket_created", "status_changed", "ticket_resolved")


def _settings():
    names = ("SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM")
    if not all(os.getenv(name) for name in names):
        raise ValueError("Missing SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD or SMTP_FROM")
    security = os.getenv("SMTP_SECURITY", "starttls").lower()
    if security not in ("starttls", "ssl"):
        raise ValueError("SMTP_SECURITY must be starttls or ssl")
    port = int(os.getenv("SMTP_PORT", "465" if security == "ssl" else "587"))
    if not 1 <= port <= 65535:
        raise ValueError("Invalid SMTP_PORT")
    mailbox(os.environ["SMTP_FROM"])
    return security, port


def _send(msg, security, port):
    context = ssl.create_default_context()
    host = os.environ["SMTP_HOST"]
    if security == "ssl":
        client = smtplib.SMTP_SSL(host, port, timeout=15, context=context)
    else:
        client = smtplib.SMTP(host, port, timeout=15)
    try:
        if security == "starttls":
            client.starttls(context=context)
        client.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
        client.send_message(msg)
    finally:
        # A broken QUIT response after acceptance must not cause a resend.
        client.close()


def deliver_notification(notification_id):
    """Return a preview EmailMessage or a delivery state. Never send on import."""
    mode = os.getenv("SMARTDESK_EMAIL_MODE", "preview").strip().lower()
    if mode not in ("preview", "smtp"):
        raise ValueError("SMARTDESK_EMAIL_MODE must be preview or smtp")
    live = mode == "smtp"
    if live:
        security, port = _settings()
    with closing(database.get_connection()) as db:
        with db:
            if live:
                db.execute("BEGIN IMMEDIATE")
            row = db.execute("""
                SELECT n.*, u.email, u.role, t.user_id, t.assigned_to, t.status,
                       CAST(strftime('%s', t.due_at) AS INTEGER)
                       - CAST(strftime('%s', 'now') AS INTEGER) AS remaining
                FROM email_notifications n
                JOIN users u ON u.id = n.recipient_id
                JOIN tickets t ON t.id = n.ticket_id
                WHERE n.id = ? AND n.delivery_status = 'pending'
            """, (notification_id,)).fetchone()
            if row is None:
                return "skipped"
            if not _eligible(row):
                if live:
                    db.execute("UPDATE email_notifications SET delivery_status='cancelled' WHERE id=?",
                               (notification_id,))
                return "cancelled"
            sender = os.environ["SMTP_FROM"] if live else "preview@example.test"
            try:
                msg = build_message(row, sender)
            except ValueError:
                if not live:
                    raise
                db.execute("""UPDATE email_notifications SET delivery_status='failed',
                              last_error='Invalid message or recipient' WHERE id=?""",
                           (notification_id,))
                return "failed"
            if not live:
                return msg
            db.execute("""UPDATE email_notifications SET delivery_status='sending',
                          attempts=attempts+1, last_attempt_at=CURRENT_TIMESTAMP,
                          last_error=NULL WHERE id=?""", (notification_id,))

        # Do not hold the database write lock during network operations.
        try:
            _send(msg, security, port)
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            with db:
                db.execute("""UPDATE email_notifications SET delivery_status='failed',
                              last_error=? WHERE id=? AND delivery_status='sending'""",
                           (type(exc).__name__, notification_id))
            return "failed"
        with db:
            db.execute("""UPDATE email_notifications SET delivery_status='sent',
                          sent_at=CURRENT_TIMESTAMP WHERE id=? AND delivery_status='sending'""",
                       (notification_id,))
        return "sent"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Preview fictional SmartDesk emails offline.")
    parser.add_argument("--preview", choices=EVENTS, help="Write a fictional HTML preview")
    event = parser.parse_args().preview
    status = {"status_changed": "In Progress", "ticket_resolved": "Resolved"}.get(event, "Open")
    example = dict(ticket_id=101, event_type=event or "ticket_created", status_snapshot=status,
                   email="user@example.test")
    message = build_message(example, "preview@example.test")
    print("PREVIEW ONLY - no email sent")
    print("Subject:", message["Subject"])
    print(message.get_body(preferencelist=("plain",)).get_content())

    if event:
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix="SmartDesk_",
                                         suffix=".html", delete=False) as output:
            output.write(message.get_body(preferencelist=("html",)).get_content())
        print(_SmartDeskPath(output.name).resolve().as_uri())
