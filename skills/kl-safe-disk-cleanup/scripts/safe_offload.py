"""Resumable SHA256-verified archive offload helper for kl-safe-disk-cleanup.

Copies files to an external SSD, NAS, or mounted backup folder using temporary
.part files, verifies the destination SHA256 independently before renaming,
skips already-verified files on re-runs, and only deletes local sources when
both --execute and --delete-after-verify are explicitly supplied.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from cleanup_lib import (
    atomic_write_json,
    configure_utf8_stdio,
    format_bytes,
    get_disk_usage,
    is_cloud_placeholder,
    is_forbidden_system_path,
    is_protected,
    normalize_path,
    sha256_file,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def collect_offload_items(sources: list[Path]) -> tuple[list[dict], int]:
    """Return ordered file list (smallest-first) and skipped cloud count."""
    items: list[dict] = []
    skipped_cloud = 0
    seen: set[str] = set()

    for src in sources:
        if not src.exists():
            continue
        if src.is_file():
            if src.is_symlink():
                continue
            st = os.lstat(src)
            if is_cloud_placeholder(src, st):
                skipped_cloud += 1
                continue
            key = os.path.normcase(str(src))
            if key in seen:
                continue
            seen.add(key)
            items.append(
                {
                    "source": src,
                    "relpath": Path(src.name),
                    "size_bytes": int(st.st_size),
                }
            )
            continue

        base_name = src.name
        stack = [src]
        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as it:
                    for entry in it:
                        try:
                            if entry.is_symlink():
                                continue
                            epath = normalize_path(entry.path)
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(epath)
                            elif entry.is_file(follow_symlinks=False):
                                st = entry.stat(follow_symlinks=False)
                                if is_cloud_placeholder(epath, st):
                                    skipped_cloud += 1
                                    continue
                                key = os.path.normcase(str(epath))
                                if key in seen:
                                    continue
                                seen.add(key)
                                rel = Path(base_name) / epath.relative_to(src)
                                items.append(
                                    {
                                        "source": epath,
                                        "relpath": rel,
                                        "size_bytes": int(st.st_size),
                                    }
                                )
                        except OSError:
                            continue
            except OSError:
                continue

    items.sort(key=lambda x: (x["size_bytes"], str(x["relpath"])))
    return items, skipped_cloud


def copy_with_sha256(src: Path, part_dest: Path, chunk_size: int = 1024 * 1024) -> tuple[str, float]:
    """Copy src to part_dest while computing source SHA256. Returns (hash, MB/s)."""
    part_dest.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    copied = 0
    start = time.monotonic()
    with open(src, "rb") as fin, open(part_dest, "wb") as fout:
        while True:
            chunk = fin.read(chunk_size)
            if not chunk:
                break
            fout.write(chunk)
            digest.update(chunk)
            copied += len(chunk)
        fout.flush()
        os.fsync(fout.fileno())
    elapsed = max(0.001, time.monotonic() - start)
    mb_per_sec = (copied / (1024 * 1024)) / elapsed
    return digest.hexdigest(), mb_per_sec


def write_checksums_file(dest_root: Path, entries: list[dict]) -> Path:
    """Write standard SHA256SUMS.txt covering verified destination files."""
    checksums_path = dest_root / "SHA256SUMS.txt"
    tmp_path = dest_root / ".SHA256SUMS.txt.tmp"
    with open(tmp_path, "w", encoding="utf-8", newline="\n") as handle:
        for entry in sorted(entries, key=lambda e: e["relpath"]):
            posix_rel = entry["relpath"].replace("\\", "/")
            handle.write(f"{entry['sha256']}  {posix_rel}\n")
    os.replace(tmp_path, checksums_path)
    return checksums_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Resumable SHA256-verified archive offload tool (dry-run by default). "
            "Notice: Use strictly at your own risk; keep independent backups of irreplaceable files."
        )
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        required=True,
        help="Source files or directories to archive.",
    )
    parser.add_argument(
        "--dest",
        required=True,
        help="Destination archive folder (external SSD, NAS mount, etc.).",
    )
    parser.add_argument(
        "--protect",
        action="append",
        default=[],
        help="Protected source paths that must never be deleted locally (repeatable).",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Perform the copy and verification. Without this flag, runs dry-run preview.",
    )
    parser.add_argument(
        "--delete-after-verify",
        action="store_true",
        help="Remove each local source file only after destination SHA256 verification succeeds.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configure_utf8_stdio()
    args = parse_args(argv)
    sources = [normalize_path(s) for s in args.sources]
    dest_root = normalize_path(args.dest)
    protected_roots = [normalize_path(p) for p in args.protect]

    items, skipped_cloud = collect_offload_items(sources)
    total_bytes = sum(i["size_bytes"] for i in items)
    dest_vol = get_disk_usage(dest_root)

    print(
        f"# Safe Offload {'Execution' if args.execute else 'Dry-Run Preview'}"
    )
    print(
        "Notice: Use strictly at your own risk. Always maintain independent backups of irreplaceable files."
    )
    print(f"- **Destination:** `{dest_root}` ({dest_vol['free_human']} free)")
    print(f"- **Files discovered:** {len(items)} ({format_bytes(total_bytes)})")
    print(f"- **Cloud placeholders skipped:** {skipped_cloud}")
    print(
        f"- **Delete local after verify:** {'YES' if args.delete_after_verify else 'NO'}"
    )
    print("")

    if not items:
        print("No local files found to offload.")
        return 0

    if not args.execute:
        for item in items[:30]:
            print(
                f"- WOULD OFFLOAD ({format_bytes(item['size_bytes'])}): "
                f"`{item['source']}` -> `{dest_root / item['relpath']}`"
            )
        if len(items) > 30:
            print(f"- ... and {len(items) - 30} more files")
        if total_bytes > dest_vol["free_bytes"]:
            print("")
            print(
                f"WARNING: insufficient destination free space "
                f"({format_bytes(total_bytes)} needed, {dest_vol['free_human']} free).",
                file=sys.stderr,
            )
            return 2
        print("")
        print("Dry-run complete. No files were copied or deleted.")
        return 0

    if total_bytes > dest_vol["free_bytes"]:
        print(
            f"ERROR: insufficient destination free space "
            f"({format_bytes(total_bytes)} needed, {dest_vol['free_human']} free).",
            file=sys.stderr,
        )
        return 2

    dest_root.mkdir(parents=True, exist_ok=True)
    manifest_entries: list[dict] = []
    copied_count = 0
    skipped_verified = 0
    deleted_count = 0
    errors = 0

    for item in items:
        src: Path = item["source"]
        rel: Path = item["relpath"]
        final_dest = dest_root / rel
        part_dest = Path(str(final_dest) + ".part")
        size_bytes = item["size_bytes"]

        try:
            verified_hash = ""
            status = "copied"
            speed = 0.0

            if final_dest.exists() and final_dest.is_file():
                if final_dest.stat().st_size == size_bytes:
                    src_hash = sha256_file(src)
                    dst_hash = sha256_file(final_dest)
                    if src_hash == dst_hash:
                        verified_hash = dst_hash
                        status = "already-verified"
                        skipped_verified += 1
                        print(f"- SKIP (verified match): `{rel}`")

            if not verified_hash:
                src_hash, speed = copy_with_sha256(src, part_dest)
                # Independently re-read destination .part to verify integrity.
                dst_hash = sha256_file(part_dest)
                if src_hash != dst_hash:
                    part_dest.unlink(missing_ok=True)
                    raise IOError(
                        f"SHA256 mismatch for {rel}: src={src_hash} dst={dst_hash}"
                    )
                os.replace(part_dest, final_dest)
                verified_hash = dst_hash
                copied_count += 1
                print(
                    f"- VERIFIED ({format_bytes(size_bytes)}, {speed:.1f} MB/s): `{rel}`"
                )

            deleted_local = False
            if args.delete_after_verify:
                forbidden, reason = is_forbidden_system_path(src)
                if forbidden:
                    print(f"  - KEEP LOCAL (forbidden system path: {reason}): `{src}`")
                elif is_protected(src, protected_roots):
                    print(f"  - KEEP LOCAL (protected path): `{src}`")
                else:
                    src.unlink()
                    deleted_local = True
                    deleted_count += 1
                    print(f"  - REMOVED LOCAL (after verify): `{src}`")

            manifest_entries.append(
                {
                    "source_path": str(src),
                    "relpath": str(rel),
                    "dest_path": str(final_dest),
                    "size_bytes": size_bytes,
                    "sha256": verified_hash,
                    "status": status,
                    "deleted_local": deleted_local,
                    "verified_at": _now_iso(),
                }
            )
        except (OSError, ValueError) as exc:
            print(f"- ERROR offloading `{src}`: {exc}", file=sys.stderr)
            errors += 1

    checksums_path = write_checksums_file(dest_root, manifest_entries)
    manifest_path = dest_root / "offload_manifest.json"
    atomic_write_json(
        manifest_path,
        {
            "schema": "kl-safe-disk-cleanup/offload",
            "created_at": _now_iso(),
            "dest_root": str(dest_root),
            "delete_after_verify": bool(args.delete_after_verify),
            "copied_count": copied_count,
            "skipped_verified_count": skipped_verified,
            "deleted_local_count": deleted_count,
            "error_count": errors,
            "items": manifest_entries,
        },
    )

    print("")
    print(
        f"Summary: {copied_count} copied+verified, {skipped_verified} already verified, "
        f"{deleted_count} local removed, {errors} errors."
    )
    print(f"- **Checksums:** `{checksums_path}`")
    print(f"- **Manifest:** `{manifest_path}`")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
