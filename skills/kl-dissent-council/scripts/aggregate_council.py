#!/usr/bin/env python3
"""Deterministically aggregate kl-dissent-council Round 1 reports and status."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any

META_BLOCK_RE = re.compile(r"<!--\s*COUNCIL_META\s*(.*?)\s*-->", re.IGNORECASE | re.DOTALL)
FALLBACK_VERDICT_RE = re.compile(
    r"(?:verdict|sodba)\s*[:\-]\s*[`*_]*\s*(CONDITIONAL[_\s]+GO|NO[_\s-]+GO|GO)\b",
    re.IGNORECASE,
)
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
HEADING_OR_BULLET_TAG_RE = re.compile(
    r"^\s*(?:#{1,6}|[-*+]|\d+\.)\s+.*?\b(P0_HARD_BLOCKER|P1_OWNER_TRADEOFF|P2_IMPROVEMENT)\b"
)
UNVERIFIED_RE = re.compile(r"\[UNVERIFIED\]", re.IGNORECASE)
MEMBER_PREFIX_RE = re.compile(r"^([A-Z]\d+)\b")

VALID_VERDICTS = ("GO", "CONDITIONAL_GO", "NO_GO")
SEVERITY_TAGS = ("P0_HARD_BLOCKER", "P1_OWNER_TRADEOFF", "P2_IMPROVEMENT")


def normalize_verdict(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = raw.strip().strip("`*_").strip().upper()
    cleaned = re.sub(r"[\s-]+", "_", cleaned)
    if cleaned in VALID_VERDICTS:
        return cleaned
    return None


def strip_fenced_blocks(text: str) -> list[tuple[int, str]]:
    """Return (1-based line_no, line) tuples excluding fenced code blocks."""
    out: list[tuple[int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for idx, line in enumerate(text.splitlines(), start=1):
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue
        if not in_fence:
            out.append((idx, line))
    return out


def parse_meta(text: str) -> tuple[dict[str, str], str | None]:
    """Parse <!-- COUNCIL_META ... --> block; fall back to verdict regex if absent."""
    match = META_BLOCK_RE.search(text)
    meta: dict[str, str] = {}
    if match:
        for line in match.group(1).splitlines():
            stripped = line.strip()
            if not stripped or ":" not in stripped:
                continue
            key, val = stripped.split(":", 1)
            meta[key.strip().lower()] = val.strip()
        return meta, None
    return meta, "missing_council_meta"


def parse_report(report_path: Path) -> dict[str, Any]:
    text = report_path.read_text(encoding="utf-8", errors="replace")
    meta, warning = parse_meta(text)
    warnings: list[str] = []
    if warning:
        warnings.append(warning)

    stem_match = MEMBER_PREFIX_RE.match(report_path.stem.upper())
    inferred_id = stem_match.group(1) if stem_match else report_path.stem
    member_id = meta.get("id", "").strip().upper() or inferred_id
    cluster = meta.get("cluster", "").strip().upper() or (member_id[0] if re.match(r"^[A-Z]\d+$", member_id) else "")
    role = meta.get("role", "").strip()
    stance = meta.get("stance", "").strip()

    verdict = normalize_verdict(meta.get("verdict"))
    if verdict is None:
        visible_text = "\n".join(line for _, line in strip_fenced_blocks(text))
        fb = FALLBACK_VERDICT_RE.search(visible_text)
        if fb:
            fb_verdict = normalize_verdict(fb.group(1))
            if fb_verdict is not None:
                verdict = fb_verdict
                warnings.append("verdict_parsed_from_fallback")
            else:
                verdict = "UNKNOWN"
                warnings.append("missing_verdict")
        else:
            verdict = "UNKNOWN"
            warnings.append("missing_verdict")

    counts = {tag: 0 for tag in SEVERITY_TAGS}
    unverified_items: list[dict[str, Any]] = []

    for line_no, line in strip_fenced_blocks(text):
        # Count structured finding tags on headings or list items (at most one tag per line, first match wins).
        hb_match = HEADING_OR_BULLET_TAG_RE.match(line)
        if hb_match:
            counts[hb_match.group(1)] += 1
        elif re.search(r"\[(P0_HARD_BLOCKER|P1_OWNER_TRADEOFF|P2_IMPROVEMENT)\]", line):
            # Fallback for standalone bracketed inline tag declarations outside headings/bullets.
            bracket_matches = re.findall(r"\[(P0_HARD_BLOCKER|P1_OWNER_TRADEOFF|P2_IMPROVEMENT)\]", line)
            if len(bracket_matches) == 1:
                counts[bracket_matches[0]] += 1

        if UNVERIFIED_RE.search(line):
            cleaned_line = re.sub(r"^[\s>*+\-#]+", "", line).strip()
            unverified_items.append(
                {
                    "member_id": member_id,
                    "file": report_path.name,
                    "line": line_no,
                    "text": cleaned_line,
                }
            )

    return {
        "id": member_id,
        "cluster": cluster,
        "role": role,
        "stance": stance,
        "file": report_path.name,
        "verdict": verdict,
        "counts": counts,
        "total_findings": sum(counts.values()),
        "unverified_count": len(unverified_items),
        "unverified_items": unverified_items,
        "warnings": warnings,
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append(f"# Council Aggregation - {summary['topic']}")
    lines.append("")
    lines.append(
        f"- **Depth:** `{summary['depth']}` | **Reports:** `{summary['reports_found']}` / `{summary['expected_members']}` "
        f"| **Complete:** `{summary['complete']}`"
    )
    lines.append(f"- **Jurisdiction:** {summary['jurisdiction']}")
    lines.append(
        f"- **Artifacts:** `R2_cross_examination.md`=`{summary['has_round2_log']}` | "
        f"`00_SYNTHESIS_AND_PLAN.md`=`{summary['has_synthesis']}`"
    )
    vt = summary["verdict_totals"]
    lines.append(
        f"- **Verdicts:** `GO`: **{vt['GO']}** | `CONDITIONAL_GO`: **{vt['CONDITIONAL_GO']}** | "
        f"`NO_GO`: **{vt['NO_GO']}** | `UNKNOWN`: **{vt['UNKNOWN']}**"
    )
    ft = summary["finding_totals"]
    lines.append(
        f"- **Findings (raw across reports):** `P0_HARD_BLOCKER`: **{ft['P0_HARD_BLOCKER']}** | "
        f"`P1_OWNER_TRADEOFF`: **{ft['P1_OWNER_TRADEOFF']}** | `P2_IMPROVEMENT`: **{ft['P2_IMPROVEMENT']}** | "
        f"Total: **{ft['total']}**"
    )

    if summary["missing_members"]:
        lines.append(f"- **Missing members:** `{', '.join(summary['missing_members'])}`")
    if summary["unexpected_reports"]:
        lines.append(f"- **Unexpected reports:** `{', '.join(summary['unexpected_reports'])}`")

    lines.append("")
    lines.append("## Member Tally")
    lines.append("")
    lines.append("| ID | Cluster | Role | Verdict | P0 | P1 | P2 | Unverified | File |")
    lines.append("| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |")
    for m in summary["members"]:
        c = m["counts"]
        role_display = m["role"] or "-"
        warn_suffix = f" ({', '.join(m['warnings'])})" if m["warnings"] else ""
        lines.append(
            f"| `{m['id']}` | `{m['cluster'] or '-'}` | {role_display} | `{m['verdict']}` | "
            f"{c['P0_HARD_BLOCKER']} | {c['P1_OWNER_TRADEOFF']} | {c['P2_IMPROVEMENT']} | "
            f"{m['unverified_count']} | `{m['file']}`{warn_suffix} |"
        )

    lines.append("")
    lines.append(f"## `[UNVERIFIED]` Items ({len(summary['unverified_items'])})")
    lines.append("")
    if not summary["unverified_items"]:
        lines.append("None tagged.")
    else:
        for item in summary["unverified_items"]:
            lines.append(f"- `{item['member_id']}` (`{item['file']}:{item['line']}`): {item['text']}")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministically aggregate kl-dissent-council Round 1 reports (Python stdlib only)."
    )
    parser.add_argument("--dir", required=True, help="Council directory containing manifest.json and reports/.")
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format. Default: markdown.",
    )
    parser.add_argument(
        "--write-summary",
        action="store_true",
        help="Write aggregated JSON output to <dir>/summary.json.",
    )
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args()

    council_dir = Path(args.dir).resolve()
    if not council_dir.is_dir():
        print(json.dumps({"error": f"Council directory does not exist: {council_dir}"}, ensure_ascii=False))
        return 1

    manifest_path = council_dir / "manifest.json"
    manifest: dict[str, Any] = {}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    reports_dir = council_dir / "reports"
    report_paths = sorted(reports_dir.glob("*.md")) if reports_dir.is_dir() else []
    parsed_members = [parse_report(p) for p in report_paths]

    # Enrich missing role/stance/cluster from manifest.json when available.
    manifest_members_map: dict[str, dict[str, Any]] = {}
    for mm in manifest.get("members", []):
        if isinstance(mm, dict) and mm.get("id"):
            manifest_members_map[str(mm["id"]).strip().upper()] = mm

    for m in parsed_members:
        mm = manifest_members_map.get(m["id"])
        if mm:
            if not m["role"] and mm.get("role"):
                m["role"] = str(mm["role"]).strip()
            if not m["cluster"] and mm.get("cluster"):
                m["cluster"] = str(mm["cluster"]).strip().upper()
            if not m["stance"] and mm.get("stance"):
                m["stance"] = str(mm["stance"]).strip()

    found_ids = {m["id"] for m in parsed_members}
    expected_ids = [str(mm["id"]).strip().upper() for mm in manifest.get("members", []) if isinstance(mm, dict) and mm.get("id")]
    expected_count = int(manifest.get("expected_members") or (len(expected_ids) if expected_ids else len(parsed_members)))

    missing_members = [eid for eid in expected_ids if eid not in found_ids]
    unexpected_reports = sorted(fid for fid in found_ids if expected_ids and fid not in set(expected_ids))
    complete = (len(parsed_members) >= expected_count) and (not missing_members)

    verdict_totals = {v: 0 for v in VALID_VERDICTS}
    verdict_totals["UNKNOWN"] = 0
    finding_totals = {tag: 0 for tag in SEVERITY_TAGS}
    all_unverified: list[dict[str, Any]] = []

    for m in parsed_members:
        verdict_totals[m["verdict"]] = verdict_totals.get(m["verdict"], 0) + 1
        for tag in SEVERITY_TAGS:
            finding_totals[tag] += m["counts"][tag]
        all_unverified.extend(m["unverified_items"])
    finding_totals["total"] = sum(finding_totals[tag] for tag in SEVERITY_TAGS)

    summary = {
        "schema_version": 1,
        "skill": "kl-dissent-council",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "council_dir": str(council_dir),
        "topic": manifest.get("topic", council_dir.name),
        "depth": manifest.get("depth", "custom"),
        "jurisdiction": manifest.get("jurisdiction", "unspecified"),
        "expected_members": expected_count,
        "reports_found": len(parsed_members),
        "complete": complete,
        "missing_members": missing_members,
        "unexpected_reports": unexpected_reports,
        "has_round2_log": (council_dir / "R2_cross_examination.md").is_file(),
        "has_synthesis": (council_dir / "00_SYNTHESIS_AND_PLAN.md").is_file(),
        "verdict_totals": verdict_totals,
        "finding_totals": finding_totals,
        "unverified_items": all_unverified,
        "members": [
            {k: v for k, v in m.items() if k != "unverified_items"}
            for m in parsed_members
        ],
    }

    if args.write_summary:
        (council_dir / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    if args.format == "json":
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(render_markdown(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
