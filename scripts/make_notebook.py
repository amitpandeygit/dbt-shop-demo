"""Writes dbt_demo.ipynb (the Colab notebook used for the live demo). Version 2: dbt v2, intermediate level."""
import nbformat as nbf

REPO = "https://github.com/amitpandeygit/dbt-shop-demo.git"
BRANCH = "main"

nb = nbf.v4.new_notebook()
C = []


def md(s):
    C.append(nbf.v4.new_markdown_cell(s.strip()))


def code(s):
    s = s.strip()
    if "{{" in s and not s.startswith("%%"):
        # In Colab, a line starting with ! treats {x} as a Python variable and breaks Jinja.
        # A %%bash cell passes the text to the shell unchanged.
        s = "%%bash\n" + "\n".join(l[1:] if l.startswith("!") else l for l in s.split("\n"))
    C.append(nbf.v4.new_code_cell(s))


md("""
# dbt demo, version 2: production-style dbt on real-world data

Run the cells from top to bottom (Shift + Enter). Each section matches one part of the session.

**The business:** a small online shop in India. Raw data: 300 customers, 2,000 orders (January to June 2026), product lines and payments. Two weeks later a second batch arrives, with the problems real pipelines meet: late orders, duplicate rows, a new column and a new status.

**The tools:** dbt v2 (the current version of dbt) and DuckDB, a database that lives in one file (`shop.duckdb`). The same project runs on BigQuery or Snowflake by changing only `profiles.yml`.

**New in this version:** MERGE incrementals with late and duplicate data, schema changes, unit tests, packages, custom tests, warnings and stored failures, source freshness, dev, ci and prod targets, contracts, selectors, variables, and slim CI with `state:modified` and `--defer`.
""")
md("## Setup (about 2 minutes)")
code(f"""
# Get the project, install dbt v2 and DuckDB, and load batch 1 of the raw data.
# Running this cell again starts the whole demo from a clean copy.
%cd /content
!rm -rf dbt-shop-demo
!git clone -q -b {BRANCH} {REPO}
%cd /content/dbt-shop-demo
!pip install -q -r requirements.txt
!apt-get -qq install -y tree > /dev/null
import os
os.environ["DBT_PROFILES_DIR"] = "/content/dbt-shop-demo"   # use the profiles.yml in this folder
os.environ["DBT_LOG_FORMAT"] = "text"                        # plain log lines, no progress bars
!dbt --version
!python scripts/load_raw.py
""")
code("""
# Install the package listed in packages.yml (dbt_utils) into dbt_packages/
!cat packages.yml
!dbt deps
""")

# ---------------------------------------------------------------- Section 1
md("""
## Section 1 - dbt and modern ELT

ELT loads raw data into the warehouse first and transforms it there. dbt is the "T": it runs SQL `select` statements inside the warehouse and saves the results as views or tables.

**raw data -> sources -> staging -> intermediate -> marts -> tests -> docs**

Here is the raw data, exactly as the loader delivered it. Notice the mixed case in `status`, the money in paise, and the `_loaded_at` column the loader adds to every row.
""")
code("""!dbt show --inline "select * from {{ source('shop', 'orders') }}" --limit 5""")
code("""!dbt show --inline "select customer_id, email, city from {{ source('shop', 'customers') }} where customer_id in (3, 7, 23)" """)

