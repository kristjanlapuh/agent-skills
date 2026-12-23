---
name: kl-seo-geo
description: >-
  Framework-agnostic technical SEO, GEO (Generative Engine Optimization),
  and Agentic UX audit playbook with a zero-dependency Python URL
  inspector, AI crawler rules, Schema.org JSON-LD templates, IndexNow
  CI/CD, and Google Search Console REST + optional MCP (GENERATIVE_AI)
  workflows. Always responds, names outputs, and writes audit reports in
  the user's language.
---

# SEO, GEO & Agentic UX Playbook (`kl-seo-geo`)

A framework-agnostic playbook for auditing how **traditional search engines (Google, Bing, Brave)** and **generative AI search surfaces (Google AI Overviews & AI Mode, ChatGPT Search, Perplexity, Claude, Gemini, Microsoft Copilot)** crawl, interpret, and cite a site.

Google's Search Central documentation (*Optimizing your website for generative AI features on Google Search*, Dec 2026) notes that its generative search features build on the same retrieval, ranking, and quality pipeline as standard web search: answering questions by grounding responses in indexed pages, expanding multi-part prompts into parallel sub-queries, and cross-checking claims across independent sources. Practical optimization therefore starts with crawlable HTML, accurate metadata, original experience-backed writing, and consistent entity records. Additional steps (Bing Webmaster Tools, IndexNow, `OAI-SearchBot`, optional `/llms.txt`) address non-Google search engines and automated agents.

## Language Rule

**Always respond, name session outputs or handoff files, and write audit reports, checklists, and summaries in the user's language.** When the user writes in English, respond in English; when the user writes in Spanish, German, Japanese, or any other language, produce every explanation, table, handoff question, and summary in that language while keeping code snippets, protocol keywords, and HTTP/Schema field names verbatim.

## Disclaimer (Use at Your Own Risk)

All audit workflows, templates, commands, and helper scripts in this skill are provided strictly for use at your own risk under the MIT license, without warranty of any kind. Review proposed redirects, `robots.txt` edits, WAF exemptions, structured data changes, and CI/CD workflows before applying them to a production site.

## Skill Layout (Progressive Disclosure)

Load reference files only when needed so audits stay focused and light on context:

- `SKILL.md` - audit sequence, six technical blind spots, crawler policy summary, GSC REST & MCP workflows, and Agentic UX standards.
- `scripts/inspect_url.py` - zero-dependency Python `3.10+` read-only URL inspector covering `www`/apex redirects, HTTP `Link` headers, SSR HTML, `<title>`, meta/OG tags, `canonical`, `hreflang`, JSON-LD, `data-nosnippet`, `/robots.txt`, and `/llms.txt`.
- `references/schema-templates.md` - Schema.org JSON-LD templates (`WebSite`, `Organization`, `LodgingBusiness`, `LocalBusiness`, `Product`, `Article`, `BreadcrumbList`, `FAQPage`) and grounding rules.
- `references/indexing-and-ci.md` - `robots.txt`, optional `/llms.txt`, `hreflang` HTML/XML examples, Bing Webmaster API, GitHub Actions `Notify IndexNow`, CDN/WAF exemptions, and `/.well-known/security.txt`.

---

## 1. Audit Workflow & 6 Critical Technical Blind Spots

When asked to audit a site or codebase for SEO/GEO readiness:

### Step 1 - Repository & 6 Technical Blind Spots

Inspect the project source (HTML `<head>`, layout templates, `robots.txt`, sitemap generator, JSON-LD blocks, routing/i18n middleware, and static/public asset folder). These checks apply across Next.js, Astro, Nuxt, SvelteKit, Django, Rails, WordPress, and static site generators:

1. **Blind Spot #1 - Search Snippets & Statutory/Imprint Blocks (`data-nosnippet` + Brand in Description):**
   - Check that `<header>`, `<nav>`, `<footer>`, and statutory or imprint blocks (company registration numbers, tax/VAT/EIN IDs, or legally required footer notices) carry the **`data-nosnippet`** attribute (for example `<footer data-nosnippet>`). Without it, search engines often pull registration details or navigation text into snippets instead of `<meta name="description">`.
   - Confirm `<meta name="description">` on the home and contact pages includes the exact **brand or domain name**, as search engines frequently rewrite descriptions that leave out the queried brand term.
