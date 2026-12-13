"""The demo, step by step. One list drives both the Colab notebook (make_notebook.py) and the PDF guide,
so the two always match: same step numbers, same code, same explanations.

Every code cell does ONE kind of thing, shown by its type:
  VIEW  - prints a project file so you can read it. Changes nothing.
  EDIT  - changes a project file (or the raw data) on purpose. Builds nothing.
  RUN   - runs part of the pipeline: loads data, builds models, runs tests.
  CHECK - looks at a result: a query, a list, the compiled SQL. Changes nothing.

Items in ITEMS are:
  ("part", title, intro_markdown)       a new part of the guide
  ("md", markdown)                       text shown in both the notebook and the PDF
  ("step", dict)                         one code cell with its explanation
Step dict keys: id, type, title, code, why, syntax [(piece, meaning)], happens, shot (bool), files [paths shown in the PDF]
"""

TYPES = {
    "VIEW": "prints a project file so you can read it. Changes nothing.",
    "EDIT": "changes a project file (or the raw data) on purpose. Builds nothing.",
    "RUN": "runs part of the pipeline: loads data, builds models or runs tests.",
    "CHECK": "looks at a result: a query, a list or the compiled SQL. Changes nothing.",
}

REPO = "https://github.com/amitpandeygit/dbt-shop-demo.git"
ITEMS = []


def part(title, intro=""):
    ITEMS.append(("part", title, intro.strip()))


def md(text):
    ITEMS.append(("md", text.strip()))


def step(id, type, title, code, why, syntax, happens, shot=None, files=None):
    assert type in TYPES
    ITEMS.append(("step", dict(id=id, type=type, title=title, code=code.strip(), why=why.strip(),
                               syntax=syntax, happens=happens.strip(),
                               shot=(type in ("RUN", "CHECK")) if shot is None else shot,
                               files=files or [])))


# =====================================================================================================
part("Part 1. Open the notebook and set up", """
A fresh Colab machine has nothing on it. These four steps get the project, install dbt, load the raw data and install the one package the project uses.
""")

step("1.1", "RUN", "Get the project and install dbt", f"""
# RUN - gets the project from GitHub and installs dbt v2 and DuckDB.
# Running this cell again starts the whole demo from a clean copy.
%cd /content
!rm -rf dbt-shop-demo
!git clone -q {REPO}
%cd /content/dbt-shop-demo
!pip install -q -r requirements.txt
!apt-get -qq install -y tree > /dev/null
import os
os.environ["DBT_PROFILES_DIR"] = "/content/dbt-shop-demo"
os.environ["DBT_LOG_FORMAT"] = "text"
!dbt --version
""",
     "Every later cell needs the project files and dbt. Running this cell again also throws away every change made by the demo, so it is the way to start again.",
     [("%cd /content", "go to Colab's main folder."),
      ("!rm -rf dbt-shop-demo", "delete any old copy of the project. `rm -rf` removes a folder and everything in it."),
      ("!git clone -q <url>", "download the project from GitHub into a new folder `dbt-shop-demo`. `-q` (quiet) prints less."),
      ("%cd /content/dbt-shop-demo", "work inside the project folder from now on. dbt commands must run in the folder that has `dbt_project.yml`."),
      ("!pip install -q -r requirements.txt", "install the two packages listed in `requirements.txt`: `dbt==2.0.19` and `duckdb==1.5.4`."),
      ("!apt-get ... tree", "install `tree`, a small tool that prints folders as a tree (used in Step 3.1)."),
      ('os.environ["DBT_PROFILES_DIR"]', "tell dbt where `profiles.yml` (the connection settings) is. Without it, dbt looks in your home folder."),
      ('os.environ["DBT_LOG_FORMAT"] = "text"', "print plain log lines. Without it, dbt v2 draws moving progress bars that look messy in a notebook."),
      ("!dbt --version", "print the dbt version, to check the install worked.")],
     "the last lines say `dbt 2.0.19`. The cell takes about a minute.")

step("1.2", "RUN", "Load batch 1 of the raw data", """
# RUN - loads batch 1 of the raw data into the warehouse (the file shop.duckdb).
!python scripts/load_raw.py
""",
     "dbt never loads data from outside; it only transforms data that is already in the warehouse. In a company, a tool such as Fivetran or Airbyte copies the app database in. Here our small script `load_raw.py` plays that part.",
     [("python scripts/load_raw.py", "run the loader. It creates the database file `shop.duckdb`, makes a schema `raw`, and copies four CSV files into four raw tables. It adds a column `_loaded_at` to every row: the time the row arrived."),],
     "four lines with row counts: 300 customers, 2,000 orders, 3,965 order items and 2,159 payments.")

step("1.3", "VIEW", "See which package the project uses", """
# VIEW - prints packages.yml, the list of packages this project needs.
!cat packages.yml
""",
     "A package is a dbt project written by someone else, with ready-made tests and macros. Before installing, look at what is asked for.",
     [("cat packages.yml", "print the file. `cat` only prints; it changes nothing.")],
     "one package, `dbt-labs/dbt_utils`, with a range of allowed versions.", files=["packages.yml"])

step("1.4", "RUN", "Install the package", """
# RUN - downloads the packages listed in packages.yml into the folder dbt_packages/.
!dbt deps
""",
     "dbt can only use a package after it is downloaded, the same way Python needs `pip install` before `import`.",
     [("dbt deps", "read `packages.yml`, download each package, and put it in `dbt_packages/`. `deps` is short for dependencies.")],
     "a line saying `dbt_utils` was installed (version 1.4.x).")

# =====================================================================================================
part("Part 2. dbt and modern ELT (session section 1)", """
ELT means Extract, Load, Transform: a loader copies raw data into the warehouse first, exactly as it is, and the cleaning happens later, inside the warehouse, with SQL. dbt is the T. Each dbt model is one `select` statement; dbt saves its result as a view or a table, in the right order, and tests and documents it. The data never leaves the warehouse.

**raw data -> sources -> staging -> intermediate -> marts -> tests -> docs**

Before cleaning anything, we look at the raw data, so we know what dbt has to fix.
""")

step("2.1", "CHECK", "Look at the raw orders", """
%%bash
# CHECK - reads 5 rows of the raw orders table. Nothing is created or changed.
dbt show --inline "select * from {{ source('shop', 'orders') }}" --limit 5
""",
     "To see the problems in the raw data before we clean it.",
     [("dbt show", "run a query and print the first rows as a table."),
      ('--inline "select ..."', "the query is typed right here, instead of being a model file."),
      ("{{ source('shop', 'orders') }}", "dbt's name for a raw table: source `shop`, table `orders`. dbt turns it into `raw.orders` (declared in `_sources.yml`, Step 3.5)."),
      ("--limit 5", "print only 5 rows."),
      ("%%bash (first line)", "runs the cell as a terminal script. We need it because the command contains `{{ }}`; a line starting with `!` would break it.")],
     "`status` is in mixed case (`SHIPPED`, `delivered`), and every row has the loader's `_loaded_at` column.")

step("2.2", "CHECK", "Look at the raw customers", """
%%bash
# CHECK - reads three chosen customers from the raw customers table.
dbt show --inline "select customer_id, email, city from {{ source('shop', 'customers') }} where customer_id in (3, 7, 23)"
""",
     "Customer data is messy too. Three customers show the typical problems.",
     [("select customer_id, email, city ... where customer_id in (3, 7, 23)", "an ordinary SQL query that picks three customers by id.")],
     "customer 7's email has spaces and capitals; customer 23's city is `Lucknow` with a capital, and the email ends in `@example` with no proper domain. Staging fixes the spaces and case (Step 3.6); a test catches the bad email (Steps 5.1 and 5.9).")

# =====================================================================================================
part("Part 3. The dbt project, sources, models and the DAG (session section 2)", """
A dbt project is just folders of text files: `.sql` files hold models, `.yml` files hold settings, sources, tests and descriptions. In this part we read the main files, build the models, and see how dbt works out the order.
""")

