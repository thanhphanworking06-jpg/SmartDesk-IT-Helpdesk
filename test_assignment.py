"""Isolated tests for SmartDesk ticket assignment permissions and changes."""

import sqlite3

import pytest

import app as app_module


@pytest.fixture
def assignment_env(tmp_path, monkeypatch):
    """Create a temporary SQLite database; never modify helpdesk.db."""
    db_path = tmp_path / "assignment_test.db"

    def get_test_connection():
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    connection = get_test_connection()
    try:
        connection.executescript("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                role TEXT NOT NULL
            );
            CREATE TABLE tickets (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                assigned_to INTEGER,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (assigned_to) REFERENCES users(id)
            );
            CREATE TABLE ticket_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL
            );
            INSERT INTO users (id, name, role) VALUES
                (1, 'Test Admin', 'Admin'),
                (2, 'Test User', 'User'),
                (4, 'IT Support Test', 'IT Support'),
                (5, 'Second IT Support', 'IT Support');
            INSERT INTO tickets (id, user_id, assigned_to)
            VALUES (14, 2, NULL);
        """)
        connection.commit()
    finally:
        connection.close()

    # app.py imports get_connection directly, so patch that reference.
    monkeypatch.setattr(app_module, "get_connection", get_test_connection)
    monkeypatch.setitem(app_module.app.config, "TESTING", True)

    def client_for(user_id, role):
        client = app_module.app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["role"] = role
        return client

    return get_test_connection, client_for


def get_assignment(get_connection):
    connection = get_connection()
    try:
        ticket = connection.execute(
            "SELECT assigned_to FROM tickets WHERE id = ?", (14,)
        ).fetchone()
        assert ticket is not None
        return ticket["assigned_to"]
    finally:
        connection.close()


def test_admin_can_assign_ticket(assignment_env):
    get_connection, client_for = assignment_env
    response = client_for(1, "Admin").post(
        "/tickets/14/assign", data={"assigned_to": "4"}
    )
    assert response.status_code == 302
    assert get_assignment(get_connection) == 4


def test_regular_user_cannot_assign_ticket(assignment_env):
    get_connection, client_for = assignment_env
    admin_client = client_for(1, "Admin")
    admin_client.post("/tickets/14/assign", data={"assigned_to": "4"})
    response = client_for(2, "User").post(
        "/tickets/14/assign", data={"assigned_to": ""}
    )
    assert response.status_code == 403
    assert get_assignment(get_connection) == 4


def test_admin_can_unassign_ticket(assignment_env):
    get_connection, client_for = assignment_env
    admin_client = client_for(1, "Admin")
    admin_client.post("/tickets/14/assign", data={"assigned_to": "4"})
    response = admin_client.post(
        "/tickets/14/assign", data={"assigned_to": ""}
    )
    assert response.status_code == 302
    assert get_assignment(get_connection) is None


def test_admin_can_reassign_ticket(assignment_env):
    get_connection, client_for = assignment_env
    admin_client = client_for(1, "Admin")
    admin_client.post("/tickets/14/assign", data={"assigned_to": "4"})
    response = admin_client.post(
        "/tickets/14/assign", data={"assigned_to": "5"}
    )
    assert response.status_code == 302
    assert get_assignment(get_connection) == 5
