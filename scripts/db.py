"""
PostgreSQL connection helpers.
Connection details come from the .env file in the project folder,
so your password never goes into the code or onto GitHub.
If no password is set in .env, the script asks for it in the terminal.
"""
import os
from getpass import getpass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
load_dotenv(ENV_FILE)

DB_NAME = os.getenv("PG_DATABASE", "ecommerce")
PLACEHOLDERS = {"", "your_password_here"}
_password = None


def get_password() -> str:
    """Password from .env, or typed in the terminal (hidden) if .env has none."""
    global _password
    if _password is None:
        value = (os.getenv("PG_PASSWORD") or "").strip()
        if value in PLACEHOLDERS:
            if not ENV_FILE.exists():
                print("Note: no .env file found in the project folder.")
            print("No PostgreSQL password in .env (tip: add it there so you are not asked every time).")
            value = getpass("Type your PostgreSQL password (hidden) and press Enter: ")
        _password = value
    return _password


def make_url(database: str | None = None) -> URL:
    return URL.create(
        "postgresql+psycopg2",
        username=os.getenv("PG_USER", "postgres"),
        password=get_password(),
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", "5432")),
        database=database or DB_NAME,
    )


def get_engine(database: str | None = None):
    return create_engine(make_url(database))


def explain_connection_error(err: OperationalError) -> None:
    msg = str(err.orig) if getattr(err, "orig", None) else str(err)
    print("\nCould not connect to PostgreSQL.")
    if "password authentication failed" in msg:
        print("-> The password is wrong. Check PG_PASSWORD (and PG_USER) in your .env file.")
    elif "no password supplied" in msg:
        print("-> No password was given. Add it after PG_PASSWORD= in your .env file.")
    elif "Connection refused" in msg or "could not connect" in msg:
        print("-> PostgreSQL is not running, or the port is wrong.")
        print("   Windows: open 'Services', find 'postgresql-x64-...', click Start. Check PG_PORT in .env.")
    else:
        print(f"-> {msg}")
    raise SystemExit(1)


def ensure_database() -> None:
    """Create the project database if it does not exist yet."""
    admin = create_engine(make_url("postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": DB_NAME}
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{DB_NAME}"'))
                print(f"Created database: {DB_NAME}")
    except OperationalError as err:
        explain_connection_error(err)
    finally:
        admin.dispose()
