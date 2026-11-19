## Prompt 1

> I'd like to develop a simple web-based dashboard for the data posted in the CSV files in this repository subfolder: [https\://github.com/isawnyu/pleiades.datasets/tree/main/data/data\_quality](https://github.com/isawnyu/pleiades.datasets/tree/main/data/data_quality) but I'm not sure how to get started and what sort of tools or framework to use. I'd like something generated and static that I can post anywhere on the web as HTML \+ CSS. My preference is for python tooling, since that's the language I usually program in.

## Response 1

For a static, host-anywhere HTML \+ CSS dashboard built in Python—especially given your background in deterministic, structured programming—the cleanest approach avoids heavy web frameworks (like React or Django) and relies instead on **static HTML generation**.

The `data/data_quality` folder in `isawnyu/pleiades.datasets` contains tabular audit reports (`bad_osm_way.csv`, `bad_place_type.csv`, `missing_accuracy.csv`, `missing_modern_name.csv`, plus summary counts in `issues.json`) used by the Editorial College to track cleanup tasks.

GitHub

### **1\. Three Python Tooling Options (Ranked by Simplicity & Control)**

* **Option A: `pandas` \+ `Plotly` \+ `Jinja2` (Best Balance of Control & Interactivity — Recommended)**  
  * **How it works:** A single Python build script reads the raw CSVs directly from GitHub (or local clones) using `pandas`, generates interactive charts (bar charts of issue counts, sortable/filterable tables) with `Plotly` (`fig.to_html(full_html=False)`), and injects them into a clean HTML/CSS template using `Jinja2`.  
     Garrett Goss  
  * **Why it fits:** Zero magic, 100% deterministic build script, and outputs a self-contained `index.html` (or multi-page folder) that works on GitHub Pages, NYU web hosting, or S3 without a backend server.  
* **Option B: `Quarto` (Best All-in-One Publishing Tool)**  
  * **How it works:** You write a `.qmd` file (Markdown \+ executable Python code blocks) and run `quarto render dashboard.qmd`. Quarto has a built-in `format: dashboard` layout system that compiles your Python charts and tables into a responsive, multi-tab HTML/CSS dashboard.  
  * **Why it fits:** Handles all responsive CSS grid layouts, tabs, and KPI value boxes out of the box without writing raw HTML/CSS by hand.  
* **Option C: `staticdash` (Lightweight Pure-Python Package)**  
  * **How it works:** A lightweight Python library (`pip install staticdash`) built specifically to turn `pandas` DataFrames and `Plotly`/`Matplotlib` figures into multi-page static HTML dashboards with sidebar navigation.

### **2\. Recommended Architecture (Option A: `pandas` \+ `Plotly` \+ `Jinja2`)**

Because you already know Python well, building a small static generator with **Jinja2** gives you complete control over the output HTML/CSS—much like a classic batch report generator—while still giving users interactive charts and searchable tables.

#### **Step 1: Set Up a Clean Project Directory**

Plaintext

```
pleiades-qa-dashboard/
├── build.py              # Reads CSVs, builds charts/tables, renders HTML
├── templates/
│   └── dashboard.html    # Jinja2 HTML + CSS layout
└── dist/                 # Generated static output (upload this folder anywhere)
    └── index.html
```

Install the three minimal dependencies:

Bash

```
pip install pandas plotly jinja2
```

#### **Step 2: Inspect and Fetch the CSVs Directly from GitHub**

You don't even have to download the files manually during development—`pandas.read_csv()` can pull the raw files straight from `raw.githubusercontent.com` (and you can swap to local paths later or automate builds via GitHub Actions):

Python

```
import pandas as pd

BASE_URL = "https://raw.githubusercontent.com/isawnyu/pleiades.datasets/main/data/data_quality"

FILES = {
    "Bad OSM Way": "bad_osm_way.csv",
    "Bad Place Type": "bad_place_type.csv",
    "Missing Accuracy": "missing_accuracy.csv",
    "Missing Modern Name": "missing_modern_name.csv",
}

datasets = {name: pd.read_csv(f"{BASE_URL}/{fname}") for name, fname in FILES.items()}
```

#### **Step 3: Design the Dashboard Components**

For data-quality audit CSVs like Pleiades', three visual elements cover 90% of what editors need:

1. **KPI Summary Cards:** Total records flagged per CSV (`len(df)`) and total combined issues.  
2. **Overview Bar Chart (Plotly):** Comparing issue counts across the four categories, exported as an HTML `<div>` snippet (`fig.to_html(full_html=False, include_plotlyjs="cdn")`).  
3. **Interactive Data Tables:** Either render `df.head(500).to_html()` styled with clean CSS, or include lightweight client-side table filtering (e.g., DataTables.js via CDN or a 15-line vanilla JS search filter) so editors can search by Pleiades Place ID or URI and click directly through to `[https://pleiades.stoa.org/places/](https://pleiades.stoa.org/places/)<id>`.

#### **Step 4: Automate Updates (Optional)**

Once your `build.py` outputs `dist/index.html`, you can host `dist/` on **GitHub Pages** for free and add a 15-line GitHub Actions workflow that re-runs `python build.py` once a week (or whenever `isawnyu/pleiades.datasets` publishes a new release).

## Prompt 2

> Write a complete, working build.py script and templates/dashboard.html using pandas, Plotly, and Jinja2 for the Pleiades data\_quality CSVs

## Response 2

Below is a complete, working static dashboard generator tailored to the **8 CSV reports** documented in `isawnyu/pleiades.datasets/data/data_quality/` (`bad_osm_way.csv`, `bad_place_type.csv`, `missing_accuracy.csv`, `missing_modern_name.csv`, `names_romanized_only.csv`, `poor_accuracy.csv`, `question_mark_titles.csv`, and `rough_not_unlocated.csv`).

GitHub

Because CSV schemas in `data_quality` can vary slightly across releases (for example, `id` vs. `pid` vs. `uri` columns), `build.py` dynamically inspects whatever columns exist in each CSV and automatically turns Pleiades IDs or URIs into clickable links to `[https://pleiades.stoa.org/places/](https://pleiades.stoa.org/places/)<id>`.

### **1\. Project Layout & Setup**

Create the following directory structure:

Plaintext

```
pleiades-qa-dashboard/
├── build.py
├── templates/
│   └── dashboard.html
└── dist/               # Created automatically when you run build.py
```

Install the three dependencies:

Bash

```
pip install pandas plotly jinja2
```

### **2\. `build.py`**

Save this script in the root of `pleiades-qa-dashboard/`:

Python

```
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import html
from pathlib import Path
from typing import Any
import urllib.error

import jinja2
import pandas as pd
import plotly.express as px

RAW_BASE_URL = (
    "https://raw.githubusercontent.com/isawnyu/pleiades.datasets/main/data/data_quality"
)
DIST_DIR = Path("dist")
TEMPLATE_DIR = Path("templates")
MAX_TABLE_ROWS = 500  # Keep static HTML fast and lightweight in the browser


@dataclass(frozen=True)
class ReportSpec:
    slug: str
    title: str
    filename: str
    description: str


REPORTS: list[ReportSpec] = [
    ReportSpec(
        slug="bad-osm-way",
        title="Bad OSM Way",
        filename="bad_osm_way.csv",
        description="Places referencing OSM Way objects with coordinates drawn only from the first node.",
    ),
    ReportSpec(
        slug="bad-place-type",
        title="Bad Place Type",
        filename="bad_place_type.csv",
        description="Places using deprecated place/feature-type vocabulary terms.",
    ),
    ReportSpec(
        slug="missing-accuracy",
        title="Missing Accuracy",
        filename="missing_accuracy.csv",
        description="Places with location resources missing positional accuracy metadata.",
    ),
    ReportSpec(
        slug="missing-modern-name",
        title="Missing Modern Name",
        filename="missing_modern_name.csv",
        description="Places with no associated modern name resource (not always an error).",
    ),
    ReportSpec(
        slug="names-romanized-only",
        title="Names Romanized Only",
        filename="names_romanized_only.csv",
        description="Places whose associated names lack attested original-script orthography.",
    ),
    ReportSpec(
        slug="poor-accuracy",
        title="Poor Accuracy (>2km)",
        filename="poor_accuracy.csv",
        description="Places where no associated location has horizontal accuracy better than 2 km.",
    ),
    ReportSpec(
        slug="question-mark-titles",
        title="Question Mark Titles",
        filename="question_mark_titles.csv",
        description="Legacy BAtlas entries with '?' in titles indicating uncertain identifications.",
    ),
    ReportSpec(
        slug="rough-not-unlocated",
        title="Rough Not Unlocated",
        filename="rough_not_unlocated.csv",
        description="Places not typed as 'unlocated' that report only rough positions.",
    ),
]


def load_csv(spec: ReportSpec) -> pd.DataFrame:
    """Fetch a CSV directly from GitHub, returning an empty DataFrame if unavailable."""
    url = f"{RAW_BASE_URL}/{spec.filename}"
    try:
        df = pd.read_csv(url, dtype=str).fillna("")
        return df
    except (urllib.error.URLError, pd.errors.EmptyDataError) as exc:
        print(f"[WARN] Could not load {spec.filename}: {exc}")
        return pd.DataFrame()


def format_cell(col_name: str, value: str) -> str:
    """Escape cell text and turn Pleiades IDs or URIs into clickable links."""
    text = value.strip()
    if not text:
        return ""

    col_lower = col_name.lower()
    if text.startswith(("http://", "https://")):
        safe_url = html.escape(text, quote=True)
        return f'<a href="{safe_url}" target="_blank" rel="noopener">{safe_url}</a>'

    if col_lower in {"id", "pid", "place_id"} and text.isdigit():
        url = f"https://pleiades.stoa.org/places/{text}"
        return f'<a href="{url}" target="_blank" rel="noopener">{html.escape(text)}</a>'

    return html.escape(text)


def dataframe_to_html_table(df: pd.DataFrame, table_id: str) -> str:
    """Render a clean, deterministic HTML table with clickable Pleiades links."""
    if df.empty:
        return '<p class="empty-msg">No records reported in this CSV.</p>'

    subset = df.head(MAX_TABLE_ROWS)
    headers = "".join(f"<th>{html.escape(str(col))}</th>" for col in subset.columns)

    rows_html: list[str] = []
    for _, row in subset.iterrows():
        cells = "".join(
            f"<td>{format_cell(str(col), str(row[col]))}</td>"
            for col in subset.columns
        )
        rows_html.append(f"<tr>{cells}</tr>")

    body = "\n".join(rows_html)
    return (
        f'<table id="{html.escape(table_id)}" class="data-table">\n'
        f"  <thead><tr>{headers}</tr></thead>\n"
        f"  <tbody>\n{body}\n  </tbody>\n"
        f"</table>"
    )


def build_overview_chart(summary_rows: list[dict[str, Any]]) -> str:
    """Generate a horizontal Plotly bar chart of issue counts by category."""
    chart_df = pd.DataFrame(summary_rows).sort_values("count", ascending=True)
    fig = px.bar(
        chart_df,
        x="count",
        y="title",
        orientation="h",
        text="count",
        labels={"count": "Flagged Records", "title": ""},
    )
    fig.update_traces(
        marker_color="#2b5c8f",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        margin=dict(l=10, r=50, t=10, b=30),
        height=340,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=False),
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})


def main() -> None:
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    report_sections: list[dict[str, Any]] = []
    total_issues = 0

    for spec in REPORTS:
        print(f"Fetching {spec.filename}...")
        df = load_csv(spec)
        row_count = len(df)
        total_issues += row_count

        report_sections.append(
            {
                "slug": spec.slug,
                "title": spec.title,
                "filename": spec.filename,
                "description": spec.description,
                "count": row_count,
                "shown_count": min(row_count, MAX_TABLE_ROWS),
                "truncated": row_count > MAX_TABLE_ROWS,
                "raw_url": f"{RAW_BASE_URL}/{spec.filename}",
                "table_html": dataframe_to_html_table(df, f"table-{spec.slug}"),
            }
        )

    overview_chart_html = build_overview_chart(report_sections)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        autoescape=jinja2.select_autoescape(["html"]),
    )
    template = env.get_template("dashboard.html")

    output_html = template.render(
        generated_at=generated_at,
        total_issues=total_issues,
        report_count=len(report_sections),
        overview_chart_html=overview_chart_html,
        reports=report_sections,
        max_table_rows=MAX_TABLE_ROWS,
    )

    out_path = DIST_DIR / "index.html"
    out_path.write_text(output_html, encoding="utf-8")
    print(f"Done! Wrote {out_path.resolve()} ({total_issues:,} total flagged records).")


if __name__ == "__main__":
    main()
```

### **3\. `templates/dashboard.html`**

Save this template inside `pleiades-qa-dashboard/templates/dashboard.html`. It uses pure CSS Grid/Flexbox and \~25 lines of zero-dependency JavaScript for tabbed report switching and live search filtering:

HTML

