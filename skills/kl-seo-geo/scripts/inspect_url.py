#!/usr/bin/env python3
"""Read-only SEO/GEO URL inspector using only the Python 3.10+ standard library.

Default (single URL):
  Checks canonical redirects (www vs apex), HTTP Link hreflang headers, gzip
  compression and security headers (HSTS, Cache-Control, X-Content-Type-Options),
  HTML size, active noindex directives, SSR text presence, title/meta/viewport/
  canonical/hreflang/Open Graph/Twitter tags, H1-H3 structure, images missing
  alt, JSON-LD blocks, data-nosnippet on header/nav/footer, /robots.txt, and
  optional /llms.txt.

Optional flags:
  --sitemap-sample N   Sample up to N URLs (max 25) from the site's XML sitemap
                       to spot broken URLs, duplicate titles/descriptions, and
                       inherited root canonicals (rate-limited).
  --check-links        Check up to --max-links (default 15, max 30) internal
                       links with HEAD (GET on 405) using a slow polite delay
                       (default 1.2s, min 0.5s) and automatic abort on 403/429.
  --pagespeed          Query Google PageSpeed Insights v5 API (documented,
                       long-standing; optional PAGESPEED_API_KEY env var).
  --save-baseline FILE Save inspection JSON as a regression baseline.
  --diff-baseline FILE Compare current run against a saved JSON baseline.
  --check-gsc-mcp      Unauthenticated health check of Google's undocumented
                       Search Console MCP endpoint (initialize, tools/list,
                       OAuth metadata, GENERATIVE_AI scope availability).

Detects HTTP 401/403/429/451 and common anti-bot challenge pages honestly
without attempting any bypass.
"""

from __future__ import annotations

import argparse
import datetime
import gzip
import html
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import Any

DEFAULT_UA = (
    "Mozilla/5.0 (compatible; kl-seo-geo-inspector/1.1; "
    "+https://github.com/kristjanlapuh/agent-skills)"
)
KEY_AI_BOTS = (
    "Googlebot",
    "Google-Extended",
    "OAI-SearchBot",
    "ChatGPT-User",
    "PerplexityBot",
    "Perplexity-User",
    "Claude-SearchBot",
    "Claude-User",
    "DuckAssistBot",
    "Google-CloudVertexBot",
    "GPTBot",
    "ClaudeBot",
    "Applebot-Extended",
)
BLOCK_STATUS_CODES = {401, 403, 429, 451}
ANTI_BOT_MARKERS = (
    "cf-browser-verification",
    "__cf_chl_opt",
    "attention required! | cloudflare",
    "just a moment...",
    "checking your browser before accessing",
    "verify you are human",
    "g-recaptcha",
    "h-captcha",
    "cf-turnstile",
)
ARTICLE_TYPES = {"Article", "BlogPosting", "NewsArticle", "TechArticle"}
ARTICLE_RECOMMENDED_FIELDS = (
    "image",
    "datePublished",
    "dateModified",
    "mainEntityOfPage",
    "author",
    "publisher",
)
PSI_ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
GSC_MCP_URL = "https://searchconsole.googleapis.com/mcp"
GSC_MCP_OAUTH_META_URL = (
    "https://searchconsole.googleapis.com/.well-known/oauth-protected-resource/mcp"
)
MIN_DELAY_SECONDS = 0.5
DEFAULT_DELAY_SECONDS = 1.2
MAX_SITEMAP_SAMPLE = 25
MAX_INTERNAL_LINKS = 30
HTML_SIZE_WARN_BYTES = 2_000_000


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


class _TrackingRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self) -> None:
        super().__init__()
        self.chain: list[dict[str, Any]] = []

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.chain.append(
            {
                "status": code,
                "from": req.full_url,
                "to": urllib.parse.urljoin(req.full_url, newurl),
            }
        )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _PageParser(HTMLParser):
    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        base_parsed = urllib.parse.urlparse(base_url) if base_url else None
        self.base_origin = (
            f"{base_parsed.scheme.lower()}://{base_parsed.netloc.lower()}"
            if base_parsed and base_parsed.netloc
            else ""
        )
        self.in_title = False
        self.in_script_ld = False
        self.skip_text_depth = 0
        self.in_body = False
        self.current_heading: str | None = None
        self.heading_parts: list[str] = []
        self.title_parts: list[str] = []
        self.ld_parts: list[str] = []
        self.json_ld_raw: list[str] = []
        self.meta_description: list[str] = []
        self.meta_robots: list[str] = []
        self.meta_googlebot: list[str] = []
        self.meta_viewport: list[str] = []
        self.canonicals: list[str] = []
        self.hreflangs: list[dict[str, str]] = []
        self.og: dict[str, str] = {}
        self.twitter: dict[str, str] = {}
        self.rss_links: list[str] = []
        self.h1_texts: list[str] = []
        self.heading_counts: dict[str, int] = {"h1": 0, "h2": 0, "h3": 0}
        self.images_total = 0
        self.images_missing_alt = 0
        self.internal_links: list[str] = []
        self._seen_links: set[str] = set()
        self.nosnippet_landmarks: dict[str, bool] = {
            "header": False,
            "nav": False,
            "footer": False,
        }
        self.seen_landmarks: dict[str, bool] = {
            "header": False,
            "nav": False,
            "footer": False,
        }
        self.spa_roots: list[str] = []
        self.body_text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v if v is not None else "") for k, v in attrs}

        if tag == "title" and self.skip_text_depth == 0:
            self.in_title = True
        elif tag == "body":
            self.in_body = True
        elif tag in ("script", "style", "noscript", "svg"):
            self.skip_text_depth += 1
            if tag == "script" and "ld+json" in attr_map.get("type", "").lower():
                self.in_script_ld = True
                self.ld_parts = []
        elif tag in ("h1", "h2", "h3") and self.skip_text_depth == 0:
            self.heading_counts[tag] += 1
            if tag == "h1":
                self.current_heading = "h1"
                self.heading_parts = []
        elif tag == "img" and self.skip_text_depth == 0:
            self.images_total += 1
            alt_val = attrs_get_raw(attrs, "alt")
            if alt_val is None or alt_val.strip() == "":
                self.images_missing_alt += 1
        elif tag == "a" and self.base_origin:
            raw_href = attr_map.get("href", "").strip()
            if raw_href and not raw_href.startswith(
                ("#", "mailto:", "tel:", "javascript:", "data:")
            ):
                resolved = urllib.parse.urljoin(self.base_url, raw_href)
                resolved, _ = urllib.parse.urldefrag(resolved)
                rp = urllib.parse.urlparse(resolved)
                origin = f"{rp.scheme.lower()}://{rp.netloc.lower()}"
                if (
                    origin == self.base_origin
                    and rp.scheme in ("http", "https")
                    and resolved not in self._seen_links
                ):
                    self._seen_links.add(resolved)
                    self.internal_links.append(resolved)
        elif tag == "meta":
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            content = attr_map.get("content", "").strip()
            if name == "description" and content:
                self.meta_description.append(content)
            elif name == "robots" and content:
                self.meta_robots.append(content)
            elif name == "googlebot" and content:
                self.meta_googlebot.append(content)
            elif name == "viewport" and content:
                self.meta_viewport.append(content)
            if prop.startswith("og:") and content:
                self.og.setdefault(prop, content)
            if name.startswith("twitter:") and content:
                self.twitter.setdefault(name, content)
        elif tag == "link":
            rel_tokens = set(attr_map.get("rel", "").lower().split())
            href = attr_map.get("href", "").strip()
            if "canonical" in rel_tokens and href:
                self.canonicals.append(href)
            if "alternate" in rel_tokens and "hreflang" in attr_map and href:
                self.hreflangs.append(
                    {"hreflang": attr_map["hreflang"], "href": href}
                )
            if (
                "alternate" in rel_tokens
                and attr_map.get("type", "").lower()
                in ("application/rss+xml", "application/atom+xml")
                and href
            ):
                self.rss_links.append(href)

        if tag in self.seen_landmarks:
            self.seen_landmarks[tag] = True
            if "data-nosnippet" in attr_map:
                self.nosnippet_landmarks[tag] = True

        if tag == "div" and attr_map.get("id") in ("root", "app", "__next", "__nuxt"):
            self.spa_roots.append(attr_map["id"])

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title" and self.in_title:
            self.in_title = False
        elif tag == "body":
            self.in_body = False
        elif tag == "h1" and self.current_heading == "h1":
            text = " ".join(" ".join(self.heading_parts).split()).strip()
            if text and len(self.h1_texts) < 5:
                self.h1_texts.append(text)
            self.current_heading = None
            self.heading_parts = []
        elif tag in ("script", "style", "noscript", "svg"):
            if self.skip_text_depth > 0:
                self.skip_text_depth -= 1
            if tag == "script" and self.in_script_ld:
                raw = "".join(self.ld_parts).strip()
                if raw:
                    self.json_ld_raw.append(raw)
                self.in_script_ld = False
                self.ld_parts = []

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.current_heading == "h1":
            self.heading_parts.append(data)
        if self.in_script_ld:
            self.ld_parts.append(data)
        if self.in_body and self.skip_text_depth == 0:
            stripped = data.strip()
            if stripped:
                self.body_text_parts.append(stripped)


