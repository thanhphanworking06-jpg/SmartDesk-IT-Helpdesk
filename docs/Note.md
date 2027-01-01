# SmartDesk – IT Helpdesk Ticket Management System

**Development Journal | Day 1–14**

These notes preserve implementation decisions, important code examples, tests, bugs and lessons from each development day. Early-day examples describe historical versions and may not match the current code.

---

# Day 1 – Project Setup & Database
### 1. Day 1 Objectives
The goal of Day 1 was to set up the development environment and build the basic structure of SmartDesk using Python, Flask, SQLite, HTML, and Git.

**Completed tasks:**
- Created the project folder.
- Set up Visual Studio Code.
- Created a Python virtual environment.
- Installed Flask.
- Created the Flask application.
- Created the SQLite database.
- Created the `users` and `tickets` tables.
- Added sample data for testing.
- Displayed tickets on the Dashboard.
- Created a GitHub repository and pushed the initial project.

---

### 2. Technologies Used
| Technology | Purpose |
|---|---|
| Python | Backend programming language |
| Flask | Web framework |
| SQLite | Database |
| HTML | Website structure |
| Jinja2 | Display dynamic data in HTML |
| Git | Version control |
| GitHub | Store and manage project code |
| VS Code | Code editor |
---

### 3. Project Structure
Initial project structure:
```text

IT-Helpdesk-System/

├── .venv/

├── templates/

│   └── index.html

├── app.py

├── database.py

├── helpdesk.db

├── .gitignore

└── Note.md
```

**File explanations:**
- `app.py`: Runs the Flask application and handles routes.
- `database.py`: Creates the database and manages SQLite connections.
- `index.html`: Displays the SmartDesk Dashboard.
- `helpdesk.db`: Stores users and tickets.
- `.gitignore`: Prevents unnecessary or sensitive files from being uploaded to GitHub.
- `.venv`: Contains the Python virtual environment.

---

### 4. Python Virtual Environment
A virtual environment isolates project dependencies from other Python projects.

**Create a virtual environment:**
```powershell

python -m venv .venv
```

**Activate it in PowerShell:**
```powershell

.\.venv\Scripts\Activate.ps1
```

**Install Flask:**
```powershell

pip install flask
```

**PowerShell issue encountered:**

PowerShell initially blocked script execution when activating the virtual environment.

**Solution used:**
```powershell

Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

This temporarily allows script execution for the current PowerShell session.

---

### 5. Flask Application
Flask is a Python web framework used to build web applications.

**Basic example:**
```python

from flask import Flask

app = Flask(__name__)

@app.route("/")

def home():

    return "Welcome to SmartDesk"

if __name__ == "__main__":

    app.run(debug=True)
```

**Important concepts:**
- `Flask(__name__)`: Creates the Flask application.
- `@app.route("/")`: Defines the homepage URL.
- `def home()`: Function executed when the homepage is requested.
- `app.run(debug=True)`: Starts the Flask development server with debugging enabled.

**Run the application:**
```powershell

python app.py
```

**Local website:**

`http://127.0.0.1:5000/`

---

### 6. SQLite Database
SQLite is a lightweight database that stores data in a local file.

**Database file:** `helpdesk.db`

**Database connection:**
```python

import sqlite3

DB_NAME = "helpdesk.db"

def get_connection():

    connection = sqlite3.connect(DB_NAME)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection
```

**Explanation:**
- `sqlite3.connect()`: Opens the SQLite database.
- `sqlite3.Row`: Allows accessing database columns by name.
- `PRAGMA foreign_keys = ON`: Enables foreign key constraint enforcement.
- `connection.close()`: Closes the database connection.

---

### 7. Database Tables
**Users table:**
| Column | Description |
|---|---|
| id | Unique user ID |
| name | User's name |
| email | Unique email address |
| role | User role |

**Tickets table:**
| Column | Description |
|---|---|
| id | Unique ticket ID |
| title | Ticket title |
| description | Problem description |
| status | Current ticket status |
| priority | Ticket priority |
| user_id | ID of the user who created the ticket |
| created_at | Ticket creation timestamp |
**Important database concepts:**
- Primary Key: Uniquely identifies each record.
- Foreign Key: Creates a relationship between tables.
- `NOT NULL`: Requires a value.
- `UNIQUE`: Prevents duplicate values.
- `AUTOINCREMENT`: Automatically generates increasing IDs.
- `DEFAULT`: Provides a default value when none is supplied.

**Database relationship:**

One user can create multiple tickets.

`users.id` → `tickets.user_id`

---

### 8. Sample Data
During Day 1, two sample tickets were created to test the application.

**Ticket 1:**
- Title: Laptop cannot connect to Wi-Fi
- Description: Unable to connect to office Wi-Fi
- Status: Open
- Priority: High

**Ticket 2:**
- Title: Outlook not receiving emails
- Description: New emails are not appearing
- Status: In Progress
- Priority: Medium

A Demo User with `id = 1` was also created.

**Note:** The automatic sample-ticket insertion was removed during Day 2 to prevent deleted tickets from reappearing. Day 7 also removed automatic Demo User creation.

---

### 9. Displaying Tickets on the Dashboard
The homepage retrieves tickets from SQLite using a SQL query.

**Important SQL:**
```sql

SELECT tickets.id,

       tickets.title,

       tickets.description,

       tickets.status,

       tickets.priority,

       users.name AS created_by

FROM tickets

JOIN users ON tickets.user_id = users.id

ORDER BY tickets.id DESC
```

**Explanation:**
- `SELECT`: Retrieves data.
- `JOIN`: Combines data from the users and tickets tables.
- `AS created_by`: Assigns an alias to a column.
- `ORDER BY ... DESC`: Displays newer ticket IDs first.
- `fetchall()`: Retrieves all matching rows.

**Jinja2 example:**
```html

{% for ticket in tickets %}

    <tr>

        <td>{{ ticket.id }}</td>

        <td>{{ ticket.title }}</td>

        <td>{{ ticket.status }}</td>

    </tr>

{% endfor %}
```

Jinja2 allows Flask to display dynamic database content in HTML templates.

---

### 10. Git and GitHub Setup
Git tracks changes in project files.

GitHub stores the repository online.

**Important commands:**
```bash

git init

git status

git add .

git commit -m "Day 1: Initial SmartDesk Flask and SQLite setup"

git push -u origin main
```

**Git concepts:**
- Repository: A project tracked by Git.
- Commit: A saved snapshot of project changes.
- Branch: A separate line of development.
- Push: Upload local commits to a remote repository.
- `.gitignore`: Specifies files Git should ignore.

**GitHub repository:**

`SmartDesk-IT-Helpdesk`

**Initial commit:**

`Day 1: Initial SmartDesk Flask and SQLite setup`

---

### 11. Problems Encountered and Solutions
**Problem 1: PowerShell blocked virtual environment activation.**

Solution: Used a process-scoped execution policy bypass.

**Problem 2: Understanding how Flask displays database data.**

Solution: Connected SQLite to the Flask homepage and passed ticket records into `index.html` using `render_template()`.