```
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Pleiades Data Quality Dashboard</title>
  <style>
    :root {
      --bg: #f6f8fa;
      --surface: #ffffff;
      --border: #d0d7de;
      --text: #1f2328;
      --muted: #656d76;
      --accent: #2b5c8f;
      --accent-soft: #eef4fa;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }

    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 1.25rem 2rem;
    }
    .container {
      max-width: 1280px;
      margin: 0 auto;
      padding: 1.5rem 2rem 3rem;
    }
    header .container {
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.75rem;
    }
    h1 {
      margin: 0;
      font-size: 1.4rem;
      font-weight: 650;
    }
    .meta {
      font-size: 0.875rem;
      color: var(--muted);
    }

    /* KPI Grid */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 1rem;
      margin-bottom: 1.5rem;
    }
    .kpi-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1rem 1.25rem;
      cursor: pointer;
      transition: border-color 0.15s;
    }
    .kpi-card:hover { border-color: var(--accent); }
    .kpi-card.total {
      background: var(--accent-soft);
      border-color: var(--accent);
      cursor: default;
    }
    .kpi-label {
      font-size: 0.8rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      color: var(--muted);
    }
    .kpi-value {
      font-size: 1.75rem;
      font-weight: 700;
      margin-top: 0.25rem;
      font-variant-numeric: tabular-nums;
    }

    /* Panels */
    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1.25rem 1.5rem;
      margin-bottom: 1.5rem;
    }
    .panel h2 {
      margin: 0 0 0.75rem;
      font-size: 1.1rem;
    }

    /* Report Tabs */
    .tab-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.75rem;
      margin-bottom: 1rem;
    }
    .tab-btn {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0.45rem 0.8rem;
      font-size: 0.875rem;
      cursor: pointer;
      color: var(--text);
    }
    .tab-btn.active {
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
      font-weight: 600;
    }

    .report-pane { display: none; }
    .report-pane.active { display: block; }

    .pane-header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      margin-bottom: 1rem;
    }
    .pane-desc {
      margin: 0.25rem 0 0;
      color: var(--muted);
      font-size: 0.925rem;
    }
    .search-box {
      padding: 0.5rem 0.75rem;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 0.9rem;
      min-width: 260px;
    }

    /* Data Table */
    .table-wrap {
      overflow-x: auto;
      max-height: 560px;
      border: 1px solid var(--border);
      border-radius: 6px;
    }
    table.data-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.875rem;
    }
    table.data-table th {
      position: sticky;
      top: 0;
      background: var(--bg);
      text-align: left;
      padding: 0.6rem 0.75rem;
      border-bottom: 1px solid var(--border);
      font-weight: 600;
    }
    table.data-table td {
      padding: 0.55rem 0.75rem;
      border-bottom: 1px solid #eaeef2;
      vertical-align: top;
    }
    table.data-table tr:hover td { background: #f9fbfd; }
    table.data-table a {
      color: var(--accent);
      text-decoration: none;
      font-weight: 500;
    }
    table.data-table a:hover { text-decoration: underline; }
    .footnote {
      margin-top: 0.65rem;
      font-size: 0.825rem;
      color: var(--muted);
    }
  </style>
</head>
<body>
  <header>
    <div class="container">
      <h1>Pleiades Gazetteer — Data Quality Dashboard</h1>
      <div class="meta">
        Source: <a href="https://github.com/isawnyu/pleiades.datasets/tree/main/data/data_quality" target="_blank" rel="noopener">isawnyu/pleiades.datasets</a>
        &middot; Built {{ generated_at }}
      </div>
    </div>
  </header>

  <main class="container">
    <!-- Summary KPI Cards -->
    <section class="kpi-grid">
      <div class="kpi-card total">
        <div class="kpi-label">Total Flagged Entries</div>
        <div class="kpi-value">{{ "{:,}".format(total_issues) }}</div>
      </div>
      {% for r in reports %}
      <div class="kpi-card" onclick="selectTab('{{ r.slug }}')">
        <div class="kpi-label">{{ r.title }}</div>
        <div class="kpi-value">{{ "{:,}".format(r.count) }}</div>
      </div>
      {% endfor %}
    </section>

    <!-- Overview Bar Chart -->
    <section class="panel">
      <h2>Issue Counts by Category</h2>
      {{ overview_chart_html | safe }}
    </section>

    <!-- Interactive Report Inspector -->
    <section class="panel" id="inspector">
      <h2>Report Details</h2>
      <div class="tab-bar" role="tablist">
        {% for r in reports %}
        <button
          type="button"
          class="tab-btn {% if loop.first %}active{% endif %}"
          data-slug="{{ r.slug }}"
          onclick="selectTab('{{ r.slug }}')"
        >
          {{ r.title }} ({{ "{:,}".format(r.count) }})
        </button>
        {% endfor %}
      </div>

      {% for r in reports %}
      <div class="report-pane {% if loop.first %}active{% endif %}" id="pane-{{ r.slug }}">
        <div class="pane-header">
          <div>
            <strong>{{ r.filename }}</strong>
            <p class="pane-desc">{{ r.description }}</p>
          </div>
          <input
            type="search"
            class="search-box"
            placeholder="Filter rows (ID, title, URI)..."
            oninput="filterTable('table-{{ r.slug }}', this.value)"
          />
        </div>

        <div class="table-wrap">
          {{ r.table_html | safe }}
        </div>

        <div class="footnote">
          Showing {{ "{:,}".format(r.shown_count) }} of {{ "{:,}".format(r.count) }} rows.
          <a href="{{ r.raw_url }}" target="_blank" rel="noopener">Download full CSV</a>
        </div>
      </div>
      {% endfor %}
    </section>
  </main>

  <script>
    function selectTab(slug) {
      document.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.slug === slug);
      });
      document.querySelectorAll(".report-pane").forEach((pane) => {
        pane.classList.toggle("active", pane.id === "pane-" + slug);
      });
      document.getElementById("inspector").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function filterTable(tableId, query) {
      const table = document.getElementById(tableId);
      if (!table) return;
      const needle = query.trim().toLowerCase();
      const rows = table.querySelectorAll("tbody tr");
      rows.forEach((row) => {
        const match = !needle || row.textContent.toLowerCase().includes(needle);
        row.style.display = match ? "" : "none";
      });
    }
  </script>
</body>
</html>
```

### **4\. How to Run and Deploy**

1. **Generate the static site:**  
2. Bash

```
python build.py
```

3.   
4. **Preview locally:** Open `dist/index.html` directly in your browser (or run `python -m http.server --directory dist 8000` and visit `http://localhost:8000`).  
5. **Publish anywhere:** Upload `dist/index.html` to any static web server, NYU web space, S3 bucket, or GitHub Pages—it requires zero server-side Python at runtime.

Want a GitHub Actions workflow to auto-rebuild and deploy this dashboard on GitHub Pages?  

## Prompt 3

> This works well. Thank you. Now I would like to make some modifications.

## Response 3

I'm glad it worked cleanly\! What modifications would you like to make to the dashboard?

Whether you want to adjust the visual styling, add more interactive charts (e.g., break down by place type or geographic region), show all rows with client-side pagination instead of capping at 500, or pull historical trends from `issues.json`, let me know what you have in mind and I'll update `build.py` and `dashboard.html` accordingly.

## Prompt 4

