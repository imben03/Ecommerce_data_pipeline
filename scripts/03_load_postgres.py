"""
STEP 3 - LOAD INTO POSTGRESQL
  * Creates the database (if needed) and three schemas:
      staging -> clean data tables
      audit   -> rejected rows, quality reports and the load log
      marts   -> (later) SQL views built for Power BI
  * Tidies the retail CSVs and saves copies to data/clean/retail/
  * Loads every clean file into staging and every rejects/report file into audit
  * Uses "full refresh": empty the table, then reload it. Running the script
    twice gives the same result (this is called an idempotent load).

Run from the project folder:  python scripts/03_load_postgres.py
"""
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import inspect, text

from common import is_date_column, parse_dates, to_snake_case
from db import DB_NAME, ensure_database, get_engine

ROOT = Path(__file__).resolve().parents[1]
RETAIL_RAW = ROOT / "data" / "raw" / "retail"
CLEAN = ROOT / "data" / "clean"
RETAIL_CLEAN = CLEAN / "retail"
REJECTS = ROOT / "data" / "rejects"
SCHEMAS = ("staging", "audit", "marts")


def tidy_retail() -> None:
    RETAIL_CLEAN.mkdir(parents=True, exist_ok=True)
    for path in sorted(RETAIL_RAW.glob("*.csv")):
        df = pd.read_csv(path, low_memory=False)
        df.columns = [to_snake_case(c) for c in df.columns]
        for col in df.select_dtypes(include=["object", "string"]).columns:
            df[col] = df[col].str.strip()
        df = df.drop_duplicates()
        df.to_csv(RETAIL_CLEAN / f"{to_snake_case(path.stem)}.csv", index=False)


def read_csv_typed(path: Path) -> pd.DataFrame:
    """Read a CSV and turn date columns into real dates (TIMESTAMP in Postgres)."""
    df = pd.read_csv(path, low_memory=False)
    for col in df.columns:
        if is_date_column(col):
            df[col] = parse_dates(df[col])
    return df


def full_refresh(conn, df: pd.DataFrame, schema: str, table: str) -> None:
    """Empty the table and reload it. Creates the table the first time.
    TRUNCATE (not DROP) keeps the views in the marts schema working.
    If the file's columns changed since the last load, the table is rebuilt
    (this also removes views that use it: run 04_build_marts.py afterwards)."""
    insp = inspect(conn)
    if insp.has_table(table, schema=schema):
        existing = [c["name"] for c in insp.get_columns(table, schema=schema)]
        if existing == list(df.columns):
            conn.execute(text(f'TRUNCATE TABLE "{schema}"."{table}"'))
            df.to_sql(table, conn, schema=schema, if_exists="append", index=False, chunksize=10_000)
            return
        print(f"  {schema}.{table}: columns changed, rebuilding the table")
        conn.execute(text(f'DROP TABLE "{schema}"."{table}" CASCADE'))
    df.to_sql(table, conn, schema=schema, if_exists="fail", index=False, chunksize=10_000)


def main() -> None:
    ensure_database()
    tidy_retail()

    jobs = [(p, "staging") for p in sorted(CLEAN.rglob("*.csv"))]
    jobs += [(p, "audit") for p in sorted(REJECTS.glob("*.csv"))]
    if not jobs:
        print("Nothing to load. Run 02_clean_messy.py and check data/raw/retail first.")
        return

    log = []
    engine = get_engine()
    with engine.begin() as conn:  # one transaction: all tables load, or none do
        for schema in SCHEMAS:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))

        for path, schema in jobs:
            table = to_snake_case(path.stem)
            df = read_csv_typed(path)
            full_refresh(conn, df, schema, table)
            log.append({"schema_name": schema, "table_name": table, "rows_loaded": len(df),
                        "source_file": str(path.relative_to(ROOT)),
                        "loaded_at": datetime.now()})

        pd.DataFrame(log).to_sql("load_log", conn, schema="audit", if_exists="append", index=False)

    print(f"Loaded into PostgreSQL database '{DB_NAME}':")
    print(pd.DataFrame(log)[["schema_name", "table_name", "rows_loaded"]].to_string(index=False))
    print("\nNext: python scripts/04_build_marts.py")


if __name__ == "__main__":
    main()
