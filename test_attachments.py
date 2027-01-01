"""Day 13 attachment checks and Day 14 workflow regression."""
from contextlib import closing
from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfWriter

import database

URL = "/tickets/1/files"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("SMARTDESK_SECRET_KEY", "isolated")
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "test.db"))
    import app
    monkeypatch.setitem(app.app.config, "TESTING", True)
    database.init_db()
    with closing(database.get_connection()) as db:
        db.executescript("""
            INSERT INTO users (name,email,role) VALUES
            ('Owner','o@example.test','User'), ('Other','u@example.test','User'),
            ('Staff','s@example.test','IT Support'), ('Admin','a@example.test','Admin');
            INSERT INTO tickets(title,description,user_id,assigned_to) VALUES
            ('Printer','Offline',1,3), ('Display','Blank',1,NULL);
        """)
        client = app.app.test_client()
        login(client, 1)
        yield client, db


def login(c, uid):
    with c.session_transaction() as s:
        s.clear()
        if uid:
            s.update(user_id=uid, role="Admin")


def token(c, ticket=1):
    assert c.get(f"/tickets/{ticket}").status_code == 200
    with c.session_transaction() as s:
        return s["file_token"]


def upload(c, *files, ticket=1):
    data = {"file_token": token(c, ticket), "files": [(BytesIO(b), n) for n, b in files]}
    return c.post(f"/tickets/{ticket}/files", data=data)


def image(fmt):
    b = BytesIO()
    Image.new("RGB", (5, 5)).save(b, fmt)
    return b.getvalue()


def test_batch_preview_and_download(env):
    c, db = env
    pdf = PdfWriter()
    pdf.add_blank_page(width=60, height=80)
    b = BytesIO()
    pdf.write(b)
    files = [("Ảnh.png", image("PNG")), ("photo.JPG", image("JPEG")),
             ("form.pdf", b.getvalue()), ("notes.txt", b"ok")]
    assert upload(c, *files).status_code == 303
    assert "Ảnh.png" in c.get("/tickets/1").text
    for i, (_, content) in enumerate(files, 1):
        url = URL + "/" + str(i)
        response = c.get(url)
        assert response.data == content
        assert response.headers["Content-Disposition"].startswith("attachment")
        assert "no-store" in response.headers["Cache-Control"]
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        expected = "inline" if i <= 2 else "attachment"
        assert c.get(url + "?preview=1").headers["Content-Disposition"].startswith(expected)
    assert db.execute("SELECT COUNT(*) FROM ticket_activities").fetchone()[0] == 4


@pytest.mark.parametrize("name,data", [
    ("bad.svg", b"<svg/>"), ("a.pdf", b"wrong"), ("a.png", b"text"), ("a.jpg", image("PNG")),
    ("a.txt", b"\xff"), ("a.txt", b"a\0b"), ("../x.txt", b"x"), ("empty.txt", b""),
    ("large.txt", b"x" * (5242880 + 1)), ("bad.pdf", b"%PDF-1.4\n%%EOF")
])
def test_reject_whole_batch(env, name, data):
    c, db = env
    upload(c, ("first.txt", b"ok"), (name, data))
    assert "No files were saved" in c.get("/tickets/1").text
    assert not db.execute("SELECT id FROM ticket_files").fetchall()
    assert not db.execute("SELECT id FROM ticket_activities").fetchall()


def test_limits_and_duplicate_names(env):
    c, db = env
    upload(c, *[("same.txt", b"a")] * 6)
    assert not db.execute("SELECT id FROM ticket_files").fetchall()
    upload(c, ("same.txt", b"a"*5242880), ("same.txt", b"b"))
    assert len(c.get(URL+"/1").data) == 5242880
    assert c.get(URL+"/2").data == b"b"