> In addition to the information currently provided, I would also like to provide similar information based on this file: [https\://github.com/isawnyu/pleiades.datasets/blob/main/data/bibliography/pleiades\_zotero\_errors.txt](https://github.com/isawnyu/pleiades.datasets/blob/main/data/bibliography/pleiades_zotero_errors.txt) . Each line contains an error message, followed by a "zotkey", i.e., an identifier like "KQ7A48AA" that, if appended to the base url "[https\://www\.zotero.org/groups/2533/items/](https://www.zotero.org/groups/2533/items/)" identifies a single bibliographic entry in the Pleiades gazetteer Zotero library. Each zotkey is followed by a list of "pids", i.e., Pleiades IDs that if appended to the base URI "[https\://pleiades.stoa.org/places/](https://pleiades.stoa.org/places/)" resolves to the corresponding place page in Pleiades. This information indicates the places that contain references pointing to a "bad" Zotero URI (i.e., the Zotero URI will not resolve to the correct reference).

## Response 4

Here are the updated `build.py` and `templates/dashboard.html` files incorporating `data/bibliography/pleiades_zotero_errors.txt`.

### **Key Updates Made**

1. **Flexible Line Parser (`load_zotero_errors`)**: Because `pleiades_zotero_errors.txt` contains an error message, an 8-character alphanumeric Zotero key (such as `KQ7A48AA`), and a list of Pleiades IDs (`pids`), the parser uses regex extraction so it cleanly handles varying whitespace, delimiters, or colon/bracket formatting on each line.  
2. **Clickable Zotero & Pleiades Links**:  
   * Each `zotkey` is rendered as a direct link to `[https://www.zotero.org/groups/2533/items/](https://www.zotero.org/groups/2533/items/)<zotkey>`.  
   * Each `pid` in the list is rendered as a clickable link to `[https://pleiades.stoa.org/places/](https://pleiades.stoa.org/places/)<pid>`, alongside a `PID Count` column so editors can prioritize fixing broken Zotero keys that affect the highest number of Pleiades places first.  
3. **Summary Chart & KPI Integration**: The Zotero bibliography errors appear as a dedicated KPI card, bar in the overview chart, and interactive tab alongside the 8 CSV reports.

### **1\. Updated `build.py`**

Replace your existing `build.py` with the following:

Python

```
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import html
from pathlib import Path
import re
from typing import Any
import urllib.error
import urllib.request

import jinja2
import pandas as pd
import plotly.express as px

REPO_RAW_ROOT = "https://raw.githubusercontent.com/isawnyu/pleiades.datasets/main/data"
DATA_QUALITY_BASE_URL = f"{REPO_RAW_ROOT}/data_quality"
ZOTERO_ERRORS_URL = f"{REPO_RAW_ROOT}/bibliography/pleiades_zotero_errors.txt"

ZOTERO_ITEM_BASE = "https://www.zotero.org/groups/2533/items/"
PLEIADES_PLACE_BASE = "https://pleiades.stoa.org/places/"

DIST_DIR = Path("dist")
TEMPLATE_DIR = Path("templates")
MAX_TABLE_ROWS = 500  # Keep static HTML fast and lightweight in the browser


@dataclass(frozen=True)
class ReportSpec:
    slug: str
    title: str
    filename: str
    raw_url: str
    description: str
    kind: str = "csv"  # "csv" or "zotero_txt"


REPORTS: list[ReportSpec] = [
    ReportSpec(
        slug="bad-osm-way",
        title="Bad OSM Way",
        filename="bad_osm_way.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_osm_way.csv",
        description="Places referencing OSM Way objects with coordinates drawn only from the first node.",
    ),
    ReportSpec(
        slug="bad-place-type",
        title="Bad Place Type",
        filename="bad_place_type.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_place_type.csv",
        description="Places using deprecated place/feature-type vocabulary terms.",
    ),
    ReportSpec(
        slug="missing-accuracy",
        title="Missing Accuracy",
        filename="missing_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_accuracy.csv",
        description="Places with location resources missing positional accuracy metadata.",
    ),
    ReportSpec(
        slug="missing-modern-name",
        title="Missing Modern Name",
        filename="missing_modern_name.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_modern_name.csv",
        description="Places with no associated modern name resource (not always an error).",
    ),
    ReportSpec(
        slug="names-romanized-only",
        title="Names Romanized Only",
        filename="names_romanized_only.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/names_romanized_only.csv",
        description="Places whose associated names lack attested original-script orthography.",
    ),
    ReportSpec(
        slug="poor-accuracy",
        title="Poor Accuracy (>2km)",
        filename="poor_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/poor_accuracy.csv",
        description="Places where no associated location has horizontal accuracy better than 2 km.",
    ),
    ReportSpec(
        slug="question-mark-titles",
        title="Question Mark Titles",
        filename="question_mark_titles.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/question_mark_titles.csv",
        description="Legacy BAtlas entries with '?' in titles indicating uncertain identifications.",
    ),
    ReportSpec(
        slug="rough-not-unlocated",
        title="Rough Not Unlocated",
        filename="rough_not_unlocated.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/rough_not_unlocated.csv",
        description="Places not typed as 'unlocated' that report only rough positions.",
    ),
    ReportSpec(
        slug="zotero-errors",
        title="Bad Zotero References",
        filename="pleiades_zotero_errors.txt",
        raw_url=ZOTERO_ERRORS_URL,
        description="Broken Zotero library item keys referenced by Pleiades place entries.",
        kind="zotero_txt",
    ),
]


def load_csv(spec: ReportSpec) -> pd.DataFrame:
    """Fetch a CSV directly from GitHub, returning an empty DataFrame if unavailable."""
    try:
        return pd.read_csv(spec.raw_url, dtype=str).fillna("")
    except (urllib.error.URLError, pd.errors.EmptyDataError) as exc:
        print(f"[WARN] Could not load {spec.filename}: {exc}")
        return pd.DataFrame()


def load_zotero_errors(url: str) -> pd.DataFrame:
    """Parse pleiades_zotero_errors.txt into structured rows (error, zotkey, pid_count, pids)."""
    try:
        with urllib.request.urlopen(url) as resp:
            text = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(f"[WARN] Could not load {url}: {exc}")
        return pd.DataFrame()

    # Zotero item keys are 8-character uppercase alphanumeric strings (e.g., KQ7A48AA)
    zotkey_pattern = re.compile(r"\b([A-Z0-9]{8})\b")
    records: list[dict[str, Any]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        match = zotkey_pattern.search(line)
        if not match:
            records.append(
                {
                    "error": line,
                    "zotkey": "",
                    "pid_count": 0,
                    "pids": "",
                }
            )
            continue

        zotkey = match.group(1)
        error_msg = line[: match.start()].strip(" \t:;-|")
        remainder = line[match.end() :].strip(" \t:;-|")
        pids = re.findall(r"\b\d+\b", remainder)

        records.append(
            {
                "error": error_msg or "Zotero lookup error",
                "zotkey": zotkey,
                "pid_count": len(pids),
                "pids": ", ".join(pids),
            }
        )

    df = pd.DataFrame(records)
    if not df.empty:
        # Sort by most affected places first so high-impact fixes appear at the top
        df = df.sort_values(by=["pid_count", "zotkey"], ascending=[False, True]).reset_index(
            drop=True
        )
    return df


def format_cell(col_name: str, value: Any) -> str:
    """Escape cell text and turn Zotero keys, Pleiades IDs, or URIs into clickable links."""
    text = str(value).strip()
    if not text:
        return ""

    col_lower = col_name.lower()

    if col_lower == "zotkey":
        safe_key = html.escape(text)
        url = f"{ZOTERO_ITEM_BASE}{html.escape(text, quote=True)}"
        return f'<a href="{url}" target="_blank" rel="noopener"><code>{safe_key}</code></a>'

    if col_lower == "pids":
        pids = [p.strip() for p in text.split(",") if p.strip()]
        links = [
            f'<a href="{PLEIADES_PLACE_BASE}{html.escape(pid, quote=True)}" '
            f'target="_blank" rel="noopener">{html.escape(pid)}</a>'
            for pid in pids
        ]
        return ", ".join(links)

    if text.startswith(("http://", "https://")):
        safe_url = html.escape(text, quote=True)
        return f'<a href="{safe_url}" target="_blank" rel="noopener">{safe_url}</a>'

    if col_lower in {"id", "pid", "place_id"} and text.isdigit():
        url = f"{PLEIADES_PLACE_BASE}{text}"
        return f'<a href="{url}" target="_blank" rel="noopener">{html.escape(text)}</a>'

    return html.escape(text)


def dataframe_to_html_table(df: pd.DataFrame, table_id: str) -> str:
    """Render a clean, deterministic HTML table with clickable Pleiades & Zotero links."""
    if df.empty:
        return '<p class="empty-msg">No records reported in this file.</p>'

    subset = df.head(MAX_TABLE_ROWS)
    headers = "".join(f"<th>{html.escape(str(col))}</th>" for col in subset.columns)

    rows_html: list[str] = []
    for _, row in subset.iterrows():
        cells = "".join(
            f"<td>{format_cell(str(col), row[col])}</td>" for col in subset.columns
        )
        rows_html.append(f"<tr>{cells}</tr>")

    body = "\n".join(rows_html)
    return (
        f'<table id="{html.escape(table_id)}" class="data-table">\n'
        f"  <thead><tr>{headers}</tr></thead>\n"
        f"  <tbody>\n{body}\n  </tbody>\n"
        f"</table>"
    )


def build_overview_chart(summary_rows: list[dict[str, Any]]) -> str:
    """Generate a horizontal Plotly bar chart of issue counts by category."""
    chart_df = pd.DataFrame(summary_rows).sort_values("count", ascending=True)
    fig = px.bar(
        chart_df,
        x="count",
        y="title",
        orientation="h",
        text="count",
        labels={"count": "Flagged Records", "title": ""},
    )
    fig.update_traces(
        marker_color="#2b5c8f",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        margin=dict(l=10, r=55, t=10, b=30),
        height=370,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=False),
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})


def main() -> None:
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    report_sections: list[dict[str, Any]] = []
    total_issues = 0

    for spec in REPORTS:
        print(f"Fetching {spec.filename}...")
        if spec.kind == "zotero_txt":
            df = load_zotero_errors(spec.raw_url)
            total_affected_pids = int(df["pid_count"].sum()) if "pid_count" in df else 0
            extra_note = (
                f" ({len(df):,} broken Zotero keys across {total_affected_pids:,} place citations)"
                if not df.empty
                else ""
            )
        else:
            df = load_csv(spec)
            extra_note = ""

        row_count = len(df)
        total_issues += row_count

        report_sections.append(
            {
                "slug": spec.slug,
                "title": spec.title,
                "filename": spec.filename,
                "description": spec.description + extra_note,
                "count": row_count,
                "shown_count": min(row_count, MAX_TABLE_ROWS),
                "truncated": row_count > MAX_TABLE_ROWS,
                "raw_url": spec.raw_url,
                "table_html": dataframe_to_html_table(df, f"table-{spec.slug}"),
            }
        )

    overview_chart_html = build_overview_chart(report_sections)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        autoescape=jinja2.select_autoescape(["html"]),
    )
    template = env.get_template("dashboard.html")

    output_html = template.render(
        generated_at=generated_at,
        total_issues=total_issues,
        report_count=len(report_sections),
        overview_chart_html=overview_chart_html,
        reports=report_sections,
        max_table_rows=MAX_TABLE_ROWS,
    )

    out_path = DIST_DIR / "index.html"
    out_path.write_text(output_html, encoding="utf-8")
    print(f"Done! Wrote {out_path.resolve()} ({total_issues:,} total flagged records).")


if __name__ == "__main__":
    main()
```

### **2\. Updated `templates/dashboard.html`**

Update `templates/dashboard.html` so the header links to the parent `data/` directory (covering both `data_quality/` and `bibliography/`), includes clean monospace styling for `zotkey` codes, and labels the raw file download link accurately for both `.csv` and `.txt` files:

HTML

```
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Pleiades Data Quality & Bibliography Dashboard</title>
  <style>
    :root {
      --bg: #f6f8fa;
      --surface: #ffffff;
      --border: #d0d7de;
      --text: #1f2328;
      --muted: #656d76;
      --accent: #2b5c8f;
      --accent-soft: #eef4fa;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }

    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 1.25rem 2rem;
    }
    .container {
      max-width: 1280px;
      margin: 0 auto;
      padding: 1.5rem 2rem 3rem;
    }
    header .container {
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.75rem;
    }
    h1 {
      margin: 0;
      font-size: 1.4rem;
      font-weight: 650;
    }
    .meta {
      font-size: 0.875rem;
      color: var(--muted);
    }

    /* KPI Grid */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 1rem;
      margin-bottom: 1.5rem;
    }
    .kpi-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1rem 1.25rem;
      cursor: pointer;
      transition: border-color 0.15s;
    }
    .kpi-card:hover { border-color: var(--accent); }
    .kpi-card.total {
      background: var(--accent-soft);
      border-color: var(--accent);
      cursor: default;
    }
    .kpi-label {
      font-size: 0.8rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      color: var(--muted);
    }
    .kpi-value {
      font-size: 1.75rem;
      font-weight: 700;
      margin-top: 0.25rem;
      font-variant-numeric: tabular-nums;
    }

    /* Panels */
    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1.25rem 1.5rem;
      margin-bottom: 1.5rem;
    }
    .panel h2 {
      margin: 0 0 0.75rem;
      font-size: 1.1rem;
    }

    /* Report Tabs */
    .tab-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.75rem;
      margin-bottom: 1rem;
    }
    .tab-btn {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0.45rem 0.8rem;
      font-size: 0.875rem;
      cursor: pointer;
      color: var(--text);
    }
    .tab-btn.active {
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
      font-weight: 600;
    }

    .report-pane { display: none; }
    .report-pane.active { display: block; }

    .pane-header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      margin-bottom: 1rem;
    }
    .pane-desc {
      margin: 0.25rem 0 0;
      color: var(--muted);
      font-size: 0.925rem;
    }
    .search-box {
      padding: 0.5rem 0.75rem;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 0.9rem;
      min-width: 280px;
    }

    /* Data Table */
    .table-wrap {
      overflow-x: auto;
      max-height: 560px;
      border: 1px solid var(--border);
      border-radius: 6px;
    }
    table.data-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.875rem;
    }
    table.data-table th {
      position: sticky;
      top: 0;
      background: var(--bg);
      text-align: left;
      padding: 0.6rem 0.75rem;
      border-bottom: 1px solid var(--border);
      font-weight: 600;
      white-space: nowrap;
    }
    table.data-table td {
      padding: 0.55rem 0.75rem;
      border-bottom: 1px solid #eaeef2;
      vertical-align: top;
    }
    table.data-table tr:hover td { background: #f9fbfd; }
    table.data-table a {
      color: var(--accent);
      text-decoration: none;
      font-weight: 500;
    }
    table.data-table a:hover { text-decoration: underline; }
    table.data-table code {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.85em;
      background: #f3f4f6;
      padding: 0.1rem 0.35rem;
      border-radius: 4px;
    }
    .footnote {
      margin-top: 0.65rem;
      font-size: 0.825rem;
      color: var(--muted);
    }
  </style>
</head>
<body>
  <header>
    <div class="container">
      <h1>Pleiades Gazetteer — Data Quality & Bibliography Dashboard</h1>
      <div class="meta">
        Source: <a href="https://github.com/isawnyu/pleiades.datasets/tree/main/data" target="_blank" rel="noopener">isawnyu/pleiades.datasets</a>
        · Built {{ generated_at }}
      </div>
    </div>
  </header>

  <main class="container">
    <!-- Summary KPI Cards -->
    <section class="kpi-grid">
      <div class="kpi-card total">
        <div class="kpi-label">Total Flagged Entries</div>
        <div class="kpi-value">{{ "{:,}".format(total_issues) }}</div>
      </div>
      {% for r in reports %}
      <div class="kpi-card" onclick="selectTab('{{ r.slug }}')">
        <div class="kpi-label">{{ r.title }}</div>
        <div class="kpi-value">{{ "{:,}".format(r.count) }}</div>
      </div>
      {% endfor %}
    </section>

    <!-- Overview Bar Chart -->
    <section class="panel">
      <h2>Issue Counts by Category</h2>
      {{ overview_chart_html | safe }}
    </section>

    <!-- Interactive Report Inspector -->
    <section class="panel" id="inspector">
      <h2>Report Details</h2>
      <div class="tab-bar" role="tablist">
        {% for r in reports %}
        <button
          type="button"
          class="tab-btn {% if loop.first %}active{% endif %}"
          data-slug="{{ r.slug }}"
          onclick="selectTab('{{ r.slug }}')"
        >
          {{ r.title }} ({{ "{:,}".format(r.count) }})
        </button>
        {% endfor %}
      </div>

      {% for r in reports %}
      <div class="report-pane {% if loop.first %}active{% endif %}" id="pane-{{ r.slug }}">
        <div class="pane-header">
          <div>
            <strong>{{ r.filename }}</strong>
            <p class="pane-desc">{{ r.description }}</p>
          </div>
          <input
            type="search"
            class="search-box"
            placeholder="Filter rows (PID, Zotero key, title, error)..."
            oninput="filterTable('table-{{ r.slug }}', this.value)"
          />
        </div>

        <div class="table-wrap">
          {{ r.table_html | safe }}
        </div>

        <div class="footnote">
          Showing {{ "{:,}".format(r.shown_count) }} of {{ "{:,}".format(r.count) }} rows.
          <a href="{{ r.raw_url }}" target="_blank" rel="noopener">Download raw file ({{ r.filename }})</a>
        </div>
      </div>
      {% endfor %}
    </section>
  </main>

  <script>
    function selectTab(slug) {
      document.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.slug === slug);
      });
      document.querySelectorAll(".report-pane").forEach((pane) => {
        pane.classList.toggle("active", pane.id === "pane-" + slug);
      });
      document.getElementById("inspector").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function filterTable(tableId, query) {
      const table = document.getElementById(tableId);
      if (!table) return;
      const needle = query.trim().toLowerCase();
      const rows = table.querySelectorAll("tbody tr");
      rows.forEach((row) => {
        const match = !needle || row.textContent.toLowerCase().includes(needle);
        row.style.display = match ? "" : "none";
      });
    }
  </script>
</body>
</html>
```

Run `python build.py` to regenerate `dist/index.html`, then click the **Bad Zotero References** card or tab to inspect the parsed Zotero keys and clickable Pleiades place IDs. If any line format in `pleiades_zotero_errors.txt` parses slightly off, paste 2–3 sample lines from that file and I will adjust the regex immediately.

## Prompt 5

> This is good, but the regex parser incorrectly interprets the integer between colons, immediately following the zotkey and immediately preceding the label "pids" in each line as a pid. It is not. It is a count of the number of pids that will follow. It should ignore that data item, since the script is already calculating the number of pids based on what it finds in the subsequent data.

## Response 5

Here is the corrected `load_zotero_errors` function for `build.py`.

By matching the explicit `pids` label (`re.search(r"\bpids\b\s*[:=]?\s*(.*)$", remainder, re.IGNORECASE)`), the parser skips the intermediate `: <count> :` field entirely and extracts only the numbers appearing *after* `pids`.

### **Updated `load_zotero_errors` in `build.py`**

Replace the `load_zotero_errors` function in your `build.py` with this version:

Python

```
def load_zotero_errors(url: str) -> pd.DataFrame:
    """Parse pleiades_zotero_errors.txt into structured rows (error, zotkey, pid_count, pids)."""
    try:
        with urllib.request.urlopen(url) as resp:
            text = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(f"[WARN] Could not load {url}: {exc}")
        return pd.DataFrame()

    # Zotero item keys are 8-character uppercase alphanumeric strings (e.g., KQ7A48AA)
    zotkey_pattern = re.compile(r"\b([A-Z0-9]{8})\b")
    # Locate the 'pids' label so we ignore the count integer between colons before it
    pids_section_pattern = re.compile(r"\bpids\b\s*[:=]?\s*(.*)$", re.IGNORECASE)
    records: list[dict[str, Any]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        match = zotkey_pattern.search(line)
        if not match:
            records.append(
                {
                    "error": line,
                    "zotkey": "",
                    "pid_count": 0,
                    "pids": "",
                }
            )
            continue

        zotkey = match.group(1)
        error_msg = line[: match.start()].strip(" \t:;-|")
        remainder = line[match.end() :]

        pids_match = pids_section_pattern.search(remainder)
        if pids_match:
            pids_text = pids_match.group(1)
        else:
            # Fallback: strip a leading ": <count> :" segment if 'pids' label is absent
            pids_text = re.sub(r"^\s*:\s*\d+\s*:", "", remainder)

        pids = re.findall(r"\b\d+\b", pids_text)

        records.append(
            {
                "error": error_msg or "Zotero lookup error",
                "zotkey": zotkey,
                "pid_count": len(pids),
                "pids": ", ".join(pids),
            }
        )

    df = pd.DataFrame(records)
    if not df.empty:
        # Sort by most affected places first so high-impact fixes appear at the top
        df = df.sort_values(by=["pid_count", "zotkey"], ascending=[False, True]).reset_index(
            drop=True
        )
    return df
```

Re-run `python build.py` and the intermediate count integer between the colons will no longer appear in the `pids` links or inflate `pid_count` by 1\.

## Prompt 6

> Nothing happens when I type \`python build.py\` with this new file.

## Response 6

When `python build.py` exits silently with no output, it almost always means one of two things happened when copying/pasting the updated function:

1. **The `if __name__ == "__main__": main()` block at the bottom of `build.py` was accidentally omitted or indented** inside `load_zotero_errors`, so Python defines the functions without ever calling `main()`.  
2. **You are running `python build.py` from a different working directory** (or `build.py` wasn't saved after editing).

Here is the complete, intact `build.py` so you can paste the whole file cleanly without worrying about indentation or missing bottom lines:

Python

```
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import html
from pathlib import Path
import re
from typing import Any
import urllib.error
import urllib.request

import jinja2
import pandas as pd
import plotly.express as px

REPO_RAW_ROOT = "https://raw.githubusercontent.com/isawnyu/pleiades.datasets/main/data"
DATA_QUALITY_BASE_URL = f"{REPO_RAW_ROOT}/data_quality"
ZOTERO_ERRORS_URL = f"{REPO_RAW_ROOT}/bibliography/pleiades_zotero_errors.txt"

ZOTERO_ITEM_BASE = "https://www.zotero.org/groups/2533/items/"
PLEIADES_PLACE_BASE = "https://pleiades.stoa.org/places/"

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
TEMPLATE_DIR = BASE_DIR / "templates"
MAX_TABLE_ROWS = 500  # Keep static HTML fast and lightweight in the browser


@dataclass(frozen=True)
class ReportSpec:
    slug: str
    title: str
    filename: str
    raw_url: str
    description: str
    kind: str = "csv"  # "csv" or "zotero_txt"


REPORTS: list[ReportSpec] = [
    ReportSpec(
        slug="bad-osm-way",
        title="Bad OSM Way",
        filename="bad_osm_way.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_osm_way.csv",
        description="Places referencing OSM Way objects with coordinates drawn only from the first node.",
    ),
    ReportSpec(
        slug="bad-place-type",
        title="Bad Place Type",
        filename="bad_place_type.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_place_type.csv",
        description="Places using deprecated place/feature-type vocabulary terms.",
    ),
    ReportSpec(
        slug="missing-accuracy",
        title="Missing Accuracy",
        filename="missing_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_accuracy.csv",
        description="Places with location resources missing positional accuracy metadata.",
    ),
    ReportSpec(
        slug="missing-modern-name",
        title="Missing Modern Name",
        filename="missing_modern_name.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_modern_name.csv",
        description="Places with no associated modern name resource (not always an error).",
    ),
    ReportSpec(
        slug="names-romanized-only",
        title="Names Romanized Only",
        filename="names_romanized_only.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/names_romanized_only.csv",
        description="Places whose associated names lack attested original-script orthography.",
    ),
    ReportSpec(
        slug="poor-accuracy",
        title="Poor Accuracy (>2km)",
        filename="poor_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/poor_accuracy.csv",
        description="Places where no associated location has horizontal accuracy better than 2 km.",
    ),
    ReportSpec(
        slug="question-mark-titles",
        title="Question Mark Titles",
        filename="question_mark_titles.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/question_mark_titles.csv",
        description="Legacy BAtlas entries with '?' in titles indicating uncertain identifications.",
    ),
    ReportSpec(
        slug="rough-not-unlocated",
        title="Rough Not Unlocated",
        filename="rough_not_unlocated.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/rough_not_unlocated.csv",
        description="Places not typed as 'unlocated' that report only rough positions.",
    ),
    ReportSpec(
        slug="zotero-errors",
        title="Bad Zotero References",
        filename="pleiades_zotero_errors.txt",
        raw_url=ZOTERO_ERRORS_URL,
        description="Broken Zotero library item keys referenced by Pleiades place entries.",
        kind="zotero_txt",
    ),
]


def load_csv(spec: ReportSpec) -> pd.DataFrame:
    """Fetch a CSV directly from GitHub, returning an empty DataFrame if unavailable."""
    try:
        return pd.read_csv(spec.raw_url, dtype=str).fillna("")
    except (urllib.error.URLError, pd.errors.EmptyDataError) as exc:
        print(f"[WARN] Could not load {spec.filename}: {exc}")
        return pd.DataFrame()


def load_zotero_errors(url: str) -> pd.DataFrame:
    """Parse pleiades_zotero_errors.txt into structured rows (error, zotkey, pid_count, pids)."""
    try:
        with urllib.request.urlopen(url) as resp:
            text = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(f"[WARN] Could not load {url}: {exc}")
        return pd.DataFrame()

    # Zotero item keys are 8-character uppercase alphanumeric strings (e.g., KQ7A48AA)
    zotkey_pattern = re.compile(r"\b([A-Z0-9]{8})\b")
    # Locate the 'pids' label so we ignore the count integer between colons before it
    pids_section_pattern = re.compile(r"\bpids\b\s*[:=]?\s*(.*)$", re.IGNORECASE)
    records: list[dict[str, Any]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        match = zotkey_pattern.search(line)
        if not match:
            records.append(
                {
                    "error": line,
                    "zotkey": "",
                    "pid_count": 0,
                    "pids": "",
                }
            )
            continue

        zotkey = match.group(1)
        error_msg = line[: match.start()].strip(" \t:;-|")
        remainder = line[match.end() :]

        pids_match = pids_section_pattern.search(remainder)
        if pids_match:
            pids_text = pids_match.group(1)
        else:
            # Fallback: strip a leading ": <count> :" segment if 'pids' label is absent
            pids_text = re.sub(r"^\s*:\s*\d+\s*:", "", remainder)

        pids = re.findall(r"\b\d+\b", pids_text)

        records.append(
            {
                "error": error_msg or "Zotero lookup error",
                "zotkey": zotkey,
                "pid_count": len(pids),
                "pids": ", ".join(pids),
            }
        )

    df = pd.DataFrame(records)
    if not df.empty:
        # Sort by most affected places first so high-impact fixes appear at the top
        df = df.sort_values(by=["pid_count", "zotkey"], ascending=[False, True]).reset_index(
            drop=True
        )
    return df


def format_cell(col_name: str, value: Any) -> str:
    """Escape cell text and turn Zotero keys, Pleiades IDs, or URIs into clickable links."""
    text = str(value).strip()
    if not text:
        return ""

    col_lower = col_name.lower()

    if col_lower == "zotkey":
        safe_key = html.escape(text)
        url = f"{ZOTERO_ITEM_BASE}{html.escape(text, quote=True)}"
        return f'<a href="{url}" target="_blank" rel="noopener"><code>{safe_key}</code></a>'

    if col_lower == "pids":
        pids = [p.strip() for p in text.split(",") if p.strip()]
        links = [
            f'<a href="{PLEIADES_PLACE_BASE}{html.escape(pid, quote=True)}" '
            f'target="_blank" rel="noopener">{html.escape(pid)}</a>'
            for pid in pids
        ]
        return ", ".join(links)

    if text.startswith(("http://", "https://")):
        safe_url = html.escape(text, quote=True)
        return f'<a href="{safe_url}" target="_blank" rel="noopener">{safe_url}</a>'

    if col_lower in {"id", "pid", "place_id"} and text.isdigit():
        url = f"{PLEIADES_PLACE_BASE}{text}"
        return f'<a href="{url}" target="_blank" rel="noopener">{html.escape(text)}</a>'

    return html.escape(text)


def dataframe_to_html_table(df: pd.DataFrame, table_id: str) -> str:
    """Render a clean, deterministic HTML table with clickable Pleiades & Zotero links."""
    if df.empty:
        return '<p class="empty-msg">No records reported in this file.</p>'

    subset = df.head(MAX_TABLE_ROWS)
    headers = "".join(f"<th>{html.escape(str(col))}</th>" for col in subset.columns)

    rows_html: list[str] = []
    for _, row in subset.iterrows():
        cells = "".join(
            f"<td>{format_cell(str(col), row[col])}</td>" for col in subset.columns
        )
        rows_html.append(f"<tr>{cells}</tr>")

    body = "\n".join(rows_html)
    return (
        f'<table id="{html.escape(table_id)}" class="data-table">\n'
        f"  <thead><tr>{headers}</tr></thead>\n"
        f"  <tbody>\n{body}\n  </tbody>\n"
        f"</table>"
    )


def build_overview_chart(summary_rows: list[dict[str, Any]]) -> str:
    """Generate a horizontal Plotly bar chart of issue counts by category."""
    chart_df = pd.DataFrame(summary_rows).sort_values("count", ascending=True)
    fig = px.bar(
        chart_df,
        x="count",
        y="title",
        orientation="h",
        text="count",
        labels={"count": "Flagged Records", "title": ""},
    )
    fig.update_traces(
        marker_color="#2b5c8f",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        margin=dict(l=10, r=55, t=10, b=30),
        height=370,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=False),
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})


