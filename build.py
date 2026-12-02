from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import html
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.request

import jinja2
import pandas as pd
from platformdirs import user_cache_dir
import plotly.express as px

APP_NAME = "pleiades-qa-dashboard"
CACHE_SCHEMA_VERSION = 1

REPO_RAW_ROOT = "https://raw.githubusercontent.com/isawnyu/pleiades.datasets/main/data"
DATA_QUALITY_BASE_URL = f"{REPO_RAW_ROOT}/data_quality"
ZOTERO_ERRORS_URL = f"{REPO_RAW_ROOT}/bibliography/pleiades_zotero_errors.txt"
REFS_MISSING_ZOTERO_BASE_URL = f"{REPO_RAW_ROOT}/references_missing_zotero"
REFS_MISSING_ZOTERO_API_URL = "https://api.github.com/repos/isawnyu/pleiades.datasets/contents/data/references_missing_zotero"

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


@dataclass(frozen=True)
class PageNavItem:
    slug: str
    title: str
    href: str


NAV_PAGES: list[PageNavItem] = [
    PageNavItem(slug="quality", title="Data Quality Overview", href="index.html"),
    PageNavItem(
        slug="refs-missing-zotero",
        title="References Missing Zotero",
        href="references-missing-zotero.html",
    ),
]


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


def read_text_resource(
    repo_path: str, raw_url: str, repo_dir: Path, use_remote: bool
) -> str | None:
    """Read a UTF-8 text resource from GitHub or a local repository clone."""
    if use_remote:
        try:
            req = urllib.request.Request(
                raw_url, headers={"User-Agent": f"{APP_NAME}/1.0"}
            )
            with urllib.request.urlopen(req) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.URLError as exc:
            print(f"[WARN] Could not load {raw_url}: {exc}")
            return None

    local_path = repo_dir / repo_path
    try:
        return local_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"[WARN] Could not load {local_path}: {exc}")
        return None


def load_json_resource(
    repo_path: str, raw_url: str, repo_dir: Path, use_remote: bool
) -> Any:
    """Load and parse a JSON resource from GitHub or a local repository clone."""
    text = read_text_resource(repo_path, raw_url, repo_dir, use_remote)
    if text is None:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        print(f"[WARN] Invalid JSON in {repo_path}: {exc}")
        return None


def list_missing_zotero_detail_files(repo_dir: Path, use_remote: bool) -> list[str]:
    """Return sorted filenames of all per-work JSON files in data/references_missing_zotero."""
    if use_remote:
        try:
            req = urllib.request.Request(
                REFS_MISSING_ZOTERO_API_URL,
                headers={
                    "User-Agent": f"{APP_NAME}/1.0",
                    "Accept": "application/vnd.github+json",
                },
            )
            with urllib.request.urlopen(req) as resp:
                entries = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(entries, list):
                return sorted(
                    entry["name"]
                    for entry in entries
                    if isinstance(entry, dict)
                    and entry.get("type") == "file"
                    and str(entry.get("name", "")).endswith(".json")
                    and entry["name"] != "most_common_short_titles.json"
                )
        except (urllib.error.URLError, json.JSONDecodeError) as exc:
            print(f"[WARN] Could not list directory via GitHub API: {exc}")
            return ["re.json"]

    folder = repo_dir / "data" / "references_missing_zotero"
    if not folder.is_dir():
        print(f"[WARN] Directory not found: {folder}")
        return []
    return sorted(
        p.name
        for p in folder.glob("*.json")
        if p.name != "most_common_short_titles.json"
    )


def load_csv(
    spec: ReportSpec, repo_dir: Path, use_remote: bool = False
) -> pd.DataFrame:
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
    except (
        FileNotFoundError,
        OSError,
        urllib.error.URLError,
        pd.errors.EmptyDataError,
    ) as exc:
        print(f"[WARN] Could not load {spec.filename} from {source}: {exc}")
        return pd.DataFrame()


def load_zotero_errors(
    spec: ReportSpec, repo_dir: Path, use_remote: bool = False
) -> pd.DataFrame:
    """Parse pleiades_zotero_errors.txt into structured rows (error, zotkey, pid_count, pids)."""
    text = read_text_resource(spec.repo_path, spec.raw_url, repo_dir, use_remote)
    if text is None:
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
        df = df.sort_values(
            by=["pid_count", "zotkey"], ascending=[False, True]
        ).reset_index(drop=True)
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
    if kind == "json_map":
        try:
            parsed = json.loads(content)
            if isinstance(parsed, dict):
                return len(parsed)
            if isinstance(parsed, list):
                return len(parsed)
        except json.JSONDecodeError:
            return 0
        return 0
    reader = csv.reader(io.StringIO(content))
    rows = list(reader)
    return max(0, len(rows) - 1)  # Exclude CSV header


