"""Writes dbt_demo.ipynb (the Colab notebook used for the live demo). Version 2: dbt v2, intermediate level.

Every code cell has an explanation cell before it with three parts:
  Why we run it / What each line does / What to look for.
"""
import nbformat as nbf

REPO = "https://github.com/amitpandeygit/dbt-shop-demo.git"
BRANCH = "main"

nb = nbf.v4.new_notebook()
C = []


def md(s):
    C.append(nbf.v4.new_markdown_cell(s.strip()))


def explain(why, lines, look=None):
    """An explanation cell: why we run the next cell, what each line does, what to look for."""
    s = "**Why we run this:** " + why.strip() + "\n\n**What each line does:**\n\n"
    s += "\n".join(f"- `{cmd}` : {text.strip()}" for cmd, text in lines)
    if look:
        s += "\n\n**What to look for:** " + look.strip()
    md(s)


def code(s):
    s = s.strip()
    if "{{" in s and not s.startswith("%%"):
        # In Colab, a line starting with ! treats {x} as a Python variable and breaks Jinja.
        # A %%bash cell passes the text to the shell unchanged.
        s = "%%bash\n" + "\n".join(l[1:] if l.startswith("!") else l for l in s.split("\n"))
    C.append(nbf.v4.new_code_cell(s))


# ====================================================================== Intro
md("""
# dbt demo, version 2: production-style dbt on real-world data

Run the cells from top to bottom (Shift + Enter). Each section matches one part of the session.

**The business:** a small online shop in India. Raw data: 300 customers, 2,000 orders (January to June 2026), product lines and payments. Two weeks later a second batch arrives, with the problems real pipelines meet: late orders, duplicate rows, a new column and a new status.

**The tools:** dbt v2 (the current version of dbt) and DuckDB, a database that lives in one file (`shop.duckdb`). The same project runs on BigQuery or Snowflake by changing only `profiles.yml`.

**New in this version:** MERGE incrementals with late and duplicate data, schema changes, unit tests, packages, custom tests, warnings and stored failures, source freshness, dev, ci and prod targets, contracts, selectors, variables, and slim CI with `state:modified` and `--defer`.
""")
md("""
## How to read this notebook

Every code cell has a cell above it that says **why** we run it, **what each line does**, and **what to look for** in the output.

A few things you will see again and again:

| You see | It means |
|---|---|
| `!something` | Run `something` as a terminal (shell) command, not as Python. |
| `%%bash` at the top of a cell | The whole cell is a terminal script. We use it when a command contains `{{ }}`, because Colab would otherwise try to fill in `{ }` itself. |
| `%cd folder` | Change the folder the notebook works in. |
| `cat file` | Print a file so we can read it. It changes nothing. |
| `sed -i "s/old/new/" file` | Find `old` in the file and replace it with `new`. We use it to edit SQL from the notebook, as a developer would in an editor. |
| `git checkout -q file` | Throw away our edits to that file and go back to the version in the repo. |
| `dbt run` | Build models (create views and tables). No tests. |
| `dbt test` | Run tests only. Builds nothing. |
| `dbt build` | Seeds, models, snapshots and tests together, in DAG order. If a test fails, the models after it are skipped. |
| `dbt show` | Run a query and print the first rows. Changes nothing in the database. |
| `dbt show --inline "select ..."` | Run a query we type right here, instead of a model file. `{{ ref() }}` and `{{ source() }}` still work inside it. |
| `dbt ls` | List what a selection picks, without running anything. |
| `dbt compile` | Turn the Jinja in a model into plain SQL, without running it. |
| `-s something` | Select: run the command only for these models or tests. |
| `--limit 5` | Show only the first 5 rows. |
| `--quiet` or `-q` | Print less log text. |
""")

# ====================================================================== Setup
md("## Setup (about 2 minutes)")
explain(
    "A fresh Colab machine has nothing on it. This cell gets the project, installs dbt and DuckDB, and loads the first batch of raw data into the database, so every later cell has something to work on.",
    [
        ("%cd /content", "go to Colab's main folder."),
        ("!rm -rf dbt-shop-demo", "delete any old copy of the project, so we always start clean."),
        ("!git clone ...", "download the project from GitHub."),
        ("!pip install -q -r requirements.txt", "install the two packages listed in `requirements.txt`: dbt 2.0.19 and duckdb 1.5.4. They must match, because dbt v2 reads the database file directly."),
        ("!apt-get ... tree", "install `tree`, a small tool that prints folders as a tree. We use it in Section 2."),
        ("os.environ[\"DBT_PROFILES_DIR\"]", "tell dbt where `profiles.yml` (the connection settings) is. By default dbt looks in your home folder."),
        ("os.environ[\"DBT_LOG_FORMAT\"] = \"text\"", "plain log lines instead of moving progress bars, which look messy in a notebook."),
        ("!dbt --version", "check that dbt v2 is installed."),
        ("!python scripts/load_raw.py", "our loader. It plays the part of a tool like Fivetran or Airbyte: it creates `shop.duckdb` and copies batch 1 of the raw data into the `raw` schema. It adds a `_loaded_at` column to every row, the time the row arrived."),
    ],
    "`dbt version 2.0.x` and a summary from the loader: 300 customers, 2,000 orders, and the item and payment rows.",
)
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
explain(
    "Our project uses tests and helpers from `dbt_utils`, a package (a library of ready-made dbt code). Packages must be downloaded before dbt can use them, like `pip install` for Python.",
    [
        ("!cat packages.yml", "show which packages the project asks for, and which versions."),
        ("!dbt deps", "download those packages into the `dbt_packages/` folder."),
    ],
    "a line saying `dbt_utils` was installed.",
)
code("""
# Show the package list, then download the packages into dbt_packages/
!cat packages.yml
!dbt deps
""")