**Problem 3: Understanding project files.**

Solution: Separated backend routes, database operations, and HTML templates into different files.

---

### 12. Day 1 Summary
During Day 1, I created the foundation of the SmartDesk IT Support Ticket Management System.

I learned how to configure a Python development environment, create a Flask application, connect to SQLite, design relational database tables, retrieve records, and display dynamic content using Jinja2.

I also initialized a Git repository and uploaded the project to GitHub.

By the end of Day 1, the application could display support tickets stored in SQLite.

### 13. Next Steps – Day 2
- Implement Create Ticket.
- Implement Read Ticket.
- Implement Update Ticket.
- Implement Delete Ticket.
- Test CRUD operations.
- Commit and push changes to GitHub.

# Day 2 Development Notes
### Ticket Management System – CRUD Operations
### 1. Day 2 Objectives
The main goal of Day 2 was to implement CRUD operations for the SmartDesk IT Support Ticket Management System using Python, Flask, SQLite, HTML, and Jinja2.

**Completed features:**
- Create new support tickets.
- View individual ticket details.
- Update existing tickets.
- Delete tickets with user confirmation.
- Validate form input.
- Handle tickets that do not exist.
- Prevent sample tickets from being recreated automatically.

---

### 2. CREATE – Create a New Ticket
**Route:** `/tickets/new`

**HTTP Methods:** GET and POST

**How it works:**

1. The user opens the Create Ticket form.

2. The user enters a title, description, and priority.

3. Flask receives the submitted data using `request.form`.

4. The application validates the input.

5. SQLite stores the new ticket using `INSERT INTO`.

6. The user is redirected to the Dashboard.

**Important SQL:**
```sql

INSERT INTO tickets

(title, description, status, priority, user_id)

VALUES (?, ?, ?, ?, ?)
```

New tickets are assigned the default status `Open`.

**Historical Day 2 implementation:** `user_id = 1` represented the Demo User. This was replaced on Day 3 with the authenticated user ID from the Flask session.

---

### 3. READ – View Ticket Details
**Route:** `/tickets/<int:ticket_id>`

**HTTP Method:** GET

**How it works:**

1. The user clicks View on the Dashboard.

2. Flask receives the ticket ID from the URL.

3. SQLite retrieves the matching ticket.

4. Flask renders `ticket_detail.html`.

5. If the ticket does not exist, the application returns HTTP 404.

**Important SQL:**
```sql

SELECT *

FROM tickets

WHERE id = ?
```

**Important Python method:**

`fetchone()` retrieves one database record.

**Jinja2 example:**

`{{ ticket.title }}` displays the ticket title in HTML.

---

### 4. UPDATE – Edit an Existing Ticket
**Route:** `/ticket/<int:ticket_id>/edit`

**HTTP Methods:** GET and POST

**Editable information:**
- Title
- Description
- Priority: Low, Medium, High
- Status: Open, In Progress, Resolved

**How it works:**

1. The user clicks Edit.

2. Flask loads the existing ticket information.

3. The edit form displays the current values.

4. The user modifies the information.

5. Flask validates the updated values.

6. SQLite updates the selected record.

7. The user is redirected to the ticket details page.

**Important SQL:**
```sql

UPDATE tickets

SET title = ?,

    description = ?,

    priority = ?,

    status = ?

WHERE id = ?
```

The `WHERE` clause ensures that only the selected ticket is updated.

---

### 5. DELETE – Remove a Ticket
**Route:** `/tickets/<int:ticket_id>/delete`

**HTTP Method:** POST

**How it works:**

1. The user clicks Delete.

2. JavaScript displays a confirmation message.

3. Clicking Cancel stops the deletion.

4. Clicking OK submits a POST request.

5. Flask checks whether the ticket exists.

6. SQLite deletes the selected record.

7. The user returns to the Dashboard.

**Important SQL:**
```sql

DELETE FROM tickets

WHERE id = ?
```

**Important:** Never omit the `WHERE` clause when deleting a specific ticket. Without it, all records in the table could be deleted.

---

### 6. Database Bug Fix – Sample Tickets Reappearing
**Problem:**

After deleting all tickets and restarting Flask, two sample tickets automatically appeared again.

**Cause:**

The original `database.py` contained code that checked whether the tickets table was empty:
```python

cursor.execute("SELECT COUNT(*) FROM tickets")

if cursor.fetchone()[0] == 0:

    # Insert sample tickets
```

Whenever the application restarted, `init_db()` executed this code and inserted the sample tickets again.

**Solution:**

Removed the sample ticket insertion logic from `init_db()`.

**Kept:**
- Database connection function.
- Users and tickets table creation.
- Demo User creation.
- Database commit and close operations.

**Result:**

Deleting all tickets now leaves the database empty, even after restarting Flask.

**Lesson learned:**

Database initialization should create the required database structure without automatically restoring deleted application data. Sample data should be managed separately.

---

### 7. Important Flask Concepts
| Concept | Explanation |
|---|---|
| GET | Requests a page or retrieves information |
| POST | Submits data to the server |
| `request.form` | Retrieves submitted HTML form values |
| `render_template()` | Renders an HTML template |
| `redirect()` | Redirects the browser |
| `url_for()` | Generates a URL for a Flask route |
| `fetchone()` | Retrieves one database record |
| `fetchall()` | Retrieves multiple database records |
| `commit()` | Saves database changes |
| `close()` | Closes the database connection |
---

#### 8. Testing
Manual testing checklist:
- [x] Create a ticket and verify that it appears on the Dashboard.
- [x] Open the ticket details page.
- [x] Update ticket information successfully.
- [x] Delete a ticket successfully.
- [x] Verify that deleted tickets do not reappear after restarting Flask.
- [ ] Complete the final full CRUD testing checklist before the GitHub commit.
- [ ] Confirm that invalid ticket IDs return HTTP 404.

---

### 9. Git and GitHub
After testing, the Day 2 changes should be committed and pushed to GitHub.

**Commands:**
```bash

git status

git add .

git diff --cached --stat

git commit -m "Day 2: Implement ticket CRUD operations"

git push origin main
```

**Important:** Do not commit `.venv`, `helpdesk.db`, `.env`, passwords, or other sensitive information.

---

### 10. Files Created or Updated
| File | Purpose |
|---|---|
| `app.py` | Flask routes for CRUD operations |
| `database.py` | SQLite setup and database connection |
| `templates/index.html` | Dashboard and ticket actions |
| `templates/create_ticket.html` | Create Ticket form |
| `templates/ticket_detail.html` | Ticket details page |
| `templates/edit_ticket.html` | Edit Ticket form |
| `Note.md` | Development notes |

---

### 11. Day 2 Summary
During Day 2, I implemented a complete set of CRUD operations for an IT support ticket management application.

I learned how Flask handles GET and POST requests, how to retrieve form data, and how to execute parameterized SQL statements using SQLite.

I also fixed a database initialization issue that caused deleted sample tickets to reappear after restarting the application.

These features form the foundation of the SmartDesk ticket management system.