2. **Blind Spot #2 - Uncanonicalized `www` vs. Apex Host Without `301`:**
   - Check both `https://www.<domain>` and `https://<domain>`. The non-canonical host should return **`301 Moved Permanently`** (or `308`) to the canonical host via middleware, reverse proxy (Nginx/Caddy), or CDN/edge redirect rules so duplicate hostnames do not compete in the index.
3. **Blind Spot #3 - Conflicting HTTP `Link: hreflang` Headers vs. HTML `<head>`:**
   - Inspect raw HTTP response headers for `Link: <...>; rel="alternate"; hreflang="..."`. Frameworks and i18n middleware sometimes emit default `Link` headers pointing to a temporary redirect or non-canonical host (for example, `next-intl` defaults to `alternateLinks: true`; reverse proxies and CMS plugins can emit similar headers), clashing with `<link rel="alternate" hreflang="...">` in HTML `<head>`. Disable duplicate header emission (such as `alternateLinks: false` in `next-intl`) and maintain one consistent source across HTML `<head>` and XML sitemaps.
4. **Blind Spot #4 - Duplicate Title Suffixes (`| Brand | Brand`) & Inherited Root `canonical`:**
   - When a root layout sets a title template (such as `"%s | Brand"`) alongside a default `canonical`, verify every subpage template:
     - Subpage titles must **not** already append `| Brand` (preventing `Services | Brand | Brand`).
     - Every subpage must output its **own** `canonical`, `hreflang` alternates, and `og:url` rather than inheriting the homepage URL.
5. **Blind Spot #5 - Leftover Framework Starter Favicons & Public Template Assets:**
   - Check static asset directories and app-router convention paths (such as `src/app/favicon.ico`, `public/favicon.ico`, or `static/`) for leftover starter favicons that override layout icon tags, plus unused template SVGs or internal draft files exposed in the public web root.
6. **Blind Spot #6 - Missing `@type: "WebSite"` Schema & Incomplete `Article` JSON-LD:**
   - To support accurate Site Name display above search result titles, include **`@type: "WebSite"`** (`@id`, `name`, `alternateName`, `url`) in the root JSON-LD `@graph` alongside `Organization` / `LocalBusiness`.
   - Give every `@type: "Article"` or `BlogPosting` entry `image`, `datePublished`, `dateModified`, `mainEntityOfPage`, `author`, and `publisher` (with `logo`) for rich result eligibility.

### Step 2 - Live URL Inspection

Run the bundled zero-dependency inspector:

```bash
# Fast single-URL audit (includes H1-H3, missing alt, viewport, noindex, HTML size, gzip, HSTS)
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --format markdown

# Optional multi-page sitemap sample (checks broken URLs, duplicate titles, inherited root canonicals)
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --sitemap-sample 10 --format markdown

# Optional pre/post-deploy regression check
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --save-baseline baseline.json
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --diff-baseline baseline.json --format markdown

# Optional Core Web Vitals via Google PageSpeed Insights v5 (optional PAGESPEED_API_KEY env var)
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --pagespeed --format markdown

# Strictly opt-in slow internal link check (default 1.2s delay, min 0.5s, aborts on HTTP 403/429)
python "<skill-dir>/scripts/inspect_url.py" "https://example.com" --check-links --max-links 15 --delay 1.2 --format markdown

# Zero-credential health check of Google's undocumented Search Console MCP endpoint
python "<skill-dir>/scripts/inspect_url.py" --check-gsc-mcp --format markdown
```

Use `--format json` when chaining programmatic checks. If a target returns `HTTP 401`, `403`, `429`, `451`, or an anti-bot challenge (`"blocked": true`), **never attempt to bypass access controls or CAPTCHAs** - report the block plainly and inspect local source or ask the user to check WAF rules.

### Step 3 - Live Google Search Console Data (Optional Separate Layer)

`kl-seo-geo` works fully standalone without Google login, tokens, or API keys. **If** the user has separately configured Google Search Console MCP (`https://searchconsole.googleapis.com/mcp`) in their AI client, run the six analytical checks in **Section 5B** (including `GENERATIVE_AI`) before drafting recommendations so priorities reflect observed clicks, CTR, and generative impressions.

### Step 4 - Structured Report Format

