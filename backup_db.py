"""Create a verified SQLite snapshot outside the project by default."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile

import database


def backup(folder=None):
    source = Path(database.DB_NAME).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"No database at {source}. Run from the SmartDesk folder.")
    folder = Path(folder) if folder else Path.home() / "SmartDeskBackups"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("SELECT id FROM tickets LIMIT 1")
        with tempfile.NamedTemporaryFile(dir=folder, prefix=f"SmartDesk-{stamp}-",
                                         suffix=".db", delete=False) as temp:
            target = Path(temp.name)
        try:
            with closing(sqlite3.connect(target)) as copy:
                db.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise RuntimeError("Backup integrity check failed")
                if copy.execute("PRAGMA foreign_key_check").fetchone():
                    raise RuntimeError("Backup contains invalid references")
        except BaseException:
            target.unlink(missing_ok=True)
            raise
    return target


if __name__ == "__main__":
    print("Verified backup saved to", backup())