### 12. Day 3 Goals
- User registration.
- User login and logout.
- Secure password hashing.
- User and Admin roles.
- Authentication and authorization.
- Protect ticket operations from unauthorized access.
- Add CSRF protection for state-changing requests.

# Day 3 – User Authentication & Authorization
## 1. Objectives
The goal of Day 3 was to implement user authentication and role-based authorization for the SmartDesk IT Support Ticket Management System.

By the end of Day 3, the application supports:
- User registration with password hashing.
- User login and logout.
- Session-based authentication.
- Login protection for ticket management routes.
- Ticket ownership.
- Role-based access control (User and Admin).
- Authorization checks for viewing, editing, and deleting tickets.
- HTTP 403 Forbidden responses for unauthorized access.

---

## 2. Technologies Used
| Technology | Purpose |
|---|---|
| Python | Backend application logic |
| Flask | Web framework and routing |
| SQLite | Database for users and tickets |
| Werkzeug | Secure password hashing and verification |
| Flask Session | Maintaining login state |
| Jinja2 | Conditional HTML rendering |
| HTML | Registration, login, and ticket forms |
| Git & GitHub | Version control |
---

## 3. Database Migration
### File: `database.py`
The `users` table was updated to support authentication.

Important fields:
- `id`: Unique user identifier.
- `name`: User's full name.
- `email`: Unique email address.
- `password_hash`: Stores the hashed password.
- `role`: Determines the user's permissions.

The application uses `PRAGMA table_info(users)` to inspect the existing table and `ALTER TABLE` to add the `password_hash` column when necessary.

**Key lesson:** Database migration allows an existing database structure to be updated without deleting all existing records.

---

## 4. User Registration
### Files: `app.py`, `templates/register.html`
The registration feature allows new users to create accounts.

Registration process:

1. The user opens `/register`.

2. The user enters their name, email, password, and password confirmation.

3. Flask receives the form using a POST request.

4. The application validates the submitted data.

5. The password is hashed using Werkzeug.

6. The new user is inserted into SQLite with the default role `User`.

Example:
```python

password_hash = generate_password_hash(password)
```

The application also checks:
- Required fields are not empty.
- Password length is at least eight characters.
- Password and confirmation match.
- Email addresses are unique.

**Key lesson:** Never store plaintext passwords in the database.

---

## 5. User Login
### Files: `app.py`, `templates/login.html`
The login feature authenticates registered users.

Login process:

1. The user opens `/login`.

2. The user enters their email and password.

3. Flask retrieves the matching user from SQLite.

4. Werkzeug verifies the password against the stored hash.

5. If authentication succeeds, user information is saved in the session.

6. The user is redirected to the Dashboard.

Example:
```python

check_password_hash(user["password_hash"], password)
```

Session example:
```python

session["user_id"] = user["id"]

session["user_name"] = user["name"]

session["role"] = user["role"]
```

**Key lesson:** Authentication verifies who the user is.

---

## 6. User Logout
### File: `app.py`
The logout feature clears the user's session.

Example:
```python

session.clear()
```

The application uses a POST route for logout and redirects the user to the Login page.

**Key lesson:** Logging out removes the session information used to identify the authenticated user.

---

## 7. Login Protection
### File: `app.py`
A custom `login_required` decorator was implemented to protect application routes.

Example:
```python

@app.route("/")

@login_required

def home():

    ...
```

Protected routes include:
- Dashboard
- Create Ticket
- View Ticket
- Edit Ticket
- Delete Ticket

If the user is not authenticated, Flask redirects them to the Login page.

The decorator also verifies that the user still exists in the database.

**Key lesson:** A decorator allows authentication logic to be reused across multiple routes.

---

## 8. Ticket Ownership
### File: `app.py`
Each ticket is associated with the account that created it through the `user_id` column.

Previously, new tickets were assigned to a hardcoded user ID.

This was replaced with:
```python

user_id = session["user_id"]
```

The ticket creation SQL statement now stores the currently authenticated user's ID.

**Key lesson:** Ownership links application records to specific users and is essential for access control.

---

## 9. Dashboard Filtering
### Files: `app.py`, `templates/index.html`
The Dashboard displays different ticket lists depending on the user's role.

### Regular User
Regular users only see tickets that belong to them.
```sql

SELECT *

FROM tickets

WHERE user_id = ?

ORDER BY id DESC;
```

### Admin
Administrators can see all tickets.
```sql

SELECT *

FROM tickets

ORDER BY id DESC;
```

**Key lesson:** Database queries can filter records according to the authenticated user's permissions.

However, Dashboard filtering alone is not sufficient to secure individual ticket URLs.

---

## 10. Role-Based Authorization
### File: `app.py`
SmartDesk currently supports two roles:
| Role | Permissions |
|---|---|
| User | Manage their own tickets |
| Admin | Manage all tickets |

The application retrieves the user's role from SQLite and checks ownership before allowing access to a ticket.

Example:
```python

if ticket["user_id"] != user_id and user["role"] != "Admin":

    abort(403)
```

This authorization check is used in:
- `ticket_detail()`
- `edit_ticket()`
- `delete_ticket()`

The Edit and Delete routes check authorization before updating or deleting records.

**Key lesson:** Authorization determines what an authenticated user is allowed to do.

---

## 11. HTTP Status Codes
| Code | Meaning | Example |
|---|---|---|
| 200 | OK | Successfully viewing a page |
| 302 | Redirect | Redirecting to Login or Dashboard |
| 400 | Bad Request | Invalid form input |
| 401 | Unauthorized | Incorrect login credentials |
| 403 | Forbidden | Accessing another user's ticket |
| 404 | Not Found | Ticket does not exist |
| 409 | Conflict | Registering with an existing email |

---

## 12. Testing Performed
### Authentication
- Registered a Test User account.
- Verified password hashing.
- Logged in with registered credentials.
- Displayed the logged-in user's name.
- Logged out and cleared the session.
- Protected ticket management pages with `login_required`.

### Ticket Management
- Created tickets with the authenticated user's ID.
- Filtered Dashboard tickets by user ownership.
- Viewed and edited tickets owned by Test User.
- Tested Admin access to tickets belonging to Test User.
- Tested Admin editing and deleting another user's ticket.

### Authorization
A Flask test client was used to simulate an unauthorized deletion request.

Test case:
- Logged-in account: Test User.
- Target: Admin Private Ticket, ID #13.
- Expected result: HTTP 403 Forbidden.
- Expected database state: Ticket #13 still exists.

Actual output:
```text

HTTP Status: 403

PASS: Unauthorized deletion was blocked

PASS: Admin ticket still exists
```

**Result:** The unauthorized deletion test passed.

Direct URL checks for unauthorized View and Edit should also be confirmed and recorded as part of final testing.

---

## 13. Problems Encountered and Solutions
### Problem 1: Duplicate Flask Route
Error:
```text

AssertionError: View function mapping is overwriting an existing endpoint function: create_ticket
```

Cause: The `create_ticket()` function was defined more than once.

Solution: Removed the duplicate function and kept a single route definition.

### Problem 2: Edit Ticket Returned 404
Cause: The Edit route was temporarily unavailable or not correctly registered.

