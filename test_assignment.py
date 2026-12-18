from contextlib import closing

import pytest
import database


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("SMARTDESK_SECRET_KEY", "test-only")
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "test.db"))

    import app

    monkeypatch.setitem(app.app.config, "TESTING", True)

    database.init_db()

    with closing(database.get_connection()) as db, db:
        db.executescript("""
            INSERT INTO users (id, name, email, role) VALUES
                (1, 'Admin', 'a@example.test', 'Admin'),
                (2, 'User', 'u@example.test', 'User'),
                (4, 'Alex', 'x@example.test', 'IT Support'),
                (5, 'Sam', 's@example.test', 'IT Support');

            INSERT INTO tickets
                (id, title, description, user_id, assigned_to, status)
            VALUES
                (14, 'WiFi', 'Office', 2, NULL, 'Open'),
                (15, 'VPN', 'Home', 1, 4, 'Open'),
                (16, 'Printer', 'Office', 2, 4, 'In Progress'),
                (17, 'Email', 'Home', 1, 4, 'Resolved');
        """)

    def client(uid):
        browser = app.app.test_client()

        with browser.session_transaction() as session:
            session["user_id"] = uid

        return browser

    return app, client


# Submit a ticket assignment request
def assign(client, value):
    return client.post(
        "/tickets/14/assign",
        data={"assigned_to": value}
    )


# Retrieve the current ticket assignment
def assignee():
    with closing(database.get_connection()) as db:
        return db.execute(
            "SELECT assigned_to FROM tickets WHERE id = 14"
        ).fetchone()[0]


# Test assignment, reassignment and unassignment
@pytest.mark.parametrize("value, expected", [
    ("4", 4),
    ("5", 5),
    ("", None)
])
def test_assignment_changes(env, value, expected):
    _, client = env

    admin = client(1)

    assert assign(admin, "4").status_code == 302
    assert assignee() == 4

    assert assign(admin, value).status_code == 302
    assert assignee() == expected

    # Verify activity history
    with closing(database.get_connection()) as db:
        actions = [
            row[0] for row in db.execute(
                """
                SELECT action
                FROM ticket_activities
                WHERE ticket_id = 14
                ORDER BY id
                """
            )
        ]

    assert actions == ["assigned"] + {
        "4": [],
        "5": ["reassigned"],
        "": ["unassigned"]
    }[value]


# Test assignment permissions
@pytest.mark.parametrize("uid", [2, 4, 5])
def test_only_admin_can_unassign(env, uid):
    _, client = env

    assert assign(client(1), "4").status_code == 302
    assert assign(client(uid), "").status_code == 403
    assert assignee() == 4


# Test invalid assignment values
@pytest.mark.parametrize("value", [
    "1",
    "2",
    "999",
    "abc",
    "0",
    "-1"
])
def test_invalid_assignment(env, value):
    _, client = env

    assert assign(client(1), value).status_code == 400
    assert assignee() is None


# Test dashboard filters and role-based visibility
@pytest.mark.parametrize("uid, selected, ids", [
    (1, "unassigned", [14]),
    (1, "4", [17, 16, 15]),
    (1, "5", []),
    (2, "4", [16, 14]),
    (4, "unassigned", [17, 16, 15]),
    (5, "4", []),
])
def test_dashboard(env, monkeypatch, uid, selected, ids):
    app, client = env

    context = {}

    def capture(template, **values):
        context.update(values)
        return "OK"

    monkeypatch.setattr(
        app,
        "render_template",
        capture
    )

    response = client(uid).get(
        "/",
        query_string={"assigned_to": selected}
    )

    assert response.status_code == 200

    assert [
        ticket["id"] for ticket in context["tickets"]
    ] == ids

    workload = context["support_workload"]

    # Admin workload statistics
    if uid == 1:

        assert context["stats"]["total"] == 4

        assert {
            row["id"]: (
                row["open"],
                row["in_progress"],
                row["resolved"],
                row["active"]
            )
            for row in workload
        } == {
            4: (1, 1, 1, 2),
            5: (0, 0, 0, 0)
        }

    # Other roles cannot access workload statistics
    else:

        assert workload == []
        assert context["assigned_to_filter"] == ""