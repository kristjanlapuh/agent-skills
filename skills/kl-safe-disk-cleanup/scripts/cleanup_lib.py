"""Shared cross-platform helpers for kl-safe-disk-cleanup.

Standard library only (Python 3.10+). Designed to keep disk auditing,
duplicate scanning, quarantine cleanup, and verified offloading safe on
Windows, macOS, and Linux without hydrating cloud placeholders.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Iterable

# Windows file attribute flags for cloud placeholders / offline files.
FILE_ATTRIBUTE_OFFLINE = 0x00001000
FILE_ATTRIBUTE_RECALL_ON_OPEN = 0x00040000
FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS = 0x00400000
INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF

CLOUD_ATTR_MASK = (
    FILE_ATTRIBUTE_OFFLINE
    | FILE_ATTRIBUTE_RECALL_ON_OPEN
    | FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS
)

IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

FORBIDDEN_DIR_NAMES = {
    ".ssh",
    ".gnupg",
    ".aws",
    ".git",
    ".env",
}

WINDOWS_SYSTEM_DIRS = {
    "windows",
    "system32",
    "syswow64",
    "program files",
    "program files (x86)",
    "programdata",
    "recovery",
    "boot",
    "efi",
}

POSIX_SYSTEM_ROOTS = (
    "/System",
    "/Library",
    "/Applications",
    "/usr",
    "/bin",
    "/sbin",
    "/etc",
    "/var",
    "/boot",
    "/dev",
    "/proc",
    "/sys",
)


def configure_utf8_stdio() -> None:
    """Ensure stdout and stderr emit UTF-8 safely across all platforms."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def format_bytes(num_bytes: int | float) -> str:
    """Format byte counts in readable binary units (1024 base)."""
    value = float(max(0, num_bytes))
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{value:.2f} PB"


def get_disk_usage(path: str | Path) -> dict[str, int | float | str]:
    """Return total, used, free bytes, and percentage used for the volume."""
    target = normalize_path(path)
    probe = target
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    usage = shutil.disk_usage(probe)
    used_pct = (usage.used / usage.total * 100.0) if usage.total else 0.0
    return {
        "path": str(probe),
        "total_bytes": int(usage.total),
        "used_bytes": int(usage.used),
        "free_bytes": int(usage.free),
        "used_pct": round(used_pct, 2),
        "total_human": format_bytes(usage.total),
        "used_human": format_bytes(usage.used),
        "free_human": format_bytes(usage.free),
    }


def normalize_path(path: str | Path) -> Path:
    """Expand user home marker and resolve path without failing on broken links."""
    expanded = Path(os.path.expanduser(str(path)))
    try:
        return expanded.resolve(strict=False)
    except OSError:
        return Path(os.path.abspath(str(expanded)))


def _norm_key(path: Path) -> str:
    raw = str(normalize_path(path))
    return os.path.normcase(raw)


def is_cloud_placeholder(path: Path, st: os.stat_result | None = None) -> bool:
    """Detect cloud-only placeholder files without opening or hydrating them."""
    name_lower = path.name.lower()
    if name_lower.endswith(".icloud"):
        return True

    if IS_WINDOWS:
        try:
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            if attrs != INVALID_FILE_ATTRIBUTES and (attrs & CLOUD_ATTR_MASK):
                return True
        except (AttributeError, OSError):
            pass
        if st is None:
            try:
                st = os.lstat(path)
            except OSError:
                return False
        file_attrs = getattr(st, "st_file_attributes", 0)
        if file_attrs and (file_attrs & CLOUD_ATTR_MASK):
            return True
        return False

    if st is None:
        try:
            st = os.lstat(path)
        except OSError:
            return False
    # On POSIX filesystems, regular files with positive logical size and 0 blocks
    # are typically sparse or evicted cloud placeholders.
    if st.st_size > 0 and hasattr(st, "st_blocks") and st.st_blocks == 0:
        return True
    return False


def actual_disk_bytes(path: Path, st: os.stat_result) -> int:
    """Return local on-disk bytes without triggering cloud downloads."""
    if is_cloud_placeholder(path, st):
        return 0

    if IS_WINDOWS:
        try:
            high = ctypes.c_ulong(0)
            low = ctypes.windll.kernel32.GetCompressedFileSizeW(
                str(path), ctypes.byref(high)
            )
            if low != INVALID_FILE_ATTRIBUTES:
                allocated = (int(high.value) << 32) | int(low)
                return allocated
            err = ctypes.windll.kernel32.GetLastError()
            if err == 0:
                return (int(high.value) << 32) | int(low)
        except (AttributeError, OSError):
            pass
        return max(0, int(st.st_size))

    if hasattr(st, "st_blocks") and st.st_blocks is not None:
        if st.st_blocks > 0:
            return min(int(st.st_size), int(st.st_blocks) * 512)
        if st.st_size > 0:
            return 0
    return max(0, int(st.st_size))


