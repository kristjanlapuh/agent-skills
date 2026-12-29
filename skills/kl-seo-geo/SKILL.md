---
name: kl-seo-geo
description: "Technical SEO, GEO, and Agentic UX audit playbook with Python URL inspector, AI crawler rules, JSON-LD, IndexNow, and GSC workflows."
---

# SEO, GEO & Agentic UX Playbook (`kl-seo-geo`)

A framework-agnostic playbook for auditing how **traditional search engines (Google, Bing, Brave)** and **generative AI search surfaces (Google AI Overviews & AI Mode, ChatGPT Search, Perplexity, Claude, Gemini, Microsoft Copilot)** crawl, interpret, and cite a site.

Google's Search Central documentation (*Optimizing your website for generative AI features on Google Search*, Dec 2026) notes that its generative search features build on the same retrieval, ranking, and quality pipeline as standard web search. Practical optimization therefore starts with crawlable HTML, accurate metadata, original experience-backed writing, and consistent entity records, paired with Bing/IndexNow/`OAI-SearchBot` for non-Google surfaces.

## Language Rule

**Always respond, name session outputs or handoff files, and write audit reports, checklists, and summaries in the user's language**, keeping code snippets, protocol keywords, and HTTP/Schema field names verbatim.

## Disclaimer (Use at Your Own Risk)

Provided strictly for use at your own risk under the MIT license, without warranty of any kind. Review proposed redirects, `robots.txt` edits, WAF exemptions, structured data changes, and CI/CD workflows before applying them to a production site.

## Skill Layout (Progressive Disclosure)

Load reference files only when needed so audits stay focused and light on context:

- `SKILL.md` - audit sequence, six technical blind spots, crawler policy summary, structured data/hreflang rules, and reference routing.
- `scripts/inspect_url.py` - zero-dependency Python `3.10+` read-only URL inspector (`www`/apex redirects, HTTP `Link` headers, SSR HTML, meta/OG, `canonical`, `hreflang`, JSON-LD, `data-nosnippet`, `/robots.txt`, `/llms.txt`, `--sitemap-sample`, `--save-baseline`/`--diff-baseline`, `--pagespeed`, `--check-links`, `--check-gsc-mcp`).
- `scripts/geo_cold_test.py` - zero-dependency Python `3.10+` stateless cold GEO citation tester across live web-grounded APIs (Gemini, OpenAI, Perplexity, Anthropic via env vars, with `entity`/`unbranded`/`freshness` matrices and `--save-baseline`/`--diff-baseline`).
- `references/schema-templates.md` - Schema.org JSON-LD templates (`WebSite`, `Organization`, `LodgingBusiness`, `LocalBusiness`, `Product`, `Article`, `BreadcrumbList`, `FAQPage`).
- `references/indexing-and-ci.md` - `robots.txt`, optional `/llms.txt`, `hreflang` HTML/XML examples, Bing Webmaster API, GitHub Actions `Notify IndexNow`, CDN/WAF exemptions, and `/.well-known/security.txt`.
- `references/gsc-workflows.md` - official GSC REST API, undocumented GSC MCP (`https://searchconsole.googleapis.com/mcp`) setup, live-verified schemas, 6 analytical checks (incl. `GENERATIVE_AI` & 8+ word questions), and constraints.
- `references/entity-and-agentic-ux.md` - retrieval content guidelines (E-E-A-T), off-site `sameAs` entity graph, technical hygiene, e-commerce AI readiness, Agentic UX (Accessibility Tree, WebMCP), WAF notes, and AI referral tracking.

---

## 1. Audit Workflow & 6 Critical Technical Blind Spots

### Step 1 - Repository & 6 Technical Blind Spots

Inspect HTML `<head>`, layout templates, `robots.txt`, sitemap generator, JSON-LD blocks, routing/i18n middleware, and static/public assets:

