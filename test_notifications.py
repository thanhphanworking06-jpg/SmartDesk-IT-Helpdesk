"""SmartDesk Day 11. Isolated SQLite and mocked SMTP; no credentials required."""
import sys
from contextlib import closing
from unittest.mock import Mock

import pytest
import database


@pytest.fixture
def env(tmp_path, monkeypatch):
    import smtplib

    for key, value in {
        "SMARTDESK_SECRET_KEY": "temporary-test-only",
        "SMARTDESK_EMAIL_MODE": "preview",
        "SMTP_HOST": "smtp.example.test", "SMTP_PORT": "587",
        "SMTP_SECURITY": "starttls", "SMTP_PASSWORD": "fake-test-password",
        "SMTP_USERNAME": "sender@example.test", "SMTP_FROM": "sender@example.test",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "notifications.db"))
    smtp = Mock()
    monkeypatch.setattr(smtplib, "SMTP", smtp)
    monkeypatch.setattr(smtplib, "SMTP_SSL", Mock(side_effect=AssertionError("Unexpected SSL")))
    import app
    import notification_worker as worker

    monkeypatch.setitem(app.app.config, "TESTING", True)
    database.init_db()
    with closing(database.get_connection()) as db:
        db.executescript("""
            INSERT INTO users(id,name,email,role) VALUES
            (1,'Admin','a@example.test','Admin'),(2,'Staff','s@example.test','IT Support'),
            (3,'Owner','u@example.test','User'),(4,'Other','b@example.test','IT Support');
            INSERT INTO tickets(title,description,user_id) VALUES ('VPN','Private details',3);
        """)
        yield db, app.app.test_client(), worker, smtp


def queue(db):
    return [tuple(r) for r in db.execute("""
        SELECT event_type,recipient_id,delivery_status,attempts
        FROM email_notifications ORDER BY id
    """)]


def test_creation_and_repeat_init(env):
    db, *_ = env
    database.init_db()
    assert queue(db) == [("ticket_created", 3, "pending", 0)]


def test_reassignment(env):
    db, *_ = env
    for uid in (2, 2, 4):
        db.execute("UPDATE tickets SET assigned_to=?", (uid,))
    assert queue(db)[1:] == [
        ("ticket_assigned", 2, "cancelled", 0),
        ("ticket_assigned", 4, "pending", 0),
    ]


def test_status_and_resolution_once(env):
    db, *_ = env
    for status in ("In Progress", "In Progress", "Resolved", "Resolved"):
        db.execute("UPDATE tickets SET status=?", (status,))
    assert queue(db)[1:] == [
        ("status_changed", 3, "pending", 0),
        ("ticket_resolved", 3, "pending", 0),
    ]


@pytest.mark.parametrize("author, recipients", [(1, [2, 3]), (2, [3]), (3, [2])])
def test_comment_excludes_author(env, author, recipients):
    db, *_ = env
    db.execute("UPDATE tickets SET assigned_to=2")
    db.execute("INSERT INTO comments(ticket_id,user_id,content) VALUES(1,?,'Private comment')", (author,))
    assert sorted(r[1] for r in queue(db) if r[0] == "new_comment") == recipients


@pytest.mark.parametrize("offset, staff, expected", [
    ("+2 hours", 2, []),
    ("+30 minutes", 2, [("sla_due_soon", 2)]),
    ("-5 minutes", 2, [("sla_overdue", 1), ("sla_overdue", 2)]),
    ("-5 minutes", None, [("sla_overdue", 1)]),
])
def test_sla_recipient_and_deduplication(env, offset, staff, expected):
    db, _, worker, _ = env
    db.execute("UPDATE tickets SET assigned_to=?,due_at=datetime('now',?)", (staff, offset))
    db.commit()
    assert worker.scan_sla(db) == len(expected)
    assert worker.scan_sla(db) == 0
    assert sorted(r[:2] for r in queue(db) if r[0].startswith("sla_")) == expected


