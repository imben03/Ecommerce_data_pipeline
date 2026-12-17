# E-commerce Data Pipeline (Python + PostgreSQL + Power BI)

An end-to-end batch pipeline: raw CSV files → cleaning and validation in Python → PostgreSQL (staging, audit and marts schemas) → Power BI dashboard.

## Architecture
```
Kaggle CSVs ─► 01_explore ─► 02_clean_messy ─► 03_load_postgres ─► 04_build_marts ─► Power BI
 (data/raw)    profiling     cleaning, rules     full-refresh load    SQL star-schema
                             rejects + report    + load log           views (marts)
```

| Schema | Contents |
|---|---|
| `staging` | Clean tables, one per source file |
| `audit` | Rejected rows with reasons, data-quality report, `load_log` of every run |
| `marts` | Views for reporting: `dim_date`, `dim_customer`, `dim_product`, `fact_sales`, `fact_orders`, `global_sales`, `data_quality_report`, `reject_reasons`, `load_history` |

## Data
- **Retail E-commerce Sales Dataset for Data Analytics** (Kaggle, synthetic) – 6 related tables: customers, orders, order items, products, returns, reviews (India, INR).
- **Messy E-Commerce Sales Dataset 2026** (Kaggle, synthetic) – 12,180 orders with deliberately injected quality problems (USD).

Data files are not stored in this repo. Download them from Kaggle into `data/raw/retail` and `data/raw/messy`.

## Data-quality problems found and fixed
| Problem | Fix | Rows |
|---|---|---|
| Exact duplicate rows | Removed | 180 |
| Dates in 5 formats, including look-alikes: `16/10/2025` (day first) and `10-15-2024` (month first) | Parsed with explicit formats, never guessing. Verified on the data: every slash date with a value > 12 has it first, every dash date has it second | 12,000 |
| Country written 24 ways (`UAE`, `U.A.E`, `uae`…) | Mapped to 7 standard names (`scripts/mappings.py`) | 8,991 |
| Payment method written 20 ways (`Pay Pal`, `U.P.I`, `cod`…) | Mapped to 6 standard names | 8,337 |
| Quantity zero or negative | Rejected to `audit` with reason | 186 |
| Missing discount / city / rating | Kept, reported; discount treated as 0 and city as "Unknown" in the marts | see report |

The full step-by-step counts are in `marts.data_quality_report`.

## Design choices
- **Read as text first** – the messy file is read with every column as text, so nothing is silently converted before it is checked.
- **Rejects, not deletes** – bad rows are kept in `audit` with the reason, so they can be reviewed.
- **Idempotent loads** – each run empties and reloads the tables in one transaction; re-running gives the same result, and a failed run changes nothing.
- **Views for marts** – reporting logic lives in SQL (`sql/01_marts.sql`), so it is versioned and always reflects the latest load.
- **Privacy** – emails and phone numbers stay in staging and are left out of the customer dimension.
- **Secrets** – connection details live in `.env`, which is excluded from Git.

## How to run
```
python -m venv .venv
.venv\Scripts\activate        # Windows  (Mac: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env        # Mac: cp .env.example .env   then add your password
python scripts/01_explore.py
python scripts/02_clean_messy.py
python scripts/03_load_postgres.py
python scripts/04_build_marts.py
```
Then in Power BI: Get Data → PostgreSQL database → `localhost` / `E-commerce` → select the `marts` views.

## Results
![Sales overview](screenshots/E-commerce Sales Overview.png)
![Customers & operations](screenshots/Customers & Operations.png)
![Global sales](screenshots/Global Sales (usd).png)
![Data quality](screenshots/Data Quality & Public Health.png)
![Data model](screenshots/Data Model.png)