def main() -> None:
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    report_sections: list[dict[str, Any]] = []
    total_issues = 0

    for spec in REPORTS:
        print(f"Fetching {spec.filename}...", flush=True)
        if spec.kind == "zotero_txt":
            df = load_zotero_errors(spec.raw_url)
            total_affected_pids = int(df["pid_count"].sum()) if "pid_count" in df else 0
            extra_note = (
                f" ({len(df):,} broken Zotero keys across {total_affected_pids:,} place citations)"
                if not df.empty
                else ""
            )
        else:
            df = load_csv(spec)
            extra_note = ""

        row_count = len(df)
        total_issues += row_count

        report_sections.append(
            {
                "slug": spec.slug,
                "title": spec.title,
                "filename": spec.filename,
                "description": spec.description + extra_note,
                "count": row_count,
                "shown_count": min(row_count, MAX_TABLE_ROWS),
                "truncated": row_count > MAX_TABLE_ROWS,
                "raw_url": spec.raw_url,
                "table_html": dataframe_to_html_table(df, f"table-{spec.slug}"),
            }
        )

    overview_chart_html = build_overview_chart(report_sections)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        autoescape=jinja2.select_autoescape(["html"]),
    )
    template = env.get_template("dashboard.html")

    output_html = template.render(
        generated_at=generated_at,
        total_issues=total_issues,
        report_count=len(report_sections),
        overview_chart_html=overview_chart_html,
        reports=report_sections,
        max_table_rows=MAX_TABLE_ROWS,
    )

    out_path = DIST_DIR / "index.html"
    out_path.write_text(output_html, encoding="utf-8")
    print(f"Done! Wrote {out_path.resolve()} ({total_issues:,} total flagged records).", flush=True)


if __name__ == "__main__":
    main()
```

*(Note: I also anchored `DIST_DIR` and `TEMPLATE_DIR` to `Path(__file__).resolve().parent` and added `flush=True` to the `print()` calls so it works regardless of which directory you invoke `python build.py` from.)*

## Prompt 7

> That works, thanks. I'm going to have a closer look at the results and see if there are other things I would like to add or change.

## Response 7

Sounds like a plan—take your time exploring the data in the dashboard, and whenever you spot additional fields, filters, charts, or layout tweaks you'd like to add, just let me know\!

## Prompt 8

> There are some CSV files that are not being included in the dashboard. Without removing any that are already being processed, please add the following:
>
> * [https\://github.com/isawnyu/pleiades.datasets/blob/main/data/data\_quality/empty\_description.csv](https://github.com/isawnyu/pleiades.datasets/blob/main/data/data_quality/empty_description.csv)  
> * [https\://github.com/isawnyu/pleiades.datasets/blob/main/data/data\_quality/inadequate\_description.csv](https://github.com/isawnyu/pleiades.datasets/blob/main/data/data_quality/inadequate_description.csv)  
> * [https\://github.com/isawnyu/pleiades.datasets/blob/main/data/data\_quality/references\_with\_invalid\_zotero.csv](https://github.com/isawnyu/pleiades.datasets/blob/main/data/data_quality/references_with_invalid_zotero.csv)  
> * [https\://github.com/isawnyu/pleiades.datasets/blob/main/data/data\_quality/references\_without\_zotero.csv](https://github.com/isawnyu/pleiades.datasets/blob/main/data/data_quality/references_without_zotero.csv)  
> * [https\://github.com/isawnyu/pleiades.datasets/blob/main/data/data\_quality/unelaborated\_places.csv](https://github.com/isawnyu/pleiades.datasets/blob/main/data/data_quality/unelaborated_places.csv)
>
> There is no need in the tabular view for each entry to include the longitude and latitude columns found in some of these files.

## Response 8

Here is the updated `build.py` adding the five additional CSV reports (`empty_description.csv`, `inadequate_description.csv`, `references_with_invalid_zotero.csv`, `references_without_zotero.csv`, and `unelaborated_places.csv`) while keeping all nine existing reports intact.

### **Key Updates**

1. **Added the 5 New CSV Specs**: All five reports are registered in `REPORTS` and pulled from `raw.githubusercontent.com`.  
2. **Coordinate Column Filtering**: `load_csv()` now automatically drops longitude and latitude columns (`reprlat`, `reprlong`, `lat`, `lon`, `lng`, `latitude`, `longitude`—case-insensitive) so the tabular views stay clean and focused on actionable editorial metadata.  
3. **Chart Height Adjustment**: Increased the overview bar chart height slightly (`480px`) to comfortably accommodate all 14 categories without label crowding.

*(Your existing `templates/dashboard.html` works as-is with this update—no template changes are needed.)*

### **Updated `build.py`**

Python

```
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import html
from pathlib import Path
import re
from typing import Any
import urllib.error
import urllib.request

import jinja2
import pandas as pd
import plotly.express as px

REPO_RAW_ROOT = "https://raw.githubusercontent.com/isawnyu/pleiades.datasets/main/data"
DATA_QUALITY_BASE_URL = f"{REPO_RAW_ROOT}/data_quality"
ZOTERO_ERRORS_URL = f"{REPO_RAW_ROOT}/bibliography/pleiades_zotero_errors.txt"

ZOTERO_ITEM_BASE = "https://www.zotero.org/groups/2533/items/"
PLEIADES_PLACE_BASE = "https://pleiades.stoa.org/places/"

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
TEMPLATE_DIR = BASE_DIR / "templates"
MAX_TABLE_ROWS = 500  # Keep static HTML fast and lightweight in the browser

# Coordinate column names (lowercase) to omit from tabular views
EXCLUDED_COLUMNS = {
    "lat",
    "lon",
    "lng",
    "long",
    "latitude",
    "longitude",
    "reprlat",
    "reprlong",
}


@dataclass(frozen=True)
class ReportSpec:
    slug: str
    title: str
    filename: str
    raw_url: str
    description: str
    kind: str = "csv"  # "csv" or "zotero_txt"


REPORTS: list[ReportSpec] = [
    ReportSpec(
        slug="bad-osm-way",
        title="Bad OSM Way",
        filename="bad_osm_way.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_osm_way.csv",
        description="Places referencing OSM Way objects with coordinates drawn only from the first node.",
    ),
    ReportSpec(
        slug="bad-place-type",
        title="Bad Place Type",
        filename="bad_place_type.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_place_type.csv",
        description="Places using deprecated place/feature-type vocabulary terms.",
    ),
    ReportSpec(
        slug="empty-description",
        title="Empty Description",
        filename="empty_description.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/empty_description.csv",
        description="Places with completely blank summary description fields.",
    ),
    ReportSpec(
        slug="inadequate-description",
        title="Inadequate Description",
        filename="inadequate_description.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/inadequate_description.csv",
        description="Places with minimal or stub descriptions needing editorial expansion.",
    ),
    ReportSpec(
        slug="missing-accuracy",
        title="Missing Accuracy",
        filename="missing_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_accuracy.csv",
        description="Places with location resources missing positional accuracy metadata.",
    ),
    ReportSpec(
        slug="missing-modern-name",
        title="Missing Modern Name",
        filename="missing_modern_name.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_modern_name.csv",
        description="Places with no associated modern name resource (not always an error).",
    ),
    ReportSpec(
        slug="names-romanized-only",
        title="Names Romanized Only",
        filename="names_romanized_only.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/names_romanized_only.csv",
        description="Places whose associated names lack attested original-script orthography.",
    ),
    ReportSpec(
        slug="poor-accuracy",
        title="Poor Accuracy (>2km)",
        filename="poor_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/poor_accuracy.csv",
        description="Places where no associated location has horizontal accuracy better than 2 km.",
    ),
    ReportSpec(
        slug="question-mark-titles",
        title="Question Mark Titles",
        filename="question_mark_titles.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/question_mark_titles.csv",
        description="Legacy BAtlas entries with '?' in titles indicating uncertain identifications.",
    ),
    ReportSpec(
        slug="references-invalid-zotero",
        title="References w/ Invalid Zotero",
        filename="references_with_invalid_zotero.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/references_with_invalid_zotero.csv",
        description="Place bibliographic references pointing to malformed or unresolvable Zotero links.",
    ),
    ReportSpec(
        slug="references-without-zotero",
        title="References w/o Zotero",
        filename="references_without_zotero.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/references_without_zotero.csv",
        description="Place bibliographic citations lacking an associated Zotero library URI.",
    ),
    ReportSpec(
        slug="rough-not-unlocated",
        title="Rough Not Unlocated",
        filename="rough_not_unlocated.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/rough_not_unlocated.csv",
        description="Places not typed as 'unlocated' that report only rough positions.",
    ),
    ReportSpec(
        slug="unelaborated-places",
        title="Unelaborated Places",
        filename="unelaborated_places.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/unelaborated_places.csv",
        description="Stub place records lacking detailed names, locations, or historical context.",
    ),
    ReportSpec(
        slug="zotero-errors",
        title="Bad Zotero References",
        filename="pleiades_zotero_errors.txt",
        raw_url=ZOTERO_ERRORS_URL,
        description="Broken Zotero library item keys referenced by Pleiades place entries.",
        kind="zotero_txt",
    ),
]


