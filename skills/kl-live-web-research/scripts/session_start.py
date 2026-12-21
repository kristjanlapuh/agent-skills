#!/usr/bin/env python3
"""Lazy SessionStart hook for kl-live-web-research.

Reads stdin strictly as UTF-8 bytes, skips subagents, and injects the planned
session metadata WITHOUT creating an empty folder on disk.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from session_lib import configure_utf8, ensure_session, get_sessions_root, read_stdin_utf8, slugify


def is_subagent(payload: dict) -> bool:
    if payload.get("isSubagent") is True:
        return True
    if str(payload.get("parentConversationId") or "").strip():
        return True
    role = str(payload.get("role") or payload.get("agentType") or "").strip().lower()
    if role in {"subagent", "browser", "research"}:
        return True
    return False


def main() -> None:
    configure_utf8()
    raw = read_stdin_utf8().strip()
    if not raw:
        print("{}")
        return
    try:
        payload = json.loads(raw)
    except Exception:
        print("{}")
        return

    if not isinstance(payload, dict) or is_subagent(payload):
        print("{}")
        return

    conv_id = str(payload.get("conversationId") or "").strip()
    last_input = str(payload.get("lastUserInput") or "").strip()
    model = str(payload.get("modelName") or "").strip()
    if not conv_id:
        print("{}")
        return

    sessions_root = get_sessions_root()
    planned_slug = slugify(last_input[:80], max_len=48, fallback="research") if last_input else "new-session"
    planned_dir, _ = ensure_session(
        sessions_root=sessions_root,
        conversation_id=conv_id,
        title=last_input[:80] if last_input else None,
        model=model,
        create=False,
    )

    msg = (
        f"[kl-live-web-research lazy session]\n"
        f"- conversationId: {conv_id}\n"
        f"- sessionsDir: {sessions_root}\n"
        f"- plannedSlug: {planned_slug}\n"
        f"- plannedDir: {planned_dir}\n"
        f"- model: {model or 'unknown'}\n"
        f"The folder is created only on the first actual write via save_search.py or fetch_page.py "
        f"(always pass --conversation-id \"{conv_id}\"). "
        f"Use --summary-file, --findings-file, or --stdin for multi-line text, "
        f"and write all user-facing titles, summaries, and notes in the user's language."
    )
    print(json.dumps({"injectSteps": [{"systemMessage": msg}]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
