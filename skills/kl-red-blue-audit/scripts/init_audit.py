#!/usr/bin/env python3
"""Initialize a read-only kl-red-blue-audit workspace under .audit/."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

STARTER_WAIVERS = """# Accepted Design Decisions & Waivers

Document intentional `BY_DESIGN` exceptions here so subsequent Red Team rounds and Cold Review can distinguish deliberate trade-offs from unaddressed bugs.

> **Governance rule:** Waiving a `Critical` or `High` finding never hides it under a silent `PASS`. It remains surfaced under **Accepted Risks Requiring Owner Confirmation**, and Cold Review may challenge weak or over-broad rationales as `DISPUTED_WAIVER`.

<!-- AUDIT_WAIVERS_JSON
[]
-->
"""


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
            f"{existing}{sep}# Local audit outputs\n{entry}\n",
            encoding="utf-8",
        )
    else:
        gitignore_path.write_text(f"# Local audit outputs\n{entry}\n", encoding="utf-8")
    return True


def detect_stacks(repo_root: Path) -> list[str]:
    """Detect primary project stacks from common marker files/folders."""
    stacks: list[str] = []
    markers = [
        ("go", (repo_root / "go.mod").is_file()),
        ("python", (repo_root / "pyproject.toml").is_file() or (repo_root / "requirements.txt").is_file() or (repo_root / "setup.py").is_file()),
        ("node_js_ts", (repo_root / "package.json").is_file()),
        ("rust", (repo_root / "Cargo.toml").is_file()),
        ("java_jvm", (repo_root / "pom.xml").is_file() or (repo_root / "build.gradle").is_file() or (repo_root / "build.gradle.kts").is_file()),
        ("ruby", (repo_root / "Gemfile").is_file()),
        ("php", (repo_root / "composer.json").is_file()),
        (
            "docker",
            (repo_root / "Dockerfile").is_file()
            or (repo_root / "docker-compose.yml").is_file()
            or (repo_root / "docker-compose.yaml").is_file()
            or (repo_root / "compose.yml").is_file()
            or (repo_root / "compose.yaml").is_file(),
        ),
        ("github_actions", (repo_root / ".github" / "workflows").is_dir()),
        ("terraform", any(repo_root.glob("*.tf"))),
        ("pocketbase", (repo_root / "pb_hooks").is_dir() or (repo_root / "pb_migrations").is_dir()),
        ("supabase", (repo_root / "supabase").is_dir()),
    ]
    for name, present in markers:
        if present:
            stacks.append(name)
    if not stacks:
        stacks.append("unknown_inspect_manually")
    return stacks


def detect_tools_and_gaps(stacks: list[str]) -> tuple[dict[str, bool], list[str]]:
    """Probe available CLI verification tools and note relevant environment gaps."""
    tool_names = [
        "git",
        "docker",
        "go",
        "gcc",
        "python",
        "pytest",
        "node",
        "npm",
        "cargo",
        "golangci-lint",
        "govulncheck",
        "semgrep",
    ]
    tools = {name: shutil.which(name) is not None for name in tool_names}
    gaps: list[str] = []

    if "go" in stacks:
        if not tools["go"]:
            gaps.append("go_toolchain_missing_locally")
        if not tools["gcc"]:
            gaps.append("go_race_detector_unavailable_locally_missing_gcc")
        if not tools["govulncheck"]:
            gaps.append("govulncheck_not_installed_locally")
        if not tools["golangci-lint"]:
            gaps.append("golangci_lint_not_installed_locally")
    if "docker" in stacks and not tools["docker"]:
        gaps.append("docker_sandbox_unavailable_locally")
    if "python" in stacks and not tools["pytest"]:
        gaps.append("pytest_not_installed_locally_use_unittest_or_install")
    if "rust" in stacks and not tools["cargo"]:
        gaps.append("cargo_toolchain_missing_locally")
    if "node_js_ts" in stacks and not tools["node"]:
        gaps.append("node_runtime_missing_locally")
    return tools, gaps


def inspect_git(repo_root: Path) -> dict[str, Any]:
    """Capture non-mutating git baseline info if repo_root is inside a git repo."""
    if shutil.which("git") is None:
        return {"is_git_repo": False, "reason": "git_missing"}
    try:
        inside = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        if inside.returncode != 0 or inside.stdout.strip() != "true":
            return {"is_git_repo": False}
        head = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        ).stdout.strip()
        branch = subprocess.run(
            ["git", "-C", str(repo_root), "branch", "--show-current"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        ).stdout.strip()
        status_out = subprocess.run(
            ["git", "-C", str(repo_root), "status", "--short"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        ).stdout.splitlines()
        return {
            "is_git_repo": True,
            "head": head or "unborn",
            "branch": branch or "detached",
            "dirty": len(status_out) > 0,
            "dirty_files_count": len(status_out),
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {"is_git_repo": False, "reason": str(exc)}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Initialize a read-only kl-red-blue-audit directory and capture env_baseline.json (Python stdlib only)."
    )
    parser.add_argument("--repo-root", default=".", help="Target repository root. Default: current directory.")
    parser.add_argument("--audit-dir", default=".audit", help="Audit folder relative to repo-root. Default: .audit.")
    parser.add_argument("--round", type=int, default=1, help="Round number to initialize (e.g. 1 -> round-01). Default: 1.")
    parser.add_argument("--live", action="store_true", help="Also create live/outputs/ for deterministic sandbox runs.")
    parser.add_argument(
        "--ensure-gitignore",
        action="store_true",
        help="Add the audit directory to <repo-root>/.gitignore if it is not already ignored.",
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

    if args.round < 1:
        print(json.dumps({"error": "--round must be >= 1"}, ensure_ascii=False))
        return 1

    audit_name = args.audit_dir.strip().strip("/\\")
    if not audit_name or ".." in Path(audit_name).parts:
        print(json.dumps({"error": f"Invalid --audit-dir: {args.audit_dir}"}, ensure_ascii=False))
        return 1

    audit_root = repo_root / audit_name
    round_dir = audit_root / f"round-{args.round:02d}"
    round_dir.mkdir(parents=True, exist_ok=True)
    if args.live:
        (audit_root / "live" / "outputs").mkdir(parents=True, exist_ok=True)

    waivers_path = audit_root / "waivers.md"
    waivers_created = False
    if not waivers_path.is_file():
        waivers_path.write_text(STARTER_WAIVERS, encoding="utf-8")
        waivers_created = True

    gitignore_path = repo_root / ".gitignore"
    dockerignore_path = repo_root / ".dockerignore"
    gitignore_updated = False
    if args.ensure_gitignore:
        gitignore_updated = ensure_gitignore_entry(gitignore_path, audit_name)

    gitignore_covers = file_covers_dir(gitignore_path, audit_name)
    dockerignore_present = dockerignore_path.is_file()
    dockerignore_covers = file_covers_dir(dockerignore_path, audit_name) if dockerignore_present else None

    stacks = detect_stacks(repo_root)
    tools, env_gaps = detect_tools_and_gaps(stacks)
    git_info = inspect_git(repo_root)

    baseline = {
        "schema_version": 1,
        "skill": "kl-red-blue-audit",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "repo_root": str(repo_root),
        "audit_dir": str(audit_root),
        "round_dir": str(round_dir),
        "round": args.round,
        "live_dir_initialized": bool(args.live),
        "detected_stacks": stacks,
        "tools_available": tools,
        "env_gaps": env_gaps,
        "git": git_info,
        "gitignore_covers_audit": gitignore_covers,
        "gitignore_updated": gitignore_updated,
        "dockerignore_present": dockerignore_present,
        "dockerignore_covers_audit": dockerignore_covers,
        "waivers_path": str(waivers_path),
        "waivers_created": waivers_created,
    }
    baseline_path = audit_root / "env_baseline.json"
    baseline_path.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(baseline, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