def get_history_cache_path(repo_dir: Path) -> Path:
    """Return the platform-appropriate cache file path for a given local repository."""
    cache_root = Path(user_cache_dir(APP_NAME))
    repo_hash = hashlib.sha256(str(repo_dir.resolve()).encode("utf-8")).hexdigest()[:16]
    return cache_root / f"git_history_{repo_hash}.json"


def load_history_cache(cache_path: Path, repo_dir: Path) -> dict[str, Any]:
    """Load cached git commit snapshots if valid for this repository."""
    if not cache_path.exists():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[WARN] Ignoring unreadable cache file {cache_path}: {exc}")
        return {}

    if (
        data.get("schema_version") != CACHE_SCHEMA_VERSION
        or data.get("repo_dir") != str(repo_dir.resolve())
        or not isinstance(data.get("reports"), dict)
    ):
        return {}
    return data


def save_history_cache(
    cache_path: Path,
    repo_dir: Path,
    head_commit: str,
    reports_cache: dict[str, dict[str, dict[str, Any]]],
) -> None:
    """Atomically write updated git history cache to the user cache directory."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "repo_dir": str(repo_dir.resolve()),
        "last_head": head_commit,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "reports": reports_cache,
    }
    tmp_path = cache_path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp_path.replace(cache_path)


def is_valid_ancestor(repo_dir: Path, old_commit: str, new_commit: str) -> bool:
    """Return True if old_commit exists and is an ancestor of new_commit."""
    if not old_commit:
        return False
    proc = subprocess.run(
        [
            "git",
            "-C",
            str(repo_dir),
            "merge-base",
            "--is-ancestor",
            old_commit,
            new_commit,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


def collect_git_history(
    repo_dir: Path, specs: list[ReportSpec], use_cache: bool = True
) -> pd.DataFrame:
    """Walk git log in a local clone to count records per report over time, using an incremental cache."""
    if not (repo_dir / ".git").exists():
        print(f"[INFO] Local git repo not found at {repo_dir}; skipping history chart.")
        return pd.DataFrame()

    head_proc = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if head_proc.returncode != 0:
        print(f"[WARN] Could not resolve HEAD in {repo_dir}; skipping history chart.")
        return pd.DataFrame()
    current_head = head_proc.stdout.strip()

    cache_path = get_history_cache_path(repo_dir)
    cached_data = load_history_cache(cache_path, repo_dir) if use_cache else {}
    last_head = cached_data.get("last_head", "")
    reports_cache: dict[str, dict[str, dict[str, Any]]] = cached_data.get("reports", {})

    # Verify cached commit history hasn't been rewritten (e.g., via rebase/force-pull)
    can_incremental = bool(last_head) and (
        last_head == current_head
        or is_valid_ancestor(repo_dir, last_head, current_head)
    )
    if not can_incremental:
        if last_head:
            print(
                "[INFO] Cached commit is not an ancestor of HEAD; rebuilding history cache."
            )
        reports_cache = {}
        last_head = ""

    missing_specs = [s for s in specs if s.repo_path not in reports_cache]
    new_snapshots_parsed = 0

    if last_head == current_head and not missing_specs:
        print(
            f"Git history cache is up to date at {current_head[:7]} ({cache_path}).",
            flush=True,
        )
    else:
        print(
            f"Scanning git history (HEAD={current_head[:7]}, "
            f"{len(missing_specs)} uncached path(s))...",
            flush=True,
        )

        for spec in specs:
            is_new_path = spec.repo_path not in reports_cache
            if last_head == current_head and not is_new_path:
                continue

            rev_range = (
                f"{last_head}..{current_head}"
                if (last_head and not is_new_path)
                else current_head
            )
            spec_cache = reports_cache.setdefault(spec.repo_path, {})

            log_proc = subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo_dir),
                    "log",
                    "--reverse",
                    "--format=%H|%cs",
                    rev_range,
                    "--",
                    spec.repo_path,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if log_proc.returncode != 0:
                print(
                    f"[WARN] git log failed for {spec.repo_path}: {log_proc.stderr.strip()}"
                )
                continue

            commits_by_date: dict[str, str] = {}
            for line in log_proc.stdout.splitlines():
                if "|" not in line:
                    continue
                commit_hash, commit_date = line.strip().split("|", 1)
                commits_by_date[commit_date] = commit_hash

            for commit_date, commit_hash in commits_by_date.items():
                show_proc = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(repo_dir),
                        "show",
                        f"{commit_hash}:{spec.repo_path}",
                    ],
                    capture_output=True,
                    text=True,
                    errors="replace",
                    check=False,
                )
                if show_proc.returncode != 0:
                    continue

                count = count_snapshot_records(show_proc.stdout, spec.kind)
                spec_cache[commit_date] = {
                    "count": count,
                    "commit": commit_hash[:7],
                }
                new_snapshots_parsed += 1

        if use_cache:
            save_history_cache(cache_path, repo_dir, current_head, reports_cache)
            print(
                f"Cached {new_snapshots_parsed} new snapshot(s) to {cache_path}.",
                flush=True,
            )

    history_rows: list[dict[str, Any]] = []
    for spec in specs:
        spec_cache = reports_cache.get(spec.repo_path, {})
        for commit_date, entry in spec_cache.items():
            history_rows.append(
                {
                    "date": commit_date,
                    "title": spec.title,
                    "count": entry["count"],
                    "commit": entry["commit"],
                }
            )

    if not history_rows:
        return pd.DataFrame()

    df = pd.DataFrame(history_rows)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values(["title", "date"]).reset_index(drop=True)


def compute_kpi_deltas(
    history_df: pd.DataFrame, report_sections: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Compute day-over-day signed change per report, reaching back to the prior commit date on quiet days."""
    results: dict[str, dict[str, Any]] = {
        r["title"]: {
            "delta": None,
            "latest_date": None,
            "prev_date": None,
            "gap_days": None,
        }
        for r in report_sections
    }
    if history_df.empty:
        return results

    for title, group in history_df.groupby("title", sort=False):
        daily = group.sort_values("date").drop_duplicates(subset=["date"], keep="last")
        latest_row = daily.iloc[-1]
        latest_date = latest_row["date"].date()

        if len(daily) >= 2:
            prev_row = daily.iloc[-2]
            prev_date = prev_row["date"].date()
            delta = int(latest_row["count"]) - int(prev_row["count"])
            gap_days = (latest_date - prev_date).days
            results[str(title)] = {
                "delta": delta,
                "latest_date": latest_date.isoformat(),
                "prev_date": prev_date.isoformat(),
                "gap_days": gap_days,
            }
        else:
            results[str(title)] = {
                "delta": None,
                "latest_date": latest_date.isoformat(),
                "prev_date": None,
                "gap_days": None,
            }

    return results