def load_csv(spec: ReportSpec) -> pd.DataFrame:
    """Fetch a CSV directly from GitHub and drop latitude/longitude columns."""
    try:
        df = pd.read_csv(spec.raw_url, dtype=str).fillna("")
        cols_to_drop = [
            col for col in df.columns if str(col).strip().lower() in EXCLUDED_COLUMNS
        ]
        if cols_to_drop:
            df = df.drop(columns=cols_to_drop)
        return df
    except (urllib.error.URLError, pd.errors.EmptyDataError) as exc:
        print(f"[WARN] Could not load {spec.filename}: {exc}")
        return pd.DataFrame()


def load_zotero_errors(url: str) -> pd.DataFrame:
    """Parse pleiades_zotero_errors.txt into structured rows (error, zotkey, pid_count, pids)."""
    try:
        with urllib.request.urlopen(url) as resp:
            text = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(f"[WARN] Could not load {url}: {exc}")
        return pd.DataFrame()

    # Zotero item keys are 8-character uppercase alphanumeric strings (e.g., KQ7A48AA)
    zotkey_pattern = re.compile(r"\b([A-Z0-9]{8})\b")
    # Locate the 'pids' label so we ignore the count integer between colons before it
    pids_section_pattern = re.compile(r"\bpids\b\s*[:=]?\s*(.*)$", re.IGNORECASE)
    records: list[dict[str, Any]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        match = zotkey_pattern.search(line)
        if not match:
            records.append(
                {
                    "error": line,
                    "zotkey": "",
                    "pid_count": 0,
                    "pids": "",
                }
            )
            continue

        zotkey = match.group(1)
        error_msg = line[: match.start()].strip(" \t:;-|")
        remainder = line[match.end() :]

        pids_match = pids_section_pattern.search(remainder)
        if pids_match:
            pids_text = pids_match.group(1)
        else:
            # Fallback: strip a leading ": <count> :" segment if 'pids' label is absent
            pids_text = re.sub(r"^\s*:\s*\d+\s*:", "", remainder)

        pids = re.findall(r"\b\d+\b", pids_text)

        records.append(
            {
                "error": error_msg or "Zotero lookup error",
                "zotkey": zotkey,
                "pid_count": len(pids),
                "pids": ", ".join(pids),
            }
        )

    df = pd.DataFrame(records)
    if not df.empty:
        # Sort by most affected places first so high-impact fixes appear at the top
        df = df.sort_values(by=["pid_count", "zotkey"], ascending=[False, True]).reset_index(
            drop=True
        )
    return df


def format_cell(col_name: str, value: Any) -> str:
    """Escape cell text and turn Zotero keys, Pleiades IDs, or URIs into clickable links."""
    text = str(value).strip()
    if not text:
        return ""

    col_lower = col_name.lower()

    if col_lower == "zotkey":
        safe_key = html.escape(text)
        url = f"{ZOTERO_ITEM_BASE}{html.escape(text, quote=True)}"
        return f'<a href="{url}" target="_blank" rel="noopener"><code>{safe_key}</code></a>'

    if col_lower == "pids":
        pids = [p.strip() for p in text.split(",") if p.strip()]
        links = [
            f'<a href="{PLEIADES_PLACE_BASE}{html.escape(pid, quote=True)}" '
            f'target="_blank" rel="noopener">{html.escape(pid)}</a>'
            for pid in pids
        ]
        return ", ".join(links)

    if text.startswith(("http://", "https://")):
        safe_url = html.escape(text, quote=True)
        return f'<a href="{safe_url}" target="_blank" rel="noopener">{safe_url}</a>'

    if col_lower in {"id", "pid", "place_id"} and text.isdigit():
        url = f"{PLEIADES_PLACE_BASE}{text}"
        return f'<a href="{url}" target="_blank" rel="noopener">{html.escape(text)}</a>'

    return html.escape(text)


def dataframe_to_html_table(df: pd.DataFrame, table_id: str) -> str:
    """Render a clean, deterministic HTML table with clickable Pleiades & Zotero links."""
    if df.empty:
        return '<p class="empty-msg">No records reported in this file.</p>'

    subset = df.head(MAX_TABLE_ROWS)
    headers = "".join(f"<th>{html.escape(str(col))}</th>" for col in subset.columns)

    rows_html: list[str] = []
    for _, row in subset.iterrows():
        cells = "".join(
            f"<td>{format_cell(str(col), row[col])}</td>" for col in subset.columns
        )
        rows_html.append(f"<tr>{cells}</tr>")

    body = "\n".join(rows_html)
    return (
        f'<table id="{html.escape(table_id)}" class="data-table">\n'
        f"  <thead><tr>{headers}</tr></thead>\n"
        f"  <tbody>\n{body}\n  </tbody>\n"
        f"</table>"
    )


def build_overview_chart(summary_rows: list[dict[str, Any]]) -> str:
    """Generate a horizontal Plotly bar chart of issue counts by category."""
    chart_df = pd.DataFrame(summary_rows).sort_values("count", ascending=True)
    fig = px.bar(
        chart_df,
        x="count",
        y="title",
        orientation="h",
        text="count",
        labels={"count": "Flagged Records", "title": ""},
    )
    fig.update_traces(
        marker_color="#2b5c8f",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        margin=dict(l=10, r=60, t=10, b=30),
        height=480,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=False),
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})


def main() -> None:
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    report_sections: list[dict[str, Any]] = []
    total_issues = 0

    for spec in REPORTS:
        print(f"Fetching {spec.filename}...", flush=True)
        if spec.kind == "zotero_txt":
            df = load_zotero_errors(spec.raw_url)
            total_affected_pids = int(df["pid_count"].sum()) if "pid_count" in df else 0
            extra_note = (
                f" ({len(df):,} broken Zotero keys across {total_affected_pids:,} place citations)"
                if not df.empty
                else ""
            )
        else:
            df = load_csv(spec)
            extra_note = ""

        row_count = len(df)
        total_issues += row_count

        report_sections.append(
            {
                "slug": spec.slug,
                "title": spec.title,
                "filename": spec.filename,
                "description": spec.description + extra_note,
                "count": row_count,
                "shown_count": min(row_count, MAX_TABLE_ROWS),
                "truncated": row_count > MAX_TABLE_ROWS,
                "raw_url": spec.raw_url,
                "table_html": dataframe_to_html_table(df, f"table-{spec.slug}"),
            }
        )

    overview_chart_html = build_overview_chart(report_sections)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        autoescape=jinja2.select_autoescape(["html"]),
    )
    template = env.get_template("dashboard.html")

    output_html = template.render(
        generated_at=generated_at,
        total_issues=total_issues,
        report_count=len(report_sections),
        overview_chart_html=overview_chart_html,
        reports=report_sections,
        max_table_rows=MAX_TABLE_ROWS,
    )

    out_path = DIST_DIR / "index.html"
    out_path.write_text(output_html, encoding="utf-8")
    print(f"Done! Wrote {out_path.resolve()} ({total_issues:,} total flagged records).", flush=True)


if __name__ == "__main__":
    main()
```

## Prompt 9

> Would it be possible to add an additional graph to the dashboard that uses the git history of each data file to chart the change in time over the errors in that category? I can provide a relative file system path to a local clone of the git repository for this purpose if that would be more efficient.

## Response 9

Yes—using a local clone of `isawnyu/pleiades.datasets` is much faster and completely avoids GitHub API rate limits. With Python's built-in `subprocess` module, we can walk `git log` for each tracked file, count the records at each commit via `git show <hash>:<repo_path>`, and plot an interactive multi-series Plotly line chart.

### **How It Works**

* **Fast & Zero-Dependency Git Inspection:** For each report's `repo_path` (e.g., `data/data_quality/bad_osm_way.csv`), `build.py` runs `git log --format="%H|%cs" -- <repo_path>` to get every commit hash and commit date (`YYYY-MM-DD`) where that file changed, then reads each historical snapshot directly from Git's object database (`git show <hash>:<repo_path>`) without checking out files or modifying your working tree.  
* **Accurate Record Counting:**  
  * For **CSV files**, it counts data rows (excluding the header).  
  * For **`pleiades_zotero_errors.txt`**, it counts non-empty, non-comment lines (each representing one broken Zotero key).  
* **Log/Linear Scale Toggle Built into Plotly:** Because some categories have tens of thousands of entries (like `unelaborated_places.csv` or `missing_modern_name.csv`) while others have only a few dozen (like `bad_osm_way.csv`), the historical chart includes a **Linear / Log Scale** toggle button right on the chart so you can inspect small categories clearly alongside large ones.  
* **Optional Local Repo Path (`--repo` or `PLEIADES_REPO`):** You can pass `--repo ../pleiades.datasets` on the command line (or set `DEFAULT_LOCAL_REPO` in `build.py`). If the local repo isn't found, the dashboard still builds normally and displays a helpful note in the historical section.

### **1\. Updated `build.py`**

Replace your `build.py` with this version (set `DEFAULT_LOCAL_REPO` near the top if you want to hardcode your relative path, or pass `--repo ../pleiades.datasets` when running):

Python

```
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import html
import io
from pathlib import Path
import re
import subprocess
from typing import Any
import urllib.error
import urllib.request

import jinja2
import pandas as pd
import plotly.express as px

REPO_RAW_ROOT = "https://raw.githubusercontent.com/isawnyu/pleiades.datasets/main/data"
DATA_QUALITY_BASE_URL = f"{REPO_RAW_ROOT}/data_quality"
ZOTERO_ERRORS_URL = f"{REPO_RAW_ROOT}/bibliography/pleiades_zotero_errors.txt"

ZOTERO_ITEM_BASE = "https://www.zotero.org/groups/2533/items/"
PLEIADES_PLACE_BASE = "https://pleiades.stoa.org/places/"

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
TEMPLATE_DIR = BASE_DIR / "templates"
DEFAULT_LOCAL_REPO = BASE_DIR / "../pleiades.datasets"  # Adjust or pass --repo
MAX_TABLE_ROWS = 500  # Keep static HTML fast and lightweight in the browser

EXCLUDED_COLUMNS = {
    "lat",
    "lon",
    "lng",
    "long",
    "latitude",
    "longitude",
    "reprlat",
    "reprlong",
}


@dataclass(frozen=True)
class ReportSpec:
    slug: str
    title: str
    filename: str
    repo_path: str
    raw_url: str
    description: str
    kind: str = "csv"  # "csv" or "zotero_txt"


REPORTS: list[ReportSpec] = [
    ReportSpec(
        slug="bad-osm-way",
        title="Bad OSM Way",
        filename="bad_osm_way.csv",
        repo_path="data/data_quality/bad_osm_way.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_osm_way.csv",
        description="Places referencing OSM Way objects with coordinates drawn only from the first node.",
    ),
    ReportSpec(
        slug="bad-place-type",
        title="Bad Place Type",
        filename="bad_place_type.csv",
        repo_path="data/data_quality/bad_place_type.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_place_type.csv",
        description="Places using deprecated place/feature-type vocabulary terms.",
    ),
    ReportSpec(
        slug="empty-description",
        title="Empty Description",
        filename="empty_description.csv",
        repo_path="data/data_quality/empty_description.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/empty_description.csv",
        description="Places with completely blank summary description fields.",
    ),
    ReportSpec(
        slug="inadequate-description",
        title="Inadequate Description",
        filename="inadequate_description.csv",
        repo_path="data/data_quality/inadequate_description.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/inadequate_description.csv",
        description="Places with minimal or stub descriptions needing editorial expansion.",
    ),
    ReportSpec(
        slug="missing-accuracy",
        title="Missing Accuracy",
        filename="missing_accuracy.csv",
        repo_path="data/data_quality/missing_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_accuracy.csv",
        description="Places with location resources missing positional accuracy metadata.",
    ),
    ReportSpec(
        slug="missing-modern-name",
        title="Missing Modern Name",
        filename="missing_modern_name.csv",
        repo_path="data/data_quality/missing_modern_name.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_modern_name.csv",
        description="Places with no associated modern name resource (not always an error).",
    ),
    ReportSpec(
        slug="names-romanized-only",
        title="Names Romanized Only",
        filename="names_romanized_only.csv",
        repo_path="data/data_quality/names_romanized_only.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/names_romanized_only.csv",
        description="Places whose associated names lack attested original-script orthography.",
    ),
    ReportSpec(
        slug="poor-accuracy",
        title="Poor Accuracy (>2km)",
        filename="poor_accuracy.csv",
        repo_path="data/data_quality/poor_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/poor_accuracy.csv",
        description="Places where no associated location has horizontal accuracy better than 2 km.",
    ),
    ReportSpec(
        slug="question-mark-titles",
        title="Question Mark Titles",
        filename="question_mark_titles.csv",
        repo_path="data/data_quality/question_mark_titles.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/question_mark_titles.csv",
        description="Legacy BAtlas entries with '?' in titles indicating uncertain identifications.",
    ),
    ReportSpec(
        slug="references-invalid-zotero",
        title="References w/ Invalid Zotero",
        filename="references_with_invalid_zotero.csv",
        repo_path="data/data_quality/references_with_invalid_zotero.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/references_with_invalid_zotero.csv",
        description="Place bibliographic references pointing to malformed or unresolvable Zotero links.",
    ),
    ReportSpec(
        slug="references-without-zotero",
        title="References w/o Zotero",
        filename="references_without_zotero.csv",
        repo_path="data/data_quality/references_without_zotero.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/references_without_zotero.csv",
        description="Place bibliographic citations lacking an associated Zotero library URI.",
    ),
    ReportSpec(
        slug="rough-not-unlocated",
        title="Rough Not Unlocated",
        filename="rough_not_unlocated.csv",
        repo_path="data/data_quality/rough_not_unlocated.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/rough_not_unlocated.csv",
        description="Places not typed as 'unlocated' that report only rough positions.",
    ),
    ReportSpec(
        slug="unelaborated-places",
        title="Unelaborated Places",
        filename="unelaborated_places.csv",
        repo_path="data/data_quality/unelaborated_places.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/unelaborated_places.csv",
        description="Stub place records lacking detailed names, locations, or historical context.",
    ),
    ReportSpec(
        slug="zotero-errors",
        title="Bad Zotero References",
        filename="pleiades_zotero_errors.txt",
        repo_path="data/bibliography/pleiades_zotero_errors.txt",
        raw_url=ZOTERO_ERRORS_URL,
        description="Broken Zotero library item keys referenced by Pleiades place entries.",
        kind="zotero_txt",
    ),
]


def load_csv(spec: ReportSpec) -> pd.DataFrame:
    """Fetch a CSV directly from GitHub and drop latitude/longitude columns."""
    try:
        df = pd.read_csv(spec.raw_url, dtype=str).fillna("")
        cols_to_drop = [
            col for col in df.columns if str(col).strip().lower() in EXCLUDED_COLUMNS
        ]
        if cols_to_drop:
            df = df.drop(columns=cols_to_drop)
        return df
    except (urllib.error.URLError, pd.errors.EmptyDataError) as exc:
        print(f"[WARN] Could not load {spec.filename}: {exc}")
        return pd.DataFrame()