1. **Blind Spot #1 - Search Snippets & Statutory/Imprint Blocks:** add **`data-nosnippet`** to `<header>`, `<nav>`, `<footer>`, and statutory/registration blocks so search engines do not pull legal IDs into snippets instead of `<meta name="description">`. Ensure the home/contact meta description includes the exact **brand or domain name**.
2. **Blind Spot #2 - Uncanonicalized `www` vs. Apex Host Without `301`:** verify the non-canonical host returns **`301`** (or `308`) to the canonical host via middleware, proxy, or CDN redirect rules.
3. **Blind Spot #3 - Conflicting HTTP `Link: hreflang` Headers:** inspect raw HTTP headers for framework-emitted `Link: <...>; rel="alternate"; hreflang="..."` (e.g., `next-intl` defaults to `alternateLinks: true`). Disable duplicate header emission and keep one consistent source across HTML `<head>` and XML sitemaps.
4. **Blind Spot #4 - Duplicate Title Suffixes & Inherited Root `canonical`:** subpage titles must not append `| Brand` when the root template already adds it (`Services | Brand | Brand`). Every subpage must emit its own `canonical`, `hreflang`, and `og:url`.
5. **Blind Spot #5 - Leftover Starter Favicons & Public Template Assets:** check `src/app/favicon.ico`, `public/favicon.ico`, or `static/` for leftover framework starter icons or leaked draft files.
6. **Blind Spot #6 - Missing `@type: "WebSite"` & Incomplete `Article` JSON-LD:** include **`@type: "WebSite"`** (`@id`, `name`, `alternateName`, `url`) in the root `@graph`. Give every `Article`/`BlogPosting` `image`, `datePublished`, `dateModified`, `mainEntityOfPage`, `author`, and `publisher` (with `logo`).

### Step 2 - Live URL Inspection

```bash
# Fast single-URL audit
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --format markdown

# Multi-page sitemap sample & regression diff
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --sitemap-sample 10 --format markdown
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --save-baseline baseline.json
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --diff-baseline baseline.json --format markdown

# Optional PageSpeed v5, opt-in slow internal link check, and GSC MCP health check
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --pagespeed --format markdown
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --check-links --max-links 15 --delay 1.2 --format markdown
python "<skill-dir>/scripts/inspect_url.py" --check-gsc-mcp --format markdown

# Optional stateless cold GEO citation test (skips providers without API keys)
python "<skill-dir>/scripts/geo_cold_test.py" --domain "example.com" --prompts queries.json --format markdown
python "<skill-dir>/scripts/geo_cold_test.py" --domain "example.com" --prompts queries.json --diff-baseline geo_base.json --format markdown
```

