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

## Credits & Authorship

Authored by Tom Elliott for New York University and the Pleiades gazetteer using Google Gemini.