def attrs_get_raw(attrs: list[tuple[str, str | None]], target: str) -> str | None:
    for k, v in attrs:
        if k.lower() == target:
            return "" if v is None else v
    return None


def _normalize_url(raw_url: str) -> str:
    url = raw_url.strip()
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url
    parsed = urllib.parse.urlparse(url)
    if not parsed.netloc:
        raise ValueError(f"Invalid URL: {raw_url!r}")
    return url


def _decode_body(raw_bytes: bytes, headers: Any) -> str:
    encoding = (headers.get("Content-Encoding", "") if hasattr(headers, "get") else "").lower()
    if "gzip" in encoding:
        try:
            raw_bytes = gzip.decompress(raw_bytes)
        except OSError:
            pass
    charset = headers.get_content_charset() if hasattr(headers, "get_content_charset") else None
    return raw_bytes.decode(charset or "utf-8", errors="replace")


def _detect_duplicate_suffix(title: str) -> str | None:
    if not title:
        return None
    parts = [p.strip() for p in re.split(r"\s*[|\-\u2013\u2014]\s*", title) if p.strip()]
    if len(parts) >= 3 and parts[-1].lower() == parts[-2].lower():
        return parts[-1]
    return None


def _detect_noindex(meta_robots: list[str], meta_googlebot: list[str], x_robots_tag: str | None) -> bool:
    combined = " ".join(meta_robots + meta_googlebot + ([x_robots_tag] if x_robots_tag else [])).lower()
    return bool(re.search(r"\b(noindex|none)\b", combined))


def _parse_json_ld(blocks: list[str]) -> dict[str, Any]:
    types: list[str] = []
    errors: list[str] = []
    incomplete_articles: list[dict[str, Any]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                _walk(item)
            return
        if not isinstance(node, dict):
            return
        node_type = node.get("@type")
        found_types: list[str] = []
        if isinstance(node_type, str):
            found_types.append(node_type)
        elif isinstance(node_type, list):
            found_types.extend(str(t) for t in node_type)
        types.extend(found_types)

        if any(t in ARTICLE_TYPES for t in found_types):
            missing = [f for f in ARTICLE_RECOMMENDED_FIELDS if not node.get(f)]
            if missing:
                incomplete_articles.append({"types": found_types, "missing": missing})
        if "@graph" in node:
            _walk(node["@graph"])

    for idx, raw in enumerate(blocks, start=1):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"block {idx}: {exc.msg} (line {exc.lineno})")
            continue
        _walk(data)

    dedup_types = list(dict.fromkeys(types))
    return {
        "block_count": len(blocks),
        "types": dedup_types,
        "has_website_schema": "WebSite" in dedup_types,
        "incomplete_articles": incomplete_articles,
        "parse_errors": errors,
    }


def _extract_link_headers(headers: Any) -> dict[str, Any]:
    raw_links = headers.get_all("Link") if hasattr(headers, "get_all") else []
    raw_links = raw_links or []
    hreflang_entries: list[str] = []
    for header in raw_links:
        for part in header.split(","):
            if "hreflang" in part.lower():
                hreflang_entries.append(part.strip())
    return {
        "raw": raw_links,
        "has_hreflang_in_header": bool(hreflang_entries),
        "hreflang_entries": hreflang_entries,
    }


def _is_anti_bot_html(body_text: str, title: str) -> str | None:
    sample = (title + "\n" + body_text[:4000]).lower()
    for marker in ANTI_BOT_MARKERS:
        if marker in sample:
            return marker
    return None


