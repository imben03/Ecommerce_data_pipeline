"""
STEP 2 - CLEAN THE MESSY DATASET
Reads every CSV in data/raw/messy and writes:
  data/clean/<name>_clean.csv             -> rows that passed all checks
  data/rejects/<name>_rejects.csv         -> rows that failed, with the reason
  data/rejects/<name>_quality_report.csv  -> what was fixed and how many rows

Run from the project folder:  python scripts/02_clean_messy.py
"""
from pathlib import Path

import pandas as pd

from common import (NULL_TOKENS, NUMBER_HINTS, is_date_column, is_id_column,
                    looks_numeric, parse_dates, parse_numbers, to_snake_case)
from mappings import VALUE_MAPS, value_key

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "raw" / "messy"
CLEAN = ROOT / "data" / "clean"
REJECTS = ROOT / "data" / "rejects"

QUANTITY_HINTS = ("quantity", "qty")
MONEY_HINTS = ("price", "amount", "total", "cost")


def clean_file(path: Path) -> None:
    report = []  # list of (quality_check, rows)

    # 1. Read everything as text first, so nothing is silently mis-converted
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    report.append(("rows read", len(df)))

    # 2. Standard column names: order_id, order_date, ...
    df.columns = [to_snake_case(c) for c in df.columns]

    # 3. Trim spaces and turn "N/A", "null", "" etc. into real blanks
    for col in df.columns:
        df[col] = df[col].str.strip()
        df.loc[df[col].str.lower().isin(NULL_TOKENS), col] = pd.NA

    # 4. Remove exact duplicate rows
    dupes = df.duplicated()
    report.append(("exact duplicate rows removed", int(dupes.sum())))
    df = df[~dupes].copy()

    id_cols = [c for c in df.columns if is_id_column(c)]
    date_cols = [c for c in df.columns if is_date_column(c)]

    # 5. IDs: same format everywhere (upper case, no spaces)
    for col in id_cols:
        df[col] = df[col].str.upper().str.replace(" ", "", regex=False)

    # 6. Dates: several formats in the file -> one real date type
    for col in date_cols:
        before = df[col].notna()
        counts = {}
        df[col] = parse_dates(df[col], counts)
        for fmt, n in counts.items():
            report.append((f"{col}: dates in format {fmt}", n))
        report.append((f"{col}: unreadable dates set to blank", int((before & df[col].isna()).sum())))

    # 7. Numbers: "$1,200.50" -> 1200.5
    for col in df.columns:
        if col in id_cols or col in date_cols:
            continue
        if any(h in col for h in NUMBER_HINTS) or looks_numeric(df[col]):
            before = df[col].notna()
            df[col] = parse_numbers(df[col])
            report.append((f"{col}: non-numeric values set to blank",
                           int((before & df[col].isna()).sum())))

    # 8a. Known spelling variants -> one standard value ("U.A.E", "uae" -> "United Arab Emirates")
    for col, mapping in VALUE_MAPS.items():
        if col not in df.columns:
            continue
        variants = df[col].nunique()
        standard = df[col].map(value_key).map(mapping)
        unknown = df[col].notna() & standard.isna()
        changed = int((standard.notna() & (standard != df[col])).sum())
        df[col] = standard.fillna(df[col])
        report.append((f"{col}: {variants} spellings -> {df[col].nunique()} standard values", changed))
        if unknown.any():
            report.append((f"{col}: values with no mapping (check mappings.py)", int(unknown.sum())))

    # 8b. Other text categories: "delivered", " DELIVERED" -> "Delivered"
    for col in df.select_dtypes(include=["object", "string"]).columns:
        if col in id_cols or col in VALUE_MAPS:
            continue
        if "email" in col:
            df[col] = df[col].str.lower()
        elif df[col].nunique() <= 50:
            df[col] = df[col].str.title()

    # 9. Validation rules -> rows that fail go to the rejects file
    reasons = pd.Series("", index=df.index)
    main_id = id_cols[0] if id_cols else None
    if main_id:
        reasons[df[main_id].isna()] += f"missing {main_id}; "
        repeat = df[main_id].notna() & df.duplicated(subset=[main_id], keep="first")
        reasons[repeat] += f"duplicate {main_id}; "
    for col in date_cols:
        reasons[df[col].isna()] += f"missing or unreadable {col}; "
    for col in df.select_dtypes(include="number").columns:
        if any(h in col for h in QUANTITY_HINTS):
            reasons[df[col] <= 0] += f"{col} zero or negative; "
        elif any(h in col for h in MONEY_HINTS):
            reasons[df[col] < 0] += f"negative {col}; "
        if "rating" in col:
            reasons[(df[col] < 1) | (df[col] > 5)] += f"{col} outside 1-5; "

    rejected = reasons != ""
    rejects = df[rejected].assign(reject_reason=reasons[rejected].str.rstrip("; "))
    clean = df[~rejected]
    report.append(("rows rejected", int(rejected.sum())))
    report.append(("clean rows written", len(clean)))

    # 10. Blanks still left in the clean data (kept, but worth knowing about)
    for col, n in clean.isna().sum().items():
        if n:
            report.append((f"{col}: blank values kept in clean data", int(n)))

    # 11. Save outputs
    CLEAN.mkdir(parents=True, exist_ok=True)
    REJECTS.mkdir(parents=True, exist_ok=True)
    stem = to_snake_case(path.stem)
    clean.to_csv(CLEAN / f"{stem}_clean.csv", index=False, date_format="%Y-%m-%d")
    rejects.to_csv(REJECTS / f"{stem}_rejects.csv", index=False, date_format="%Y-%m-%d")
    report_df = pd.DataFrame(report, columns=["quality_check", "rows"])
    report_df.insert(0, "step_order", range(1, len(report_df) + 1))
    report_df.to_csv(REJECTS / f"{stem}_quality_report.csv", index=False)

    print(f"\n=== {path.name} ===")
    print(report_df[["quality_check", "rows"]].to_string(index=False))
    if len(rejects):
        print("\nTop reject reasons:")
        print(rejects["reject_reason"].value_counts().head(10).to_string())


def main() -> None:
    files = sorted(SOURCE.glob("*.csv"))
    if not files:
        print(f"No CSV files in {SOURCE}. Put the messy dataset there first.")
        return
    for f in files:
        clean_file(f)
    print(f"\nDone. Clean files are in {CLEAN}")


if __name__ == "__main__":
    main()