step("3.1", "VIEW", "See the project's folders", """
# VIEW - prints the project's folders and files as a tree.
!tree -I 'target|logs|data|scripts|dbt_packages|*.ipynb|docs_site' --dirsfirst
""",
     "Seeing the layout first makes every later step easier to place.",
     [("tree", "print folders and files as a tree."),
      ("-I '...'", "hide these names (build output, raw data, scripts). The `|` separates the names."),
      ("--dirsfirst", "list folders before files.")],
     "`models/` split into `staging`, `intermediate` and `marts`, plus `macros/`, `seeds/`, `snapshots/` and `tests/`. Each folder is one idea in dbt.", shot=True)

step("3.2", "VIEW", "Read the project file", """
# VIEW - prints dbt_project.yml, the main settings file.
!cat dbt_project.yml
""",
     "`dbt_project.yml` sets defaults for whole folders, so each model does not repeat the same settings.",
     [("cat dbt_project.yml", "print the file.")],
     "staging models are `view`s, intermediate models are `ephemeral`, marts are `table`s; each folder gets its own `+schema` and `+tags`; and two `vars` (`lookback_hours` and `report_start_date`) that can be changed when running.", files=["dbt_project.yml"])

step("3.3", "VIEW", "Read the connection settings", """
# VIEW - prints profiles.yml, which says where the warehouse is.
!cat profiles.yml
""",
     "dbt must know which database to connect to. Real teams keep three places apart: their own work, pull request checks, and production.",
     [("cat profiles.yml", "print the file.")],
     "three targets: `dev` (your own work), `ci` (pull request checks) and `prod` (the real tables). All three use the same file `shop.duckdb` here, with different schemas. For BigQuery or Snowflake, only this file changes.", files=["profiles.yml"])

step("3.4", "CHECK", "Check the connection", """
# CHECK - tests the connection and the project files. Changes nothing.
!dbt debug
""",
     "Run this first whenever dbt seems broken: it tells you if the problem is the connection or the files.",
     [("dbt debug", "read `profiles.yml` and `dbt_project.yml`, connect to the warehouse, and report each check.")],
     "`Debugging connection test: OK` and `All checks passed!`.")

step("3.5", "VIEW", "Read the sources file", """
# VIEW - prints _sources.yml, where the raw tables are declared.
!cat models/staging/_sources.yml
""",
     "Sources tell dbt where the raw tables are. Models then write `source('shop', 'orders')` instead of a table name, and dbt can draw raw tables in the lineage graph and check that they are fresh.",
     [("cat models/staging/_sources.yml", "print the file.")],
     "source `shop` in schema `raw` with four tables; `loaded_at_field` (the column with the arrival time) and the freshness rule: warn if the newest row is more than 12 hours old, error if more than 24 (used in Step 5.17).", files=["models/staging/_sources.yml"])

step("3.6", "VIEW", "Read a staging model", """
# VIEW - prints the staging model for orders.
!cat models/staging/stg_orders.sql
""",
     "Staging is the first layer of cleaning: one model per raw table, one clean row per record. This one shows a model is just a `select`.",
     [("cat models/staging/stg_orders.sql", "print the model.")],
     "it reads `source('shop', 'orders')`; `qualify row_number() over (partition by order_id order by updated_at desc, _loaded_at desc) = 1` keeps only the newest copy of each order (the loader sometimes sends a row twice); `lower(status)` makes the status lower case.", files=["models/staging/stg_orders.sql"])

step("3.7", "RUN", "Build the staging models", """
# RUN - builds every model in the models/staging folder.
!dbt run -s staging
""",
     "To create the clean staging views in the warehouse.",
     [("dbt run", "build models: dbt turns each model into `create view ... as select ...` (or `create table`) and sends it to the warehouse. It runs no tests."),
      ("-s staging", "`-s` means select. `staging` is a folder name, so dbt builds every model in `models/staging/`.")],
     "4 lines `Succeeded model dev_staging.stg_... (view)`, and the summary `4 total | 4 success`. The schema is `dev_staging`: dbt puts the target name `dev` in front, so every developer gets a separate copy.")

step("3.8", "CHECK", "Look at the clean orders", """
# CHECK - runs the stg_orders query and prints 5 rows. Changes nothing.
!dbt show -s stg_orders --limit 5
""",
     "To check that staging did its job.",
     [("dbt show -s stg_orders", "run the model's query and print rows. Nothing is saved."),
      ("--limit 5", "only 5 rows.")],
     "every `status` is now lower case.")

step("3.9", "VIEW", "Read a model that uses ref()", """
# VIEW - prints an intermediate model that reads another model with ref().
!cat models/intermediate/int_order_items_summed.sql
""",
     "Models build on other models. `ref()` is how one model reads another.",
     [("cat models/intermediate/int_order_items_summed.sql", "print the model.")],
     "`from {{ ref('stg_order_items') }}` instead of a table name. `ref()` tells dbt two things: which table to read, and that this model must be built after `stg_order_items`. dbt reads every `ref()` and `source()` and draws the dependency graph, the DAG, from them.", files=["models/intermediate/int_order_items_summed.sql"])

step("3.10", "CHECK", "List parts of the DAG", """
# CHECK - lists what three different selections pick. dbt ls runs nothing.
!echo "--- +fct_orders (what it needs)";  dbt ls -s +fct_orders --resource-type model -q
!echo "--- stg_orders+ (what uses it)";   dbt ls -s stg_orders+ --resource-type model -q
!echo "--- tag:finance";                  dbt ls -s tag:finance --resource-type model -q
""",
     "Real projects have hundreds of models; you rarely build all of them. Selectors pick a part of the DAG, and `dbt ls` shows what a selection picks without running it.",
     [("echo \"--- ...\"", "print a heading, so the three lists are easy to tell apart."),
      ("dbt ls", "list the nodes a selection picks."),
      ("-s +fct_orders", "`+` before the name: the model and everything it needs (its parents, all the way up)."),
      ("-s stg_orders+", "`+` after the name: the model and everything that uses it (its children, all the way down)."),
      ("-s tag:finance", "every model with the tag `finance`."),
      ("--resource-type model", "list only models, not tests."),
      ("-q", "quiet: print only the names.")],
     "`+fct_orders` lists the 3 staging and 2 intermediate models it needs; `stg_orders+` lists `fct_orders`, `dim_customers` and the report; `tag:finance` lists `fct_orders` and the report.")

step("3.11", "RUN", "Load the seed", """
# RUN - loads the small CSV files in seeds/ into the warehouse as tables.
!dbt seed
""",
     "`dim_customers` needs to know each city's state and region. That list is not in the shop app, so it lives in the project as a CSV file, a seed.",
     [("dbt seed", "read each CSV in `seeds/` and create a table from it (here `city_region`, in schema `dev_reference`).")],
     "`Succeeded seed dev_reference.city_region`.")

step("3.12", "RUN", "Build all the models", """
# RUN - builds every model in the project, in DAG order.
!dbt run
""",
     "To build the whole chain, from staging to the report, and see dbt work out the order by itself.",
     [("dbt run", "with no `-s`, build every model in the project.")],
     "the staging views start first, then `fct_orders` (incremental), then `dim_customers`, then the report, because each needs the one before. The 2 intermediate models show `no-op`: they are ephemeral and create nothing.")

step("3.13", "RUN", "Build and test everything", """
# RUN - seeds, models, snapshots and tests together, in DAG order.
!dbt build
""",
     "This is the command a real pipeline runs. A model's tests run straight after the model; if a test fails, everything after it is skipped, so bad data does not reach the reports.",
     [("dbt build", "do `dbt seed`, `dbt run`, `dbt snapshot` and `dbt test` together, in DAG order. In dbt v2 the unit tests run first.")],
     "the summary `42 total | 39 success | 1 warn | 2 no-op`. The warning is the email test, which found 4 bad emails; that is on purpose (Step 5.9).")

