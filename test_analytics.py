"""Day 12: reporting across Perth calendar dates and access levels."""
import csv
from contextlib import closing
from datetime import datetime, timezone
from io import StringIO

import pytest
from flask import template_rendered

import database


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("SMARTDESK_SECRET_KEY", "temporary-tests-only")
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "report.db"))
    import app

    class FixedTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2027, 1, 7, 8, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(app, "datetime", FixedTime)
    monkeypatch.setitem(app.app.config, "TESTING", True)
    database.init_db()
    with closing(database.get_connection()) as db:
        db.executescript("""
            INSERT INTO users (id,name,email,role) VALUES
                (1,'Admin','a@example.test','Admin'), (2,'U','u@example.test','User'),
                (3,'Staff','s@example.test','IT Support'),(4,'Idle','i@example.test','IT Support');
            INSERT INTO tickets (title,description,user_id,assigned_to,priority,created_at) VALUES
                ('VPN','private',2,NULL,'High','2026-12-31 15:59:59'),
                ('=1+1','private',2,3,'Critical','2026-12-31 16:00:00'),
                ('WiFi','private',2,3,'Low','2027-01-02 10:00:00'),
                ('Mouse','private',2,NULL,'Medium','2027-01-07 01:00:00'),
                ('Old','private',2,3,'Medium','2027-01-03 01:00:00');
            UPDATE tickets SET status='Resolved' WHERE id IN (2,3,5);
            UPDATE tickets SET resolved_at=due_at WHERE id=2;
            UPDATE tickets SET resolved_at=datetime(due_at,'+2 hours') WHERE id=3;
            UPDATE tickets SET resolved_at=NULL, due_at=NULL WHERE id=5;
        """)
        client = app.app.test_client()
        with client.session_transaction() as session:
            session['user_id'] = 1
        context = {}

        def capture(sender, template, context=None, **extra):
            captured.update(context)

        captured = context
        with template_rendered.connected_to(capture, app.app):
            yield client, db, captured


@pytest.mark.parametrize("path", ["/analytics", "/analytics/export.csv"])
@pytest.mark.parametrize("uid,code", [(None,302),(2,403),(3,403)])
def test_access(env, path, uid, code):
    client, _, _ = env
    with client.session_transaction() as session:
        session.clear()
        if uid:
            session.update(user_id=uid, role="Admin")
    assert client.get(path).status_code == code


@pytest.mark.parametrize("period,total", [("7",4),("30",5),("90",5),("all",5)])
def test_period_and_export(env, period, total):
    client, _, ctx = env
    assert client.get("/analytics?period="+period).status_code == 200
    response = client.get("/analytics/export.csv?period="+period)
    assert response.status_code == 200 and "no-store" in response.headers["Cache-Control"]
    rows = list(csv.DictReader(StringIO(response.data.decode("utf-8-sig"))))
    assert len(rows) == ctx["stats"]["total"] == total
    assert sum(b["count"] for b in ctx["bars"]) == total
    assert sum(p[1] for p in ctx["priority"]) == total
    assert sum(t["total"] for t in ctx["team"]) == total
    assert "private" not in response.text and "@example.test" not in response.text
    critical = next(r for r in rows if r["Ticket ID"] == "2")
    assert critical["Title"] == "'=1+1"
    assert critical["Created (AWST)"] == "2027-01-01 00:00:00"
    assert critical["SLA result"] == "Met SLA"


def test_summary(env):
    client, _, ctx = env
    client.get("/analytics")
    stats = ctx["stats"]
    assert stats["active"] == 2 and stats["overdue"] == 1
    assert stats["resolved"] == 3 and stats["assessed"] == 2
    assert stats["compliance"] == "50.0%" and stats["average"] == "39h 00m"
    assert any(t["uid"] == 4 and t["total"] == 0 for t in ctx["team"])
    assert next(t for t in ctx["team"] if t["uid"] is None)["active"] == 2


def test_empty(env):
    client, db, ctx = env
    db.execute("DELETE FROM tickets")
    db.commit()
    assert "No tickets created" in client.get("/analytics").text
    assert ctx["stats"]["compliance"] is None
    assert ctx["stats"]["average"] is None
    assert len(client.get("/analytics/export.csv").text.splitlines()) == 1


@pytest.mark.parametrize("path", ["/analytics", "/analytics/export.csv"])
def test_bad_period(env, path):
    assert env[0].get(path+"?period=invalid").status_code == 400
