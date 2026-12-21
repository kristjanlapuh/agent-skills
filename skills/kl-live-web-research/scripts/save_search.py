#!/usr/bin/env python3
"""Save search queries, sources, findings, and summaries safely (UTF-8 + file/stdin support)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from session_lib import (
    atomic_write_text,
    configure_utf8,
    ensure_session,
    get_sessions_root,
    merge_sources,
    read_json,
    read_stdin_utf8,
    rename_session_slug,
    render_readme,
    sync_session_to_index,
    utc_iso,
    write_json,
)


def parse_source_spec(spec: str) -> dict[str, str]:
    parts = [p.strip() for p in spec.split("|")]
    title = parts[0] if len(parts) >= 1 else ""
    url = parts[1] if len(parts) >= 2 else ""
    note = parts[2] if len(parts) >= 3 else ""
    raw_file = parts[3] if len(parts) >= 4 else ""
    if not url and title.startswith(("http://", "https://")):
        url = title
    return {"title": title or url, "url": url, "note": note, "rawFile": raw_file}


def load_text_arg(inline: str | None, file_path: str | None) -> str | None:
    if file_path is not None:
        if file_path == "-":
            return read_stdin_utf8()
        return Path(file_path).expanduser().read_text(encoding="utf-8", errors="replace")
    return inline


def load_sources_file(path_str: str) -> list[dict[str, Any]]:
    raw = read_stdin_utf8() if path_str == "-" else Path(path_str).expanduser().read_text(encoding="utf-8", errors="replace")
    raw_stripped = raw.strip()
    if not raw_stripped:
        return []
    if raw_stripped.startswith("["):
        data = json.loads(raw_stripped)
        if not isinstance(data, list):
            raise SystemExit("--sources-file JSON must be a list of source objects.")
        return [s for s in data if isinstance(s, dict)]
    return [parse_source_spec(ln) for ln in raw_stripped.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def main() -> None:
    configure_utf8()
    parser = argparse.ArgumentParser(description="Save live research logs, sources, and summary.")
    parser.add_argument("--session", default=None, help="Existing or target session directory.")
    parser.add_argument("--conversation-id", default=None, help="Stable conversationId key.")
    parser.add_argument("--sessions-dir", default=None, help="Override sessions root (or RESEARCH_SESSIONS_DIR).")
    parser.add_argument("--title", default=None, help="Session title.")
    parser.add_argument("--rename-slug", action="store_true", help="Rename folder slug to match --title.")
    parser.add_argument("--model", default=None, help="Model name metadata.")
    parser.add_argument("--query", default=None, help="Search query executed.")
    parser.add_argument("--tool", default="search_web", help="Tool used for the query.")
    parser.add_argument("--source", action="append", default=[], help="Source spec: Title|URL|Note|raw/file.md")
    parser.add_argument("--sources-file", default=None, help="JSON list or pipe-delimited text file ('-' for stdin).")
    parser.add_argument("--findings", default=None, help="Inline findings text.")
    parser.add_argument("--findings-file", default=None, help="Path to UTF-8 findings file ('-' for stdin).")
    parser.add_argument("--summary", default=None, help="Inline summary text (prefer --summary-file for multi-line text).")
    parser.add_argument("--summary-file", default=None, help="Path to UTF-8 summary file ('-' for stdin).")
    parser.add_argument("--payload-file", default=None, help="Full JSON payload file ('-' for stdin).")
    parser.add_argument("--stdin", action="store_true", help="Read full JSON payload from UTF-8 stdin.")
    parser.add_argument("--json", action="store_true", help="Output JSON summary.")
    args = parser.parse_args()

    payload: dict[str, Any] = {}
    if args.stdin:
        payload = json.loads(read_stdin_utf8())
    elif args.payload_file:
        text = read_stdin_utf8() if args.payload_file == "-" else Path(args.payload_file).expanduser().read_text(encoding="utf-8", errors="replace")
        payload = json.loads(text)

    conv_id = args.conversation_id or payload.get("conversationId")
    session_arg = args.session or payload.get("session")
    sessions_dir = args.sessions_dir or payload.get("sessionsDir")
    title = args.title if args.title is not None else payload.get("title")
    rename_flag = args.rename_slug or bool(payload.get("renameSlug"))
    model = args.model or payload.get("model")
    query = args.query if args.query is not None else payload.get("query")
    tool = args.tool if args.tool != "search_web" else (payload.get("tool") or "search_web")

    findings = load_text_arg(args.findings, args.findings_file)
    if findings is None and "findings" in payload:
        findings = str(payload["findings"])

    summary = load_text_arg(args.summary, args.summary_file)
    if summary is None and "summary" in payload:
        summary = str(payload["summary"])

    incoming_sources: list[dict[str, Any]] = [parse_source_spec(s) for s in args.source]
    if args.sources_file:
        incoming_sources.extend(load_sources_file(args.sources_file))
    if isinstance(payload.get("sources"), list):
        for s in payload["sources"]:
            if isinstance(s, dict):
                incoming_sources.append(s)
            elif isinstance(s, str):
                incoming_sources.append(parse_source_spec(s))

    sessions_root = get_sessions_root(sessions_dir)
    session_dir, meta = ensure_session(
        sessions_root=sessions_root,
        conversation_id=conv_id,
        session_dir=session_arg,
        title=title,
        model=model,
        create=True,
    )

    if title and rename_flag:
        session_dir, meta = rename_session_slug(sessions_root, session_dir, title)
    elif title:
        meta["title"] = title.strip()

    if model:
        meta["model"] = model.strip()

    sources_path = session_dir / "sources.json"
    existing_sources = read_json(sources_path, [])
    if not isinstance(existing_sources, list):
        existing_sources = []
    merged_sources = merge_sources(existing_sources, incoming_sources) if incoming_sources else existing_sources
    if incoming_sources:
        write_json(sources_path, merged_sources)

    has_log_entry = bool(query or findings or incoming_sources)
    if has_log_entry:
        log_path = session_dir / "search-log.md"
        existing_log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else f"# Search Log: {meta['title']}\n\n"
        entry_lines = [
            f"## {utc_iso()} | `{tool}`",
            "",
        ]
        if query:
            entry_lines.append(f"**Query:** {query}")
            entry_lines.append("")
        if incoming_sources:
            entry_lines.append("**Sources:**")
            for s in incoming_sources:
                s_title = s.get("title") or s.get("url") or "Source"
                s_url = s.get("url") or ""
                s_note = s.get("note") or ""
                s_raw = str(s.get("rawFile") or "").replace("\\", "/")
                line = f"- [{s_title}]({s_url})" if s_url else f"- {s_title}"
                if s_raw:
                    line += f" ([raw](./{s_raw}))"
                if s_note:
                    line += f" - {s_note}"
                entry_lines.append(line)
            entry_lines.append("")
        if findings:
            entry_lines.append("**Findings:**")
            entry_lines.append("")
            entry_lines.append(findings.strip())
            entry_lines.append("")
        atomic_write_text(log_path, existing_log.rstrip() + "\n\n" + "\n".join(entry_lines))
        if query:
            meta["queryCount"] = int(meta.get("queryCount") or 0) + 1

    if summary is not None and summary.strip():
        atomic_write_text(session_dir / "summary.md", summary.strip() + "\n")

    meta["folderName"] = session_dir.name
    meta["sourceCount"] = len(merged_sources)
    meta["updatedAt"] = utc_iso()
    write_json(session_dir / "session.json", meta)
    render_readme(session_dir)
    sync_session_to_index(sessions_root, meta)

    result = {
        "ok": True,
        "conversationId": meta["conversationId"],
        "title": meta["title"],
        "sessionDir": str(session_dir),
        "readmePath": str(session_dir / "README.md"),
        "queryCount": meta["queryCount"],
        "sourceCount": meta["sourceCount"],
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Saved: {meta['title']} | queries={meta['queryCount']} | sources={meta['sourceCount']}")
        print(f"Folder: {session_dir}")


if __name__ == "__main__":
    main()
