"""SmartDesk Day 10. Run with python -m pytest test_sla.py -v."""

from contextlib import closing
from datetime import datetime, timedelta, timezone

import pytest
import database

NOW = datetime(2026, 12, 31, 16, tzinfo=timezone.utc)
START = "2026-12-31 20:00:00"


@pytest.fixture
def backend(monkeypatch, tmp_path):
    # Set the database path before importing Flask or creating any tables.
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "sla.db"))
    monkeypatch.setenv("SMARTDESK_SECRET_KEY", "temporary-test-key")
    import app

    monkeypatch.setitem(app.app.config, "TESTING", True)
    return app


@pytest.fixture
def db(backend):
    database.init_db()
    with closing(database.get_connection()) as conn:
        conn.executescript("""
            INSERT INTO users(id,name,email,role) VALUES
              (1,'Admin','admin@example.test','Admin'),
              (2,'User','user@example.test','User'),
              (3,'Support','support@example.test','IT Support'),
              (4,'Other','other@example.test','IT Support');
        """)
        yield conn


def add(db, priority="Critical", creator=2, staff=3):
    return db.execute("""
        INSERT INTO tickets(title,description,priority,user_id,assigned_to,created_at)
        VALUES ('WiFi','Offline',?,?,?,?)
    """, (priority, creator, staff, START)).lastrowid


def read(db, key):
    return db.execute("SELECT * FROM tickets WHERE id=?", (key,)).fetchone()


@pytest.mark.parametrize("priority, hours", [
    ("Critical", 4), ("High", 8), ("Medium", 24), ("Low", 72)
])
def test_deadlines_across_new_year(db, priority, hours):
    ticket = read(db, add(db, priority))
    due = datetime.fromisoformat(START) + timedelta(hours=hours)
    assert ticket["due_at"] == due.isoformat(" ")
    assert ticket["resolved_at"] is None


@pytest.mark.parametrize("status", ["Open", "In Progress"])
@pytest.mark.parametrize("seconds, label", [
    (3601, "On Track"), (3600, "Due Soon"), (0, "Due Soon"), (-1, "Overdue")
])
def test_warning_boundary(backend, status, seconds, label):
    ticket = dict(status=status, due_at=NOW + timedelta(seconds=seconds))
    result = backend.ticket_sla(ticket, NOW)
    assert result["remaining_seconds"] == seconds
    assert result["status"] == label


@pytest.mark.parametrize("delay, label", [
    (-1, "Met SLA"), (0, "Met SLA"), (1, "Breached SLA")
])
def test_resolution_boundary(backend, delay, label):
    row = dict(status="Resolved", created_at=NOW-timedelta(hours=4),
               due_at=NOW, resolved_at=NOW+timedelta(seconds=delay))
    result = backend.ticket_sla(row, NOW+timedelta(days=7))
    assert result["status"] == label
    assert result["remaining_seconds"] is None
    assert result["resolution_seconds"] == 14400 + delay


def test_perth_midnight(backend):
    result = backend.ticket_sla(dict(status="Open", due_at="2026-12-31 16:00:00"), NOW)
    assert result["due_local"] == datetime(2027, 1, 1).strftime(
        "%d %b %Y, %H:%M AWST"
    )
    assert result["remaining_seconds"] == 0


def test_priority_and_reopening(db):
    key = add(db, "Low")
    db.execute("UPDATE tickets SET priority='High' WHERE id=?", (key,))
    assert read(db, key)["due_at"] == "2027-01-01 04:00:00"
    db.execute("UPDATE tickets SET status='Resolved' WHERE id=?", (key,))
    done = read(db, key)["resolved_at"]
    assert done is not None
    db.execute("UPDATE tickets SET priority='Critical' WHERE id=?", (key,))
    assert read(db, key)["due_at"] == "2027-01-01 04:00:00"
    assert read(db, key)["resolved_at"] == done
    db.execute("UPDATE tickets SET status='Open' WHERE id=?", (key,))
    assert read(db, key)["due_at"] == "2027-01-01 00:00:00"
    assert read(db, key)["resolved_at"] is None


def test_upgrade_day9_twice(backend):
    with closing(database.get_connection()) as conn:
        conn.executescript("""
            CREATE TABLE tickets(id INTEGER PRIMARY KEY, title TEXT, description TEXT,
                user_id INTEGER, assigned_to INTEGER, priority TEXT, status TEXT, created_at TEXT);
            INSERT INTO tickets VALUES
                (1,'A','old',1,NULL,'Low','Open','2026-12-31 20:00:00'),
                (2,'B','old',1,NULL,'High','Resolved','2026-12-31 20:00:00');
        """)
    database.init_db()
    database.init_db()
    with closing(database.get_connection()) as conn:
        assert read(conn, 1)["due_at"] == "2027-01-03 20:00:00"
        old = read(conn, 2)
        assert old["title"] == "B"
        assert old["resolved_at"] is None and old["due_at"] is None
        assert backend.ticket_sla(old, NOW)["status"] == "Unknown"


def test_no_graded_results(backend):
    rows = [dict(status="Resolved", due_at=NOW, resolved_at=None),
            dict(status="Open", due_at="invalid")]
    result = backend.sla_summary(rows, NOW)
    assert result["graded"] == 0
    assert result["counts"]["Unknown"] == 2
    assert result["compliance"] is None


def test_compliance_rounding(backend):
    rows = [dict(status="Resolved", due_at=NOW, resolved_at=NOW+timedelta(seconds=n))
            for n in (-1, 0, 1)]
    rows.extend([dict(status="Open", due_at=NOW), dict(status="Resolved")])
    result = backend.sla_summary(rows, NOW)
    assert result["graded"] == 3
    assert result["compliance"] == 66.7


@pytest.mark.parametrize("uid, graded, percent", [
    (1, 2, 50.0), (2, 1, 100.0), (3, 1, 0.0), (4, 0, None)
])
def test_dashboard_visibility_before_filters(db, backend, uid, graded, percent):
    from flask import template_rendered

    first = add(db, creator=2, staff=None)
    second = add(db, creator=1, staff=3)
    for key, delta in [(first, "+0 seconds"), (second, "+1 second")]:
        db.execute("UPDATE tickets SET status='Resolved' WHERE id=?", (key,))
        # Seed deterministic history after the status trigger stamps the current time.
        db.execute("UPDATE tickets SET resolved_at=datetime(due_at, ?) WHERE id=?",
                   (delta, key))
    db.commit()
    client = backend.app.test_client()
    with client.session_transaction() as session:
        session["user_id"] = uid
    captured = {}

    def record(sender, template, context, **extra):
        captured.update(context)

    with template_rendered.connected_to(record, backend.app):
        response = client.get("/?priority=Low")
    assert response.status_code == 200
    assert not captured["tickets"]
    stats = captured["sla_stats"]
    assert stats["graded"] == graded
    assert stats["compliance"] == percent
