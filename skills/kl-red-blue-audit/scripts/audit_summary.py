#!/usr/bin/env python3
"""Aggregate kl-red-blue-audit findings, waivers, disputed waivers, and remediation handoff."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

FINDINGS_BLOCK_RE = re.compile(r"<!--\s*AUDIT_FINDINGS_JSON\s*(.*?)\s*-->", re.IGNORECASE | re.DOTALL)
WAIVERS_BLOCK_RE = re.compile(r"<!--\s*AUDIT_WAIVERS_JSON\s*(.*?)\s*-->", re.IGNORECASE | re.DOTALL)

SEVERITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Info": 4}
OPEN_BLOCKER_VERDICTS = {"CONFIRMED", "PARTIAL", "REAL_BUG", "DISPUTED_WAIVER"}
HIGH_BLOCKER_SEVERITIES = {"Critical", "High", "Medium"}


def normalize_severity(raw: str | None) -> str:
    if not raw:
        return "Medium"
    key = raw.strip().lower()
    mapping = {
        "critical": "Critical",
        "crit": "Critical",
        "high": "High",
        "medium": "Medium",
        "med": "Medium",
        "low": "Low",
        "info": "Info",
        "informational": "Info",
    }
    return mapping.get(key, "Medium")


def normalize_verdict(raw: str | None) -> str:
    if not raw:
        return "THEORETICAL"
    return re.sub(r"[\s-]+", "_", raw.strip().upper())


def extract_json_blocks(md_path: Path, pattern: re.Pattern[str]) -> tuple[list[dict[str, Any]], str | None]:
    if not md_path.is_file():
        return [], None
    text = md_path.read_text(encoding="utf-8", errors="replace")
    items: list[dict[str, Any]] = []
    for match in pattern.finditer(text):
        raw_json = match.group(1).strip()
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, list):
                items.extend(x for x in parsed if isinstance(x, dict))
        except json.JSONDecodeError as exc:
            return items, f"{md_path.name}: invalid JSON block ({exc})"
    return items, None


def collect_finding_files(audit_dir: Path) -> list[Path]:
    files: list[Path] = []
    for rdir in sorted(audit_dir.glob("round-*")):
        br = rdir / "blue_rebuttal.md"
        if br.is_file():
            files.append(br)
    live_triage = audit_dir / "live" / "blue_triage.md"
    if live_triage.is_file():
        files.append(live_triage)
    cold = audit_dir / "cold_review.md"
    if cold.is_file():
        files.append(cold)
    return files


def sort_key(item: dict[str, Any]) -> tuple[int, str]:
    return (SEVERITY_ORDER.get(item.get("severity", "Medium"), 9), str(item.get("id", "")))


def render_summary_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Red vs. Blue Audit Summary",
        "",
        f"- **Overall Status:** **`{summary['overall_status']}`**",
        f"- **Detected Stack(s):** `{', '.join(summary['detected_stacks'])}`",
        f"- **Total Unique Findings:** **{summary['total_findings']}** | **Open Blockers (C/H/M):** **{len(summary['open_blockers'])}** | "
        f"**Accepted Risks Needing Owner Confirmation:** **{len(summary['accepted_risks_requiring_owner_confirmation'])}**",
        "",
        "## Verdict Totals",
        "",
    ]
    vt = summary["verdict_totals"]
    lines.append("| Verdict | Count |")
    lines.append("| :--- | ---: |")
    for k in sorted(vt.keys()):
        lines.append(f"| `{k}` | {vt[k]} |")

    lines.append("")
    lines.append("## Open Findings by Severity")
    lines.append("")
    osv = summary["open_severity_totals"]
    lines.append(
        f"- `Critical`: **{osv['Critical']}** | `High`: **{osv['High']}** | `Medium`: **{osv['Medium']}** | `Low`: **{osv['Low']}** | `Info`: **{osv['Info']}**"
    )

    if summary["accepted_risks_requiring_owner_confirmation"]:
        lines.extend(
            [
                "",
                "## Accepted Risks Requiring Owner Confirmation",
                "",
                "| ID | Severity | Status | Rationale / Note | Owner Confirmed |",
                "| :--- | :---: | :---: | :--- | :---: |",
            ]
        )
        for ar in summary["accepted_risks_requiring_owner_confirmation"]:
            note = (ar.get("rationale") or ar.get("title") or "-").replace("|", "\\|")
            lines.append(
                f"| `{ar['id']}` | `{ar['severity']}` | `{ar['verdict']}` | {note} | `{ar.get('owner_confirmed', False)}` |"
            )

    if summary["env_gaps"]:
        lines.extend(["", "## Environment Verification Gaps", ""])
        for g in summary["env_gaps"]:
            lines.append(f"- `{g}`")

    if summary["parse_errors"]:
        lines.extend(["", "## Parse Errors", ""])
        for e in summary["parse_errors"]:
            lines.append(f"- {e}")
    lines.append("")
    return "\n".join(lines)


def render_handoff_markdown(summary: dict[str, Any]) -> str:
    wave1 = [
        f
        for f in summary["findings"]
        if f["verdict"] in OPEN_BLOCKER_VERDICTS and f["severity"] in {"Critical", "High"}
    ]
    wave2 = [
        f
        for f in summary["findings"]
        if (f["verdict"] in OPEN_BLOCKER_VERDICTS and f["severity"] not in {"Critical", "High"})
        or f["verdict"] in {"NEEDS_CONFIG_HARDENING", "THEORETICAL"}
    ]
    closed = [
        f
        for f in summary["findings"]
        if f["verdict"] in {"FIXED", "FALSE_POSITIVE", "HARNESS_ARTIFACT"}
    ]

    lines = [
        "# Remediation Handoff for Main Coding Agent",
        "",
        f"- **Generated:** `{summary['generated_at']}`",
        f"- **Audit Status:** **`{summary['overall_status']}`**",
        f"- **Baseline Commit:** `{summary['git'].get('head', 'n/a')}` (`{summary['git'].get('branch', 'n/a')}`)",
        "- **Instructions:** For each open item below, either **(a) fix it with a permanent regression test** in the project's test suite, or **(b) record a narrow `WAIVED_BY_DESIGN` entry in `.audit/waivers.md`**. Then run `/kl-red-blue-audit re-audit`.",
        "",
        "## Wave 1 - Open Critical / High & Disputed Waivers",
        "",
    ]
    if not wave1:
        lines.append("None open.")
    else:
        lines.append("| ID | Severity | Verdict | Location | Issue & Recommended Fix | PoC |")
        lines.append("| :--- | :---: | :---: | :--- | :--- | :--- |")
        for f in wave1:
            desc = f"{f['title']} - {f['remediation']}".replace("|", "\\|")
            lines.append(
                f"| `{f['id']}` | `{f['severity']}` | `{f['verdict']}` | `{f['location']}` | {desc} | `{f['poc_ref']}` |"
            )

    lines.extend(["", "## Wave 2 - Medium / Low / Config Hardening / Theoretical", ""])
    if not wave2:
        lines.append("None open.")
    else:
        lines.append("| ID | Severity | Verdict | Location | Issue & Recommended Fix | PoC |")
        lines.append("| :--- | :---: | :---: | :--- | :--- | :--- |")
        for f in wave2:
            desc = f"{f['title']} - {f['remediation']}".replace("|", "\\|")
            lines.append(
                f"| `{f['id']}` | `{f['severity']}` | `{f['verdict']}` | `{f['location']}` | {desc} | `{f['poc_ref']}` |"
            )

    lines.extend(["", "## Accepted Risks Requiring Owner Confirmation", ""])
    accepted = summary["accepted_risks_requiring_owner_confirmation"]
    if not accepted:
        lines.append("None.")
    else:
        lines.append("| ID | Severity | Status | Waiver Rationale | Revisit Trigger | Owner Confirmed |")
        lines.append("| :--- | :---: | :---: | :--- | :--- | :---: |")
        for ar in accepted:
            rat = (ar.get("rationale") or ar.get("title") or "-").replace("|", "\\|")
            rev = (ar.get("revisit_trigger") or "-").replace("|", "\\|")
            lines.append(
                f"| `{ar['id']}` | `{ar['severity']}` | `{ar['verdict']}` | {rat} | {rev} | `{ar.get('owner_confirmed', False)}` |"
            )

    if summary["env_gaps"]:
        lines.extend(["", "## Environment Verification Gaps (Verify in CI or Linux Host)", ""])
        for g in summary["env_gaps"]:
            lines.append(f"- `{g}`")

    lines.extend(
        [
            "",
            f"## Closed / Non-Bug Records ({len(closed)})",
            "",
            "Items already marked `FIXED`, `FALSE_POSITIVE`, or `HARNESS_ARTIFACT` are retained in `summary.json`.",
            "",
        ]
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Aggregate kl-red-blue-audit findings, waivers, and remediation handoff (Python stdlib only)."
    )
    parser.add_argument("--audit-dir", default=".audit", help="Path to the .audit directory. Default: .audit.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Output format. Default: markdown.")
    parser.add_argument("--write-summary", action="store_true", help="Write <audit-dir>/summary.json.")
    parser.add_argument("--write-handoff", action="store_true", help="Write <audit-dir>/HANDOFF_REMEDIATION.md.")
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args()

    audit_dir = Path(args.audit_dir).resolve()
    if not audit_dir.is_dir():
        print(json.dumps({"error": f"audit-dir does not exist: {audit_dir}"}, ensure_ascii=False))
        return 1

    baseline: dict[str, Any] = {}
    baseline_path = audit_dir / "env_baseline.json"
    if baseline_path.is_file():
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))

    parse_errors: list[str] = []
    waivers_map: dict[str, dict[str, Any]] = {}
    waivers_path = audit_dir / "waivers.md"
    waiver_rows, w_err = extract_json_blocks(waivers_path, WAIVERS_BLOCK_RE)
    if w_err:
        parse_errors.append(w_err)
    for w in waiver_rows:
        fid = str(w.get("finding_id") or w.get("id") or "").strip()
        if not fid:
            continue
        waivers_map[fid] = {
            "finding_id": fid,
            "severity": normalize_severity(w.get("severity")),
            "status": normalize_verdict(w.get("status") or "WAIVED_BY_DESIGN"),
            "rationale": str(w.get("rationale", "")).strip(),
            "owner_confirmed": bool(w.get("owner_confirmed", False)),
            "revisit_trigger": str(w.get("revisit_trigger", "")).strip(),
        }

    findings_map: dict[str, dict[str, Any]] = {}
    source_files = collect_finding_files(audit_dir)
    for sf in source_files:
        rows, f_err = extract_json_blocks(sf, FINDINGS_BLOCK_RE)
        if f_err:
            parse_errors.append(f_err)
        for row in rows:
            fid = str(row.get("id") or "").strip()
            if not fid:
                continue
            verdict = normalize_verdict(row.get("verdict"))
            severity = normalize_severity(row.get("severity"))
            entry = findings_map.get(fid, {})
            history = list(entry.get("history", []))
            history.append(
                {
                    "file": str(sf.relative_to(audit_dir)).replace("\\", "/"),
                    "round": str(row.get("round", "")),
                    "verdict": verdict,
                }
            )
            findings_map[fid] = {
                "id": fid,
                "source": str(row.get("source") or entry.get("source") or "").strip(),
                "round": str(row.get("round") or entry.get("round") or "").strip(),
                "severity": severity if row.get("severity") else entry.get("severity", "Medium"),
                "verdict": verdict,
                "title": str(row.get("title") or entry.get("title") or "").strip(),
                "location": str(row.get("location") or entry.get("location") or "").strip(),
                "poc_ref": str(row.get("poc_ref") or entry.get("poc_ref") or "").strip(),
                "remediation": str(row.get("remediation") or entry.get("remediation") or "").strip(),
                "rationale": str(row.get("rationale") or entry.get("rationale") or "").strip(),
                "history": history,
            }

    # Merge waivers: a waiver turns an open finding into WAIVED_BY_DESIGN unless it is FIXED or Cold Review disputed it.
    for fid, w in waivers_map.items():
        if fid in findings_map:
            current = findings_map[fid]
            if current["verdict"] not in {"DISPUTED_WAIVER", "FIXED"}:
                current["verdict"] = "WAIVED_BY_DESIGN"
            current["rationale"] = w["rationale"] or current.get("rationale", "")
            current["owner_confirmed"] = w["owner_confirmed"]
            current["revisit_trigger"] = w["revisit_trigger"]
            if not current.get("severity"):
                current["severity"] = w["severity"]
        else:
            findings_map[fid] = {
                "id": fid,
                "source": "waivers",
                "round": "waiver",
                "severity": w["severity"],
                "verdict": "WAIVED_BY_DESIGN",
                "title": w["rationale"][:80] or "Documented design waiver",
                "location": "waivers.md",
                "poc_ref": "-",
                "remediation": "-",
                "rationale": w["rationale"],
                "owner_confirmed": w["owner_confirmed"],
                "revisit_trigger": w["revisit_trigger"],
                "history": [{"file": "waivers.md", "round": "waiver", "verdict": "WAIVED_BY_DESIGN"}],
            }

    findings = sorted(findings_map.values(), key=sort_key)

    verdict_totals: dict[str, int] = {}
    open_severity_totals = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "Info": 0}
    open_blockers: list[dict[str, Any]] = []
    accepted_risks: list[dict[str, Any]] = []

    for f in findings:
        v = f["verdict"]
        sev = f["severity"]
        verdict_totals[v] = verdict_totals.get(v, 0) + 1
        if v in OPEN_BLOCKER_VERDICTS:
            open_severity_totals[sev] = open_severity_totals.get(sev, 0) + 1
            if sev in HIGH_BLOCKER_SEVERITIES:
                open_blockers.append(f)
        if v == "DISPUTED_WAIVER":
            accepted_risks.append(f)
        elif v == "WAIVED_BY_DESIGN" and (sev in {"Critical", "High"} or not f.get("owner_confirmed", False)):
            accepted_risks.append(f)

    if open_blockers:
        overall_status = "HOLD_FOR_FIXES"
    elif accepted_risks:
        overall_status = "PASS_WITH_OWNER_CONFIRMATION"
    else:
        overall_status = "PASS"

    summary = {
        "schema_version": 1,
        "skill": "kl-red-blue-audit",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "audit_dir": str(audit_dir),
        "detected_stacks": baseline.get("detected_stacks", []),
        "env_gaps": baseline.get("env_gaps", []),
        "git": baseline.get("git", {}),
        "sources_scanned": [str(p.relative_to(audit_dir)).replace("\\", "/") for p in source_files],
        "overall_status": overall_status,
        "total_findings": len(findings),
        "verdict_totals": verdict_totals,
        "open_severity_totals": open_severity_totals,
        "open_blockers": [f["id"] for f in open_blockers],
        "accepted_risks_requiring_owner_confirmation": accepted_risks,
        "parse_errors": parse_errors,
        "findings": findings,
    }

    if args.write_summary:
        (audit_dir / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    if args.write_handoff:
        (audit_dir / "HANDOFF_REMEDIATION.md").write_text(
            render_handoff_markdown(summary),
            encoding="utf-8",
        )

    if args.format == "json":
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(render_summary_markdown(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