# ---------------------------------------------------------------- Section 2
md("## Section 2 - the dbt project, sources and models")
code("""!tree -I 'target|logs|data|scripts|dbt_packages|*.ipynb|docs_site' --dirsfirst""")
md("**The project file.** Folder defaults for materialisation, schema and tags, plus two variables that can be changed at run time.")
code("""!cat dbt_project.yml""")
md("**The connection.** Three targets, like a real team: `dev` for your own work, `ci` for pull request checks, `prod` for the real tables.")
code("""
!cat profiles.yml
!dbt debug
""")
md("**Sources** - the raw tables, declared once, with a freshness rule: the newest row must be less than 24 hours old.")
code("""!cat models/staging/_sources.yml""")
md("**A staging model** - one clean row per order. The loader sometimes sends a row twice, so `qualify row_number() ... = 1` keeps only the newest copy of each order.")
code("""
!cat models/staging/stg_orders.sql
!dbt run -s staging
!dbt show -s stg_orders --limit 5
""")
md("**A downstream model with `ref()`.** dbt reads every `ref()` and builds the dependency graph (the DAG) from them.")
code("""!cat models/intermediate/int_order_items_summed.sql""")
md("""
**Selecting parts of the DAG.** `+model` = the model and everything it needs. `model+` = the model and everything that uses it. `@model` = both, plus the parents of its children. `tag:x` = every model with that tag.
""")
code("""
!echo "--- +fct_orders (what it needs)";        dbt ls -s +fct_orders --resource-type model -q
!echo "--- stg_orders+ (what uses it)";         dbt ls -s stg_orders+ --resource-type model -q
!echo "--- tag:finance";                        dbt ls -s tag:finance --resource-type model -q
""")
md("""
**Build everything.** `dbt build` runs seeds, models, snapshots and tests in DAG order. In dbt v2 it runs all unit tests first. One test warns about bad emails; we come back to it in Section 4.
""")
code("""!dbt build""")
md("**The lineage graph.** dbt v2 writes the documentation as a static website. We serve it from the notebook. Click a model, then the lineage view, to see the DAG.")
code("""
!dbt docs generate --output-dir docs_site
!pkill -f "http.server 8001"; nohup python -m http.server 8001 --directory /content/dbt-shop-demo/docs_site > docs.log 2>&1 &
import time; time.sleep(3)
from google.colab import output
output.serve_kernel_port_as_iframe(8001, height=650)
""")

