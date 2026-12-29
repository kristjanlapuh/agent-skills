#!/usr/bin/env python3
"""Stateless cold GEO citation and discoverability tester (Python 3.10+ stdlib only).

Runs independent, single-turn web-grounded queries with zero chat history or
memory across configured AI search providers:
  - Gemini      (GEMINI_API_KEY, default: gemini-3.5-flash-lite)
  - OpenAI      (OPENAI_API_KEY, default: gpt-4.1-mini, Responses API)
  - Perplexity  (PERPLEXITY_API_KEY, default: sonar)
  - Anthropic   (ANTHROPIC_API_KEY, default: claude-sonnet-4-6)

Providers without an API key in the environment are skipped cleanly as
"skipped (no API key)". HTTP 401/403/429 responses are reported honestly
without retries or bypasses.

Usage:
  python geo_cold_test.py --domain example.com --brand "Example Corp" --prompts queries.json --format markdown
  python geo_cold_test.py --domain example.com --query "entity:What is example.com?" --query "unbranded:best Python URL inspector" --save-baseline geo_base.json
  python geo_cold_test.py --domain example.com --prompts queries.json --diff-baseline geo_base.json --format markdown
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

ALL_PROVIDERS = ("gemini", "openai", "perplexity", "anthropic")
VALID_CATEGORIES = ("entity", "unbranded", "freshness")

PROVIDER_CONFIG: dict[str, dict[str, str]] = {
    "gemini": {
        "env_key": "GEMINI_API_KEY",
        "model_env": "GEO_GEMINI_MODEL",
        "default_model": "gemini-3.5-flash-lite",
    },
    "openai": {
        "env_key": "OPENAI_API_KEY",
        "model_env": "GEO_OPENAI_MODEL",
        "default_model": "gpt-4.1-mini",
    },
    "perplexity": {
        "env_key": "PERPLEXITY_API_KEY",
        "model_env": "GEO_PERPLEXITY_MODEL",
        "default_model": "sonar",
    },
    "anthropic": {
        "env_key": "ANTHROPIC_API_KEY",
        "model_env": "GEO_ANTHROPIC_MODEL",
        "default_model": "claude-sonnet-4-6",
    },
}

DEFAULT_TIMEOUT = 45
DEFAULT_DELAY = 0.5
DEFAULT_UA = "kl-seo-geo-cold-test/1.0 (+https://github.com/kristjanlapuh/agent-skills)"


def _normalize_domain(raw: str) -> str:
    value = raw.strip()
    if not value:
        raise ValueError("Domain must not be empty.")
    if "://" not in value:
        value = f"https://{value}"
    parsed = urllib.parse.urlparse(value)
    host = (parsed.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host or "." not in host:
        raise ValueError(f"Invalid domain: {raw!r}")
    return host


def _normalize_url(raw: str) -> str:
    value = raw.strip()
    parsed = urllib.parse.urlparse(value)
    scheme = (parsed.scheme or "https").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.rstrip("/")
    return f"{scheme}://{host}{path}"


def _host_matches_domain(url_or_host: str, domain: str) -> bool:
    if not url_or_host:
        return False
    text = url_or_host.strip().lower()
    if "://" in text:
        host = (urllib.parse.urlparse(text).hostname or "").rstrip(".")
    else:
        host = text.split("/", 1)[0].split(":", 1)[0].rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return bool(host) and (host == domain or host.endswith(f".{domain}"))


def _dedupe_preserve(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        clean = item.strip()
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
    return out


def _sanitize_error(message: str, secret: str) -> str:
    clean = re.sub(r"\s+", " ", message).strip()
    if secret:
        clean = clean.replace(secret, "[REDACTED]")
    return clean[:300]


def _check_mentioned(answer_text: str, domain: str, brand: str | None) -> bool:
    if not answer_text:
        return False
    low = answer_text.lower()
    domain_pat = re.compile(rf"(?<![a-z0-9-]){re.escape(domain)}(?![a-z0-9-])")
    if domain_pat.search(low):
        return True
    if brand and brand.strip():
        brand_clean = brand.strip().lower()
        brand_pat = re.compile(rf"(?<!\w){re.escape(brand_clean)}(?!\w)")
        if brand_pat.search(low):
            return True
    return False


def _extract_domain(url_or_host: str) -> str:
    text = (url_or_host or "").strip().lower()
    if not text:
        return ""
    if "://" in text:
        host = (urllib.parse.urlparse(text).hostname or "").rstrip(".")
    else:
        host = text.split("/", 1)[0].split(":", 1)[0].rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host or "." not in host or " " in host:
        return ""
    return host


def _match_citations(
    citation_entries: list[dict[str, str]],
    domain: str,
    target_url: str | None,
) -> tuple[bool, bool | None, int | None, list[str], list[str]]:
    """Return (cited, target_url_cited, citation_rank, cited_urls, cited_domains)."""
    cited_urls: list[str] = []
    cited_domains: list[str] = []
    seen_urls: set[str] = set()
    seen_domains: set[str] = set()
    citation_rank: int | None = None
    target_norm = _normalize_url(target_url) if target_url else None
    target_hit = False if target_norm else None

    for entry in citation_entries:
        url = (entry.get("url") or "").strip()
        title = (entry.get("title") or "").strip()
        if not url:
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)
        cited_urls.append(url)
        rank = len(cited_urls)

        url_host = (urllib.parse.urlparse(url).hostname or "").lower()
        is_vertex = url_host.endswith("vertexaisearch.cloud.google.com")
        display_domain = _extract_domain(title) if is_vertex else _extract_domain(url)
        if display_domain and display_domain not in seen_domains:
            seen_domains.add(display_domain)
            cited_domains.append(display_domain)

        is_domain_match = _host_matches_domain(url, domain)
        if not is_domain_match and is_vertex:
            # Gemini grounding chunks often return redirect URIs with the source domain in web.title.
            is_domain_match = _host_matches_domain(title, domain)

        if is_domain_match and citation_rank is None:
            citation_rank = rank
        if target_norm and _normalize_url(url) == target_norm:
            target_hit = True

    return citation_rank is not None, target_hit, citation_rank, cited_urls, cited_domains


def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout: int,
    secret: str,
) -> tuple[dict[str, Any] | None, str | None, str | None, int]:
    """Execute one HTTP POST returning (json_data, error_status, error_message, latency_ms)."""
    body = json.dumps(payload).encode("utf-8")
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": DEFAULT_UA,
        **headers,
    }
    req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            latency_ms = int((time.monotonic() - t0) * 1000)
            return json.loads(raw), None, None, latency_ms
    except urllib.error.HTTPError as exc:
        latency_ms = int((time.monotonic() - t0) * 1000)
        err_body = exc.read().decode("utf-8", errors="replace")
        msg = _sanitize_error(f"HTTP {exc.code}: {err_body}", secret)
        if exc.code in (401, 403):
            return None, "auth_error", msg, latency_ms
        if exc.code == 429:
            return None, "rate_limited", msg, latency_ms
        return None, "error", msg, latency_ms
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        latency_ms = int((time.monotonic() - t0) * 1000)
        return None, "error", _sanitize_error(str(exc), secret), latency_ms


def _parse_gemini_response(data: dict[str, Any]) -> tuple[str, list[dict[str, str]], list[str]]:
    text_parts: list[str] = []
    citations: list[dict[str, str]] = []
    queries: list[str] = []

    candidates = data.get("candidates") or []
    if candidates and isinstance(candidates[0], dict):
        cand = candidates[0]
        content = cand.get("content") or {}
        for part in content.get("parts") or []:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                text_parts.append(part["text"])
        gm = cand.get("groundingMetadata") or {}
        for q in gm.get("webSearchQueries") or []:
            if isinstance(q, str):
                queries.append(q)
        for chunk in gm.get("groundingChunks") or []:
            if not isinstance(chunk, dict):
                continue
            web = chunk.get("web") or {}
            if isinstance(web, dict) and web.get("uri"):
                citations.append(
                    {"url": str(web.get("uri", "")), "title": str(web.get("title", ""))}
                )

    return "\n".join(text_parts).strip(), citations, _dedupe_preserve(queries)


def _parse_openai_response(data: dict[str, Any]) -> tuple[str, list[dict[str, str]], list[str]]:
    text_parts: list[str] = []
    citations: list[dict[str, str]] = []
    queries: list[str] = []

    for item in data.get("output") or []:
        if not isinstance(item, dict):
            continue
        item_type = item.get("type")
        if item_type == "web_search_call":
            action = item.get("action") or {}
            if isinstance(action, dict):
                if isinstance(action.get("query"), str):
                    queries.append(action["query"])
                for q in action.get("queries") or []:
                    if isinstance(q, str):
                        queries.append(q)
        elif item_type == "message":
            for part in item.get("content") or []:
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "output_text":
                    if isinstance(part.get("text"), str):
                        text_parts.append(part["text"])
                    for ann in part.get("annotations") or []:
                        if isinstance(ann, dict) and ann.get("type") == "url_citation" and ann.get("url"):
                            citations.append(
                                {
                                    "url": str(ann.get("url", "")),
                                    "title": str(ann.get("title", "")),
                                }
                            )

    return "\n".join(text_parts).strip(), citations, _dedupe_preserve(queries)


def _parse_perplexity_response(data: dict[str, Any]) -> tuple[str, list[dict[str, str]], list[str]]:
    text_parts: list[str] = []
    citations: list[dict[str, str]] = []
    queries: list[str] = []

    choices = data.get("choices") or []
    if choices and isinstance(choices[0], dict):
        msg = choices[0].get("message") or {}
        if isinstance(msg, dict) and isinstance(msg.get("content"), str):
            text_parts.append(msg["content"])

    raw_citations = data.get("citations") or []
    if raw_citations:
        for item in raw_citations:
            if isinstance(item, str):
                citations.append({"url": item, "title": ""})
            elif isinstance(item, dict) and item.get("url"):
                citations.append({"url": str(item["url"]), "title": str(item.get("title", ""))})
    else:
        for sr in data.get("search_results") or []:
            if isinstance(sr, dict) and sr.get("url"):
                citations.append({"url": str(sr["url"]), "title": str(sr.get("title", ""))})

    for q in data.get("search_queries") or []:
        if isinstance(q, str):
            queries.append(q)

    return "\n".join(text_parts).strip(), citations, _dedupe_preserve(queries)


def _parse_anthropic_response(data: dict[str, Any]) -> tuple[str, list[dict[str, str]], list[str]]:
    text_parts: list[str] = []
    citations: list[dict[str, str]] = []
    queries: list[str] = []

    for block in data.get("content") or []:
        if not isinstance(block, dict):
            continue
        btype = block.get("type")
        if btype == "server_tool_use" and block.get("name") == "web_search":
            inp = block.get("input") or {}
            if isinstance(inp, dict) and isinstance(inp.get("query"), str):
                queries.append(inp["query"])
        elif btype == "text":
            if isinstance(block.get("text"), str):
                text_parts.append(block["text"])
            for cit in block.get("citations") or []:
                if (
                    isinstance(cit, dict)
                    and cit.get("type") == "web_search_result_location"
                    and cit.get("url")
                ):
                    citations.append(
                        {"url": str(cit.get("url", "")), "title": str(cit.get("title", ""))}
                    )

    return "\n".join(text_parts).strip(), citations, _dedupe_preserve(queries)


def _call_provider(
    provider: str,
    model: str,
    api_key: str,
    query: str,
    timeout: int,
) -> tuple[str, list[dict[str, str]], list[str], str | None, str | None, int]:
    if provider == "gemini":
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model, safe='.-_')}:generateContent"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": query}]}],
            "tools": [{"google_search": {}}],
        }
        headers = {"x-goog-api-key": api_key}
        data, status, err, ms = _post_json(url, payload, headers, timeout, api_key)
        if data is None:
            return "", [], [], status, err, ms
        text, cits, qs = _parse_gemini_response(data)
        return text, cits, qs, "ok", None, ms

    if provider == "openai":
        url = "https://api.openai.com/v1/responses"
        payload = {
            "model": model,
            "input": query,
            "tools": [{"type": "web_search"}],
        }
        headers = {"Authorization": f"Bearer {api_key}"}
        data, status, err, ms = _post_json(url, payload, headers, timeout, api_key)
        if data is None:
            return "", [], [], status, err, ms
        text, cits, qs = _parse_openai_response(data)
        return text, cits, qs, "ok", None, ms

    if provider == "perplexity":
        url = "https://api.perplexity.ai/chat/completions"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": query}],
        }
        headers = {"Authorization": f"Bearer {api_key}"}
        data, status, err, ms = _post_json(url, payload, headers, timeout, api_key)
        if data is None:
            return "", [], [], status, err, ms
        text, cits, qs = _parse_perplexity_response(data)
        return text, cits, qs, "ok", None, ms

    if provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        payload = {
            "model": model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": query}],
            "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}],
        }
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }
        data, status, err, ms = _post_json(url, payload, headers, timeout, api_key)
        if data is None:
            return "", [], [], status, err, ms
        text, cits, qs = _parse_anthropic_response(data)
        return text, cits, qs, "ok", None, ms

    raise ValueError(f"Unsupported provider: {provider}")


def _parse_inline_query(spec: str, idx: int) -> dict[str, Any]:
    raw = spec.strip()
    if not raw:
        raise ValueError("Inline --query must not be empty.")
    category = "unbranded"
    text = raw
    m = re.match(r"^(entity|unbranded|freshness)\s*:\s*(.+)$", raw, flags=re.IGNORECASE)
    if m:
        category = m.group(1).lower()
        text = m.group(2).strip()
    if not text:
        raise ValueError(f"Inline --query has empty prompt text: {spec!r}")
    return {
        "id": f"cli-{idx}",
        "category": category,
        "query": text,
        "target_url": None,
    }


def _load_prompts(
    prompts_file: str | None,
    inline_queries: list[str],
) -> tuple[str | None, str | None, list[dict[str, Any]]]:
    file_domain: str | None = None
    file_brand: str | None = None
    queries: list[dict[str, Any]] = []

    if prompts_file:
        path = pathlib.Path(prompts_file)
        if not path.exists():
            raise ValueError(f"Prompts file not found: {path}")
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in prompts file {path}: {exc}") from exc

        if isinstance(loaded, dict):
            if isinstance(loaded.get("domain"), str):
                file_domain = loaded["domain"]
            if isinstance(loaded.get("brand"), str):
                file_brand = loaded["brand"]
            raw_list = loaded.get("queries")
            if not isinstance(raw_list, list):
                raise ValueError("Prompts JSON object must contain a 'queries' list.")
        elif isinstance(loaded, list):
            raw_list = loaded
        else:
            raise ValueError("Prompts JSON must be a list of query objects or an object with 'queries'.")

        for i, item in enumerate(raw_list, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"Query entry #{i} must be a JSON object.")
            q_text = str(item.get("query", "")).strip()
            if not q_text:
                raise ValueError(f"Query entry #{i} is missing non-empty 'query'.")
            category = str(item.get("category", "unbranded")).strip().lower()
            if category not in VALID_CATEGORIES:
                raise ValueError(
                    f"Query entry #{i} has invalid category {category!r} "
                    f"(expected one of {', '.join(VALID_CATEGORIES)})."
                )
            q_id = str(item.get("id") or f"q-{i}").strip()
            target_url = str(item["target_url"]).strip() if item.get("target_url") else None
            queries.append(
                {
                    "id": q_id,
                    "category": category,
                    "query": q_text,
                    "target_url": target_url,
                }
            )

    for j, spec in enumerate(inline_queries, start=1):
        queries.append(_parse_inline_query(spec, j))

    if not queries:
        raise ValueError("Provide at least one prompt via --prompts or --query.")
    return file_domain, file_brand, queries


def _resolve_providers(raw: str | None) -> list[str]:
    if not raw:
        return list(ALL_PROVIDERS)
    selected: list[str] = []
    for part in raw.split(","):
        name = part.strip().lower()
        if not name:
            continue
        if name not in ALL_PROVIDERS:
            raise ValueError(
                f"Unknown provider {name!r}. Supported: {', '.join(ALL_PROVIDERS)}."
            )
        if name not in selected:
            selected.append(name)
    if not selected:
        raise ValueError("Provider list is empty.")
    return selected


def _resolve_model(provider: str, cli_override: str | None) -> str:
    cfg = PROVIDER_CONFIG[provider]
    if cli_override and cli_override.strip():
        return cli_override.strip()
    env_val = os.environ.get(cfg["model_env"], "").strip()
    return env_val if env_val else cfg["default_model"]


def _build_summaries(results: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    provider_summary: dict[str, Any] = {}
    category_summary: dict[str, Any] = {}

    for row in results:
        p = row["provider"]
        c = row["category"]
        ps = provider_summary.setdefault(
            p,
            {
                "model": row["model"],
                "total_queries": 0,
                "ok": 0,
                "skipped": 0,
                "errors": 0,
                "cited_count": 0,
                "mentioned_count": 0,
                "avg_citation_rank": None,
                "_ranks": [],
            },
        )
        cs = category_summary.setdefault(
            c,
            {
                "total_cells": 0,
                "ok": 0,
                "cited_count": 0,
                "mentioned_count": 0,
            },
        )

        ps["total_queries"] += 1
        cs["total_cells"] += 1
        status = row["status"]
        if status == "ok":
            ps["ok"] += 1
            cs["ok"] += 1
            if row["cited"]:
                ps["cited_count"] += 1
                cs["cited_count"] += 1
            if row["mentioned"]:
                ps["mentioned_count"] += 1
                cs["mentioned_count"] += 1
            if row["citation_rank"] is not None:
                ps["_ranks"].append(row["citation_rank"])
        elif status == "skipped (no API key)":
            ps["skipped"] += 1
        else:
            ps["errors"] += 1

    for ps in provider_summary.values():
        ranks = ps.pop("_ranks")
        if ranks:
            ps["avg_citation_rank"] = round(sum(ranks) / len(ranks), 2)

    return provider_summary, category_summary


def _diff_baseline(current: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    def _key(row: dict[str, Any]) -> tuple[str, str]:
        return (str(row.get("provider", "")), str(row.get("query_id") or row.get("query", "")))

    base_map = {
        _key(r): r for r in baseline.get("results", []) if isinstance(r, dict) and r.get("status") == "ok"
    }
    curr_map = {
        _key(r): r for r in current.get("results", []) if isinstance(r, dict) and r.get("status") == "ok"
    }

    changes: list[dict[str, Any]] = []
    gains = 0
    regressions = 0

    for k in sorted(set(base_map) & set(curr_map)):
        b = base_map[k]
        c = curr_map[k]
        provider, qid = k

        if b.get("cited") != c.get("cited"):
            kind = "gain" if c.get("cited") else "regression"
            gains += 1 if kind == "gain" else 0
            regressions += 1 if kind == "regression" else 0
            changes.append(
                {
                    "provider": provider,
                    "query_id": qid,
                    "field": "cited",
                    "kind": kind,
                    "baseline": b.get("cited"),
                    "current": c.get("cited"),
                }
            )
        if b.get("mentioned") != c.get("mentioned"):
            kind = "gain" if c.get("mentioned") else "regression"
            gains += 1 if kind == "gain" else 0
            regressions += 1 if kind == "regression" else 0
            changes.append(
                {
                    "provider": provider,
                    "query_id": qid,
                    "field": "mentioned",
                    "kind": kind,
                    "baseline": b.get("mentioned"),
                    "current": c.get("mentioned"),
                }
            )
        b_rank = b.get("citation_rank")
        c_rank = c.get("citation_rank")
        if b_rank is not None and c_rank is not None and b_rank != c_rank:
            kind = "gain" if c_rank < b_rank else "regression"
            gains += 1 if kind == "gain" else 0
            regressions += 1 if kind == "regression" else 0
            changes.append(
                {
                    "provider": provider,
                    "query_id": qid,
                    "field": "citation_rank",
                    "kind": kind,
                    "baseline": b_rank,
                    "current": c_rank,
                }
            )

    return {
        "baseline_timestamp_utc": baseline.get("timestamp_utc"),
        "compared_cells": len(set(base_map) & set(curr_map)),
        "gains": gains,
        "regressions": regressions,
        "changes": changes,
    }


def _render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = [
        f"# Cold GEO Citation Test: `{report['domain']}`",
        "",
        f"- **Timestamp (UTC):** {report['timestamp_utc']}",
        f"- **Brand:** {report['brand'] or '(not set)'}",
        f"- **Queries:** {report['query_count']}",
        f"- **Providers requested:** {', '.join(report['providers'])}",
        "",
        "## Provider Summary",
        "",
        "| Provider | Model | OK | Skipped | Errors | Cited | Mentioned | Avg Rank |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for p, ps in report["provider_summary"].items():
        avg_r = ps["avg_citation_rank"] if ps["avg_citation_rank"] is not None else "-"
        lines.append(
            f"| {p} | `{ps['model']}` | {ps['ok']} | {ps['skipped']} | {ps['errors']} | "
            f"{ps['cited_count']} | {ps['mentioned_count']} | {avg_r} |"
        )

    lines.extend(
        [
            "",
            "## Results Matrix",
            "",
            "| Provider | Category | Query ID | Status | Cited | Mentioned | Rank | Latency (ms) | Cited Domains |",
            "| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
        ]
    )
    for row in report["results"]:
        rank = row["citation_rank"] if row["citation_rank"] is not None else "-"
        lat = row["latency_ms"] if row["latency_ms"] is not None else "-"
        cited_s = "yes" if row["status"] == "ok" and row["cited"] else ("no" if row["status"] == "ok" else "-")
        ment_s = "yes" if row["status"] == "ok" and row["mentioned"] else ("no" if row["status"] == "ok" else "-")
        domains = row.get("cited_domains") or []
        domains_s = ", ".join(domains[:4]) if domains else "-"
        if len(domains) > 4:
            domains_s += f" (+{len(domains) - 4})"
        lines.append(
            f"| {row['provider']} | {row['category']} | `{row['query_id']}` | {row['status']} | "
            f"{cited_s} | {ment_s} | {rank} | {lat} | {domains_s} |"
        )

    if report.get("baseline_diff"):
        bd = report["baseline_diff"]
        lines.extend(
            [
                "",
                "## Baseline Diff",
                "",
                f"- **Compared cells:** {bd['compared_cells']}",
                f"- **Gains:** {bd['gains']}, **Regressions:** {bd['regressions']}",
            ]
        )
        for ch in bd["changes"]:
            lines.append(
                f"  - [{ch['kind']}] `{ch['provider']}` / `{ch['query_id']}` "
                f"`{ch['field']}`: `{ch['baseline']}` -> `{ch['current']}`"
            )

    errors = [r for r in report["results"] if r["error"]]
    if errors:
        lines.extend(["", "## Errors", ""])
        for r in errors:
            lines.append(f"- `{r['provider']}` / `{r['query_id']}` ({r['status']}): {r['error']}")

    if report.get("attempted_calls", 0) == 0:
        lines.extend(
            [
                "",
                "> **Setup hint:** No provider API keys were found in your environment. Set at least one (`GEMINI_API_KEY`, `PERPLEXITY_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`) and re-run.",
                '> PowerShell: `$env:GEMINI_API_KEY = "your_key"` | macOS/Linux: `export GEMINI_API_KEY="your_key"`',
            ]
        )

    return "\n".join(lines)


def run_cold_test(
    domain: str,
    brand: str | None,
    queries: list[dict[str, Any]],
    providers: list[str],
    model_overrides: dict[str, str | None],
    timeout: int = DEFAULT_TIMEOUT,
    delay: float = DEFAULT_DELAY,
) -> tuple[dict[str, Any], int]:
    norm_domain = _normalize_domain(domain)
    delay = max(0.0, float(delay))
    results: list[dict[str, Any]] = []
    attempted = 0
    succeeded = 0
    first_http_call = True

    for provider in providers:
        cfg = PROVIDER_CONFIG[provider]
        model = _resolve_model(provider, model_overrides.get(provider))
        api_key = os.environ.get(cfg["env_key"], "").strip()

        for q in queries:
            if not api_key:
                results.append(
                    {
                        "provider": provider,
                        "model": model,
                        "query_id": q["id"],
                        "category": q["category"],
                        "query": q["query"],
                        "target_url": q["target_url"],
                        "status": "skipped (no API key)",
                        "cited": False,
                        "target_url_cited": False if q["target_url"] else None,
                        "mentioned": False,
                        "citation_rank": None,
                        "cited_urls": [],
                        "cited_domains": [],
                        "search_queries": [],
                        "latency_ms": None,
                        "error": None,
                    }
                )
                continue

            if not first_http_call and delay > 0:
                time.sleep(delay)
            first_http_call = False
            attempted += 1

            text, cit_entries, search_qs, status, err, latency_ms = _call_provider(
                provider=provider,
                model=model,
                api_key=api_key,
                query=q["query"],
                timeout=timeout,
            )

            if status == "ok":
                succeeded += 1
                cited, target_hit, rank, cited_urls, cited_domains = _match_citations(
                    cit_entries, norm_domain, q["target_url"]
                )
                mentioned = _check_mentioned(text, norm_domain, brand)
            else:
                cited = False
                target_hit = False if q["target_url"] else None
                rank = None
                cited_urls = []
                cited_domains = []
                mentioned = False

            results.append(
                {
                    "provider": provider,
                    "model": model,
                    "query_id": q["id"],
                    "category": q["category"],
                    "query": q["query"],
                    "target_url": q["target_url"],
                    "status": status,
                    "cited": cited,
                    "target_url_cited": target_hit,
                    "mentioned": mentioned,
                    "citation_rank": rank,
                    "cited_urls": cited_urls,
                    "cited_domains": cited_domains,
                    "search_queries": search_qs,
                    "latency_ms": latency_ms,
                    "error": err,
                }
            )

    provider_summary, category_summary = _build_summaries(results)
    report: dict[str, Any] = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "domain": norm_domain,
        "brand": brand.strip() if brand else None,
        "providers": providers,
        "query_count": len(queries),
        "attempted_calls": attempted,
        "succeeded_calls": succeeded,
        "provider_summary": provider_summary,
        "category_summary": category_summary,
        "results": results,
    }
    exit_code = 1 if (attempted > 0 and succeeded == 0) else 0
    return report, exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Stateless cold GEO citation & discoverability tester across live "
            "web-grounded AI APIs (Python 3.10+ stdlib only)."
        )
    )
    parser.add_argument("--domain", help="Target domain (e.g. example.com).")
    parser.add_argument("--brand", help="Optional brand or author name to detect in answers.")
    parser.add_argument("--prompts", metavar="FILE", help="JSON file with entity/unbranded/freshness queries.")
    parser.add_argument(
        "--query",
        action="append",
        default=[],
        metavar="SPEC",
        help="Repeatable inline query ('text' or 'entity:text' / 'unbranded:text' / 'freshness:text').",
    )
    parser.add_argument(
        "--providers",
        help=f"Comma-separated provider subset ({', '.join(ALL_PROVIDERS)}). Default: all.",
    )
    parser.add_argument("--gemini-model", help="Override Gemini model (or set GEO_GEMINI_MODEL).")
    parser.add_argument("--openai-model", help="Override OpenAI model (or set GEO_OPENAI_MODEL).")
    parser.add_argument("--perplexity-model", help="Override Perplexity model (or set GEO_PERPLEXITY_MODEL).")
    parser.add_argument("--anthropic-model", help="Override Anthropic model (or set GEO_ANTHROPIC_MODEL).")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help=f"HTTP timeout in seconds (default: {DEFAULT_TIMEOUT}).")
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY, help=f"Delay in seconds between API calls (default: {DEFAULT_DELAY}).")
    parser.add_argument("--format", choices=("json", "markdown"), default="json", help="Output format (default: json).")
    parser.add_argument("--save-baseline", metavar="FILE", help="Save JSON report to FILE for later diffing.")
    parser.add_argument("--diff-baseline", metavar="FILE", help="Compare results against a saved JSON baseline FILE.")
    args = parser.parse_args(argv)

    try:
        file_domain, file_brand, queries = _load_prompts(args.prompts, args.query)
        raw_domain = args.domain or file_domain
        if not raw_domain:
            raise ValueError("Provide --domain or set 'domain' inside the --prompts JSON file.")
        brand = args.brand if args.brand is not None else file_brand
        providers = _resolve_providers(args.providers)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    model_overrides = {
        "gemini": args.gemini_model,
        "openai": args.openai_model,
        "perplexity": args.perplexity_model,
        "anthropic": args.anthropic_model,
    }

    try:
        report, exit_code = run_cold_test(
            domain=raw_domain,
            brand=brand,
            queries=queries,
            providers=providers,
            model_overrides=model_overrides,
            timeout=args.timeout,
            delay=args.delay,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.diff_baseline:
        base_path = pathlib.Path(args.diff_baseline)
        if not base_path.exists():
            print(f"Error: baseline file not found: {base_path}", file=sys.stderr)
            return 2
        try:
            baseline_data = json.loads(base_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"Error: invalid JSON in baseline file {base_path}: {exc}", file=sys.stderr)
            return 2
        report["baseline_diff"] = _diff_baseline(report, baseline_data)

    if args.save_baseline:
        out_path = pathlib.Path(args.save_baseline)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.format == "markdown":
        print(_render_markdown(report))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
