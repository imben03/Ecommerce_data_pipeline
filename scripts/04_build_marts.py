"""
STEP 4 - BUILD THE MARTS
Runs every .sql file in the sql/ folder (in name order) inside one
transaction, then prints the row count of each view in the marts schema.

Run from the project folder (after 03_load_postgres.py):
    python scripts/04_build_marts.py
"""
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import OperationalError, ProgrammingError

from db import explain_connection_error, get_engine

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"


def main() -> None:
    files = sorted(SQL_DIR.glob("*.sql"))
    if not files:
        print(f"No .sql files found in {SQL_DIR}")
        return

    engine = get_engine()
    try:
        with engine.begin() as conn:  # all files succeed, or nothing changes
            cursor = conn.connection.cursor()
            for path in files:
                print(f"Running {path.name} ...")
                cursor.execute(path.read_text(encoding="utf-8"))

            views = conn.execute(text(
                "SELECT table_name FROM information_schema.views "
                "WHERE table_schema = 'marts' ORDER BY table_name")).scalars().all()
            print("\nViews in the marts schema:")
            for view in views:
                rows = conn.execute(text(f'SELECT COUNT(*) FROM marts."{view}"')).scalar()
                print(f"  marts.{view:<22} {rows:>8,} rows")
    except OperationalError as err:
        explain_connection_error(err)
    except ProgrammingError as err:
        print("\nThe SQL failed:", err.orig)
        print("Tip: run 02_clean_messy.py and 03_load_postgres.py first, so the tables exist.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