def format_delta(delta: int | None) -> str:
    """Format a signed integer delta (+N, -N, 0, or N/A if fewer than 2 snapshots exist)."""
    if delta is None:
        return "N/A"
    if delta == 0:
        return "0"
    return f"{delta:+d}"


def delta_direction(delta: int | None) -> str:
    """Return semantic trend direction key for CSS styling."""
    if delta is None:
        return "none"
    if delta < 0:
        return "down"  # Improvement: fewer QA issues
    if delta > 0:
        return "up"  # Regression: more QA issues
    return "flat"


def describe_delta_aria(
    delta: int | None, prev_date: str | None = None, gap_days: int | None = None
) -> str:
    """Build a plain-English screen-reader description of a KPI delta."""
    if delta is None:
        return "No prior commit data available for comparison"
    if delta < 0:
        change = f"Decreased by {abs(delta):,} issue{'s' if abs(delta) != 1 else ''}"
    elif delta > 0:
        change = f"Increased by {delta:,} issue{'s' if delta != 1 else ''}"
    else:
        change = "No change in issue count"

    if prev_date:
        if gap_days and gap_days > 1:
            return f"{change} compared to {prev_date} ({gap_days}-day gap)"
        return f"{change} compared to {prev_date}"
    return change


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
        font=dict(
            family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"
        ),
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
    return fig.to_html(
        full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False}
    )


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

    if col_lower == "puri" and text.startswith(("http://", "https://")):
        safe_url = html.escape(text, quote=True)
        short_label = text.replace(PLEIADES_PLACE_BASE, "")
        return f'<a href="{safe_url}" target="_blank" rel="noopener">{html.escape(short_label)}</a>'

    if text.startswith(("http://", "https://")):
        safe_url = html.escape(text, quote=True)
        return f'<a href="{safe_url}" target="_blank" rel="noopener">{safe_url}</a>'

    if col_lower in {"id", "pid", "place_id"} and text.isdigit():
        url = f"{PLEIADES_PLACE_BASE}{text}"
        return f'<a href="{url}" target="_blank" rel="noopener">{html.escape(text)}</a>'

    return html.escape(text)


