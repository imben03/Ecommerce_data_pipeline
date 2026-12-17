"""
STEP 1 - EXPLORE
Looks at every CSV in data/raw and prints a quick profile of each one:
rows, columns, data types, missing values, unique values and duplicates.
Run from the project folder:  python scripts/01_explore.py
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

def profile(path: Path) -> None:
    df = pd.read_csv(path, low_memory=False)
    print("=" * 80)
    print(f"{path.relative_to(RAW)}  ->  {len(df):,} rows x {df.shape[1]} columns")
    print("-" * 80)
    summary = pd.DataFrame({
        "type": df.dtypes.astype(str),
        "missing": df.isna().sum(),
        "missing_%": (df.isna().mean() * 100).round(1),
        "unique": df.nunique(),
        "example": df.iloc[0] if len(df) else None,
    })
    print(summary.to_string())
    print(f"\nExact duplicate rows: {df.duplicated().sum():,}\n")

def main() -> None:
    files = sorted(RAW.rglob("*.csv"))
    if not files:
        print(f"No CSV files found in {RAW}")
        print("Put the retail CSVs in data/raw/retail and the messy CSV in data/raw/messy.")
        return
    for f in files:
        profile(f)

if __name__ == "__main__":
    main()
