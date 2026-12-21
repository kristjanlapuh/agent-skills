"""Safe, reversible piece-by-piece cleaner for kl-safe-disk-cleanup.

Defaults strictly to dry-run preview. Requires --execute to perform any
change, refuses protected and forbidden system paths, verifies canonical
duplicate copies exist before moving candidates, and writes a JSON rollback
manifest for quarantine moves.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import shutil
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from cleanup_lib import (
    IS_LINUX,
    IS_MACOS,
    IS_WINDOWS,
    atomic_write_json,
    configure_utf8_stdio,
    contains_protected_descendant,
    format_bytes,
    get_disk_usage,
    is_cloud_placeholder,
    is_forbidden_system_path,
    is_protected,
    normalize_path,
    safe_tree_size,
    sanitize_slug,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _timestamp_folder() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def _unique_dest(parent: Path, name: str) -> Path:
    candidate = parent / name
    if not candidate.exists():
        return candidate
    stem = Path(name).stem
    suffix = Path(name).suffix
    counter = 1
    while True:
        alt = parent / f"{stem}_{counter}{suffix}"
        if not alt.exists():
            return alt
        counter += 1


def _windows_send_to_recycle_bin(target: Path) -> None:
    """Move a path to the Windows Recycle Bin using SHFileOperationW."""
    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [
            ("hwnd", ctypes.c_void_p),
            ("wFunc", ctypes.c_uint),
            ("pFrom", ctypes.c_wchar_p),
            ("pTo", ctypes.c_wchar_p),
            ("fFlags", ctypes.c_ushort),
            ("fAnyOperationsAborted", ctypes.c_bool),
            ("hNameMappings", ctypes.c_void_p),
            ("lpszProgressTitle", ctypes.c_wchar_p),
        ]

    fo_delete = 0x0003
    fof_silent = 0x0004
    fof_noconfirmation = 0x0010
    fof_allowundo = 0x0040
    fof_noerrorui = 0x0400

    op = SHFILEOPSTRUCTW()
    op.wFunc = fo_delete
    op.pFrom = str(target) + "\0\0"
    op.pTo = None
    op.fFlags = fof_allowundo | fof_noconfirmation | fof_silent | fof_noerrorui

    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if result != 0 or op.fAnyOperationsAborted:
        raise OSError(f"SHFileOperationW failed with code {result} for {target}")


def _move_to_os_trash(target: Path) -> tuple[str, str]:
    """Send target to OS Recycle Bin / Trash. Returns (method, trash_path)."""
    if IS_WINDOWS:
        _windows_send_to_recycle_bin(target)
        return "recycle-bin", ""

    if IS_MACOS:
        trash_dir = Path.home() / ".Trash"
        trash_dir.mkdir(parents=True, exist_ok=True)
        dest = _unique_dest(trash_dir, target.name)
        shutil.move(str(target), str(dest))
        return "macos-trash", str(dest)

    if IS_LINUX:
        xdg_data = Path(
            os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))
        )
        files_dir = xdg_data / "Trash" / "files"
        info_dir = xdg_data / "Trash" / "info"
        files_dir.mkdir(parents=True, exist_ok=True)
        info_dir.mkdir(parents=True, exist_ok=True)
        dest = _unique_dest(files_dir, target.name)
        shutil.move(str(target), str(dest))
        encoded_path = urllib.parse.quote(str(target), safe="/")
        del_date = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        info_file = info_dir / f"{dest.name}.trashinfo"
        with open(info_file, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("[Trash Info]\n")
            handle.write(f"Path={encoded_path}\n")
            handle.write(f"DeletionDate={del_date}\n")
        return "xdg-trash", str(dest)

    raise RuntimeError(f"Trash mode is not supported on platform: {sys.platform}")


def _load_targets_from_args(args: argparse.Namespace) -> tuple[list[Path], list[dict]]:
    targets: list[Path] = []
    dup_groups: list[dict] = []

    if args.targets:
        targets.extend(normalize_path(t) for t in args.targets)

    if args.targets_file:
        tf = normalize_path(args.targets_file)
        with open(tf, "r", encoding="utf-8") as handle:
            for line in handle:
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    targets.append(normalize_path(stripped))

    if args.plan:
        plan_path = normalize_path(args.plan)
        with open(plan_path, "r", encoding="utf-8") as handle:
            plan = json.load(handle)
        if plan.get("kind") == "duplicates":
            dup_groups = plan.get("groups", [])
            for g in dup_groups:
                targets.extend(normalize_path(c) for c in g.get("candidates", []))
        else:
            targets.extend(normalize_path(t) for t in plan.get("targets", []))

    # Deduplicate preserving order.
    deduped: list[Path] = []
    seen: set[str] = set()
    for t in targets:
        key = os.path.normcase(str(t))
        if key not in seen:
            seen.add(key)
            deduped.append(t)
    return deduped, dup_groups


def _verify_duplicate_keeps(dup_groups: list[dict]) -> list[str]:
    """Return list of error strings for any group missing all kept copies."""
    errors: list[str] = []
    for idx, group in enumerate(dup_groups, start=1):
        keeps = [normalize_path(p) for p in group.get("keep", [])]
        if not keeps or not any(k.exists() for k in keeps):
            errors.append(
                f"Duplicate group {idx} (sha256={group.get('sha256', '')[:12]}): "
                f"no canonical kept copy exists on disk."
            )
    return errors


def _validate_target(target: Path, protected_roots: list[Path]) -> tuple[str, str]:
    """Return ('ok'|'skip'|'refuse', reason)."""
    if not target.exists() and not target.is_symlink():
        return "skip", "missing on disk"
    if target.is_symlink():
        return "refuse", "symlinks are not modified automatically"

    forbidden, reason = is_forbidden_system_path(target)
    if forbidden:
        return "refuse", f"forbidden system path: {reason}"

    if is_protected(target, protected_roots):
        return "refuse", "path is inside protected list"

    if target.is_dir() and contains_protected_descendant(target, protected_roots):
        return "refuse", "directory contains a protected descendant"

    if target.is_file() and is_cloud_placeholder(target):
        return "refuse", "cloud-only placeholder (manage inside cloud app)"

    return "ok", ""


def do_verify_protected(paths: list[str]) -> int:
    missing = 0
    print("# Protected Paths Verification")
    print("")
    for raw in paths:
        p = normalize_path(raw)
        if p.exists():
            print(f"- PASS: `{p}`")
        else:
            print(f"- FAIL (missing): `{p}`")
            missing += 1
    return 1 if missing else 0


def do_restore(manifest_path_str: str, execute: bool, force_overwrite: bool) -> int:
    manifest_path = normalize_path(manifest_path_str)
    if not manifest_path.exists():
        print(f"ERROR: manifest not found: {manifest_path}", file=sys.stderr)
        return 1

    with open(manifest_path, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)

    items = manifest.get("items", [])
    print(
        f"# Restore {'Execution' if execute else 'Dry-Run Preview'} "
        f"({len(items)} items from `{manifest_path}`)"
    )
    print("")

    restored = 0
    skipped = 0
    errors = 0

    for entry in items:
        if entry.get("mode") not in ("quarantine", "macos-trash", "xdg-trash"):
            print(f"- SKIP (not restorable from manifest): `{entry['original_path']}`")
            skipped += 1
            continue
        q_raw = entry.get("quarantine_path", "")
        if not q_raw:
            print(f"- SKIP (no recorded quarantine path): `{entry['original_path']}`")
            skipped += 1
            continue
        q_path = normalize_path(q_raw)
        orig_path = normalize_path(entry["original_path"])

        if not q_path.exists():
            print(f"- SKIP (missing in quarantine): `{q_path}`")
            skipped += 1
            continue

        if orig_path.exists() and not force_overwrite:
            print(
                f"- REFUSE (destination already exists; use --force-overwrite): `{orig_path}`"
            )
            errors += 1
            continue

        if not execute:
            print(f"- WOULD RESTORE: `{q_path}` -> `{orig_path}`")
            restored += 1
            continue

        try:
            orig_path.parent.mkdir(parents=True, exist_ok=True)
            if orig_path.exists() and force_overwrite:
                if orig_path.is_dir():
                    shutil.rmtree(orig_path)
                else:
                    orig_path.unlink()
            shutil.move(str(q_path), str(orig_path))
            print(f"- RESTORED: `{orig_path}`")
            restored += 1
        except OSError as exc:
            print(f"- ERROR restoring `{orig_path}`: {exc}", file=sys.stderr)
            errors += 1

    print("")
    print(
        f"Summary: {restored} {'restored' if execute else 'would restore'}, "
        f"{skipped} skipped, {errors} refused/errors."
    )
    return 1 if errors else 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Safe piece-by-piece cleaner with dry-run default and rollback manifests. "
            "Notice: Use strictly at your own risk; keep independent backups of irreplaceable files."
        )
    )
    parser.add_argument("--targets", nargs="*", default=[], help="Target files or folders.")
    parser.add_argument("--targets-file", default="", help="UTF-8 file with one target path per line.")
    parser.add_argument("--plan", default="", help="JSON plan generated by find_duplicates.py.")
    parser.add_argument("--restore", default="", help="Path to a quarantine manifest.json to restore.")
    parser.add_argument(
        "--verify-protected",
        nargs="*",
        default=[],
        help="Verify that all listed protected paths still exist on disk.",
    )
    parser.add_argument(
        "--protect",
        action="append",
        default=[],
        help="Protected path that must never be touched (repeatable).",
    )
    parser.add_argument(
        "--mode",
        choices=("quarantine", "trash", "permanent"),
        default="quarantine",
        help="Action mode when --execute is supplied (default: quarantine).",
    )
    parser.add_argument(
        "--quarantine-dir",
        default="",
        help="Custom quarantine folder path.",
    )
    parser.add_argument(
        "--label",
        default="cleanup",
        help="Short label for quarantine folder naming.",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually apply changes. Without this flag, runs strictly as dry-run.",
    )
    parser.add_argument(
        "--confirm-permanent",
        action="store_true",
        help="Explicit safeguard required together with --mode permanent --execute.",
    )
    parser.add_argument(
        "--force-overwrite",
        action="store_true",
        help="Allow --restore to overwrite an existing destination path.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configure_utf8_stdio()
    args = parse_args(argv)

    if args.verify_protected:
        return do_verify_protected(args.verify_protected)

    if args.restore:
        return do_restore(args.restore, args.execute, args.force_overwrite)

    if args.execute and args.mode == "permanent" and not args.confirm_permanent:
        print(
            "ERROR: --mode permanent --execute requires --confirm-permanent.",
            file=sys.stderr,
        )
        return 2

    targets, dup_groups = _load_targets_from_args(args)
    if not targets:
        print("No targets supplied. Provide --targets, --targets-file, or --plan.")
        return 1

    if dup_groups:
        keep_errors = _verify_duplicate_keeps(dup_groups)
        if keep_errors:
            for err in keep_errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 2

    protected_roots = [normalize_path(p) for p in args.protect]
    before_vol = get_disk_usage(targets[0])

    refused_count = 0
    skipped_count = 0
    eligible: list[tuple[Path, int, bool]] = []

    print(
        f"# Safe Clean {'Execution' if args.execute else 'Dry-Run Preview'} "
        f"(mode: `{args.mode}`)"
    )
    print(
        "Notice: Use strictly at your own risk. Always maintain independent backups of irreplaceable files."
    )
    print(
        f"- **Volume before:** {before_vol['free_human']} free ({before_vol['used_pct']}% used)"
    )
    print("")

    for target in targets:
        status, reason = _validate_target(target, protected_roots)
        if status == "skip":
            print(f"- SKIP ({reason}): `{target}`")
            skipped_count += 1
            continue
        if status == "refuse":
            print(f"- REFUSE ({reason}): `{target}`")
            refused_count += 1
            continue
        sz, _, cc, _ = safe_tree_size(target)
        if target.is_dir() and cc > 0:
            print(
                f"- REFUSE (directory contains {cc} cloud placeholder file(s)): `{target}`"
            )
            refused_count += 1
            continue
        eligible.append((target, sz, target.is_dir()))

    total_bytes = sum(item[1] for item in eligible)

    if not args.execute:
        for target, sz, is_dir in eligible:
            kind = "DIR" if is_dir else "FILE"
            print(f"- WOULD {args.mode.upper()} [{kind}] ({format_bytes(sz)}): `{target}`")
        print("")
        print(
            f"Dry-run summary: {len(eligible)} eligible ({format_bytes(total_bytes)}), "
            f"{skipped_count} skipped, {refused_count} refused. "
            "No files were modified."
        )
        return 1 if refused_count > 0 and not eligible else 0

    if not eligible:
        print("Nothing eligible to process. No files were modified.")
        return 1 if refused_count > 0 else 0

    label_slug = sanitize_slug(args.label)
    if args.quarantine_dir:
        q_dir = normalize_path(args.quarantine_dir)
    else:
        q_dir = normalize_path(
            Path.home()
            / ".kl-disk-cleanup-quarantine"
            / f"{_timestamp_folder()}_{label_slug}"
        )

    manifest_items: list[dict] = []
    processed_bytes = 0
    errors = 0

    for idx, (target, sz, is_dir) in enumerate(eligible, start=1):
        try:
            if args.mode == "quarantine":
                items_dir = q_dir / "items"
                items_dir.mkdir(parents=True, exist_ok=True)
                safe_name = f"{idx:03d}_{target.name}"
                dest = _unique_dest(items_dir, safe_name)
                shutil.move(str(target), str(dest))
                manifest_items.append(
                    {
                        "original_path": str(target),
                        "quarantine_path": str(dest),
                        "is_dir": is_dir,
                        "size_bytes": sz,
                        "mode": "quarantine",
                        "moved_at": _now_iso(),
                    }
                )
                print(f"- QUARANTINED ({format_bytes(sz)}): `{target}` -> `{dest}`")
            elif args.mode == "trash":
                method, trash_dest = _move_to_os_trash(target)
                manifest_items.append(
                    {
                        "original_path": str(target),
                        "quarantine_path": trash_dest,
                        "is_dir": is_dir,
                        "size_bytes": sz,
                        "mode": method,
                        "moved_at": _now_iso(),
                    }
                )
                print(f"- TRASHED [{method}] ({format_bytes(sz)}): `{target}`")
            else:
                if is_dir:
                    shutil.rmtree(target)
                else:
                    target.unlink()
                manifest_items.append(
                    {
                        "original_path": str(target),
                        "quarantine_path": "",
                        "is_dir": is_dir,
                        "size_bytes": sz,
                        "mode": "permanent",
                        "moved_at": _now_iso(),
                    }
                )
                print(f"- DELETED ({format_bytes(sz)}): `{target}`")
            processed_bytes += sz
        except OSError as exc:
            print(f"- ERROR processing `{target}`: {exc}", file=sys.stderr)
            errors += 1

    manifest_path = None
    if manifest_items and args.mode in ("quarantine", "trash"):
        manifest_path = q_dir / "manifest.json"
        atomic_write_json(
            manifest_path,
            {
                "schema": "kl-safe-disk-cleanup/manifest",
                "mode": args.mode,
                "label": label_slug,
                "created_at": _now_iso(),
                "total_bytes": processed_bytes,
                "items": manifest_items,
            },
        )

    after_vol = get_disk_usage(before_vol["path"])
    print("")
    print(
        f"Completed: {len(manifest_items)} processed ({format_bytes(processed_bytes)}), "
        f"{skipped_count} skipped, {refused_count} refused, {errors} errors."
    )
    print(
        f"- **Volume after:** {after_vol['free_human']} free ({after_vol['used_pct']}% used)"
    )
    if manifest_path:
        print(f"- **Rollback manifest:** `{manifest_path}`")
        if args.mode == "quarantine":
            print(
                f"  - Restore command: `python \"{Path(__file__).resolve()}\" "
                f"--restore \"{manifest_path}\" --execute`"
            )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
