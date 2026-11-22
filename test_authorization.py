"""Isolated authorization tests for SmartDesk ticket deletion."""
import sqlite3
import pytest
import app as app_module


@pytest.fixture
def authorization_env(tmp_path, monkeypatch):
    """Create a fresh SQLite database for each test; protect helpdesk.db."""
    db_path = tmp_path / "authorization_test.db"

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
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            INSERT INTO users (id, name, role) VALUES
                (2, 'Test User', 'User'),
                (3, 'Test Admin', 'Admin'),
                (5, 'Other User', 'User');
            INSERT INTO tickets (id, user_id) VALUES
                (8, 2),
                (13, 5);
        """)
        connection.commit()
    finally:
        connection.close()

    # app.py imports get_connection directly; patch that reference.
    monkeypatch.setattr(app_module, "get_connection", get_test_connection)
    monkeypatch.setitem(app_module.app.config, "TESTING", True)

    def client_for(user_id, role):
        client = app_module.app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["user_name"] = "Test Account"
            sess["role"] = role
        return client

    def ticket_exists(ticket_id):
        connection = get_test_connection()
        try:
            return connection.execute(
                "SELECT id FROM tickets WHERE id = ?", (ticket_id,)
            ).fetchone() is not None
        finally:
            connection.close()

    return client_for, ticket_exists


def test_regular_user_cannot_delete_another_users_ticket(authorization_env):
    client_for, ticket_exists = authorization_env
    response = client_for(2, "User").post("/tickets/13/delete")
    assert response.status_code == 403
    assert ticket_exists(13)


def test_regular_user_can_delete_own_ticket(authorization_env):
    client_for, ticket_exists = authorization_env
    response = client_for(2, "User").post("/tickets/8/delete")
    assert response.status_code == 302
    assert not ticket_exists(8)
    assert ticket_exists(13)


def test_admin_can_delete_another_users_ticket(authorization_env):
    client_for, ticket_exists = authorization_env
    response = client_for(3, "Admin").post("/tickets/13/delete")
    assert response.status_code == 302
    assert not ticket_exists(13)


def test_delete_nonexistent_ticket_returns_404(authorization_env):
    client_for, ticket_exists = authorization_env
    response = client_for(3, "Admin").post("/tickets/999/delete")
    assert response.status_code == 404
    assert ticket_exists(8)
    assert ticket_exists(13)
