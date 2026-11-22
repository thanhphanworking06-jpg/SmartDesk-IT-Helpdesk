# SmartDesk â€“ IT Helpdesk Ticket Management System

SmartDesk is a web-based IT helpdesk application built with **Python, Flask, SQLite, HTML, CSS, and JavaScript**. Users can submit and track support tickets, while administrators and assigned IT support staff can manage ticket workflows.

## Features

- Registration, login, and logout with hashed passwords
- Role-based access for **User**, **Admin**, and **IT Support**
- Ticket creation, viewing, editing, and deletion with authorization checks
- Search, filtering, sorting, and dashboard statistics
- Admin assignment, reassignment, and unassignment of IT support staff
- Status updates by administrators and assigned IT support staff
- Ticket comments and activity history
- Automated authorization and security tests with pytest

## Technology stack

| Layer | Technologies |
| --- | --- |
| Backend | Python, Flask |
| Database | SQLite |
| Frontend | HTML, CSS, JavaScript, Jinja templates |
| Authentication | Flask sessions, Werkzeug password hashing |
| Testing | pytest |

## Project structure

```text
IT-Helpdesk-System/
â”œâ”€â”€ app.py
â”œâ”€â”€ database.py
â”œâ”€â”€ requirements.txt
â”œâ”€â”€ README.md
â”œâ”€â”€ .gitignore
â”œâ”€â”€ static/
â”‚   â”œâ”€â”€ style.css
â”‚   â””â”€â”€ dropdown.js
â”œâ”€â”€ templates/
â”‚   â”œâ”€â”€ index.html
â”‚   â”œâ”€â”€ login.html
â”‚   â”œâ”€â”€ register.html
â”‚   â”œâ”€â”€ create_ticket.html
â”‚   â”œâ”€â”€ edit_ticket.html
â”‚   â””â”€â”€ ticket_detail.html
â”œâ”€â”€ test_assignment.py
â”œâ”€â”€ test_authorization.py
â”œâ”€â”€ test_comments.py
â”œâ”€â”€ test_support_security.py
â””â”€â”€ docs/
    â””â”€â”€ Note.md
```

The tree shows the main application and documentation files. Local files such as `.venv/`, `helpdesk.db`, and caches are excluded from Git. Optional development scripts may also be present.

## Local setup (Windows PowerShell)

1. Clone the repository and open the project directory:

   ```powershell
   git clone https://github.com/<your-username>/SmartDesk-IT-Helpdesk.git
   cd SmartDesk-IT-Helpdesk
   ```

   Replace `<your-username>` with your GitHub username, or use the repository's actual clone URL.

2. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Set a secret key for this terminal session:

   ```powershell
   $env:SMARTDESK_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
   ```

   For regular use, configure a **persistent private secret key**. Changing the key invalidates existing sessions. Never commit the key or an `.env` file containing it.

5. Initialize the database and start the application:

   ```powershell
   python database.py
   python app.py
   ```

6. Open <http://127.0.0.1:5000> in your browser. Register an account to get started. New accounts receive the **User** role; privileged roles are not self-service.

## Roles and permissions

| Action | User | Admin | IT Support |
| --- | --- | --- | --- |
| Create ticket | Yes | Yes | Yes (authenticated) |
| View tickets | Own | All | Assigned |
| Assign IT support | No | Yes | No |
| Update status via status endpoint | No | Yes | Assigned |
| Add comments | Own | All | Assigned |
| Edit/delete ticket | Owner | All | Owner under current rule |

**Note:** Editing and deletion currently follow an owner-or-admin authorization rule. Review this behavior against the intended IT Support policy before public deployment.

## Automated tests

With the virtual environment active and `SMARTDESK_SECRET_KEY` set, run:

```powershell
python -m pytest -v
```

The latest locally reported run completed with **23 passed**, covering:

| Test file | Passed |
| --- | ---: |
| `test_assignment.py` | 4 |
| `test_comments.py` | 9 |
| `test_support_security.py` | 6 |
| `test_authorization.py` | 4 |
| **Total** | **23** |

Re-run the tests after changing application or database code. Automated tests do not replace manual browser testing.

## Security and deployment notes

SmartDesk is currently intended for **local development and portfolio demonstration**. Passwords are hashed and the application requires a `SMARTDESK_SECRET_KEY` environment variable. **CSRF protection is not yet implemented** for POST forms. Before public deployment, add CSRF protection, review authorization rules, configure secure cookies and production hosting, and run security and functional tests again.

Do not commit `helpdesk.db`, `.env`, credentials, or other private data.

## Development status

Day 7 backend/database cleanup and automated testing are complete. Browser-based verification and final GitHub publishing should be completed separately. See `docs/Note.md` for development notes.