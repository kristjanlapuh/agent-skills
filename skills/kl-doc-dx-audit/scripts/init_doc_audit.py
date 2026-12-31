#!/usr/bin/env python3
"""Initialize a read-only kl-doc-dx-audit workspace under .audit/doc-dx/."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

SKIP_DIRS = {
    ".git",
    "node_modules",
    "vendor",
    ".audit",
    "dist",
    "build",
    ".venv",
    "venv",
    "__pycache__",
    ".next",
    "target",
}

OPENAPI_NAMES = {
    "openapi.yaml",
    "openapi.yml",
    "openapi.json",
    "swagger.yaml",
    "swagger.yml",
    "swagger.json",
}

GO_VERSION_RE = re.compile(r'\b(?:Version|AppVersion)\s*=\s*"([^"]+)"')
PYPROJECT_VERSION_RE = re.compile(r'(?m)^\s*version\s*=\s*["\']([^"\']+)["\']\s*$')
CARGO_VERSION_RE = re.compile(r'(?m)^\s*version\s*=\s*["\']([^"\']+)["\']\s*$')


def top_level_segment(rel_path: str) -> str:
    """Return the first non-empty path segment of a relative POSIX/Windows path."""
    parts = [p for p in Path(rel_path.replace("\\", "/")).parts if p not in ("", ".")]
    return parts[0] if parts else ""


def file_covers_dir(ignore_path: Path, dir_name: str) -> bool:
    """Check whether a .gitignore or .dockerignore file ignores dir_name."""
    if not ignore_path.is_file():
        return False
    target = dir_name.strip().strip("/\\").lower()
    if not target:
        return False
    candidates = {
        target,
        f"/{target}",
        f"{target}/",
        f"/{target}/",
        f"**/{target}",
        f"**/{target}/",
    }
    for raw_line in ignore_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        cleaned = line.lower().rstrip("*")
        if line.lower() in candidates or cleaned.rstrip("/") in {target, f"/{target}", f"**/{target}"}:
            return True
    return False


def ensure_gitignore_entry(gitignore_path: Path, dir_name: str) -> bool:
    """Append dir_name/ to .gitignore if missing. Returns True when updated."""
    if file_covers_dir(gitignore_path, dir_name):
        return False
    entry = f"{dir_name.strip().strip('/\\')}/"
    if gitignore_path.is_file():
        existing = gitignore_path.read_text(encoding="utf-8", errors="replace")
        sep = "" if (not existing or existing.endswith("\n")) else "\n"
        gitignore_path.write_text(
            f"{existing}{sep}# Local audit outputs\n{entry}\n",
            encoding="utf-8",
            newline="\n",
        )
    else:
        gitignore_path.write_text(f"# Local audit outputs\n{entry}\n", encoding="utf-8", newline="\n")
    return True


def detect_stacks(repo_root: Path, discovered_specs: list[str]) -> list[str]:
    """Detect primary project stacks from common marker files/folders."""
    stacks: list[str] = []
    markers = [
        ("go", (repo_root / "go.mod").is_file()),
        (
            "python",
            (repo_root / "pyproject.toml").is_file()
            or (repo_root / "requirements.txt").is_file()
            or (repo_root / "setup.py").is_file(),
        ),
        ("node_js_ts", (repo_root / "package.json").is_file()),
        ("rust", (repo_root / "Cargo.toml").is_file()),
        (
            "java_jvm",
            (repo_root / "pom.xml").is_file()
            or (repo_root / "build.gradle").is_file()
            or (repo_root / "build.gradle.kts").is_file(),
        ),
        ("ruby", (repo_root / "Gemfile").is_file()),
        ("php", (repo_root / "composer.json").is_file()),
        (
            "docker",
            (repo_root / "Dockerfile").is_file()
            or any(repo_root.glob("docker-compose*.yml"))
            or any(repo_root.glob("docker-compose*.yaml"))
            or (repo_root / "compose.yml").is_file()
            or (repo_root / "compose.yaml").is_file(),
        ),
        ("github_actions", (repo_root / ".github" / "workflows").is_dir()),
        ("terraform", any(repo_root.glob("*.tf"))),
        ("openapi", bool(discovered_specs)),
    ]
    for name, present in markers:
        if present:
            stacks.append(name)
    if not stacks:
        stacks.append("unknown_inspect_manually")
    return stacks


def discover_artifacts(repo_root: Path) -> dict[str, list[str]]:
    """Discover documentation, specs, example templates, compose files, and CI workflows."""
    markdown_docs: list[str] = []
    html_docs: list[str] = []
    api_specs: list[str] = []
    templates: list[str] = []
    compose_files: list[str] = []
    workflows: list[str] = []

    for root, dirs, files in os.walk(repo_root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        rel_root = Path(root).relative_to(repo_root)
        depth = len(rel_root.parts)
        in_docs = depth > 0 and rel_root.parts[0].lower() == "docs"
        in_workflows = (
            depth >= 2
            and rel_root.parts[0] == ".github"
            and rel_root.parts[1] == "workflows"
        )

        for fname in sorted(files):
            lower = fname.lower()
            rel = (rel_root / fname).as_posix() if depth > 0 else fname

            if lower in OPENAPI_NAMES:
                api_specs.append(rel)
            if in_workflows and lower.endswith((".yml", ".yaml")):
                workflows.append(rel)
            if depth == 0 and (
                lower.startswith(("docker-compose", "compose.")) and lower.endswith((".yml", ".yaml"))
            ):
                compose_files.append(rel)
            if depth == 0 and (
                lower == ".env.example"
                or ("config" in lower and ".example." in lower)
                or lower.endswith(".example.yaml")
                or lower.endswith(".example.yml")
                or lower.endswith(".example.toml")
                or lower.endswith(".example.json")
            ):
                templates.append(rel)
            if (depth == 0 or in_docs) and lower.endswith(".md"):
                markdown_docs.append(rel)
            if in_docs and lower.endswith(".html"):
                html_docs.append(rel)

    return {
        "markdown_docs": markdown_docs,
        "html_docs": html_docs,
        "api_specs": api_specs,
        "templates": templates,
        "compose_files": compose_files,
        "workflows": workflows,
    }


def detect_version(repo_root: Path) -> dict[str, str | None]:
    """Probe common canonical version files and extract the version when unambiguous."""
    candidates: list[dict[str, str]] = []

    for rel in ("internal/version/version.go", "version.go"):
        p = repo_root / rel
        if p.is_file():
            text = p.read_text(encoding="utf-8", errors="replace")
            matches = GO_VERSION_RE.findall(text)
            if len(matches) == 1:
                candidates.append({"source": rel, "version": matches[0].strip()})

    pkg = repo_root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8", errors="replace"))
            ver = data.get("version")
            if isinstance(ver, str) and ver.strip():
                candidates.append({"source": "package.json", "version": ver.strip()})
        except json.JSONDecodeError:
            pass

    pyproject = repo_root / "pyproject.toml"
    if pyproject.is_file():
        text = pyproject.read_text(encoding="utf-8", errors="replace")
        # Prefer [project] section version to avoid tool-table version fields.
        in_project = False
        found: list[str] = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_project = stripped.lower() == "[project]"
                continue
            if in_project:
                m = PYPROJECT_VERSION_RE.match(line)
                if m:
                    found.append(m.group(1).strip())
        if len(found) == 1:
            candidates.append({"source": "pyproject.toml", "version": found[0]})

    cargo = repo_root / "Cargo.toml"
    if cargo.is_file():
        text = cargo.read_text(encoding="utf-8", errors="replace")
        in_pkg = False
        found = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_pkg = stripped.lower() == "[package]"
                continue
            if in_pkg:
                m = CARGO_VERSION_RE.match(line)
                if m:
                    found.append(m.group(1).strip())
        if len(found) == 1:
            candidates.append({"source": "Cargo.toml", "version": found[0]})

    ver_file = repo_root / "VERSION"
    if ver_file.is_file():
        lines = [ln.strip() for ln in ver_file.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        if len(lines) == 1:
            candidates.append({"source": "VERSION", "version": lines[0]})

    unique_versions = {c["version"] for c in candidates}
    if len(candidates) == 1 or len(unique_versions) == 1 and candidates:
        return {"source": candidates[0]["source"], "version": candidates[0]["version"]}
    if not candidates:
        return {"source": None, "version": None}
    return {"source": "ambiguous:" + ",".join(f"{c['source']}={c['version']}" for c in candidates), "version": None}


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
        description="Initialize a read-only kl-doc-dx-audit directory and capture audit_baseline.json (Python stdlib only)."
    )
    parser.add_argument("--repo-root", default=".", help="Target repository root. Default: current directory.")
    parser.add_argument(
        "--audit-dir",
        default=".audit/doc-dx",
        help="Audit output directory relative to repo-root. Default: .audit/doc-dx.",
    )
    parser.add_argument(
        "--mode",
        choices=("pass1", "pass2", "html-only"),
        default="pass1",
        help="Audit mode to record in audit_baseline.json. Default: pass1.",
    )
    parser.add_argument(
        "--ensure-gitignore",
        action="store_true",
        help="Add the top-level audit directory to <repo-root>/.gitignore if missing.",
    )
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args()

    repo_root = Path(args.repo_root).resolve()
    if not repo_root.is_dir():
        print(json.dumps({"error": f"repo-root does not exist: {repo_root}"}, ensure_ascii=False))
        return 1

    audit_rel = args.audit_dir.strip().strip("/\\")
    if not audit_rel or ".." in Path(audit_rel.replace("\\", "/")).parts or Path(audit_rel).is_absolute():
        print(json.dumps({"error": f"Invalid --audit-dir: {args.audit_dir}"}, ensure_ascii=False))
        return 1

    audit_root = repo_root / audit_rel
    audit_root.mkdir(parents=True, exist_ok=True)

    ignore_target = top_level_segment(audit_rel)
    gitignore_path = repo_root / ".gitignore"
    dockerignore_path = repo_root / ".dockerignore"
    gitignore_updated = False
    if args.ensure_gitignore and ignore_target:
        gitignore_updated = ensure_gitignore_entry(gitignore_path, ignore_target)

    gitignore_covers = file_covers_dir(gitignore_path, ignore_target) if ignore_target else False
    dockerignore_present = dockerignore_path.is_file()
    dockerignore_covers = file_covers_dir(dockerignore_path, ignore_target) if (dockerignore_present and ignore_target) else None

    discovered = discover_artifacts(repo_root)
    stacks = detect_stacks(repo_root, discovered["api_specs"])
    version_info = detect_version(repo_root)
    git_info = inspect_git(repo_root)

    baseline = {
        "schema_version": 1,
        "skill": "kl-doc-dx-audit",
        "mode": args.mode,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "repo_root": str(repo_root),
        "audit_dir": str(audit_root),
        "ignore_target": ignore_target,
        "detected_stacks": stacks,
        "detected_version": version_info["version"],
        "version_source": version_info["source"],
        "discovered_artifacts": discovered,
        "git": git_info,
        "gitignore_covers_audit": gitignore_covers,
        "gitignore_updated": gitignore_updated,
        "dockerignore_present": dockerignore_present,
        "dockerignore_covers_audit": dockerignore_covers,
    }
    baseline_path = audit_root / "audit_baseline.json"
    baseline_path.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(baseline, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
