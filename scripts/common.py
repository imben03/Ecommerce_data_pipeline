"""Small helpers shared by the other scripts."""
import re

import pandas as pd

NULL_TOKENS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "?", "unknown", "missing"}

NUMBER_HINTS = ("price", "amount", "revenue", "total", "cost", "quantity", "qty",
                "discount", "rating", "score", "profit", "sales", "fee", "value", "age")

# Date formats found in the data, tried in this order.
# The order matters because some formats look alike:
#   "16/10/2025"  slashes, 2-digit first -> DAY/MONTH/YEAR
#   "10-15-2024"  dashes,  2-digit first -> MONTH-DAY-YEAR
# Checked on the messy file: every slash date with a number > 12 has it in the first position (so day first), and every dash date has it in the
# second position (so month first).
DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S",  # 2024-01-01 12:09:19
    "%Y-%m-%d",           # 2026-04-03
    "%Y/%m/%d",           # 2025/11/05
    "%d/%m/%Y",           # 16/10/2025
    "%m-%d-%Y",           # 10-15-2024
    "%d %b %Y",           # 17 Jun 2024
    "%d %B %Y",           # 17 June 2024
]


def to_snake_case(name: str) -> str:
    """'Order Date' / 'OrderDate' / 'Order_Date' -> 'order_date'"""
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(name).strip())
    name = re.sub(r"[^0-9a-zA-Z]+", "_", name).strip("_")
    return name.lower()


def is_id_column(col: str) -> bool:
    return col == "id" or col.endswith("_id")


def is_date_column(col: str) -> bool:
    return "date" in col or col.endswith("_at") or "timestamp" in col


def parse_dates(series: pd.Series, format_counts: dict | None = None) -> pd.Series:
    """Convert text to dates using the explicit formats above (never guessing
    day vs month). Optionally fills format_counts with how many values matched
    each format. Values matching no format become blank (NaT)."""
    text = series.astype("string").str.strip()
    result = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    for fmt in DATE_FORMATS:
        todo = result.isna() & text.notna()
        if not todo.any():
            break
        parsed = pd.to_datetime(text[todo], format=fmt, errors="coerce")
        result.loc[parsed.index] = parsed
        if format_counts is not None and parsed.notna().any():
            format_counts[fmt] = int(parsed.notna().sum())
    return result


def parse_numbers(series: pd.Series) -> pd.Series:
    """Remove currency signs, commas, % and spaces, then convert to numbers."""
    cleaned = series.astype("string").str.replace(r"[^\d.\-eE]", "", regex=True)
    return pd.to_numeric(cleaned, errors="coerce")


def looks_numeric(series: pd.Series, threshold: float = 0.9) -> bool:
    values = series.dropna()
    if values.empty:
        return False
    return parse_numbers(values).notna().mean() >= threshold