step("3.14", "RUN", "Write the documentation website", """
# RUN - writes the documentation website into the folder docs_site.
!dbt docs generate --output-dir docs_site
""",
     "dbt documents every model, column and test, and draws the lineage graph. In dbt v2 the docs are a small static website.",
     [("dbt docs generate", "collect every description, column, test and the DAG, and write the website."),
      ("--output-dir docs_site", "put the website in the folder `docs_site`.")],
     "a line saying the docs were written to `docs_site`.")

step("3.15", "RUN", "Show the documentation website", """
# RUN - starts a small web server for docs_site and shows the website below.
!pkill -f "http.server 8001"
!nohup python -m http.server 8001 --directory /content/dbt-shop-demo/docs_site > docs.log 2>&1 &
import time; time.sleep(3)
from google.colab import output
output.serve_kernel_port_as_iframe(8001, height=650)
""",
     "A website needs a web server. We start one inside Colab and show the site below the cell.",
     [("pkill -f \"http.server 8001\"", "stop a server left over from an earlier run, so we do not show an old site."),
      ("nohup python -m http.server 8001 --directory ... &", "start Python's simple web server on port 8001, serving `docs_site`. `&` runs it in the background so the cell can finish; `nohup` keeps it running; `> docs.log 2>&1` sends its messages to a file."),
      ("time.sleep(3)", "wait 3 seconds for the server to start."),
      ("output.serve_kernel_port_as_iframe(8001, height=650)", "Colab's way of showing that website inside the notebook.")],
     "the docs site appears below the cell. Click `fct_orders`, then scroll to the lineage graph: what feeds the model on the left, what uses it on the right.")

# =====================================================================================================
part("Part 4. Transformations, materialisations and incremental models (session section 3)", """
First we read the three mart models and see how dbt saves each model (its materialisation). Then batch 2 arrives with real-world problems, and we see how an incremental model handles them.
""")

step("4.1", "VIEW", "Read the fact table", """
# VIEW - prints fct_orders.sql, the main table of the project.
!cat models/marts/fct_orders.sql
""",
     "`fct_orders` is one row per order with its items and payments, and our incremental model. The rest of this part is about it.",
     [("cat models/marts/fct_orders.sql", "print the model.")],
     "the `config()` block (incremental, MERGE on `order_id`, add new columns); three `ref()`s and two joins; the calculated column `net_revenue` (0 for cancelled and returned); and the `{% if is_incremental() %}` block, which on later runs reads only rows loaded in the last `lookback_hours` hours.", files=["models/marts/fct_orders.sql"])

step("4.2", "VIEW", "Read the customer table", """
# VIEW - prints dim_customers.sql.
!cat models/marts/dim_customers.sql
""",
     "`dim_customers` is a dimension table: one row per customer, with details and order totals.",
     [("cat models/marts/dim_customers.sql", "print the model.")],
     "aggregation (`count`, `sum`, `min`, `max` with `group by`) in a CTE; `ref('city_region')`, the seed, used like any model; and an exact type, `decimal(12, 2)`, because this model has a contract (Step 6.5).", files=["models/marts/dim_customers.sql"])

step("4.3", "VIEW", "Read the report", """
# VIEW - prints the monthly sales report model.
!cat models/marts/rpt_monthly_sales_by_region.sql
""",
     "The report is what the business reads: sales per month per region.",
     [("cat models/marts/rpt_monthly_sales_by_region.sql", "print the model.")],
     "a filter (`where o.net_revenue > 0`), `group by` month and region, and `{{ var(\"report_start_date\") }}`: the first month comes from a variable, not a fixed date.", files=["models/marts/rpt_monthly_sales_by_region.sql"])

step("4.4", "CHECK", "Look at the report", """
# CHECK - runs the report and prints 8 rows.
!dbt show -s rpt_monthly_sales_by_region --limit 8
""",
     "To see the end result of the whole chain.",
     [("dbt show -s rpt_monthly_sales_by_region --limit 8", "run the report's query and print 8 rows.")],
     "one row per month and region. January, East: 15 orders, revenue 16,474, average order value 1,098.27.")

md("""
**Materialisations** - how dbt saves a model in the warehouse.

| Materialisation | What dbt creates | Used here for |
|---|---|---|
| view | a saved query; runs every time someone reads it | staging |
| table | the data itself, rebuilt on every run | dim_customers, the report |
| incremental | a table that only processes new or changed rows after the first run | fct_orders |
| ephemeral | nothing; its SQL is pasted into other models as a CTE | intermediate |
""")

step("4.5", "CHECK", "See what dbt created in the warehouse", """
%%bash
# CHECK - lists the tables and views in the dev schemas.
dbt show --inline "select table_schema, table_name, table_type from information_schema.tables where table_schema like 'dev%' order by 1, 2" --limit 20
""",
     "To see the materialisations from the table above in the warehouse itself.",
     [("information_schema.tables", "the database's own list of every table and view."),
      ("where table_schema like 'dev%'", "only the schemas that start with `dev`.")],
     "staging models are `VIEW`s; marts, the seed and the snapshot are `BASE TABLE`s; the intermediate models are not there at all, because ephemeral models are never created.")

step("4.6", "CHECK", "See where the ephemeral models went", """
# CHECK - compiles fct_orders to plain SQL and prints the first 40 lines.
!dbt compile -s fct_orders --quiet
!grep -v '^\\s*$' target/compiled/shop/models/marts/fct_orders.sql | head -40
""",
     "Ephemeral models create nothing, so where did they go? We look at the SQL dbt actually sends.",
     [("dbt compile -s fct_orders", "fill in all the Jinja (`ref()`, `config`, `if`) and write plain SQL to `target/compiled/`. Nothing runs in the warehouse."),
      ("--quiet", "print less log text."),
      ("grep -v '^\\s*$' <file>", "print the file without blank lines. `-v` means \"lines that do NOT match\"; `^\\s*$` matches an empty line."),
      ("| head -40", "show only the first 40 lines.")],
     "`with __dbt__cte__int_order_items_summed as (...)` at the top: each intermediate model is pasted in as a CTE, and every `ref()` is now a real table name.")

step("4.7", "EDIT", "Make stg_orders a table", """
%%bash
# EDIT - adds one config line at the top of stg_orders.sql. Builds nothing.
sed -i "1i {{ config(materialized='table') }}" models/staging/stg_orders.sql
""",
     "Changing how a model is saved is one line of config; the SQL stays the same. We change it, build it, check it, and then undo it.",
     [("sed -i \"...\" <file>", "`sed` edits text; `-i` saves the change into the file."),
      ("1i <text>", "insert `<text>` as a new line 1."),
      ("{{ config(materialized='table') }}", "a config line inside a model. It wins over the folder default in `dbt_project.yml`.")],
     "nothing is printed. `stg_orders.sql` now starts with the config line (Step 4.8 shows it). The change is only on this Colab copy; GitHub is not changed.")

step("4.8", "VIEW", "See the changed line", """
# VIEW - prints the first 3 lines of stg_orders.sql.
!head -3 models/staging/stg_orders.sql
""",
     "To confirm the edit before building.",
     [("head -3 <file>", "print the first 3 lines of a file.")],
     "`{{ config(materialized='table') }}` on line 1.", shot=True)

step("4.9", "RUN", "Build stg_orders as a table", """
# RUN - builds only stg_orders, now as a table.
!dbt run -s stg_orders
""",
     "To apply the new materialisation.",
     [("dbt run -s stg_orders", "build one model, selected by name.")],
     "`Succeeded model dev_staging.stg_orders (table)`: it says `table` now, not `view`.")

step("4.10", "CHECK", "Check its type in the warehouse", """
%%bash
# CHECK - asks the database whether stg_orders is a table or a view.
dbt show --inline "select table_name, table_type from information_schema.tables where table_name = 'stg_orders'"
""",
     "To see the change in the warehouse, not just in dbt's log.",
     [("where table_name = 'stg_orders'", "only the row for this model.")],
     "`BASE TABLE` instead of `VIEW`.")

