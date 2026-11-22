"""Isolated pytest tests for SmartDesk ticket comment permissions and validation."""
import sqlite3
import pytest
import app as app_module


@pytest.fixture
def comment_env(tmp_path, monkeypatch):
    """Use a fresh SQLite database for each test; never touch helpdesk.db."""
    db_path = tmp_path / "comments_test.db"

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
                email TEXT NOT NULL,
                role TEXT NOT NULL
            );
            CREATE TABLE tickets (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                assigned_to INTEGER,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (assigned_to) REFERENCES users(id)
            );
            CREATE TABLE comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                FOREIGN KEY (ticket_id) REFERENCES tickets(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            INSERT INTO users (id, name, email, role) VALUES
                (2, 'Test User', 'user@test.com', 'User'),
                (3, 'Test Admin', 'admin@test.com', 'Admin'),
                (4, 'IT Support Test', 'support@test.com', 'IT Support'),
                (5, 'Other User', 'other@test.com', 'User'),
                (6, 'Other Support', 'other-support@test.com', 'IT Support');
            INSERT INTO tickets (id, user_id, assigned_to) VALUES
                (8, 2, NULL),
                (13, 5, NULL),
                (14, 5, 4);
        """)
        connection.commit()
    finally:
        connection.close()

    # app.py imports get_connection directly from database.py.
    monkeypatch.setattr(app_module, "get_connection", get_test_connection)
    monkeypatch.setitem(app_module.app.config, "TESTING", True)

    def client_for(user_id, role):
        client = app_module.app.test_client()
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["role"] = role
        return client

    def comments_for(ticket_id):
        connection = get_test_connection()
        try:
            return connection.execute(
                "SELECT user_id, content FROM comments WHERE ticket_id = ? ORDER BY id",
                (ticket_id,)
            ).fetchall()
        finally:
            connection.close()

    return client_for, comments_for


def test_assigned_support_can_comment(comment_env):
    client_for, comments_for = comment_env
    content = "Day 6 test: Investigating this ticket."
    response = client_for(4, "IT Support").post(
        "/tickets/14/comments", data={"content": content}
    )
    assert response.status_code == 302
    assert [(row["user_id"], row["content"]) for row in comments_for(14)] == [(4, content)]


def test_support_cannot_comment_on_unassigned_ticket(comment_env):
    client_for, comments_for = comment_env
    response = client_for(4, "IT Support").post(
        "/tickets/13/comments", data={"content": "Unauthorized comment"}
    )
    assert response.status_code == 403
    assert len(comments_for(13)) == 0


def test_other_support_cannot_comment_on_someone_elses_assignment(comment_env):
    client_for, comments_for = comment_env
    response = client_for(6, "IT Support").post(
        "/tickets/14/comments", data={"content": "Unauthorized comment"}
    )
    assert response.status_code == 403
    assert len(comments_for(14)) == 0


@pytest.mark.parametrize("invalid_content", ["   ", "A" * 2001])
def test_invalid_comments_are_rejected(comment_env, invalid_content):
    client_for, comments_for = comment_env
    response = client_for(4, "IT Support").post(
        "/tickets/14/comments", data={"content": invalid_content}
    )
    assert response.status_code == 400
    assert len(comments_for(14)) == 0


def test_regular_user_can_comment_on_own_ticket(comment_env):
    client_for, comments_for = comment_env
    response = client_for(2, "User").post(
        "/tickets/8/comments", data={"content": "User permission test comment"}
    )
    assert response.status_code == 302
    assert len(comments_for(8)) == 1
    assert comments_for(8)[0]["user_id"] == 2


def test_regular_user_cannot_comment_on_another_users_ticket(comment_env):
    client_for, comments_for = comment_env
    response = client_for(2, "User").post(
        "/tickets/13/comments", data={"content": "Unauthorized regular user comment"}
    )
    assert response.status_code == 403
    assert len(comments_for(13)) == 0


@pytest.mark.parametrize("ticket_id", [8, 14])
def test_admin_can_comment_on_other_users_tickets(comment_env, ticket_id):
    client_for, comments_for = comment_env
    content = f"Admin permission test for ticket {ticket_id}"
    response = client_for(3, "Admin").post(
        f"/tickets/{ticket_id}/comments", data={"content": content}
    )
    assert response.status_code == 302
    assert [(row["user_id"], row["content"]) for row in comments_for(ticket_id)] == [(3, content)]