Solution: Checked the route definition and confirmed the ticket edit page opened successfully. The current route is `/ticket/<int:ticket_id>/edit`.

### Problem 3: Admin Ticket Not Found During Testing
Error:
```text

RuntimeError: Admin ticket not found
```

Cause: The test script used Ticket ID #14 instead of the actual ID #13.

Solution: Queried SQLite to identify the correct ticket ID and updated the test script.

---

## 14. Security Concepts Learned
**Authentication:** Verifies the user's identity through login credentials.

**Authorization:** Determines whether a user can access or modify a resource.

**Password Hashing:** Converts passwords into one-way hashes for safer storage.

**Session:** Stores information needed to maintain login state across requests.

**Role-Based Access Control (RBAC):** Grants permissions based on user roles.

**Ticket Ownership:** Associates a ticket with the user who created it.

**HTTP 403 Forbidden:** Indicates that an authenticated user does not have permission to access a resource.

---

## 15. Security Improvements for Future Development
Before deploying SmartDesk publicly, additional security improvements are required:
- Add CSRF protection to POST forms.
- Use a stable, securely stored Flask secret key.
- Configure secure session cookie settings for HTTPS.
- Disable Flask Debug Mode in production.
- Add login rate limiting.
- Improve error handling and user feedback.
- Expand automated tests for authentication and authorization.
- Use a production-ready WSGI server.

---

## 16. Day 3 Summary
Day 3 introduced authentication and authorization into SmartDesk.

The application now supports user registration, password hashing, login, logout, session management, protected routes, ticket ownership, and User/Admin access control.

The most important lesson was understanding the difference between **authentication (who the user is)** and **authorization (what the user is allowed to do)**.

**Day 3 Status:** Core implementation completed. Final security checks and GitHub commit remain.

# Day 4 – Ticket Search, Filtering, Sorting and Dashboard Statistics
## 1. Objectives
The main objective of Day 4 was to improve the SmartDesk dashboard by making ticket management more efficient and user-friendly.

Features implemented:
- Search tickets by title and description.
- Filter tickets by status and priority.
- Sort tickets using different sorting options.
- Display dashboard statistics.
- Maintain role-based access control.

## 2. Ticket Search
**Implementation:**

Implemented a search feature using Flask GET requests and SQLite.

The application retrieves the search keyword from the URL:
```python

search = request.args.get("search", "").strip()

search_pattern = f"%{search}%"
```

SQL uses the `LIKE` operator to search ticket titles and descriptions.

**Key concepts learned:**
- Flask query parameters (`request.args`)
- SQL `LIKE`
- Parameterized SQL queries
- Combining multiple search conditions

**Security:** Regular users can only search their own tickets, while administrators can search all tickets.

## 3. Ticket Filtering
Implemented two filtering options.

**Status Filter:**
- Open
- In Progress
- Resolved

**Priority Filter:**
- Low
- Medium
- High

Example SQL condition:
```sql

AND (? = '' OR status = ?)

AND (? = '' OR priority = ?)
```

When a filter is empty, the application displays tickets regardless of that field.

Search and filters can be used together.

**Key concepts learned:**
- Conditional SQL filtering
- Flask GET parameters
- HTML dropdown menus
- Preserving selected values using Jinja2

## 4. Ticket Sorting
Implemented five sorting options:

1. Newest First – ID descending

2. Oldest First – ID ascending

3. Priority: High to Low

4. Priority: Low to High

5. Status: A to Z

The application uses a predefined Python dictionary to control the SQL `ORDER BY` expression.

Example:
```python

sort_options = {

    "newest": "id DESC",

    "oldest": "id ASC",

    "status": "status ASC, id DESC"

}
```

Priority sorting uses SQL `CASE` expressions to define a custom order.

**Security:** Only predefined sorting expressions are accepted. User input is never inserted directly into the SQL statement.

**Key concepts learned:**
- SQL `ORDER BY`
- SQL `CASE`
- Python dictionaries
- Input validation
- Safe dynamic SQL construction

## 5. Dashboard Statistics
Implemented four dashboard statistics:
- Total Tickets
- Open Tickets
- In Progress Tickets
- Resolved Tickets

The statistics are calculated using SQLite aggregate functions.

Example:
```sql

SELECT

    COUNT(*) AS total,

    SUM(CASE WHEN status = 'Open' THEN 1 ELSE 0 END) AS open,

    SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,

    SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved

FROM tickets;
```

**Role-based statistics:**
- Admin: Statistics for all tickets.
- Regular User: Statistics for tickets owned by that user.

Statistics are calculated independently of the active search and filters.

## 6. Frontend Improvements
Updated `templates/index.html` with:
- A search input.
- Status and priority dropdown menus.
- A sorting dropdown.
- Apply Filters and Clear controls.
- Four dashboard statistics cards.

Used CSS Grid to arrange the statistics cards and a media query to improve the layout on smaller screens.

**Key concepts learned:**
- HTML forms
- CSS Grid
- Responsive layouts
- Jinja2 template variables
- Integrating Flask backend data with HTML

## 7. Testing
The following functionality was tested:
- Search by ticket title and description.
- Filtering by status and priority.
- Sorting by ticket ID, priority and status.
- Combining search, filtering and sorting.
- Dashboard statistics calculations.
- Role-based ticket visibility.
- Ticket access restrictions.

**Example test result:**

For the Test User dashboard:
| Statistic | Result |
|---|---:|
| Total Tickets | 3 |
| Open Tickets | 2 |
| In Progress | 1 |
| Resolved | 0 |

These values were observed during Day 4 testing and may change as tickets are added or updated.

## 8. Problems Encountered and Solutions
**Problem 1: Python Indentation Error**

Some sorting code was placed outside the `home()` function.

Solution: Corrected indentation so that all sorting logic remained inside the function.

**Problem 2: Undefined User Variable**

Dashboard statistics code was accidentally placed inside `database.py`, causing:

`NameError: name 'user' is not defined`

Solution: Moved the statistics logic into the `home()` function in `app.py`, where the authenticated user's role is available.

**Problem 3: Role-Based Data Visibility**

Needed to ensure regular users could not access tickets belonging to other users.

Solution: Retained `WHERE user_id = ?` in user-specific queries and verified ticket access restrictions.

## 9. Day 4 Outcome
Successfully improved the SmartDesk dashboard with search, filtering, sorting and statistics features.

The application now provides a more practical ticket management interface while maintaining role-based access control.

**Next Step – Day 5:** Ticket assignment and IT Support workflow (documented below).

# Day 5 – Ticket Assignment & IT Support Workflow
## 1. Objectives and Outcome
Implemented ticket assignment and a dedicated IT Support workflow. A User creates a ticket, an Admin assigns it to IT Support, and the assigned staff member updates its status. Existing search, filtering, sorting, and dashboard statistics remain available.

## 2. Database Migration (`database.py`)
Added `tickets.assigned_to INTEGER REFERENCES users(id)` to store the assigned staff member's user ID. `NULL` means unassigned. The migration checks existing columns using `PRAGMA table_info(tickets)` before applying `ALTER TABLE`, preserving existing records.

