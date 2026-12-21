#!/usr/bin/env python3
"""Fetch a public web page into <sessionDir>/raw/ as clean Markdown with anti-bot detection."""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from session_lib import atomic_write_text, configure_utf8, ensure_session, get_sessions_root, slugify, utc_iso

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
BLOCK_STATUS_CODES = {401, 403, 429, 451}
ANTI_BOT_MARKERS = (
    "cf-turnstile",
    "challenges.cloudflare.com",
    "just a moment...",
    "g-recaptcha",
    "hcaptcha",
    "captcha-delivery",
    "verify you are human",
    "attention required! | cloudflare",
)

SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "nav", "header", "footer", "aside", "form"}
BLOCK_TAGS = {"p", "div", "section", "article", "main", "li", "tr", "br", "hr", "blockquote", "pre", "h1", "h2", "h3", "h4", "h5", "h6"}


class CleanHTMLToMarkdown(HTMLParser):
    """Stdlib HTML-to-Markdown extractor that drops nav/header/footer/aside noise."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.in_title = False
        self.in_heading = 0
        self.in_li = False
        self.title_parts: list[str] = []
        self.description = ""
        self.canonical = ""
        self.out: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if t == "meta":
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            if (name == "description" or prop == "og:description") and not self.description:
                self.description = attr_map.get("content", "").strip()
            return
        if t == "link":
            rel = attr_map.get("rel", "").lower()
            if "canonical" in rel.split() and not self.canonical:
                self.canonical = attr_map.get("href", "").strip()
            return
        if t == "title" and self.skip_depth == 0:
            self.in_title = True
            return
        if t in SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return
        if t in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.in_heading = int(t[1])
            self.out.append("\n\n" + "#" * self.in_heading + " ")
        elif t == "li":
            self.in_li = True
            self.out.append("\n- ")
        elif t == "br":
            self.out.append("\n")
        elif t == "hr":
            self.out.append("\n\n---\n\n")
        elif t in BLOCK_TAGS:
            self.out.append("\n\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self.in_title = False
            return
        if t in SKIP_TAGS and self.skip_depth > 0:
            self.skip_depth -= 1
            return
        if self.skip_depth > 0:
            return
        if t in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.in_heading = 0
            self.out.append("\n\n")
        elif t == "li":
            self.in_li = False
            self.out.append("\n")
        elif t in BLOCK_TAGS:
            self.out.append("\n")

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
            return
        if self.skip_depth > 0:
            return
        text = re.sub(r"[ \t\r\f\v]+", " ", data)
        if text.strip():
            self.out.append(text)

    def markdown(self) -> str:
        raw = "".join(self.out)
        lines = [ln.strip() for ln in raw.splitlines()]
        collapsed: list[str] = []
        blank_run = 0
        for ln in lines:
            if not ln:
                blank_run += 1
                if blank_run <= 1:
                    collapsed.append("")
            else:
                blank_run = 0
                collapsed.append(ln)
        return "\n".join(collapsed).strip()


def detect_block(status_code: int, html: str) -> Optional[str]:
    if status_code in BLOCK_STATUS_CODES:
        return f"HTTP {status_code}"
    low = (html or "")[:20000].lower()
    for marker in ANTI_BOT_MARKERS:
        if marker in low:
            return f"anti-bot marker: {marker}"
    return None


def _strip_layout_noise(html: str) -> str:
    cleaned = html
    for tag in ("nav", "header", "footer", "aside", "form", "noscript"):
        cleaned = re.sub(rf"<{tag}\b[^>]*>.*?</{tag}>", " ", cleaned, flags=re.I | re.S)
    return cleaned


def extract_markdown(html: str) -> dict[str, str]:
    cleaned_html = _strip_layout_noise(html)
    parser = CleanHTMLToMarkdown()
    parser.feed(cleaned_html)
    title = re.sub(r"\s+", " ", unescape("".join(parser.title_parts))).strip()
    description = re.sub(r"\s+", " ", unescape(parser.description)).strip()
    canonical = parser.canonical.strip()

    body = ""
    extractor = "stdlib"
    try:
        import trafilatura  # type: ignore

        extracted = trafilatura.extract(cleaned_html, output_format="markdown", include_links=True)
        if extracted and extracted.strip():
            body = extracted.strip()
            extractor = "trafilatura"
    except Exception:
        pass

    if not body:
        body = parser.markdown()

    return {
        "title": title,
        "description": description,
        "canonical": canonical,
        "body": body,
        "extractor": extractor,
    }


def fetch_url(url: str, timeout: float = 15.0) -> tuple[int, str, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status_code = getattr(resp, "status", 200)
            final_url = resp.geturl() or url
            ctype = resp.headers.get("Content-Type", "")
            charset = "utf-8"
            m = re.search(r"charset=([A-Za-z0-9._-]+)", ctype, re.I)
            if m:
                charset = m.group(1)
            raw_bytes = resp.read()
            html = raw_bytes.decode(charset, errors="replace")
            return status_code, final_url, ctype, html
    except urllib.error.HTTPError as e:
        raw_bytes = e.read() if e.fp else b""
        html = raw_bytes.decode("utf-8", errors="replace")
        return e.code, getattr(e, "url", url) or url, "", html


def main() -> None:
    configure_utf8()
    parser = argparse.ArgumentParser(description="Fetch a public URL into <sessionDir>/raw/ as clean Markdown.")
    parser.add_argument("url")
    parser.add_argument("--session", default=None, help="Existing or target session directory.")
    parser.add_argument("--conversation-id", default=None, help="Conversation ID (ensures single folder per session).")
    parser.add_argument("--sessions-dir", default=None, help="Override sessions root (or RESEARCH_SESSIONS_DIR).")
    parser.add_argument("--timeout", type=float, default=15.0)
    parser.add_argument("--max-chars", type=int, default=80000)
    args = parser.parse_args()

    try:
        status_code, final_url, ctype, html = fetch_url(args.url, timeout=args.timeout)
    except Exception as e:
        print(json.dumps({"ok": False, "blocked": False, "url": args.url, "error": str(e)}, ensure_ascii=False))
        raise SystemExit(1)

    block_reason = detect_block(status_code, html)
    if block_reason:
        print(
            json.dumps(
                {
                    "ok": False,
                    "blocked": True,
                    "status": status_code,
                    "url": args.url,
                    "finalUrl": final_url,
                    "reason": block_reason,
                },
                ensure_ascii=False,
            )
        )
        return

    if ctype and "pdf" in ctype.lower():
        print(
            json.dumps(
                {
                    "ok": False,
                    "blocked": False,
                    "status": status_code,
                    "url": args.url,
                    "reason": "Binary PDF response (use a dedicated PDF reader instead).",
                },
                ensure_ascii=False,
            )
        )
        return

    extracted = extract_markdown(html)
    body = extracted["body"]
    if len(body) > args.max_chars:
        body = body[: args.max_chars] + "\n\n[... truncated ...]"

    sessions_root = get_sessions_root(args.sessions_dir)
    session_dir, meta = ensure_session(
        sessions_root=sessions_root,
        conversation_id=args.conversation_id,
        session_dir=args.session,
        create=True,
    )

    raw_dir = session_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    ts_prefix = datetime.now().strftime("%H%M%S")
    fname = f"{ts_prefix}_{slugify(extracted['title'] or final_url, max_len=48, fallback='page')}.md"
    raw_path = raw_dir / fname
    rel_raw = f"raw/{fname}"

    canonical_url = extracted["canonical"] or final_url
    header_lines = [
        f"# {extracted['title'] or final_url}",
        "",
        f"- URL: {args.url}",
        f"- Canonical URL: {canonical_url}",
        f"- Fetched: {utc_iso()}",
        f"- HTTP status: {status_code}",
        f"- Extractor: {extracted['extractor']}",
    ]
    if extracted["description"]:
        header_lines.append(f"- Description: {extracted['description']}")
    header_lines.extend(["", "---", "", body, ""])
    atomic_write_text(raw_path, "\n".join(header_lines))

    print(
        json.dumps(
            {
                "ok": True,
                "blocked": False,
                "status": status_code,
                "url": args.url,
                "canonicalUrl": canonical_url,
                "title": extracted["title"],
                "extractor": extracted["extractor"],
                "sessionDir": str(session_dir),
                "conversationId": meta["conversationId"],
                "rawFile": rel_raw,
                "chars": len(body),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