Use `--format json` for programmatic chaining. If a target returns `HTTP 401`, `403`, `429`, `451`, or an anti-bot challenge (`"blocked": true`), **never attempt to bypass access controls or CAPTCHAs** - report the block plainly and inspect local source instead. If the user asks to run `geo_cold_test.py` and no provider API keys (`GEMINI_API_KEY`, `PERPLEXITY_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) are set in the environment, give them a single OS-specific command to set at least one key first instead of returning an all-skipped table.

### Step 3 - Optional Live Search Console Data

`kl-seo-geo` runs fully standalone without Google credentials. If Google Search Console MCP is configured separately, load **`references/gsc-workflows.md`** and run its six analytical checks (including `GENERATIVE_AI`) before prioritizing fixes.

### Step 4 - Structured Report Format

Present concrete `Pass / Warn / Fail` checks (no synthetic scores) in the user's language, paired with copy-ready fixes:

| Area | Check | Status | Finding & Fix |
|---|---|---|---|
| **Technical** | `www`/apex `301` & HTTP `Link` header | Pass / Warn / Fail | Canonical redirect + conflicting `Link: hreflang` check |
| **Technical** | `robots.txt` AI bots & private paths | Pass / Warn / Fail | Explicit rules for `Googlebot`, `Google-Extended`, `OAI-SearchBot`, etc. |
| **Technical** | `canonical`, `hreflang` & subpages | Pass / Warn / Fail | Self-referencing canonicals + reciprocal alternates |
| **Technical** | Brand favicon & clean static assets | Pass / Warn / Fail | No starter icon or leaked draft files |
| **Content** | `<title>` & `<meta name="description">` | Pass / Warn / Fail | No duplicate suffix; brand present; `39-60` / `150-160` char target |
| **Content** | `data-nosnippet` on chrome/imprint | Pass / Warn / Fail | Keeps statutory/nav text out of snippets |
| **Content** | Original E-E-A-T & media SEO | Pass / Warn / Fail | Firsthand substance + descriptive `alt` and context |
| **Content** | Open Graph & social card (`1200x630`) | Pass / Warn / Fail | Absolute HTTPS `og:image`, aligned title/description/URL |
| **Schema** | JSON-LD (`WebSite` + entity + `Article`) | Pass / Warn / Fail | Valid `@graph`, ISO 4217 currencies, parity with visible text |
| **AI & Agentic** | SSR HTML, Accessibility Tree, `/llms.txt` | Pass / Warn / Fail | Meaningful server-rendered HTML, semantic controls, optional `/llms.txt` |
| **Indexing** | GSC (AI reports), Bing & IndexNow CI/CD | Pass / Warn / Fail | Sitemaps submitted, GSC `GENERATIVE_AI` reviewed, IndexNow wired |

### Step 5 - Optional Coding-Agent Handoff

After delivering the report, ask (in the user's language):
*"Would you like me to save these findings and code edits as `SEO_TASKS_<project-name>.md` in your repository root for your coding agent?"*

When confirmed, write `SEO_TASKS_<project-name>.md` with step-by-step instructions, exact file paths, replacement snippets, and verification commands (`build`, `git diff`, or re-running `inspect_url.py`).

---

## 2. AI Crawlers (`robots.txt`) & Optional `/llms.txt`

- **Search/citation crawlers** (allow for live links): `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Perplexity-User`, `Claude-SearchBot`, `Claude-User`, `DuckAssistBot`, `Google-CloudVertexBot`.
- **Training crawlers** (policy decision): `GPTBot`, `ClaudeBot`, `Applebot-Extended`.
- **`Google-Extended`:** controls Gemini non-Search grounding/training only (does **not** affect Google Search or AI Overviews).
- **`/llms.txt` (optional):** ignored by Google Search/AI Overviews; publish only as a concise guide for external LLM tools.
- Copy-ready templates -> **`references/indexing-and-ci.md`**.

## 3. Structured Data & `hreflang` Rules

- Put `datePublished`/`dateModified` **only** on `CreativeWork` types (`Article`, `BlogPosting`), never on `LocalBusiness`/`Organization`/`Person`.
- Only mark up visibly rendered content in `ItemList` or `FAQPage`; always set explicit **ISO 4217** currency codes.
- Every locale page must self-reference and reciprocally list all alternate locales plus `x-default`, aligned across HTML `<head>` and XML sitemaps.
- JSON-LD templates -> **`references/schema-templates.md`**; HTML/XML `hreflang` examples -> **`references/indexing-and-ci.md`**.

## 4. Detailed On-Demand Playbooks

Load only the reference matching the task:

- **Content (E-E-A-T), off-site `sameAs` entity graph, technical hygiene, e-commerce AI readiness, Agentic UX (Accessibility Tree / WebMCP), WAF notes, AI referral tracking & `geo_cold_test.py` `queries.json` schema** -> **`references/entity-and-agentic-ux.md`**
- **Google Search Console REST API, undocumented GSC MCP (`https://searchconsole.googleapis.com/mcp`) setup, live-verified tool schemas, 6 analytical checks & constraints** -> **`references/gsc-workflows.md`**
- **Bing Webmaster Tools, GitHub Actions `Notify IndexNow`, staging safeguards, Brave Search, `robots.txt`, `/llms.txt` & `security.txt`** -> **`references/indexing-and-ci.md`**