**Key lesson:** Database schema changes can be applied incrementally without recreating the database.

## 3. Role-Based Ticket Visibility
| Role | Dashboard visibility | Assignment | Ticket status | Edit/Delete |
|---|---|---|---|---|
| Admin | All tickets | Assign/unassign | Update | Allowed |
| User | Own tickets | Not allowed | Via existing edit permissions | Own tickets |
| IT Support | Assigned tickets | Not allowed | Assigned tickets only | UI blocks actions; server-side ownership rule requires further review |

Public registration still creates accounts with the `User` role. The `IT Support Test` account was configured for local development testing.

Updated `app.py` and `templates/index.html` to filter tickets and dashboard statistics by role. Used SQL `JOIN` for the ticket creator's name and `LEFT JOIN` for the optional assignee name. The dashboard now includes an **Assigned To** column and shows **My Assigned Tickets** for IT Support.

## 4. Ticket Assignment
**Backend:** `POST /tickets/<int:ticket_id>/assign` in `app.py`.
- Requires authentication and the Admin role.
- Checks that the ticket exists and the selected assignee has the `IT Support` role.
- Saves a valid staff ID or `NULL` for unassignment.
- Rejects unauthorized requests with HTTP `403 Forbidden`.

**Frontend:** `templates/ticket_detail.html` shows the assigned staff member and an Admin-only assignment dropdown.

## 5. IT Support Status Workflow
**Backend:** `POST /tickets/<int:ticket_id>/status` in `app.py`.
- Accepts only `Open`, `In Progress`, or `Resolved`.
- Allows Admin or the IT Support account currently assigned to the ticket.
- Saves the status in SQLite and redirects to ticket details.

**Frontend:** Assigned IT Support staff can view their tickets and use the **Update Ticket Status** form. They cannot see Admin assignment controls or use the general Edit/Delete actions.

**Key lesson:** Hiding UI buttons is not a security boundary; authorization must also be checked on the server.

## 6. Testing and Results
| Test | Result |
|---|---|
| Database migration preserves existing tickets | PASS |
| Admin assigns and unassigns a ticket | PASS |
| Regular User cannot assign tickets | PASS |
| IT Support sees assigned Ticket #14 | PASS |
| IT Support sees the status form, not the assignment form | PASS |
| Ticket #14 changes from `Open` to `In Progress` | PASS |
| SQLite and dashboard statistics reflect the new status | PASS |
| IT Support cannot assign, edit, or delete via POST | PASS (403 for each) |
| Security test preserves ticket assignment and status | PASS |

Security test output:
```text

Assignment HTTP Status: 403

Edit HTTP Status: 403

Delete HTTP Status: 403

PASS: IT Support cannot assign, edit, or delete tickets.

PASS: Ticket assignment and status remain unchanged.
```

## 7. Issues Resolved
**Missing Flask secret key:** A new PowerShell terminal did not inherit `SMARTDESK_SECRET_KEY`. Set it in that terminal before running the test:
```powershell

$env:SMARTDESK_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

**Security test setup failure:** `test_assignment.py` intentionally unassigned Ticket #14 at the end, so `test_support_security.py` stopped because the ticket was not assigned. Reassigned Ticket #14 to IT Support Test (user ID 4) and reran the security test successfully.

**Key lesson:** Test scripts can change database state; test prerequisites and execution order matter.

## 8. Day 5 Summary and Next Steps
Day 5 delivered a working assignment and IT Support status workflow with tested server-side authorization. Practiced SQLite migrations, SQL joins, Flask POST routes, Jinja2 role-specific interfaces, and Flask Test Client security checks.

**Day 5 development and security testing: COMPLETED.**

**Historical next steps:** Ticket comments and activity history were implemented on Day 6. CSRF protection remains pending.

---

# Day 6 – Ticket Comments and Activity History
## 1. Objectives
The goal of Day 6 was to improve communication and accountability in the SmartDesk IT Helpdesk System.

Implemented features:
- Ticket comments
- Role-based comment permissions
- Comment input validation
- Ticket activity history
- Automatic assignment activity logging
- Automatic status change logging
- Security testing

## 2. Database Improvements
### Comments Table
Created a `comments` table with the following columns:
- `id`: Unique comment identifier
- `ticket_id`: Related support ticket
- `user_id`: Comment author
- `content`: Comment text
- `created_at`: Comment creation timestamp

Added an index on `ticket_id` to improve comment retrieval.

### Ticket Activities Table
Created a `ticket_activities` table with the following columns:
- `id`: Unique activity identifier
- `ticket_id`: Related support ticket
- `user_id`: User who performed the action
- `action`: Activity type
- `details`: Description of the action
- `created_at`: Activity timestamp

Supported activity types:
- `assigned`
- `unassigned`
- `reassigned`
- `status_changed`

## 3. Ticket Comments
Implemented the following route:

`POST /tickets/<ticket_id>/comments`

Features:
- Authenticated users can submit comments.
- Users can comment on their own tickets.
- Admins can comment on any ticket.
- IT Support staff can comment on assigned tickets.
- Comments are displayed chronologically.
- Each comment displays the author's name, role, and timestamp.

## 4. Comment Security
Implemented server-side validation:
- Empty comments are rejected.
- Comments longer than 2,000 characters are rejected.
- Unauthorized comment requests return HTTP 403.
- Invalid comment requests return HTTP 400.
- Rejected comments are not saved to the database.

## 5. Ticket Activity History
Implemented automatic activity logging for:
- Assigning tickets to IT Support
- Removing ticket assignments
- Reassigning tickets
- Changing ticket status

Activities are displayed on the Ticket Details page.

Each activity includes:
- User who performed the action
- User role
- Activity description
- Timestamp

Activity records are only created when an assignment or status actually changes.

Ticket updates and activity records are saved in the same database transaction.

## 6. Testing
Successfully tested:
- IT Support commenting on assigned tickets
- IT Support being denied access to unassigned tickets
- Regular Users commenting on their own tickets
- Regular Users being denied access to other users' tickets
- Admin commenting on tickets owned by other users
- Empty comment validation
- Maximum comment length validation
- Unauthorized comments not being saved
- Automatic assignment history logging
- Automatic status change history logging
- Activity History display
- Test comment cleanup

## 7. Files Updated
- `database.py`: Added comments and ticket activity tables.
- `app.py`: Added comment handling and activity logging.
- `templates/ticket_detail.html`: Added Comments and Activity History sections.
- `test_comments.py`: Added comment functionality and security tests.

## 8. Skills Practised
- Flask routes and HTTP methods
- SQLite database relationships
- SQL JOIN queries
- Role-based access control (RBAC)
- Input validation
- Database transactions
- Automated testing with Flask Test Client
- Audit logging
- HTML and Jinja2 templates

## 9. Day 6 Outcome
SmartDesk now supports ticket-based communication and records important ticket changes.

The system provides improved collaboration between Users, Admins, and IT Support staff while maintaining role-based security.

---

---

# Day 7 – Refactoring, Isolated Testing & GitHub Preparation

## Goal

Prepare SmartDesk for a portfolio-ready repository by reviewing the backend and database, confirming automated tests, documenting setup and completing manual verification before publishing.

## Completed work

- Reviewed and simplified `database.py` while retaining the `users`, `tickets`, `comments` and `ticket_activities` tables.
- Preserved migration handling for older database columns (`password_hash`, `role`, `assigned_to`).
- Removed automatic creation of a demo user from the updated database initialization.
- Reviewed `app.py` and improved database connection/error handling without changing existing routes.
- Updated `.gitignore` to exclude virtual environments, caches, local SQLite data, environment secrets and editor files.
- Reworked automated tests to use isolated temporary databases rather than the real `helpdesk.db`.

## Automated testing results

The user reported the following successful pytest results:

| Test file | Passed |
|---|---:|
| `test_assignment.py` | 4 |
| `test_comments.py` | 9 |
| `test_support_security.py` | 6 |
| `test_authorization.py` | 4 |
| **Total** | **23** |

After the `database.py` and `app.py` changes, the full suite was run again and reported **23 passed**.

### Test setup issue resolved

At one point, pytest collection failed because `SMARTDESK_SECRET_KEY` was not configured. The key was set in the active PowerShell terminal and the full test suite then passed.

## Files to include in GitHub

- `app.py` and `database.py`
- `templates/` and `static/`
- `test_assignment.py`, `test_comments.py`, `test_support_security.py`, `test_authorization.py`
- `README.md`, `requirements.txt`, `.gitignore`
- `docs/SmartDesk_Development_Notes_Day_1_to_7.md`

Do **not** commit `helpdesk.db`, `.env`, `.venv/`, caches or credentials.

## Manual browser verification – pending

- [ ] Register a new user, log in and log out
- [ ] Create a ticket and view its details
- [ ] Search, filter and sort tickets
- [ ] Edit and delete a permitted ticket
- [ ] Verify an unauthorized user cannot access another user's ticket
- [ ] Assign, reassign and unassign support as Admin
- [ ] Update status as Admin or assigned IT Support
- [ ] Add and view comments and activity history
- [ ] Check custom dropdowns and mobile/desktop layout
- [ ] Confirm the browser console and Flask terminal show no unexpected errors

## Security follow-ups – pending

- [ ] Add CSRF protection to POST forms and update tests/templates
- [ ] Review whether IT Support should ever edit/delete tickets they created
- [ ] Configure secure production deployment and session-cookie settings before public hosting

## Final publishing – pending

After manual verification and any required security fixes, rerun `python -m pytest -v`, inspect `git status` and `git diff --cached --name-only`, commit, and push to the correct branch.

## Technical notes and lessons learned

### Why test isolation matters

Earlier testing depended on fixed user and ticket IDs in the live database. Assignment tests could change ticket ownership and cause later tests to fail. The updated pytest suite uses temporary SQLite databases so tests can create their own fixtures without modifying `helpdesk.db`. This makes the suite repeatable and reduces order-dependent failures.

### Why database initialization was cleaned up

The `init_db()` function is responsible for creating required tables and applying compatible migrations. It should not recreate sample users or tickets when the database is empty. Removing automatic demo records avoids confusing behavior after deletion and keeps test data separate from application data.

### Flask configuration and environment secrets

The application requires `SMARTDESK_SECRET_KEY` before import or execution. For local PowerShell sessions, generate a random key using:

```powershell
$env:SMARTDESK_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

