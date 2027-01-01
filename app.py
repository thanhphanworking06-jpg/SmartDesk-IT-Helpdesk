# Import Flask
from flask import Flask, render_template, request, redirect, url_for, session, abort

# Import password security functions
from werkzeug.security import generate_password_hash, check_password_hash

# Import other libraries
import sqlite3
import os
# Load SmartDesk settings before reading configuration.
from pathlib import Path as _SmartDeskPath
from dotenv import load_dotenv as _load_smartdesk_env

_load_smartdesk_env(_SmartDeskPath(__file__).with_name(".env"), override=False, interpolate=False)
from functools import wraps
from contextlib import closing
from email_service import EVENTS, build_message
from reporting import report
import attachments
from datetime import datetime, timedelta, timezone

# Import database functions
from database import get_connection, init_db

# Create Flask application
app = Flask(__name__)

PRIORITIES = ("Low", "Medium", "High", "Critical")
app.jinja_env.globals["priorities"] = PRIORITIES

# Configure secret key for user sessions
app.config["SECRET_KEY"] = os.environ.get("SMARTDESK_SECRET_KEY")

if not app.config["SECRET_KEY"]:
    raise RuntimeError("SMARTDESK_SECRET_KEY is not configured")

# Require users to log in before accessing protected pages
def login_required(view_function):

    @wraps(view_function)
    def wrapper(*args, **kwargs):

        # Check whether a user is logged in
        if "user_id" not in session:
            return redirect(url_for("login"))

        # Check whether the user still exists in the database
        connection = get_connection()

        try:
            user = connection.execute(
                "SELECT id FROM users WHERE id = ?",
                (session["user_id"],)
            ).fetchone()
        finally:
            connection.close()

        # Clear invalid sessions
        if user is None:
            session.clear()
            return redirect(url_for("login"))

        # Continue to the requested page
        return view_function(*args, **kwargs)

    return wrapper

attachments.install(app, login_required)

# SQLite CURRENT_TIMESTAMP is UTC with second precision.
SLA_WARNING_SECONDS = 3600
PERTH = timezone(timedelta(hours=8), "AWST")


def _utc_time(value):
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            return stamp.replace(tzinfo=timezone.utc)
        return stamp.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


def ticket_sla(ticket, now):
    """Evaluate a ticket at a single UTC instant. Missing history stays ungraded."""
    data = dict(ticket)
    due = _utc_time(data.get("due_at"))
    done = _utc_time(data.get("resolved_at"))
    start = _utc_time(data.get("created_at"))
    result = {
        "status": "Unknown", "remaining_seconds": None, "resolution_seconds": None,
        "due_iso": due.isoformat() if due else None,
        "due_local": due.astimezone(PERTH).strftime("%d %b %Y, %H:%M AWST") if due else None,
        "resolved_local": None,
    }
    if data["status"] == "Resolved":
        if not done or (start and done < start):
            return result
        result["resolved_local"] = done.astimezone(PERTH).strftime("%d %b %Y, %H:%M AWST")
        if start:
            result["resolution_seconds"] = int((done - start).total_seconds())
        if due:
            result["status"] = "Met SLA" if done <= due else "Breached SLA"
    elif due and data["status"] in ("Open", "In Progress"):
        seconds = int((due - now).total_seconds())
        result["remaining_seconds"] = seconds
        if now > due:
            result["status"] = "Overdue"
        elif seconds <= SLA_WARNING_SECONDS:
            result["status"] = "Due Soon"
        else:
            result["status"] = "On Track"
    return result


def sla_summary(rows, now):
    """Count only tickets visible to the current account, before list filters."""
    counts = {label: 0 for label in (
        "On Track", "Due Soon", "Overdue", "Met SLA", "Breached SLA", "Unknown"
    )}
    for row in rows:
        counts[ticket_sla(row, now)["status"]] += 1
    graded = counts["Met SLA"] + counts["Breached SLA"]
    return {
        "counts": counts,
        "graded": graded,
        "compliance": round(100 * counts["Met SLA"] / graded, 1) if graded else None,
    }


def with_sla(row, now):
    ticket = dict(row)
    ticket["sla"] = ticket_sla(ticket, now)
    return ticket


