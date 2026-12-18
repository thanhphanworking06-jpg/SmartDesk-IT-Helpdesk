import re
from contextlib import closing

import pytest
import database


# Define supported priority levels
LEVELS = ["Low", "Medium", "High", "Critical"]

FORM = {
    "title": "WiFi",
    "description": "Office offline"
}


# Create an isolated testing environment
@pytest.fixture
def client(tmp_path, monkeypatch):

    monkeypatch.setenv(
        "SMARTDESK_SECRET_KEY",
        "test-only"
    )

    monkeypatch.setattr(
        database,
        "DB_NAME",
        str(tmp_path / "priority.db")
    )

    import app

    monkeypatch.setitem(
        app.app.config,
        "TESTING",
        True
    )

    database.init_db()

    # Create a temporary test user
    with closing(database.get_connection()) as db, db:

        db.execute("""
            INSERT INTO users (id, name, email)
            VALUES (1, 'Alex', 'alex@example.test')
        """)

    browser = app.app.test_client()

    # Simulate an authenticated user
    with browser.session_transaction() as session:
        session["user_id"] = 1

    return browser


# Retrieve database values
def values(sql):

    with closing(database.get_connection()) as db:

        return [
            row[0] for row in db.execute(sql)
        ]


# Create a test ticket
def create(client, **fields):

    return client.post(
        "/tickets/new",
        data={**FORM, **fields}
    )


# Test all priority levels and default priority
@pytest.mark.parametrize("level", LEVELS + [None])
def test_create(client, level):

    fields = (
        {} if level is None
        else {"priority": level}
    )

    assert create(
        client,
        **fields
    ).status_code == 302

    assert values(
        "SELECT priority FROM tickets"
    ) == [level or "Medium"]


# Test invalid priority values
@pytest.mark.parametrize("level", [
    "",
    "Urgent",
    "critical"
])
def test_invalid_priority(client, level):

    assert create(
        client,
        priority=level
    ).status_code == 400

    assert values(
        "SELECT priority FROM tickets"
    ) == []

    assert create(
        client,
        priority="High"
    ).status_code == 302

    data = dict(
        FORM,
        priority=level,
        status="Open"
    )

    assert client.post(
        "/ticket/1/edit",
        data=data
    ).status_code == 400

    # Ensure invalid updates do not modify the ticket
    assert values(
        "SELECT priority FROM tickets"
    ) == ["High"]

    # Ensure invalid updates do not create activity logs
    assert values(
        "SELECT action FROM ticket_activities"
    ) == []


# Test editing a ticket to Critical priority
def test_edit_critical(client):

    assert create(
        client,
        priority="Low"
    ).status_code == 302

    data = dict(
        FORM,
        priority="Critical",
        status="Open"
    )

    # Submit twice to check duplicate activity prevention
    for _ in range(2):

        assert client.post(
            "/ticket/1/edit",
            data=data
        ).status_code == 302

    # Verify database update
    assert values(
        "SELECT priority FROM tickets"
    ) == ["Critical"]

    # Verify activity history
    assert values(
        "SELECT details FROM ticket_activities"
    ) == [
        "Priority changed from Low to Critical"
    ]

    # Verify saved priority on the edit page
    assert (
        'name="priority" value="Critical"'
        in client.get("/ticket/1/edit").text
    )

    # Verify Critical badge on ticket details
    assert (
        "priority-critical"
        in client.get("/tickets/1").text
    )


# Test dashboard priority sorting and filtering
@pytest.mark.parametrize("query, expected", [

    ({"sort": "priority_high"}, LEVELS[::-1]),

    ({"sort": "priority_low"}, LEVELS),

    *[
        ({"priority": level}, [level])
        for level in LEVELS
    ],

])
def test_dashboard_priority(client, query, expected):

    # Create tickets in an intentionally unsorted order
    for level in [
        "High",
        "Low",
        "Critical",
        "Medium"
    ]:

        assert create(
            client,
            priority=level
        ).status_code == 302

    # Request the dashboard
    page = client.get(
        "/",
        query_string=query
    )

    assert page.status_code == 200

    # Extract priority badges from the rendered HTML
    badges = re.findall(
        r'class="badge priority-[a-z]+"\s*>\s*(\w+)',
        page.text
    )

    # Verify the displayed priority order
    assert badges == expected