# ====================================================================== Section 1
md("""
## Section 1 - dbt and modern ELT

ELT loads raw data into the warehouse first and transforms it there. dbt is the "T": it runs SQL `select` statements inside the warehouse and saves the results as views or tables.

**raw data -> sources -> staging -> intermediate -> marts -> tests -> docs**
""")
explain(
    "Before we clean anything, we look at the raw data exactly as the loader delivered it, so we know what problems dbt has to fix.",
    [
        ("dbt show --inline \"select * from {{ source('shop', 'orders') }}\"", "read the raw `orders` table. `source('shop', 'orders')` is dbt's way of naming a raw table; dbt turns it into `raw.orders`."),
        ("--limit 5", "print only 5 rows."),
    ],
    "`status` is in mixed case (`SHIPPED`, `delivered`), and the `_loaded_at` column added by the loader.",
)
code("""
# Read 5 rows of the raw orders table. Nothing is created or changed.
!dbt show --inline "select * from {{ source('shop', 'orders') }}" --limit 5
""")
explain(
    "Raw customer data is messy too. We look at three customers to see it.",
    [
        ("dbt show --inline \"select customer_id, email, city ... where customer_id in (3, 7, 23)\"", "read three chosen customers from the raw `customers` table."),
    ],
    "spaces and capital letters in `email` and `city`, and customer 23, whose email has no proper domain (it ends in `@example`). Staging will clean the spaces and case; a test in Section 4 will catch the bad email.",
)
code("""
# Three customers from the raw table: look at email and city
!dbt show --inline "select customer_id, email, city from {{ source('shop', 'customers') }} where customer_id in (3, 7, 23)"
""")

# ====================================================================== Section 2
md("## Section 2 - the dbt project, sources and models")
explain(
    "A dbt project is just folders of SQL and YAML files. Seeing the layout first makes every later cell easier to follow.",
    [
        ("!tree -I '...' --dirsfirst", "print the project as a tree. `-I` hides folders that are not part of the dbt code (data, scripts, build output). `--dirsfirst` lists folders before files."),
    ],
    "`models/` split into `staging`, `intermediate` and `marts`; plus `macros/`, `seeds/`, `snapshots/` and `tests/`. Each folder is one idea in dbt.",
)
code("""
# Show the project's folders and files
!tree -I 'target|logs|data|scripts|dbt_packages|*.ipynb|docs_site' --dirsfirst
""")
explain(
    "`dbt_project.yml` is the main settings file. It sets defaults for whole folders, so we do not repeat the same config in every model.",
    [
        ("!cat dbt_project.yml", "print the file."),
    ],
    "staging models are `view`s, intermediate models are `ephemeral`, marts are `table`s; each folder gets its own schema; and two `vars` (`lookback_hours` and `report_start_date`) that we can change at run time later.",
)
code("""
# The project settings file
!cat dbt_project.yml
""")
explain(
    "dbt needs to know which database to connect to. `profiles.yml` holds that. Real teams keep separate places for development, for pull request checks and for production, and so do we.",
    [
        ("!cat profiles.yml", "print the connection settings. Three targets: `dev` (your own work), `ci` (pull request checks) and `prod` (the real tables). All three use the same `shop.duckdb` file here, but different schemas."),
        ("!dbt debug", "test the connection and check that the project files are valid. Run this first whenever dbt seems broken."),
    ],
    "`All checks passed!` at the end.",
)
code("""
# The connection settings, then a connection check
!cat profiles.yml
!dbt debug
""")
explain(
    "Sources tell dbt where the raw tables are. We declare them once in YAML, and every model then uses `source()` instead of typing the table name. This also lets dbt draw raw tables in the lineage graph and check if they are fresh.",
    [
        ("!cat models/staging/_sources.yml", "print the source file."),
    ],
    "the four raw tables, and the freshness rule: warn if the newest row is more than 12 hours old, error if more than 24. `loaded_at_field` says which column holds the arrival time.",
)
code("""
# Where the raw tables are, and how fresh they must be
!cat models/staging/_sources.yml
""")
explain(
    "Staging is the first layer of cleaning: one model per raw table, one clean row per record. Here we read the orders staging model, build all staging models, and look at the result.",
    [
        ("!cat models/staging/stg_orders.sql", "print the model. It reads `source('shop', 'orders')`, removes duplicate rows with `qualify row_number() ... = 1` (keep only the newest copy of each order), and makes `status` lower case."),
        ("!dbt run -s staging", "build every model in the `models/staging/` folder. They are views, so dbt runs `create view ... as select ...` in the warehouse. `run` builds only; it runs no tests."),
        ("!dbt show -s stg_orders --limit 5", "run the `stg_orders` query and print 5 rows, to check the result. It changes nothing."),
    ],
    "4 lines saying `Succeeded model dev_staging.... (view)`, then 5 rows where `status` is all lower case.",
)
code("""
# Read the staging model, build all staging models, then look at 5 rows
!cat models/staging/stg_orders.sql
!dbt run -s staging
!dbt show -s stg_orders --limit 5
""")
explain(
    "Models build on other models. To say \"this model reads that model\", we use `ref()`. dbt reads every `ref()` and draws the dependency graph (the DAG) from them, which is how it knows the build order.",
    [
        ("!cat models/intermediate/int_order_items_summed.sql", "print an intermediate model. It reads `ref('stg_order_items')` and adds up the product lines of each order."),
    ],
    "`{{ ref('stg_order_items') }}` instead of a table name. That one call creates the arrow `stg_order_items -> int_order_items_summed` in the DAG.",
)
code("""
# An intermediate model that uses ref()
!cat models/intermediate/int_order_items_summed.sql
""")
explain(
    "Real projects have hundreds of models, and you rarely want to run all of them. Selectors pick a part of the DAG. `dbt ls` shows what a selection picks without running anything, so it is a safe way to learn them.",
    [
        ("dbt ls -s +fct_orders", "`+` in front means: the model and everything it needs (its parents, all the way up)."),
        ("dbt ls -s stg_orders+", "`+` after means: the model and everything that uses it (its children, all the way down)."),
        ("dbt ls -s tag:finance", "every model with the tag `finance`."),
        ("--resource-type model -q", "list only models (not tests), and print only the names."),
        ("echo \"--- ...\"", "print a heading so the three lists are easy to tell apart."),
    ],
    "the three lists are different. `+fct_orders` goes up to staging; `stg_orders+` goes down to the marts and the report.",
)
code("""
# Three ways to select part of the DAG. dbt ls only lists; it runs nothing.
!echo "--- +fct_orders (what it needs)";        dbt ls -s +fct_orders --resource-type model -q
!echo "--- stg_orders+ (what uses it)";         dbt ls -s stg_orders+ --resource-type model -q
!echo "--- tag:finance";                        dbt ls -s tag:finance --resource-type model -q
""")
explain(
    "This is the command a real pipeline runs: build the whole project and test it, in the right order. If a test fails, dbt skips the models after it, so bad data does not flow into reports.",
    [
        ("!dbt build", "load the seed (`city_region.csv`), build every model, take the snapshot, and run every test, all in DAG order. In dbt v2, the unit tests run first, before any real data is built."),
    ],
    "the summary at the end: `42 total | 39 success | 1 warn | 2 no-op`. The **one warning** is the email test, which found a few bad emails (the 2 no-op are the ephemeral models, which build nothing). That is on purpose; we come back to it in Section 4.",
)
code("""
# Build and test the whole project
!dbt build
""")
explain(
    "dbt writes documentation for every model, column and test, plus a lineage graph (a picture of the DAG). In dbt v2 the docs are a small website, so we start a web server inside Colab and show the site below the cell.",
    [
        ("!dbt docs generate --output-dir docs_site", "write the docs website into the `docs_site` folder."),
        ("!pkill -f \"http.server 8001\"", "stop any web server left over from an earlier run, so we do not show an old site."),
        ("nohup python -m http.server 8001 ... &", "start a simple web server on port 8001 that serves the `docs_site` folder. `&` runs it in the background so the cell can finish; `nohup` keeps it running."),
        ("time.sleep(3)", "wait 3 seconds for the server to start."),
        ("output.serve_kernel_port_as_iframe(8001, height=650)", "Colab's way of showing that website inside the notebook."),
    ],
    "the docs site appears below. Click `fct_orders`, then open the lineage view to see the DAG: raw tables on the left, the report on the right.",
)
code("""
# Write the docs website, serve it on port 8001, and show it below
!dbt docs generate --output-dir docs_site
!pkill -f "http.server 8001"; nohup python -m http.server 8001 --directory /content/dbt-shop-demo/docs_site > docs.log 2>&1 &
import time; time.sleep(3)
from google.colab import output
output.serve_kernel_port_as_iframe(8001, height=650)
""")