step("4.11", "EDIT", "Undo the change", """
# EDIT - puts stg_orders.sql back to the version from GitHub.
!git checkout -q models/staging/stg_orders.sql
""",
     "The rest of the demo expects a view, so we throw our edit away.",
     [("git checkout <file>", "replace the file with the version from the last commit (the GitHub version). Our edit is gone."),
      ("-q", "quiet.")],
     "nothing is printed. The config line is gone.")

step("4.12", "RUN", "Build stg_orders as a view again", """
# RUN - rebuilds stg_orders, which is a view again.
!dbt run -s stg_orders --quiet
""",
     "The file is back to normal, but the warehouse still has the table. Building again turns it back into a view.",
     [("dbt run -s stg_orders --quiet", "build the one model and print only the summary.")],
     "the summary shows 1 success.", shot=False)

md("""
### Incremental models on real-world data

An incremental model builds the whole table on its first run. On later runs it only processes new or changed rows, and MERGEs them in: rows whose key (`order_id`) already exists are updated, the rest are inserted.

Batch 2 arrives two weeks later: 150 new orders, 40 orders that changed from shipped to delivered, 2 refunded orders, **12 late orders** (placed in April and May while the app was offline, so their `updated_at` is old), **5 duplicate rows** (the loader retried), a **new column** `channel`, and customer 5 moved city.
""")

step("4.13", "CHECK", "Count the orders before batch 2", """
%%bash
# CHECK - counts the orders in fct_orders and finds the newest updated_at.
dbt show --inline "select count(*) as orders, max(updated_at) as newest_updated_at from {{ ref('fct_orders') }}"
""",
     "To have a number to compare with after batch 2.",
     [("{{ ref('fct_orders') }}", "inside `--inline`, `ref()` works as in a model."),
      ("count(*), max(updated_at)", "how many rows, and the latest change time.")],
     "2,000 orders; newest `updated_at` on 30 June 2026.")

step("4.14", "RUN", "Load batch 2", """
# RUN - the loader adds batch 2 to the raw tables. dbt is not involved yet.
!python scripts/load_raw.py 2
""",
     "This is new data arriving, as it would every day in a real company.",
     [("python scripts/load_raw.py 2", "with `2`, the loader adds the batch 2 files to the raw tables instead of starting fresh. It adds the new `channel` column to `raw.orders`, deletes the 40 changed orders and inserts all batch 2 rows.")],
     "the loader's summary: `raw.orders` now has 2,167 rows, and a message that the source sent a new column, `channel`.")

step("4.15", "CHECK", "Look for duplicate rows", """
%%bash
# CHECK - compares rows with different orders in the raw table.
dbt show --inline "select count(*) as raw_rows, count(distinct order_id) as distinct_orders from {{ source('shop', 'orders') }}"
""",
     "If there are more rows than orders, some orders were sent twice.",
     [("count(distinct order_id)", "how many different orders.")],
     "2,167 rows but 2,162 orders: 5 duplicates.")

step("4.16", "CHECK", "Look for late orders", """
%%bash
# CHECK - lists new orders whose updated_at is OLDER than the newest row already in fct_orders.
dbt show --inline "select order_id, order_date, updated_at, _loaded_at from {{ source('shop', 'orders') }} where updated_at < (select max(updated_at) from {{ ref('fct_orders') }}) and order_id > 3000 order by order_id" --limit 5
""",
     "Late orders are the trap for incremental models. We find them before running dbt.",
     [("order_id > 3000", "only new orders (batch 2 ids start above 3000)."),
      ("updated_at < (select max(updated_at) ...)", "changed earlier than the newest row we already have.")],
     "orders with an `updated_at` in April or May, but a `_loaded_at` of today.")

md("""
**First, the common mistake.** A common incremental filter is \"take rows changed after the newest one I have\" (`updated_at`). We switch the model to that filter, run it, and check the result with the reconciliation test `assert_fct_orders_complete`, which lists orders that are in staging but missing from the fact table.
""")

step("4.17", "EDIT", "Switch to the common (wrong) filter", """
%%bash
# EDIT - replaces the filter line in fct_orders.sql with a filter on updated_at.
sed -i "s/^where o._loaded_at > .*/where o.updated_at > (select max(updated_at) from {{ this }})/" models/marts/fct_orders.sql
""",
     "To see with our own eyes how this filter loses data.",
     [("sed -i \"s/old/new/\" <file>", "find `old` and replace it with `new`, and save the file."),
      ("^where o._loaded_at > .*", "the old text: a line starting (`^`) with `where o._loaded_at >`, then anything (`.*`)."),
      ("where o.updated_at > (select max(updated_at) from {{ this }})", "the new text. `{{ this }}` means the model's own table.")],
     "nothing is printed. The filter line is changed (Step 4.18 shows it).")

step("4.18", "VIEW", "See the filter line", """
# VIEW - prints the line of fct_orders.sql that starts with "where".
!grep -n "^where" models/marts/fct_orders.sql
""",
     "To confirm the edit.",
     [("grep -n \"^where\" <file>", "print lines that start with `where`; `-n` shows the line number.")],
     "`where o.updated_at > (select max(updated_at) from {{ this }})`.", shot=True)

step("4.19", "RUN", "Run fct_orders with the wrong filter", """
# RUN - incremental run of fct_orders.
!dbt run -s fct_orders
""",
     "The table already exists, so this is an incremental run: only rows that pass the filter are merged in.",
     [("dbt run -s fct_orders", "build one model. For an incremental model that already exists, `is_incremental()` is true, so the filter is used.")],
     "`Succeeded model dev_marts.fct_orders (incremental)`.")

step("4.20", "CHECK", "Count the orders", """
%%bash
# CHECK - counts the orders in fct_orders.
dbt show --inline "select count(*) as orders from {{ ref('fct_orders') }}"
""",
     "To compare with the 2,162 different orders we expect.",
     [("count(*)", "number of rows.")],
     "2,150, not 2,162.")

step("4.21", "RUN", "Run the reconciliation test", """
# RUN - runs one test, which lists orders that are in staging but missing from fct_orders.
# This test is expected to FAIL here; "|| true" stops the failure from stopping the cell.
!dbt test -s assert_fct_orders_complete || true
""",
     "To find which orders are missing.",
     [("dbt test -s assert_fct_orders_complete", "run one test, selected by name. The test is a SQL file in `tests/` that returns the missing rows."),
      ("|| true", "shell: if the command fails, carry on anyway.")],
     "the test fails with 12 results: exactly the 12 late orders, skipped because their `updated_at` is older than the newest row already in the table.")

md("""
2,000 + 150 new = 2,150, but there should be 2,162. **The fix:** filter on `_loaded_at`, the time the row reached the warehouse, with a small lookback window. Re-reading a few rows is safe because MERGE updates an order that is already there instead of adding it twice.
""")

step("4.22", "EDIT", "Put back the correct filter", """
# EDIT - puts fct_orders.sql back to the GitHub version, which filters on _loaded_at.
!git checkout -q models/marts/fct_orders.sql
""",
     "To apply the fix.",
     [("git checkout -q <file>", "replace the file with the GitHub version.")],
     "nothing is printed.")

step("4.23", "VIEW", "See the filter line again", """
# VIEW - prints the line of fct_orders.sql that starts with "where".
!grep -n "^where" models/marts/fct_orders.sql
""",
     "To confirm the fix.",
     [("grep -n \"^where\" <file>", "print lines that start with `where`.")],
     "`where o._loaded_at > (select max(_loaded_at) from {{ this }}) - interval '{{ var(\"lookback_hours\") }} hours'`.", shot=True)

step("4.24", "RUN", "Run fct_orders with the correct filter", """
# RUN - incremental run of fct_orders.
!dbt run -s fct_orders
""",
     "To pick up the rows the wrong filter missed.",
     [("dbt run -s fct_orders", "incremental run. It reads every row loaded in the last 24 hours, which includes the 12 late orders.")],
     "`Succeeded model dev_marts.fct_orders (incremental)`.")

