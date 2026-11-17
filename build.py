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