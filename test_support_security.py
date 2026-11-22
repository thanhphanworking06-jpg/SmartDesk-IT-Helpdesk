"""Isolated permission tests for SmartDesk IT Support accounts."""
import sqlite3
import pytest
import app as app_module


@pytest.fixture
def support_security_env(tmp_path, monkeypatch):
    """Create a fresh test database; never write to the real helpdesk.db."""
    db_path = tmp_path / "support_security_test.db"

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
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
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
                (2, 'Test User', 'User'),
                (3, 'Test Admin', 'Admin'),
                (4, 'IT Support Test', 'IT Support'),
                (5, 'Other IT Support', 'IT Support');
            INSERT INTO tickets (
                id, user_id, title, description, priority, status, assigned_to
            ) VALUES
                (14, 2, 'Security test ticket', 'Original description', 'Medium', 'Open', 4),
                (15, 2, 'Unassigned ticket', 'Other description', 'Low', 'Open', NULL),
                (16, 2, 'Other support ticket', 'Other description', 'High', 'Open', 5);
        """)
        connection.commit()
    finally:
        connection.close()

    # app.py imports get_connection directly; patch only that imported reference.
    monkeypatch.setattr(app_module, "get_connection", get_test_connection)
    monkeypatch.setitem(app_module.app.config, "TESTING", True)

    def client_for(user_id, role):
        client = app_module.app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["user_name"] = "IT Support Test"
            sess["role"] = role
        return client

    def ticket_state(ticket_id=14):
        connection = get_test_connection()
        try:
            row = connection.execute(
                "SELECT title, description, priority, status, assigned_to "
                "FROM tickets WHERE id = ?", (ticket_id,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            connection.close()

    return client_for, ticket_state


def test_support_cannot_assign_ticket(support_security_env):
    client_for, ticket_state = support_security_env
    before = ticket_state()
    response = client_for(4, "IT Support").post(
        "/tickets/14/assign", data={"assigned_to": ""}
    )
    assert response.status_code == 403
    assert ticket_state() == before


def test_support_cannot_edit_ticket_details(support_security_env):
    client_for, ticket_state = support_security_env
    before = ticket_state()
    response = client_for(4, "IT Support").post(
        "/ticket/14/edit",
        data={
            "title": "Unauthorized Change",
            "description": "Security test",
            "priority": "High",
            "status": "Resolved"
        }
    )
    assert response.status_code == 403
    assert ticket_state() == before


def test_support_cannot_delete_ticket(support_security_env):
    client_for, ticket_state = support_security_env
    before = ticket_state()
    response = client_for(4, "IT Support").post("/tickets/14/delete")
    assert response.status_code == 403
    assert ticket_state() == before


def test_assigned_support_can_update_status(support_security_env):
    client_for, ticket_state = support_security_env
    response = client_for(4, "IT Support").post(
        "/tickets/14/status", data={"status": "In Progress"}
    )
    assert response.status_code == 302
    assert ticket_state()["status"] == "In Progress"
    assert ticket_state()["assigned_to"] == 4


@pytest.mark.parametrize("ticket_id", [15, 16])
def test_support_cannot_update_unassigned_or_other_ticket(support_security_env, ticket_id):
    client_for, ticket_state = support_security_env
    before = ticket_state(ticket_id)
    response = client_for(4, "IT Support").post(
        f"/tickets/{ticket_id}/status", data={"status": "Resolved"}
    )
    assert response.status_code == 403
    assert ticket_state(ticket_id) == before