def _fetch_no_redirect(url: str, timeout: int, user_agent: str, method: str = "GET") -> dict[str, Any]:
    opener = urllib.request.build_opener(_NoRedirectHandler())
    req = urllib.request.Request(url, headers={"User-Agent": user_agent}, method=method)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return {
                "url": url,
                "status": resp.status,
                "location": resp.headers.get("Location"),
            }
    except urllib.error.HTTPError as exc:
        return {
            "url": url,
            "status": exc.code,
            "location": exc.headers.get("Location") if exc.headers else None,
        }
    except Exception as exc:  # noqa: BLE001
        return {"url": url, "status": None, "location": None, "error": str(exc)}


def _check_sibling_host(url: str, timeout: int, user_agent: str) -> dict[str, Any]:
    parsed = urllib.parse.urlparse(url)
    host = parsed.netloc
    sibling_host = host[4:] if host.lower().startswith("www.") else "www." + host
    sibling_url = urllib.parse.urlunparse((parsed.scheme or "https", sibling_host, "/", "", "", ""))
    res = _fetch_no_redirect(sibling_url, timeout, user_agent)
    status = res.get("status")
    location = res.get("location")
    res["clean_permanent_redirect"] = status in (301, 308) and bool(location)
    return res


def _fetch_aux(url: str, timeout: int, user_agent: str, max_bytes: int = 200_000) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": user_agent, "Accept-Encoding": "gzip"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(max_bytes)
            text = _decode_body(raw, resp.headers)
            return {"url": url, "status": resp.status, "bytes": len(raw), "text": text}
    except urllib.error.HTTPError as exc:
        return {
            "url": url,
            "status": exc.code,
            "bytes": 0,
            "text": "",
            "blocked": exc.code in BLOCK_STATUS_CODES,
        }
    except Exception as exc:  # noqa: BLE001
        return {"url": url, "status": None, "bytes": 0, "text": "", "error": str(exc)}


def _summarize_robots(data: dict[str, Any]) -> dict[str, Any]:
    if data.get("status") != 200:
        return {
            "url": data["url"],
            "status": data.get("status"),
            "present": False,
            "blocked": data.get("blocked", False),
            "error": data.get("error"),
        }
    text = data["text"]
    sitemaps = re.findall(r"(?im)^\s*Sitemap:\s*(\S+)", text)
    bot_mentions: dict[str, str] = {}
    current_agents: list[str] = []
    rules: dict[str, list[str]] = {}
    for line in text.splitlines():
        clean = line.split("#", 1)[0].strip()
        if not clean or ":" not in clean:
            if not clean:
                current_agents = []
            continue
        k, v = [p.strip() for p in clean.split(":", 1)]
        kl = k.lower()
        if kl == "user-agent":
            current_agents.append(v)
            rules.setdefault(v, [])
        elif kl in ("allow", "disallow") and current_agents:
            for agent in current_agents:
                rules.setdefault(agent, []).append(f"{kl}:{v}")
    for bot in KEY_AI_BOTS:
        if bot in rules:
            bot_mentions[bot] = ", ".join(rules[bot][:4]) or "declared"
        else:
            bot_mentions[bot] = "inherits *"
    return {
        "url": data["url"],
        "status": 200,
        "present": True,
        "sitemaps": sitemaps,
        "ai_bots": bot_mentions,
    }


def _extract_sitemap_urls(xml_text: str) -> tuple[list[str], list[str]]:
    """Return (page_urls, child_sitemap_urls) from an XML sitemap string."""
    page_urls: list[str] = []
    child_sitemaps: list[str] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        # Lightweight regex fallback for malformed XML namespaces.
        return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml_text), []
    tag_name = root.tag.rsplit("}", 1)[-1].lower()
    if tag_name == "sitemapindex":
        for elem in root.iter():
            if elem.tag.rsplit("}", 1)[-1].lower() == "loc" and elem.text:
                child_sitemaps.append(elem.text.strip())
    else:
        for elem in root.iter():
            if elem.tag.rsplit("}", 1)[-1].lower() == "loc" and elem.text:
                page_urls.append(elem.text.strip())
    return page_urls, child_sitemaps


