#!/usr/bin/env python3
"""Scan log files, text outputs, and read-only SQLite DBs for leaked canary strings."""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

DEFAULT_PATTERN = r"CANARY_[A-Z0-9_-]{4,}"
SQLITE_MAGIC = b"SQLite format 3\x00"
SQLITE_EXTS = {".db", ".sqlite", ".sqlite3"}
MAX_SNIPPET = 140


def is_sqlite_file(path: Path) -> bool:
    if path.suffix.lower() in SQLITE_EXTS:
        return True
    try:
        with path.open("rb") as fh:
            return fh.read(16) == SQLITE_MAGIC
    except OSError:
        return False


def is_probably_binary(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            chunk = fh.read(2048)
        return b"\x00" in chunk
    except OSError:
        return True


def compact_snippet(text: str, start: int, end: int) -> str:
    """Return a short context window around the match without dumping giant lines."""
    single = re.sub(r"\s+", " ", text).strip()
    if len(single) <= MAX_SNIPPET:
        return single
    pad = max(20, (MAX_SNIPPET - (end - start)) // 2)
    s = max(0, start - pad)
    e = min(len(text), end + pad)
    snippet = re.sub(r"\s+", " ", text[s:e]).strip()
    prefix = "..." if s > 0 else ""
    suffix = "..." if e < len(text) else ""
    return f"{prefix}{snippet}{suffix}"


def find_matches(text: str, exact_canaries: list[str], regex: re.Pattern[str] | None) -> list[tuple[str, int, int]]:
    hits: list[tuple[str, int, int]] = []
    for c in exact_canaries:
        idx = text.find(c)
        if idx != -1:
            hits.append((c, idx, idx + len(c)))
    if regex is not None:
        for m in regex.finditer(text):
            hits.append((m.group(0), m.start(), m.end()))
    return hits


def scan_sqlite(db_path: Path, exact_canaries: list[str], regex: re.Pattern[str] | None) -> tuple[list[dict[str, Any]], str | None]:
    leaks: list[dict[str, Any]] = []
    uri = db_path.resolve().as_uri() + "?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as exc:
        return leaks, str(exc)

    try:
        cur = conn.cursor()
        tables = [
            row[0]
            for row in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        for table in tables:
            quoted_table = '"' + table.replace('"', '""') + '"'
            try:
                cols = [row[1] for row in cur.execute(f"PRAGMA table_info({quoted_table})").fetchall()]
                if not cols:
                    continue
                col_expr = ", ".join('"' + c.replace('"', '""') + '"' for c in cols)
                for row_idx, row in enumerate(cur.execute(f"SELECT {col_expr} FROM {quoted_table}"), start=1):
                    for col_name, val in zip(cols, row):
                        if val is None:
                            continue
                        if isinstance(val, bytes):
                            text = val.decode("utf-8", errors="ignore")
                        else:
                            text = str(val)
                        for canary, start, end in find_matches(text, exact_canaries, regex):
                            leaks.append(
                                {
                                    "source": str(db_path),
                                    "kind": "sqlite",
                                    "location": f"{table}.{col_name}#row{row_idx}",
                                    "canary": canary,
                                    "snippet": compact_snippet(text, start, end),
                                }
                            )
            except sqlite3.Error:
                continue
    finally:
        conn.close()
    return leaks, None


def scan_text_file(file_path: Path, exact_canaries: list[str], regex: re.Pattern[str] | None) -> list[dict[str, Any]]:
    leaks: list[dict[str, Any]] = []
    try:
        with file_path.open("r", encoding="utf-8", errors="replace") as fh:
            for line_no, line in enumerate(fh, start=1):
                for canary, start, end in find_matches(line, exact_canaries, regex):
                    leaks.append(
                        {
                            "source": str(file_path),
                            "kind": "file",
                            "location": f"line:{line_no}",
                            "canary": canary,
                            "snippet": compact_snippet(line, start, end),
                        }
                    )
    except OSError:
        pass
    return leaks


def collect_files(paths: list[str]) -> list[Path]:
    collected: list[Path] = []
    seen: set[Path] = set()
    for raw in paths:
        p = Path(raw).resolve()
        if p.is_file():
            if p not in seen:
                seen.add(p)
                collected.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child not in seen:
                    seen.add(child)
                    collected.append(child)
    return collected


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Canary Leak Scan",
        "",
        f"- **Files scanned:** `{report['files_scanned']}` | **SQLite DBs scanned:** `{report['sqlite_dbs_scanned']}` | "
        f"**Binary skipped:** `{report['binary_skipped']}`",
        f"- **Total leaks:** **{report['total_leaks']}** | **Clean:** `{report['clean']}`",
    ]
    if report["sqlite_errors"]:
        lines.append(f"- **SQLite open errors:** `{len(report['sqlite_errors'])}`")
    lines.append("")
    if not report["leaks"]:
        lines.append("No canary strings detected.")
    else:
        lines.append("| Kind | Canary | Source | Location | Snippet |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for leak in report["leaks"]:
            snip = leak["snippet"].replace("|", "\\|")
            lines.append(
                f"| `{leak['kind']}` | `{leak['canary']}` | `{Path(leak['source']).name}` | `{leak['location']}` | `{snip}` |"
            )
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scan text logs, outputs, and read-only SQLite databases for leaked canary strings (Python stdlib only)."
    )
    parser.add_argument("--paths", nargs="+", required=True, help="One or more files or directories to scan.")
    parser.add_argument("--canary", action="append", default=[], help="Exact canary string to search (repeatable).")
    parser.add_argument("--canaries-file", default=None, help="Optional UTF-8 file with one exact canary per line.")
    parser.add_argument(
        "--pattern",
        default=None,
        help=f"Optional regex pattern. If no --canary/--canaries-file is given, defaults to '{DEFAULT_PATTERN}'.",
    )
    parser.add_argument("--format", choices=("json", "markdown"), default="json", help="Output format. Default: json.")
    parser.add_argument("--fail-on-leak", action="store_true", help="Exit with status 2 if any canary leak is found.")
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args()

    exact_canaries = [c for c in args.canary if c]
    if args.canaries_file:
        for line in Path(args.canaries_file).read_text(encoding="utf-8", errors="replace").splitlines():
            val = line.strip()
            if val and not val.startswith("#"):
                exact_canaries.append(val)

    regex_pattern: str | None = args.pattern
    if regex_pattern is None and not exact_canaries:
        regex_pattern = DEFAULT_PATTERN

    compiled_regex: re.Pattern[str] | None = None
    if regex_pattern is not None:
        try:
            compiled_regex = re.compile(regex_pattern)
        except re.error as exc:
            print(json.dumps({"error": f"Invalid regex --pattern: {exc}"}, ensure_ascii=False))
            return 1

    files = collect_files(args.paths)
    leaks: list[dict[str, Any]] = []
    sqlite_errors: list[dict[str, str]] = []
    files_scanned = 0
    sqlite_scanned = 0
    binary_skipped = 0

    for fp in files:
        if is_sqlite_file(fp):
            sqlite_scanned += 1
            db_leaks, err = scan_sqlite(fp, exact_canaries, compiled_regex)
            leaks.extend(db_leaks)
            if err:
                sqlite_errors.append({"source": str(fp), "error": err})
        elif is_probably_binary(fp):
            binary_skipped += 1
        else:
            files_scanned += 1
            leaks.extend(scan_text_file(fp, exact_canaries, compiled_regex))

    report = {
        "schema_version": 1,
        "skill": "kl-red-blue-audit",
        "files_scanned": files_scanned,
        "sqlite_dbs_scanned": sqlite_scanned,
        "binary_skipped": binary_skipped,
        "sqlite_errors": sqlite_errors,
        "total_leaks": len(leaks),
        "clean": len(leaks) == 0,
        "leaks": leaks,
    }

    if args.format == "markdown":
        print(render_markdown(report))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))

    if args.fail_on_leak and leaks:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