The key generated by this command changes between sessions. Use a persistent, privately stored key when consistent sessions are needed; never add the value to source control.

### Running and checking the application

```powershell
python -m pip install -r requirements.txt
python database.py
python -m pytest -v
python app.py
```

Open `http://127.0.0.1:5000/` after the Flask server starts. These commands describe the intended local workflow; the manual browser checklist above has not yet been marked complete.

### Current access-control caveat

The application distinguishes `User`, `Admin` and `IT Support` roles, including assignment-based access for IT Support. However, the general edit/delete authorization rule may still allow an IT Support account to modify a ticket it originally created. Review and align backend authorization with the intended role matrix before production use.

### Day 7 outcome

**Completed:** backend/database cleanup, updated ignore rules, isolated pytest suite, and a locally reported result of **23 passed**.

**Not yet confirmed:** final browser walkthrough, CSRF implementation, production security configuration and final GitHub publication.

---

# Day 8 – Dashboard & Ticket Form Redesign

The redesign gave users a consistent place to find tickets, update a request and review its history. The dashboard kept the existing role-based views. IT Support staff could still find their assigned work under **My Assigned Tickets**.

### 1. Page layout

| File | What changed in the interface |
| --- | --- |
| `templates/index.html` | Sidebar navigation, four summary cards, search controls and a scrollable ticket table |
| `templates/create_ticket.html` | Labelled fields, guidance for writing a ticket and a priority selector |
| `templates/edit_ticket.html` | Priority and status controls alongside the ticket details |
| `templates/ticket_detail.html` | Ticket details, comments, assignment, status controls and activity history grouped into sections |
| `static/style.css` and `static/dropdown.js` | Shared styles and keyboard controls for custom dropdowns |

### 2. How a dropdown submits a value

On the edit page, the button shows the current selection. A hidden input carries the value sent to Flask. Selecting a new priority must update both. When the user reopens a ticket, the form should show the value saved in SQLite.

The create form uses a native select. The dashboard has its own inline dropdown controller. Changes to the shared script therefore need separate checks on each page.

---

# Day 9 – Critical Priority, Assignment Filters & Workload

### 1. What changed

Earlier versions already supported assigning, reassigning and unassigning tickets. Day 9 added a way for admins to see how much work each technician has and find tickets that still need an assignee.

- Added **Critical** above High for major outages.
- Added an **Assigned To** filter with all assignments, unassigned tickets and individual IT Support accounts.
- Added an admin-only **IT Support Workload** table. Selecting a technician's name opens their full ticket list.
- Kept the summary cards and workload counts independent of the ticket list filters.

### 2. One list of priority levels

`app.py` defines the allowed values and exposes them to Jinja.

```python
PRIORITIES = ("Low", "Medium", "High", "Critical")
app.jinja_env.globals["priorities"] = PRIORITIES
```

The create form defaults to Medium. The edit form selects the saved priority. Flask validates both submissions. An invalid priority returns HTTP 400. The dashboard sorts by an explicit ranking because alphabetical order would put Critical before Low when sorting from lowest to highest priority. Equal priorities show the newest ticket ID first.

The existing `priority` column accepts text, so adding Critical did not require rebuilding the table. The dashboard and detail page display Critical in white on dark red.

### 3. Workload calculation

**Active = Open + In Progress.** Resolved tickets remain visible in the history but do not count towards active work. Unassigned tickets have no technician and can be found with the Unassigned filter.

| Example action | Open | In Progress | Resolved | Active |
| --- | ---: | ---: | ---: | ---: |
| Starting workload | 1 | 1 | 1 | 2 |
| Assign one new Open ticket | 2 | 1 | 1 | 3 |
| Move that ticket to In Progress | 1 | 2 | 1 | 3 |
| Resolve that ticket | 1 | 1 | 2 | 2 |

