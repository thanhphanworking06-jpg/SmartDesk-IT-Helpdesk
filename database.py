"""SQLite database connection, schema creation, and safe migrations for SmartDesk."""

import sqlite3

# Keep this filename unchanged for compatibility with the existing application.
DB_NAME = "helpdesk.db"


def get_connection():
    """Return a SQLite connection with named columns and foreign keys enabled."""
    connection = sqlite3.connect(DB_NAME)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _get_columns(connection, table_name):
    """Read existing column names for a known application table."""
    return {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table_name})")
    }


def _install_sla(connection):
    """Store UTC timestamps. Targets are elapsed hours, including weekends."""
    columns = _get_columns(connection, "tickets")
    for field in ("due_at", "resolved_at"):
        if field not in columns:
            connection.execute(f"ALTER TABLE tickets ADD COLUMN {field} TIMESTAMP")

    # Use the creation time as the anchor even after a priority change.
    deadline = """datetime(created_at, CASE priority
        WHEN 'Critical' THEN '+4 hours'
        WHEN 'High' THEN '+8 hours'
        WHEN 'Medium' THEN '+24 hours'
        WHEN 'Low' THEN '+72 hours'
    END)"""

    # Do not invent a resolution time or grade previously resolved tickets.
    if "due_at" not in columns:
        connection.execute(f"""
            UPDATE tickets SET due_at = {deadline}
            WHERE status IN ('Open', 'In Progress') AND due_at IS NULL
        """)

    # Reinstall only our own triggers to pick up changes to the targets.
    connection.execute("DROP TRIGGER IF EXISTS smartdesk_sla_insert")
    connection.execute("DROP TRIGGER IF EXISTS smartdesk_sla_update")
    connection.execute(f"""
        CREATE TRIGGER smartdesk_sla_insert AFTER INSERT ON tickets
        BEGIN
            UPDATE tickets
            SET due_at = {deadline},
                resolved_at = CASE WHEN NEW.status = 'Resolved'
                                   THEN COALESCE(NEW.resolved_at, CURRENT_TIMESTAMP) END
            WHERE id = NEW.id;
        END
    """)
    connection.execute(f"""
        CREATE TRIGGER smartdesk_sla_update AFTER UPDATE OF priority, status ON tickets
        WHEN NEW.status IS NOT OLD.status OR NEW.priority IS NOT OLD.priority
        BEGIN
            UPDATE tickets
            SET due_at = CASE
                    WHEN OLD.status = 'Resolved' AND NEW.status = 'Resolved' THEN OLD.due_at
                    WHEN OLD.status = 'Resolved' OR NEW.priority IS NOT OLD.priority OR OLD.due_at IS NULL THEN {deadline}
                    ELSE OLD.due_at END,
                resolved_at = CASE
                    WHEN NEW.status <> 'Resolved' THEN NULL
                    WHEN OLD.status = 'Resolved' THEN OLD.resolved_at
                    ELSE CURRENT_TIMESTAMP END
            WHERE id = NEW.id;
        END
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_tickets_due_at ON tickets(due_at)
        WHERE status IN ('Open', 'In Progress')
    """)


def init_db():
    """Create missing tables and apply backward-compatible schema migrations.

    Existing users, tickets, comments, and activities are preserved.
    """
    connection = get_connection()
    try:
        # Include schema changes in the rollback if any migration fails.
        connection.execute("BEGIN IMMEDIATE")

        # Users and authentication roles.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT,
                role TEXT NOT NULL DEFAULT 'User'
            )
        """)
        user_columns = _get_columns(connection, "users")
        if "password_hash" not in user_columns:
            connection.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
        if "role" not in user_columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'User'"
            )

        # Tickets can optionally be assigned to an IT Support user.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open',
                priority TEXT NOT NULL DEFAULT 'Medium',
                user_id INTEGER NOT NULL,
                assigned_to INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (assigned_to) REFERENCES users(id)
            )
        """)
        if "assigned_to" not in _get_columns(connection, "tickets"):
            connection.execute(
                "ALTER TABLE tickets ADD COLUMN assigned_to INTEGER REFERENCES users(id)"
            )

        # Day 9: priority is already TEXT, so Critical needs no table rebuild.
        # Cover the dashboard's per-technician status counts, including idle staff.
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_tickets_assignee_status
            ON tickets(assigned_to, status)
        """)

        # Comments are deleted automatically when their ticket is deleted.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Activity history records ticket actions and status changes.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS ticket_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Indexes for dashboard filters, assignments, and ticket history.
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_tickets_user_id
            ON tickets(user_id)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_comments_ticket_id
            ON comments(ticket_id)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_activities_ticket_id
            ON ticket_activities(ticket_id)
        """)

        _install_sla(connection)
        connection.commit()
        print("SmartDesk database initialized successfully.")
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    init_db()
