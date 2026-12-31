# kl-seo-geo

A framework-agnostic technical SEO, GEO (Generative Engine Optimization), and Agentic UX audit skill for any AI agent supporting the open [`SKILL.md`](https://agentskills.io/) format and Python `3.10+`.

Grounded in Google's December 2026 generative search guidance, `kl-seo-geo` focuses on crawlability, six common technical blind spots, Schema.org JSON-LD, international `hreflang`, IndexNow CI/CD, regression baselines, and optional direct Google data (PageSpeed Insights v5 and Search Console MCP).

## Design Principles

`kl-seo-geo` stays small and self-contained: eight readable files using only the Python `3.10+` standard library, with no external packages and no required third-party SaaS accounts. Everything under the hood is written in international English, while the agent responds, names handoff files, and writes audit reports in whatever language you use. Optional Google integrations (PageSpeed Insights v5 and Search Console MCP) and cold GEO API tests (`scripts/geo_cold_test.py`) connect directly to provider endpoints using environment variables only.

## Disclaimer - Use at Your Own Risk

Use this skill, its templates, `scripts/inspect_url.py`, and `scripts/geo_cold_test.py` strictly at your own risk, without warranty of any kind. Review proposed redirects, `robots.txt` edits, structured data changes, WAF rules, and CI/CD steps before applying them to a production site.

## Key Features

- **User's language automatically:** instructions, templates, and scripts are written in international English; the agent responds, names handoff files, and writes audit reports in your language.
- **Zero external dependencies:** `scripts/inspect_url.py` and `scripts/geo_cold_test.py` use only the Python `3.10+` standard library (`gzip`, `xml.etree.ElementTree`, `html.parser`, `urllib`, `json`).
- **Context-light layout:** core audit logic, six blind spots, and routing sit in a compact `SKILL.md` (122 lines), while full JSON-LD templates, CI/CD/WAF snippets, GSC REST/MCP guides, and off-site entity/Agentic UX/cold GEO checklists live in `references/` and are loaded only when needed.
- **Stateless cold GEO citation tester:** `scripts/geo_cold_test.py` checks `entity`, `unbranded`, and `freshness` prompts across live web-grounded Gemini, OpenAI, Perplexity, and Anthropic APIs (skipping unset keys cleanly) with `--save-baseline` / `--diff-baseline` regression tracking.
- **Six technical blind spots:** catches `data-nosnippet` / statutory footer snippet leaks, uncanonicalized `www`/apex hosts, conflicting HTTP `Link: hreflang` headers, duplicate title suffixes / inherited root canonicals, leftover framework starter favicons, and missing `WebSite` / incomplete `Article` JSON-LD.
- **Single-pass and multi-page checks:** inspects `H1`-`H3`, missing image `alt`, `viewport`, active `noindex`, HTML size, `gzip` compression, `HSTS`, optional `--sitemap-sample N`, pre/post-deploy `--save-baseline` / `--diff-baseline`, optional Google PageSpeed Insights v5 (`--pagespeed`), and strictly opt-in rate-limited `--check-links`.
- **Global by design:** uses ISO 4217 currencies (`USD`, `EUR`, `GBP`, `AUD`, `CAD`, `JPY`), both plain language and language-region `hreflang` pairs (`en-US`, `en-GB`, `de-DE`, `de-AT`, `de-CH`, `es-ES`, `es-MX`), and global entity directories (Google Business Profile, Apple Business Connect, Bing Places, Yelp/BBB, G2/Capterra/Trustpilot, Clutch/Sortlist).

## Audit Coverage

| Area | What gets checked |
|---|---|
| **Technical** | `www`/apex `301` redirect, HTTP `Link: hreflang` conflicts, `robots.txt` AI crawlers, `canonical`, `hreflang`, `HSTS`/`gzip`, `noindex`, starter favicons |
| **Multi-Page & Drift** | Optional `--sitemap-sample` (broken URLs, duplicate titles/descriptions, inherited root canonicals) + `--save-baseline` / `--diff-baseline` regressions |
| **Content & Meta** | `<title>` suffix duplication, brand name in `<meta name="description">`, `H1`-`H3`, missing `alt`, `viewport`, `data-nosnippet`, Open Graph (`1200x630`), E-E-A-T |
| **Schema** | JSON-LD `@graph` (`WebSite` + entity), `LodgingBusiness`, `LocalBusiness`/`ProfessionalService`, `Product`/`Offer`, `Article`, `BreadcrumbList`, `FAQPage` |
| **AI & Agentic UX** | Server-rendered HTML check, semantic controls, Accessibility Tree, optional `/llms.txt`, WebMCP readiness, CDN/WAF bot rules |
| **Performance & Data** | Optional Google PageSpeed Insights v5 (`--pagespeed`), GSC REST API + optional GSC MCP (`GENERATIVE_AI`), stateless cold GEO tester (`geo_cold_test.py`), Bing Webmaster Tools, IndexNow CI/CD, Brave Search |

## Quick Install

### Universal CLI (`npx skills`)

```bash
npx skills add kristjanlapuh/agent-skills --skill kl-seo-geo
```

### One-Prompt Agent Install (Any `SKILL.md` Agent)

Open a new chat in your AI agent (Claude Code, Codex, Cursor, Windsurf, Copilot, Gemini CLI, Google Antigravity, or any `SKILL.md`-compatible runtime) and paste:

```text
Install the kl-seo-geo skill from https://github.com/kristjanlapuh/agent-skills (subdirectory skills/kl-seo-geo):
1. Verify that Python 3.10+ is installed (stop and tell me if not).
2. Clone or download https://github.com/kristjanlapuh/agent-skills into a temporary folder and copy skills/kl-seo-geo/ (SKILL.md, README.md, references/, and scripts/) into your native skills directory (for example ~/.claude/skills/, ~/.codex/skills/, ~/.cursor/skills/, ~/.agents/skills/, or ~/.gemini/config/skills/ depending on the runtime I am using). Remove the temporary folder afterward.
3. Run read-only checks:
   - `python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" --help`
   - `python "<SKILLS_DIR>/kl-seo-geo/scripts/geo_cold_test.py" --help`
   to confirm everything loads cleanly.
4. Confirm the installed path and show me how to run my first SEO/GEO audit.
```

### Manual Install

1. Clone `https://github.com/kristjanlapuh/agent-skills`.
2. Copy `skills/kl-seo-geo/` into your agent's skills directory (`<SKILLS_DIR>/kl-seo-geo/` - see the [Supported Clients & Skills Directories](../../README.md#supported-clients--skills-directories) table in the root README).

## Running `scripts/inspect_url.py`

```bash
# Default fast single-URL audit (zero extra API calls)
python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" "https://example.com" --format markdown

# Sample up to 10 pages from sitemap.xml (duplicate titles, broken URLs, inherited root canonicals)
python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" "https://example.com" --sitemap-sample 10 --format markdown

# Save a baseline before deploying, then diff after deploying
python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" "https://example.com" --save-baseline baseline.json
python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" "https://example.com" --diff-baseline baseline.json --format markdown

# Query Google PageSpeed Insights v5 (documented API; set PAGESPEED_API_KEY env var if you hit shared quota 429)
python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" "https://example.com" --pagespeed --format markdown

# Opt-in internal link check (slow polite rate limiter: 1.2s default delay, min 0.5s, max 30 links, aborts on 403/429)
python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" "https://example.com" --check-links --max-links 15 --delay 1.2 --format markdown

# Zero-credential health check of Google's undocumented Search Console MCP endpoint
python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" --check-gsc-mcp --format markdown
```

> **WAF note on `--check-links` and `--sitemap-sample`:** both flags enforce a polite delay (`--delay`, default `1.2s`, minimum `0.5s`) and abort remaining checks immediately if the site returns `HTTP 403` or `429` so they do not overwhelm your server or trip WAF rules.

## Running `scripts/geo_cold_test.py`

Stateless cold citation checks run single-turn web-grounded queries (zero chat history or memory) across any configured provider keys in your environment. Providers without a key are skipped cleanly as `skipped (no API key)`. For Gemini `google_search` grounding, `GEMINI_API_KEY` must come from a Google Cloud project with billing enabled (Paid Tier includes 5,000 free search queries/month on Gemini 3+; completely unbilled Free Tier keys return `HTTP 429`). OpenAI, Perplexity, and Anthropic require separate pay-as-you-go API billing. You can start with a single provider key; everything outside `geo_cold_test.py` (`SKILL.md` audits and `scripts/inspect_url.py`) works with zero API keys.

| Provider | Environment Variable | Get Key | Default Model | Override Flag / Env |
| :--- | :--- | :--- | :--- | :--- |
| Gemini | `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey) (Paid Tier required for Search grounding; 5,000 free searches/mo on Gemini 3+) | `gemini-3.5-flash-lite` | `--gemini-model` / `GEO_GEMINI_MODEL` |
| OpenAI | `OPENAI_API_KEY` | [OpenAI Platform](https://platform.openai.com/api-keys) (paid API) | `gpt-4.1-mini` | `--openai-model` / `GEO_OPENAI_MODEL` |
| Perplexity | `PERPLEXITY_API_KEY` | [Perplexity API](https://www.perplexity.ai/settings/api) (paid API; small monthly credit with Pro) | `sonar` | `--perplexity-model` / `GEO_PERPLEXITY_MODEL` |
| Anthropic | `ANTHROPIC_API_KEY` | [Anthropic Console](https://console.anthropic.com/settings/keys) (paid API) | `claude-sonnet-4-6` | `--anthropic-model` / `GEO_ANTHROPIC_MODEL` |

### 1-Minute API Key Setup

**Windows (PowerShell):**

```powershell
# Current terminal session only
$env:GEMINI_API_KEY = "your_key_here"

# Permanent for your user (open a new terminal afterward)
setx GEMINI_API_KEY "your_key_here"
```

**macOS / Linux (bash/zsh):**

```bash
export GEMINI_API_KEY="your_key_here"
```

Repeat with `PERPLEXITY_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY` for any additional providers you want to compare.

```bash
# Quick inline queries (skips providers whose env var is unset)
python "<SKILLS_DIR>/kl-seo-geo/scripts/geo_cold_test.py" \
  --domain "example.com" \
  --brand "Example Corp" \
  --query "entity:What is Example Corp?" \
  --query "unbranded:best zero-dependency SEO audit script" \
  --format markdown

# Prompt matrix from JSON (entity / unbranded / freshness) + baseline snapshot
python "<SKILLS_DIR>/kl-seo-geo/scripts/geo_cold_test.py" \
  --domain "example.com" \
  --prompts queries.json \
  --providers gemini,openai,perplexity \
  --save-baseline geo_baseline.json \
  --format markdown

# Compare a later run against a saved baseline
python "<SKILLS_DIR>/kl-seo-geo/scripts/geo_cold_test.py" \
  --domain "example.com" \
  --prompts queries.json \
  --diff-baseline geo_baseline.json \
  --format markdown
```

See **`references/entity-and-agentic-ux.md`** for the `queries.json` example schema and recorded metrics (`cited`, `target_url_cited`, `mentioned`, `citation_rank`, `cited_urls`, `cited_domains`, `search_queries`, `latency_ms`). HTTP `401`/`403`/`429` errors are reported honestly without retries or bypasses.

## Optional: Connect Google Search Console MCP (Separate OAuth Layer)

**Read this first:** installing `kl-seo-geo` does **not** connect your Google account, does **not** include any credentials, and does **not** require Google Auth. The skill runs fully standalone using local codebase checks and `scripts/inspect_url.py`.

If you want your AI agent to read clicks, CTR, and `GENERATIVE_AI` (AI Overviews / AI Mode) data from Google Search Console, configure Google's remote MCP server separately inside your AI client:

> **Volatility notice (Last verified: 2026-12-28):** `https://searchconsole.googleapis.com/mcp` is an official but currently **undocumented** Google endpoint (first reported publicly on Dec 22, 2026) with no SLA or stability guarantee. Run `python "<SKILLS_DIR>/kl-seo-geo/scripts/inspect_url.py" --check-gsc-mcp --format markdown` anytime (zero credentials needed) to confirm `initialize`, `tools/list`, and `scope: "GENERATIVE_AI"` still respond, and keep critical automated pipelines on the documented Google Search Console REST API.

Verified live parameters exposed by `query` (`protocolVersion: "2025-03-26"`): `scope` (`OVERALL`, `GENERATIVE_AI`), `BRANDED_CLASSIFICATION`, `HOUR` (with `dataState: "HOURLY_ALL"`), and `WEB_MULTIMODAL`. Grouping `GENERATIVE_AI` by `QUERY` returns `"Request for scope GENERATIVE_AI cannot be grouped by QUERY"`, and `position` is omitted from `GENERATIVE_AI` rows. Full setup instructions, constraints, and all six analytical checks (including CTR/ranking triage, cannibalization, `GENERATIVE_AI` page trends, and 8+ word natural-language question discovery matched by `PAGE` against AI-visible URLs) live in **`references/gsc-workflows.md`**.

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project and enable **Google Search Console API** (`searchconsole.googleapis.com`).
2. **Option A - User OAuth:** under **Google Auth Platform** (OAuth consent screen), choose **External** and click **Publish app (Production)** (leaving it in *Testing* expires refresh tokens every **7 days**; Google Cloud requires a homepage URL and privacy policy URL on the **Branding** page before enabling *Publish app*, so for a quick initial experiment simply add your email under **Test users**). Create a **`Desktop app`** client (local/CLI MCP clients) or **`Web application`** client (hosted web connectors), point your MCP client at `https://searchconsole.googleapis.com/mcp` with scope `https://www.googleapis.com/auth/webmasters.readonly`, and continue through **Advanced -> Continue** on first login.
3. **Option B - Service Account JWT Bearer (verified working live):** mint a short-lived Bearer token with `urn:ietf:params:oauth:grant-type:jwt-bearer` and scope `https://www.googleapis.com/auth/webmasters.readonly`. You must hold the `Owner` role in Search Console for the target site or domain to add the Service Account as a read-only user; this avoids browser logins and 7-day *Testing* expirations.
4. *Client compatibility caveat:* some MCP clients support custom OAuth for remote HTTP MCP servers directly, while others currently require a small local OAuth/JWT bridge to manage Bearer token refreshes.

## Directory Layout

```text
skills/kl-seo-geo/
├── SKILL.md
├── README.md
├── references/
│   ├── schema-templates.md
│   ├── indexing-and-ci.md
│   ├── gsc-workflows.md
│   └── entity-and-agentic-ux.md
└── scripts/
    ├── inspect_url.py
    └── geo_cold_test.py
```

## Changelog

### 2026-12-30 - Added stateless cold GEO citation tester (`geo_cold_test.py`)

- **Added `scripts/geo_cold_test.py` (Python `3.10+` stdlib only):** executes single-turn, web-grounded citation and mention checks across Gemini (`google_search`), OpenAI (`/v1/responses` `web_search`), Perplexity (`sonar`), and Anthropic (`/v1/messages` `web_search`) using environment variables only, skipping unset keys cleanly as `skipped (no API key)` and supporting `entity`/`unbranded`/`freshness` matrices plus `--save-baseline`/`--diff-baseline`.
- **Aligned documentation:** documented the `queries.json` schema in `references/entity-and-agentic-ux.md`, routed cold checks from `SKILL.md`, and added CLI examples and env var tables to `README.md`.

### 2026-12-25 - Progressive disclosure refactor (smaller context footprint)

- **Extracted two on-demand reference files** without removing any guidance, rules, or verified API details:
  - `references/gsc-workflows.md` - moved the full Google Search Console REST API section, undocumented GSC MCP (`https://searchconsole.googleapis.com/mcp`) setup (User OAuth + Service Account JWT), live-verified tool schemas, all 6 analytical checks (including `GENERATIVE_AI` and 8+ word question discovery), and verified server constraints.
  - `references/entity-and-agentic-ux.md` - moved retrieval content guidelines (E-E-A-T), off-site `sameAs` entity graph, technical hygiene, e-commerce AI readiness, Agentic UX (Accessibility Tree & WebMCP), CDN/WAF notes, and AI referral tracking.
- **Trimmed `SKILL.md` and frontmatter `description`:** reduced `SKILL.md` from 261 lines (26.1 KB) to 117 lines (10.2 KB, -61%) so every SEO audit loads only the core workflow, 6 blind spots, and `inspect_url.py` commands upfront. A shorter YAML `description` also lowers the standing token cost injected into every session where `kl-seo-geo` is installed.
- **Why:** Better context engineering - agents stay sharper and cheaper per turn while still loading full GSC MCP, entity, and Agentic UX details whenever a task actually touches them.

### 2026-12-23 - Added 6th GSC MCP check for 8+ word long-tail questions

- **Added check #6 to the GSC MCP workflow** (now in `references/gsc-workflows.md`): queries `scope: "OVERALL"` by `["QUERY", "PAGE"]` over 28-90 days using the RE2 regex `^(\S+\s+){7,}\S+` to isolate natural-language questions of eight or more words, filters out synthetic rank-tracker/monitoring noise, and joins surviving questions by `PAGE` against URLs visible under `GENERATIVE_AI`.
- **Why:** Google's Search Console MCP blocks `QUERY` grouping under `scope: "GENERATIVE_AI"`, so matching real long-tail questions by `PAGE` provides a practical proxy for the conversational prompts driving AI Overviews and AI Mode impressions.

## License

MIT License - Copyright (c) 2026 Kristjan Lapuh. Provided strictly as-is and for use at your own risk; see the repository [LICENSE](../../LICENSE).
