# SmartDesk | IT Helpdesk

SmartDesk is a Flask application for tracking IT support requests from the first report to resolution. A requester can attach a screenshot, an administrator can assign the ticket, and a technician can document the fix. The ticket history keeps those actions together.

**Python 3.12 / 3.13** · **Flask** · **SQLite** · **Jinja** · **pytest**

[Setup](#setup) · [Demo walkthrough](#demo-walkthrough) · [Attachments](#attachments) · [Reporting](#reporting) · [Backup and recovery](#backup-and-recovery) · [Development journal](docs/Note.md)

## What each role can do

| Role | Dashboard | Main actions |
| --- | --- | --- |
| User | Own requests | Create, edit and delete own tickets, add comments and attach evidence |
| IT Support | Assigned tickets | Review evidence, comment and change the status of assigned tickets |
| Admin | All tickets | Assign work, update tickets, review notifications and export analytics |

Registration creates a User account. A ticket owner retains access to their ticket. A technician who is neither the owner nor the current assignee loses access after reassignment.

## Setup

Run commands from the repository root in PowerShell. Use a virtual environment. SQLite is included with Python.

### Upgrade from Day 12

Stop Flask and the notification worker. Keep your existing `.env` and `helpdesk.db`. Merge the update into the project root, alongside `app.py`. The update contains changed files only. If you maintain custom dependencies, merge them into `requirements.txt`.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python backup_db.py
python database.py
python -m pytest -q
python app.py
```

Check that the backup succeeded before running the migration. The migration adds `ticket_files` to the existing database. It can run more than once. Do not delete the old database or regenerate the session key.

### Fresh installation from the complete repository

```powershell
git clone https://github.com/thanhphanworking06-jpg/SmartDesk-IT-Helpdesk.git
cd SmartDesk-IT-Helpdesk
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -c "from pathlib import Path; import secrets; Path('.env').open('x', encoding='utf-8').write('SMARTDESK_SECRET_KEY='+secrets.token_hex(32)+'\nSMARTDESK_EMAIL_MODE=preview\n')"
python database.py
python -m pytest -q
python app.py
```

The configuration command creates a local file once and refuses to overwrite an existing one. Open [SmartDesk](http://127.0.0.1:5000/) and select **Register**. Use separate accounts to demonstrate each role.

For a new local demo database, register three accounts first. To promote two of them, stop Flask and run the following command once for each account. Check the email carefully. Restart Flask and sign in again.

```powershell
python -c "import sqlite3; db=sqlite3.connect('helpdesk.db'); email=input('Registered email: ').strip().lower(); role={'1':'Admin','2':'IT Support'}[input('1 Admin, 2 IT Support: ')]; print('Accounts changed:',db.execute('UPDATE users SET role=? WHERE email=? AND role=?',(role,email,'User')).rowcount); db.commit(); db.close()"
```

## Demo walkthrough

1. **User** — Create a High priority ticket titled *VPN disconnects after sign-in*. Open it and upload a screenshot and a short text log under **Attachments**.
2. **Admin** — Assign the ticket to a technician. Check the assignment in the activity history.
3. **IT Support** — Set the ticket to *In Progress*, preview the screenshot, add a comment explaining the fix and mark it *Resolved*.
4. **Admin** — Open [Analytics & Reports](http://127.0.0.1:5000/analytics), select **7 days** and export the CSV. Check the ticket ID and resolution result.
5. **Admin** — Review [Email Notifications](http://127.0.0.1:5000/notifications). Preview a message without sending it.

## Attachments

The ticket detail page accepts up to five files per upload. Each file must be nonempty and no larger than 5 MiB. A rejected file prevents the whole batch from being saved.

| Format | Validation | Access |
| --- | --- | --- |
| PNG, JPG, JPEG | Pillow checks the format and decodes a still image of up to 16 megapixels | Preview and download |
| PDF | pypdf parses an unencrypted document with at least one page | Download |
| TXT | UTF-8 text with restricted control characters | Download |

SQLite stores file content alongside its ticket reference. Each download or preview checks current access. Only the uploader with continuing ticket access or an Admin can delete a file. Uploads and deletions appear in the activity history. Deleting the ticket removes its attachments. Files are excluded from notification emails and CSV exports.

## Reporting

The dashboard supports search, filtering, sorting and workload review. The analytics date filter uses **ticket creation dates in Perth time** (AWST, UTC+8). Select 7, 30 or 90 days including today, or all time. The CSV uses the same filter.

| Priority | Resolution target |
| --- | ---: |
| Critical | 4 hours |
| High | 8 hours |
| Medium | 24 hours |
| Low | 72 hours |

Targets count elapsed time, including weekends. Active overdue tickets appear separately from SLA compliance. For example, one on-time resolution and four overdue open tickets can display 100% compliance because only one resolution was assessed. Average resolution time uses tickets with valid timestamps. Workload groups tickets by current assignee, who may differ from the person who resolved them.

## Email notifications

The worker handles queued notifications and SLA scans separately from Flask. Keep `SMARTDESK_EMAIL_MODE=preview` during development.

```powershell
python notification_worker.py --once
```

For live delivery, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, `SMTP_PASSWORD` and `SMTP_FROM` locally. Set `SMARTDESK_EMAIL_MODE=smtp` only after reviewing recipients. The `--test-self` option sends a real test message. The `--once --send` combination attempts delivery of eligible pending notifications. Review uncertain delivery attempts before retrying.

## Backup and recovery

Run `python backup_db.py` from the project root. The script creates a uniquely named snapshot under `SmartDeskBackups` in your home directory, checks SQLite integrity and foreign keys, and prints the path. The snapshot contains private tickets, password hashes and file contents. Restrict access and keep backups outside Git. Save configuration separately.

To restore, stop Flask and the worker, preserve the current database and any SQLite sidecar files together in a separate folder, then copy the selected snapshot into the project root as `helpdesk.db`. Run `python database.py` and restart Flask. Check a known ticket and its attachment before enabling any live email delivery. Restoring an older queue can bring back pending messages.

## Tests and continuous integration

```powershell
python -m pytest -q
python -m pytest test_attachments.py -v
```

The Day 14 verification run passed **134 tests** on Python 3.12. The suite covers ticket ownership, assignment, comments, priority, SLA calculations, notification handling, analytics, attachment permissions and recovery. A workflow test follows a new account through ticket creation, assignment, resolution and CSV export.

[GitHub Actions](.github/workflows/tests.yml) is configured to run pytest on Python 3.12 and 3.13 for pushes, pull requests and manual runs. It generates a temporary session key and uses preview mode. Check the Actions tab for results after pushing.

## Project map

| Path | Responsibility |
| --- | --- |
| `app.py` | Flask routes, sessions, ticket workflows and access checks |
| `database.py` | SQLite schema, migrations, SLA and notification triggers |
| `attachments.py` | File validation, permissions, download and deletion |
| `reporting.py` | Metrics, time filters and CSV generation |
| `email_service.py`, `notification_worker.py` | Email rendering and queue processing |
| `templates/`, `static/` | HTML templates, styling and browser behaviour |
| `backup_db.py` | Verified SQLite snapshots |
| `test_*.py` | Automated regression tests |

## Deployment boundaries

This project is intended for local demonstrations. Before public deployment, review all state-changing forms for CSRF coverage, configure HTTPS and secure cookies, use a production WSGI server, and add rate limits, storage quotas and malware scanning. File format checks cannot detect all malicious content. SQLite backups include every attachment, so monitor database growth. Keep credentials, databases and backups out of source control.
