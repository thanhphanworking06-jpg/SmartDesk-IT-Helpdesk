"""Run once from the SmartDesk project: python setup_env.py

Creates local settings, enables python-dotenv in the two entry points and
records the dependency. Does not send mail or contact an SMTP server.
"""
from pathlib import Path
import os
import re
import secrets
import subprocess
import sys

try:
    from dotenv import dotenv_values
except ImportError:
    sys.exit("Run python -m pip install python-dotenv first.")

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".env"
TEMPLATE = """# Local SmartDesk configuration. Never commit this file.
SMARTDESK_SECRET_KEY=
SMARTDESK_EMAIL_MODE=preview
SMTP_HOST=
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM=
"""
LOADER = """# Load SmartDesk settings before reading configuration.
from pathlib import Path as _SmartDeskPath
from dotenv import load_dotenv as _load_smartdesk_env

_load_smartdesk_env(_SmartDeskPath(__file__).with_name(".env"), override=False, interpolate=False)
"""


def append_text(path, text):
    with path.open("a", encoding="utf-8") as stream:
        if stream.tell():
            stream.write("\n")
        stream.write(text)


def main():
    changes = {}
    for name in ("app.py", "email_service.py"):
        path = ROOT / name
        if not path.is_file():
            sys.exit(f"Place setup_env.py beside {name}.")
        raw = path.read_bytes()
        source = raw.decode("utf-8")
        if "_load_smartdesk_env(" in source:
            continue
        marker = "import os\r\n" if "import os\r\n" in source else "import os\n"
        if marker not in source or "load_dotenv(" in source:
            sys.exit(f"Please review the existing configuration in {name}. No files changed.")
        newline = marker[len("import os"):]
        updated = source.replace(marker, marker + LOADER.replace("\n", newline), 1)
        compile(updated, name, "exec")
        changes[path] = updated.encode("utf-8")

    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True).returncode

    if git("rev-parse", "--is-inside-work-tree") == 0:
        if git("ls-files", "--error-unmatch", "--", ".env") == 0:
            sys.exit("Stop: Git already tracks .env. Remove it from tracking before setup.")
        if git("check-ignore", "-q", "--", ".env") != 0:
            append_text(ROOT / ".gitignore", ".env\n")
        if git("check-ignore", "-q", "--", ".env") != 0:
            sys.exit("Could not verify that Git ignores .env.")
    else:
        ignored = ROOT / ".gitignore"
        if not ignored.exists() or ".env" not in ignored.read_text().splitlines():
            append_text(ignored, ".env\n")

    if ENV.is_symlink():
        sys.exit("Expected a regular .env file.")
    existing = dotenv_values(ENV, interpolate=False) if ENV.exists() else {}
    if not ENV.exists():
        fd = os.open(ENV, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(TEMPLATE.replace("SMARTDESK_SECRET_KEY=", "SMARTDESK_SECRET_KEY=" + secrets.token_hex(32)))
    else:
        additions = []
        for line in TEMPLATE.splitlines():
            key = line.partition("=")[0]
            if "=" not in line or key in existing:
                continue
            additions.append(line + (secrets.token_hex(32) if key == "SMARTDESK_SECRET_KEY" else ""))
        if additions:
            append_text(ENV, "\n".join(additions) + "\n")
    config = dotenv_values(ENV, interpolate=False)
    if not config.get("SMARTDESK_SECRET_KEY"):
        sys.exit("Existing SMARTDESK_SECRET_KEY is empty. Set it privately in .env and rerun.")
    example = ROOT / ".env.example"
    if not example.exists():
        example.write_text(TEMPLATE.replace("Never commit this file.", "Copy to .env and configure locally."), encoding="utf-8")
    requirements = ROOT / "requirements.txt"
    deps = requirements.read_text(encoding="utf-8-sig") if requirements.exists() else ""
    if not re.search(r"(?im)^\s*python[-_]dotenv\b", deps):
        append_text(requirements, "python-dotenv>=1.0,<2\n")
    for path, data in changes.items():
        path.write_bytes(data)
        print("Updated", path.name)
    mode = os.environ.get("SMARTDESK_EMAIL_MODE", config.get("SMARTDESK_EMAIL_MODE"))
    print("SmartDesk .env ready. No email sent.")
    if mode == "preview":
        print("Email mode: preview")
    else:
        print("Warning: existing email mode is not preview. Check .env and shell settings.")


if __name__ == "__main__":
    main()