# ====================================================================== Section 3
md("## Section 3 - transformations, dependencies and materialisations")
explain(
    "`fct_orders` is the main table of the project: one row per order, with its items and payments. It is also our incremental model, which we test with late and duplicate data below, so it is worth reading slowly.",
    [
        ("!cat models/marts/fct_orders.sql", "print the model."),
    ],
    """four things in the file:
1. the `config()` block at the top: `materialized='incremental'`, `incremental_strategy='merge'` and `unique_key='order_id'` (update orders that exist, insert new ones), and `on_schema_change='append_new_columns'`;
2. the joins to the two intermediate models;
3. `net_revenue` is 0 for cancelled and returned orders;
4. the `{% if is_incremental() %}` block at the bottom: on later runs, only read rows whose `_loaded_at` is within the last `lookback_hours` hours.""",
)
code("""
# The incremental fact table
!cat models/marts/fct_orders.sql
""")
explain(
    "`dim_customers` is a dimension table: one row per customer with descriptive details. It joins the seed (city to region) and order totals from `fct_orders`.",
    [
        ("!cat models/marts/dim_customers.sql", "print the model."),
    ],
    "`ref('city_region')`, which is the seed file used like any other model; and the `cast(... as decimal(12, 2))`. The exact type matters because this model has a contract, which we test later.",
)
code("""
# The customer dimension
!cat models/marts/dim_customers.sql
""")
explain(
    "The report is what the business actually reads: sales per month per region. It is built on top of the two marts.",
    [
        ("!cat models/marts/rpt_monthly_sales_by_region.sql", "print the model. Note `{{ var(\"report_start_date\") }}`: the first month comes from a variable, not a fixed date."),
        ("!dbt show -s rpt_monthly_sales_by_region --limit 8", "run the report and print 8 rows."),
    ],
    "one row per month and region, with orders, revenue and average order value.",
)
code("""
# The report, and its first 8 rows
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
explain(
    "We check in the warehouse itself what dbt actually created, to see the materialisations from the table above.",
    [
        ("dbt show --inline \"select ... from information_schema.tables where table_schema like 'dev%'\"", "`information_schema.tables` is the database's own list of tables and views. We list everything in our dev schemas."),
    ],
    "staging models are `VIEW`s, marts are `BASE TABLE`s, and the intermediate models are **not in the list at all**, because ephemeral models are never created.",
)
code("""
# List what dbt created in the dev schemas, and whether each is a view or a table
!dbt show --inline "select table_schema, table_name, table_type from information_schema.tables where table_schema like 'dev%' order by 1, 2" --limit 20
""")
explain(
    "If ephemeral models are never created, where did they go? dbt pastes their SQL into the models that use them. We prove that by looking at the SQL dbt actually sends for `fct_orders`.",
    [
        ("!dbt compile -s fct_orders --quiet", "turn `fct_orders` into plain SQL (all Jinja filled in) without running it. dbt writes the result to the `target/compiled/` folder."),
        ("!grep -v '^\\\\s*$' ... | head -40", "print the first 40 lines of that compiled file, skipping empty lines (`grep -v '^\\\\s*$'` removes blank lines)."),
    ],
    "`with __dbt__cte__int_order_items_summed as (...)` near the top: the intermediate model, pasted in as a CTE. Also every `ref()` is now a real table name.",
)
code("""
# Compile fct_orders to plain SQL, then print the compiled file without blank lines
!dbt compile -s fct_orders --quiet
!grep -v '^\\s*$' target/compiled/shop/models/marts/fct_orders.sql | head -40
""")
explain(
    "Changing how a model is saved is one line of config; the SQL stays the same. We turn the `stg_orders` view into a table, check it, and then undo the change.",
    [
        ("sed -i \"1i {{ config(materialized='table') }}\" ...", "insert a new first line (`1i`) into `stg_orders.sql` with the config. A config in the file overrides the folder default from `dbt_project.yml`."),
        ("!head -3 ...", "print the first 3 lines, to show the edit."),
        ("!dbt run -s stg_orders", "rebuild only that model, now as a table."),
        ("dbt show --inline \"select table_name, table_type ...\"", "ask the database what `stg_orders` is now."),
        ("git checkout -q ... && dbt run -s stg_orders --quiet", "undo our edit and rebuild it as a view again, so the rest of the demo is unchanged."),
    ],
    "the log says `table model` instead of `view model`, and the database shows `BASE TABLE`.",
)
code("""
# Add a config line that makes stg_orders a table, build it, check it, then undo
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
explain(
    "We note how many orders the fact table has now, then load the second batch, so we can compare before and after.",
    [
        ("dbt show --inline \"select count(*) ..., max(updated_at) ... from {{ ref('fct_orders') }}\"", "count the orders in `fct_orders` and find the newest `updated_at`. Remember this number."),
        ("!python scripts/load_raw.py 2", "run the loader again with `2`: it adds batch 2 to the raw tables. dbt is not involved yet; this is the data arriving."),
    ],
    "2,000 orders before. The loader then reports batch 2: the new orders, the updates, the late orders, the duplicates and the new `channel` column.",
)
code("""
# Orders in the fact table now, then load batch 2 into the raw tables
!dbt show --inline "select count(*) as orders, max(updated_at) as newest_updated_at from {{ ref('fct_orders') }}"
!python scripts/load_raw.py 2
""")
explain(
    "Before we run dbt, we look at the two problems hiding in the new raw data, so we know what to expect.",
    [
        ("select count(*) as raw_rows, count(distinct order_id) ...", "rows in the raw table compared with distinct orders. If they differ, there are duplicate rows."),
        ("select order_id, order_date, updated_at, _loaded_at ... where updated_at < (select max(updated_at) ...) and order_id > 3000", "the new orders (ids above 3000) whose `updated_at` is **older** than the newest row already in `fct_orders`. These are the late orders."),
    ],
    "2,167 raw rows but 2,162 orders (5 duplicates); and late orders with an `updated_at` in April or May but a `_loaded_at` of today.",
)
code("""
# Duplicates: raw rows vs distinct orders. Late orders: new orders with an old updated_at.
!dbt show --inline "select count(*) as raw_rows, count(distinct order_id) as distinct_orders from {{ source('shop', 'orders') }}"
!dbt show --inline "select order_id, order_date, updated_at, _loaded_at from {{ source('shop', 'orders') }} where updated_at < (select max(updated_at) from {{ ref('fct_orders') }}) and order_id > 3000 order by order_id" --limit 5
""")
md("""
**First, the common mistake.** Version 1 of this demo filtered on `updated_at`: "take rows changed after the newest one I have". Let us run that version and check the result with the reconciliation test `assert_fct_orders_complete`, which lists orders that are in staging but missing from the fact table.
""")
explain(
    "We put the common (wrong) incremental filter into the model on purpose, to see with our own eyes how it loses data.",
    [
        ("sed -i \"s/^where o._loaded_at > .*/where o.updated_at > (select max(updated_at) from {{ this }})/\" ...", "replace our filter line with the naive one: only take orders changed after the newest `updated_at` already in the table. `{{ this }}` means the model's own table."),
        ("!grep -n \"^where\" ...", "print the `where` line, to show the edit."),
        ("!dbt run -s fct_orders", "run the model. The table exists, so this is an incremental run: only the filtered rows are merged in."),
        ("dbt show --inline \"select count(*) ...\"", "count the orders now."),
        ("dbt test -s assert_fct_orders_complete || true", "run the reconciliation test (orders in staging but missing from `fct_orders`). It is expected to fail; `|| true` stops the failure from stopping the cell."),
    ],
    "2,150 orders, not 2,162. The test fails and lists the **12 missing orders**: exactly the late ones.",
)
code("""
# Swap in the naive filter on updated_at, run it, count, and run the reconciliation test
!sed -i "s/^where o._loaded_at > .*/where o.updated_at > (select max(updated_at) from {{ this }})/" models/marts/fct_orders.sql
!grep -n "^where" models/marts/fct_orders.sql
!dbt run -s fct_orders
!dbt show --inline "select count(*) as orders from {{ ref('fct_orders') }}"
!dbt test -s assert_fct_orders_complete || true     # this test is expected to fail here
""")
md("""
2,000 + 150 new = 2,150, but there should be 2,162. The 12 late orders were skipped: their `updated_at` is older than the newest row already in the table. **The fix:** filter on `_loaded_at`, the time the row reached the warehouse, with a small lookback window. MERGE makes re-reading safe, because an order that is already in the table is updated, not added twice.
""")
explain(
    "Now we put back the correct filter and run again, to show that it picks up the rows the naive version missed.",
    [
        ("!git checkout -q models/marts/fct_orders.sql", "undo our edit: the file goes back to the correct `_loaded_at` filter."),
        ("!grep -n \"^where\" ...", "print the `where` line, to show it is the `_loaded_at` version again."),
        ("!dbt run -s fct_orders", "incremental run. It reads every row loaded in the last 24 hours, which includes the 12 late orders."),
        ("dbt show --inline \"select count(*) ...\"", "count the orders."),
        ("!dbt test -s assert_fct_orders_complete", "run the reconciliation test again."),
    ],
    "2,162 orders, and the test now passes. We did not need a full rebuild; the next incremental run repaired the table.",
)
code("""
# Undo the edit (back to the _loaded_at filter), run, count, and test again
!git checkout -q models/marts/fct_orders.sql
!grep -n "^where" models/marts/fct_orders.sql
!dbt run -s fct_orders
!dbt show --inline "select count(*) as orders from {{ ref('fct_orders') }}"
!dbt test -s assert_fct_orders_complete
""")
explain(
    "We want to see the actual SQL dbt sent to the warehouse for the incremental run, to understand what `incremental_strategy='merge'` does.",
    [
        ("sed -n '/MERGE INTO/,$p' target/run/shop/models/marts/fct_orders.sql", "dbt saves the SQL it ran in `target/run/`. This prints the file from the line `MERGE INTO` to the end."),
        ("grep -v '^\\\\s*$' | head -12", "drop blank lines and show the first 12."),
    ],
    "`MERGE INTO ... USING ... ON ... order_id`, then `WHEN MATCHED THEN UPDATE` (existing order: update it) and `WHEN NOT MATCHED THEN INSERT` (new order: add it).",
)
code("""
# Print the MERGE statement dbt ran for the incremental model
!sed -n '/MERGE INTO/,$p' target/run/shop/models/marts/fct_orders.sql | grep -v '^\\s*$' | head -12
""")
md("""
**Duplicates.** The raw table has 2,167 rows but only 2,162 orders. Staging removed the 5 duplicates. This matters: DuckDB's MERGE inserts **both** copies of a new order if the new data has duplicates, and the `unique` test on `fct_orders` would then fail.
""")
explain(
    "We confirm that staging removed the duplicate rows before they reached the fact table.",
    [
        ("select (select count(*) from {{ source(...) }}) as raw_rows, (select count(*) from {{ ref('stg_orders') }}) as staging_rows", "count rows in the raw table and in staging, side by side."),
    ],
    "2,167 raw rows and 2,162 staging rows: the 5 duplicates are gone.",
)
code("""
# Raw rows vs staging rows
!dbt show --inline "select (select count(*) from {{ source('shop', 'orders') }}) as raw_rows, (select count(*) from {{ ref('stg_orders') }}) as staging_rows"
""")
md("""
**A schema change.** The source now sends `channel`. We add it to staging and to the fact table. Because `on_schema_change='append_new_columns'`, the incremental run adds the column to the existing table, with no full rebuild. Old orders get an empty value.

| on_schema_change | What happens when the model gets a new column |
|---|---|
| ignore (default) | the new column is silently left out of the table |
| append_new_columns | the column is added; old rows are empty |
| sync_all_columns | columns are added and removed to match the model |
| fail | the run stops with an error |
""")
explain(
    "A new column in the source is a common real-world change. We add it to our models and let the incremental run add it to the existing table.",
    [
        ("sed -i \"s/^    lower(status)   as status,/...\\\\n    channel,/\" models/staging/stg_orders.sql", "add a `channel,` line after the status line in staging (`\\\\n` means a new line)."),
        ("sed -i \"s/^    o.status,/...\\\\n    o.channel,/\" models/marts/fct_orders.sql", "do the same in the fact table."),
        ("!grep -n \"channel\" ...", "show both new lines."),
        ("!dbt run -s stg_orders fct_orders", "rebuild the two models. Because of `on_schema_change='append_new_columns'`, dbt runs `alter table ... add column channel` and then the MERGE."),
        ("dbt show --inline \"select channel, count(*) ... group by 1\"", "count orders per channel."),
    ],
    "the run succeeds without a rebuild. In the counts, 1,960 orders have an empty channel (batch 1 rows, sent before the column existed), 137 are `app` and 65 are `web`.",
)
code("""
# Add the channel column to staging and to the fact table, run, and count orders per channel
!sed -i "s/^    lower(status)   as status,/    lower(status)   as status,\\n    channel,/" models/staging/stg_orders.sql
!sed -i "s/^    o.status,/    o.status,\\n    o.channel,/" models/marts/fct_orders.sql
!grep -n "channel" models/staging/stg_orders.sql models/marts/fct_orders.sql
!dbt run -s stg_orders fct_orders
!dbt show --inline "select channel, count(*) as orders from {{ ref('fct_orders') }} group by 1 order by 2 desc"
""")
explain(
    "An incremental model only fixes rows it re-reads. After a change that affects old rows, like a new column or new logic, you rebuild the table from all the data once.",
    [
        ("!dbt run -s fct_orders --full-refresh", "drop `fct_orders` and build it again from every row, as if it were the first run. `is_incremental()` is false during a full refresh."),
    ],
    "`Succeeded model dev_marts.fct_orders`. The table is rebuilt from scratch, with every column. Old orders still have an empty `channel`, because batch 1 never had that column; a full refresh cannot invent data, it only re-applies the current logic to all rows.",
)
code("""
# Rebuild the fact table from all the data
!dbt run -s fct_orders --full-refresh
""")

# ====================================================================== Section 4
md("## Section 4 - testing, documentation and advanced dbt")
md("""
**Four kinds of tests**

| Kind | Where | Example here |
|---|---|---|
| generic (built in) | YAML | `unique`, `not_null`, `accepted_values`, `relationships` |
| generic (from a package or your own) | YAML | `dbt_utils.unique_combination_of_columns`, `not_negative` |
| singular | a `.sql` file in `tests/` | `assert_paid_equals_items`, `assert_fct_orders_complete` |
| unit test | YAML | `stg_orders_keeps_newest_copy_and_lowers_status` |

Every data test is a query that returns the **bad** rows. No rows means the test passes.
""")
explain(
    "Tests are written in YAML next to the models they check. We read the staging YAML to see several kinds of tests in one place.",
    [
        ("!cat models/staging/_staging.yml", "print the file."),
    ],
    "`unique` and `not_null` on keys; `relationships` (every order's customer must exist); `accepted_values` on `status` (only five values allowed); the email test from `dbt_utils` with `warn_if`, `error_if` and `store_failures`; and our own `not_negative` test.",
)
code("""
# The tests on the staging models
!cat models/staging/_staging.yml
""")
explain(
    "Batch 2 brought new data. We run every test to see if the new data still meets our rules.",
    [
        ("!dbt test", "run all tests in the project. It builds nothing."),
    ],
    "one test **fails**: `accepted_values` on `stg_orders.status`. The log says how many rows failed.",
)
code("""
# Run every test
!dbt test
""")
explain(
    "When a test fails, find out why before changing anything. We look at the actual status values.",
    [
        ("dbt show --inline \"select status, count(*) ... from {{ ref('stg_orders') }} group by 1\"", "count orders per status."),
    ],
    "a sixth status, `refunded`, with 2 orders. Our test allows only five values.",
)
code("""
# Count orders per status
!dbt show --inline "select status, count(*) as orders from {{ ref('stg_orders') }} group by 1 order by 2 desc" --limit 10
""")
explain(
    "This shows why pipelines use `dbt build` and not `dbt run` then `dbt test`: when a test fails, `build` stops bad data from reaching the models after it.",
    [
        ("!dbt build -s stg_orders+", "build and test `stg_orders` and everything that uses it, in order."),
    ],
    "the `accepted_values` test fails, and the models after it (`fct_orders`, `dim_customers`, the report) show `SKIP`. The reports keep their last good data.",
)
code("""
# Build stg_orders and everything downstream; watch the SKIP lines
!dbt build -s stg_orders+
""")
explain(
    "`refunded` is a real new status, not an error. So we change our rules: allow it in the test, and count it as zero revenue in the fact table.",
    [
        ("sed -i \"s/'cancelled', 'returned'\\\\]/...'refunded']/\" models/staging/_staging.yml", "add `refunded` to the allowed values."),
        ("sed -i \"s/when o.status in ('cancelled', 'returned') then 0/...\" models/marts/fct_orders.sql", "add `refunded` to the statuses that earn nothing."),
        ("!grep -n \"refunded\" ...", "show both edits."),
        ("!dbt build -s stg_orders+", "build and test the same part of the DAG again."),
    ],
    "everything passes, and the models that were skipped are now built.",
)
code("""
# Allow 'refunded' in the test and count it as zero revenue, then build again
!sed -i "s/'cancelled', 'returned'\\]/'cancelled', 'returned', 'refunded']/" models/staging/_staging.yml
!sed -i "s/when o.status in ('cancelled', 'returned') then 0/when o.status in ('cancelled', 'returned', 'refunded') then 0/" models/marts/fct_orders.sql
!grep -n "refunded" models/staging/_staging.yml models/marts/fct_orders.sql
!dbt build -s stg_orders+
""")
md("""
**Warn instead of fail, and save the bad rows.** The email test uses `warn_if: ">0"` and `error_if: ">10"`: a few bad emails warn, more than 10 stop the pipeline. With `store_failures: true`, the bad rows are saved to a table, so someone can fix them at the source.
""")
explain(
    "Not every problem should stop the pipeline. The email test only warns, and saves the bad rows to a table. We read that table, as a data team would when sending the list to the app team to fix.",
    [
        ("dbt show --inline \"select ... from dev_test_failures.stg_customers_email_is_valid\"", "read the failures table that dbt created. Its schema is `dev_test_failures` because `dbt_project.yml` sends stored test failures to the `test_failures` schema."),
    ],
    "the 4 customers with a bad email (customers 23, 87, 154 and 266, all ending in `@example`).",
)
code("""
# The bad email rows that the warning test saved
!dbt show --inline "select customer_id, email, city from dev_test_failures.stg_customers_email_is_valid"
""")
explain(
    "Packages give us tests that dbt does not have built in. We see where the package lives and how its tests are used in YAML.",
    [
        ("!ls dbt_packages", "show the folder `dbt deps` filled at the start."),
        ("!cat models/marts/_marts.yml | head -30", "print the first 30 lines of the marts YAML."),
        ("!sed -n '/rpt_monthly/,$p' models/marts/_marts.yml", "print the part of the file from the report onwards."),
    ],
    "`dbt_utils.expression_is_true` (a rule written as SQL), `dbt_utils.unique_combination_of_columns` (month plus region must be unique) and `dbt_utils.accepted_range` (average order value above 0). They are used exactly like built-in tests.",
)
code("""
# The installed package, and how its tests are used in the marts YAML
!ls dbt_packages
!cat models/marts/_marts.yml | head -30
!sed -n '/rpt_monthly/,$p' models/marts/_marts.yml
""")
explain(
    "When a check you need is not built in or in a package, you write your own generic test once and use it on any column.",
    [
        ("!cat tests/generic/not_negative.sql", "print our custom test. `{% test not_negative(model, column_name) %}` defines it; dbt fills in `model` and `column_name` from the YAML."),
    ],
    "the test is just a `select` that returns rows where the column is below zero. No rows means pass.",
)
code("""
# Our own generic test
!cat tests/generic/not_negative.sql
""")
md("""
**Unit tests** check the logic of one model with a few hand-made rows, before any real data is built. Data tests ask "is today's data right?"; unit tests ask "is my SQL right?".
""")
explain(
    "Data tests check the data we have. Unit tests check the SQL logic itself, using a few rows we write by hand, so we can test cases that are not in the data yet.",
    [
        ("!cat models/marts/_unit_tests.yml", "print the unit tests. Each has `given` (the input rows we make up) and `expect` (the output rows the model must produce)."),
        ("!dbt test -s \"test_type:unit\"", "run only the unit tests."),
    ],
    "two unit tests, both `PASS`. The first gives order 1 twice (SHIPPED, then DELIVERED) and expects only `delivered` to remain.",
)
code("""
# Read the unit tests, then run only the unit tests
!cat models/marts/_unit_tests.yml
!dbt test -s "test_type:unit"
""")
explain(
    "A test is only useful if it catches mistakes. We break the deduplication logic on purpose and watch the unit test catch it.",
    [
        ("sed -i \"s/order by updated_at desc, .../order by updated_at asc, .../\" ...", "change `desc` to `asc`: staging now keeps the **oldest** copy of each order instead of the newest. This is the bug."),
        ("!dbt test -s \"test_type:unit\"", "run the unit tests on the broken model."),
        ("sed -i \"s/... asc .../... desc .../\" ...", "put `desc` back, so the model is correct again."),
    ],
    "the first unit test fails and prints the difference: it expected `delivered` but got `shipped`.",
)
code("""
# Break the dedup order (desc to asc), run the unit tests, then fix it back
!sed -i "s/order by updated_at desc, _loaded_at desc/order by updated_at asc, _loaded_at desc/" models/staging/stg_orders.sql
!dbt test -s "test_type:unit"
!sed -i "s/order by updated_at asc, _loaded_at desc/order by updated_at desc, _loaded_at desc/" models/staging/stg_orders.sql
""")
explain(
    "If the loader stops, dbt would happily rebuild reports from old data and nobody would notice. Source freshness checks that new data is still arriving.",
    [
        ("!dbt freshness", "for each source table, find the newest `_loaded_at` and compare its age with the rule in `_sources.yml` (warn after 12 hours, error after 24)."),
    ],
    "all four tables `PASS`, because we just loaded them.",
)
code("""
# Check that the raw data is fresh
!dbt freshness
""")
explain(
    "To see what a stale source looks like, we pretend the payments loader stopped 30 hours ago, check freshness, and then undo it.",
    [
        ("python -c \"... update raw.payments set _loaded_at = _loaded_at - interval 30 hour ...\"", "a short Python command that opens the database with DuckDB and moves every payment's `_loaded_at` 30 hours into the past."),
        ("!dbt freshness", "check freshness again."),
        ("python -c \"... + interval 30 hour ...\"", "move the times back, so the rest of the demo is unchanged."),
    ],
    "`payments` now shows an **error**, because its newest row is about 30 hours old, more than the 24-hour limit. The other tables still pass.",
)
code("""
# Make payments look 30 hours old, check freshness, then put the times back
!python -c "import duckdb; c = duckdb.connect('shop.duckdb'); c.execute(\\"update raw.payments set _loaded_at = _loaded_at - interval 30 hour\\"); c.close()"
!dbt freshness
!python -c "import duckdb; c = duckdb.connect('shop.duckdb'); c.execute(\\"update raw.payments set _loaded_at = _loaded_at + interval 30 hour\\"); c.close()"
""")
explain(
    "Descriptions written in YAML and in `docs.md` become the documentation website. We changed models since we first built the docs, so we rebuild the site to show the new state.",
    [
        ("!cat models/docs.md", "print the long descriptions. A `{% docs name %}` block is used in YAML with `{{ doc('name') }}`."),
        ("!dbt docs generate --output-dir docs_site --quiet", "write the docs website again. The web server from Section 2 is still running and serves the new files."),
        ("output.serve_kernel_port_as_iframe(8001, height=650)", "show the site below this cell."),
    ],
    "`fct_orders` now has the `channel` column, and the `status` description lists the allowed values.",
)
code("""
# Read the long descriptions, rebuild the docs website, and show it again
!cat models/docs.md
!dbt docs generate --output-dir docs_site --quiet
output.serve_kernel_port_as_iframe(8001, height=650)
""")
md("**Jinja and macros.** `{% ... %}` runs logic, `{{ ... }}` prints a value. A macro is a reusable piece of SQL, like a function.")
explain(
    "Jinja lets dbt write SQL for us, so we do not copy the same lines again and again. We read a model with a loop and a macro, and then see the plain SQL they turn into.",
    [
        ("!cat models/intermediate/int_order_payments_pivoted.sql", "a model with a `{% for %}` loop that writes one `sum(case ...)` line per payment method."),
        ("!cat macros/paise_to_rupees.sql", "a macro that turns paise into rupees. Staging models call it as `{{ paise_to_rupees('amount') }}`."),
        ("!dbt compile -s int_order_payments_pivoted", "turn the model into plain SQL and print it."),
    ],
    "in the compiled SQL the loop is gone: four `sum(case when payment_method = ...)` lines, one each for upi, card, cod and wallet.",
)
code("""
# A model with a Jinja loop, a macro, and the plain SQL the loop turns into
!cat models/intermediate/int_order_payments_pivoted.sql
!cat macros/paise_to_rupees.sql
!dbt compile -s int_order_payments_pivoted
""")
md("**Seeds and snapshots.** The seed maps cities to regions. The snapshot keeps history: customer 5 moved from Chennai to Bengaluru in batch 2.")
explain(
    "A seed is a small CSV file kept in the project and loaded as a table. A snapshot keeps history when a row changes, which a normal table loses.",
    [
        ("!cat seeds/city_region.csv | head -4", "print the first lines of the seed: city, city name, state and region."),
        ("!dbt snapshot", "take a snapshot of the raw customers. dbt compares each customer with the last snapshot; for a changed customer it closes the old row and adds a new one."),
        ("dbt show --inline \"select customer_id, city, dbt_valid_from, dbt_valid_to ... where customer_id = 5\"", "show the history of customer 5."),
    ],
    "two rows for customer 5: Chennai, with a `dbt_valid_to` date (the old row, now closed), and Bengaluru, with an empty `dbt_valid_to` (the current row).",
)
code("""
# The seed file, a new snapshot, and the history of customer 5
!cat seeds/city_region.csv | head -4
!dbt snapshot
!dbt show --inline "select customer_id, city, dbt_valid_from, dbt_valid_to from {{ ref('snap_customers') }} where customer_id = 5"
""")
md("""
### The production workflow

**Environments.** The macro `generate_schema_name` decides where models are built: `dev_marts` in dev, `ci_marts` in ci, but plain `marts` in prod.
""")
explain(
    "So far everything was built in dev. Now we build production, the tables the business reads, and save a record of what production looks like, which we need for slim CI later.",
    [
        ("!cat macros/generate_schema_name.sql", "print the macro that decides schema names: in prod, the plain name (`marts`); in dev and ci, a prefixed name (`dev_marts`, `ci_marts`)."),
        ("!dbt build --target prod", "build and test the whole project using the `prod` target from `profiles.yml`."),
        ("mkdir -p prod-artifacts && cp target/manifest.json prod-artifacts/", "save prod's `manifest.json`, the file where dbt records every model and its code. We copy it **right away**, because the next dbt command would overwrite it."),
        ("dbt show --inline \"select table_schema, count(*) ... where table_schema in ('staging', 'marts', 'reference', 'snapshots')\"", "count the objects in the prod schemas."),
    ],
    "the prod build passes, and the objects are in plain `staging`, `marts`, `reference` and `snapshots`, next to the `dev_` schemas.",
)
code("""
# Read the schema macro, build prod, save prod's manifest, and list the prod schemas
!cat macros/generate_schema_name.sql
!dbt build --target prod
!mkdir -p prod-artifacts && cp target/manifest.json prod-artifacts/
!dbt show --inline "select table_schema, count(*) as objects from information_schema.tables where table_schema in ('staging', 'marts', 'reference', 'snapshots') group by 1 order by 1"
""")
md("""
**Contracts.** `dim_customers` has an enforced contract: column names and types are part of its promise to the people who use it. Rename one column and dbt stops before it replaces the table:
""")
explain(
    "Dashboards and other teams depend on column names. A contract makes dbt refuse to build a model whose columns do not match what was promised. We break the promise on purpose to see it.",
    [
        ("sed -n '/name: dim_customers/,/name: rpt_monthly/p' ... | head -25", "print the part of `_marts.yml` for `dim_customers`: `contract: enforced: true` and each column with its `data_type`."),
        ("sed -i \"s/^    r.region,/    r.region          as sales_region,/\" ...", "rename the `region` column to `sales_region` in the model."),
        ("!dbt run -s dim_customers", "try to build it."),
        ("sed -i \"s/... as sales_region,/    r.region,/\" ...", "undo the rename."),
    ],
    "the run fails with a contract error that lists the mismatch: `region` is missing and `sales_region` was not expected. The old table was not replaced, so nobody downstream broke.",
)
code("""
# Read the contract, rename a column, try to build, then undo the rename
!sed -n '/name: dim_customers/,/name: rpt_monthly/p' models/marts/_marts.yml | head -25
!sed -i "s/^    r.region,/    r.region          as sales_region,/" models/marts/dim_customers.sql
!dbt run -s dim_customers
!sed -i "s/^    r.region          as sales_region,/    r.region,/" models/marts/dim_customers.sql
""")
md("**Selectors and variables.** A job can say `--selector nightly`, and change the report's first month with `--vars`, without editing SQL.")
explain(
    "Scheduled jobs should not have long command lines, and should not need code edits for a different date range. Selectors name a selection once; variables change values at run time.",
    [
        ("!cat selectors.yml", "print the named selections: `nightly` (models tagged daily, plus everything they need) and `finance`."),
        ("!dbt ls --selector nightly ...", "list what the `nightly` selector picks."),
        ("dbt run -s rpt_monthly_sales_by_region --vars '{report_start_date: \"2026-05-01\"}'", "build the report with the variable set to May 2026 instead of the default in `dbt_project.yml`."),
        ("dbt show --inline \"select min(order_month) ..., count(*) ...\"", "check the first month and the row count of the report."),
    ],
    "the report now starts at `2026-05-01` and has fewer rows, with no change to the SQL file.",
)
code("""
# Named selections, then run the report with a different start month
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
explain(
    "We play a developer opening a pull request: we change one model, then ask dbt what changed compared with production.",
    [
        ("sed -i \"s/... as avg_order_value/... as avg_order_value,\\\\n    count(distinct o.customer_id) as customers/\" ...", "add a new column, `customers`, to the report. This is our pull request change."),
        ("!git diff ...", "show the change, as a reviewer would see it."),
        ("!dbt ls -s state:modified+ --state prod-artifacts -q", "compare the current code with prod's saved manifest and list what changed, plus everything after it."),
    ],
    "only `rpt_monthly_sales_by_region` (and its tests) is listed. Nothing else changed.",
)
code("""
# Make a pull request change (add a customers column), show it, and list what changed vs prod
!sed -i "s/^    round(sum(o.net_revenue) \\/ count(\\*), 2)         as avg_order_value/    round(sum(o.net_revenue) \\/ count(*), 2)         as avg_order_value,\\n    count(distinct o.customer_id)                   as customers/" models/marts/rpt_monthly_sales_by_region.sql
!git diff models/marts/rpt_monthly_sales_by_region.sql
!dbt ls -s state:modified+ --state prod-artifacts -q
""")
explain(
    "This is the command a CI job runs on every pull request. It builds only what changed and reads everything else from prod, so it is fast and cheap.",
    [
        ("!dbt build -s state:modified+ --defer --state prod-artifacts --target ci", "build and test only the changed models and their children, in the `ci` schemas. `--defer` makes every `ref()` to a model we did not build point at prod. `--state prod-artifacts` says where prod's manifest is."),
        ("!grep -E \"^from|^join\" target/compiled/...", "print the `from` and `join` lines of the compiled report, to see which tables it read."),
    ],
    "1 model and its 2 tests built, in `ci_marts`. The compiled SQL reads `fct_orders` and `dim_customers` from `marts` (prod), not from `ci_marts`.",
)
code("""
# Slim CI: build only what changed, read everything else from prod
!dbt build -s state:modified+ --defer --state prod-artifacts --target ci
!grep -E "^from|^join" target/compiled/shop/models/marts/rpt_monthly_sales_by_region.sql
""")
md("""
**New in dbt v2: SQL understanding.** dbt v2 parses your SQL itself. With static analysis it finds a wrong column name **before** sending anything to the warehouse. Make a typo and compile:
""")
explain(
    "Older dbt only found a wrong column name when the warehouse ran the query, which costs time and money. dbt v2 understands SQL and can catch it on your machine.",
    [
        ("sed -i \"s/sum(o.net_revenue) .../sum(o.net_revenu) .../\" ...", "make a typo: `net_revenu` instead of `net_revenue`."),
        ("!dbt compile -s rpt_monthly_sales_by_region --static-analysis strict", "compile the report with strict static analysis: dbt checks every column against the columns it knows each model has."),
        ("sed -i \"s/sum(o.net_revenu) .../sum(o.net_revenue) .../\" ...", "fix the typo."),
    ],
    "an error like `No column o.net_revenu found. Available are o.net_revenue, ...`, without any query being sent to the database.",
)
code("""
# Make a typo, compile with static analysis, then fix the typo
!sed -i "s/sum(o.net_revenue)                              as revenue/sum(o.net_revenu)                               as revenue/" models/marts/rpt_monthly_sales_by_region.sql
!dbt compile -s rpt_monthly_sales_by_region --static-analysis strict
!sed -i "s/sum(o.net_revenu)                               as revenue/sum(o.net_revenue)                              as revenue/" models/marts/rpt_monthly_sales_by_region.sql
""")

# ====================================================================== Section 5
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