def _sample_sitemap(
    origin: str,
    robots_sitemaps: list[str],
    sample_size: int,
    delay: float,
    timeout: int,
    user_agent: str,
) -> dict[str, Any]:
    sample_size = min(max(sample_size, 1), MAX_SITEMAP_SAMPLE)
    sitemap_url = robots_sitemaps[0] if robots_sitemaps else f"{origin}/sitemap.xml"
    sm_res = _fetch_aux(sitemap_url, timeout, user_agent, max_bytes=1_500_000)
    if sm_res.get("status") != 200 or not sm_res.get("text"):
        return {
            "sitemap_url": sitemap_url,
            "status": sm_res.get("status"),
            "error": sm_res.get("error") or f"HTTP {sm_res.get('status')}",
            "sampled_count": 0,
        }

    page_urls, child_sitemaps = _extract_sitemap_urls(sm_res["text"])
    if not page_urls and child_sitemaps:
        time.sleep(delay)
        child_res = _fetch_aux(child_sitemaps[0], timeout, user_agent, max_bytes=1_500_000)
        if child_res.get("status") == 200 and child_res.get("text"):
            page_urls, _ = _extract_sitemap_urls(child_res["text"])
            sitemap_url = f"{sitemap_url} -> {child_sitemaps[0]}"
        else:
            return {
                "sitemap_url": f"{sitemap_url} -> {child_sitemaps[0]}",
                "status": child_res.get("status"),
                "error": child_res.get("error") or f"HTTP {child_res.get('status')}",
                "sampled_count": 0,
            }

    unique_urls = list(dict.fromkeys(u for u in page_urls if u.startswith("http")))[:sample_size]
    pages: list[dict[str, Any]] = []
    titles_map: dict[str, list[str]] = {}
    descs_map: dict[str, list[str]] = {}
    broken_urls: list[dict[str, Any]] = []
    inherited_root_canonicals: list[dict[str, str]] = []
    aborted_on_block = False

    for idx, page_url in enumerate(unique_urls):
        if idx > 0:
            time.sleep(delay)
        req = urllib.request.Request(
            page_url,
            headers={
                "User-Agent": user_agent,
                "Accept-Encoding": "gzip",
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = resp.status
                raw = resp.read(1_000_000)
                body = _decode_body(raw, resp.headers)
                x_robots = resp.headers.get("X-Robots-Tag")
        except urllib.error.HTTPError as exc:
            status = exc.code
            if status in BLOCK_STATUS_CODES:
                broken_urls.append({"url": page_url, "status": status})
                aborted_on_block = True
                break
            broken_urls.append({"url": page_url, "status": status})
            pages.append({"url": page_url, "status": status})
            continue
        except Exception as exc:  # noqa: BLE001
            broken_urls.append({"url": page_url, "status": None, "error": str(exc)})
            pages.append({"url": page_url, "status": None, "error": str(exc)})
            continue

        parser = _PageParser(base_url=page_url)
        parser.feed(body)
        title_text = html.unescape(" ".join(parser.title_parts)).strip()
        desc = parser.meta_description[0] if parser.meta_description else ""
        canonical = parser.canonicals[0] if parser.canonicals else ""
        noindex = _detect_noindex(parser.meta_robots, parser.meta_googlebot, x_robots)

        if title_text:
            titles_map.setdefault(title_text, []).append(page_url)
        if desc:
            descs_map.setdefault(desc, []).append(page_url)

        parsed_page = urllib.parse.urlparse(page_url)
        is_subpage = parsed_page.path not in ("", "/")
        if is_subpage and canonical:
            cp = urllib.parse.urlparse(urllib.parse.urljoin(page_url, canonical))
            if cp.path in ("", "/"):
                inherited_root_canonicals.append({"url": page_url, "canonical": canonical})

        pages.append(
            {
                "url": page_url,
                "status": status,
                "title": title_text,
                "canonical": canonical,
                "has_noindex": noindex,
            }
        )

    dup_titles = {t: urls for t, urls in titles_map.items() if len(urls) > 1}
    dup_descs = {d: urls for d, urls in descs_map.items() if len(urls) > 1}

    return {
        "sitemap_url": sitemap_url,
        "total_discovered": len(page_urls),
        "sampled_count": len(pages),
        "delay_seconds": delay,
        "aborted_on_block": aborted_on_block,
        "broken_urls": broken_urls,
        "duplicate_titles": dup_titles,
        "duplicate_descriptions": dup_descs,
        "inherited_root_canonicals": inherited_root_canonicals,
        "pages": pages,
    }


def _check_internal_links(
    links: list[str],
    max_links: int,
    delay: float,
    timeout: int,
    user_agent: str,
) -> dict[str, Any]:
    capped = links[: min(max(max_links, 1), MAX_INTERNAL_LINKS)]
    checked: list[dict[str, Any]] = []
    broken: list[dict[str, Any]] = []
    redirects: list[dict[str, Any]] = []
    aborted = False

    for idx, link_url in enumerate(capped):
        if idx > 0:
            time.sleep(delay)
        res = _fetch_no_redirect(link_url, timeout, user_agent, method="HEAD")
        if res.get("status") == 405:
            time.sleep(delay)
            res = _fetch_no_redirect(link_url, timeout, user_agent, method="GET")
        status = res.get("status")
        checked.append(res)
        if status in (403, 429):
            aborted = True
            broken.append(res)
            break
        if status is None or status >= 400:
            broken.append(res)
        elif 300 <= status < 400:
            redirects.append(res)

    return {
        "discovered_internal_links": len(links),
        "attempted_count": len(checked),
        "delay_seconds": delay,
        "aborted_on_rate_limit": aborted,
        "broken_links": broken,
        "redirect_links": redirects,
    }


def _run_pagespeed(url: str, strategy: str, timeout: int = 60) -> dict[str, Any]:
    params = {"url": url, "strategy": strategy}
    api_key = os.environ.get("PAGESPEED_API_KEY", "").strip()
    if api_key:
        params["key"] = api_key
    query_str = urllib.parse.urlencode(params)
    full_url = f"{PSI_ENDPOINT}?{query_str}"
    req = urllib.request.Request(full_url, headers={"User-Agent": DEFAULT_UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        hint = " Set PAGESPEED_API_KEY env var for dedicated quota." if exc.code == 429 else ""
        return {
            "strategy": strategy,
            "status": exc.code,
            "error": f"PageSpeed Insights HTTP {exc.code}.{hint}",
        }
    except Exception as exc:  # noqa: BLE001
        return {"strategy": strategy, "status": None, "error": str(exc)}

    lr = data.get("lighthouseResult", {})
    cats = lr.get("categories", {})
    audits = lr.get("audits", {})
    field = data.get("loadingExperience", {}).get("metrics", {})

    def _score(name: str) -> int | None:
        val = cats.get(name, {}).get("score")
        return int(round(val * 100)) if isinstance(val, (int, float)) else None

    def _field_metric(name: str) -> dict[str, Any] | None:
        m = field.get(name)
        if not isinstance(m, dict):
            return None
        return {"percentile": m.get("percentile"), "category": m.get("category")}

    return {
        "strategy": strategy,
        "status": 200,
        "api_key_used": bool(api_key),
        "lab_scores": {
            "performance": _score("performance"),
            "seo": _score("seo"),
            "accessibility": _score("accessibility"),
            "best_practices": _score("best-practices"),
        },
        "lab_metrics": {
            "lcp": audits.get("largest-contentful-paint", {}).get("displayValue"),
            "cls": audits.get("cumulative-layout-shift", {}).get("displayValue"),
            "tbt": audits.get("total-blocking-time", {}).get("displayValue"),
        },
        "crux_field_data": {
            "lcp_ms": _field_metric("LARGEST_CONTENTFUL_PAINT_MS"),
            "inp_ms": _field_metric("INTERACTION_TO_NEXT_PAINT"),
            "cls": _field_metric("CUMULATIVE_LAYOUT_SHIFT_SCORE"),
        },
    }


def _nested_get(data: dict[str, Any], path: str) -> Any:
    cur: Any = data
    for key in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def _jsonrpc_post(url: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": DEFAULT_UA,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(500_000).decode("utf-8", errors="replace")
            return {"status": resp.status, "json": json.loads(raw)}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "error": f"HTTP {exc.code}"}
    except Exception as exc:  # noqa: BLE001
        return {"status": None, "error": str(exc)}


def check_gsc_mcp(timeout: int = 15) -> dict[str, Any]:
    """Unauthenticated health check for Google's undocumented Search Console MCP."""
    checked_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    init_res = _jsonrpc_post(
        GSC_MCP_URL,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "kl-seo-geo-healthcheck", "version": "1.1"},
            },
        },
        timeout,
    )
    init_result = (init_res.get("json") or {}).get("result", {}) if init_res.get("status") == 200 else {}

    tools_res = _jsonrpc_post(
        GSC_MCP_URL,
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        timeout,
    )
    tools_list = (
        ((tools_res.get("json") or {}).get("result") or {}).get("tools", [])
        if tools_res.get("status") == 200
        else []
    )
    tool_names = [t.get("name") for t in tools_list if isinstance(t, dict) and t.get("name")]
    query_tool = next((t for t in tools_list if isinstance(t, dict) and t.get("name") == "query"), None)
    q_props = ((query_tool or {}).get("inputSchema") or {}).get("properties", {})
    query_scopes = list((q_props.get("scope") or {}).get("enum") or [])
    query_dimensions = list(((q_props.get("dimensions") or {}).get("items") or {}).get("enum") or [])
    query_types = list((q_props.get("type") or {}).get("enum") or [])
    has_gen_ai = "GENERATIVE_AI" in query_scopes

    oauth_meta_raw = _fetch_aux(GSC_MCP_OAUTH_META_URL, timeout, DEFAULT_UA, max_bytes=50_000)
    oauth_scopes: list[str] = []
    oauth_has_duplicates = False
    if oauth_meta_raw.get("status") == 200 and oauth_meta_raw.get("text"):
        try:
            meta_json = json.loads(oauth_meta_raw["text"])
            raw_scopes = meta_json.get("scopes_supported") or []
            raw_auth = meta_json.get("authorization_servers") or []
            raw_bearer = meta_json.get("bearer_methods_supported") or []
            oauth_has_duplicates = (
                len(raw_scopes) != len(set(raw_scopes))
                or len(raw_auth) != len(set(raw_auth))
                or len(raw_bearer) != len(set(raw_bearer))
            )
            oauth_scopes = list(dict.fromkeys(raw_scopes))
        except json.JSONDecodeError:
            pass

    healthy = (
        init_res.get("status") == 200
        and tools_res.get("status") == 200
        and "sites_list" in tool_names
        and "query" in tool_names
        and has_gen_ai
    )
    return {
        "endpoint": GSC_MCP_URL,
        "checked_at_utc": checked_at,
        "healthy": healthy,
        "initialize_status": init_res.get("status"),
        "protocol_version": init_result.get("protocolVersion"),
        "tools_list_status": tools_res.get("status"),
        "tools": tool_names,
        "query_scopes": query_scopes,
        "has_generative_ai_scope": has_gen_ai,
        "query_dimensions": query_dimensions,
        "query_types": query_types,
        "oauth_metadata_url": GSC_MCP_OAUTH_META_URL,
        "oauth_metadata_status": oauth_meta_raw.get("status"),
        "oauth_scopes_supported": oauth_scopes,
        "oauth_metadata_has_duplicates": oauth_has_duplicates,
        "errors": [
            e
            for e in (init_res.get("error"), tools_res.get("error"), oauth_meta_raw.get("error"))
            if e
        ],
    }


def _render_gsc_mcp_markdown(health: dict[str, Any]) -> list[str]:
    lines = [
        "## Google Search Console MCP Health Check",
        f"- **Endpoint:** `{health.get('endpoint')}`",
        f"- **Checked (UTC):** {health.get('checked_at_utc')}",
        f"- **Healthy:** {health.get('healthy')}",
        f"- **Initialize:** HTTP {health.get('initialize_status')} (protocolVersion: `{health.get('protocol_version')}`)",
        f"- **Tools (`HTTP {health.get('tools_list_status')}`):** {health.get('tools')}",
        f"- **Query scopes:** {health.get('query_scopes')} (GENERATIVE_AI: {health.get('has_generative_ai_scope')})",
        f"- **Query dimensions:** {health.get('query_dimensions')}",
        f"- **Query types:** {health.get('query_types')}",
        f"- **OAuth metadata:** HTTP {health.get('oauth_metadata_status')} (scopes: {health.get('oauth_scopes_supported')}, duplicate entries: {health.get('oauth_metadata_has_duplicates')})",
    ]
    if health.get("errors"):
        lines.append(f"- **Errors:** {health['errors']}")
    return lines


def _diff_baseline(current: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    tracked_fields = (
        "status",
        "head.has_noindex",
        "head.title",
        "head.description",
        "head.canonicals",
        "head.hreflang_count",
        "head.h1_count",
        "head.viewport",
        "sibling_host_check.clean_permanent_redirect",
        "robots_txt.status",
        "robots_txt.sitemaps",
        "json_ld.types",
        "ssr.looks_client_only",
    )
    changes: list[dict[str, Any]] = []
    for field in tracked_fields:
        old_val = _nested_get(baseline, field)
        new_val = _nested_get(current, field)
        if old_val != new_val:
            changes.append({"field": field, "baseline": old_val, "current": new_val})
    return {
        "has_regressions": bool(changes),
        "change_count": len(changes),
        "changes": changes,
    }


def inspect_url(
    raw_url: str,
    timeout: int = 15,
    user_agent: str = DEFAULT_UA,
    skip_robots: bool = False,
    skip_www_check: bool = False,
    sitemap_sample: int = 0,
    check_links: bool = False,
    max_links: int = 15,
    delay: float = DEFAULT_DELAY_SECONDS,
    pagespeed: bool = False,
    psi_strategy: str = "mobile",
) -> dict[str, Any]:
    url = _normalize_url(raw_url)
    delay = max(delay, MIN_DELAY_SECONDS)
    tracker = _TrackingRedirectHandler()
    opener = urllib.request.build_opener(tracker)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip",
        },
    )

    result: dict[str, Any] = {
        "requested_url": url,
        "blocked": False,
        "warnings": [],
    }

    try:
        with opener.open(req, timeout=timeout) as resp:
            status = resp.status
            final_url = resp.geturl()
            headers = resp.headers
            raw_bytes = resp.read(5_000_000)
            body = _decode_body(raw_bytes, headers)
    except urllib.error.HTTPError as exc:
        status = exc.code
        final_url = exc.geturl() if hasattr(exc, "geturl") else url
        headers = exc.headers or {}
        raw_bytes = exc.read(100_000) if hasattr(exc, "read") else b""
        body = raw_bytes.decode("utf-8", errors="replace")
        result["status"] = status
        result["final_url"] = final_url
        result["redirects"] = tracker.chain
        if status in BLOCK_STATUS_CODES:
            result["blocked"] = True
            result["block_reason"] = f"HTTP {status}"
            result["warnings"].append(f"Target returned HTTP {status}; no bypass attempted.")
            return result
    except Exception as exc:  # noqa: BLE001
        result["status"] = None
        result["error"] = str(exc)
        return result

    result["status"] = status
    result["final_url"] = final_url
    result["redirects"] = tracker.chain
    result["content_type"] = headers.get("Content-Type", "")
    x_robots_tag = headers.get("X-Robots-Tag")
    result["x_robots_tag"] = x_robots_tag

    transport = {
        "html_transfer_bytes": len(raw_bytes),
        "html_decoded_bytes": len(body.encode("utf-8")),
        "content_encoding": headers.get("Content-Encoding") or None,
        "hsts": headers.get("Strict-Transport-Security") or None,
        "cache_control": headers.get("Cache-Control") or None,
        "x_content_type_options": headers.get("X-Content-Type-Options") or None,
    }
    result["transport"] = transport

    link_headers = _extract_link_headers(headers)
    result["http_link_header"] = link_headers

    parser = _PageParser(base_url=final_url)
    parser.feed(body)
    title_text = html.unescape(" ".join(parser.title_parts)).strip()

    anti_bot_hit = _is_anti_bot_html(body, title_text)
    if (anti_bot_hit and status != 200) or (anti_bot_hit and len(parser.body_text_parts) < 20):
        result["blocked"] = True
        result["block_reason"] = f"anti-bot marker: {anti_bot_hit}"
        result["warnings"].append(
            f"Anti-bot/challenge page detected ({anti_bot_hit}); no bypass attempted."
        )
        return result

    description = parser.meta_description[0] if parser.meta_description else ""
    viewport = parser.meta_viewport[0] if parser.meta_viewport else ""
    dup_suffix = _detect_duplicate_suffix(title_text)
    has_noindex = _detect_noindex(parser.meta_robots, parser.meta_googlebot, x_robots_tag)
    body_text = " ".join(parser.body_text_parts)
    body_word_count = len(body_text.split())
    ssr_looks_empty = body_word_count < 30 and bool(parser.spa_roots)

    hreflang_codes = [h["hreflang"].lower() for h in parser.hreflangs]
    has_x_default = "x-default" in hreflang_codes
    json_ld = _parse_json_ld(parser.json_ld_raw)
    og_image = parser.og.get("og:image", "")
    og_image_absolute = bool(re.match(r"^https://", og_image, re.IGNORECASE))

    result["head"] = {
        "title": title_text,
        "title_length": len(title_text),
        "duplicate_title_suffix": dup_suffix,
        "description": description,
        "description_length": len(description),
        "viewport": viewport or None,
        "meta_robots": parser.meta_robots,
        "meta_googlebot": parser.meta_googlebot,
        "has_noindex": has_noindex,
        "canonicals": parser.canonicals,
        "hreflang_count": len(parser.hreflangs),
        "hreflangs": parser.hreflangs,
        "has_x_default": has_x_default,
        "open_graph": parser.og,
        "og_image_https_absolute": og_image_absolute if og_image else False,
        "twitter": parser.twitter,
        "rss_links": parser.rss_links,
        "h1_count": parser.heading_counts["h1"],
        "h1_texts": parser.h1_texts,
        "h2_count": parser.heading_counts["h2"],
        "h3_count": parser.heading_counts["h3"],
        "images_total": parser.images_total,
        "images_missing_alt": parser.images_missing_alt,
    }
    result["landmarks"] = {
        "seen": parser.seen_landmarks,
        "data_nosnippet": parser.nosnippet_landmarks,
    }
    result["ssr"] = {
        "visible_text_chars": len(body_text),
        "visible_word_count": body_word_count,
        "spa_roots": parser.spa_roots,
        "looks_client_only": ssr_looks_empty,
    }
    result["json_ld"] = json_ld

    warnings: list[str] = result["warnings"]
    if has_noindex:
        warnings.append("ACTIVE NOINDEX detected in meta robots or X-Robots-Tag.")
    if not title_text:
        warnings.append("Missing <title>.")
    elif len(title_text) < 30 or len(title_text) > 60:
        warnings.append(f"<title> length is {len(title_text)} chars (target 39-60).")
    if dup_suffix:
        warnings.append(f"Possible duplicate title suffix detected: {dup_suffix!r}.")
    if not description:
        warnings.append('Missing <meta name="description">.')
    elif len(description) < 120 or len(description) > 165:
        warnings.append(
            f'<meta name="description"> length is {len(description)} chars (target 150-160).'
        )
    if not viewport:
        warnings.append('Missing <meta name="viewport"> (mobile friendliness).')
    if parser.heading_counts["h1"] == 0:
        warnings.append("No <h1> heading found.")
    elif parser.heading_counts["h1"] > 1:
        warnings.append(f"Multiple <h1> headings found ({parser.heading_counts['h1']}).")
    if parser.images_missing_alt > 0:
        warnings.append(
            f"{parser.images_missing_alt} of {parser.images_total} <img> elements are missing alt text."
        )
    if transport["html_decoded_bytes"] > HTML_SIZE_WARN_BYTES:
        warnings.append(
            f"Decoded HTML is large ({transport['html_decoded_bytes']} bytes)."
        )
    if not transport["content_encoding"]:
        warnings.append("No HTTP compression (Content-Encoding) detected on HTML response.")
    if final_url.lower().startswith("https://") and not transport["hsts"]:
        warnings.append("Missing Strict-Transport-Security (HSTS) header on HTTPS response.")
    if len(parser.canonicals) == 0:
        warnings.append('Missing <link rel="canonical">.')
    elif len(parser.canonicals) > 1:
        warnings.append(f"Multiple canonical links found ({len(parser.canonicals)}).")
    if link_headers["has_hreflang_in_header"] and parser.hreflangs:
        warnings.append(
            "HTTP Link header also emits hreflang alongside HTML <head>; check for conflicts."
        )
    if parser.hreflangs and not has_x_default:
        warnings.append("hreflang alternates present without x-default.")
    if not og_image:
        warnings.append("Missing og:image (social preview card).")
    elif not og_image_absolute:
        warnings.append("og:image is not an absolute https:// URL.")
    if parser.seen_landmarks["footer"] and not parser.nosnippet_landmarks["footer"]:
        warnings.append("<footer> lacks data-nosnippet (risk of boilerplate/imprint snippets).")
    if ssr_looks_empty:
        warnings.append("Body text looks empty inside an SPA root container (check SSR).")
    if json_ld["parse_errors"]:
        warnings.append(f"JSON-LD parse errors: {len(json_ld['parse_errors'])}.")
    if not json_ld["has_website_schema"]:
        warnings.append("No @type: WebSite JSON-LD found (recommended for Site Name).")
    if json_ld["incomplete_articles"]:
        warnings.append("One or more Article JSON-LD blocks are missing recommended fields.")

    if not skip_www_check:
        sibling = _check_sibling_host(final_url, timeout, user_agent)
        result["sibling_host_check"] = sibling
        if sibling.get("status") and not sibling.get("clean_permanent_redirect"):
            warnings.append(
                f"Sibling host {sibling['url']} returned HTTP {sibling['status']} instead of a 301/308 redirect."
            )

    parsed_final = urllib.parse.urlparse(final_url)
    origin = f"{parsed_final.scheme}://{parsed_final.netloc}"
    robots_sitemaps: list[str] = []

    if not skip_robots:
        robots_raw = _fetch_aux(f"{origin}/robots.txt", timeout, user_agent)
        robots_summary = _summarize_robots(robots_raw)
        result["robots_txt"] = robots_summary
        robots_sitemaps = robots_summary.get("sitemaps", [])
        llms_raw = _fetch_aux(f"{origin}/llms.txt", timeout, user_agent)
        result["llms_txt"] = {
            "url": llms_raw["url"],
            "status": llms_raw.get("status"),
            "present": llms_raw.get("status") == 200,
            "bytes": llms_raw.get("bytes", 0),
        }

    if sitemap_sample > 0:
        sm = _sample_sitemap(origin, robots_sitemaps, sitemap_sample, delay, timeout, user_agent)
        result["sitemap_sample"] = sm
        if sm.get("broken_urls"):
            warnings.append(f"Sitemap sample found {len(sm['broken_urls'])} broken/blocked URL(s).")
        if sm.get("duplicate_titles"):
            warnings.append(
                f"Sitemap sample found {len(sm['duplicate_titles'])} duplicate <title> group(s)."
            )
        if sm.get("inherited_root_canonicals"):
            warnings.append(
                f"Sitemap sample found {len(sm['inherited_root_canonicals'])} subpage(s) inheriting root canonical."
            )

    if check_links:
        link_res = _check_internal_links(
            parser.internal_links, max_links, delay, timeout, user_agent
        )
        result["internal_link_check"] = link_res
        if link_res.get("aborted_on_rate_limit"):
            warnings.append(
                "Internal link check aborted early after HTTP 403/429 to respect WAF/rate limits."
            )
        elif link_res.get("broken_links"):
            warnings.append(
                f"Internal link check found {len(link_res['broken_links'])} broken link(s)."
            )

    if pagespeed:
        psi = _run_pagespeed(final_url, psi_strategy)
        result["pagespeed"] = psi
        if psi.get("error"):
            warnings.append(f"PageSpeed Insights: {psi['error']}")

    return result