def is_protected(path: str | Path, protected_roots: Iterable[Path]) -> bool:
    """Return True if path equals or resides inside any protected root."""
    candidate_key = _norm_key(Path(path))
    for root in protected_roots:
        root_key = _norm_key(root)
        if candidate_key == root_key:
            return True
        sep = os.sep
        prefix = root_key if root_key.endswith(sep) else root_key + sep
        if candidate_key.startswith(prefix):
            return True
    return False


def contains_protected_descendant(
    path: str | Path, protected_roots: Iterable[Path]
) -> bool:
    """Return True if any protected root equals or lies strictly inside path."""
    dir_key = _norm_key(Path(path))
    sep = os.sep
    dir_prefix = dir_key if dir_key.endswith(sep) else dir_key + sep
    for root in protected_roots:
        root_key = _norm_key(root)
        if root_key == dir_key or root_key.startswith(dir_prefix):
            return True
    return False


def is_forbidden_system_path(path: str | Path) -> tuple[bool, str]:
    """Check whether a path must never be modified, moved, or deleted."""
    resolved = normalize_path(path)
    home = normalize_path(Path.home())

    if resolved == resolved.parent:
        return True, "filesystem root"

    if _norm_key(resolved) == _norm_key(home):
        return True, "user home directory root"

    # Never touch credential stores, git repositories metadata, or .env files.
    for part in resolved.parts:
        if part.lower() in FORBIDDEN_DIR_NAMES:
            return True, f"protected metadata/credential entry ({part})"

    if IS_WINDOWS:
        drive_root = Path(resolved.anchor) if resolved.anchor else None
        if drive_root and _norm_key(resolved) == _norm_key(drive_root):
            return True, "Windows drive root"
        rel_parts = resolved.parts[1:] if resolved.anchor else resolved.parts
        if rel_parts:
            top = rel_parts[0].lower()
            if top in WINDOWS_SYSTEM_DIRS:
                return True, f"Windows system directory ({rel_parts[0]})"
            # Allow nothing directly inside Windows/System32 etc.
            for sys_name in ("system32", "syswow64"):
                if any(p.lower() == sys_name for p in rel_parts[:2]):
                    return True, f"Windows system directory ({sys_name})"
    else:
        resolved_str = str(resolved)
        for root_str in POSIX_SYSTEM_ROOTS:
            if resolved_str == root_str or resolved_str.startswith(root_str + "/"):
                return True, f"OS system path ({root_str})"

    return False, ""


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Stream full SHA256 digest for a local non-placeholder file."""
    if is_cloud_placeholder(path):
        raise ValueError(f"Refusing to hash cloud placeholder: {path}")
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def partial_hash_file(path: Path, sample_bytes: int = 65536) -> str:
    """Hash size + first and last chunks for fast duplicate pre-filtering."""
    if is_cloud_placeholder(path):
        raise ValueError(f"Refusing to hash cloud placeholder: {path}")
    st = os.lstat(path)
    size = int(st.st_size)
    digest = hashlib.sha256()
    digest.update(f"{size}:".encode("ascii"))
    with open(path, "rb") as handle:
        head = handle.read(sample_bytes)
        digest.update(head)
        if size > sample_bytes:
            offset = max(sample_bytes, size - sample_bytes)
            handle.seek(offset)
            digest.update(handle.read(sample_bytes))
    return digest.hexdigest()


def safe_tree_size(
    path: Path, skip_cloud: bool = True
) -> tuple[int, int, int, int]:
    """Return (local_bytes, file_count, cloud_count, cloud_logical_bytes)."""
    local_bytes = 0
    file_count = 0
    cloud_count = 0
    cloud_logical = 0

    try:
        st_root = os.lstat(path)
    except OSError:
        return 0, 0, 0, 0

    if os.path.islink(path):
        return 0, 0, 0, 0

    if not os.path.isdir(path):
        if is_cloud_placeholder(path, st_root):
            return 0, 0, 1, int(st_root.st_size)
        return actual_disk_bytes(path, st_root), 1, 0, 0

    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            st = entry.stat(follow_symlinks=False)
                            epath = Path(entry.path)
                            if skip_cloud and is_cloud_placeholder(epath, st):
                                cloud_count += 1
                                cloud_logical += max(0, int(st.st_size))
                            else:
                                local_bytes += actual_disk_bytes(epath, st)
                                file_count += 1
                    except OSError:
                        continue
        except OSError:
            continue

    return local_bytes, file_count, cloud_count, cloud_logical


def atomic_write_json(path: Path, data: dict) -> None:
    """Write UTF-8 JSON atomically via a temporary sibling file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def sanitize_slug(value: str, max_len: int = 40) -> str:
    """Build a filesystem-safe ASCII slug from arbitrary text."""
    out = []
    for ch in value.strip().lower():
        if ch.isalnum() and ch.isascii():
            out.append(ch)
        elif ch in (" ", "-", "_", "."):
            if out and out[-1] != "-":
                out.append("-")
    slug = "".join(out).strip("-")
    if not slug:
        slug = "cleanup"
    return slug[:max_len].rstrip("-")
