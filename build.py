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