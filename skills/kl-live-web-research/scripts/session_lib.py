#!/usr/bin/env python3
"""Core library for kl-live-web-research (stdlib only, UTF-8 safe, locked atomic index)."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import time
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional
from urllib.parse import urlparse, urlunparse

DEFAULT_TITLE = "New Research Session"
SUMMARY_PLACEHOLDER = "_Summary pending._"
LOCK_TIMEOUT_SECONDS = 15.0
LOCK_STALE_SECONDS = 30.0

DIACRITIC_MAP = str.maketrans(
    {
        "č": "c",
        "Č": "C",
        "š": "s",
        "Š": "S",
        "ž": "z",
        "Ž": "Z",
        "ć": "c",
        "Ć": "C",
        "đ": "d",
        "Đ": "D",
        "ß": "ss",
    }
)


def configure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def read_stdin_utf8() -> str:
    if hasattr(sys.stdin, "buffer"):
        return sys.stdin.buffer.read().decode("utf-8", errors="replace")
    return sys.stdin.read()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso(dt: Optional[datetime] = None) -> str:
    target = (dt or utc_now()).astimezone(timezone.utc).replace(microsecond=0)
    return target.isoformat().replace("+00:00", "Z")


def local_stamp(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")


def slugify(text: str, max_len: int = 56, fallback: str = "research") -> str:
    if not text:
        return fallback
    cleaned = text.translate(DIACRITIC_MAP)
    cleaned = unicodedata.normalize("NFKD", cleaned).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", cleaned).strip("-").lower()
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip("-")
    return cleaned or fallback


def short_id(conversation_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "", conversation_id or "")
    return (cleaned[:8] if cleaned else secrets.token_hex(4)).lower()


def normalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if not parsed.scheme:
        return raw
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse((parsed.scheme.lower(), netloc, path, "", parsed.query, ""))


def get_sessions_root(override: Optional[str] = None) -> Path:
    if override and override.strip():
        return Path(override).expanduser().resolve()
    env_dir = os.environ.get("RESEARCH_SESSIONS_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    return (Path.cwd() / "sessions").resolve()


def atomic_write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        delete=False,
        dir=str(target.parent),
        prefix=".tmp_",
    ) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)
    os.replace(str(tmp_path), str(target))


def read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, data: Any) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


@contextmanager
def index_lock(sessions_root: Path) -> Iterator[None]:
    sessions_root.mkdir(parents=True, exist_ok=True)
    lock_path = sessions_root / ".sessions_index.lock"
    deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
    fd: Optional[int] = None
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"{os.getpid()} {utc_iso()}\n".encode("utf-8"))
            break
        except FileExistsError:
            try:
                age = time.time() - lock_path.stat().st_mtime
                if age > LOCK_STALE_SECONDS:
                    lock_path.unlink(missing_ok=True)
                    continue
            except OSError:
                continue
            if time.monotonic() > deadline:
                raise TimeoutError(f"Timeout acquiring lock: {lock_path}")
            time.sleep(0.05)
    try:
        yield
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            pass


def _index_path(sessions_root: Path) -> Path:
    return sessions_root / ".sessions_index.json"


def _index_md_path(sessions_root: Path) -> Path:
    return sessions_root / "INDEX.md"


def load_index(sessions_root: Path) -> dict[str, dict[str, Any]]:
    data = read_json(_index_path(sessions_root), {})
    return data if isinstance(data, dict) else {}


def _render_index_md(sessions_root: Path, index_data: dict[str, dict[str, Any]]) -> None:
    items = list(index_data.values())
    items.sort(key=lambda x: (x.get("updatedAt") or x.get("createdAt") or "", x.get("folderName") or ""), reverse=True)
    lines = [
        "# Research Sessions",
        "",
        "Automatically maintained index of all research sessions (key: `conversationId`).",
        "",
        "| Date | Topic | Queries | Sources | Folder |",
        "|---|---|---:|---:|---|",
    ]
    for item in items:
        date_str = (item.get("createdAt") or "")[:10] or "-"
        title = str(item.get("title") or DEFAULT_TITLE).replace("|", "\\|")
        q_count = int(item.get("queryCount") or 0)
        s_count = int(item.get("sourceCount") or 0)
        folder = str(item.get("folderName") or "")
        link = f"[{folder}](./{folder}/README.md)" if folder else "-"
        lines.append(f"| {date_str} | {title} | {q_count} | {s_count} | {link} |")
    lines.append("")
    atomic_write_text(_index_md_path(sessions_root), "\n".join(lines))


def save_index(sessions_root: Path, index_data: dict[str, dict[str, Any]]) -> None:
    write_json(_index_path(sessions_root), index_data)
    _render_index_md(sessions_root, index_data)


def _find_folder_by_conversation(sessions_root: Path, conversation_id: str) -> Optional[Path]:
    index_data = load_index(sessions_root)
    entry = index_data.get(conversation_id)
    if isinstance(entry, dict) and entry.get("folderName"):
        candidate = sessions_root / entry["folderName"]
        if candidate.is_dir():
            return candidate
    if sessions_root.is_dir():
        for child in sessions_root.iterdir():
            if not child.is_dir():
                continue
            meta = read_json(child / "session.json", {})
            if isinstance(meta, dict) and meta.get("conversationId") == conversation_id:
                return child
    return None


def _build_folder_name(title: str, conversation_id: str, stamp: Optional[str] = None) -> str:
    ts = stamp or local_stamp()
    slug = slugify(title or "new-session", max_len=48, fallback="research")
    return f"{ts}_{slug}_{short_id(conversation_id)}"


def _load_or_init_summary(session_dir: Path) -> str:
    summary_path = session_dir / "summary.md"
    if summary_path.is_file():
        txt = summary_path.read_text(encoding="utf-8", errors="replace").strip()
        if txt:
            return txt
    return SUMMARY_PLACEHOLDER


def render_readme(session_dir: Path) -> None:
    meta = read_json(session_dir / "session.json", {})
    sources = read_json(session_dir / "sources.json", [])
    if not isinstance(sources, list):
        sources = []

    title = meta.get("title") or DEFAULT_TITLE
    summary = _load_or_init_summary(session_dir)
    created_at = meta.get("createdAt") or "-"
    updated_at = meta.get("updatedAt") or created_at
    conv_id = meta.get("conversationId") or "-"
    model = meta.get("model") or "-"
    q_count = int(meta.get("queryCount") or 0)
    s_count = len(sources)

    lines = [
        f"# {title}",
        "",
        f"- **ConversationId:** `{conv_id}`",
        f"- **Created:** `{created_at}`",
        f"- **Updated:** `{updated_at}`",
        f"- **Model:** `{model}`",
        f"- **Queries / Sources:** `{q_count}` / `{s_count}`",
        f"- **Search Log:** [search-log.md](./search-log.md)",
        "",
        "## Summary",
        "",
        summary,
        "",
        "## Sources",
        "",
    ]
    if not sources:
        lines.append("_No sources recorded yet._")
    else:
        for i, src in enumerate(sources, 1):
            s_title = src.get("title") or src.get("url") or f"Source {i}"
            s_url = src.get("url") or ""
            s_note = src.get("note") or ""
            raw_file = src.get("rawFile") or ""
            bullet = f"{i}. [{s_title}]({s_url})" if s_url else f"{i}. {s_title}"
            extras = []
            if raw_file:
                raw_norm = str(raw_file).replace("\\", "/")
                extras.append(f"[raw](./{raw_norm})")
            if s_note:
                extras.append(s_note)
            if extras:
                bullet += " - " + " | ".join(extras)
            lines.append(bullet)
    lines.append("")
    atomic_write_text(session_dir / "README.md", "\n".join(lines))


def sync_session_to_index(sessions_root: Path, meta: dict[str, Any]) -> None:
    conv_id = str(meta.get("conversationId") or "").strip()
    if not conv_id:
        return
    with index_lock(sessions_root):
        idx = load_index(sessions_root)
        folder_name = meta.get("folderName")
        stale_keys = [
            k for k, v in idx.items()
            if k != conv_id and isinstance(v, dict) and folder_name and v.get("folderName") == folder_name
        ]
        for k in stale_keys:
            del idx[k]
        idx[conv_id] = {
            "conversationId": conv_id,
            "title": meta.get("title") or DEFAULT_TITLE,
            "folderName": folder_name,
            "createdAt": meta.get("createdAt") or utc_iso(),
            "updatedAt": meta.get("updatedAt") or utc_iso(),
            "model": meta.get("model") or "",
            "queryCount": int(meta.get("queryCount") or 0),
            "sourceCount": int(meta.get("sourceCount") or 0),
        }
        save_index(sessions_root, idx)


def ensure_session(
    sessions_root: Path,
    conversation_id: Optional[str] = None,
    session_dir: Optional[str | Path] = None,
    title: Optional[str] = None,
    model: Optional[str] = None,
    create: bool = True,
) -> tuple[Path, dict[str, Any]]:
    """Resolve an existing session or (if create=True) initialize it cleanly.

    When create=False (lazy SessionStart mode), returns the planned path and
    metadata WITHOUT touching the filesystem.
    """
    sessions_root = sessions_root.resolve()
    target_dir: Optional[Path] = None
    existing_meta: dict[str, Any] = {}

    if session_dir:
        candidate = Path(session_dir).expanduser().resolve()
        if candidate.is_dir():
            target_dir = candidate
            existing_meta = read_json(candidate / "session.json", {})
        else:
            target_dir = candidate

    conv_id = (
        (conversation_id or "").strip()
        or (existing_meta.get("conversationId") if isinstance(existing_meta, dict) else "")
        or ""
    )

    if not target_dir and conv_id:
        found = _find_folder_by_conversation(sessions_root, conv_id)
        if found:
            target_dir = found
            existing_meta = read_json(found / "session.json", {})

    if not conv_id:
        conv_id = f"manual-{secrets.token_hex(4)}"

    if not target_dir:
        folder_name = _build_folder_name(title or "new-session", conv_id)
        target_dir = sessions_root / folder_name

    now = utc_iso()
    meta: dict[str, Any] = {
        "conversationId": conv_id,
        "title": (title or existing_meta.get("title") or DEFAULT_TITLE).strip(),
        "folderName": target_dir.name,
        "createdAt": existing_meta.get("createdAt") or now,
        "updatedAt": existing_meta.get("updatedAt") or now,
        "model": (model or existing_meta.get("model") or "").strip(),
        "queryCount": int(existing_meta.get("queryCount") or 0),
        "sourceCount": int(existing_meta.get("sourceCount") or 0),
    }

    if not create:
        return target_dir, meta

    target_dir.mkdir(parents=True, exist_ok=True)
    if not (target_dir / "session.json").is_file() or not existing_meta.get("conversationId"):
        write_json(target_dir / "session.json", meta)
    if not (target_dir / "sources.json").is_file():
        write_json(target_dir / "sources.json", [])
    if not (target_dir / "search-log.md").is_file():
        atomic_write_text(
            target_dir / "search-log.md",
            f"# Search Log: {meta['title']}\n\n",
        )
    if not (target_dir / "README.md").is_file():
        render_readme(target_dir)

    sync_session_to_index(sessions_root, meta)
    return target_dir, meta


def rename_session_slug(sessions_root: Path, session_dir: Path, new_title: str) -> tuple[Path, dict[str, Any]]:
    meta = read_json(session_dir / "session.json", {})
    conv_id = meta.get("conversationId") or f"manual-{secrets.token_hex(4)}"
    m = re.match(r"^(\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2})_", session_dir.name)
    stamp = m.group(1) if m else local_stamp()
    new_name = _build_folder_name(new_title, conv_id, stamp=stamp)
    new_dir = session_dir.parent / new_name

    if new_dir != session_dir and not new_dir.exists():
        old_name = session_dir.name
        session_dir.rename(new_dir)
        session_dir = new_dir
        with index_lock(sessions_root):
            idx = load_index(sessions_root)
            stale = [k for k, v in idx.items() if isinstance(v, dict) and v.get("folderName") == old_name]
            for k in stale:
                if k != conv_id:
                    del idx[k]
            save_index(sessions_root, idx)

    meta["title"] = new_title.strip()
    meta["folderName"] = session_dir.name
    meta["updatedAt"] = utc_iso()
    write_json(session_dir / "session.json", meta)
    render_readme(session_dir)
    sync_session_to_index(sessions_root, meta)
    return session_dir, meta


def merge_sources(existing: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> list[dict[str, Any]]:
    now = utc_iso()
    by_key: dict[str, dict[str, Any]] = {}
    order: list[str] = []

    for item in existing:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        key = normalize_url(url) or str(item.get("title") or "").strip().lower()
        if not key:
            continue
        by_key[key] = dict(item)
        order.append(key)

    for item in incoming:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        title = str(item.get("title") or "").strip()
        note = str(item.get("note") or "").strip()
        raw_file = str(item.get("rawFile") or "").strip().replace("\\", "/")
        key = normalize_url(url) or title.lower()
        if not key:
            continue
        if key in by_key:
            cur = by_key[key]
            if title and (not cur.get("title") or cur.get("title") == cur.get("url")):
                cur["title"] = title
            if note:
                cur_note = str(cur.get("note") or "").strip()
                if note not in cur_note:
                    cur["note"] = f"{cur_note}; {note}".strip("; ") if cur_note else note
            if raw_file:
                cur["rawFile"] = raw_file
            cur["lastSeenAt"] = now
        else:
            by_key[key] = {
                "url": url,
                "title": title or url,
                "note": note,
                "rawFile": raw_file,
                "firstSeenAt": now,
                "lastSeenAt": now,
            }
            order.append(key)

    return [by_key[k] for k in order]


def rebuild_index(sessions_root: Path, prune_empty: bool = False) -> dict[str, Any]:
    sessions_root = sessions_root.resolve()
    sessions_root.mkdir(parents=True, exist_ok=True)
    rebuilt: dict[str, dict[str, Any]] = {}
    pruned: list[str] = []

    with index_lock(sessions_root):
        for child in sorted(p for p in sessions_root.iterdir() if p.is_dir()):
            meta_path = child / "session.json"
            sources_path = child / "sources.json"
            raw_dir = child / "raw"
            summary_path = child / "summary.md"

            meta = read_json(meta_path, {}) if meta_path.is_file() else {}
            sources = read_json(sources_path, []) if sources_path.is_file() else []
            if not isinstance(sources, list):
                sources = []
            raw_files = [f for f in raw_dir.iterdir() if f.is_file()] if raw_dir.is_dir() else []
            has_summary = summary_path.is_file() and bool(summary_path.read_text(encoding="utf-8", errors="replace").strip())
            q_count = int(meta.get("queryCount") or 0) if isinstance(meta, dict) else 0
            s_count = len(sources)

            is_empty = q_count == 0 and s_count == 0 and not raw_files and not has_summary
            if prune_empty and is_empty:
                shutil.rmtree(child)
                pruned.append(child.name)
                continue

            if not meta_path.is_file() and is_empty:
                continue

            conv_id = str(meta.get("conversationId") or f"dir-{slugify(child.name, max_len=32)}")
            entry = {
                "conversationId": conv_id,
                "title": str(meta.get("title") or DEFAULT_TITLE),
                "folderName": child.name,
                "createdAt": str(meta.get("createdAt") or utc_iso()),
                "updatedAt": str(meta.get("updatedAt") or meta.get("createdAt") or utc_iso()),
                "model": str(meta.get("model") or ""),
                "queryCount": q_count,
                "sourceCount": s_count,
            }
            existing = rebuilt.get(conv_id)
            if existing is None or (entry["updatedAt"], entry["queryCount"], entry["sourceCount"]) >= (
                existing["updatedAt"], existing["queryCount"], existing["sourceCount"]
            ):
                rebuilt[conv_id] = entry

        save_index(sessions_root, rebuilt)

    return {"indexed": len(rebuilt), "pruned": len(pruned), "prunedFolders": pruned}