The query starts with IT Support users and uses a `LEFT JOIN` so staff with zero tickets still appear. Counting only matching statuses prevents the empty row from adding a ticket. The following excerpt shows the active count.

```sql
SELECT u.id, u.name,
       COUNT(CASE WHEN t.status IN ('Open', 'In Progress') THEN 1 END) AS active
FROM users AS u
LEFT JOIN tickets AS t ON t.assigned_to = u.id
WHERE u.role = 'IT Support'
GROUP BY u.id, u.name;
```

In `database.py`, a composite index on `tickets(assigned_to, status)` supports the workload query. Schema changes run in an explicit transaction so an error can roll them back.

### 4. Permissions and filters

| Role | Dashboard tickets | Assignment filter and workload | Status update on the detail page |
| --- | --- | --- | --- |
| Admin | All tickets | Available | Any ticket |
| IT Support | Assigned to that account | Hidden | Assigned tickets |
| User | Created by that account | Hidden | Unavailable |

Flask checks the role stored in SQLite. A non-admin who adds `?assigned_to=4` to the URL still gets their usual ticket list. The detail page uses the backend's `can_update_status` flag. The Day 7 concern about edit and delete rights for tickets created by IT Support remains a separate review item.

### 5. Debugging pytest collection

The first full run stopped with `33 items / 3 errors`. Three older test modules imported `app.py` before a test fixture could configure `SMARTDESK_SECRET_KEY`. The 33 collected tests had not run yet.

A test-only setup in a root-level `conftest.py` can supply a key before collection.

```python
import os
import secrets

os.environ.setdefault("SMARTDESK_SECRET_KEY", secrets.token_hex(32))
```

For a normal Flask session, configure the environment separately using the Day 7 PowerShell command. The test setup applies only to pytest.

### 6. Automated test results

```powershell
python -m pytest -v
```

| Test module | Passed | Main coverage |
| --- | ---: | --- |
| `test_assignment.py` | 18 | Changes, audit records, permissions, invalid assignees, filters and workload |
| `test_priority.py` | 15 | Creation, default priority, invalid input, editing, history, filtering and sorting |
| `test_comments.py` | 9 | Comment permissions and validation |
| `test_support_security.py` | 6 | IT Support permissions |
| `test_authorization.py` | 4 | Ticket deletion permissions |
| **Total** | **52** | **All five modules passed** |

The local Windows run and the separate verification run both passed 52 tests. The verification run used temporary SQLite databases and produced one AnyIO plugin deprecation warning.

### 7. Browser checks and limits

Chromium ran against a separate Flask instance with temporary data. A Critical ticket was created, assigned, moved to In Progress, commented on, resolved and deleted. The assigned technician's active count changed from 2 to 3 and returned to 2 after resolution. Another technician received HTTP 403 when opening the ticket.

The edit form retained Critical and In Progress after saving and reopening. Keyboard navigation, Escape, Tab and clicking outside the dropdown were checked. The dashboard had no page-level horizontal overflow at 390, 800, 1200 and 1440 pixels.

Registration, login and logout were tested through HTTP requests. The login and registration page layouts were not available for visual verification. These checks did not use the Windows machine's running server or its live database.

### 8. GitHub checkpoint

Commit `faf2cbb` combined the Day 8 interface redesign with the Day 9 changes. The push to `origin/main` succeeded and the working tree was clean.

---

# Day 10 – Resolution SLA & Deadline Management

SmartDesk now tracks the time from ticket creation to resolution. The dashboard shows which requests need attention, and the detail page shows the deadline and the time taken to resolve a ticket.

### 1. Resolution targets

These project defaults count elapsed hours, including weekends. They measure resolution time and do not track first response.

| Priority | Target | Example deadline for a ticket opened Friday at 14:00 in Perth |
| --- | ---: | --- |
| Critical | 4 hours | Friday 18:00 |
| High | 8 hours | Friday 22:00 |
| Medium | 24 hours | Saturday 14:00 |
| Low | 72 hours | Monday 14:00 |

### 2. Database migration and ticket lifecycle

`database.py` adds nullable `due_at` and `resolved_at` timestamps and an index for active deadlines. SQLite stores UTC timestamps. Flask converts deadlines and resolution times to Perth time (AWST, UTC+8).

- **Migration.** Existing Open and In Progress tickets get deadlines based on their original creation times. An older ticket may already be overdue. Previously resolved tickets without reliable history stay ungraded.
- **Creation.** The insert trigger adds the target duration to `created_at`.
- **Priority change.** An active ticket keeps its original start time. Changing priority after resolution preserves the recorded deadline and result.
- **Resolution.** The status trigger records the current UTC time. A repeat submission with the same status does not reset the timestamp.
- **Reopening.** SmartDesk clears the resolution timestamp and recalculates the deadline from the original creation time and current priority. The ticket leaves the compliance calculation until it is resolved again.

### 3. Status rules in app.py

| Display | Rule |
| --- | --- |
| On Track | More than 3,600 seconds remain |
| Due Soon | Between 0 and 3,600 seconds remain, inclusive |
| Overdue | The deadline has passed and the ticket is active |
| Met SLA | Resolved at or before the deadline |
| Breached SLA | Resolved after the deadline |
| SLA unavailable | The backend returned `Unknown` because timing data was missing or invalid |

For a ticket due at 14:00:00, resolution at 14:00:00 meets the target. Resolution at 14:00:01 breaches it.

**Compliance (%) = 100 × Met SLA / (Met SLA + Breached SLA).** The dashboard rounds to one decimal place. Two on-time resolutions and one late resolution give 66.7%. When there are no graded resolutions, the dashboard displays a dash. Active and ungraded tickets do not affect this percentage.

The summary uses all tickets visible to the signed-in account before search and list filters. Admins see all tickets, users see their own, and IT Support staff see assigned work.

### 4. Dashboard, detail page and countdown

| File | Responsibility |
| --- | --- |
| `templates/index.html` | Summary counts, compliance, per-ticket deadlines and countdowns |
| `templates/ticket_detail.html` | Deadline, status, resolution time and elapsed duration |
| `static/style.css` | Shared colours, numeric spacing and responsive layout |
| `static/sla.js` | One shared countdown controller for both pages |

The server supplies signed seconds remaining. The browser subtracts elapsed time from this starting value, so a delayed timer callback does not lose a second on every tick. When a hidden tab becomes visible, the script recalculates the display.

Durations below 24 hours use hours, minutes and seconds. Longer durations use days, hours and minutes. For example, 246:26:10 late appears as **10d 6h 26m overdue**.

Countdowns and active ticket labels change while the page is open. Summary counts and changes made by other users require a page reload. A resolved ticket shows its recorded duration instead of an active countdown.

### 5. Automated verification

`test_sla.py` uses temporary SQLite files. The tests cover the following cases.