step("4.25", "CHECK", "Count the orders again", """
%%bash
# CHECK - counts the orders in fct_orders.
dbt show --inline "select count(*) as orders from {{ ref('fct_orders') }}"
""",
     "To confirm nothing is missing now.",
     [("count(*)", "number of rows.")],
     "2,162.")

step("4.26", "RUN", "Run the reconciliation test again", """
# RUN - runs the reconciliation test again.
!dbt test -s assert_fct_orders_complete
""",
     "To prove the fix with the same test that found the problem.",
     [("dbt test -s assert_fct_orders_complete", "run one test.")],
     "`Passed`. No full rebuild was needed; the next incremental run repaired the table.")

step("4.27", "CHECK", "See the MERGE statement dbt ran", """
# CHECK - prints the SQL dbt ran for the last incremental run, from MERGE INTO onwards.
!sed -n '/MERGE INTO/,$p' target/run/shop/models/marts/fct_orders.sql | grep -v '^\\s*$' | head -12
""",
     "To understand what `incremental_strategy='merge'` really does.",
     [("target/run/...", "dbt saves the exact SQL it ran in `target/run/`."),
      ("sed -n '/MERGE INTO/,$p' <file>", "print (`p`) from the line containing `MERGE INTO` to the end (`$`). `-n` prints nothing else. Here `sed` only prints; it does not change the file."),
      ("grep -v '^\\s*$' | head -12", "drop blank lines, show the first 12.")],
     "`MERGE INTO ... USING ... ON ... order_id`, then `WHEN MATCHED THEN UPDATE` (existing order: update it) and `WHEN NOT MATCHED THEN INSERT` (new order: add it).")

step("4.28", "CHECK", "Check that staging removed the duplicates", """
%%bash
# CHECK - counts rows in the raw table and in staging, side by side.
dbt show --inline "select (select count(*) from {{ source('shop', 'orders') }}) as raw_rows, (select count(*) from {{ ref('stg_orders') }}) as staging_rows"
""",
     "MERGE needs one row per key in the new data. DuckDB's MERGE inserts both copies of a new order if there are duplicates, and the `unique` test would then fail.",
     [("(select count(*) from ...) as raw_rows", "a sub-query for each count, so both appear in one row.")],
     "2,167 raw rows and 2,162 staging rows: staging removed the 5 duplicates.")

md("""
**A schema change.** The source now sends `channel`. We add it to staging and to the fact table. Because `on_schema_change='append_new_columns'`, the incremental run adds the column to the existing table, with no full rebuild.

| on_schema_change | What happens when the model gets a new column |
|---|---|
| ignore (default) | the new column is silently left out of the table |
| append_new_columns | the column is added; old rows are empty |
| sync_all_columns | columns are added and removed to match the model |
| fail | the run stops with an error |
""")

step("4.29", "EDIT", "Add the channel column to two models", r"""
# EDIT - adds a "channel" line to stg_orders.sql and to fct_orders.sql.
!sed -i "s/^    lower(status)   as status,/    lower(status)   as status,\n    channel,/" models/staging/stg_orders.sql
!sed -i "s/^    o.status,/    o.status,\n    o.channel,/" models/marts/fct_orders.sql
""",
     "A new column in the source is a common real-world change. We add it to our models.",
     [("s/^    lower(status)   as status,/...\\n    channel,/", "find the status line in staging and replace it with itself plus a new line (`\\n`) `channel,`."),
      ("s/^    o.status,/...\\n    o.channel,/", "the same in the fact table.")],
     "nothing is printed.")

step("4.30", "VIEW", "See the new lines", """
# VIEW - prints the lines that mention channel in the two models.
!grep -n "channel" models/staging/stg_orders.sql models/marts/fct_orders.sql
""",
     "To confirm both edits.",
     [("grep -n \"channel\" <file1> <file2>", "print matching lines from both files, with file name and line number.")],
     "one `channel` line in each file.", shot=True)

step("4.31", "RUN", "Build the two models", """
# RUN - builds stg_orders and fct_orders.
!dbt run -s stg_orders fct_orders
""",
     "To add the column to the existing table.",
     [("dbt run -s stg_orders fct_orders", "build two models, named one after the other. dbt still builds them in DAG order."),],
     "both succeed, with no full rebuild. dbt ran `alter table ... add column channel` before the MERGE.")

step("4.32", "CHECK", "Count the orders per channel", """
%%bash
# CHECK - counts orders per channel.
dbt show --inline "select channel, count(*) as orders from {{ ref('fct_orders') }} group by 1 order by 2 desc"
""",
     "To see what the new column holds.",
     [("group by 1 order by 2 desc", "group by the first column, sort by the second (the count), biggest first.")],
     "1,960 orders with an empty channel (batch 1 rows, sent before the column existed), 137 `app` and 65 `web`.")

step("4.33", "RUN", "Rebuild the fact table from all the data", """
# RUN - drops fct_orders and builds it again from every row.
!dbt run -s fct_orders --full-refresh
""",
     "An incremental model only fixes rows it re-reads. After a logic change that affects old rows, you rebuild once from all the data.",
     [("--full-refresh", "ignore the existing table: rebuild it as if it were the first run. `is_incremental()` is false.")],
     "`Succeeded model dev_marts.fct_orders`. Old orders still have an empty `channel`: batch 1 never had that column, and a full refresh cannot invent data; it only re-applies the current logic to all rows.")

# =====================================================================================================
part("Part 5. Testing, documentation and advanced dbt (session section 4, first half)", """
| Kind of test | Written in | Examples here |
|---|---|---|
| generic, built in | YAML | `unique`, `not_null`, `accepted_values`, `relationships` |
| generic, from a package or your own | YAML | `dbt_utils.expression_is_true`, `not_negative` |
| singular | a `.sql` file in `tests/` | `assert_paid_equals_items`, `assert_fct_orders_complete` |
| unit test | YAML, with hand-made rows | `stg_orders_keeps_newest_copy_and_lowers_status` |

Every data test is a query that returns the **bad** rows. No rows means the test passes.
""")

step("5.1", "VIEW", "Read the staging tests", """
# VIEW - prints _staging.yml, where the staging models' tests and descriptions are.
!cat models/staging/_staging.yml
""",
     "Tests are written in YAML next to the models they check. This file shows most kinds in one place.",
     [("cat models/staging/_staging.yml", "print the file.")],
     "`unique` and `not_null` on keys; `relationships` (every order's customer must exist); `accepted_values` on `status` (five values allowed); the email rule from `dbt_utils` with `warn_if`, `error_if` and `store_failures`; and our own `not_negative`.", files=["models/staging/_staging.yml"])

step("5.2", "RUN", "Run all the tests", """
# RUN - runs every test in the project. Builds nothing.
!dbt test
""",
     "Batch 2 brought new data. Does it still meet our rules?",
     [("dbt test", "run every data test and unit test.")],
     "one test **fails**: `accepted_values` on `stg_orders.status`, with 1 result. The email test warns.")

step("5.3", "CHECK", "Find the bad value", """
%%bash
# CHECK - counts orders per status.
dbt show --inline "select status, count(*) as orders from {{ ref('stg_orders') }} group by 1 order by 2 desc" --limit 10
""",
     "When a test fails, find out why before changing anything.",
     [("group by 1", "one row per status.")],
     "a sixth status, `refunded`, with 2 orders. The test allows only five values. 1 result means one bad value.")

step("5.4", "RUN", "Build: see a failure stop the pipeline", """
# RUN - builds and tests stg_orders and everything after it.
!dbt build -s stg_orders+
""",
     "This is why pipelines use `dbt build`: when a test fails, the models after it are skipped, and the reports keep their last good data.",
     [("dbt build -s stg_orders+", "build and test `stg_orders` and all its children, in order.")],
     "1 error and 15 skipped: `fct_orders`, `dim_customers`, the report and their tests show `SKIP`.")

