"""Read-only SHA256 exact duplicate scanner for kl-safe-disk-cleanup.

Uses a three-stage filter (exact byte size -> partial head/tail hash -> full
streaming SHA256). Safely skips symlinks, forbidden system paths, and cloud
placeholders. Guarantees at least one canonical (or protected) copy is kept
in every duplicate group.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from pathlib import Path

from cleanup_lib import (
    actual_disk_bytes,
    atomic_write_json,
    configure_utf8_stdio,
    format_bytes,
    is_cloud_placeholder,
    is_forbidden_system_path,
    is_protected,
    normalize_path,
    partial_hash_file,
    sha256_file,
)


def _sort_key(item: dict, strategy: str) -> tuple:
    if strategy == "newest":
        return (-item["mtime"], item["path"])
    if strategy == "shortest-path":
        return (len(item["path"]), item["path"])
    # Default: oldest
    return (item["mtime"], item["path"])


def collect_files(
    roots: list[Path],
    min_size_bytes: int,
) -> tuple[dict[int, list[dict]], int]:
    """Walk roots and group candidate files by exact byte size."""
    by_size: dict[int, list[dict]] = defaultdict(list)
    seen_paths: set[str] = set()
    skipped_cloud = 0

    for root in roots:
        if not root.exists():
            continue
        if root.is_file():
            try:
                if root.is_symlink():
                    continue
                st = os.lstat(root)
                if is_cloud_placeholder(root, st):
                    skipped_cloud += 1
                    continue
                key = os.path.normcase(str(normalize_path(root)))
                if key in seen_paths:
                    continue
                seen_paths.add(key)
                if st.st_size >= min_size_bytes:
                    by_size[int(st.st_size)].append(
                        {
                            "path": str(normalize_path(root)),
                            "size_bytes": int(st.st_size),
                            "disk_bytes": actual_disk_bytes(root, st),
                            "mtime": float(st.st_mtime),
                        }
                    )
            except OSError:
                continue
            continue

        stack = [root]
        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as it:
                    for entry in it:
                        try:
                            if entry.is_symlink():
                                continue
                            epath = Path(entry.path)
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(epath)
                            elif entry.is_file(follow_symlinks=False):
                                st = entry.stat(follow_symlinks=False)
                                if is_cloud_placeholder(epath, st):
                                    skipped_cloud += 1
                                    continue
                                if st.st_size < min_size_bytes:
                                    continue
                                norm = normalize_path(epath)
                                key = os.path.normcase(str(norm))
                                if key in seen_paths:
                                    continue
                                seen_paths.add(key)
                                by_size[int(st.st_size)].append(
                                    {
                                        "path": str(norm),
                                        "size_bytes": int(st.st_size),
                                        "disk_bytes": actual_disk_bytes(epath, st),
                                        "mtime": float(st.st_mtime),
                                    }
                                )
                        except OSError:
                            continue
            except OSError:
                continue

    return by_size, skipped_cloud


def find_duplicate_groups(
    by_size: dict[int, list[dict]],
    protected_roots: list[Path],
    keep_strategy: str,
) -> list[dict]:
    """Verify exact SHA256 duplicates and select safe keep/candidate sets."""
    groups: list[dict] = []

    for size_bytes, items in sorted(by_size.items(), key=lambda kv: kv[0], reverse=True):
        if len(items) < 2:
            continue

        by_partial: dict[str, list[dict]] = defaultdict(list)
        for item in items:
            try:
                ph = partial_hash_file(Path(item["path"]))
                by_partial[ph].append(item)
            except (OSError, ValueError):
                continue

        for p_items in by_partial.values():
            if len(p_items) < 2:
                continue

            by_sha: dict[str, list[dict]] = defaultdict(list)
            for item in p_items:
                try:
                    digest = sha256_file(Path(item["path"]))
                    by_sha[digest].append(item)
                except (OSError, ValueError):
                    continue

            for digest, dup_items in by_sha.items():
                if len(dup_items) < 2:
                    continue

                protected_copies: list[dict] = []
                mutable_copies: list[dict] = []
                for item in dup_items:
                    p = Path(item["path"])
                    forbidden, _ = is_forbidden_system_path(p)
                    if forbidden or is_protected(p, protected_roots):
                        protected_copies.append(item)
                    else:
                        mutable_copies.append(item)

                if protected_copies:
                    kept = sorted(protected_copies, key=lambda x: _sort_key(x, keep_strategy))
                    candidates = sorted(mutable_copies, key=lambda x: _sort_key(x, keep_strategy))
                else:
                    ordered = sorted(mutable_copies, key=lambda x: _sort_key(x, keep_strategy))
                    kept = [ordered[0]]
                    candidates = ordered[1:]

                # Non-negotiable invariant: never mark every copy for removal.
                assert len(kept) >= 1, "Duplicate group must retain at least one copy"

                if not candidates:
                    continue

                recoverable = sum(c["disk_bytes"] for c in candidates)
                groups.append(
                    {
                        "sha256": digest,
                        "size_bytes": size_bytes,
                        "size_human": format_bytes(size_bytes),
                        "keep": [k["path"] for k in kept],
                        "candidates": [c["path"] for c in candidates],
                        "recoverable_bytes": recoverable,
                        "recoverable_human": format_bytes(recoverable),
                    }
                )

    groups.sort(key=lambda g: g["recoverable_bytes"], reverse=True)
    return groups


def render_summary(plan: dict) -> str:
    lines = [
        "# Exact Duplicate Scan Report (Read-Only)",
        "",
        f"- **Roots scanned:** {', '.join(f'`{r}`' for r in plan['roots'])}",
        f"- **Minimum file size:** {plan['min_size_mb']} MB",
        f"- **Keep strategy:** `{plan['keep_strategy']}`",
        f"- **Cloud placeholders skipped:** {plan['skipped_cloud_files']}",
        f"- **Duplicate groups with removable copies:** {len(plan['groups'])}",
        f"- **Total recoverable space:** **{plan['total_recoverable_human']}** ({len(plan['targets'])} candidate files)",
        "",
    ]

    if not plan["groups"]:
        lines.append("No bit-identical duplicate files found above the threshold.")
        return "\n".join(lines) + "\n"

    for idx, group in enumerate(plan["groups"], start=1):
        lines.append(
            f"## Group {idx} - {group['size_human']} each (recoverable: {group['recoverable_human']})"
        )
        lines.append(f"- **SHA256:** `{group['sha256']}`")
        for kp in group["keep"]:
            lines.append(f"- **KEEP:** `{kp}`")
        for cp in group["candidates"]:
            lines.append(f"- **CANDIDATE:** `{cp}`")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Find bit-exact SHA256 duplicates without touching any files."
    )
    parser.add_argument(
        "--roots",
        nargs="+",
        required=True,
        help="One or more directories (or files) to scan for duplicates.",
    )
    parser.add_argument(
        "--min-size-mb",
        type=float,
        default=10.0,
        help="Minimum file size in MB (default: 10.0).",
    )
    parser.add_argument(
        "--protect",
        action="append",
        default=[],
        help="Protected path that must always be kept (repeatable).",
    )
    parser.add_argument(
        "--keep-strategy",
        choices=("oldest", "newest", "shortest-path"),
        default="oldest",
        help="How to choose the canonical copy when no copy is protected.",
    )
    parser.add_argument(
        "--plan-out",
        default="",
        help="Optional path to save JSON cleanup plan for safe_clean.py --plan.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configure_utf8_stdio()
    args = parse_args(argv)
    roots = [normalize_path(r) for r in args.roots]
    protected_roots = [normalize_path(p) for p in args.protect]
    min_size_bytes = int(max(0.0, args.min_size_mb) * 1024 * 1024)

    by_size, skipped_cloud = collect_files(roots, min_size_bytes)
    groups = find_duplicate_groups(by_size, protected_roots, args.keep_strategy)
    targets = [cp for g in groups for cp in g["candidates"]]
    total_recoverable = sum(g["recoverable_bytes"] for g in groups)

    plan = {
        "schema": "kl-safe-disk-cleanup/plan",
        "kind": "duplicates",
        "read_only": True,
        "roots": [str(r) for r in roots],
        "protected_roots": [str(p) for p in protected_roots],
        "min_size_mb": args.min_size_mb,
        "keep_strategy": args.keep_strategy,
        "skipped_cloud_files": skipped_cloud,
        "total_recoverable_bytes": total_recoverable,
        "total_recoverable_human": format_bytes(total_recoverable),
        "groups": groups,
        "targets": targets,
    }

    if args.plan_out:
        atomic_write_json(normalize_path(args.plan_out), plan)

    print(render_summary(plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