# ---------------------------------------------------------------- Section 3
md("## Section 3 - transformations, dependencies and materialisations")
md("**The fact table.** Joins, a calculated column, and an incremental config: MERGE on `order_id`, new columns added automatically, and a filter on `_loaded_at`.")
code("""!cat models/marts/fct_orders.sql""")
code("""!cat models/marts/dim_customers.sql""")
code("""
!cat models/marts/rpt_monthly_sales_by_region.sql
!dbt show -s rpt_monthly_sales_by_region --limit 8
""")
md("""
**Materialisations** - how dbt saves a model in the warehouse.

| Materialisation | What dbt creates | Used here for |
|---|---|---|
| view | a saved query; runs every time someone reads it | staging |
| table | the data itself, rebuilt on every run | dim_customers, the report |
| incremental | a table that only processes new or changed rows | fct_orders |
| ephemeral | nothing; pasted into other models as a CTE | intermediate |
""")
code("""!dbt show --inline "select table_schema, table_name, table_type from information_schema.tables where table_schema like 'dev%' order by 1, 2" --limit 20""")
md("Ephemeral models are not in the list. They are pasted into `fct_orders` as CTEs:")
code("""
!dbt compile -s fct_orders --quiet
!grep -v '^\\s*$' target/compiled/shop/models/marts/fct_orders.sql | head -40
""")
md("**Change a materialisation.** One line of config turns the view into a table. Then we put it back.")
code("""
!sed -i "1i {{ config(materialized='table') }}" models/staging/stg_orders.sql
!head -3 models/staging/stg_orders.sql
!dbt run -s stg_orders
!dbt show --inline "select table_name, table_type from information_schema.tables where table_name = 'stg_orders'"
!git checkout -q models/staging/stg_orders.sql && dbt run -s stg_orders --quiet
""")
md("""
### Incremental models on real-world data

Batch 2 arrives two weeks later: 150 new orders, 40 orders that changed from shipped to delivered, 2 refunded orders, **12 late orders** (placed in April and May while the app was offline, so their `updated_at` is old), **5 duplicate rows** (the loader retried), and a **new column**, `channel`.
""")
code("""
!dbt show --inline "select count(*) as orders, max(updated_at) as newest_updated_at from {{ ref('fct_orders') }}"
!python scripts/load_raw.py 2
""")
code("""
!dbt show --inline "select count(*) as raw_rows, count(distinct order_id) as distinct_orders from {{ source('shop', 'orders') }}"
!dbt show --inline "select order_id, order_date, updated_at, _loaded_at from {{ source('shop', 'orders') }} where updated_at < (select max(updated_at) from {{ ref('fct_orders') }}) and order_id > 3000 order by order_id" --limit 5
""")
md("""
**First, the common mistake.** Version 1 of this demo filtered on `updated_at`: "take rows changed after the newest one I have". Let us run that version and check the result with the reconciliation test `assert_fct_orders_complete`, which lists orders that are in staging but missing from the fact table.
""")
code("""
!sed -i "s/^where o._loaded_at > .*/where o.updated_at > (select max(updated_at) from {{ this }})/" models/marts/fct_orders.sql
!grep -n "^where" models/marts/fct_orders.sql
!dbt run -s fct_orders
!dbt show --inline "select count(*) as orders from {{ ref('fct_orders') }}"
!dbt test -s assert_fct_orders_complete || true     # this test is expected to fail here
""")
md("""
2,000 + 150 new = 2,150, but there should be 2,162. The 12 late orders were skipped: their `updated_at` is older than the newest row already in the table. **The fix:** filter on `_loaded_at`, the time the row reached the warehouse, with a small lookback window. MERGE makes re-reading safe, because an order that is already in the table is updated, not added twice.
""")
code("""
!git checkout -q models/marts/fct_orders.sql
!grep -n "^where" models/marts/fct_orders.sql
!dbt run -s fct_orders
!dbt show --inline "select count(*) as orders from {{ ref('fct_orders') }}"
!dbt test -s assert_fct_orders_complete
""")
md("The SQL that ran is a MERGE: matching orders are updated, new orders are inserted.")
code("""!sed -n '/MERGE INTO/,$p' target/run/shop/models/marts/fct_orders.sql | grep -v '^\\s*$' | head -12""")
md("""
**Duplicates.** The raw table has 2,167 rows but only 2,162 orders. Staging removed the 5 duplicates. This matters: DuckDB's MERGE inserts **both** copies of a new order if the new data has duplicates, and the `unique` test on `fct_orders` would then fail.
""")
code("""!dbt show --inline "select (select count(*) from {{ source('shop', 'orders') }}) as raw_rows, (select count(*) from {{ ref('stg_orders') }}) as staging_rows" """)
md("""
**A schema change.** The source now sends `channel`. We add it to staging and to the fact table. Because `on_schema_change='append_new_columns'`, the incremental run adds the column to the existing table, with no full rebuild. Old orders get an empty value.

| on_schema_change | What happens when the model gets a new column |
|---|---|
| ignore (default) | the new column is silently left out of the table |
| append_new_columns | the column is added; old rows are empty |
| sync_all_columns | columns are added and removed to match the model |
| fail | the run stops with an error |
""")
code("""
!sed -i "s/^    lower(status)   as status,/    lower(status)   as status,\\n    channel,/" models/staging/stg_orders.sql
!sed -i "s/^    o.status,/    o.status,\\n    o.channel,/" models/marts/fct_orders.sql
!grep -n "channel" models/staging/stg_orders.sql models/marts/fct_orders.sql
!dbt run -s stg_orders fct_orders
!dbt show --inline "select channel, count(*) as orders from {{ ref('fct_orders') }} group by 1 order by 2 desc"
""")
md("**A full refresh** throws the table away and rebuilds it from all the data. Use it after a logic change that affects old rows.")
code("""!dbt run -s fct_orders --full-refresh""")