step("5.5", "EDIT", "Allow the new status", r"""
# EDIT - adds 'refunded' to the allowed values, and counts it as zero revenue.
!sed -i "s/'cancelled', 'returned'\]/'cancelled', 'returned', 'refunded']/" models/staging/_staging.yml
!sed -i "s/when o.status in ('cancelled', 'returned') then 0/when o.status in ('cancelled', 'returned', 'refunded') then 0/" models/marts/fct_orders.sql
""",
     "`refunded` is a real new status, not an error. So we change our rules.",
     [("s/'cancelled', 'returned'\\]/...'refunded']/", "in `_staging.yml`, add `'refunded'` to the list. `\\]` means a real `]` (in `sed`, `]` alone has a special meaning)."),
      ("s/when o.status in (...) then 0/...", "in `fct_orders.sql`, add `'refunded'` to the statuses that earn nothing.")],
     "nothing is printed. Both files are changed on this Colab copy only.")

step("5.6", "VIEW", "See the changed lines", """
# VIEW - prints the lines that mention refunded in the two files.
!grep -n "refunded" models/staging/_staging.yml models/marts/fct_orders.sql
""",
     "To confirm both edits.",
     [("grep -n \"refunded\" <file1> <file2>", "print matching lines with file name and line number.")],
     "one line in each file.", shot=True)

step("5.7", "CHECK", "Compare with GitHub", """
# CHECK - shows how the two files on this Colab copy differ from GitHub.
!git diff models/staging/_staging.yml models/marts/fct_orders.sql
""",
     "Our edits exist only on this Colab copy. `git diff` proves it, and shows exactly what changed.",
     [("git diff <files>", "compare the files with the last commit. Lines starting with `-` are the GitHub version; lines starting with `+` are this copy.")],
     "`refunded` added in both files (and the `channel` line from Step 4.29). GitHub has none of this until someone commits and pushes.")

step("5.8", "RUN", "Build again", """
# RUN - builds and tests stg_orders and everything after it, with the fix.
!dbt build -s stg_orders+
""",
     "To check the fix and build the models that were skipped.",
     [("dbt build -s stg_orders+", "the same command as Step 5.4.")],
     "`23 success`, no errors, no skips.")

md("""
**Warn instead of fail, and save the bad rows.** The email test uses `warn_if: ">0"` and `error_if: ">10"`: a few bad emails warn, more than 10 stop the pipeline. With `store_failures: true`, the bad rows are saved to a table, so someone can fix them at the source.
""")

step("5.9", "CHECK", "Read the saved bad rows", """
# CHECK - reads the table where dbt saved the email test's failing rows.
!dbt show --inline "select customer_id, email, city from dev_test_failures.stg_customers_email_is_valid"
""",
     "The data team sends this list to the app team to fix.",
     [("dev_test_failures.stg_customers_email_is_valid", "schema `dev_test_failures` (set in `dbt_project.yml`), table named after the test.")],
     "4 customers (23, 87, 154 and 266), all with emails ending in `@example`.")

step("5.10", "VIEW", "Read the package tests", """
# VIEW - shows the installed package folder and the tests in _marts.yml.
!ls dbt_packages
!cat models/marts/_marts.yml
""",
     "Packages add tests dbt does not have built in. They are used in YAML like the built-in ones.",
     [("ls dbt_packages", "list the folder `dbt deps` filled in Step 1.4."),
      ("cat models/marts/_marts.yml", "print the marts YAML.")],
     "`dbt_utils.expression_is_true` (a rule written as SQL, such as `units >= item_lines`), `dbt_utils.unique_combination_of_columns` (month plus region appears once) and `dbt_utils.accepted_range` (average order value above 0). Also the contract on `dim_customers`, used in Step 6.5.", files=["models/marts/_marts.yml"])

step("5.11", "VIEW", "Read our own generic test", """
# VIEW - prints the custom generic test not_negative.
!cat tests/generic/not_negative.sql
""",
     "When a check is not built in or in a package, write it once and use it on any column.",
     [("cat tests/generic/not_negative.sql", "print the test.")],
     "`{% test not_negative(model, column_name) %}` and a `select` that returns rows below zero. dbt fills in `model` and `column_name` from the YAML.", files=["tests/generic/not_negative.sql"])

step("5.12", "VIEW", "Read the unit tests", """
# VIEW - prints the unit tests.
!cat models/marts/_unit_tests.yml
""",
     "Data tests check today's data. Unit tests check the SQL logic with a few rows we write by hand, so we can test cases that are not in the data yet.",
     [("cat models/marts/_unit_tests.yml", "print the file.")],
     "two unit tests. Each has `given` (made-up input rows) and `expect` (the rows the model must return). The first gives order 1 twice (SHIPPED, then DELIVERED) and expects only `delivered`.", files=["models/marts/_unit_tests.yml"])

step("5.13", "RUN", "Run the unit tests", """
# RUN - runs only the unit tests.
!dbt test -s "test_type:unit"
""",
     "To check our SQL logic.",
     [("-s \"test_type:unit\"", "select tests by type: only unit tests.")],
     "both unit tests `Passed`.")

step("5.14", "EDIT", "Break the logic on purpose", """
# EDIT - makes staging keep the OLDEST copy of each order instead of the newest (a bug).
!sed -i "s/order by updated_at desc, _loaded_at desc/order by updated_at asc, _loaded_at desc/" models/staging/stg_orders.sql
""",
     "A test is only useful if it catches mistakes.",
     [("s/updated_at desc/updated_at asc/", "`desc` (newest first) becomes `asc` (oldest first), so `row_number() = 1` is now the oldest copy.")],
     "nothing is printed.")

step("5.15", "RUN", "Run the unit tests on the broken model", """
# RUN - runs the unit tests again. One is expected to fail.
!dbt test -s "test_type:unit"
""",
     "To see the unit test catch the bug.",
     [("dbt test -s \"test_type:unit\"", "the same command as Step 5.13.")],
     "the first unit test fails and shows the difference for order 1: expected `delivered`, got `shipped`.")

step("5.16", "EDIT", "Fix the logic again", """
# EDIT - puts "desc" back, so staging keeps the newest copy.
!sed -i "s/order by updated_at asc, _loaded_at desc/order by updated_at desc, _loaded_at desc/" models/staging/stg_orders.sql
""",
     "To undo the bug before going on.",
     [("s/updated_at asc/updated_at desc/", "the reverse of Step 5.14.")],
     "nothing is printed.")

step("5.17", "RUN", "Check source freshness", """
# RUN - checks how old the newest row of each raw table is.
!dbt freshness
""",
     "If the loader stops, dbt would happily rebuild reports from old data. Freshness checks that new data is still arriving.",
     [("dbt freshness", "for each source, find the newest `_loaded_at` and compare its age with the rule in `_sources.yml`. (`dbt source freshness` also works.)")],
     "all four tables `PASS`: they were just loaded.")

step("5.18", "EDIT", "Pretend the payments loader stopped", """
# EDIT - moves every payment's _loaded_at 30 hours into the past (changes raw data, not files).
!python -c "import duckdb; c = duckdb.connect('shop.duckdb'); c.execute(\\"update raw.payments set _loaded_at = _loaded_at - interval 30 hour\\"); c.close()"
""",
     "To see what a stale source looks like.",
     [("python -c \"...\"", "run a short Python program written on one line."),
      ("duckdb.connect('shop.duckdb')", "open the database file."),
      ("update raw.payments set _loaded_at = _loaded_at - interval 30 hour", "make every payment look as if it arrived 30 hours earlier.")],
     "nothing is printed.")

step("5.19", "RUN", "Check freshness again", """
# RUN - checks freshness again.
!dbt freshness
""",
     "To see the stale source caught.",
     [("dbt freshness", "the same command as Step 5.17.")],
     "`payments` gives an **error**: its newest row is about 30 hours old, more than the 24-hour limit. The other three still pass.")

