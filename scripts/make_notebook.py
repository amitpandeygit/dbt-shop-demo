"""Writes dbt_demo.ipynb (the Colab notebook used for the live demo) from scripts/steps.py.

Every code cell does one kind of thing (VIEW, EDIT, RUN or CHECK) and has an explanation cell above it.
The PDF guide is built from the same steps.py, so the notebook and the guide always match.
"""
import pathlib
import sys

import nbformat as nbf

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from steps import ITEMS, TYPES  # noqa: E402

nb = nbf.v4.new_notebook()
C = []


def md(s):
    C.append(nbf.v4.new_markdown_cell(s.strip()))


md("""
# dbt demo: from fundamentals to a production workflow (dbt v2)

Run the cells from top to bottom (Shift + Enter). The step numbers match the PDF guide.

**The business:** a small online shop in India. Raw data: 300 customers, 2,000 orders (January to June 2026), product lines and payments. Two weeks later a second batch arrives, with the problems real pipelines meet: late orders, duplicate rows, a new column and a new status.

**The tools:** dbt v2 (the current version of dbt) and DuckDB, a database that lives in one file (`shop.duckdb`). The same project runs on BigQuery or Snowflake by changing only `profiles.yml`.
""")
md("""
## How to read this notebook

Every code cell does **one** kind of thing. Its type is written above it and in its first line:

| Type | What the cell does | Safe to run again? |
|---|---|---|
| **VIEW** | """ + TYPES["VIEW"] + """ | Yes |
| **EDIT** | """ + TYPES["EDIT"] + """ The change is only on this Colab copy, never on GitHub. | Run in order |
| **RUN** | """ + TYPES["RUN"] + """ | Run in order |
| **CHECK** | """ + TYPES["CHECK"] + """ | Yes |

Above each code cell: **Why** we run it, the **syntax piece by piece**, and **What happens**.

| You see | It means |
|---|---|
| `!something` | run `something` as a terminal command, not as Python |
| `%%bash` on the first line | the whole cell is a terminal script; used when a command contains `{{ }}`, because a `!` line would break it |
| `-s name` | select: run the command only for these models or tests |
| `--limit 5` | show only the first 5 rows |
| `--quiet` or `-q` | print less |
""")

for item in ITEMS:
    kind = item[0]
    if kind == "part":
        md(f"## {item[1]}\n\n{item[2]}" if item[2] else f"## {item[1]}")
    elif kind == "md":
        md(item[1])
    else:
        s = item[1]
        assert "{{" not in s["code"] or s["code"].startswith("%%bash"), s["id"]
        first = s["code"].split("\n")[1] if s["code"].startswith("%%") else s["code"].split("\n")[0]
        assert first.startswith(f"# {s['type']} - "), (s["id"], first)
        syntax = "\n".join(f"- `{a}` : {b}" for a, b in s["syntax"])
        md(f"### Step {s['id']}. {s['title']}\n\n"
           f"**Cell type: {s['type']}** - {TYPES[s['type']]}\n\n"
           f"**Why:** {s['why']}\n\n"
           f"**Syntax, piece by piece:**\n\n{syntax}\n\n"
           f"**What happens:** {s['happens']}")
        C.append(nbf.v4.new_code_cell(s["code"]))

nb["cells"] = C
nb.metadata["colab"] = {"provenance": [], "name": "dbt_demo.ipynb"}
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3"}
nbf.write(nb, pathlib.Path(__file__).parent.parent / "dbt_demo.ipynb")
print(len(C), "cells,", sum(1 for c in C if c.cell_type == "code"), "code cells")