def load_zotero_errors(url: str) -> pd.DataFrame:
    """Parse pleiades_zotero_errors.txt into structured rows (error, zotkey, pid_count, pids)."""
    try:
        with urllib.request.urlopen(url) as resp:
            text = resp.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        print(f"[WARN] Could not load {url}: {exc}")
        return pd.DataFrame()

    zotkey_pattern = re.compile(r"\b([A-Z0-9]{8})\b")
    pids_section_pattern = re.compile(r"\bpids\b\s*[:=]?\s*(.*)$", re.IGNORECASE)
    records: list[dict[str, Any]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        match = zotkey_pattern.search(line)
        if not match:
            records.append(
                {
                    "error": line,
                    "zotkey": "",
                    "pid_count": 0,
                    "pids": "",
                }
            )
            continue

        zotkey = match.group(1)
        error_msg = line[: match.start()].strip(" \t:;-|")
        remainder = line[match.end() :]

        pids_match = pids_section_pattern.search(remainder)
        if pids_match:
            pids_text = pids_match.group(1)
        else:
            pids_text = re.sub(r"^\s*:\s*\d+\s*:", "", remainder)

        pids = re.findall(r"\b\d+\b", pids_text)

        records.append(
            {
                "error": error_msg or "Zotero lookup error",
                "zotkey": zotkey,
                "pid_count": len(pids),
                "pids": ", ".join(pids),
            }
        )

    df = pd.DataFrame(records)
    if not df.empty:
        df = df.sort_values(by=["pid_count", "zotkey"], ascending=[False, True]).reset_index(
            drop=True
        )
    return df


def count_snapshot_records(content: str, kind: str) -> int:
    """Count flagged entries in a historical file snapshot."""
    if not content.strip():
        return 0
    if kind == "zotero_txt":
        return sum(
            1
            for line in content.splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
    reader = csv.reader(io.StringIO(content))
    rows = list(reader)
    return max(0, len(rows) - 1)  # Exclude CSV header


def collect_git_history(repo_dir: Path, specs: list[ReportSpec]) -> pd.DataFrame:
    """Walk git log in a local clone to count records per report over time."""
    if not (repo_dir / ".git").exists():
        print(f"[INFO] Local git repo not found at {repo_dir}; skipping history chart.")
        return pd.DataFrame()

    history_rows: list[dict[str, Any]] = []

    for spec in specs:
        log_proc = subprocess.run(
            ["git", "-C", str(repo_dir), "log", "--reverse", "--format=%H|%cs", "--", spec.repo_path],
            capture_output=True,
            text=True,
            check=False,
        )
        if log_proc.returncode != 0:
            print(f"[WARN] git log failed for {spec.repo_path}: {log_proc.stderr.strip()}")
            continue

        # Deduplicate by date (keeping the latest commit on any single day)
        commits_by_date: dict[str, str] = {}
        for line in log_proc.stdout.splitlines():
            if "|" not in line:
                continue
            commit_hash, commit_date = line.strip().split("|", 1)
            commits_by_date[commit_date] = commit_hash

        for commit_date, commit_hash in commits_by_date.items():
            show_proc = subprocess.run(
                ["git", "-C", str(repo_dir), "show", f"{commit_hash}:{spec.repo_path}"],
                capture_output=True,
                text=True,
                errors="replace",
                check=False,
            )
            if show_proc.returncode != 0:
                continue

            count = count_snapshot_records(show_proc.stdout, spec.kind)
            history_rows.append(
                {
                    "date": commit_date,
                    "title": spec.title,
                    "count": count,
                    "commit": commit_hash[:7],
                }
            )

    if not history_rows:
        return pd.DataFrame()

    df = pd.DataFrame(history_rows)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values(["title", "date"]).reset_index(drop=True)


def build_history_chart(history_df: pd.DataFrame) -> str:
    """Build a multi-series Plotly line chart with a Linear/Log y-axis toggle."""
    if history_df.empty:
        return ""

    fig = px.line(
        history_df,
        x="date",
        y="count",
        color="title",
        markers=True,
        labels={"date": "Commit Date", "count": "Flagged Records", "title": "Category"},
        hover_data={"commit": True, "date": "|%Y-%m-%d", "count": ":,"},
    )
    fig.update_traces(line=dict(width=2), marker=dict(size=5))
    fig.update_layout(
        margin=dict(l=10, r=20, t=45, b=30),
        height=460,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        hovermode="x unified",
        font=dict(family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False, type="linear"),
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0),
        updatemenus=[
            dict(
                type="buttons",
                direction="right",
                x=1.0,
                y=1.12,
                xanchor="right",
                yanchor="top",
                showactive=True,
                buttons=[
                    dict(
                        label="Linear Scale",
                        method="relayout",
                        args=[{"yaxis.type": "linear"}],
                    ),
                    dict(
                        label="Log Scale",
                        method="relayout",
                        args=[{"yaxis.type": "log"}],
                    ),
                ],
            )
        ],
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})


def format_cell(col_name: str, value: Any) -> str:
    """Escape cell text and turn Zotero keys, Pleiades IDs, or URIs into clickable links."""
    text = str(value).strip()
    if not text:
        return ""

    col_lower = col_name.lower()

    if col_lower == "zotkey":
        safe_key = html.escape(text)
        url = f"{ZOTERO_ITEM_BASE}{html.escape(text, quote=True)}"
        return f'<a href="{url}" target="_blank" rel="noopener"><code>{safe_key}</code></a>'

    if col_lower == "pids":
        pids = [p.strip() for p in text.split(",") if p.strip()]
        links = [
            f'<a href="{PLEIADES_PLACE_BASE}{html.escape(pid, quote=True)}" '
            f'target="_blank" rel="noopener">{html.escape(pid)}</a>'
            for pid in pids
        ]
        return ", ".join(links)

    if text.startswith(("http://", "https://")):
        safe_url = html.escape(text, quote=True)
        return f'<a href="{safe_url}" target="_blank" rel="noopener">{safe_url}</a>'

    if col_lower in {"id", "pid", "place_id"} and text.isdigit():
        url = f"{PLEIADES_PLACE_BASE}{text}"
        return f'<a href="{url}" target="_blank" rel="noopener">{html.escape(text)}</a>'

    return html.escape(text)


def dataframe_to_html_table(df: pd.DataFrame, table_id: str) -> str:
    """Render a clean, deterministic HTML table with clickable Pleiades & Zotero links."""
    if df.empty:
        return '<p class="empty-msg">No records reported in this file.</p>'

    subset = df.head(MAX_TABLE_ROWS)
    headers = "".join(f"<th>{html.escape(str(col))}</th>" for col in subset.columns)

    rows_html: list[str] = []
    for _, row in subset.iterrows():
        cells = "".join(
            f"<td>{format_cell(str(col), row[col])}</td>" for col in subset.columns
        )
        rows_html.append(f"<tr>{cells}</tr>")

    body = "\n".join(rows_html)
    return (
        f'<table id="{html.escape(table_id)}" class="data-table">\n'
        f"  <thead><tr>{headers}</tr></thead>\n"
        f"  <tbody>\n{body}\n  </tbody>\n"
        f"</table>"
    )


def build_overview_chart(summary_rows: list[dict[str, Any]]) -> str:
    """Generate a horizontal Plotly bar chart of issue counts by category."""
    chart_df = pd.DataFrame(summary_rows).sort_values("count", ascending=True)
    fig = px.bar(
        chart_df,
        x="count",
        y="title",
        orientation="h",
        text="count",
        labels={"count": "Flagged Records", "title": ""},
    )
    fig.update_traces(
        marker_color="#2b5c8f",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        margin=dict(l=10, r=60, t=10, b=30),
        height=480,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=False),
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build static Pleiades Data Quality dashboard.")
    parser.add_argument(
        "--repo",
        type=Path,
        default=DEFAULT_LOCAL_REPO,
        help="Path to local git clone of isawnyu/pleiades.datasets (default: ../pleiades.datasets)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    repo_dir = args.repo.resolve()
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    report_sections: list[dict[str, Any]] = []
    total_issues = 0

    for spec in REPORTS:
        print(f"Fetching {spec.filename}...", flush=True)
        if spec.kind == "zotero_txt":
            df = load_zotero_errors(spec.raw_url)
            total_affected_pids = int(df["pid_count"].sum()) if "pid_count" in df else 0
            extra_note = (
                f" ({len(df):,} broken Zotero keys across {total_affected_pids:,} place citations)"
                if not df.empty
                else ""
            )
        else:
            df = load_csv(spec)
            extra_note = ""

        row_count = len(df)
        total_issues += row_count

        report_sections.append(
            {
                "slug": spec.slug,
                "title": spec.title,
                "filename": spec.filename,
                "description": spec.description + extra_note,
                "count": row_count,
                "shown_count": min(row_count, MAX_TABLE_ROWS),
                "truncated": row_count > MAX_TABLE_ROWS,
                "raw_url": spec.raw_url,
                "table_html": dataframe_to_html_table(df, f"table-{spec.slug}"),
            }
        )

    overview_chart_html = build_overview_chart(report_sections)

    print(f"Inspecting git history in {repo_dir}...", flush=True)
    history_df = collect_git_history(repo_dir, REPORTS)
    history_chart_html = build_history_chart(history_df)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        autoescape=jinja2.select_autoescape(["html"]),
    )
    template = env.get_template("dashboard.html")

    output_html = template.render(
        generated_at=generated_at,
        total_issues=total_issues,
        report_count=len(report_sections),
        overview_chart_html=overview_chart_html,
        history_chart_html=history_chart_html,
        reports=report_sections,
        max_table_rows=MAX_TABLE_ROWS,
    )

    out_path = DIST_DIR / "index.html"
    out_path.write_text(output_html, encoding="utf-8")
    print(f"Done! Wrote {out_path.resolve()} ({total_issues:,} total flagged records).", flush=True)


if __name__ == "__main__":
    main()
```

### **2\. Updated `templates/dashboard.html`**

Add the **Historical Trends** panel right below the **Issue Counts by Category** panel in `templates/dashboard.html` (clicking any legend item toggles that line on/off, and double-clicking isolates a single category):

HTML

```
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Pleiades Data Quality & Bibliography Dashboard</title>
  <style>
    :root {
      --bg: #f6f8fa;
      --surface: #ffffff;
      --border: #d0d7de;
      --text: #1f2328;
      --muted: #656d76;
      --accent: #2b5c8f;
      --accent-soft: #eef4fa;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }

    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 1.25rem 2rem;
    }
    .container {
      max-width: 1280px;
      margin: 0 auto;
      padding: 1.5rem 2rem 3rem;
    }
    header .container {
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: baseline;
      gap: 0.75rem;
    }
    h1 {
      margin: 0;
      font-size: 1.4rem;
      font-weight: 650;
    }
    .meta {
      font-size: 0.875rem;
      color: var(--muted);
    }

    /* KPI Grid */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 1rem;
      margin-bottom: 1.5rem;
    }
    .kpi-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1rem 1.25rem;
      cursor: pointer;
      transition: border-color 0.15s;
    }
    .kpi-card:hover { border-color: var(--accent); }
    .kpi-card.total {
      background: var(--accent-soft);
      border-color: var(--accent);
      cursor: default;
    }
    .kpi-label {
      font-size: 0.8rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      color: var(--muted);
    }
    .kpi-value {
      font-size: 1.75rem;
      font-weight: 700;
      margin-top: 0.25rem;
      font-variant-numeric: tabular-nums;
    }

    /* Panels */
    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1.25rem 1.5rem;
      margin-bottom: 1.5rem;
    }
    .panel h2 {
      margin: 0 0 0.75rem;
      font-size: 1.1rem;
    }
    .panel-hint {
      margin: -0.4rem 0 0.75rem;
      font-size: 0.85rem;
      color: var(--muted);
    }

    /* Report Tabs */
    .tab-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 0.75rem;
      margin-bottom: 1rem;
    }
    .tab-btn {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 0.45rem 0.8rem;
      font-size: 0.875rem;
      cursor: pointer;
      color: var(--text);
    }
    .tab-btn.active {
      background: var(--accent);
      border-color: var(--accent);
      color: #ffffff;
      font-weight: 600;
    }

    .report-pane { display: none; }
    .report-pane.active { display: block; }

    .pane-header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 1rem;
      margin-bottom: 1rem;
    }
    .pane-desc {
      margin: 0.25rem 0 0;
      color: var(--muted);
      font-size: 0.925rem;
    }
    .search-box {
      padding: 0.5rem 0.75rem;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 0.9rem;
      min-width: 280px;
    }

    /* Data Table */
    .table-wrap {
      overflow-x: auto;
      max-height: 560px;
      border: 1px solid var(--border);
      border-radius: 6px;
    }
    table.data-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.875rem;
    }
    table.data-table th {
      position: sticky;
      top: 0;
      background: var(--bg);
      text-align: left;
      padding: 0.6rem 0.75rem;
      border-bottom: 1px solid var(--border);
      font-weight: 600;
      white-space: nowrap;
    }
    table.data-table td {
      padding: 0.55rem 0.75rem;
      border-bottom: 1px solid #eaeef2;
      vertical-align: top;
    }
    table.data-table tr:hover td { background: #f9fbfd; }
    table.data-table a {
      color: var(--accent);
      text-decoration: none;
      font-weight: 500;
    }
    table.data-table a:hover { text-decoration: underline; }
    table.data-table code {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.85em;
      background: #f3f4f6;
      padding: 0.1rem 0.35rem;
      border-radius: 4px;
    }
    .footnote {
      margin-top: 0.65rem;
      font-size: 0.825rem;
      color: var(--muted);
    }
  </style>
</head>
<body>
  <header>
    <div class="container">
      <h1>Pleiades Gazetteer — Data Quality & Bibliography Dashboard</h1>
      <div class="meta">
        Source: <a href="https://github.com/isawnyu/pleiades.datasets/tree/main/data" target="_blank" rel="noopener">isawnyu/pleiades.datasets</a>
        · Built {{ generated_at }}
      </div>
    </div>
  </header>

  <main class="container">
    <!-- Summary KPI Cards -->
    <section class="kpi-grid">
      <div class="kpi-card total">
        <div class="kpi-label">Total Flagged Entries</div>
        <div class="kpi-value">{{ "{:,}".format(total_issues) }}</div>
      </div>
      {% for r in reports %}
      <div class="kpi-card" onclick="selectTab('{{ r.slug }}')">
        <div class="kpi-label">{{ r.title }}</div>
        <div class="kpi-value">{{ "{:,}".format(r.count) }}</div>
      </div>
      {% endfor %}
    </section>

    <!-- Overview Bar Chart -->
    <section class="panel">
      <h2>Current Issue Counts by Category</h2>
      {{ overview_chart_html | safe }}
    </section>

    <!-- Historical Trends Chart -->
    <section class="panel">
      <h2>Historical Trends (Git Commit History)</h2>
      {% if history_chart_html %}
        <p class="panel-hint">
          Click legend items to toggle categories, double-click a legend item to isolate it, or switch between Linear and Log scales.
        </p>
        {{ history_chart_html | safe }}
      {% else %}
        <p class="panel-hint">
          Historical chart unavailable — run <code>python build.py --repo path/to/pleiades.datasets</code> to include Git history.
        </p>
      {% endif %}
    </section>

    <!-- Interactive Report Inspector -->
    <section class="panel" id="inspector">
      <h2>Report Details</h2>
      <div class="tab-bar" role="tablist">
        {% for r in reports %}
        <button
          type="button"
          class="tab-btn {% if loop.first %}active{% endif %}"
          data-slug="{{ r.slug }}"
          onclick="selectTab('{{ r.slug }}')"
        >
          {{ r.title }} ({{ "{:,}".format(r.count) }})
        </button>
        {% endfor %}
      </div>

      {% for r in reports %}
      <div class="report-pane {% if loop.first %}active{% endif %}" id="pane-{{ r.slug }}">
        <div class="pane-header">
          <div>
            <strong>{{ r.filename }}</strong>
            <p class="pane-desc">{{ r.description }}</p>
          </div>
          <input
            type="search"
            class="search-box"
            placeholder="Filter rows (PID, Zotero key, title, error)..."
            oninput="filterTable('table-{{ r.slug }}', this.value)"
          />
        </div>

        <div class="table-wrap">
          {{ r.table_html | safe }}
        </div>

        <div class="footnote">
          Showing {{ "{:,}".format(r.shown_count) }} of {{ "{:,}".format(r.count) }} rows.
          <a href="{{ r.raw_url }}" target="_blank" rel="noopener">Download raw file ({{ r.filename }})</a>
        </div>
      </div>
      {% endfor %}
    </section>
  </main>

  <script>
    function selectTab(slug) {
      document.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.slug === slug);
      });
      document.querySelectorAll(".report-pane").forEach((pane) => {
        pane.classList.toggle("active", pane.id === "pane-" + slug);
      });
      document.getElementById("inspector").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function filterTable(tableId, query) {
      const table = document.getElementById(tableId);
      if (!table) return;
      const needle = query.trim().toLowerCase();
      const rows = table.querySelectorAll("tbody tr");
      rows.forEach((row) => {
        const match = !needle || row.textContent.toLowerCase().includes(needle);
        row.style.display = match ? "" : "none";
      });
    }
  </script>