def test_warning_expires_when_overdue_then_resolved(env):
    db, _, worker, _ = env
    db.execute("UPDATE tickets SET assigned_to=2,due_at=datetime('now','+10 minutes')")
    db.commit()
    worker.scan_sla(db)
    db.execute("UPDATE tickets SET due_at=datetime('now','-10 minutes')")
    db.commit()
    worker.scan_sla(db)
    assert ("sla_due_soon", 2, "cancelled", 0) in queue(db)
    db.execute("UPDATE tickets SET status='Resolved'")
    db.commit()
    assert worker.scan_sla(db) == 0
    assert all(r[2] == "cancelled" for r in queue(db) if r[0].startswith("sla_"))


@pytest.mark.parametrize("uid, expected", [(1, 200), (2, 403), (3, 403), (None, 302)])
def test_history_and_preview_permissions(env, uid, expected, monkeypatch):
    db, client, _, smtp = env
    monkeypatch.setenv("SMARTDESK_EMAIL_MODE", "smtp")
    if uid:
        with client.session_transaction() as session:
            session["user_id"] = uid
            session["role"] = "Admin"  # The database must determine access.
    before = queue(db)
    assert client.get("/notifications").status_code == expected
    result = client.get("/notifications/1/preview")
    assert result.status_code == expected
    if uid == 1:
        assert "Ticket created" in result.text and "Private details" not in result.text
    assert queue(db) == before
    smtp.assert_not_called()


def test_default_command_forces_preview(env, monkeypatch):
    db, _, worker, smtp = env
    monkeypatch.setenv("SMARTDESK_EMAIL_MODE", "smtp")
    monkeypatch.setattr(sys, "argv", ["notification_worker.py", "--once"])
    before = queue(db)
    worker.main()
    assert queue(db) == before
    smtp.assert_not_called()


def test_send_requires_opt_in(env, monkeypatch):
    _, _, worker, smtp = env
    monkeypatch.setattr(sys, "argv", ["notification_worker.py", "--send", "--once"])
    with pytest.raises(SystemExit) as error:
        worker.main()
    assert error.value.code == 2
    smtp.assert_not_called()


def test_self_test_bypasses_queue(env):
    db, _, worker, smtp = env
    before = queue(db)
    worker.test_self()
    message = smtp.return_value.send_message.call_args.args[0]
    assert str(message["To"]) == str(message["From"]) == "sender@example.test"
    assert "Private details" not in message.as_string()
    assert queue(db) == before


def test_delivery_once(env, monkeypatch):
    db, _, worker, smtp = env
    monkeypatch.setenv("SMARTDESK_EMAIL_MODE", "smtp")
    assert worker.run_once()["sent"] == 1
    assert worker.run_once()["sent"] == 0
    smtp.return_value.starttls.assert_called_once()
    smtp.return_value.send_message.assert_called_once()
    msg = smtp.return_value.send_message.call_args.args[0]
    assert str(msg["To"]) == "u@example.test"
    for kind in ("plain", "html"):
        body = msg.get_body(preferencelist=(kind,)).get_content()
        assert "Ticket created" in body and "Private details" not in body
    assert queue(db) == [("ticket_created", 3, "sent", 1)]


def test_failure_does_not_store_secret_or_retry(env, monkeypatch):
    db, _, worker, smtp = env
    monkeypatch.setenv("SMARTDESK_EMAIL_MODE", "smtp")
    smtp.return_value.login.side_effect = TimeoutError("fake-test-password")
    assert worker.run_once()["failed"] == 1
    worker.run_once()
    smtp.assert_called_once()
    assert queue(db) == [("ticket_created", 3, "failed", 1)]
    assert db.execute("SELECT last_error FROM email_notifications").fetchone()[0] == "TimeoutError"


def test_removed_technician_loses_comment_access(env, monkeypatch):
    db, _, worker, smtp = env
    db.executescript("""
        UPDATE tickets SET assigned_to=2;
        INSERT INTO comments(ticket_id,user_id,content) VALUES(1,3,'Private comment');
        UPDATE tickets SET assigned_to=NULL;
    """)
    monkeypatch.setenv("SMARTDESK_EMAIL_MODE", "smtp")
    worker.run_once()
    assert ("new_comment", 2, "cancelled", 0) in queue(db)
    smtp.return_value.send_message.assert_called_once()
    assert str(smtp.return_value.send_message.call_args.args[0]["To"]) == "u@example.test"