step("5.20", "EDIT", "Put the load times back", """
# EDIT - moves the payments' _loaded_at back by 30 hours.
!python -c "import duckdb; c = duckdb.connect('shop.duckdb'); c.execute(\\"update raw.payments set _loaded_at = _loaded_at + interval 30 hour\\"); c.close()"
""",
     "To undo the test, so the rest of the demo is unchanged.",
     [("+ interval 30 hour", "the reverse of Step 5.18.")],
     "nothing is printed.")

step("5.21", "VIEW", "Read the long descriptions", """
# VIEW - prints docs.md, where longer descriptions are written.
!cat models/docs.md
""",
     "Short descriptions live in the YAML files; longer text lives in `docs.md` and is reused.",
     [("cat models/docs.md", "print the file.")],
     "`{% docs order_status %} ... {% enddocs %}`, a block used in `_staging.yml` with `{{ doc('order_status') }}`.", files=["models/docs.md"])

step("5.22", "RUN", "Rebuild the documentation", """
# RUN - writes the documentation website again, with today's changes.
!dbt docs generate --output-dir docs_site --quiet
""",
     "We changed models since Step 3.14, so the site is out of date.",
     [("dbt docs generate --output-dir docs_site --quiet", "as in Step 3.14, printing less.")],
     "only a short summary. The web server from Step 3.15 is still running and serves the new files.", shot=False)

step("5.23", "RUN", "Show the documentation again", """
# RUN - shows the documentation website below this cell.
from google.colab import output
output.serve_kernel_port_as_iframe(8001, height=650)
""",
     "To see the updated site.",
     [("output.serve_kernel_port_as_iframe(8001, height=650)", "show the website on port 8001 inside the notebook.")],
     "`fct_orders` now has the `channel` column.")

md("**Jinja and macros.** `{% ... %}` runs logic (if, for, set), `{{ ... }}` prints a value. A macro is a reusable piece of SQL, like a function.")

step("5.24", "VIEW", "Read a model with a Jinja loop, and a macro", """
# VIEW - prints a model with a Jinja for-loop, and the macro paise_to_rupees.
!cat models/intermediate/int_order_payments_pivoted.sql
!cat macros/paise_to_rupees.sql
""",
     "Jinja lets dbt write repeated SQL for us.",
     [("cat <model> / cat <macro>", "print the two files.")],
     "`{% set payment_methods = [...] %}` makes a list, `{% for method in payment_methods %}` writes one `sum(case ...)` line per method. The macro turns paise into rupees; staging calls it as `{{ paise_to_rupees('amount_paise') }}`.",
     files=["models/intermediate/int_order_payments_pivoted.sql", "macros/paise_to_rupees.sql"])

step("5.25", "CHECK", "See the SQL the loop writes", """
# CHECK - compiles the model and prints the plain SQL.
!dbt compile -s int_order_payments_pivoted
""",
     "To see what the Jinja turns into.",
     [("dbt compile -s <model>", "fill in the Jinja and print the plain SQL for one model. Nothing runs in the warehouse.")],
     "the loop is gone: four `sum(case when payment_method = ...)` lines, one each for upi, card, cod and wallet.")

md("**Seeds and snapshots.** A seed is a small CSV kept in the project (city to region). A snapshot keeps history when a row changes: customer 5 moved from Chennai to Bengaluru in batch 2.")

step("5.26", "VIEW", "Read the seed file", """
# VIEW - prints the first 4 lines of the seed file.
!head -4 seeds/city_region.csv
""",
     "Seeds are for small, fixed lists that are not in any source system.",
     [("head -4 <file>", "print the first 4 lines.")],
     "the header `city,city_name,state,region` and three cities.", shot=True)

step("5.27", "RUN", "Take a snapshot", """
# RUN - takes a snapshot of the raw customers table.
!dbt snapshot
""",
     "To record what changed since the last snapshot (taken during `dbt build` in Step 3.13, before batch 2).",
     [("dbt snapshot", "compare each customer with the last snapshot. For a changed customer, close the old row (`dbt_valid_to`) and add a new one.")],
     "`Succeeded snapshot snapshots.snap_customers`.")

step("5.28", "CHECK", "See customer 5's history", """
%%bash
# CHECK - shows every snapshot row for customer 5.
dbt show --inline "select customer_id, city, dbt_valid_from, dbt_valid_to from {{ ref('snap_customers') }} where customer_id = 5"
""",
     "A normal table only has the current city. The snapshot answers \"where did this customer live when they placed that order?\".",
     [("dbt_valid_from, dbt_valid_to", "when each version of the row was true. An empty `dbt_valid_to` means the current version.")],
     "two rows: Chennai, with a `dbt_valid_to` (the old version, now closed), and Bengaluru, with an empty `dbt_valid_to`.")

# =====================================================================================================
part("Part 6. The production workflow (session section 4, second half)", """
So far everything was built in `dev`. Now we build production, protect a table with a contract, use selectors and variables, and check a pull request with slim CI.
""")

step("6.1", "VIEW", "Read the schema naming macro", """
# VIEW - prints the macro that decides schema names.
!cat macros/generate_schema_name.sql
""",
     "By default dbt names schemas `<target>_<folder schema>`, for example `dev_marts`. In prod we want clean names.",
     [("cat macros/generate_schema_name.sql", "print the macro.")],
     "if the target is `prod`, use the plain name (`marts`); otherwise, put the target name in front (`dev_marts`, `ci_marts`).", files=["macros/generate_schema_name.sql"])

step("6.2", "RUN", "Build production", """
# RUN - builds and tests the whole project into the prod schemas.
!dbt build --target prod
""",
     "To create the tables the business reads.",
     [("--target prod", "use the `prod` target from `profiles.yml` instead of the default `dev`.")],
     "the same 42 steps as Step 3.13, now in the prod schemas.")

step("6.3", "RUN", "Save production's manifest", """
# RUN - saves target/manifest.json (the record of what is in prod) into prod-artifacts/.
!mkdir -p prod-artifacts && cp target/manifest.json prod-artifacts/
""",
     "Slim CI (Step 6.16) needs to know exactly what is in production. dbt writes that to `target/manifest.json`, but every dbt command overwrites it, so we save it straight after the prod build.",
     [("mkdir -p prod-artifacts", "make the folder (no error if it exists)."),
      ("&&", "run the next command only if this one worked."),
      ("cp target/manifest.json prod-artifacts/", "copy the file into the folder.")],
     "nothing is printed.", shot=False)

step("6.4", "CHECK", "See the prod schemas", """
%%bash
# CHECK - counts the objects in the prod schemas.
dbt show --inline "select table_schema, count(*) as objects from information_schema.tables where table_schema in ('staging', 'marts', 'reference', 'snapshots') group by 1 order by 1"
""",
     "To confirm the clean names.",
     [("where table_schema in (...)", "only the four prod schemas.")],
     "`marts`, `reference`, `snapshots` and `staging`, with no `dev_` in front.")

md("**Contracts.** `dim_customers` has an enforced contract: its column names and types are a promise to the people who use it. If the model breaks the promise, dbt stops before replacing the table.")

step("6.5", "VIEW", "Read the contract", """
# VIEW - prints the part of _marts.yml for dim_customers.
!sed -n '/name: dim_customers/,/name: rpt_monthly/p' models/marts/_marts.yml
""",
     "To see what the contract promises.",
     [("sed -n '/A/,/B/p' <file>", "print from the line containing A to the line containing B. Here `sed` only prints.")],
     "`contract: enforced: true`, and every column with its `data_type`.", shot=True)

step("6.6", "EDIT", "Break the contract", """
# EDIT - renames the region column to sales_region in dim_customers.sql.
!sed -i "s/^    r.region,/    r.region          as sales_region,/" models/marts/dim_customers.sql
""",
     "Renaming a column is a common change that breaks dashboards.",
     [("s/^    r.region,/    r.region as sales_region,/", "give the column a new name.")],
     "nothing is printed.")

step("6.7", "RUN", "Try to build dim_customers", """
# RUN - tries to build dim_customers. Expected to FAIL.
!dbt run -s dim_customers
""",
     "To see the contract stop the change.",
     [("dbt run -s dim_customers", "build one model.")],
     "a contract error listing the mismatch: `region` is missing and `sales_region` is not in the contract. The old table was not replaced.")

