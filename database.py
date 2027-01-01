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


def _install_notifications(connection):
    """Queue new events in the same transaction as the ticket change.

    This step never connects to an email service. No existing tickets are
    replayed. Deleting a ticket also removes its local notification records.
    """
    connection.execute("""
        CREATE TABLE IF NOT EXISTS email_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
            recipient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            event_type TEXT NOT NULL CHECK (event_type IN (
                'ticket_created', 'ticket_assigned', 'status_changed',
                'ticket_resolved', 'new_comment', 'sla_due_soon', 'sla_overdue'
            )),
            event_key TEXT NOT NULL CHECK (length(event_key) > 0),
            status_snapshot TEXT,
            delivery_status TEXT NOT NULL DEFAULT 'pending' CHECK (
                delivery_status IN ('pending', 'sending', 'sent', 'failed', 'cancelled')
            ),
            attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_attempt_at TIMESTAMP,
            sent_at TIMESTAMP,
            last_error TEXT,
            UNIQUE (ticket_id, event_type, event_key, recipient_id)
        )
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_email_queue
        ON email_notifications(delivery_status, id)
    """)
    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_email_recipient
        ON email_notifications(recipient_id, id)
    """)

    # Only triggers owned by this module are replaced during initialization.
    for name in ("created", "assigned", "status", "comment"):
        connection.execute(f"DROP TRIGGER IF EXISTS smartdesk_email_{name}")

    connection.execute("""
        CREATE TRIGGER smartdesk_email_created AFTER INSERT ON tickets
        BEGIN
            INSERT INTO email_notifications
                (ticket_id, recipient_id, event_type, event_key, status_snapshot)
            VALUES (NEW.id, NEW.user_id, 'ticket_created', 'created', NEW.status);

            INSERT INTO email_notifications
                (ticket_id, recipient_id, event_type, event_key)
            SELECT NEW.id, NEW.assigned_to, 'ticket_assigned', 'initial'
            WHERE NEW.assigned_to IS NOT NULL;
        END
    """)

    # Distinguish a real A -> B -> A reassignment from a repeated save of A.
    connection.execute("""
        CREATE TRIGGER smartdesk_email_assigned AFTER UPDATE OF assigned_to ON tickets
        WHEN NEW.assigned_to IS NOT OLD.assigned_to
        BEGIN
            UPDATE email_notifications SET delivery_status = 'cancelled'
            WHERE ticket_id = NEW.id AND delivery_status IN ('pending', 'failed')
              AND event_type IN ('ticket_assigned', 'sla_due_soon', 'sla_overdue')
              AND recipient_id = OLD.assigned_to;

            INSERT INTO email_notifications
                (ticket_id, recipient_id, event_type, event_key)
            SELECT NEW.id, NEW.assigned_to, 'ticket_assigned', hex(randomblob(16))
            WHERE NEW.assigned_to IS NOT NULL;
        END
    """)
    connection.execute("""
        CREATE TRIGGER smartdesk_email_status AFTER UPDATE OF status ON tickets
        WHEN NEW.status IS NOT OLD.status
        BEGIN
            UPDATE email_notifications SET delivery_status = 'cancelled'
            WHERE ticket_id = NEW.id AND delivery_status IN ('pending', 'failed')
              AND event_type IN ('sla_due_soon', 'sla_overdue')
              AND NEW.status = 'Resolved';

            INSERT INTO email_notifications
                (ticket_id, recipient_id, event_type, event_key, status_snapshot)
            VALUES (NEW.id, NEW.user_id,
                CASE WHEN NEW.status = 'Resolved' THEN 'ticket_resolved'
                     ELSE 'status_changed' END,
                hex(randomblob(16)), NEW.status);
        END
    """)

    # One recipient per account, excluding the author. Keep comment text out
    # of the queue. A sender must recheck current access before delivery.
    connection.execute("""
        CREATE TRIGGER smartdesk_email_comment AFTER INSERT ON comments
        BEGIN
            INSERT INTO email_notifications
                (ticket_id, recipient_id, event_type, event_key)
            SELECT NEW.ticket_id, u.id, 'new_comment', 'comment:' || NEW.id
            FROM tickets AS t
            JOIN users AS u ON u.id IN (t.user_id, t.assigned_to)
            WHERE t.id = NEW.ticket_id AND u.id <> NEW.user_id
            ON CONFLICT(ticket_id, event_type, event_key, recipient_id) DO NOTHING;
        END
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

        connection.execute("""
            CREATE TABLE IF NOT EXISTS ticket_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
                uploader INTEGER NOT NULL REFERENCES users(id),
                filename TEXT NOT NULL,
                mime TEXT NOT NULL,
                content BLOB NOT NULL CHECK(length(content) BETWEEN 1 AND 5242880),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_ticket_files ON ticket_files(ticket_id)
        """)
        _install_sla(connection)
        _install_notifications(connection)
        connection.commit()
        print("SmartDesk database initialized successfully.")
    except sqlite3.Error:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    init_db()