def get_support_workload(connection):
    """Count all tickets per technician, including staff with no assignments."""
    return connection.execute("""
        SELECT u.id, u.name,
               COUNT(CASE WHEN t.status = 'Open' THEN 1 END) AS open,
               COUNT(CASE WHEN t.status = 'In Progress' THEN 1 END) AS in_progress,
               COUNT(CASE WHEN t.status = 'Resolved' THEN 1 END) AS resolved,
               COUNT(CASE WHEN t.status IN ('Open', 'In Progress') THEN 1 END) AS active
        FROM users AS u
        LEFT JOIN tickets AS t ON t.assigned_to = u.id
        WHERE u.role = 'IT Support'
        GROUP BY u.id, u.name
        ORDER BY u.name COLLATE NOCASE, u.id
    """).fetchall()


# Display the ticket dashboard
@app.route("/")
@login_required
def home():

    # Get the logged-in user's ID
    user_id = session["user_id"]

    # Get the search keyword from the URL
    search = request.args.get("search", "").strip()

    # Get the selected filters from the URL
    status_filter = request.args.get("status", "").strip()
    priority_filter = request.args.get("priority", "").strip()

    # Get the selected sorting option
    sort_by = request.args.get("sort", "newest").strip()

    # Safe sorting expressions use explicit ticket table aliases
    sort_options = {
        "newest": "t.id DESC",
        "oldest": "t.id ASC",
        "priority_high": "CASE t.priority WHEN 'Critical' THEN 0 WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 WHEN 'Low' THEN 3 ELSE 4 END, t.id DESC",
        "priority_low": "CASE t.priority WHEN 'Low' THEN 1 WHEN 'Medium' THEN 2 WHEN 'High' THEN 3 WHEN 'Critical' THEN 4 ELSE 5 END, t.id DESC",
        "status": "t.status ASC, t.id DESC"
    }
    if sort_by not in sort_options:
        sort_by = "newest"
    if status_filter not in ("", "Open", "In Progress", "Resolved"):
        status_filter = ""
    if priority_filter not in PRIORITIES:
        priority_filter = ""

    connection = get_connection()
    try:
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if user is None:
            session.clear()
            return redirect(url_for("login"))

        current_role = user["role"]
        if current_role == "Admin":
            visibility_sql = "1 = 1"
            visibility_params = []
        elif current_role == "IT Support":
            visibility_sql = "t.assigned_to = ?"
            visibility_params = [user_id]
        else:
            visibility_sql = "t.user_id = ?"
            visibility_params = [user_id]

        # Keep global dashboard totals independent of the list filters.
        list_sql = visibility_sql
        list_params = visibility_params.copy()
        assigned_to_filter = ""
        support_workload = []
        if current_role == "Admin":
            support_workload = get_support_workload(connection)
            selected = request.args.get("assigned_to", "").strip()
            if selected == "unassigned":
                list_sql += " AND t.assigned_to IS NULL"
                assigned_to_filter = selected
            elif selected in {str(row["id"]) for row in support_workload}:
                list_sql += " AND t.assigned_to = ?"
                list_params.append(int(selected))
                assigned_to_filter = selected

        tickets = connection.execute(f"""
            SELECT t.*, creator.name AS created_by,
                   support.name AS assigned_to_name
            FROM tickets AS t
            JOIN users AS creator ON creator.id = t.user_id
            LEFT JOIN users AS support ON support.id = t.assigned_to
            WHERE {list_sql}
              AND (t.title LIKE ? OR t.description LIKE ?)
              AND (? = '' OR t.status = ?)
              AND (? = '' OR t.priority = ?)
            ORDER BY {sort_options[sort_by]}
        """, (*list_params, f"%{search}%", f"%{search}%",
              status_filter, status_filter, priority_filter, priority_filter)).fetchall()

        now = datetime.now(timezone.utc).replace(microsecond=0)
        tickets = [with_sla(row, now) for row in tickets]
        # Reuse the same visibility rule as the dashboard totals.
        sla_stats = sla_summary(connection.execute(f"""
            SELECT t.status, t.created_at, t.due_at, t.resolved_at
            FROM tickets AS t WHERE {visibility_sql}
        """, visibility_params), now)

        stats = connection.execute(f"""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN t.status = 'Open' THEN 1 ELSE 0 END) AS open,
                   SUM(CASE WHEN t.status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
                   SUM(CASE WHEN t.status = 'Resolved' THEN 1 ELSE 0 END) AS resolved
            FROM tickets AS t
            WHERE {visibility_sql}
        """, visibility_params).fetchone()
    finally:
        connection.close()

    return render_template(
        "index.html", tickets=tickets, search=search,
        status_filter=status_filter, priority_filter=priority_filter,
        assigned_to_filter=assigned_to_filter, support_workload=support_workload,
        sort_by=sort_by, stats=stats, sla_stats=sla_stats, current_role=current_role
    )

