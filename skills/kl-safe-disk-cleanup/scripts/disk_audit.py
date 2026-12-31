"""Read-only cross-platform disk auditor for kl-safe-disk-cleanup.

Measures actual local bytes on disk, explicitly skips cloud placeholders
(OneDrive Files On-Demand, iCloud Drive stubs, sparse evicted files), groups
known safe caches and rebuildable developer folders, and checks system-level
space consumers without modifying anything.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from pathlib import Path

from cleanup_lib import (
    IS_LINUX,
    IS_MACOS,
    IS_WINDOWS,
    actual_disk_bytes,
    atomic_write_json,
    configure_utf8_stdio,
    format_bytes,
    get_disk_usage,
    is_cloud_placeholder,
    is_protected,
    normalize_path,
    safe_tree_size,
)

INCOMPLETE_EXTENSIONS = {".crdownload", ".part", ".download"}
INSTALLER_EXTENSIONS = {".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".appimage"}
REBUILDABLE_DEV_DIRS = {
    "node_modules",
    ".venv",
    "venv",
    "target",
    ".next",
    "__pycache__",
}
SKIP_WALK_DIRS = {
    "$recycle.bin",
    "system volume information",
    ".spotlight-v100",
    ".fseventsd",
    ".trash",
    ".trashes",
}


def get_tier1_targets() -> list[dict[str, str]]:
    """Return OS-appropriate known safe cache, log, and temp targets."""
    home = Path.home()
    targets: list[dict[str, str]] = [
        {"name": "npm cache (~/.npm)", "path": str(home / ".npm"), "note": "Rebuildable package cache"},
        {"name": "pip cache (~/.cache/pip)", "path": str(home / ".cache" / "pip"), "note": "Rebuildable Python package cache"},
        {"name": "uv cache (~/.cache/uv)", "path": str(home / ".cache" / "uv"), "note": "Rebuildable Python package cache"},
        {"name": "Go build cache", "path": str(home / ".cache" / "go-build"), "note": "Rebuildable compiler cache"},
        {"name": "Puppeteer browsers", "path": str(home / ".cache" / "puppeteer"), "note": "Re-downloadable headless browsers"},
        {"name": "Playwright browsers", "path": str(home / ".cache" / "ms-playwright"), "note": "Re-downloadable headless browsers"},
        {"name": "Cargo registry cache", "path": str(home / ".cargo" / "registry" / "cache"), "note": "Rebuildable Rust crate cache"},
        {"name": "Gemini / Antigravity temp (~/.gemini/tmp)", "path": str(home / ".gemini" / "tmp"), "note": "Temporary scratch files"},
    ]

    if IS_WINDOWS:
        local_app = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        targets.extend(
            [
                {"name": "Windows user temp", "path": str(local_app / "Temp"), "note": "Temporary installer and app files"},
                {"name": "OneDrive logs only", "path": str(local_app / "Microsoft" / "OneDrive" / "logs"), "note": "Logs only; settings/ and ListSync/ are excluded"},
                {"name": "npm cache (AppData)", "path": str(local_app / "npm-cache"), "note": "Rebuildable package cache"},
                {"name": "pip cache (AppData)", "path": str(local_app / "pip" / "Cache"), "note": "Rebuildable Python package cache"},
                {"name": "uv cache (AppData)", "path": str(local_app / "uv" / "cache"), "note": "Rebuildable Python package cache"},
                {"name": "Playwright browsers (AppData)", "path": str(local_app / "ms-playwright"), "note": "Re-downloadable headless browsers"},
                {"name": "Chrome on-device AI model", "path": str(local_app / "Google" / "Chrome" / "User Data" / "OptGuideOnDeviceModel"), "note": "Optional browser model cache"},
                {"name": "Stremio cache", "path": str(local_app / "Stremio" / "stremio-cache"), "note": "Streaming media cache (app remains installed)"},
                {"name": "Crash dumps", "path": str(local_app / "CrashDumps"), "note": "Old application crash dumps"},
            ]
        )
    elif IS_MACOS:
        targets.extend(
            [
                {"name": "User caches (~/Library/Caches)", "path": str(home / "Library" / "Caches"), "note": "Application caches (review before bulk delete)"},
                {"name": "User logs (~/Library/Logs)", "path": str(home / "Library" / "Logs"), "note": "Diagnostic and app logs"},
                {"name": "Homebrew cache", "path": str(home / "Library" / "Caches" / "Homebrew"), "note": "Downloaded formula archives"},
                {"name": "Xcode DerivedData", "path": str(home / "Library" / "Developer" / "Xcode" / "DerivedData"), "note": "Rebuildable Xcode build artifacts"},
                {"name": "Chrome on-device AI model", "path": str(home / "Library" / "Application Support" / "Google" / "Chrome" / "OptGuideOnDeviceModel"), "note": "Optional browser model cache"},
            ]
        )
    elif IS_LINUX:
        targets.extend(
            [
                {"name": "XDG user cache (~/.cache)", "path": str(home / ".cache"), "note": "General app caches (review subdirectories before cleaning)"},
                {"name": "User Trash files", "path": str(home / ".local" / "share" / "Trash" / "files"), "note": "Previously trashed files"},
            ]
        )

    return targets


def check_tier1(protected_roots: list[Path]) -> list[dict]:
    """Measure existing Tier 1 targets while deduplicating resolved paths."""
    seen: set[str] = set()
    results: list[dict] = []
    for item in get_tier1_targets():
        target = normalize_path(item["path"])
        key = os.path.normcase(str(target))
        if key in seen:
            continue
        seen.add(key)
        if not target.exists():
            continue
        if is_protected(target, protected_roots):
            continue
        local_bytes, file_count, cloud_count, cloud_logical = safe_tree_size(target)
        if local_bytes == 0 and file_count == 0:
            continue
        results.append(
            {
                "name": item["name"],
                "path": str(target),
                "note": item["note"],
                "bytes": local_bytes,
                "size_human": format_bytes(local_bytes),
                "file_count": file_count,
                "cloud_placeholder_count": cloud_count,
                "cloud_placeholder_logical_bytes": cloud_logical,
            }
        )
    results.sort(key=lambda r: r["bytes"], reverse=True)
    return results


def check_tier4_system_hints() -> list[dict[str, str]]:
    """Read-only inspection of OS-level space consumers requiring manual toggles."""
    hints: list[dict[str, str]] = []
    home = Path.home()
    if IS_WINDOWS:
        drive_root = Path(os.environ.get("SystemDrive", "C:") + "\\")
        hiber = drive_root / "hiberfil.sys"
        try:
            if hiber.exists():
                sz = hiber.stat().st_size
                hints.append(
                    {
                        "feature": "Windows hibernation (hiberfil.sys)",
                        "size_human": format_bytes(sz),
                        "path": str(hiber),
                        "hint": "Review only if you do not use Hibernate; requires elevated command: powercfg /h off",
                    }
                )
        except OSError:
            pass
        local_app = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        docker_wsl = local_app / "Docker" / "wsl"
        if docker_wsl.exists():
            sz, _, _, _ = safe_tree_size(docker_wsl)
            hints.append(
                {
                    "feature": "Docker Desktop WSL disks",
                    "size_human": format_bytes(sz),
                    "path": str(docker_wsl),
                    "hint": "Prune unused images/volumes in Docker or unregister unused WSL distros manually",
                }
            )
    elif IS_MACOS:
        docker_dir = home / "Library" / "Containers" / "com.docker.docker"
        if docker_dir.exists():
            sz, _, _, _ = safe_tree_size(docker_dir)
            hints.append(
                {
                    "feature": "Docker Desktop container data",
                    "size_human": format_bytes(sz),
                    "path": str(docker_dir),
                    "hint": "Review unused images/volumes via Docker Desktop before pruning",
                }
            )
        hints.append(
            {
                "feature": "Time Machine local snapshots",
                "size_human": "manual check",
                "path": "/",
                "hint": "Run read-only command: tmutil listlocalsnapshots /",
            }
        )
    elif IS_LINUX:
        hints.append(
            {
                "feature": "Systemd journal logs",
                "size_human": "manual check",
                "path": "/var/log/journal",
                "hint": "Run read-only command: journalctl --disk-usage",
            }
        )
        apt_cache = Path("/var/cache/apt/archives")
        if apt_cache.exists():
            sz, _, _, _ = safe_tree_size(apt_cache)
            hints.append(
                {
                    "feature": "APT package cache",
                    "size_human": format_bytes(sz),
                    "path": str(apt_cache),
                    "hint": "Clean with package manager: sudo apt clean",
                }
            )
        hints.append(
            {
                "feature": "Flatpak / Snap caches",
                "size_human": "manual check",
                "path": "/var/lib/snapd",
                "hint": "Inspect unused runtimes via: flatpak uninstall --unused or snap list --all",
            }
        )
    return hints


def scan_tree(
    scan_root: Path,
    max_depth: int,
    min_large_bytes: int,
    protected_roots: list[Path],
    top_n: int,
) -> dict:
    """Walk scan_root once (read-only), collecting sizes, Tier 2 targets, and telemetry."""
    dir_sizes: dict[Path, int] = defaultdict(int)
    large_files: list[dict] = []
    dev_dirs: list[dict] = []
    installers: list[dict] = []
    incomplete_downloads: list[dict] = []

    downloads_dir = normalize_path(Path.home() / "Downloads")
    cloud_count = 0
    cloud_logical = 0
    total_local_bytes = 0
    total_local_files = 0
    unreadable_dirs = 0

    def add_dir_bytes(file_parent: Path, size: int) -> None:
        if size <= 0:
            return
        try:
            rel = file_parent.relative_to(scan_root)
        except ValueError:
            return
        depth = len(rel.parts)
        cur = file_parent
        while depth >= 0:
            if depth <= max_depth and depth > 0:
                dir_sizes[cur] += size
            if depth == 0:
                break
            cur = cur.parent
            depth -= 1

    stack: list[tuple[Path, int]] = [(scan_root, 0)]
    while stack:
        current, depth = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_symlink():
                            continue
                        epath = Path(entry.path)
                        name_lower = entry.name.lower()
                        if entry.is_dir(follow_symlinks=False):
                            if name_lower in SKIP_WALK_DIRS:
                                continue
                            if is_protected(epath, protected_roots):
                                continue
                            if name_lower in REBUILDABLE_DEV_DIRS:
                                sz, fc, cc, cl = safe_tree_size(epath)
                                total_local_bytes += sz
                                total_local_files += fc
                                cloud_count += cc
                                cloud_logical += cl
                                add_dir_bytes(current, sz)
                                if sz > 0:
                                    dev_dirs.append(
                                        {
                                            "path": str(epath),
                                            "kind": name_lower,
                                            "bytes": sz,
                                            "size_human": format_bytes(sz),
                                            "file_count": fc,
                                        }
                                    )
                                # Do not descend inside matched dev artifact folders.
                                continue
                            stack.append((epath, depth + 1))
                        elif entry.is_file(follow_symlinks=False):
                            st = entry.stat(follow_symlinks=False)
                            if is_cloud_placeholder(epath, st):
                                cloud_count += 1
                                cloud_logical += max(0, int(st.st_size))
                                continue
                            alloc = actual_disk_bytes(epath, st)
                            total_local_bytes += alloc
                            total_local_files += 1
                            add_dir_bytes(current, alloc)

                            if alloc >= min_large_bytes:
                                large_files.append(
                                    {
                                        "path": str(epath),
                                        "bytes": alloc,
                                        "size_human": format_bytes(alloc),
                                    }
                                )

                            if is_protected(epath, protected_roots):
                                continue

                            ext = epath.suffix.lower()
                            in_downloads = is_protected(epath, [downloads_dir])
                            if in_downloads and ext in INCOMPLETE_EXTENSIONS:
                                incomplete_downloads.append(
                                    {
                                        "path": str(epath),
                                        "bytes": alloc,
                                        "size_human": format_bytes(alloc),
                                    }
                                )
                            elif in_downloads and ext in INSTALLER_EXTENSIONS:
                                installers.append(
                                    {
                                        "path": str(epath),
                                        "bytes": alloc,
                                        "size_human": format_bytes(alloc),
                                    }
                                )
                    except OSError:
                        continue
        except OSError:
            unreadable_dirs += 1
            continue

    top_dirs = [
        {"path": str(p), "bytes": b, "size_human": format_bytes(b)}
        for p, b in sorted(dir_sizes.items(), key=lambda kv: kv[1], reverse=True)[:top_n]
    ]
    large_files.sort(key=lambda r: r["bytes"], reverse=True)
    dev_dirs.sort(key=lambda r: r["bytes"], reverse=True)
    installers.sort(key=lambda r: r["bytes"], reverse=True)
    incomplete_downloads.sort(key=lambda r: r["bytes"], reverse=True)

    return {
        "scanned_local_bytes": total_local_bytes,
        "scanned_local_human": format_bytes(total_local_bytes),
        "scanned_local_files": total_local_files,
        "cloud_placeholder_count": cloud_count,
        "cloud_placeholder_logical_bytes": cloud_logical,
        "cloud_placeholder_logical_human": format_bytes(cloud_logical),
        "unreadable_dirs": unreadable_dirs,
        "top_directories": top_dirs,
        "large_files": large_files[:top_n],
        "tier2": {
            "dev_directories": dev_dirs[:50],
            "dev_directories_total_bytes": sum(d["bytes"] for d in dev_dirs),
            "dev_directories_total_human": format_bytes(sum(d["bytes"] for d in dev_dirs)),
            "installers": installers,
            "installers_total_bytes": sum(d["bytes"] for d in installers),
            "installers_total_human": format_bytes(sum(d["bytes"] for d in installers)),
            "incomplete_downloads": incomplete_downloads,
            "incomplete_downloads_total_bytes": sum(d["bytes"] for d in incomplete_downloads),
            "incomplete_downloads_total_human": format_bytes(sum(d["bytes"] for d in incomplete_downloads)),
        },
    }


def render_markdown(report: dict) -> str:
    vol = report["volume"]
    scan = report["scan"]
    lines = [
        "# Disk Audit Report (Read-Only)",
        "",
        f"- **Volume:** `{vol['path']}` - {vol['used_human']} used / {vol['total_human']} total ({vol['used_pct']}% used, **{vol['free_human']} free**)",
        f"- **Scanned root:** `{report['scan_root']}` ({scan['scanned_local_human']} across {scan['scanned_local_files']} local files)",
        f"- **Cloud placeholders safely skipped:** {scan['cloud_placeholder_count']} files ({scan['cloud_placeholder_logical_human']} logical size, 0 bytes counted locally)",
        "",
    ]

    if report["tier1_caches"]:
        lines.extend(
            [
                "## Tier 1 - Known Safe Caches, Logs, and Temp",
                "",
                "| Size | Target | Path | Note |",
                "|---:|---|---|---|",
            ]
        )
        for item in report["tier1_caches"]:
            lines.append(
                f"| {item['size_human']} | {item['name']} | `{item['path']}` | {item['note']} |"
            )
        lines.append("")

    t2 = scan["tier2"]
    lines.append("## Tier 2 - Rebuildable Dev Folders and Stale Downloads")
    lines.append("")
    lines.append(
        f"- **Rebuildable dev folders:** {len(t2['dev_directories'])} shown ({t2['dev_directories_total_human']} total)"
    )
    for item in t2["dev_directories"][:15]:
        lines.append(f"  - {item['size_human']} - `{item['path']}`")
    lines.append(
        f"- **Old installers in Downloads:** {len(t2['installers'])} ({t2['installers_total_human']} total)"
    )
    for item in t2["installers"][:10]:
        lines.append(f"  - {item['size_human']} - `{item['path']}`")
    lines.append(
        f"- **Incomplete downloads:** {len(t2['incomplete_downloads'])} ({t2['incomplete_downloads_total_human']} total)"
    )
    for item in t2["incomplete_downloads"][:10]:
        lines.append(f"  - {item['size_human']} - `{item['path']}`")
    lines.append("")

    if scan["top_directories"]:
        lines.extend(["## Top Local Directories", "", "| Size | Path |", "|---:|---|"])
        for d in scan["top_directories"]:
            lines.append(f"| {d['size_human']} | `{d['path']}` |")
        lines.append("")

    if scan["large_files"]:
        lines.extend(["## Largest Individual Local Files", "", "| Size | Path |", "|---:|---|"])
        for f in scan["large_files"]:
            lines.append(f"| {f['size_human']} | `{f['path']}` |")
        lines.append("")

    if report["tier4_system_hints"]:
        lines.extend(
            [
                "## Tier 4 - System Feature Hints (Manual Review Only)",
                "",
                "| Feature | Size | Path | Hint |",
                "|---|---:|---|---|",
            ]
        )
        for h in report["tier4_system_hints"]:
            lines.append(
                f"| {h['feature']} | {h['size_human']} | `{h['path']}` | {h['hint']} |"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only cross-platform disk auditor (skips cloud placeholders)."
    )
    parser.add_argument(
        "--path",
        default=str(Path.home()),
        help="Root directory to audit (default: user home directory).",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=15,
        help="Number of top directories and large files to display (default: 15).",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=3,
        help="Maximum subdirectory depth for Top Directories aggregation (default: 3).",
    )
    parser.add_argument(
        "--protect",
        action="append",
        default=[],
        help="Protected path to exclude from cleanup suggestions (repeatable).",
    )
    parser.add_argument(
        "--min-large-mb",
        type=float,
        default=200.0,
        help="Minimum size in MB for Largest Individual Files (default: 200).",
    )
    parser.add_argument(
        "--json-out",
        default="",
        help="Optional path to save full JSON audit report.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configure_utf8_stdio()
    args = parse_args(argv)
    scan_root = normalize_path(args.path)
    if not scan_root.exists() or not scan_root.is_dir():
        print(f"ERROR: scan root does not exist or is not a directory: {scan_root}", file=sys.stderr)
        return 1

    protected_roots = [normalize_path(p) for p in args.protect]
    min_large_bytes = int(max(0.0, args.min_large_mb) * 1024 * 1024)

    volume = get_disk_usage(scan_root)
    tier1 = check_tier1(protected_roots)
    scan = scan_tree(
        scan_root=scan_root,
        max_depth=max(1, args.max_depth),
        min_large_bytes=min_large_bytes,
        protected_roots=protected_roots,
        top_n=max(1, args.top),
    )
    tier4 = check_tier4_system_hints()

    report = {
        "schema": "kl-safe-disk-cleanup/audit",
        "read_only": True,
        "scan_root": str(scan_root),
        "protected_roots": [str(p) for p in protected_roots],
        "volume": volume,
        "tier1_caches": tier1,
        "tier1_total_bytes": sum(i["bytes"] for i in tier1),
        "tier1_total_human": format_bytes(sum(i["bytes"] for i in tier1)),
        "scan": scan,
        "tier4_system_hints": tier4,
    }

    if args.json_out:
        atomic_write_json(normalize_path(args.json_out), report)

    print(render_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
