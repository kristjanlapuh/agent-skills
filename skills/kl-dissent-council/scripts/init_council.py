#!/usr/bin/env python3
"""Initialize a read-only kl-dissent-council workspace under .audit/."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any


def slugify(text: str, max_len: int = 48) -> str:
    """Convert arbitrary UTF-8 topic text into a safe ASCII folder slug."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    if not slug:
        return "council"
    return slug[:max_len].strip("-") or "council"


def file_covers_dir(ignore_path: Path, audit_dir_name: str) -> bool:
    """Check whether a .gitignore or .dockerignore file ignores the audit directory."""
    if not ignore_path.is_file():
        return False
    target = audit_dir_name.strip().strip("/\\").lower()
    if not target:
        return False
    candidates = {target, f"/{target}", f"{target}/", f"/{target}/", f"**/{target}", f"**/{target}/"}
    for raw_line in ignore_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        cleaned = line.lower().rstrip("*")
        if line.lower() in candidates or cleaned.rstrip("/") in {target, f"/{target}", f"**/{target}"}:
            return True
    return False


def ensure_gitignore_entry(gitignore_path: Path, audit_dir_name: str) -> bool:
    """Append the audit directory to .gitignore if missing. Returns True when updated."""
    if file_covers_dir(gitignore_path, audit_dir_name):
        return False
    entry = f"{audit_dir_name.strip().strip('/\\')}/"
    if gitignore_path.is_file():
        existing = gitignore_path.read_text(encoding="utf-8", errors="replace")
        sep = "" if (not existing or existing.endswith("\n")) else "\n"
        gitignore_path.write_text(
            f"{existing}{sep}# Local audit/council outputs\n{entry}\n",
            encoding="utf-8",
        )
    else:
        gitignore_path.write_text(f"# Local audit/council outputs\n{entry}\n", encoding="utf-8")
    return True


def load_members(args: argparse.Namespace) -> list[dict[str, Any]]:
    """Load optional planned council members JSON from file or stdin."""
    raw: str | None = None
    if args.members_file:
        raw = Path(args.members_file).read_text(encoding="utf-8")
    elif args.stdin_members:
        raw = sys.stdin.read()
    if raw is None or not raw.strip():
        return []
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("Members JSON must be an array of objects with id/cluster/role/stance.")
    cleaned: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict) or not item.get("id"):
            raise ValueError("Each member entry must be an object containing a non-empty 'id'.")
        cleaned.append(
            {
                "id": str(item["id"]).strip(),
                "cluster": str(item.get("cluster", "")).strip(),
                "role": str(item.get("role", "")).strip(),
                "stance": str(item.get("stance", "")).strip(),
            }
        )
    return cleaned


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Initialize a kl-dissent-council directory and manifest.json (Python stdlib only)."
    )
    parser.add_argument("--topic", required=True, help="Concise council topic title.")
    parser.add_argument(
        "--depth",
        choices=("mini", "full"),
        default="full",
        help="Council depth: mini (6 members) or full (12 members). Default: full.",
    )
    parser.add_argument(
        "--jurisdiction",
        default="unspecified",
        help="Primary legal/regulatory jurisdiction (e.g. 'EU / <country>', 'US (<state>)', 'UK').",
    )
    parser.add_argument(
        "--mode",
        choices=("interactive", "autonomous"),
        default="interactive",
        help="Execution mode. Default: interactive.",
    )
    parser.add_argument("--repo-root", default=".", help="Project root directory. Default: current directory.")
    parser.add_argument("--audit-dir", default=".audit", help="Audit root relative to repo-root. Default: .audit.")
    parser.add_argument("--date", default=None, help="Override date prefix (YYYY-MM-DD).")
    parser.add_argument("--slug", default=None, help="Optional explicit folder slug.")
    parser.add_argument("--members-file", default=None, help="Path to JSON array of planned council members.")
    parser.add_argument("--stdin-members", action="store_true", help="Read planned council members JSON from stdin.")
    parser.add_argument(
        "--ensure-gitignore",
        action="store_true",
        help="Add the audit directory to <repo-root>/.gitignore if it is not already ignored.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Reuse an existing council directory instead of failing.",
    )
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    if not repo_root.is_dir():
        print(json.dumps({"error": f"repo-root does not exist: {repo_root}"}, ensure_ascii=False))
        return 1

    date_str = args.date or dt.date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):
        print(json.dumps({"error": f"Invalid --date format (expected YYYY-MM-DD): {date_str}"}, ensure_ascii=False))
        return 1

    audit_name = args.audit_dir.strip().strip("/\\")
    if not audit_name or ".." in Path(audit_name).parts:
        print(json.dumps({"error": f"Invalid --audit-dir: {args.audit_dir}"}, ensure_ascii=False))
        return 1

    try:
        members = load_members(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": f"Failed to load members JSON: {exc}"}, ensure_ascii=False))
        return 1

    expected_members = 6 if args.depth == "mini" else 12
    folder_slug = slugify(args.slug or args.topic)
    council_dir = repo_root / audit_name / f"council-{date_str}-{folder_slug}"
    reports_dir = council_dir / "reports"

    if council_dir.exists() and not args.force:
        print(
            json.dumps(
                {"error": f"Council directory already exists: {council_dir}. Use --force to reuse or pass --slug."},
                ensure_ascii=False,
            )
        )
        return 1

    reports_dir.mkdir(parents=True, exist_ok=True)

    gitignore_path = repo_root / ".gitignore"
    dockerignore_path = repo_root / ".dockerignore"
    gitignore_updated = False
    if args.ensure_gitignore:
        gitignore_updated = ensure_gitignore_entry(gitignore_path, audit_name)

    gitignore_covers = file_covers_dir(gitignore_path, audit_name)
    dockerignore_present = dockerignore_path.is_file()
    dockerignore_covers = file_covers_dir(dockerignore_path, audit_name) if dockerignore_present else None

    manifest = {
        "schema_version": 1,
        "skill": "kl-dissent-council",
        "topic": args.topic,
        "slug": folder_slug,
        "date": date_str,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "depth": args.depth,
        "expected_members": expected_members,
        "jurisdiction": args.jurisdiction,
        "mode": args.mode,
        "read_only_project": True,
        "audit_dir": audit_name,
        "gitignore_covers_audit": gitignore_covers,
        "dockerignore_present": dockerignore_present,
        "dockerignore_covers_audit": dockerignore_covers,
        "members": members,
    }
    manifest_path = council_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    result = {
        "council_dir": str(council_dir),
        "reports_dir": str(reports_dir),
        "manifest_path": str(manifest_path),
        "depth": args.depth,
        "expected_members": expected_members,
        "members_registered": len(members),
        "jurisdiction": args.jurisdiction,
        "mode": args.mode,
        "gitignore_covers_audit": gitignore_covers,
        "gitignore_updated": gitignore_updated,
        "dockerignore_present": dockerignore_present,
        "dockerignore_covers_audit": dockerignore_covers,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