| Coverage | Passed |
| --- | ---: |
| Four priorities across New Year | 4 |
| Warning thresholds for Open and In Progress | 8 |
| Before, exactly at and after the resolution deadline | 3 |
| Perth date rollover | 1 |
| Priority changes and reopening | 1 |
| Repeated migration of an older database | 1 |
| Missing results and percentage rounding | 2 |
| Role visibility and summary independence from filters | 4 |
| **New SLA tests** | **24** |

The separate verification environment passed all 76 tests across six modules, including the previous 52 tests. AnyIO emitted one pytest deprecation warning. During test development, the status trigger overwrote a fixed completion time. The fixture now sets the historical timestamp after the status change, keeping boundary checks deterministic.

Chromium checks covered automatic transitions to Overdue, resolved and ungraded states, the duration format, consistent badge colours and page widths from 360 to 1440 pixels.

### 6. Local verification and publication

In PowerShell, run these commands from the project root with the virtual environment active. Older tests import Flask during collection, so configure the key before starting pytest.

```powershell
if (-not $env:SMARTDESK_SECRET_KEY) {
    $env:SMARTDESK_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
}
python -m pytest -q
git status --short --branch
```

The local database initialized successfully. Git reported a clean working tree on main, in sync with origin/main. The Day 11 Windows run subsequently passed the entire suite, including the 24 SLA tests.

---

# Day 11 – Email Notifications

### 1. From ticket changes to email

SQLite triggers create queue records in the same transaction as the ticket change. If a change is rolled back, its notification is rolled back too. The Flask request can finish without waiting for Gmail. A separate worker checks the queue and handles delivery.

| Event | Recipient |
| --- | --- |
| Ticket created | Ticket owner |
| Assigned or reassigned | Newly assigned IT Support account |
| Status changed or resolved | Ticket owner, with one event for resolution |
| New comment | Owner and assigned technician, excluding the author |
| SLA due within one hour | Assigned technician |
| SLA overdue | Assigned technician, if any, and administrators |

The worker scans every 60 seconds while running. A ticket that passes the deadline between scans may go directly to Overdue. The database uses a unique ticket, event type, event key and recipient combination to avoid duplicate queue entries. SLA alerts use the deadline as their event key. Deleting a ticket removes its notification records.

### 2. Implementation

| File | Responsibility |
| --- | --- |
| `database.py` | Queue schema, triggers and indexes |
| `setup_env.py` | Local setup, secret generation and dotenv configuration |
| `email_service.py` | Recipient checks, plain text and HTML messages, SMTP delivery and attempt tracking |
| `templates/email_template.html` | Email layout with dynamic colours and escaped attributes |
| `app.py`, `templates/index.html`, `templates/notifications.html` | Admin-only notification history, filters, pagination and read-only previews |
| `notification_worker.py` | One-off or continuous scans, SLA alerts and isolated self-test |
| `test_notifications.py` | Temporary SQLite databases and mocked SMTP tests |

### 3. Local workflow

Keep credentials in the local `.env` file. Only the blank `.env.example` belongs in Git. The default mode is `SMARTDESK_EMAIL_MODE=preview`. Run commands from the project root with the virtual environment active.

```powershell
python email_service.py --preview ticket_created
python notification_worker.py --once
python -m pytest -q
```

The first command writes a fictional HTML preview. The second scans real local tickets and can add or cancel SLA alerts, but sends no mail. Pending previews stay pending with zero delivery attempts. The admin page shows creation times in UTC.

The separate `python notification_worker.py --test-self` command sends one real email to the configured sender, even in preview mode. It bypasses the queue. Live queue delivery requires both SMTP mode and the worker's explicit send option. Check every pending recipient before enabling it, especially on databases containing demo accounts.

### 4. Troubleshooting and delivery limits

- VS Code flagged nine CSS diagnostics where Jinja expressions were embedded in inline styles. Rendering the attributes with Jinja's xmlattr filter cleared the diagnostics. All seven email layouts matched the earlier renders at two screen widths.
- The worker rechecks recipient eligibility before sending. It skips rows already marked sent. Failed rows and interrupted sending rows require review before any manual retry because SMTP acceptance can be uncertain.
- The history page is restricted to admins. A preview renders the current template without submitting a message or changing its attempt count.

### 5. Verification

| Check | Result |
| --- | --- |
| Ticket #18 | Five pending notifications for creation, assignment, status change, comment and resolution. All had zero attempts. |
| Gmail self-test | Received in the sender's inbox. No ticket content was included. |
| Existing tests | 52 core and priority tests plus 24 SLA tests passed. |
| Notification tests | 21 passed, including role checks, SLA recipients, preview isolation and duplicate prevention. |
| Full test suite | 97 passed on Windows and in the separate verification environment. The latter reported one AnyIO deprecation warning. |

SMTP delivery of queued ticket messages was tested with a mock. The Gmail self-test confirms the sender connection only. Live delivery to other recipients remains unverified.

---

# Day 12 – Analytics and reporting

Admins can open `/analytics` and download the filtered results from `/analytics/export.csv`. Both routes check admin access. The dashboard and export share the reporting logic in `reporting.py`.

## Reading the dashboard

- Filter by ticket creation date using Perth calendar days. Choose 7, 30 or 90 days including today, or all time.
- All time includes undated tickets in totals. The creation chart needs a valid date.
- Review priority, active workload, deadlines, SLA compliance and average resolution time. Tickets without a graded SLA outcome do not contribute to the compliance rate.
- The staff table groups tickets by current assignee. A reassignment can change these counts. They do not identify who resolved each ticket.
- CSV exports omit email addresses and ticket descriptions.

## Verification

The 97 existing tests and 14 analytics tests passed in the verification environment. Chromium checks covered widths from 360 to 1440 pixels and compared the seven-day export with the dashboard using sample data.

# Project Summary Through Day 12

SmartDesk supports ticket workflows, workload reporting, resolution deadlines, an email queue with admin previews and filtered analytics with CSV export. Before production use, review authorization, CSRF protection, recipient verification and recovery of interrupted deliveries.

---

# Day 13 – Ticket attachments

- Added private image previews and downloads on the ticket detail page. The file list reads metadata without fetching binary content.
- Validated up to five files per batch and 5 MiB per file. Tested malformed content, oversized uploads, duplicate names and unsupported formats.
- Stored files in SQLite with cascading deletion. File changes and activity entries commit together.
- Checked the current ticket owner, assigned technician and Admin role on every request. Attachment forms use a session token.
- Verified upload, preview, download and deletion in Chromium at 390 and 1440 pixels.

# Day 14 – Integration, recovery and release checks

- Added an end-to-end Flask test for registration, login, ticket creation, upload, assignment, comment, resolution, notification queue and CSV export.
- Added a SQLite backup utility with integrity and reference checks. Tested reading a saved file from a snapshot after deleting the original ticket.
- Configured GitHub Actions for Python 3.12 and 3.13. Hosted runs require a push to GitHub.
- Rewrote the README with upgrade, demo, reporting, backup and recovery instructions.
- The clean Python 3.12 environment passed 134 tests, including 23 new cases. No live mail was sent during these checks.
