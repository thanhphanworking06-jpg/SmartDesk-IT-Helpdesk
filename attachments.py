"""Private ticket files. Keep binary data and its audit entry in one transaction."""
from contextlib import closing
from io import BytesIO
from pathlib import PurePosixPath
import secrets
import unicodedata

from flask import abort, flash, redirect, request, send_file, session, url_for
from PIL import Image
from pypdf import PdfReader
from database import get_connection

LIMIT = 5 * 1024**2
TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".pdf": "application/pdf", ".txt": "text/plain"}


def token():
    if "file_token" not in session:
        session["file_token"] = secrets.token_hex(32)
    return session["file_token"]


def verify_form():
    request.max_content_length = LIMIT * 5 + 128 * 1024
    request.max_form_parts = 10
    expected = session.get("file_token")
    supplied = request.form.get("file_token", "")
    if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
        abort(403)


def list_files(db, ticket_id):
    return db.execute("""
        SELECT f.id, f.uploader, f.filename, f.mime, length(f.content) AS size,
               f.created_at, u.name
        FROM ticket_files f JOIN users u ON u.id=f.uploader
        WHERE f.ticket_id=? ORDER BY f.id DESC
    """, (ticket_id,)).fetchall()


def authorize(db, ticket_id):
    uid = session["user_id"]
    row = db.execute("""
        SELECT t.user_id, t.assigned_to, u.role
        FROM tickets t JOIN users u ON u.id=? WHERE t.id=?
    """, (uid, ticket_id)).fetchone()
    if not row:
        abort(404)
    if (row["role"] != "Admin" and row["user_id"] != uid
            and not (row["role"] == "IT Support" and row["assigned_to"] == uid)):
        abort(403)
    return row["role"]


def validate(file):
    name = unicodedata.normalize("NFC", file.filename or "")
    if (not name or len(name) > 150 or name != name.strip()
            or any(c in '/\\:*?"<>|' or unicodedata.category(c).startswith("C") for c in name)):
        raise ValueError("Use a short filename without paths or special characters.")
    mime = TYPES.get(PurePosixPath(name).suffix.lower())
    if not mime:
        raise ValueError("Choose a PNG, JPEG, PDF or UTF-8 TXT file.")
    data = file.read(LIMIT + 1)
    if not data or len(data) > LIMIT:
        raise ValueError("Each file must contain data and be at most 5 MB.")
    try:
        if mime.startswith("image/"):
            fmt = "PNG" if mime == "image/png" else "JPEG"
            with Image.open(BytesIO(data), formats=[fmt]) as im:
                if im.width * im.height > 16_000_000 or getattr(im, "is_animated", False):
                    raise ValueError
                im.verify()
            with Image.open(BytesIO(data), formats=[fmt]) as im:
                im.load()
        elif mime == "application/pdf":
            if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
                raise ValueError
            pdf = PdfReader(BytesIO(data), strict=True)
            if pdf.is_encrypted or pdf.root_object.get("/Type") != "/Catalog" or not pdf.pages:
                raise ValueError
        else:
            if any(ord(c) < 32 and c not in "\r\n\t" for c in data.decode("utf-8")):
                raise ValueError
    except Exception as exc:
        raise ValueError("Check file contents, format and size. Use a still image up to 16 MP or an unlocked PDF.") from exc
    return name, mime, data


def record(db, ticket_id, action, name):
    db.execute("""INSERT INTO ticket_activities(ticket_id,user_id,action,details)
                  VALUES(?,?,?,?)""", (ticket_id, session["user_id"], action, f"{action}: {name}"))


def back(ticket_id):
    return redirect(url_for("ticket_detail", ticket_id=ticket_id, _anchor="attachments"), 303)


def install(app, login_required):
    @app.post("/tickets/<int:ticket_id>/files")
    @login_required
    def upload_files(ticket_id):
        with closing(get_connection()) as db, db:
            authorize(db, ticket_id)
            verify_form()
            files = request.files.getlist("files")
            if not 1 <= len(files) <= 5:
                flash("Choose between one and five files.", "file-error")
                return back(ticket_id)
            try:
                batch = [validate(f) for f in files]
            except ValueError as exc:
                flash(str(exc) + " No files were saved.", "file-error")
                return back(ticket_id)
            db.execute("BEGIN IMMEDIATE")
            authorize(db, ticket_id)
            for name, mime, data in batch:
                db.execute("""INSERT INTO ticket_files(ticket_id,uploader,filename,mime,content)
                              VALUES(?,?,?,?,?)""", (ticket_id, session["user_id"], name, mime, data))
                record(db, ticket_id, "Attachment added", name)
        flash(f"Uploaded {len(batch)} file(s).", "file-ok")
        return back(ticket_id)

    @app.get("/tickets/<int:ticket_id>/files/<int:file_id>")
    @login_required
    def get_file(ticket_id, file_id):
        with closing(get_connection()) as db:
            db.execute("BEGIN")
            authorize(db, ticket_id)
            row = db.execute("SELECT filename,mime,content FROM ticket_files WHERE ticket_id=? AND id=?",
                             (ticket_id, file_id)).fetchone()
            if not row:
                abort(404)
        inline = request.args.get("preview") == "1" and row["mime"].startswith("image/")
        response = send_file(BytesIO(row["content"]), mimetype=row["mime"],
                             download_name=row["filename"], as_attachment=not inline)
        response.headers.update({"Cache-Control": "private, no-store",
                                 "X-Content-Type-Options": "nosniff",
                                 "Content-Security-Policy": "default-src 'none'; sandbox"})
        return response

    @app.post("/tickets/<int:ticket_id>/files/<int:file_id>/delete")
    @login_required
    def delete_file(ticket_id, file_id):
        verify_form()
        with closing(get_connection()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            role = authorize(db, ticket_id)
            row = db.execute("SELECT uploader,filename FROM ticket_files WHERE ticket_id=? AND id=?",
                             (ticket_id, file_id)).fetchone()
            if not row:
                abort(404)
            if role != "Admin" and row["uploader"] != session["user_id"]:
                abort(403)
            db.execute("DELETE FROM ticket_files WHERE id=?", (file_id,))
            record(db, ticket_id, "Attachment deleted", row["filename"])
        flash("Attachment deleted.", "file-ok")
        return back(ticket_id)
