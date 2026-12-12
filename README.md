# dbt demo - shop analytics (version 2)

A dbt project for learning production-style dbt: how raw warehouse data becomes clean, tested, documented tables, and how a team runs that safely every day.
It uses **dbt v2** and **DuckDB**, so it runs in the browser in Google Colab. Nothing to install, no cloud account, no keys.

The business: a small online shop in India that sells groceries and home goods.
Raw data: 300 customers, 2,000 orders (January to June 2026), their product lines and payments.
Two weeks later, batch 2 brings the problems real pipelines meet: late orders, duplicate rows, a new column and a new status.

## Open it

**Google Colab (easiest):** open [dbt_demo.ipynb in Colab](https://colab.research.google.com/github/amitpandeygit/dbt-shop-demo/blob/main/dbt_demo.ipynb) and run the cells from top to bottom. The notebook follows the session section by section.

**Your own computer:** see the end of this page.

## What is new in version 2

| Topic | What the demo shows |
|---|---|
| Real-world incrementals | MERGE on `order_id`; filtering on `_loaded_at` so late rows are not missed; deduplication in staging; `on_schema_change` when a new column arrives; `--full-refresh` |
| Testing beyond basics | unit tests; a custom generic test; `dbt_utils` and `dbt_expectations` packages; warn and error thresholds; `store_failures`; a reconciliation test; source freshness |
| Production workflow | dev, ci and prod targets; `generate_schema_name`; variables; tags and selectors; an enforced model contract; slim CI with `state:modified+` and `--defer` |
| dbt v2 | the v2 engine with built-in DuckDB; docs as a static site; static analysis that finds a wrong column before the query runs |

## The flow

```
raw tables  ->  staging  ->  intermediate  ->  marts          ->  tests and docs  ->  CI  ->  prod
(sources)       (views)      (ephemeral)       (tables)
```

| Folder or file | What is in it |
|---|---|
| `data/raw/` | The raw CSV files. `batch1` = first 6 months. `batch2` = the next 2 weeks, with late, duplicate and changed rows. |
| `scripts/load_raw.py` | Plays the ingestion tool: loads the CSVs into the `raw` schema and stamps each row with `_loaded_at`. dbt itself does not load data. |
| `models/staging/` | One clean view per raw table. `_sources.yml` declares the raw tables and their freshness rule. `stg_orders` removes duplicates. |
| `models/intermediate/` | Ephemeral helper models (they become CTEs, not tables). One uses a Jinja for-loop. |
| `models/marts/` | `fct_orders` (incremental MERGE), `dim_customers` (enforced contract), `rpt_monthly_sales_by_region`. `_unit_tests.yml` holds the unit tests. |
| `tests/` | Singular tests, including a reconciliation test, and `generic/not_negative.sql`, a custom generic test. |
| `macros/` | `paise_to_rupees`, `clean_text`, and `generate_schema_name` (clean schema names in prod). |
| `seeds/city_region.csv` | Small fixed list: city to state and region. |
| `snapshots/snap_customers.yml` | Keeps the history of customer changes. |
| `packages.yml` | `dbt_utils` and `dbt_expectations`, installed with `dbt deps`. |
| `selectors.yml` | Named selections: `nightly` and `finance`. |
| `dbt_project.yml` | Project settings, variables, and defaults per folder. |
| `profiles.yml` | The connection: one DuckDB file, with `dev`, `ci` and `prod` targets. |

## Commands used in the demo

```bash
python scripts/load_raw.py              # load batch 1 (starts fresh every time)
dbt deps                                # install packages
dbt debug                               # check the connection
dbt build                               # unit tests, seeds, models, snapshots, tests, in DAG order
dbt ls -s +fct_orders                   # what fct_orders depends on
python scripts/load_raw.py 2            # load batch 2
dbt run -s fct_orders                   # incremental MERGE: only recently loaded rows
dbt test -s "test_type:unit"            # unit tests only
dbt freshness                           # is the raw data fresh?
dbt build --target prod                 # build the prod schemas
dbt build -s state:modified+ --defer --state prod-artifacts --target ci   # slim CI
dbt docs generate --output-dir docs_site                                  # documentation site
```

## Run on your own computer (optional)

Needs Python 3.11 or later.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DBT_PROFILES_DIR=$PWD
python scripts/load_raw.py
dbt deps
dbt build
```

`requirements.txt` pins `duckdb==1.5.4` because dbt v2 has DuckDB 1.5.4 built in, and the loader and dbt must use the same DuckDB version to share one database file.

Version 1 of this demo (dbt Core 1.x, basic level) is kept in the `v1` branch.