# Display and process the Create Ticket form
@app.route("/tickets/new", methods=["GET", "POST"])
@login_required
def create_ticket():

    # Check if the user submitted the form
    if request.method == "POST":

        # Get data from the HTML form
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        priority = request.form.get("priority", "Medium")

        # Validate the form data
        if not title or not description:
            return "Title and description are required.", 400

        if priority not in PRIORITIES:
            return "Invalid priority.", 400

        # Get the currently logged-in user's ID
        user_id = session["user_id"]

        # Connect to SQLite
        connection = get_connection()

        # Save the new ticket with its actual owner
        try:
            connection.execute("""
                INSERT INTO tickets
                (title, description, status, priority, user_id)
                VALUES (?, ?, ?, ?, ?)
            """, (title, description, "Open", priority, user_id))
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

        # Return to the dashboard
        return redirect(url_for("home"))

    # Show the form when using GET
    return render_template("create_ticket.html")

# Display details of a single ticket
@app.route("/tickets/<int:ticket_id>")
@login_required
def ticket_detail(ticket_id):
    user_id = session["user_id"]
    connection = get_connection()

    try:
        # Retrieve ticket details
        ticket = connection.execute("""
            SELECT t.*, creator.name AS created_by,
                   support.name AS assigned_to_name
            FROM tickets AS t
            JOIN users AS creator ON creator.id = t.user_id
            LEFT JOIN users AS support ON support.id = t.assigned_to
            WHERE t.id = ?
        """, (ticket_id,)).fetchone()

        if ticket is None:
            abort(404)

        # Retrieve current user's role
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

        if user is None:
            session.clear()
            return redirect(url_for("login"))

        current_role = user["role"]

        # Check ticket access permissions
        is_assigned_support = (
            current_role == "IT Support"
            and ticket["assigned_to"] == user_id
        )

        if (
            ticket["user_id"] != user_id
            and current_role != "Admin"
            and not is_assigned_support
        ):
            abort(403)

        files = attachments.list_files(connection, ticket_id)
        # Retrieve IT Support users for Admin assignment
        support_users = []

        if current_role == "Admin":
            support_users = connection.execute("""
                SELECT id, name
                FROM users
                WHERE role = 'IT Support'
                ORDER BY name ASC
            """).fetchall()

        # Day 6: Retrieve comments for this ticket
        comments = connection.execute("""
            SELECT
                c.id,
                c.content,
                c.created_at,
                c.user_id,
                u.name AS author_name,
                u.role AS author_role
            FROM comments AS c
            JOIN users AS u ON c.user_id = u.id
            WHERE c.ticket_id = ?
            ORDER BY c.created_at ASC, c.id ASC
        """, (ticket_id,)).fetchall()

        # Day 6: Retrieve activity history for this ticket
        activities = connection.execute("""
            SELECT
                a.id,
                a.action,
                a.details,
                a.created_at,
                u.name AS performed_by,
                u.role AS performer_role
            FROM ticket_activities AS a
            JOIN users AS u ON a.user_id = u.id
            WHERE a.ticket_id = ?
            ORDER BY a.created_at ASC, a.id ASC
        """, (ticket_id,)).fetchall()

    finally:
        connection.close()

    return render_template(
        "ticket_detail.html",
        ticket=with_sla(ticket, datetime.now(timezone.utc).replace(microsecond=0)),
        current_role=current_role,
        support_users=support_users,
        can_update_status=(
            current_role == "Admin" or is_assigned_support
        ),
        comments=comments,
        files=files,
        file_token=attachments.token(),
        activities=activities
    )

