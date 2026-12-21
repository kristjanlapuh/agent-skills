#!/usr/bin/env python3
"""Rebuild sessions/INDEX.md and .sessions_index.json cleanly from disk."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from session_lib import configure_utf8, get_sessions_root, rebuild_index


def main() -> None:
    configure_utf8()
    parser = argparse.ArgumentParser(description="Rebuild research sessions INDEX.md from session.json files.")
    parser.add_argument("--sessions-dir", default=None, help="Override sessions root (or RESEARCH_SESSIONS_DIR).")
    parser.add_argument("--prune-empty", action="store_true", help="Remove empty folders (0 queries, 0 sources, no raw/).")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args()

    sessions_root = get_sessions_root(args.sessions_dir)
    res = rebuild_index(sessions_root, prune_empty=args.prune_empty)
    res["sessionsDir"] = str(sessions_root)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"INDEX rebuilt ({sessions_root}): indexed={res['indexed']}, pruned_empty={res['pruned']}")


if __name__ == "__main__":
    main()