def dataframe_to_html_table(
    df: pd.DataFrame, table_id: str, max_rows: int = MAX_TABLE_ROWS
) -> str:
    """Render a clean, deterministic HTML table with clickable Pleiades & Zotero links."""
    if df.empty:
        return '<p class="empty-msg">No records reported in this file.</p>'

    subset = df.head(max_rows)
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
        font=dict(
            family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"
        ),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=False),
    )
    return fig.to_html(
        full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False}
    )


def build_short_titles_chart(short_titles_df: pd.DataFrame, top_n: int = 25) -> str:
    """Build a horizontal bar chart of the top N unlinked short titles."""
    if short_titles_df.empty:
        return ""

    top_df = short_titles_df.head(top_n).sort_values("count", ascending=True)
    fig = px.bar(
        top_df,
        x="count",
        y="short_title",
        orientation="h",
        text="count",
        labels={"count": "Unlinked References", "short_title": ""},
    )
    fig.update_traces(
        marker_color="#1f4e79",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        margin=dict(l=10, r=60, t=10, b=30),
        height=max(420, len(top_df) * 24),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(
            family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"
        ),
        xaxis=dict(showgrid=True, gridcolor="#e5e7eb", zeroline=False),
        yaxis=dict(showgrid=False),
    )
    return fig.to_html(
        full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False}
    )


def build_work_datasets_chart(work_tabs: list[dict[str, Any]]) -> str:
    """Build a horizontal bar chart of extracted work counts annotated with their latest commit delta."""
    if not work_tabs:
        return ""

    sorted_works = sorted(work_tabs, key=lambda w: (w["count"], w["label"]))

    trend_labels = {
        "down": "Decreased since prior commit",
        "up": "Increased since prior commit",
        "flat": "Unchanged since prior commit",
        "none": "No prior commit history",
    }
    trend_colors = {
        "Decreased since prior commit": "#1d4ed8",
        "Increased since prior commit": "#b91c1c",
        "Unchanged since prior commit": "#2b5c8f",
        "No prior commit history": "#64748b",
    }

    rows: list[dict[str, Any]] = []
    for w in sorted_works:
        delta_disp = w.get("delta_display", "N/A")
        bar_label = (
            f"{w['count']:,} ({delta_disp})"
            if delta_disp != "N/A"
            else f"{w['count']:,}"
        )
        rows.append(
            {
                "work": w["label"],
                "count": w["count"],
                "bar_label": bar_label,
                "trend": trend_labels[w.get("delta_direction", "none")],
                "delta_display": delta_disp,
                "latest_date": w.get("latest_date") or "N/A",
                "prev_date": w.get("prev_date") or "N/A",
            }
        )

    chart_df = pd.DataFrame(rows)
    fig = px.bar(
        chart_df,
        x="count",
        y="work",
        color="trend",
        orientation="h",
        text="bar_label",
        color_discrete_map=trend_colors,
        custom_data=["delta_display", "latest_date", "prev_date"],
        labels={
            "count": "Unlinked Citations",
            "work": "",
            "trend": "Change Since Prior Commit",
        },
    )
    fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate=(
            "<b>%{y}</b><br>"
            "Current Citations: %{x:,}<br>"
            "Latest Change: %{customdata[0]}<br>"
            "Latest Commit: %{customdata[1]} (vs. %{customdata[2]})"
            "<extra></extra>"
        ),
    )
    max_count = max(w["count"] for w in sorted_works)
    fig.update_layout(
        margin=dict(l=10, r=95, t=10, b=40),
        height=max(360, len(sorted_works) * 28),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(
            family="system-ui, -apple-system, sans-serif", size=13, color="#1f2937"
        ),
        xaxis=dict(
            showgrid=True,
            gridcolor="#e5e7eb",
            zeroline=False,
            range=[0, max_count * 1.16 if max_count else 10],
        ),
        yaxis=dict(showgrid=False),
        legend=dict(orientation="h", yanchor="top", y=-0.10, xanchor="left", x=0),
    )
    return fig.to_html(
        full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False}
    )


