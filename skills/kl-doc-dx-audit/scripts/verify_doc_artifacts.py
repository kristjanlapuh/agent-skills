#!/usr/bin/env python3
"""Verify Markdown and standalone offline HTML documentation artifacts (Python stdlib only)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SMART_PUNCT_CHARS = "\u201c\u201d\u2018\u2019\u00ab\u00bb\u2014\u2013"
SMART_PUNCT_RE = re.compile(f"[{re.escape(SMART_PUNCT_CHARS)}]")

HYPE_PATTERNS = [
    ("blazing", re.compile(r"\bblazing\b", re.IGNORECASE)),
    ("seamless", re.compile(r"\bseamless(?:ly)?\b", re.IGNORECASE)),
    ("ultra-fast", re.compile(r"\bultra-fast\b", re.IGNORECASE)),
    ("ultra-lightweight", re.compile(r"\bultra-lightweight\b", re.IGNORECASE)),
    ("100% Free", re.compile(r"\b100%\s+free\b", re.IGNORECASE)),
    ("Zero-Dependency", re.compile(r"\bzero-dependency\b", re.IGNORECASE)),
]

SECRET_PATTERNS = [
    ("private_key_header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("openai_like_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
]

PLACEHOLDER_HINTS = (
    "example",
    "dummy",
    "placeholder",
    "redact",
    "replace_with",
    "changeme",
    "change_me",
    "insert_",
    "xxxx",
    "0000",
    "your_",
    "your-",
    "sample",
    "fake",
    "test",
)

CSS_IMPORT_RE = re.compile(r"""@import\s+(?:url\(\s*)?['"]?\s*(https?:|//)""", re.IGNORECASE)
CSS_URL_RE = re.compile(r"""url\(\s*['"]?\s*(https?:|//)""", re.IGNORECASE)
BORDER_RADIUS_DECL_RE = re.compile(r"border-radius\s*:\s*([^;}{]+)", re.IGNORECASE)
PX_VAL_RE = re.compile(r"(\d+(?:\.\d+)?)\s*px\b", re.IGNORECASE)
EXTERNAL_SCHEME_RE = re.compile(r"^\s*(?:https?:)?//", re.IGNORECASE)


class OfflineHTMLInspector(HTMLParser):
    """Parse HTML structure, external resource references, anchors, and inline style blocks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.has_meta_charset = False
        self.has_meta_viewport = False
        self.main_count = 0
        self.nav_count = 0
        self.h1_count = 0
        self.ids: set[str] = set()
        self.internal_hrefs: list[str] = []
        self.external_resources: list[str] = []
        self.style_blocks: list[str] = []
        self._in_style = False
        self._style_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        el_id = attr_map.get("id", "").strip()
        if el_id:
            self.ids.add(el_id)

        if t == "meta":
            if attr_map.get("charset", "").strip().lower() == "utf-8":
                self.has_meta_charset = True
            if attr_map.get("name", "").strip().lower() == "viewport":
                self.has_meta_viewport = True
        elif t == "main":
            self.main_count += 1
        elif t == "nav":
            self.nav_count += 1
        elif t == "h1":
            self.h1_count += 1
        elif t == "style":
            self._in_style = True
            self._style_buf = []

        if t == "a":
            href = attr_map.get("href", "").strip()
            if href.startswith("#") and len(href) > 1 and href.lower() != "#top":
                self.internal_hrefs.append(href[1:])
        elif t in ("script", "img", "source", "iframe", "audio", "video"):
            src = attr_map.get("src", "").strip()
            if src and EXTERNAL_SCHEME_RE.match(src):
                self.external_resources.append(f"<{t} src=\"{src}\">")
            srcset = attr_map.get("srcset", "").strip()
            if srcset:
                for candidate in srcset.split(","):
                    url_part = candidate.strip().split(" ", 1)[0]
                    if EXTERNAL_SCHEME_RE.match(url_part):
                        self.external_resources.append(f"<{t} srcset=\"{url_part}\">")
        elif t == "link":
            rel = {r.strip().lower() for r in attr_map.get("rel", "").split()}
            href = attr_map.get("href", "").strip()
            if href and EXTERNAL_SCHEME_RE.match(href) and (
                rel & {"stylesheet", "preload", "prefetch", "icon", "shortcut", "apple-touch-icon", "modulepreload"}
            ):
                self.external_resources.append(f"<link rel=\"{' '.join(sorted(rel))}\" href=\"{href}\">")

        inline_style = attr_map.get("style", "")
        if inline_style:
            if CSS_URL_RE.search(inline_style):
                self.external_resources.append("inline style url(http...)")
            self.style_blocks.append(f"__INLINE__ {inline_style}")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style" and self._in_style:
            self.style_blocks.append("".join(self._style_buf))
            self._in_style = False
            self._style_buf = []

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_buf.append(data)


def parse_forbidden_terms(raw_values: list[str] | None) -> list[str]:
    terms: list[str] = []
    for raw in raw_values or []:
        for part in raw.split(","):
            item = part.strip()
            if item:
                terms.append(item)
    return terms


def collect_target_files(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()
    for raw in paths:
        p = Path(raw).resolve()
        if p.is_file():
            if p.suffix.lower() in {".md", ".html"} and p not in seen:
                found.append(p)
                seen.add(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in {".md", ".html"} and child not in seen:
                    found.append(child)
                    seen.add(child)
    return found


def check_secrets(text: str) -> list[str]:
    hits: list[str] = []
    for name, regex in SECRET_PATTERNS:
        for match in regex.finditer(text):
            val = match.group(0)
            low = val.lower()
            if name != "private_key_header" and any(hint in low for hint in PLACEHOLDER_HINTS):
                continue
            hits.append(f"{name} ({val[:12]}...)")
            break
    return hits


def check_html(
    text: str,
    check_capsule: bool,
) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    parser = OfflineHTMLInspector()
    parser.feed(text)
    parser.close()

    # Check CSS external references inside <style> blocks.
    for block in parser.style_blocks:
        if block.startswith("__INLINE__ "):
            continue
        if CSS_IMPORT_RE.search(block):
            parser.external_resources.append("CSS @import external URL")
        if CSS_URL_RE.search(block):
            parser.external_resources.append("CSS url() external URL")

    if parser.external_resources:
        sample = "; ".join(parser.external_resources[:3])
        checks.append({"check": "html_offline_assets", "status": "FAIL", "detail": f"External resource(s): {sample}"})
    else:
        checks.append({"check": "html_offline_assets", "status": "PASS", "detail": "Zero external assets"})

    semantic_issues: list[str] = []
    if not parser.has_meta_charset:
        semantic_issues.append("missing <meta charset=\"utf-8\">")
    if not parser.has_meta_viewport:
        semantic_issues.append("missing <meta name=\"viewport\">")
    if parser.main_count != 1:
        semantic_issues.append(f"expected 1 <main>, found {parser.main_count}")
    if parser.nav_count < 1:
        semantic_issues.append("missing <nav>")
    if parser.h1_count != 1:
        semantic_issues.append(f"expected 1 <h1>, found {parser.h1_count}")
    if semantic_issues:
        checks.append({"check": "html_semantics", "status": "FAIL", "detail": "; ".join(semantic_issues)})
    else:
        checks.append({"check": "html_semantics", "status": "PASS", "detail": "charset, viewport, 1 <main>, <nav>, 1 <h1>"})

    broken_anchors = sorted({h for h in parser.internal_hrefs if h not in parser.ids})
    if broken_anchors:
        sample = ", ".join(f"#{a}" for a in broken_anchors[:5])
        checks.append({"check": "html_anchors", "status": "FAIL", "detail": f"Broken internal anchor(s): {sample}"})
    else:
        checks.append({"check": "html_anchors", "status": "PASS", "detail": f"All {len(set(parser.internal_hrefs))} unique #anchors resolve"})

    if check_capsule:
        capsule_hits: list[str] = []
        for block in parser.style_blocks:
            for decl in BORDER_RADIUS_DECL_RE.finditer(block):
                val_expr = decl.group(1)
                for px_match in PX_VAL_RE.finditer(val_expr):
                    if float(px_match.group(1)) >= 99.0:
                        capsule_hits.append(f"border-radius: {val_expr.strip()}")
                        break
        if capsule_hits:
            sample = "; ".join(capsule_hits[:3])
            checks.append({"check": "css_no_capsule_radius", "status": "FAIL", "detail": f"Large border-radius: {sample}"})
        else:
            checks.append({"check": "css_no_capsule_radius", "status": "PASS", "detail": "No border-radius >= 99px"})

    return checks


def verify_file(
    path: Path,
    args: argparse.Namespace,
    forbidden_terms: list[str],
    require_version_here: bool,
) -> dict[str, Any]:
    raw = path.read_bytes()
    checks: list[dict[str, str]] = []

    if raw.startswith(b"\xef\xbb\xbf"):
        checks.append({"check": "utf8_no_bom", "status": "FAIL", "detail": "UTF-8 BOM detected"})
    else:
        checks.append({"check": "utf8_no_bom", "status": "PASS", "detail": "No BOM"})

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        checks.append({"check": "utf8_valid", "status": "FAIL", "detail": str(exc)})
        return {"file": str(path), "checks": checks, "failed": True}

    if b"\r\n" in raw:
        checks.append({"check": "lf_endings", "status": "FAIL", "detail": "CRLF line endings detected"})
    else:
        checks.append({"check": "lf_endings", "status": "PASS", "detail": "LF only"})

    if args.ascii_only:
        non_ascii_pos = next((i for i, b in enumerate(raw) if b > 127), None)
        if non_ascii_pos is not None:
            ch = text[len(raw[:non_ascii_pos].decode("utf-8", errors="ignore"))]
            checks.append({"check": "ascii_only", "status": "FAIL", "detail": f"Non-ASCII byte at offset {non_ascii_pos} ({repr(ch)})"})
        else:
            checks.append({"check": "ascii_only", "status": "PASS", "detail": "Pure ASCII"})

    if not args.allow_smart_punct:
        sp_matches = sorted(set(SMART_PUNCT_RE.findall(text)))
        if sp_matches:
            rendered = " ".join(f"U+{ord(c):04X}" for c in sp_matches)
            checks.append({"check": "plain_punctuation", "status": "FAIL", "detail": f"Smart quotes/dashes found: {rendered}"})
        else:
            checks.append({"check": "plain_punctuation", "status": "PASS", "detail": "Straight quotes and ASCII hyphens"})

    if args.strict_prose:
        hype_hits = [label for label, regex in HYPE_PATTERNS if regex.search(text)]
        if hype_hits:
            checks.append({"check": "strict_prose", "status": "FAIL", "detail": f"Hype term(s): {', '.join(hype_hits)}"})
        else:
            checks.append({"check": "strict_prose", "status": "PASS", "detail": "No flagged hype terms"})

    secret_hits = check_secrets(text)
    if secret_hits:
        checks.append({"check": "no_secrets", "status": "FAIL", "detail": f"Possible secret(s): {', '.join(secret_hits)}"})
    else:
        checks.append({"check": "no_secrets", "status": "PASS", "detail": "No secret patterns detected"})

    if forbidden_terms:
        low_text = text.lower()
        found_terms = [t for t in forbidden_terms if t.lower() in low_text]
        if found_terms:
            checks.append({"check": "forbidden_terms", "status": "FAIL", "detail": f"Found: {', '.join(found_terms)}"})
        else:
            checks.append({"check": "forbidden_terms", "status": "PASS", "detail": "None found"})

    if require_version_here and args.expected_version:
        if args.expected_version in text:
            checks.append({"check": "expected_version", "status": "PASS", "detail": f"Contains {args.expected_version}"})
        else:
            checks.append({"check": "expected_version", "status": "FAIL", "detail": f"Missing version string: {args.expected_version}"})

    if path.suffix.lower() == ".html":
        checks.extend(check_html(text, check_capsule=args.no_capsule_radius))

    failed = any(c["status"] == "FAIL" for c in checks)
    return {"file": str(path), "checks": checks, "failed": failed}


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Documentation Artifact Verification",
        "",
        f"- **Files Checked:** {report['files_checked']}",
        f"- **Files Passed:** {report['files_passed']}",
        f"- **Files Failed:** {report['files_failed']}",
        "",
        "| File | Check | Status | Detail |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for entry in report["results"]:
        fname = Path(entry["file"]).name
        for c in entry["checks"]:
            detail = c["detail"].replace("|", "\\|")
            lines.append(f"| `{fname}` | `{c['check']}` | `{c['status']}` | {detail} |")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify Markdown and standalone offline HTML documentation artifacts (Python stdlib only)."
    )
    parser.add_argument("--paths", nargs="+", required=True, help="One or more files or directories to verify.")
    parser.add_argument("--expected-version", default=None, help="Verify this version string appears in HTML docs (or single checked file).")
    parser.add_argument("--forbidden-terms", action="append", default=[], help="Comma-separated or repeatable terms that must not appear.")
    parser.add_argument("--ascii-only", action="store_true", help="Fail if any file contains non-ASCII bytes.")
    parser.add_argument("--allow-smart-punct", action="store_true", help="Disable failure on curly quotes and em/en-dashes.")
    parser.add_argument(
        "--no-capsule-radius",
        action="store_true",
        help="Check CSS border-radius declarations in HTML <style> blocks for values >= 99px (ignores non-radius properties such as left: -9999px).",
    )
    parser.add_argument("--strict-prose", action="store_true", help="Flag common marketing hype terms.")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Output format. Default: markdown.")
    parser.add_argument("--fail-on-error", action="store_true", help="Exit with code 1 if any check fails.")
    return parser


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args()

    files = collect_target_files(args.paths)
    if not files:
        print(json.dumps({"error": "No .md or .html files found in --paths"}, ensure_ascii=False))
        return 1

    forbidden_terms = parse_forbidden_terms(args.forbidden_terms)
    single_file = len(files) == 1
    results = [
        verify_file(
            path=f,
            args=args,
            forbidden_terms=forbidden_terms,
            require_version_here=bool(args.expected_version and (single_file or f.suffix.lower() == ".html")),
        )
        for f in files
    ]

    files_failed = sum(1 for r in results if r["failed"])
    report = {
        "schema_version": 1,
        "skill": "kl-doc-dx-audit",
        "files_checked": len(results),
        "files_passed": len(results) - files_failed,
        "files_failed": files_failed,
        "results": results,
    }

    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(render_markdown(report))

    if args.fail_on_error and files_failed > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