def _render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = [f"# URL Inspection: {report.get('requested_url')}", ""]
    if report.get("blocked"):
        lines.append(f"- **Status:** BLOCKED ({report.get('block_reason')})")
        for w in report.get("warnings", []):
            lines.append(f"- **Note:** {w}")
        return "\n".join(lines)
    if report.get("error"):
        lines.append(f"- **Error:** {report['error']}")
        return "\n".join(lines)

    head = report.get("head", {})
    tr = report.get("transport", {})
    ssr = report.get("ssr", {})
    json_ld = report.get("json_ld", {})
    lm = report.get("landmarks", {})
    lines.append(f"- **HTTP Status:** {report.get('status')} -> `{report.get('final_url')}`")
    if report.get("sibling_host_check"):
        sc = report["sibling_host_check"]
        lines.append(
            f"- **Sibling Host (`www`/apex):** `{sc.get('url')}` -> HTTP {sc.get('status')} "
            f"(location: `{sc.get('location')}`, permanent: {sc.get('clean_permanent_redirect')})"
        )
    lines.append(
        f"- **Transport:** {tr.get('html_decoded_bytes')} B HTML, "
        f"encoding={tr.get('content_encoding') or 'none'}, "
        f"HSTS={'yes' if tr.get('hsts') else 'no'}, "
        f"cache={tr.get('cache_control') or 'none'}"
    )
    lines.append(
        f"- **HTTP `Link` hreflang header:** {report.get('http_link_header', {}).get('has_hreflang_in_header')}"
    )
    lines.append(f"- **Noindex Active:** {head.get('has_noindex')}")
    lines.append(f"- **Title ({head.get('title_length')} chars):** {head.get('title') or '(missing)'}")
    lines.append(
        f"- **Meta Description ({head.get('description_length')} chars):** {head.get('description') or '(missing)'}"
    )
    lines.append(f"- **Viewport:** {head.get('viewport') or '(missing)'}")
    lines.append(
        f"- **Headings:** h1={head.get('h1_count')}, h2={head.get('h2_count')}, h3={head.get('h3_count')}"
    )
    lines.append(
        f"- **Images:** {head.get('images_total')} total, {head.get('images_missing_alt')} missing alt"
    )
    lines.append(f"- **Canonical:** {', '.join(head.get('canonicals', [])) or '(missing)'}")
    lines.append(
        f"- **hreflang:** {head.get('hreflang_count', 0)} links (x-default: {head.get('has_x_default')})"
    )
    lines.append(
        f"- **Open Graph image:** {head.get('open_graph', {}).get('og:image') or '(missing)'} "
        f"(https absolute: {head.get('og_image_https_absolute')})"
    )
    lines.append(
        f"- **SSR HTML:** {ssr.get('visible_word_count')} visible words "
        f"(looks client-only: {ssr.get('looks_client_only')})"
    )
    lines.append(
        f"- **data-nosnippet:** header={lm.get('data_nosnippet', {}).get('header')}, "
        f"nav={lm.get('data_nosnippet', {}).get('nav')}, "
        f"footer={lm.get('data_nosnippet', {}).get('footer')}"
    )
    lines.append(
        f"- **JSON-LD:** {json_ld.get('block_count')} blocks, types={json_ld.get('types')}, "
        f"WebSite={json_ld.get('has_website_schema')}"
    )
    if report.get("robots_txt"):
        rb = report["robots_txt"]
        lines.append(
            f"- **robots.txt:** HTTP {rb.get('status')} (present: {rb.get('present')}, "
            f"sitemaps: {rb.get('sitemaps', [])})"
        )
    if report.get("llms_txt"):
        lt = report["llms_txt"]
        lines.append(
            f"- **llms.txt (optional):** HTTP {lt.get('status')} (present: {lt.get('present')}, bytes: {lt.get('bytes')})"
        )

    if report.get("sitemap_sample"):
        sm = report["sitemap_sample"]
        lines.append("")
        lines.append(f"## Sitemap Sample (`{sm.get('sitemap_url')}`)")
        lines.append(
            f"- Discovered: {sm.get('total_discovered', 0)}, sampled: {sm.get('sampled_count', 0)}, "
            f"delay: {sm.get('delay_seconds', 0)}s, aborted on block: {sm.get('aborted_on_block', False)}"
        )
        if sm.get("error"):
            lines.append(f"- Error: {sm['error']}")
        lines.append(f"- Broken/blocked URLs: {len(sm.get('broken_urls', []))}")
        lines.append(f"- Duplicate title groups: {len(sm.get('duplicate_titles', {}))}")
        lines.append(f"- Duplicate description groups: {len(sm.get('duplicate_descriptions', {}))}")
        lines.append(f"- Inherited root canonicals: {len(sm.get('inherited_root_canonicals', []))}")

    if report.get("internal_link_check"):
        lc = report["internal_link_check"]
        lines.append("")
        lines.append("## Internal Link Check (Rate-Limited)")
        lines.append(
            f"- Discovered: {lc.get('discovered_internal_links')}, checked: {lc.get('attempted_count')}, "
            f"delay: {lc.get('delay_seconds')}s, aborted on 403/429: {lc.get('aborted_on_rate_limit')}"
        )
        lines.append(f"- Broken: {len(lc.get('broken_links', []))}, redirects: {len(lc.get('redirect_links', []))}")
        for b in lc.get("broken_links", []):
            lines.append(f"  - Broken `{b.get('url')}` -> HTTP {b.get('status')}")

    if report.get("pagespeed"):
        psi = report["pagespeed"]
        lines.append("")
        lines.append(f"## Google PageSpeed Insights v5 ({psi.get('strategy')})")
        if psi.get("error"):
            lines.append(f"- Error: {psi['error']}")
        else:
            sc = psi.get("lab_scores", {})
            lm_psi = psi.get("lab_metrics", {})
            lines.append(
                f"- Lab scores: performance={sc.get('performance')}, seo={sc.get('seo')}, "
                f"accessibility={sc.get('accessibility')}, best-practices={sc.get('best_practices')}"
            )
            lines.append(
                f"- Lab metrics: LCP={lm_psi.get('lcp')}, CLS={lm_psi.get('cls')}, TBT={lm_psi.get('tbt')}"
            )
            lines.append(f"- CrUX field data: {psi.get('crux_field_data')}")

    if report.get("baseline_diff"):
        bd = report["baseline_diff"]
        lines.append("")
        lines.append("## Baseline Regression Diff")
        lines.append(f"- Changes detected: {bd.get('change_count')}")
        for ch in bd.get("changes", []):
            lines.append(
                f"  - `{ch['field']}`: `{ch['baseline']}` -> `{ch['current']}`"
            )

    if report.get("gsc_mcp_health"):
        lines.append("")
        lines.extend(_render_gsc_mcp_markdown(report["gsc_mcp_health"]))

    warnings = report.get("warnings", [])
    lines.append("")
    lines.append("## Warnings")
    if warnings:
        for w in warnings:
            lines.append(f"- {w}")
    else:
        lines.append("- None detected.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only SEO/GEO URL inspector (Python 3.10+ stdlib only)."
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=None,
        help="Target URL (e.g. https://example.com). Optional when using --check-gsc-mcp.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Output format (default: json).",
    )
    parser.add_argument("--timeout", type=int, default=15, help="HTTP timeout in seconds (default: 15).")
    parser.add_argument("--user-agent", default=DEFAULT_UA, help="Custom User-Agent header.")
    parser.add_argument("--skip-robots", action="store_true", help="Skip /robots.txt and /llms.txt.")
    parser.add_argument("--skip-www-check", action="store_true", help="Skip sibling www/apex check.")
    parser.add_argument(
        "--sitemap-sample",
        type=int,
        default=0,
        help=f"Sample up to N URLs from sitemap.xml (max {MAX_SITEMAP_SAMPLE}, rate-limited).",
    )
    parser.add_argument(
        "--check-links",
        action="store_true",
        help="Opt-in slow rate-limited check of internal links (aborts on HTTP 403/429).",
    )
    parser.add_argument(
        "--max-links",
        type=int,
        default=15,
        help=f"Maximum internal links for --check-links (default: 15, max: {MAX_INTERNAL_LINKS}).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY_SECONDS,
        help=f"Delay in seconds between requests for --sitemap-sample / --check-links (default: {DEFAULT_DELAY_SECONDS}, min: {MIN_DELAY_SECONDS}).",
    )
    parser.add_argument(
        "--pagespeed",
        action="store_true",
        help="Query Google PageSpeed Insights v5 API (uses optional PAGESPEED_API_KEY env var).",
    )
    parser.add_argument(
        "--psi-strategy",
        choices=("mobile", "desktop"),
        default="mobile",
        help="Strategy for --pagespeed (default: mobile).",
    )
    parser.add_argument(
        "--save-baseline",
        metavar="FILE",
        help="Save the current inspection JSON report to FILE for later regression checks.",
    )
    parser.add_argument(
        "--diff-baseline",
        metavar="FILE",
        help="Compare key SEO fields against a previously saved JSON baseline FILE.",
    )
    parser.add_argument(
        "--check-gsc-mcp",
        action="store_true",
        help="Run a zero-credential health check against https://searchconsole.googleapis.com/mcp.",
    )
    args = parser.parse_args(argv)

    if not args.url and not args.check_gsc_mcp:
        parser.error("Provide a target URL or pass --check-gsc-mcp.")

    if not args.url and args.check_gsc_mcp:
        health = check_gsc_mcp(timeout=args.timeout)
        if args.format == "markdown":
            print("\n".join(_render_gsc_mcp_markdown(health)))
        else:
            print(json.dumps(health, indent=2, ensure_ascii=False))
        return 0 if health.get("healthy") else 1

    try:
        report = inspect_url(
            args.url,
            timeout=args.timeout,
            user_agent=args.user_agent,
            skip_robots=args.skip_robots,
            skip_www_check=args.skip_www_check,
            sitemap_sample=args.sitemap_sample,
            check_links=args.check_links,
            max_links=args.max_links,
            delay=args.delay,
            pagespeed=args.pagespeed,
            psi_strategy=args.psi_strategy,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.check_gsc_mcp:
        report["gsc_mcp_health"] = check_gsc_mcp(timeout=args.timeout)

    if args.diff_baseline:
        base_path = pathlib.Path(args.diff_baseline)
        if not base_path.exists():
            print(f"Error: baseline file not found: {base_path}", file=sys.stderr)
            return 2
        baseline_data = json.loads(base_path.read_text(encoding="utf-8"))
        report["baseline_diff"] = _diff_baseline(report, baseline_data)

    if args.save_baseline:
        out_path = pathlib.Path(args.save_baseline)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.format == "markdown":
        print(_render_markdown(report))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