def parse_short_titles_json(raw_data: Any) -> pd.DataFrame:
    """Parse most_common_short_titles.json (list of [short_title, count] pairs or dict)."""
    rows: list[dict[str, Any]] = []
    if isinstance(raw_data, list):
        for entry in raw_data:
            if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                rows.append({"short_title": str(entry[0]), "count": int(entry[1])})
            elif (
                isinstance(entry, dict) and "short_title" in entry and "count" in entry
            ):
                rows.append(
                    {
                        "short_title": str(entry["short_title"]),
                        "count": int(entry["count"]),
                    }
                )
    elif isinstance(raw_data, dict):
        for title, count in raw_data.items():
            rows.append({"short_title": str(title), "count": int(count)})

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    df = df.sort_values(
        by=["count", "short_title"], ascending=[False, True]
    ).reset_index(drop=True)
    total_refs = int(df["count"].sum())
    df["share"] = (df["count"] / total_refs * 100).map(lambda v: f"{v:.2f}%")
    df.insert(0, "rank", range(1, len(df) + 1))
    return df


def parse_reference_map_json(raw_data: Any) -> pd.DataFrame:
    """Parse a per-work reference JSON dict ({'pid:ref': {formatted_citation, bibliographic_uri, puri, ref_num}})."""
    if not isinstance(raw_data, dict):
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    for ref_key, item in raw_data.items():
        if not isinstance(item, dict):
            continue
        formatted = str(item.get("formatted_citation", "") or "").strip()
        bib_uri = str(item.get("bibliographic_uri", "") or "").strip()
        puri = str(item.get("puri", "") or "").strip()
        ref_num = str(item.get("ref_num", "") or "").strip()
        rows.append(
            {
                "key": str(ref_key),
                "puri": puri,
                "ref_num": ref_num,
                "formatted_citation": formatted,
                "bibliographic_uri": bib_uri,
            }
        )

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(
            by=["formatted_citation", "key"], ascending=[True, True]
        ).reset_index(drop=True)
    return df


def build_quality_page(
    env: jinja2.Environment,
    repo_dir: Path,
    use_remote: bool,
    use_cache: bool,
    generated_at: str,
) -> None:
    """Generate dist/index.html (Data Quality Overview)."""
    report_sections: list[dict[str, Any]] = []
    total_issues = 0
    source_label = "GitHub (remote)" if use_remote else f"local repo ({repo_dir})"

    for spec in REPORTS:
        print(f"Loading {spec.filename} from {source_label}...", flush=True)
        if spec.kind == "zotero_txt":
            df = load_zotero_errors(spec, repo_dir, use_remote=use_remote)
            total_affected_pids = int(df["pid_count"].sum()) if "pid_count" in df else 0
            extra_note = (
                f" ({len(df):,} broken Zotero keys across {total_affected_pids:,} place citations)"
                if not df.empty
                else ""
            )
        else:
            df = load_csv(spec, repo_dir, use_remote=use_remote)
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

    history_df = collect_git_history(repo_dir, REPORTS, use_cache=use_cache)
    kpi_deltas = compute_kpi_deltas(history_df, report_sections)

    total_known_deltas = [
        info["delta"] for info in kpi_deltas.values() if info["delta"] is not None
    ]
    total_delta: int | None = sum(total_known_deltas) if total_known_deltas else None

    print(
        "\nKPI Day-over-Day Change Summary (latest commit date vs. prior commit date):",
        flush=True,
    )
    print(f"  Total Issues: {total_issues:,} ({format_delta(total_delta)})", flush=True)
    for section in report_sections:
        info = kpi_deltas[section["title"]]
        delta = info["delta"]
        section["delta"] = delta
        section["delta_display"] = format_delta(delta)
        section["delta_direction"] = delta_direction(delta)
        section["delta_aria"] = describe_delta_aria(
            delta, info["prev_date"], info["gap_days"]
        )
        section["latest_date"] = info["latest_date"]
        section["prev_date"] = info["prev_date"]
        section["gap_days"] = info["gap_days"]

        if info["prev_date"]:
            gap_note = (
                f"{info['latest_date']} vs. {info['prev_date']}"
                if info["gap_days"] == 1
                else f"{info['latest_date']} vs. {info['prev_date']}, {info['gap_days']}d gap"
            )
            detail = f"{section['delta_display']} ({gap_note})"
        elif info["latest_date"]:
            detail = f"{section['delta_display']} (only commit: {info['latest_date']})"
        else:
            detail = section["delta_display"]

        print(f"  {section['title']}: {section['count']:,} [{detail}]", flush=True)
    print("", flush=True)

    history_chart_html = build_history_chart(history_df)

    template = env.get_template("dashboard.html")
    output_html = template.render(
        page_title="Pleiades Gazetteer Data Quality Dashboard",
        header_title="Pleiades Gazetteer — Data Quality Dashboard",
        active_nav="quality",
        nav_pages=NAV_PAGES,
        generated_at=generated_at,
        total_issues=total_issues,
        total_delta=total_delta,
        total_delta_display=format_delta(total_delta),
        total_delta_direction=delta_direction(total_delta),
        total_delta_aria=describe_delta_aria(total_delta),
        report_count=len(report_sections),
        overview_chart_html=overview_chart_html,
        history_chart_html=history_chart_html,
        reports=report_sections,
        max_table_rows=MAX_TABLE_ROWS,
    )

    out_path = DIST_DIR / "index.html"
    out_path.write_text(output_html, encoding="utf-8")
    print(
        f"Wrote {out_path.resolve()} ({total_issues:,} total flagged records).",
        flush=True,
    )