# ---------------------------------------------------------------- Section 4
md("## Section 4 - testing, documentation and advanced dbt")
md("""
**Four kinds of tests**

| Kind | Where | Example here |
|---|---|---|
| generic (built in) | YAML | `unique`, `not_null`, `accepted_values`, `relationships` |
| generic (from a package or your own) | YAML | `dbt_utils.unique_combination_of_columns`, `not_negative` |
| singular | a `.sql` file in `tests/` | `assert_paid_equals_items`, `assert_fct_orders_complete` |
| unit test | YAML | `stg_orders_keeps_newest_copy_and_lowers_status` |
""")
code("""!cat models/staging/_staging.yml""")
code("""!dbt test""")
md("One test failed. Look at the status column:")
code("""!dbt show --inline "select status, count(*) as orders from {{ ref('stg_orders') }} group by 1 order by 2 desc" --limit 10""")
md("A new status, `refunded`, arrived with batch 2. `dbt build` skips everything downstream of a failed test, so bad data does not reach the reports:")
code("""!dbt build -s stg_orders+""")
md("**The fix:** allow `refunded`, and count it as zero revenue.")
code("""
!sed -i "s/'cancelled', 'returned'\\]/'cancelled', 'returned', 'refunded']/" models/staging/_staging.yml
!sed -i "s/when o.status in ('cancelled', 'returned') then 0/when o.status in ('cancelled', 'returned', 'refunded') then 0/" models/marts/fct_orders.sql
!grep -n "refunded" models/staging/_staging.yml models/marts/fct_orders.sql
!dbt build -s stg_orders+
""")
md("""
**Warn instead of fail, and save the bad rows.** The email test uses `warn_if: ">0"` and `error_if: ">10"`: a few bad emails warn, more than 10 stop the pipeline. With `store_failures: true`, the bad rows are saved to a table, so someone can fix them at the source.
""")
code("""!dbt show --inline "select customer_id, email, city from dev_test_failures.stg_customers_email_is_valid" """)
md("**Packages.** `dbt deps` installed `dbt_utils`. Its tests are used in YAML like the built-in ones: `expression_is_true` (the email rule above), `unique_combination_of_columns` and `accepted_range`.")
code("""
!ls dbt_packages
!cat models/marts/_marts.yml | head -30
!sed -n '/rpt_monthly/,$p' models/marts/_marts.yml
""")
md("**A custom generic test**, written once and used on any column:")
code("""!cat tests/generic/not_negative.sql""")
md("""
**Unit tests** check the logic of one model with a few hand-made rows, before any real data is built. Data tests ask "is today's data right?"; unit tests ask "is my SQL right?".
""")
code("""
!cat models/marts/_unit_tests.yml
!dbt test -s "test_type:unit"
""")
md("Now break the logic on purpose: keep the **oldest** copy of each order instead of the newest. The unit test catches it and shows the difference.")
code("""
!sed -i "s/order by updated_at desc, _loaded_at desc/order by updated_at asc, _loaded_at desc/" models/staging/stg_orders.sql
!dbt test -s "test_type:unit"
!sed -i "s/order by updated_at asc, _loaded_at desc/order by updated_at desc, _loaded_at desc/" models/staging/stg_orders.sql
""")
md("**Source freshness.** Is the loader still delivering? The newest `_loaded_at` must be less than 12 hours old (warn) or 24 hours (error).")
code("""!dbt freshness""")
md("Pretend the payments loader stopped 30 hours ago:")
code("""
!python -c "import duckdb; c = duckdb.connect('shop.duckdb'); c.execute(\\"update raw.payments set _loaded_at = _loaded_at - interval 30 hour\\"); c.close()"
!dbt freshness
!python -c "import duckdb; c = duckdb.connect('shop.duckdb'); c.execute(\\"update raw.payments set _loaded_at = _loaded_at + interval 30 hour\\"); c.close()"
""")
md("**Documentation.** Descriptions live in the YAML files; `docs.md` holds longer text. Regenerate the site and refresh the view:")
code("""
!cat models/docs.md
!dbt docs generate --output-dir docs_site --quiet
output.serve_kernel_port_as_iframe(8001, height=650)
""")
md("**Jinja and macros.** `{% ... %}` runs logic, `{{ ... }}` prints a value. A macro is a reusable piece of SQL, like a function.")
code("""
!cat models/intermediate/int_order_payments_pivoted.sql
!cat macros/paise_to_rupees.sql
!dbt compile -s int_order_payments_pivoted
""")
md("**Seeds and snapshots.** The seed maps cities to regions. The snapshot keeps history: customer 5 moved from Chennai to Bengaluru in batch 2.")
code("""
!cat seeds/city_region.csv | head -4
!dbt snapshot
!dbt show --inline "select customer_id, city, dbt_valid_from, dbt_valid_to from {{ ref('snap_customers') }} where customer_id = 5"
""")
md("""
### The production workflow

**Environments.** The macro `generate_schema_name` decides where models are built: `dev_marts` in dev, `ci_marts` in ci, but plain `marts` in prod.
""")
code("""
!cat macros/generate_schema_name.sql
!dbt build --target prod
!mkdir -p prod-artifacts && cp target/manifest.json prod-artifacts/
!dbt show --inline "select table_schema, count(*) as objects from information_schema.tables where table_schema in ('staging', 'marts', 'reference', 'snapshots') group by 1 order by 1"
""")
md("We saved prod's `manifest.json` right after the prod run. It describes exactly what is in production, and we use it below for slim CI.")
md("""
**Contracts.** `dim_customers` has an enforced contract: column names and types are part of its promise to the people who use it. Rename one column and dbt stops before it replaces the table:
""")
code("""
!sed -n '/name: dim_customers/,/name: rpt_monthly/p' models/marts/_marts.yml | head -25
!sed -i "s/^    r.region,/    r.region          as sales_region,/" models/marts/dim_customers.sql
!dbt run -s dim_customers
!sed -i "s/^    r.region          as sales_region,/    r.region,/" models/marts/dim_customers.sql
""")
md("**Selectors and variables.** A job can say `--selector nightly`, and change the report's first month with `--vars`, without editing SQL.")
code("""
!cat selectors.yml
!dbt ls --selector nightly --resource-type model -q
!dbt run -s rpt_monthly_sales_by_region --vars '{report_start_date: "2026-05-01"}'
!dbt show --inline "select min(order_month) as first_month, count(*) as rows_ from {{ ref('rpt_monthly_sales_by_region') }}"
""")
md("""
**Slim CI.** A pull request changes one model. CI should build only what changed and what depends on it, and read everything else from prod instead of rebuilding it.

- `state:modified+` compares the code with prod's manifest and picks the changed models and their children.
- `--defer` makes every `ref()` to a model that was not built point at the prod table.
""")
code("""
!sed -i "s/^    round(sum(o.net_revenue) \\/ count(\\*), 2)         as avg_order_value/    round(sum(o.net_revenue) \\/ count(*), 2)         as avg_order_value,\\n    count(distinct o.customer_id)                   as customers/" models/marts/rpt_monthly_sales_by_region.sql
!git diff models/marts/rpt_monthly_sales_by_region.sql
!dbt ls -s state:modified+ --state prod-artifacts -q
""")
code("""
!dbt build -s state:modified+ --defer --state prod-artifacts --target ci
!grep -E "^from|^join" target/compiled/shop/models/marts/rpt_monthly_sales_by_region.sql
""")
md("Only the report and its tests ran, in the `ci_marts` schema, and the compiled SQL reads `fct_orders` and `dim_customers` from prod (`marts`).")
md("""
**New in dbt v2: SQL understanding.** dbt v2 parses your SQL itself. With static analysis it finds a wrong column name **before** sending anything to the warehouse. Make a typo and compile:
""")
code("""
!sed -i "s/sum(o.net_revenue)                              as revenue/sum(o.net_revenu)                               as revenue/" models/marts/rpt_monthly_sales_by_region.sql
!dbt compile -s rpt_monthly_sales_by_region --static-analysis strict
!sed -i "s/sum(o.net_revenu)                               as revenue/sum(o.net_revenue)                              as revenue/" models/marts/rpt_monthly_sales_by_region.sql
""")