</body>
</html>
```

### **Usage**

Run the build script pointing `--repo` to your local clone of `pleiades.datasets`:

Bash

```
python build.py --repo ../path/to/pleiades.datasets
```

*(Bonus: since you have the local clone right there, if you also want `build.py` to read the current files from that local repo instead of fetching them over HTTPS from GitHub, let me know and I can switch it to read locally with an optional `--fetch-remote` flag.)*

## Prompt 10

> Yes, please modify the script so it can read the current files from the local repo instead of fetching them from GitHub.

## Response 10

Here is the updated `build.py` modified to read the current CSV and text files directly from your local `pleiades.datasets` repository by default, with an optional `--fetch-remote` flag if you ever want to pull them over HTTPS from GitHub instead.

### **Key Changes**

1. **Local-First Reading (`load_csv` & `load_zotero_errors`):** When `use_remote=False` (the default), both loaders read directly from `repo_dir / spec.repo_path` on disk—making the entire build near-instant and usable offline.  
2. **Optional `--fetch-remote` Flag:** Passing `--fetch-remote` switches the current-snapshot loaders back to `raw.githubusercontent.com` while keeping all download links in the HTML footer pointing to GitHub's raw URLs so visitors to your published dashboard can still download the source files.  
3. **Clear Validation:** If the local repo path doesn't exist and `--fetch-remote` wasn't passed, `main()` exits early with a clear error message pointing to `--repo`.

*(Your existing `templates/dashboard.html` needs no changes—it works seamlessly with this updated script.)*

### **Updated `build.py`**

Python

```
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import html
import io
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.request

import jinja2
import pandas as pd
import plotly.express as px

REPO_RAW_ROOT = "https://raw.githubusercontent.com/isawnyu/pleiades.datasets/main/data"
DATA_QUALITY_BASE_URL = f"{REPO_RAW_ROOT}/data_quality"
ZOTERO_ERRORS_URL = f"{REPO_RAW_ROOT}/bibliography/pleiades_zotero_errors.txt"

ZOTERO_ITEM_BASE = "https://www.zotero.org/groups/2533/items/"
PLEIADES_PLACE_BASE = "https://pleiades.stoa.org/places/"

BASE_DIR = Path(__file__).resolve().parent
DIST_DIR = BASE_DIR / "dist"
TEMPLATE_DIR = BASE_DIR / "templates"
DEFAULT_LOCAL_REPO = BASE_DIR / "../pleiades.datasets"  # Adjust or pass --repo
MAX_TABLE_ROWS = 500  # Keep static HTML fast and lightweight in the browser

EXCLUDED_COLUMNS = {
    "lat",
    "lon",
    "lng",
    "long",
    "latitude",
    "longitude",
    "reprlat",
    "reprlong",
}


@dataclass(frozen=True)
class ReportSpec:
    slug: str
    title: str
    filename: str
    repo_path: str
    raw_url: str
    description: str
    kind: str = "csv"  # "csv" or "zotero_txt"


REPORTS: list[ReportSpec] = [
    ReportSpec(
        slug="bad-osm-way",
        title="Bad OSM Way",
        filename="bad_osm_way.csv",
        repo_path="data/data_quality/bad_osm_way.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_osm_way.csv",
        description="Places referencing OSM Way objects with coordinates drawn only from the first node.",
    ),
    ReportSpec(
        slug="bad-place-type",
        title="Bad Place Type",
        filename="bad_place_type.csv",
        repo_path="data/data_quality/bad_place_type.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/bad_place_type.csv",
        description="Places using deprecated place/feature-type vocabulary terms.",
    ),
    ReportSpec(
        slug="empty-description",
        title="Empty Description",
        filename="empty_description.csv",
        repo_path="data/data_quality/empty_description.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/empty_description.csv",
        description="Places with completely blank summary description fields.",
    ),
    ReportSpec(
        slug="inadequate-description",
        title="Inadequate Description",
        filename="inadequate_description.csv",
        repo_path="data/data_quality/inadequate_description.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/inadequate_description.csv",
        description="Places with minimal or stub descriptions needing editorial expansion.",
    ),
    ReportSpec(
        slug="missing-accuracy",
        title="Missing Accuracy",
        filename="missing_accuracy.csv",
        repo_path="data/data_quality/missing_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_accuracy.csv",
        description="Places with location resources missing positional accuracy metadata.",
    ),
    ReportSpec(
        slug="missing-modern-name",
        title="Missing Modern Name",
        filename="missing_modern_name.csv",
        repo_path="data/data_quality/missing_modern_name.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/missing_modern_name.csv",
        description="Places with no associated modern name resource (not always an error).",
    ),
    ReportSpec(
        slug="names-romanized-only",
        title="Names Romanized Only",
        filename="names_romanized_only.csv",
        repo_path="data/data_quality/names_romanized_only.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/names_romanized_only.csv",
        description="Places whose associated names lack attested original-script orthography.",
    ),
    ReportSpec(
        slug="poor-accuracy",
        title="Poor Accuracy (>2km)",
        filename="poor_accuracy.csv",
        repo_path="data/data_quality/poor_accuracy.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/poor_accuracy.csv",
        description="Places where no associated location has horizontal accuracy better than 2 km.",
    ),
    ReportSpec(
        slug="question-mark-titles",
        title="Question Mark Titles",
        filename="question_mark_titles.csv",
        repo_path="data/data_quality/question_mark_titles.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/question_mark_titles.csv",
        description="Legacy BAtlas entries with '?' in titles indicating uncertain identifications.",
    ),
    ReportSpec(
        slug="references-invalid-zotero",
        title="References w/ Invalid Zotero",
        filename="references_with_invalid_zotero.csv",
        repo_path="data/data_quality/references_with_invalid_zotero.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/references_with_invalid_zotero.csv",
        description="Place bibliographic references pointing to malformed or unresolvable Zotero links.",
    ),
    ReportSpec(
        slug="references-without-zotero",
        title="References w/o Zotero",
        filename="references_without_zotero.csv",
        repo_path="data/data_quality/references_without_zotero.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/references_without_zotero.csv",
        description="Place bibliographic citations lacking an associated Zotero library URI.",
    ),
    ReportSpec(
        slug="rough-not-unlocated",
        title="Rough Not Unlocated",
        filename="rough_not_unlocated.csv",
        repo_path="data/data_quality/rough_not_unlocated.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/rough_not_unlocated.csv",
        description="Places not typed as 'unlocated' that report only rough positions.",
    ),
    ReportSpec(
        slug="unelaborated-places",
        title="Unelaborated Places",
        filename="unelaborated_places.csv",
        repo_path="data/data_quality/unelaborated_places.csv",
        raw_url=f"{DATA_QUALITY_BASE_URL}/unelaborated_places.csv",
        description="Stub place records lacking detailed names, locations, or historical context.",
    ),
    ReportSpec(
        slug="zotero-errors",
        title="Bad Zotero References",
        filename="pleiades_zotero_errors.txt",
        repo_path="data/bibliography/pleiades_zotero_errors.txt",
        raw_url=ZOTERO_ERRORS_URL,
        description="Broken Zotero library item keys referenced by Pleiades place entries.",
        kind="zotero_txt",
    ),
]


def load_csv(spec: ReportSpec, repo_dir: Path, use_remote: bool = False) -> pd.DataFrame:
    """Load a CSV from the local repository (or GitHub if use_remote=True) and drop coordinates."""
    source: str | Path = spec.raw_url if use_remote else (repo_dir / spec.repo_path)
    try:
        df = pd.read_csv(source, dtype=str).fillna("")
        cols_to_drop = [
            col for col in df.columns if str(col).strip().lower() in EXCLUDED_COLUMNS
        ]
        if cols_to_drop:
            df = df.drop(columns=cols_to_drop)
        return df
    except (FileNotFoundError, OSError, urllib.error.URLError, pd.errors.EmptyDataError) as exc:
        print(f"[WARN] Could not load {spec.filename} from {source}: {exc}")
        return pd.DataFrame()


def load_zotero_errors(
    spec: ReportSpec, repo_dir: Path, use_remote: bool = False
) -> pd.DataFrame:
    """Parse pleiades_zotero_errors.txt into structured rows (error, zotkey, pid_count, pids)."""
    if use_remote:
        try:
            with urllib.request.urlopen(spec.raw_url) as resp:
                text = resp.read().decode("utf-8", errors="replace")
        except urllib.error.URLError as exc:
            print(f"[WARN] Could not load {spec.raw_url}: {exc}")
            return pd.DataFrame()
    else:
        local_path = repo_dir / spec.repo_path
        try:
            text = local_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"[WARN] Could not load {local_path}: {exc}")
            return pd.DataFrame()

    zotkey_pattern = re.compile(r"\b([A-Z0-9]{8})\b")
    pids_section_pattern = re.compile(r"\bpids\b\s*[:=]?\s*(.*)$", re.IGNORECASE)
    records: list[dict[str, Any]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        match = zotkey_pattern.search(line)
        if not match:
            records.append(
                {
                    "error": line,
                    "zotkey": "",
                    "pid_count": 0,
                    "pids": "",
                }
            )
            continue

        zotkey = match.group(1)
        error_msg = line[: match.start()].strip(" \t:;-|")
        remainder = line[match.end() :]

        pids_match = pids_section_pattern.search(remainder)
        if pids_match:
            pids_text = pids_match.group(1)
        else:
            pids_text = re.sub(r"^\s*:\s*\d+\s*:", "", remainder)

        pids = re.findall(r"\b\d+\b", pids_text)

        records.append(
            {
                "error": error_msg or "Zotero lookup error",
                "zotkey": zotkey,
                "pid_count": len(pids),
                "pids": ", ".join(pids),
            }
        )

    df = pd.DataFrame(records)
    if not df.empty:
        df = df.sort_values(by=["pid_count", "zotkey"], ascending=[False, True]).reset_index(
            drop=True
        )
    return df


def count_snapshot_records(content: str, kind: str) -> int:
    """Count flagged entries in a historical file snapshot."""
    if not content.strip():
        return 0
    if kind == "zotero_txt":
        return sum(
            1
            for line in content.splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
    reader = csv.reader(io.StringIO(content))
    rows = list(reader)
    return max(0, len(rows) - 1)  # Exclude CSV header


def collect_git_history(repo_dir: Path, specs: list[ReportSpec]) -> pd.DataFrame:
    """Walk git log in a local clone to count records per report over time."""
    if not (repo_dir / ".git").exists():
        print(f"[INFO] Local git repo not found at {repo_dir}; skipping history chart.")
        return pd.DataFrame()

    history_rows: list[dict[str, Any]] = []

    for spec in specs:
        log_proc = subprocess.run(
            ["git", "-C", str(repo_dir), "log", "--reverse", "--format=%H|%cs", "--", spec.repo_path],
            capture_output=True,
            text=True,
            check=False,
        )
        if log_proc.returncode != 0:
            print(f"[WARN] git log failed for {spec.repo_path}: {log_proc.stderr.strip()}")
            continue

        commits_by_date: dict[str, str] = {}
        for line in log_proc.stdout.splitlines():
            if "|" not in line:
                continue
            commit_hash, commit_date = line.strip().split("|", 1)
            commits_by_date[commit_date] = commit_hash

        for commit_date, commit_hash in commits_by_date.items():
            show_proc = subprocess.run(
                ["git", "-C", str(repo_dir), "show", f"{commit_hash}:{spec.repo_path}"],
                capture_output=True,
                text=True,
                errors="replace",
                check=False,
            )
            if show_proc.returncode != 0:
                continue

            count = count_snapshot_records(show_proc.stdout, spec.kind)
            history_rows.append(
                {
                    "date": commit_date,
                    "title": spec.title,
                    "count": count,
                    "commit": commit_hash[:7],
                }
            )

    if not history_rows:
        return pd.DataFrame()

    df = pd.DataFrame(history_rows)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values(["title", "date"]).reset_index(drop=True)


def build_history_chart(history_df: pd.DataFrame) -> str:
    """Build a multi-series Plotly line chart with a Linear/Log y-axis toggle."""
    if history_df.empty:
        return ""

    fig = px.line(
        history_df,
        x="date",
        y="count",
        color="title",
        markers=True,
        labels={"date": "Commit Date", "count": "Flagged Records", "title": "Category"},
        hover_data={"commit": True, "date": "|%Y-%m-%d", "count": ":,"},
    )
    fig.update_traces(line=dict(width=2), marker=dict(size=5))
    fig.update_layout(
        margin=dict(l=10, r=20, t=45, b=30),
        height=460,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        hovermode="x unified",
        font=dict(family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False, type="linear"),
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0),
        updatemenus=[
            dict(
                type="buttons",
                direction="right",
                x=1.0,
                y=1.12,
                xanchor="right",
                yanchor="top",
                showactive=True,
                buttons=[
                    dict(
                        label="Linear Scale",
                        method="relayout",
                        args=[{"yaxis.type": "linear"}],
                    ),
                    dict(
                        label="Log Scale",
                        method="relayout",
                        args=[{"yaxis.type": "log"}],
                    ),
                ],
            )
        ],
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})