def slugify_short_title(title: str) -> str:
    """Normalize a canonical short title into the filename-stem convention used in references_missing_zotero."""
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug


def build_short_title_lookup(short_titles_df: pd.DataFrame) -> dict[str, str]:
    """Map normalized filename stems (e.g. 'aat-i', 'ptol') to exact strings from most_common_short_titles.json."""
    if short_titles_df.empty or "short_title" not in short_titles_df.columns:
        return {}
    lookup: dict[str, str] = {}
    for title in short_titles_df["short_title"]:
        canonical = str(title).strip()
        slug = slugify_short_title(canonical)
        if slug and slug not in lookup:
            lookup[slug] = canonical
    return lookup


def build_references_missing_zotero_page(
    env: jinja2.Environment,
    repo_dir: Path,
    use_remote: bool,
    use_cache: bool,
    generated_at: str,
) -> None:
    """Generate dist/references-missing-zotero.html from data/references_missing_zotero/*.json."""
    source_label = "GitHub (remote)" if use_remote else f"local repo ({repo_dir})"
    short_titles_path = "data/references_missing_zotero/most_common_short_titles.json"
    short_titles_url = f"{REFS_MISSING_ZOTERO_BASE_URL}/most_common_short_titles.json"

    print(f"Loading {short_titles_path} from {source_label}...", flush=True)
    raw_short_titles = load_json_resource(
        short_titles_path, short_titles_url, repo_dir, use_remote
    )
    short_titles_df = parse_short_titles_json(raw_short_titles)
    short_title_lookup = build_short_title_lookup(short_titles_df)
    detail_filenames = list_missing_zotero_detail_files(repo_dir, use_remote)
    print(
        f"Loading {len(detail_filenames)} short-title detail JSON file(s) from {source_label}...",
        flush=True,
    )

    work_tabs: list[dict[str, Any]] = []
    work_specs: list[ReportSpec] = []
    total_extracted_citations = 0

    for fname in detail_filenames:
        rel_path = f"data/references_missing_zotero/{fname}"
        raw_url = f"{REFS_MISSING_ZOTERO_BASE_URL}/{fname}"
        raw_work = load_json_resource(rel_path, raw_url, repo_dir, use_remote)
        df = parse_reference_map_json(raw_work)
        if df.empty:
            continue

        row_count = len(df)
        with_uri = int((df["bibliographic_uri"] != "").sum())
        missing_uri = row_count - with_uri
        total_extracted_citations += row_count

        stem = Path(fname).stem
        canonical_label = short_title_lookup.get(slugify_short_title(stem))
        if canonical_label:
            label = canonical_label
        else:
            first_cit = str(df.iloc[0]["formatted_citation"])
            label = stem.upper() if len(stem) <= 4 else stem.replace("-", " ").title()
            if first_cit:
                prefix = first_cit.split()[0].rstrip(",")
                if prefix.lower().startswith(stem.split("-")[0].lower()):
                    label = stem.replace("-", " ") if "-" in stem else prefix

        table_df = df[["puri", "ref_num", "formatted_citation", "bibliographic_uri"]]
        slug = f"work-{stem}"

        work_specs.append(
            ReportSpec(
                slug=slug,
                title=label,
                filename=fname,
                repo_path=rel_path,
                raw_url=raw_url,
                description="",
                kind="json_map",
            )
        )

        work_tabs.append(
            {
                "slug": slug,
                "label": label,
                "title": label,  # Matched by compute_kpi_deltas
                "tab_label": label,
                "filename": fname,
                "description": (
                    f"Unlinked citations for {fname} ({row_count:,} records: "
                    f"{with_uri:,} with bibliographic_uri, {missing_uri:,} without)."
                ),
                "count": row_count,
                "with_uri_count": with_uri,
                "missing_uri_count": missing_uri,
                "shown_count": min(row_count, MAX_TABLE_ROWS),
                "raw_url": raw_url,
                "table_html": dataframe_to_html_table(
                    table_df, f"table-{slug}", max_rows=MAX_TABLE_ROWS
                ),
            }
        )

    work_history_df = collect_git_history(repo_dir, work_specs, use_cache=use_cache)
    work_deltas = compute_kpi_deltas(work_history_df, work_tabs)

    for w in work_tabs:
        info = work_deltas[w["title"]]
        delta = info["delta"]
        w["delta"] = delta
        w["delta_display"] = format_delta(delta)
        w["delta_direction"] = delta_direction(delta)
        w["delta_aria"] = describe_delta_aria(
            delta, info["prev_date"], info["gap_days"]
        )
        w["latest_date"] = info["latest_date"]
        w["prev_date"] = info["prev_date"]
        w["gap_days"] = info["gap_days"]

    work_tabs.sort(key=lambda w: (-w["count"], w["filename"]))

    unique_short_titles = len(short_titles_df)
    work_datasets_chart_html = build_work_datasets_chart(work_tabs)

    report_tabs: list[dict[str, Any]] = [
        {
            "slug": "short-titles",
            "tab_label": "All Short Titles",
            "filename": "most_common_short_titles.json",
            "description": (
                "Ranked frequency table of all short titles across Pleiades bibliographic "
                "citations that currently lack a Zotero URI."
            ),
            "count": unique_short_titles,
            "shown_count": min(unique_short_titles, MAX_TABLE_ROWS),
            "raw_url": short_titles_url,
            "table_html": dataframe_to_html_table(
                short_titles_df, "table-short-titles", max_rows=MAX_TABLE_ROWS
            ),
        },
        *work_tabs,
    ]

    template = env.get_template("references_missing_zotero.html")
    output_html = template.render(
        page_title="Pleiades Gazetteer — References Missing Zotero",
        header_title="Pleiades Gazetteer — References Missing Zotero",
        active_nav="refs-missing-zotero",
        nav_pages=NAV_PAGES,
        generated_at=generated_at,
        extracted_works_count=len(work_tabs),
        work_tabs=work_tabs,
        work_datasets_chart_html=work_datasets_chart_html,
        reports=report_tabs,
        max_table_rows=MAX_TABLE_ROWS,
    )

    out_path = DIST_DIR / "references-missing-zotero.html"
    out_path.write_text(output_html, encoding="utf-8")
    print(
        f"Wrote {out_path.resolve()} ({unique_short_titles:,} short titles, "
        f"{len(work_tabs):,} work files / {total_extracted_citations:,} citations).",
        flush=True,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build static Pleiades Data Quality dashboard."
    )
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
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Ignore existing git history cache and rebuild from full git log",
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
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        autoescape=jinja2.select_autoescape(["html"]),
    )

    build_quality_page(
        env=env,
        repo_dir=repo_dir,
        use_remote=args.fetch_remote,
        use_cache=not args.no_cache,
        generated_at=generated_at,
    )
    build_references_missing_zotero_page(
        env=env,
        repo_dir=repo_dir,
        use_remote=args.fetch_remote,
        generated_at=generated_at,
        use_cache=not args.no_cache,
    )
    print("All pages built successfully.", flush=True)


if __name__ == "__main__":
    main()