# ---------------------------------------------------------------- Section 5
md("""
## Section 5 - conclusion

| If your question sounds like... | Use |
|---|---|
| How do I turn raw warehouse data into analytics-ready tables? | dbt models |
| How do I say where my raw data comes from, and check it is fresh? | sources and `dbt freshness` |
| How do I connect one transformation to another? | `ref()` and the DAG |
| How do I process only new data, safely, when data arrives late or twice? | incremental MERGE on `_loaded_at`, deduplication in staging |
| How do I check today's data? | data tests, with warn and error thresholds |
| How do I check my SQL logic? | unit tests |
| How do I reuse SQL logic or tests? | macros, custom generic tests, packages |
| How do I keep my tables' promise to their users? | contracts |
| How do I keep dev, CI and prod apart? | targets and `generate_schema_name` |
| How do I check a pull request quickly? | slim CI: `state:modified+` and `--defer` |
| How do I run this every night? | an orchestrator (Airflow, Dagster, dbt platform jobs) with `--selector nightly` |

**raw data -> sources -> staging -> intermediate -> marts -> tests -> docs -> CI -> production**

To start again from the beginning, run the Setup cell again.
""")

nb["cells"] = C
nb.metadata["colab"] = {"provenance": [], "name": "dbt_demo.ipynb"}
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3"}
nbf.write(nb, "dbt_demo.ipynb")
print(len(C), "cells")