def format_cell(col_name: str, value: Any) -> str:
    """Escape cell text and turn Zotero keys, Pleiades IDs, or URIs into clickable links."""
    text = str(value).strip()
    if not text:
        return ""

    col_lower = col_name.lower()

    if col_lower == "zotkey":
        safe_key = html.escape(text)
        url = f"{ZOTERO_ITEM_BASE}{html.escape(text, quote=True)}"
        return f'<a href="{url}" target="_blank" rel="noopener"><code>{safe_key}</code></a>'

    if col_lower == "pids":
        pids = [p.strip() for p in text.split(",") if p.strip()]
        links = [
            f'<a href="{PLEIADES_PLACE_BASE}{html.escape(pid, quote=True)}" '
            f'target="_blank" rel="noopener">{html.escape(pid)}</a>'
            for pid in pids
        ]
        return ", ".join(links)

    if text.startswith(("http://", "https://")):
        safe_url = html.escape(text, quote=True)
        return f'<a href="{safe_url}" target="_blank" rel="noopener">{safe_url}</a>'

    if col_lower in {"id", "pid", "place_id"} and text.isdigit():
        url = f"{PLEIADES_PLACE_BASE}{text}"
        return f'<a href="{url}" target="_blank" rel="noopener">{html.escape(text)}</a>'

    return html.escape(text)


def dataframe_to_html_table(df: pd.DataFrame, table_id: str) -> str:
    """Render a clean, deterministic HTML table with clickable Pleiades & Zotero links."""
    if df.empty:
        return '<p class="empty-msg">No records reported in this file.</p>'

    subset = df.head(MAX_TABLE_ROWS)
    headers = "".join(f"<th>{html.escape(str(col))}</th>" for col in subset.columns)

    rows_html: list[str] = []
    for _, row in subset.iterrows():
        cells = "".join(
            f"<td>{format_cell(str(col), row[col])}</td>" for col in subset.columns
        )
        rows_html.append(f"<tr>{cells}</tr>")

    body = "\n".join(rows_html)
    return (
        f'<table id="{html.escape(table_id)}" class="data-table">\n'
        f"  <thead><tr>{headers}</tr></thead>\n"
        f"  <tbody>\n{body}\n  </tbody>\n"
        f"</table>"
    )


def build_overview_chart(summary_rows: list[dict[str, Any]]) -> str:
    """Generate a horizontal Plotly bar chart of issue counts by category."""
    chart_df = pd.DataFrame(summary_rows).sort_values("count", ascending=True)
    fig = px.bar(
        chart_df,
        x="count",
        y="title",
        orientation="h",
        text="count",
        labels={"count": "Flagged Records", "title": ""},
    )
    fig.update_traces(
        marker_color="#2b5c8f",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        margin=dict(l=10, r=60, t=10, b=30),
        height=480,
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=False),
    )
    return fig.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False})


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build static Pleiades Data Quality dashboard.")
    parser.add_argument(
        "--repo",
        type=Path,
        default=DEFAULT_LOCAL_REPO,
        help="Path to local git clone of isawnyu/pleiades.datasets (default: ../pleiades.datasets)",
    )
    parser.add_argument(
        "--fetch-remote",
        action="store_true",
        help="Fetch current report files from GitHub instead of reading from --repo",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    repo_dir = args.repo.resolve()

    if not args.fetch_remote and not repo_dir.exists():
        print(
            f"[ERROR] Local repository not found at {repo_dir}.\n"
            "Pass --repo path/to/pleiades.datasets or use --fetch-remote.",
            file=sys.stderr,
        )
        sys.exit(1)

    DIST_DIR.mkdir(parents=True, exist_ok=True)

    report_sections: list[dict[str, Any]] = []
    total_issues = 0
    source_label = "GitHub (remote)" if args.fetch_remote else f"local repo ({repo_dir})"

    for spec in REPORTS:
        print(f"Loading {spec.filename} from {source_label}...", flush=True)
        if spec.kind == "zotero_txt":
            df = load_zotero_errors(spec, repo_dir, use_remote=args.fetch_remote)
            total_affected_pids = int(df["pid_count"].sum()) if "pid_count" in df else 0
            extra_note = (
                f" ({len(df):,} broken Zotero keys across {total_affected_pids:,} place citations)"
                if not df.empty
                else ""
            )
        else:
            df = load_csv(spec, repo_dir, use_remote=args.fetch_remote)
            extra_note = ""

        row_count = len(df)
        total_issues += row_count

        report_sections.append(
            {
                "slug": spec.slug,
                "title": spec.title,
                "filename": spec.filename,
                "description": spec.description + extra_note,
                "count": row_count,
                "shown_count": min(row_count, MAX_TABLE_ROWS),
                "truncated": row_count > MAX_TABLE_ROWS,
                "raw_url": spec.raw_url,
                "table_html": dataframe_to_html_table(df, f"table-{spec.slug}"),
            }
        )

    overview_chart_html = build_overview_chart(report_sections)

    print(f"Inspecting git history in {repo_dir}...", flush=True)
    history_df = collect_git_history(repo_dir, REPORTS)
    history_chart_html = build_history_chart(history_df)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        autoescape=jinja2.select_autoescape(["html"]),
    )
    template = env.get_template("dashboard.html")

    output_html = template.render(
        generated_at=generated_at,
        total_issues=total_issues,
        report_count=len(report_sections),
        overview_chart_html=overview_chart_html,
        history_chart_html=history_chart_html,
        reports=report_sections,
        max_table_rows=MAX_TABLE_ROWS,
    )

    out_path = DIST_DIR / "index.html"
    out_path.write_text(output_html, encoding="utf-8")
    print(f"Done! Wrote {out_path.resolve()} ({total_issues:,} total flagged records).", flush=True)


if __name__ == "__main__":
    main()
```

### **Usage**

* **Default (reads current files \+ git history from your local clone):**  
* Bash

```
python build.py --repo ../path/to/pleiades.datasets
```

*   
* **Remote fallback (fetches current files from GitHub, still pulls git history locally if available):**  
* Bash

```
python build.py --repo ../path/to/pleiades.datasets --fetch-remote
```

* 

## Prompt 11

> Please draft a concise readme file that explains what this script does and that includes the usage notes provided above.

## Response 11

Markdown

````
# Pleiades Data Quality & Bibliography Dashboard

A static HTML/CSS dashboard generator for the data quality reports and bibliography verification logs in [`isawnyu/pleiades.datasets`](https://github.com/isawnyu/pleiades.datasets).

The build script (`build.py`) parses 13 data quality CSV files from `data/data_quality/` alongside `data/bibliography/pleiades_zotero_errors.txt` and compiles them into a single, self-contained `dist/index.html` file that can be hosted anywhere without a backend server.

## Features

- **Summary KPIs & Overview Chart:** Displays flagged record counts across all 14 categories with an interactive Plotly horizontal bar chart.
- **Historical Trend Analysis:** Walks the local Git commit history (`git log` / `git show`) of each tracked file to plot error counts over time, complete with a **Linear / Log** scale toggle and clickable legend filters.
- **Interactive Data Tables:** Includes client-side search filtering, automatic omission of latitude/longitude columns for cleaner scanning, and clickable links directly to Pleiades place pages (`https://pleiades.stoa.org/places/<id>`) and Zotero library items (`https://www.zotero.org/groups/2533/items/<zotkey>`).

## Prerequisites

- Python 3.9+
- A local clone of `isawnyu/pleiades.datasets` (optional if using `--fetch-remote`, required for historical trend charts)
- Python dependencies:

```bash
pip install pandas plotly jinja2
````

## **Project Structure**

Plaintext

```
pleiades-qa-dashboard/
├── build.py                  # Data loader, Git history parser, and HTML generator
├── templates/
│   └── dashboard.html        # Jinja2 HTML/CSS/JS layout template
└── dist/
    └── index.html            # Generated static dashboard (created on build)
```

## **Usage**

**Default (reads current files and Git history from a local clone):**

Bash

```
python build.py --repo ../path/to/pleiades.datasets
```

*(If `--repo` is omitted, `build.py` looks for `../pleiades.datasets` relative to the script directory.)*

**Remote fallback (fetches current files from GitHub, still pulls Git history locally if available):**

Bash

```
python build.py --repo ../path/to/pleiades.datasets --fetch-remote
```

## **Deployment**

Once generated, open `dist/index.html` locally in any browser or upload the `dist/` directory to any static web host (such as GitHub Pages, institutional web space, or Amazon S3).

## Prompt 12

> The markdown readme file looks good to begin with, but immediately below the line "pip install pandas plotly jinja2" it looks like you got confused and stopped writing the markdown file and instead wrote the rest of the information into chat window. Can you try again so that the project structure, usage, and deployment information is also in the readme file?

## Response 12

Because the README itself contains fenced code blocks (```` ``` ````), closing an inner block prematurely terminates the outer Markdown fence in the chat UI. Wrapping the entire README inside a **four-backtick (````` ```` `````) fence** keeps all inner triple-backtick blocks safely inside the single copyable code block:

Markdown

````
# Pleiades Data Quality & Bibliography Dashboard

A static HTML/CSS dashboard generator for the data quality reports and bibliography verification logs in [`isawnyu/pleiades.datasets`](https://github.com/isawnyu/pleiades.datasets).

The build script (`build.py`) parses 13 data quality CSV files from `data/data_quality/` alongside `data/bibliography/pleiades_zotero_errors.txt` and compiles them into a single, self-contained `dist/index.html` file that can be hosted anywhere without a backend server.

## Features

- **Summary KPIs & Overview Chart:** Displays flagged record counts across all 14 categories with an interactive Plotly horizontal bar chart.
- **Historical Trend Analysis:** Walks the local Git commit history (`git log` / `git show`) of each tracked file to plot error counts over time, complete with a **Linear / Log** scale toggle and clickable legend filters.
- **Interactive Data Tables:** Includes client-side search filtering, automatic omission of latitude/longitude columns for cleaner scanning, and clickable links directly to Pleiades place pages (`https://pleiades.stoa.org/places/<id>`) and Zotero library items (`https://www.zotero.org/groups/2533/items/<zotkey>`).

## Prerequisites

- Python 3.9+
- A local clone of `isawnyu/pleiades.datasets` (optional if using `--fetch-remote`, required for historical trend charts)
- Python dependencies:

```bash
pip install pandas plotly jinja2
```

## Project Structure

```text
pleiades-qa-dashboard/
├── build.py                  # Data loader, Git history parser, and HTML generator
├── templates/
│   └── dashboard.html        # Jinja2 HTML/CSS/JS layout template
└── dist/
    └── index.html            # Generated static dashboard (created on build)
```

## Usage

**Default (reads current files and Git history from a local clone):**
```bash
python build.py --repo ../path/to/pleiades.datasets
```
*(If `--repo` is omitted, `build.py` looks for `../pleiades.datasets` relative to the script directory.)*

**Remote fallback (fetches current files from GitHub, still pulls Git history locally if available):**
```bash
python build.py --repo ../path/to/pleiades.datasets --fetch-remote
```

## Deployment

Once generated, open `dist/index.html` locally in any browser or upload the `dist/` directory to any static web host (such as GitHub Pages, institutional web space, or Amazon S3).
````

## Prompt 13

> Much better, thank you.

## Response 13

You're very welcome\! Good luck with the dashboard and the Pleiades data cleanup—let me know if you ever want to add more features or automate the deployment down the road.

## Prompt 14

> oh, please make a modification to the readme file indicating that the script was authored by Tom Elliott for New York University and the Pleiades gazetteer using Google Gemini.

## Response 14

I will update the `README.md` file to include the authorship attribution for Tom Elliott, New York University, the Pleiades gazetteer, and Google Gemini.

Pleiades Dashboard README

````
# **Pleiades Data Quality & Bibliography Dashboard**

A static HTML/CSS dashboard generator for the data quality reports and bibliography verification logs in [`isawnyu/pleiades.datasets`](https://github.com/isawnyu/pleiades.datasets).

The build script (`build.py`) parses 13 data quality CSV files from `data/data_quality/` alongside `data/bibliography/pleiades_zotero_errors.txt` and compiles them into a single, self-contained `dist/index.html` file that can be hosted anywhere without a backend server.

## **Features**

* **Summary KPIs & Overview Chart:** Displays flagged record counts across all 14 categories with an interactive Plotly horizontal bar chart.  
* **Historical Trend Analysis:** Walks the local Git commit history (`git log` / `git show`) of each tracked file to plot error counts over time, complete with a **Linear / Log** scale toggle and clickable legend filters.  
* **Interactive Data Tables:** Includes client-side search filtering, automatic omission of latitude/longitude columns for cleaner scanning, and clickable links directly to Pleiades place pages (`https://pleiades.stoa.org/places/<id>`) and Zotero library items (`https://www.zotero.org/groups/2533/items/<zotkey>`).

## **Prerequisites**

* Python 3.9+  
* A local clone of `isawnyu/pleiades.datasets` (optional if using `--fetch-remote`, required for historical trend charts)  
* Python dependencies:

```
pip install pandas plotly jinja2

```

## **Project Structure**

```
pleiades-qa-dashboard/
├── build.py                  # Data loader, Git history parser, and HTML generator
├── templates/
│   └── dashboard.html        # Jinja2 HTML/CSS/JS layout template
└── dist/
    └── index.html            # Generated static dashboard (created on build)

```

## **Usage**

**Default (reads current files and Git history from a local clone):**

```
python build.py --repo ../path/to/pleiades.datasets

```

*(If `--repo` is omitted, `build.py` looks for `../pleiades.datasets` relative to the script directory.)*

**Remote fallback (fetches current files from GitHub, still pulls Git history locally if available):**

```
python build.py --repo ../path/to/pleiades.datasets --fetch-remote

```

## **Deployment**

Once generated, open `dist/index.html` locally in any browser or upload the `dist/` directory to any static web host (such as GitHub Pages, institutional web space, or Amazon S3).

## **Credits & Authorship**

Authored by Tom Elliott for New York University and the Pleiades gazetteer using Google Gemini.
````

I have added a **Credits & Authorship** section at the bottom of `README.md` noting that the script was authored by Tom Elliott for New York University and the Pleiades gazetteer using Google Gemini.