@pytest.mark.parametrize("uid,read,delete", [(None,302,302),(1,200,303),(2,403,403),(3,200,403),(4,200,303)])
def test_file_permissions(env, uid, read, delete):
    c, db = env
    upload(c, ("a.txt", b"ok"))
    login(c, uid)
    with c.session_transaction() as s:
        s["file_token"] = "test"
    assert c.get(URL+"/1").status_code == read
    assert c.post(URL+"/1/delete", data={"file_token":"test"}).status_code == delete
    assert bool(db.execute("SELECT id FROM ticket_files").fetchone()) == (delete != 303)


def test_reassignment_and_wrong_ticket(env):
    c, db = env
    login(c, 3)
    upload(c, ("a.txt", b"ok"))
    assert c.get(URL+"/1").status_code == 200
    key = token(c)
    db.execute("UPDATE tickets SET assigned_to=NULL")
    db.commit()
    assert c.get(URL+"/1?preview=1").status_code == 403
    assert c.post(URL, data={"file_token": key}).status_code == 403
    assert c.post(URL+"/1/delete", data={"file_token": key}).status_code == 403
    login(c, 1)
    assert c.get("/tickets/2/files/1").status_code == 404
    assert c.post("/tickets/2/files/1/delete", data={"file_token":token(c)}).status_code == 404


def test_missing_or_wrong_token(env):
    c, _ = env
    upload(c, ("a.txt", b"ok"))
    assert c.post(URL).status_code == 403
    assert c.post(URL+"/1/delete", data={"file_token":"wrong"}).status_code == 403
    assert c.get(URL+"/1/delete").status_code == 405


def test_upgrade_and_cascade(env):
    c, db = env
    db.execute("DROP TABLE ticket_files")
    db.commit()
    database.init_db()
    upload(c, ("a.txt", b"ok"))
    database.init_db()
    assert c.get(URL+"/1").data == b"ok"
    assert c.post("/tickets/1/delete").status_code == 302
    assert not db.execute("SELECT id FROM ticket_files").fetchall()


def test_registration_to_resolution_export(env):
    c, db = env
    login(c, None)
    auth = dict(email="new@example.test", password="test-fixture-only")
    assert c.post("/register", data=dict(**auth, name="New", confirm_password=auth["password"])).status_code == 302
    assert c.post("/login", data=auth).status_code == 302
    assert c.post("/tickets/new", data=dict(title="Router", description="Offline", priority="Critical")).status_code == 302
    assert upload(c, ("log.txt", b"private log"), ticket=3).status_code == 303
    login(c, 4)
    assert c.post("/tickets/3/assign", data={"assigned_to":"3"}).status_code == 302
    login(c, 3)
    assert c.get("/tickets/3/files/1").data == b"private log"
    assert c.post("/tickets/3/comments", data={"content":"Fixed"}).status_code == 302
    assert c.post("/tickets/3/status", data={"status":"Resolved"}).status_code == 302
    assert db.execute("SELECT status FROM tickets WHERE id=3").fetchone()[0] == "Resolved"
    assert db.execute("SELECT COUNT(*) FROM email_notifications WHERE ticket_id=3").fetchone()[0] >= 2
    login(c, 4)
    csv = c.get("/analytics/export.csv?period=all").text
    assert "Router" in csv and "private log" not in csv


def test_backup_restores_attachments(env, tmp_path, monkeypatch):
    from backup_db import backup
    c, db = env
    upload(c, ("readme.txt", b"recover me"))
    path = backup(tmp_path / "snapshots")
    c.post("/tickets/1/delete")
    assert path != backup(tmp_path / "snapshots")
    assert not db.execute("SELECT id FROM ticket_files").fetchone()
    monkeypatch.setattr(database, "DB_NAME", str(path))
    assert c.get(URL + "/1").data == b"recover me"


def test_backup_missing_source(monkeypatch, tmp_path):
    from backup_db import backup
    missing = tmp_path / "missing.db"
    monkeypatch.setattr(database, "DB_NAME", str(missing))
    with pytest.raises(FileNotFoundError):
        backup(tmp_path)
    assert not missing.exists()
