#!/usr/bin/env python3
"""Aggregate kl-doc-dx-audit DOC_DX_FINDINGS_JSON blocks into summary.json and HANDOFF_DOC_DX.md."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

FINDINGS_BLOCK_RE = re.compile(r"<!--\s*DOC_DX_FINDINGS_JSON\s*(.*?)\s*-->", re.IGNORECASE | re.DOTALL)

REPORT_FILES = (
    "02_doc_drift_audit.md",
    "03_dx_friction_report.md",
    "05_post_fix_verification.md",
)

SEVERITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}
VALID_CATEGORIES = {"DRIFT", "DX"}
VALID_STATUSES = {"OPEN", "CLOSED", "CLOSED_BY_DESIGN", "DEFERRED"}


def normalize_severity(raw: str | None) -> str:
    if not raw:
        return "Medium"
    key = raw.strip().lower()
    mapping = {
        "high": "High",
        "critical": "High",
        "p0": "High",
        "medium": "Medium",
        "med": "Medium",
        "p1": "Medium",
        "low": "Low",
        "p2": "Low",
    }
    return mapping.get(key, "Medium")


def normalize_category(raw: str | None, fid: str) -> str:
    if raw:
        upper = raw.strip().upper()
        if upper in VALID_CATEGORIES:
            return upper
    if fid.upper().startswith("DX-"):
        return "DX"
    return "DRIFT"


def normalize_status(raw: str | None) -> str:
    if not raw:
        return "OPEN"
    norm = re.sub(r"[\s-]+", "_", raw.strip().upper())
    aliases = {
        "FIXED": "CLOSED",
        "RESOLVED": "CLOSED",
        "BY_DESIGN": "CLOSED_BY_DESIGN",
        "WAIVED_BY_DESIGN": "CLOSED_BY_DESIGN",
        "WONTFIX": "CLOSED_BY_DESIGN",
    }
    norm = aliases.get(norm, norm)
    return norm if norm in VALID_STATUSES else "OPEN"


def extract_json_blocks(md_path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    text = md_path.read_text(encoding="utf-8", errors="replace")
    for idx, match in enumerate(FINDINGS_BLOCK_RE.finditer(text), start=1):
        raw_json = match.group(1).strip()
        try:
            parsed = json.loads(raw_json)
            if not isinstance(parsed, list):
                errors.append(f"{md_path.name} block #{idx}: expected JSON array")
                continue
            for entry in parsed:
                if isinstance(entry, dict):
                    items.append(entry)
                else:
                    errors.append(f"{md_path.name} block #{idx}: skipped non-object item")
        except json.JSONDecodeError as exc:
            errors.append(f"{md_path.name} block #{idx}: invalid JSON ({exc})")
    return items, errors


def sort_key(item: dict[str, Any]) -> tuple[int, str, str]:
    return (
        SEVERITY_ORDER.get(item.get("severity", "Medium"), 9),
        item.get("category", "DRIFT"),
        str(item.get("id", "")),
    )


def escape_cell(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip() or "-"


def render_summary_markdown(summary: dict[str, Any]) -> str:
    ct = summary["category_totals"]
    st = summary["status_totals"]
    osv = summary["open_severity_totals"]
    lines = [
        "# Documentation & DX Audit Summary",
        "",
        f"- **Overall Status:** **`{summary['overall_status']}`**",
        f"- **Mode / Baseline HEAD:** `{summary.get('mode', 'n/a')}` / `{summary['git'].get('head', 'n/a')}` (`{summary['git'].get('branch', 'n/a')}`)",
        f"- **Detected Version:** `{summary.get('detected_version') or 'n/a'}`",
        f"- **Total Unique Findings:** **{summary['total_findings']}** (`DRIFT`: {ct['DRIFT']}, `DX`: {ct['DX']})",
        "",
        "## Status Totals",
        "",
        "| Status | Count |",
        "| :--- | ---: |",
    ]
    for status in ("OPEN", "CLOSED", "CLOSED_BY_DESIGN", "DEFERRED"):
        lines.append(f"| `{status}` | {st.get(status, 0)} |")

    lines.extend(
        [
            "",
            "## Open Findings by Severity",
            "",
            f"- `High`: **{osv['High']}** | `Medium`: **{osv['Medium']}** | `Low`: **{osv['Low']}**",
        ]
    )

    if summary["sources_scanned"]:
        lines.extend(["", "## Sources Scanned", ""])
        for src in summary["sources_scanned"]:
            lines.append(f"- `{src}`")

    if summary["parse_errors"]:
        lines.extend(["", "## Parse Errors", ""])
        for err in summary["parse_errors"]:
            lines.append(f"- {err}")

    lines.append("")
    return "\n".join(lines)


def render_finding_table(items: list[dict[str, Any]], include_security_note: bool = False) -> list[str]:
    if not items:
        return ["None."]
    if include_security_note:
        lines = [
            "| ID | Category | Severity | Area | Summary | Location | Security Note |",
            "| :--- | :---: | :---: | :--- | :--- | :--- | :--- |",
        ]
        for f in items:
            loc = f.get("code_location") or f.get("doc_location") or "-"
            lines.append(
                f"| `{escape_cell(f['id'])}` | `{escape_cell(f['category'])}` | `{escape_cell(f['severity'])}` | "
                f"{escape_cell(f.get('area', ''))} | {escape_cell(f.get('title') or f.get('summary', ''))} | "
                f"`{escape_cell(loc)}` | {escape_cell(f.get('security_note', ''))} |"
            )
        return lines

    lines = [
        "| ID | Category | Severity | Area | Summary | Doc / Code | Recommendation |",
        "| :--- | :---: | :---: | :--- | :--- | :--- | :--- |",
    ]
    for f in items:
        loc_parts = [p for p in (f.get("doc_location", ""), f.get("code_location", "")) if p]
        loc = " ; ".join(loc_parts) or "-"
        lines.append(
            f"| `{escape_cell(f['id'])}` | `{escape_cell(f['category'])}` | `{escape_cell(f['severity'])}` | "
            f"{escape_cell(f.get('area', ''))} | {escape_cell(f.get('title') or f.get('summary', ''))} | "
            f"`{escape_cell(loc)}` | {escape_cell(f.get('recommendation', ''))} |"
        )
    return lines


def render_handoff_markdown(summary: dict[str, Any]) -> str:
    open_hm = [f for f in summary["findings"] if f["status"] == "OPEN" and f["severity"] in {"High", "Medium"}]
    open_low = [f for f in summary["findings"] if f["status"] == "OPEN" and f["severity"] == "Low"]
    by_design = [f for f in summary["findings"] if f["status"] == "CLOSED_BY_DESIGN"]
    deferred = [f for f in summary["findings"] if f["status"] == "DEFERRED"]
    closed_count = sum(1 for f in summary["findings"] if f["status"] == "CLOSED")

    lines = [
        "# Documentation & DX Handoff",
        "",
        f"- **Generated:** `{summary['generated_at']}`",
        f"- **Overall Status:** **`{summary['overall_status']}`**",
        f"- **Baseline Commit:** `{summary['git'].get('head', 'n/a')}` (`{summary['git'].get('branch', 'n/a')}`)",
        f"- **Detected Version:** `{summary.get('detected_version') or 'n/a'}`",
        "- **Instructions:** Fix real code/doc gaps first (keeping intentional security checks intact), then run `/kl-doc-dx-audit pass2` to verify fixes and generate manuals and offline HTML docs.",
        "",
        f"## Open High / Medium ({len(open_hm)})",
        "",
    ]
    lines.extend(render_finding_table(open_hm))
    lines.extend(["", f"## Open Low ({len(open_low)})", ""])
    lines.extend(render_finding_table(open_low))
    lines.extend(["", f"## Intentional Security-First Decisions (`CLOSED_BY_DESIGN`: {len(by_design)})", ""])
    lines.extend(render_finding_table(by_design, include_security_note=True))
    lines.extend(["", f"## Deferred ({len(deferred)})", ""])
    lines.extend(render_finding_table(deferred))
    lines.extend(
        [
            "",
            f"## Closed ({closed_count})",
            "",
            "Items marked `CLOSED` are retained with their history in `summary.json`.",
            "",
        ]
    )
    if summary["parse_errors"]:
        lines.extend(["## Parse Errors", ""])
        for err in summary["parse_errors"]:
            lines.append(f"- {err}")
        lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Aggregate kl-doc-dx-audit DOC_DX_FINDINGS_JSON blocks (Python stdlib only)."
    )
    parser.add_argument("--audit-dir", default=".audit/doc-dx", help="Path to audit directory. Default: .audit/doc-dx.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Stdout format. Default: markdown.")
    parser.add_argument("--write-summary", action="store_true", help="Write <audit-dir>/summary.json.")
    parser.add_argument("--write-handoff", action="store_true", help="Write <audit-dir>/HANDOFF_DOC_DX.md.")
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args()

    audit_dir = Path(args.audit_dir).resolve()
    if not audit_dir.is_dir():
        print(json.dumps({"error": f"audit-dir does not exist: {audit_dir}"}, ensure_ascii=False))
        return 1

    baseline: dict[str, Any] = {}
    baseline_path = audit_dir / "audit_baseline.json"
    if baseline_path.is_file():
        baseline = json.loads(baseline_path.read_text(encoding="utf-8", errors="replace"))

    findings_map: dict[str, dict[str, Any]] = {}
    sources_scanned: list[str] = []
    parse_errors: list[str] = []

    for filename in REPORT_FILES:
        path = audit_dir / filename
        if not path.is_file():
            continue
        sources_scanned.append(filename)
        rows, errs = extract_json_blocks(path)
        parse_errors.extend(errs)
        for row in rows:
            fid = str(row.get("id") or "").strip()
            if not fid:
                parse_errors.append(f"{filename}: skipped finding with missing id")
                continue
            prev = findings_map.get(fid, {})
            category = normalize_category(row.get("category") or prev.get("category"), fid)
            severity = normalize_severity(row.get("severity") if row.get("severity") else prev.get("severity"))
            status = normalize_status(row.get("status") if row.get("status") else prev.get("status"))
            history = list(prev.get("history", []))
            history.append({"file": filename, "status": status})

            findings_map[fid] = {
                "id": fid,
                "category": category,
                "severity": severity,
                "status": status,
                "area": str(row.get("area") or prev.get("area") or "").strip(),
                "title": str(row.get("title") or prev.get("title") or "").strip(),
                "doc_location": str(row.get("doc_location") or prev.get("doc_location") or "").strip(),
                "code_location": str(row.get("code_location") or prev.get("code_location") or "").strip(),
                "summary": str(row.get("summary") or prev.get("summary") or "").strip(),
                "recommendation": str(row.get("recommendation") or prev.get("recommendation") or "").strip(),
                "security_note": str(row.get("security_note") or prev.get("security_note") or "").strip(),
                "history": history,
            }

    findings = sorted(findings_map.values(), key=sort_key)
    category_totals = {"DRIFT": 0, "DX": 0}
    status_totals = {"OPEN": 0, "CLOSED": 0, "CLOSED_BY_DESIGN": 0, "DEFERRED": 0}
    open_severity_totals = {"High": 0, "Medium": 0, "Low": 0}

    for f in findings:
        category_totals[f["category"]] = category_totals.get(f["category"], 0) + 1
        status_totals[f["status"]] = status_totals.get(f["status"], 0) + 1
        if f["status"] == "OPEN":
            open_severity_totals[f["severity"]] = open_severity_totals.get(f["severity"], 0) + 1

    if status_totals["OPEN"] > 0:
        overall_status = "HOLD_FOR_FIXES"
    elif status_totals["DEFERRED"] > 0:
        overall_status = "PASS_WITH_DEFERRED"
    else:
        overall_status = "PASS"

    summary = {
        "schema_version": 1,
        "skill": "kl-doc-dx-audit",
        "mode": baseline.get("mode", "unknown"),
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "audit_dir": str(audit_dir),
        "detected_version": baseline.get("detected_version"),
        "version_source": baseline.get("version_source"),
        "git": baseline.get("git", {}),
        "sources_scanned": sources_scanned,
        "overall_status": overall_status,
        "total_findings": len(findings),
        "category_totals": category_totals,
        "status_totals": status_totals,
        "open_severity_totals": open_severity_totals,
        "parse_errors": parse_errors,
        "findings": findings,
    }

    if args.write_summary:
        (audit_dir / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    if args.write_handoff:
        (audit_dir / "HANDOFF_DOC_DX.md").write_text(
            render_handoff_markdown(summary),
            encoding="utf-8",
            newline="\n",
        )

    if args.format == "json":
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(render_summary_markdown(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