@app.route("/tickets/<int:ticket_id>/comments", methods=["POST"])
@login_required
def add_comment(ticket_id):
    user_id = session["user_id"]

    # Get and validate the submitted comment
    content = request.form.get("content", "").strip()

    if not content:
        abort(400)

    if len(content) > 2000:
        abort(400)

    connection = get_connection()

    try:
        # Get the current user's role
        user = connection.execute("""
            SELECT role
            FROM users
            WHERE id = ?
        """, (user_id,)).fetchone()

        if user is None:
            abort(403)

        # Get ticket ownership and assignment
        ticket = connection.execute("""
            SELECT id, user_id, assigned_to
            FROM tickets
            WHERE id = ?
        """, (ticket_id,)).fetchone()

        if ticket is None:
            abort(404)

        # Check whether the user can access this ticket
        is_owner = ticket["user_id"] == user_id
        is_admin = user["role"] == "Admin"
        is_assigned_support = (
            user["role"] == "IT Support"
            and ticket["assigned_to"] == user_id
        )

        if not (is_owner or is_admin or is_assigned_support):
            abort(403)

        # Save the comment
        connection.execute("""
            INSERT INTO comments (ticket_id, user_id, content)
            VALUES (?, ?, ?)
        """, (ticket_id, user_id, content))

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

    return redirect(url_for("ticket_detail", ticket_id=ticket_id))

# Update ticket status: only Admin or assigned IT Support
@app.route("/tickets/<int:ticket_id>/status", methods=["POST"])
@login_required
def update_ticket_status(ticket_id):
    user_id = session["user_id"]

    # Validate the requested status
    new_status = request.form.get("status", "").strip()

    if new_status not in ("Open", "In Progress", "Resolved"):
        abort(400)

    connection = get_connection()

    try:
        # Retrieve the current user's role
        user = connection.execute("""
            SELECT role
            FROM users
            WHERE id = ?
        """, (user_id,)).fetchone()

        # Retrieve the ticket's current status and assignment
        ticket = connection.execute("""
            SELECT id, status, assigned_to
            FROM tickets
            WHERE id = ?
        """, (ticket_id,)).fetchone()

        if ticket is None:
            abort(404)

        # Check permission to update ticket status
        is_admin = (
            user is not None
            and user["role"] == "Admin"
        )

        is_assigned_support = (
            user is not None
            and user["role"] == "IT Support"
            and ticket["assigned_to"] == user_id
        )

        if not (is_admin or is_assigned_support):
            abort(403)

        # Read the previous ticket status
        old_status = ticket["status"]

        # Only update when the status has changed
        if old_status != new_status:

            # Update ticket status
            connection.execute("""
                UPDATE tickets
                SET status = ?
                WHERE id = ?
            """, (new_status, ticket_id))

            # Prepare activity details
            action = "status_changed"
            details = (
                f"Status changed from {old_status} "
                f"to {new_status}"
            )

            # Record the status change
            connection.execute("""
                INSERT INTO ticket_activities (
                    ticket_id,
                    user_id,
                    action,
                    details
                )
                VALUES (?, ?, ?, ?)
            """, (
                ticket_id,
                user_id,
                action,
                details
            ))

            # Save both changes in one transaction
            connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

    return redirect(
        url_for("ticket_detail", ticket_id=ticket_id)
    )

@app.route("/tickets/<int:ticket_id>/assign", methods=["POST"])
@login_required
def assign_ticket(ticket_id):
    user_id = session["user_id"]
    connection = get_connection()

    try:
        # Verify that the current user is an Admin
        current_user = connection.execute("""
            SELECT role
            FROM users
            WHERE id = ?
        """, (user_id,)).fetchone()

        if current_user is None or current_user["role"] != "Admin":
            abort(403)

        # Retrieve the ticket and its current assignment
        ticket = connection.execute("""
            SELECT id, assigned_to
            FROM tickets
            WHERE id = ?
        """, (ticket_id,)).fetchone()

        if ticket is None:
            abort(404)

        previous_support_id = ticket["assigned_to"]

        # Read the selected IT Support user
        selected_user = request.form.get("assigned_to", "").strip()

        if selected_user == "":
            support_id = None
            support_name = None
        else:
            try:
                support_id = int(selected_user)
            except ValueError:
                abort(400, description="Invalid support user ID.")

            if support_id <= 0:
                abort(400, description="Invalid support user ID.")

            # Only IT Support users can receive assignments
            support_user = connection.execute("""
                SELECT id, name
                FROM users
                WHERE id = ? AND role = 'IT Support'
            """, (support_id,)).fetchone()

            if support_user is None:
                abort(400, description="Selected user is not IT Support.")

            support_name = support_user["name"]

        # Only update the database if the assignment changed
        if previous_support_id != support_id:

            # Update ticket assignment
            connection.execute("""
                UPDATE tickets
                SET assigned_to = ?
                WHERE id = ?
            """, (support_id, ticket_id))

            # Determine the activity type
            if support_id is None:
                action = "unassigned"
                details = "Ticket assignment removed"

            elif previous_support_id is None:
                action = "assigned"
                details = f"Ticket assigned to {support_name}"

            else:
                action = "reassigned"
                details = f"Ticket reassigned to {support_name}"

            # Record the assignment activity
            connection.execute("""
                INSERT INTO ticket_activities (
                    ticket_id,
                    user_id,
                    action,
                    details
                )
                VALUES (?, ?, ?, ?)
            """, (
                ticket_id,
                user_id,
                action,
                details
            ))

            # Save the assignment and activity together
            connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

    return redirect(url_for("ticket_detail", ticket_id=ticket_id))