step("6.8", "EDIT", "Undo the rename", """
# EDIT - renames sales_region back to region.
!sed -i "s/^    r.region          as sales_region,/    r.region,/" models/marts/dim_customers.sql
""",
     "To put the model back.",
     [("s/... as sales_region,/    r.region,/", "the reverse of Step 6.6.")],
     "nothing is printed.")

md("**Selectors and variables.** A scheduled job should not need a long command line, or a code change for a different date range.")

step("6.9", "VIEW", "Read the named selections", """
# VIEW - prints selectors.yml.
!cat selectors.yml
""",
     "Selectors give a name to a selection, so a job can say `--selector nightly`.",
     [("cat selectors.yml", "print the file.")],
     "`nightly` (models tagged daily, plus everything they need) and `finance` (models tagged finance).", files=["selectors.yml"])

step("6.10", "CHECK", "List what nightly picks", """
# CHECK - lists the models the nightly selector picks.
!dbt ls --selector nightly --resource-type model -q
""",
     "To see a selector in action without running anything.",
     [("--selector nightly", "use the named selection from `selectors.yml`.")],
     "the marts and every model they need.")

step("6.11", "RUN", "Build the report with a different start month", """
# RUN - builds the report with report_start_date set to May 2026.
!dbt run -s rpt_monthly_sales_by_region --vars '{report_start_date: "2026-05-01"}'
""",
     "Variables change a value for one run, with no edit to the SQL.",
     [("--vars '{name: value}'", "set a variable for this run only; it wins over the value in `dbt_project.yml`.")],
     "`Succeeded model dev_marts.rpt_monthly_sales_by_region (table)`.")

step("6.12", "CHECK", "Check the report's first month", """
%%bash
# CHECK - finds the first month and the number of rows in the report.
dbt show --inline "select min(order_month) as first_month, count(*) as rows_ from {{ ref('rpt_monthly_sales_by_region') }}"
""",
     "To confirm the variable worked.",
     [("min(order_month), count(*)", "the earliest month and the row count.")],
     "first month `2026-05-01` and 12 rows (May, June and July, times 4 regions).")

md("""
**Slim CI.** A pull request changes one model. CI should build only what changed and what depends on it, and read everything else from prod.

- `state:modified+` compares the code with prod's manifest (saved in Step 6.3) and picks the changed models and their children.
- `--defer` makes every `ref()` to a model that is not built in this run point at the prod table.
""")

step("6.13", "EDIT", "Make a pull request change", r"""
# EDIT - adds a new column, customers, to the report (this plays the part of a pull request).
!sed -i "s/^    round(sum(o.net_revenue) \/ count(\*), 2)         as avg_order_value/    round(sum(o.net_revenue) \/ count(*), 2)         as avg_order_value,\n    count(distinct o.customer_id)                   as customers/" models/marts/rpt_monthly_sales_by_region.sql
""",
     "We play a developer changing one model.",
     [("s/... as avg_order_value/... as avg_order_value,\\n    count(distinct o.customer_id) as customers/", "add a comma and a new line with the new column after the average order value line. `\\/` and `\\*` mean a real `/` and `*`.")],
     "nothing is printed.")

step("6.14", "CHECK", "See the change", """
# CHECK - shows the change, as a reviewer would see it.
!git diff models/marts/rpt_monthly_sales_by_region.sql
""",
     "To review the pull request.",
     [("git diff <file>", "compare the file with GitHub: `-` lines removed, `+` lines added.")],
     "the `avg_order_value` line gets a comma, and a new `customers` line is added.")

step("6.15", "CHECK", "List what changed compared with prod", """
# CHECK - lists the models whose code differs from prod, and their children.
!dbt ls -s state:modified+ --state prod-artifacts -q
""",
     "To see what CI will build.",
     [("--state prod-artifacts", "compare with the manifest saved in Step 6.3."),
      ("-s state:modified+", "the changed models (`state:modified`) and their children (`+`).")],
     "only the report and its tests.")

step("6.16", "RUN", "Run slim CI", """
# RUN - builds and tests only what changed, in the ci schemas, reading everything else from prod.
!dbt build -s state:modified+ --defer --state prod-artifacts --target ci
""",
     "This is the command a CI job runs on every pull request: fast, cheap, and tested against real prod data.",
     [("--defer", "for every `ref()` to a model not built in this run, use the prod table."),
      ("--target ci", "build into the `ci` schemas.")],
     "1 model and its 2 tests, `3 total | 3 success`, in `ci_marts`.")

step("6.17", "CHECK", "See which tables CI read", """
# CHECK - prints the from and join lines of the compiled report.
!grep -E "^from|^join" target/compiled/shop/models/marts/rpt_monthly_sales_by_region.sql
""",
     "To prove `--defer` worked.",
     [("grep -E \"^from|^join\" <file>", "print lines that start with `from` or `join`. `-E` allows `|` (or).")],
     "`fct_orders` and `dim_customers` are read from `marts` (prod), not from `ci_marts`.")

md("**New in dbt v2: SQL understanding.** dbt v2 parses your SQL itself, so it can find a wrong column name **before** sending anything to the warehouse.")

step("6.18", "EDIT", "Make a typo", """
# EDIT - changes net_revenue to net_revenu (a typo) in the report.
!sed -i "s/sum(o.net_revenue)                              as revenue/sum(o.net_revenu)                               as revenue/" models/marts/rpt_monthly_sales_by_region.sql
""",
     "To give dbt v2 a mistake to find.",
     [("s/net_revenue/net_revenu/", "remove the last letter of the column name.")],
     "nothing is printed.")

step("6.19", "CHECK", "Compile with static analysis", """
# CHECK - compiles the report with strict static analysis. Expected to show an error.
!dbt compile -s rpt_monthly_sales_by_region --static-analysis strict
""",
     "Older dbt only found a wrong column when the warehouse ran the query. dbt v2 finds it on your machine.",
     [("--static-analysis strict", "check every column name against the columns dbt knows each model has.")],
     "`No column o.net_revenu found. Available are o.net_revenue, ...`, with no query sent to the database.")

step("6.20", "EDIT", "Fix the typo", """
# EDIT - changes net_revenu back to net_revenue.
!sed -i "s/sum(o.net_revenu)                               as revenue/sum(o.net_revenue)                              as revenue/" models/marts/rpt_monthly_sales_by_region.sql
""",
     "To leave the project correct.",
     [("s/net_revenu/net_revenue/", "the reverse of Step 6.18.")],
     "nothing is printed.")

# =====================================================================================================
part("Part 7. Conclusion (session section 5)", """
| If your question sounds like... | Use |
|---|---|
| How do I turn raw warehouse data into analytics-ready tables? | dbt models |
| How do I say where my raw data comes from, and check it is fresh? | sources and `dbt freshness` |
| How do I connect one transformation to another? | `ref()` and the DAG |
| How do I process only new data, safely, when data arrives late or twice? | incremental MERGE on `_loaded_at`, de-duplication in staging |
| How do I check today's data? | data tests, with warn and error thresholds |
| How do I check my SQL logic? | unit tests |
| How do I reuse SQL logic or tests? | Jinja, macros, custom generic tests, packages |
| How do I keep small reference lists and history? | seeds and snapshots |
| How do I keep a table's promise to its users? | contracts |
| How do I keep dev, CI and prod apart? | targets and `generate_schema_name` |
| How do I check a pull request quickly? | slim CI: `state:modified+` and `--defer` |
| How do I run this every night? | an orchestrator (Airflow, Dagster, dbt platform jobs) running `dbt freshness`, then `dbt build --selector nightly` |

**raw data -> sources -> staging -> intermediate -> marts -> tests -> docs -> CI -> production**

To start again from the beginning, run Step 1.1 again.
""")


def steps():
    return [it[1] for it in ITEMS if it[0] == "step"]