Present findings in a concise table (in the user's language, reporting concrete pass/warn/fail checks rather than synthetic numeric scores), paired with copy-ready code fixes:

| Area | Check | Status | Finding & Fix |
|---|---|---|---|
| **Technical** | `www`/apex `301` & HTTP `Link` header | Pass / Warn / Fail | Canonical redirect status + conflicting `Link: hreflang` check |
| **Technical** | `robots.txt` AI bots & private paths | Pass / Warn / Fail | Explicit crawler rules for `Googlebot`, `Google-Extended`, `OAI-SearchBot`, etc. |
| **Technical** | `canonical`, `hreflang` & subpages | Pass / Warn / Fail | Self-referencing canonicals + reciprocal alternates in HTML & sitemap |
| **Technical** | Brand favicon & clean static assets | Pass / Warn / Fail | No starter framework icon or leaked draft files |
| **Content** | `<title>` & `<meta name="description">` | Pass / Warn / Fail | No duplicate suffix; brand name present; `39-60` / `150-160` char target |
| **Content** | `data-nosnippet` on chrome/imprint | Pass / Warn / Fail | Keeps statutory/registration/nav text out of search snippets |
| **Content** | Original E-E-A-T & media SEO | Pass / Warn / Fail | Firsthand, verifiable content + descriptive `alt` and surrounding context |
| **Content** | Open Graph & social card (`1200x630`) | Pass / Warn / Fail | Absolute HTTPS `og:image`, aligned title/description/URL |
| **Schema** | JSON-LD (`WebSite` + entity + `Article`) | Pass / Warn / Fail | Valid `@graph`, ISO 4217 currencies, parity with visible text |
| **AI & Agentic** | SSR HTML, Accessibility Tree, `/llms.txt` | Pass / Warn / Fail | Meaningful server-rendered HTML, semantic controls, optional `/llms.txt` |
| **Indexing** | GSC (AI reports), Bing & IndexNow CI/CD | Pass / Warn / Fail | Sitemaps submitted, GSC `GENERATIVE_AI` reviewed, IndexNow wired |

### Step 5 - Optional Coding-Agent Handoff

After delivering the report and code fixes, ask the user (in their language):
*"Would you like me to save these findings and code edits as `SEO_TASKS_<project-name>.md` in your repository root for your coding agent?"*

When confirmed, write `SEO_TASKS_<project-name>.md` (where `<project-name>` is the repo folder name) with step-by-step instructions, exact file paths, replacement snippets, and verification commands (such as build check, `git diff`, or re-running `inspect_url.py`).

---

## 2. AI Crawlers (`robots.txt`), Google Controls & Optional `/llms.txt`

Search engines and AI assistants use separate crawl and citation controls:

- **Google Search, AI Overviews & AI Mode (`Googlebot`):** inclusion depends on allowing `Googlebot`, meeting core Search technical requirements, and remaining eligible for snippets. Opting out of Google Search generative features uses Search Console's **Search generative AI control** or snippet directives (`data-nosnippet`, `nosnippet`, `max-snippet`).
- **`Google-Extended` (independent of Search rankings):** controls **training and grounding** in Google's non-Search generative products (such as the Gemini app). Disallowing it does **not** affect Google Search rankings or AI Overviews.
- **External search/citation crawlers** (allow to be linked as live sources): `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Perplexity-User`, `Claude-SearchBot`, `Claude-User`, `DuckAssistBot`, and `Google-CloudVertexBot`.
- **Training crawlers** (fetch content for future model training; allow or disallow per site policy): `GPTBot`, `ClaudeBot`, `Applebot-Extended`.

**About `/llms.txt` (optional):** Google Search and AI Overviews do **not** read `/llms.txt` or custom AI Markdown files; publishing one neither helps nor hurts Google visibility. Include it only as an optional concise summary for external LLM agents, readers, and documentation tools.

See `references/indexing-and-ci.md` for copy-ready `robots.txt` and `/llms.txt` templates.

---

## 3. Structured Data & Internationalization (`hreflang`)

### Structured Data Rules
1. Place `datePublished` and `dateModified` **only** on `CreativeWork` types (`Article`, `BlogPosting`), never on `LocalBusiness`, `Organization`, or `Person`.
2. Include in `ItemList` or `FAQPage` **only** content visibly rendered to users on the page.
3. Always attach explicit **ISO 4217** currency codes to prices (`USD`, `EUR`, `GBP`, `AUD`, `CAD`, `JPY`, etc.) instead of assuming a regional default.
4. Keep structured data proportional: JSON-LD is **not** required for Google AI Overviews or AI Mode; use it for rich result eligibility and unambiguous entity identification.

Load `references/schema-templates.md` when generating JSON-LD.

### Internationalization (`hreflang`) Rules
1. Every locale page must reference **itself** and **all** alternate locales reciprocally.
2. Include `x-default` pointing to the fallback locale or language selector.
3. Use plain language codes (`en`, `de`, `es`, `fr`) when targeting all speakers of a language, or **language-region pairs** (`en-US`, `en-GB`, `en-AU`, `de-DE`, `de-AT`, `de-CH`, `es-ES`, `es-MX`) when currency, spelling, shipping, or regulations differ by market.
4. Keep HTML `<link rel="alternate" hreflang="...">` tags and XML sitemap alternates aligned, and disable duplicate or conflicting HTTP `Link` headers.

Load `references/indexing-and-ci.md` for complete HTML and XML sitemap examples.

---

## 4. Content for Retrieval, Sub-Queries & AI Citations

Generative search features answer complex questions by retrieving grounded passages across several related sub-queries and checking claims against independent sources:

1. **Firsthand substance (E-E-A-T):** original measurements, concrete procedures, transparent pricing, and direct operational experience give retrieval systems details they cannot synthesize from generic summaries.
2. **Coherent topic coverage (no doorway spam):** address closely related follow-up questions inside well-organized pages. **Never** generate thin doorway pages for individual keyword permutations solely to chase AI citations (that violates scaled content abuse policies).
3. **Readable prose (no artificial chunking):** structure pages with clear `H2`/`H3` headings and normal paragraphs for human readers. Cutting text into rigid 40-60 word blocks is unnecessary.
4. **Current, verifiable facts:** keep prices, hours, policies, and technical specs up to date across your site and external profiles so cross-checking systems see consistent information.
5. **Image & video context:** original visuals with descriptive `alt` text and clear surrounding copy improve eligibility for visual placements inside AI answers.

---

## 5. Google Search Console: Official REST API & Undocumented MCP

### 5A. Official GSC REST API & UI (Production Automation)

Use the stable, documented **Google Search Console REST API** (authenticated via environment-provided OAuth or Service Account credentials - never commit keys or hardcode paths) for automated pipelines:

- Programmatic `sitemap.xml` listing and submission.
- `URL Inspection API` checks (index status, canonical selection, last crawl timestamp).
- Scheduled cron jobs and alerting workflows.

Inside the Search Console UI, monitor:
- **Search generative AI controls** and snippet eligibility.
- **Generative AI performance report & Insights report** (rising query groups, impression share, Compare mode).
- **Platform properties** (grouping official YouTube, Instagram, TikTok, or X channels into one property group where relevant).

### 5B. Undocumented Google Search Console MCP (`https://searchconsole.googleapis.com/mcp`)

> **Important separation:** installing `kl-seo-geo` does **not** connect your Google account or ask for credentials. The skill runs standalone locally and against public URLs. Connecting Google Search Console MCP is a **separate, optional OAuth setup** configured inside your AI client (Antigravity, Claude Code, Cursor, etc.).
>
> **Status & maintenance warning (Last verified: 2026-12-23):** `https://searchconsole.googleapis.com/mcp` is an official Google endpoint that is currently **undocumented** (first reported publicly on Dec 22, 2026) and carries no stability guarantee or SLA. Re-verify availability and tool signatures periodically (for example weekly) and keep critical automated pipelines on the documented GSC REST API.

#### One-Time Authentication Setup (Separate from Skill Install)

Two authentication modes are verified live (`HTTP 200` on `2026-12-23`):

- **Option A - User OAuth (recommended for multi-property human accounts):**
  1. In your Google Cloud project, enable **Google Search Console API** (`searchconsole.googleapis.com`).
  2. Under *Google Auth Platform* / OAuth consent screen, choose **External** and **publish the app to *Production*** (*Publish app*); refresh tokens left in *Testing* mode expire every **7 days**. *(Note: Google Cloud keeps **Publish app** disabled until a homepage URL and privacy policy URL are filled on the **Branding** page. For a quick initial experiment in **Testing** mode, add your address under **Test users**.)*
  3. Create an OAuth client (`Client ID` + `Client Secret`): **`Desktop app`** for local/CLI MCP clients (Antigravity, Claude Code, Cursor), or **`Web application`** (with callback URI) for hosted web connectors.
  4. Configure your MCP client to connect to **`https://searchconsole.googleapis.com/mcp`** with read-only scope `https://www.googleapis.com/auth/webmasters.readonly`.
  5. On first sign-in, Google displays an unverified-app warning for your personal OAuth app - continue via **Advanced -> Continue**.
- **Option B - Service Account JWT Bearer (verified working live):**
  - Exchange a signed JWT (`urn:ietf:params:oauth:grant-type:jwt-bearer`) for a Bearer token scoped to `https://www.googleapis.com/auth/webmasters.readonly` and pass `Authorization: Bearer <token>`. You must hold the `Owner` role in Search Console for the target site or domain to add the Service Account under *Settings -> Users and permissions* (read-only access). This avoids interactive browser logins and the 7-day *Testing* expiration.

*Client-support caveat:* some MCP clients handle custom OAuth for remote HTTP endpoints natively, while others currently require a small local OAuth/JWT bridge script.

#### Live-Verified Tools & Parameters (`Last verified: 2026-12-23`)

Run `python "<skill-dir>/scripts/inspect_url.py" --check-gsc-mcp --format markdown` anytime (zero credentials required) to verify the endpoint (`protocolVersion: "2025-03-26"`) and inspect current schemas:
- **`sites_list`** - lists verified Search Console properties accessible to the authenticated identity.
- **`query`** - accepts `scope` (`SCOPE_UNSPECIFIED`, `OVERALL`, `GENERATIVE_AI`), `dimensions` (`DATE`, `QUERY`, `PAGE`, `COUNTRY`, `DEVICE`, `SEARCH_APPEARANCE`, `HOUR` with `dataState: "HOURLY_ALL"`, `BRANDED_CLASSIFICATION`), and `type` (`WEB`, `IMAGE`, `VIDEO`, `NEWS`, `DISCOVER`, `GOOGLE_NEWS`, `WEB_MULTIMODAL`).

#### Six Analytical Checks Using `query`

When Search Console MCP is connected, scale volume thresholds to the site's actual traffic instead of relying on fixed cutoffs:

1. **High-ranking, low-CTR snippet checks:** find pages averaging inside the top 5 positions whose CTR trails the property's typical CTR at that rank. Inspect the queries driving impressions and draft alternative `<title>` and meta description options grounded in actual user wording.
2. **Period-over-period click declines:** compare two equal rolling windows (typically the most recent four weeks against the four weeks before them) to isolate pages losing the most clicks, separating rank movement from impression (demand) shifts and CTR erosion.
3. **Near-page-one ranking candidates:** filter recent search data for queries landing just outside the top spots (roughly positions 4 through 15) with meaningful impression volume relative to site traffic. Prioritize pages where moving up a few positions yields the largest realistic click gain.
4. **Multi-URL query overlap (cannibalization):** identify queries where more than one URL on the same host splits impressions repeatedly over a 1-3 month window, noting whether Google alternates which URL ranks first so you can clarify intent or consolidate pages.
5. **`GENERATIVE_AI` page trends and unclicked visibility (available from May 18, 2026 onward):** pull `PAGE` + `DATE` series under `scope: "GENERATIVE_AI"` over the last quarter to spot rising versus falling URLs, and flag pages accumulating significant generative impressions with no clicks (sources cited in background summaries that may benefit from clearer calls to action or stronger differentiation).
6. **Long-tail natural-language questions (8+ words):** run `query` with `scope: "OVERALL"`, `dimensions: ["QUERY", "PAGE"]` over a 28-90 day window, and a regex filter on `QUERY` (`^(\S+\s+){7,}\S+`) to isolate natural-language questions of eight or more words. Strip out synthetic noise from rank trackers and monitoring tools (repeating templates that swap names or cities, robotic comparison prompts, or zero-click queries with uniform daily impressions). Match the remaining real questions by `PAGE` against URLs appearing under `GENERATIVE_AI` (where Google disallows `QUERY` grouping) to surface the actual questions people ask on topics earning AI impressions.

#### Verified Constraints of This MCP Server

- **No query breakdown under `GENERATIVE_AI`:** grouping `GENERATIVE_AI` by `QUERY` fails with `"Request for scope GENERATIVE_AI cannot be grouped by QUERY"`; query by `PAGE` and `DATE` only.
- **No `position` metric under `GENERATIVE_AI`:** the `position` field is omitted from `GENERATIVE_AI` rows (returned normally under `OVERALL`).
- **Scope limited to reporting:** indexing status (`URL Inspection`) and sitemap operations are not exposed here; keep using the Search Console UI or documented REST API for those tasks.
- Pair with analytics or ad-platform MCPs when connecting organic and generative visibility to downstream conversions.

---

## 6. Bing Webmaster Tools, IndexNow CI/CD & Brave Search

Because Bing's index feeds portions of **Microsoft Copilot** and **ChatGPT Search**, production launches should pair Google Search Console with **Bing Webmaster Tools** and **IndexNow** (which notifies Bing, Copilot, Yandex, Seznam, and Naver shortly after deployment). Brave Search maintains an independent index used by many AI agents and requires manual submission of core entry URLs (it has no Webmaster console and does not consume IndexNow).

Load `references/indexing-and-ci.md` for verification details, Bing API endpoints, the GitHub Actions `Notify IndexNow` workflow, and staging safeguards (`continue-on-error: true`, production branch only, WAF `/sitemap.xml` exemption, and `git diff` filtering above ~500 URLs).

---

## 7. Off-Site Entity Graph, Hygiene, Agentic UX, WAF & Measurement

### Off-Site Entity Anchors (`sameAs` in JSON-LD)
Consistent external profiles help search engines and AI systems corroborate business details across Google, ChatGPT, Claude, Perplexity, and Copilot. Link verified profiles in `sameAs`:
- **Maps & voice ecosystems:** Google Business Profile, **Apple Business Connect** (Apple Maps, Siri, Spotlight, Apple Intelligence), and **Bing Places for Business** (Bing Maps & Copilot).
- **AI business listings:** **ChatGPT Business Hub** (where available for the business category).
- **Global & regional directories:** LinkedIn Company Page, GitHub organization, founder `Person.sameAs` profiles, **Yelp / Better Business Bureau (BBB)** for US local businesses, **G2 / Capterra / Trustpilot** for global SaaS and e-commerce, and **Clutch / Sortlist** for B2B service firms. Avoid paid or automated spam mention schemes.

### Technical Hygiene
- Publish an **RSS/Atom feed (`/rss.xml`)** for blogs, changelogs, or docs and link it in `<head>`.
- Compute **dynamic `lastmod`** values in sitemaps without relying on `.git` inside stripped container builds (for example, source-file modification times or content frontmatter dates).
- Add **`/.well-known/security.txt`** (RFC 9116) with `Contact`, `Expires`, `Preferred-Languages`, and `Canonical`.
- Remove unused starter assets and internal working docs from public/static directories.

### E-Commerce & Local AI Readiness
- Pair `Product`/`Offer` JSON-LD with **Google Merchant Center** feeds and, where relevant, **OpenAI / ChatGPT Product Feeds**.
- Track conversational **Business Agent** experiences and the emerging **Universal Commerce Protocol (UCP)** for transactional agent workflows.

### Agentic UX (Browser Agents, Accessibility Tree & WebMCP)
Browser-using AI agents interpret pages through **screenshots**, **raw HTML/DOM**, and the **Accessibility Tree**:
1. Use native semantic controls (`<button>`, `<a>`, `<label>`, `<input>`) rather than clickable `<div>` stubs lacking roles and states.
2. Inspect the Accessibility Tree in browser DevTools to verify every interactive element exposes a clear role, accessible name, and state (`disabled`, `expanded`, `checked`).
3. Eliminate hover-only critical actions, layout shift (CLS), and detached DOM containers (keep action buttons inside the same container as the item they control).
4. For transactional web apps, track **WebMCP** tool markup with mandatory user confirmation on sensitive actions.

### CDN / WAF Bot Configuration
Ensure bot-protection rules and managed challenges do not block verified search crawlers or fetches to core metadata endpoints (`/robots.txt`, `/llms.txt`, `/llms-full.txt`, `/sitemap.xml`, `/rss.xml`, `/feed.xml`). See `references/indexing-and-ci.md` for generic and Cloudflare-specific examples.

### AI Referral Tracking & Monthly GEO Benchmark
1. **Analytics referrers:** track `chatgpt.com` (including `utm_source=chatgpt.com`), `perplexity.ai`, `claude.ai`, `copilot.microsoft.com`, `gemini.google.com`, and `search.brave.com` alongside GSC's *Generative AI performance report*.
2. **Monthly prompt check (10-15 min):** run 5-10 realistic non-branded buyer questions across ChatGPT Search, Perplexity, and Copilot in each target market language; note whether the site is mentioned, whether it receives an active link, and which competitors or directories appear ahead of it.