# Edit ticket details (owner or Admin only)
@app.route("/ticket/<int:ticket_id>/edit", methods=["GET", "POST"])
@login_required
def edit_ticket(ticket_id):
    user_id = session["user_id"]
    connection = get_connection()
    try:
        ticket = connection.execute(
            "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
        ).fetchone()
        if ticket is None:
            abort(404)

        user = connection.execute(
            "SELECT role FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if user is None:
            session.clear()
            return redirect(url_for("login"))
        if ticket["user_id"] != user_id and user["role"] != "Admin":
            abort(403)

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            priority = request.form.get("priority", "").strip()
            status = request.form.get("status", "").strip()

            if not title or not description:
                abort(400, description="Title and description are required.")
            if priority not in PRIORITIES:
                abort(400, description="Invalid priority.")
            if status not in ("Open", "In Progress", "Resolved"):
                abort(400, description="Invalid status.")

            # Only write when something actually changed.
            changes = []
            for field, new_value in (
                ("title", title),
                ("description", description),
                ("priority", priority),
                ("status", status),
            ):
                if ticket[field] != new_value:
                    if field == "description":
                        changes.append("Description updated")
                    else:
                        changes.append(
                            f"{field.capitalize()} changed from "
                            f"{ticket[field]} to {new_value}"
                        )

            if changes:
                connection.execute("""
                    UPDATE tickets
                    SET title = ?, description = ?, priority = ?, status = ?
                    WHERE id = ?
                """, (title, description, priority, status, ticket_id))

                # Record the edit in the existing audit trail.
                connection.execute("""
                    INSERT INTO ticket_activities
                    (ticket_id, user_id, action, details)
                    VALUES (?, ?, ?, ?)
                """, (ticket_id, user_id, "ticket_edited", "; ".join(changes)))
                connection.commit()

            return redirect(url_for("ticket_detail", ticket_id=ticket_id))

        return render_template("edit_ticket.html", ticket=ticket)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

# Delete a ticket
@app.route("/tickets/<int:ticket_id>/delete", methods=["POST"])
@login_required
def delete_ticket(ticket_id):

    # Get the currently logged-in user's ID
    user_id = session["user_id"]

    # Connect to SQLite
    connection = get_connection()

    # Check if the ticket exists and get its owner
    ticket = connection.execute(
        "SELECT id, user_id FROM tickets WHERE id = ?",
        (ticket_id,)
    ).fetchone()

    # Handle ticket not found
    if ticket is None:
        connection.close()
        return "Ticket not found", 404

    # Get the logged-in user's role
    user = connection.execute("""
        SELECT role
        FROM users
        WHERE id = ?
    """, (user_id,)).fetchone()

    # Handle invalid user session
    if user is None:
        connection.close()
        session.clear()
        return redirect(url_for("login"))

    # Check ticket ownership and admin permission
    if ticket["user_id"] != user_id and user["role"] != "Admin":
        connection.close()
        abort(403)

    # Delete the selected ticket
    connection.execute(
        "DELETE FROM tickets WHERE id = ?",
        (ticket_id,)
    )

    # Save changes
    connection.commit()
    connection.close()

    # Return to the dashboard
    return redirect(url_for("home"))

# Register a new user
@app.route("/register", methods=["GET", "POST"])
def register():

    # Process the registration form
    if request.method == "POST":

        # Get information from the form
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Check required fields
        if not name or not email or not password:
            return "All fields are required.", 400

        # Check password length
        if len(password) < 8:
            return "Password must be at least 8 characters.", 400

        # Check matching passwords
        if password != confirm_password:
            return "Passwords do not match.", 400

        # Hash the password before storing it
        password_hash = generate_password_hash(password)

        # Connect to SQLite
        connection = get_connection()

        try:
            # Insert a new user with the default User role
            connection.execute("""
                INSERT INTO users
                (name, email, password_hash, role)
                VALUES (?, ?, ?, ?)
            """, (
                name,
                email,
                password_hash,
                "User"
            ))

            # Save the new account
            connection.commit()

        except sqlite3.IntegrityError:
            # Handle duplicate email addresses
            connection.rollback()
            return "This email is already registered.", 409

        finally:
            # Always close the database connection
            connection.close()

        # Show success message
        return redirect(url_for("login"))

    # Display the registration form
    return render_template("register.html")

# Login an existing user
@app.route("/login", methods=["GET", "POST"])
def login():

    # Check if the login form was submitted
    if request.method == "POST":

        # Get email and password from the form
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Validate required fields
        if not email or not password:
            return "Email and password are required.", 400

        # Connect to SQLite
        connection = get_connection()

        # Find the user by email
        user = connection.execute("""
            SELECT id, name, email, password_hash, role
            FROM users
            WHERE email = ?
        """, (email,)).fetchone()

        connection.close()

        # Check the email and password
        if (
            user is None
            or not user["password_hash"]
            or not check_password_hash(
                user["password_hash"], password
            )
        ):
            return "Invalid email or password.", 401

        # Clear previous session information
        session.clear()

        # Save logged-in user information
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["role"] = user["role"]

        # Redirect to Dashboard
        return redirect(url_for("home"))

    # Display the Login form
    return render_template("login.html")

# Log out the current user
@app.route("/logout", methods=["POST"])
def logout():

    # Remove all user information from the session
    session.clear()

    # Redirect to the Login page
    return redirect(url_for("login"))

# Day 11: read-only admin notification history. SQLite triggers own the queue.
def _admin_required(view):
    @wraps(view)
    @login_required
    def checked(*args, **kwargs):
        with closing(get_connection()) as db:
            admin = db.execute(
                "SELECT 1 FROM users WHERE id=? AND role='Admin'", (session["user_id"],)
            ).fetchone()
            if not admin:
                abort(403)
            response = app.make_response(view(db, *args, **kwargs))
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            return response
    return checked


@app.get("/notifications")
@_admin_required
def notifications(db):
    states = ("pending", "sending", "sent", "failed", "cancelled")
    state = request.args.get("state", "")
    if state and state not in states:
        abort(400)
    page = request.args.get("page", 1, type=int)
    if not 1 <= page <= 1000000:
        abort(400)
    counts = dict(db.execute("""
        SELECT delivery_status, COUNT(*) FROM email_notifications
        GROUP BY delivery_status
    """).fetchall())
    size = 25
    where = "WHERE n.delivery_status=?" if state else ""
    params = [state] if state else []
    rows = db.execute(f"""
        SELECT n.id, n.ticket_id, n.event_type, n.delivery_status, n.attempts,
               n.created_at, n.sent_at, n.last_error, u.name AS recipient
        FROM email_notifications n JOIN users u ON u.id=n.recipient_id
        {where} ORDER BY n.id DESC LIMIT ? OFFSET ?
    """, (*params, size + 1, (page - 1) * size)).fetchall()
    return render_template("notifications.html", rows=rows[:size], states=states,
                           counts=counts, state=state, page=page, more=len(rows)>size,
                           events=EVENTS, mode=os.getenv("SMARTDESK_EMAIL_MODE", "preview").strip().lower())


@app.get("/notifications/<int:notification_id>/preview")
@_admin_required
def notification_preview(db, notification_id):
    # Never call deliver_notification here, even when SMTP is enabled.
    row = db.execute("""
        SELECT ticket_id, event_type, status_snapshot, 'preview@example.test' AS email
        FROM email_notifications WHERE id=?
    """, (notification_id,)).fetchone()
    if row is None:
        abort(404)
    message = build_message(row, "preview@example.test")
    response = app.response_class(
        message.get_body(preferencelist=("html",)).get_content(), mimetype="text/html"
    )
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    return response


# Day 12: apply the same database role check to both reports and downloads.
@app.get("/analytics")
@_admin_required
def analytics(db):
    return report(db, datetime.now(timezone.utc).replace(microsecond=0),
                  PERTH, _utc_time, ticket_sla)


@app.get("/analytics/export.csv")
@_admin_required
def export_analytics(db):
    return report(db, datetime.now(timezone.utc).replace(microsecond=0),
                  PERTH, _utc_time, ticket_sla, download=True)


# Start Flask application
if __name__ == "__main__":
    init_db()
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
