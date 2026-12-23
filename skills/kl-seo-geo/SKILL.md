---
name: kl-seo-geo
description: >-
  Framework-agnostic technical SEO, GEO (Generative Engine Optimization),
  and Agentic UX audit playbook with a zero-dependency Python URL
  inspector, AI crawler rules, Schema.org JSON-LD templates, IndexNow
  CI/CD, and Google Search Console REST + undocumented MCP
  (GENERATIVE_AI) workflows. Always responds, names outputs, and writes
  audit reports in the user's language.
---

# SEO, GEO & Agentic UX Playbook (`kl-seo-geo`)

A self-contained, framework-agnostic playbook for maximizing visibility across **traditional search engines (Google, Bing, Brave)** and **generative AI search experiences (Google AI Overviews & AI Mode, ChatGPT Search, Perplexity, Claude, Gemini, Microsoft Copilot)**.

Per Google's official guidance (*Optimizing your website for generative AI features on Google Search*, Dec 2026), generative search features run on core search systems (**RAG / grounding**, **query fan-out**, and **corroboration**). Optimizing for AI search therefore remains grounded in **strong SEO fundamentals** - original, non-commodity content, crawlable HTML, clean metadata, and verified entity profiles - rather than gimmicks. Targeted additions (Bing Webmaster Tools, IndexNow, `OAI-SearchBot`, optional `/llms.txt`) cover non-Google AI search engines and agents.

## Language Rule

**Always respond, name session outputs or handoff files, and write audit reports, checklists, and summaries in the user's language.** For example, when the user writes in English, respond in English; when the user writes in Slovenian, German, Spanish, or any other language, produce every explanation, table, handoff question, and summary in that language (keeping code snippets, protocol keywords, and HTTP/Schema field names verbatim).

## Disclaimer (Use at Your Own Risk)

All audit workflows, templates, commands, and helper scripts in this skill are provided strictly for use at your own risk under the MIT license, without warranty of any kind. Always review proposed redirects, `robots.txt` edits, WAF exemptions, structured data changes, and CI/CD workflows before deploying them to production.

## Skill Layout (Progressive Disclosure)

Load reference files only when needed so audits stay focused and light on context:

- `SKILL.md` - core audit workflow, 6 technical blind spots, AI crawler policy summary, GSC REST & MCP workflows, and Agentic UX standards.
- `scripts/inspect_url.py` - zero-dependency Python `3.10+` read-only URL inspector (checks `www`/apex redirects, HTTP `Link` headers, SSR HTML, `<title>`, meta/OG tags, `canonical`, `hreflang`, JSON-LD, `data-nosnippet`, `/robots.txt`, and `/llms.txt`).
- `references/schema-templates.md` - validated Schema.org JSON-LD templates (`WebSite`, `Organization`, `LodgingBusiness`, `LocalBusiness`, `Product`, `Article`, `BreadcrumbList`, `FAQPage`) and anti-hallucination rules.
- `references/indexing-and-ci.md` - `robots.txt`, optional `/llms.txt`, `hreflang` HTML/XML examples, Bing Webmaster API, GitHub Actions `Notify IndexNow`, CDN/WAF exemptions, and `/.well-known/security.txt`.

---

## 1. Audit Workflow & 6 Critical Technical Blind Spots

When asked to audit a site or codebase for SEO/GEO readiness:

### Step 1 - Repository & 6 Technical Blind Spots

Inspect the project source (HTML `<head>`, layout templates, `robots.txt`, sitemap generator, JSON-LD blocks, routing/i18n middleware, and static/public asset folder). These rules apply across Next.js, Astro, Nuxt, SvelteKit, Django, Rails, WordPress, and static generators:

1. **Blind Spot #1 - Search Snippets & Statutory/Imprint Blocks (`data-nosnippet` + Brand in Description):**
   - Check that `<header>`, `<nav>`, `<footer>`, and local statutory/imprint blocks (company registration numbers, tax/VAT/EIN IDs, or legally required imprint footers) carry the **`data-nosnippet`** attribute (for example `<footer data-nosnippet>`). Without it, search engines frequently pull registration numbers or navigation boilerplate into snippets instead of `<meta name="description">`.
   - Confirm `<meta name="description">` on the home and contact pages contains the exact **brand or domain name**, because search engines often replace descriptions that omit the queried brand term.
2. **Blind Spot #2 - Uncanonicalized `www` vs. Apex Host Without `301`:**
   - Check both `https://www.<domain>` and `https://<domain>`. The non-canonical host must return **`301 Moved Permanently`** (or `308`) to the canonical host via middleware, reverse proxy (Nginx/Caddy), or CDN/edge redirect rules; otherwise duplicate hosts compete in the index.
3. **Blind Spot #3 - Conflicting HTTP `Link: hreflang` Headers vs. HTML `<head>`:**
   - Inspect raw HTTP response headers for `Link: <...>; rel="alternate"; hreflang="..."`. Frameworks and i18n middleware sometimes emit default `Link` headers pointing at a temporary redirect or non-canonical host (for example, `next-intl` defaults to `alternateLinks: true`; reverse proxies or CMS plugins can emit similar headers), conflicting with `<link rel="alternate" hreflang="...">` in HTML `<head>`. Disable conflicting header emission (for example `alternateLinks: false` in `next-intl`) and keep one canonical source across HTML `<head>` and XML sitemaps.
4. **Blind Spot #4 - Duplicate Title Suffixes (`| Brand | Brand`) & Inherited Root `canonical`:**
   - When a root layout defines a title template (such as `"%s | Brand"`) alongside a default `canonical`, verify every subpage template:
     - Subpage titles must **not** already include `| Brand` (avoiding `Services | Brand | Brand`).
     - Every subpage must emit its **own** `canonical`, `hreflang` alternates, and `og:url` rather than inheriting the homepage URL.
5. **Blind Spot #5 - Leftover Framework Starter Favicons & Public Template Assets:**
   - Check static asset directories and app-router convention paths (such as `src/app/favicon.ico`, `public/favicon.ico`, or `static/`) for leftover starter favicons that override layout icon tags, plus unused template SVGs or internal draft files that leak into the public web root.
6. **Blind Spot #6 - Missing `@type: "WebSite"` Schema & Incomplete `Article` JSON-LD:**
   - For accurate Site Name display above result titles, the root JSON-LD `@graph` should include **`@type: "WebSite"`** (`@id`, `name`, `alternateName`, `url`) alongside `Organization` / `LocalBusiness`.
   - Every `@type: "Article"` or `BlogPosting` should include `image`, `datePublished`, `dateModified`, `mainEntityOfPage`, `author`, and `publisher` (with `logo`) to satisfy rich result validation.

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

# 1-second zero-credential health check of Google's undocumented Search Console MCP endpoint
python "<skill-dir>/scripts/inspect_url.py" --check-gsc-mcp --format markdown
```

Use `--format json` when chaining programmatic checks. If a target returns `HTTP 401`, `403`, `429`, `451`, or an anti-bot challenge (`"blocked": true`), **never attempt to bypass access controls or CAPTCHAs** - record the block honestly and inspect local source or ask the user to verify WAF rules.

### Step 3 - Live Google Search Console Data (Optional Separate Layer)

`kl-seo-geo` runs 100% standalone with zero Google login, tokens, or API keys. **If** the user has separately configured Google Search Console MCP (`https://searchconsole.googleapis.com/mcp`) in their AI client, run the 5 standard audit queries from **Section 5B** (including `GENERATIVE_AI`) before drafting recommendations so fixes are prioritized by real click, CTR, and AI citation impact rather than guesswork.

### Step 4 - Structured Report Format

Return findings as a clear table (translated into the user's language, no arbitrary numeric score gimmicks), paired with exact copy-ready code fixes:

| Area | Check | Status | Finding & Fix |
|---|---|---|---|
| **Technical** | `www`/apex `301` & HTTP `Link` header | Pass / Warn / Fail | Canonical redirect status + conflicting `Link: hreflang` check |
| **Technical** | `robots.txt` AI bots & private paths | Pass / Warn / Fail | Exact crawler rules for `Googlebot`, `Google-Extended`, `OAI-SearchBot`, etc. |
| **Technical** | `canonical`, `hreflang` & subpages | Pass / Warn / Fail | Self-referencing canonicals + reciprocal alternates in HTML & sitemap |
| **Technical** | Brand favicon & clean static assets | Pass / Warn / Fail | No starter framework icon or leaked draft files |
| **Content** | `<title>` & `<meta name="description">` | Pass / Warn / Fail | No duplicate suffix; brand name present; `39-60` / `150-160` char target |
| **Content** | `data-nosnippet` on chrome/imprint | Pass / Warn / Fail | Prevents statutory/registration/nav text from overriding snippets |
| **Content** | Non-commodity E-E-A-T & media SEO | Pass / Warn / Fail | Original experience-backed content + descriptive `alt` and context |
| **Content** | Open Graph & social card (`1200x630`) | Pass / Warn / Fail | Absolute HTTPS `og:image`, matching title/description/URL |
| **Schema** | JSON-LD (`WebSite` + entity + `Article`) | Pass / Warn / Fail | Valid `@graph`, ISO 4217 currencies, visible-content parity |
| **AI & Agentic** | SSR HTML, Accessibility Tree, `/llms.txt` | Pass / Warn / Fail | Meaningful server-rendered HTML, semantic controls, optional `/llms.txt` |
| **Indexing** | GSC (AI reports), Bing & IndexNow CI/CD | Pass / Warn / Fail | Sitemaps submitted, GSC `GENERATIVE_AI` reviewed, IndexNow wired |

### Step 5 - Optional Coding-Agent Handoff

After presenting the report and fixes, ask the user (in their language):
*"Would you like me to save these findings and code edits as `SEO_TASKS_<project-name>.md` in your repository root for your coding agent?"*

When confirmed, write `SEO_TASKS_<project-name>.md` (where `<project-name>` is the repo folder name) with step-by-step instructions, exact file paths, replacement snippets, and verification commands (e.g., project build check, `git diff`, or re-running `inspect_url.py`).

---

## 2. AI Crawlers (`robots.txt`), Google Controls & Optional `/llms.txt`

Search engines and AI assistants use distinct control mechanisms:

- **Google Search, AI Overviews & AI Mode (`Googlebot`):** eligibility depends on allowing `Googlebot`, meeting core Search technical requirements, and staying snippet-eligible. Restricting inclusion inside Google Search AI features uses Search Console's **Search generative AI control** or snippet controls (`data-nosnippet`, `nosnippet`, `max-snippet`).
- **`Google-Extended` (separate from Search rankings):** governs **training and grounding** in non-Search Google generative products (such as the Gemini app). Blocking it does **not** affect Google Search rankings or AI Overviews.
- **External search/citation bots** (allow to be linked as live sources): `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Perplexity-User`, `Claude-SearchBot`, `Claude-User`, `DuckAssistBot`, and `Google-CloudVertexBot`.
- **Training bots** (crawl content for future model training; allow or disallow by policy): `GPTBot`, `ClaudeBot`, `Applebot-Extended`.

**About `/llms.txt` (optional):** Google Search and AI Overviews do **not** read `/llms.txt` or special AI Markdown files; adding one neither helps nor hurts Google visibility. Provide it purely as a concise, optional site summary for external LLM agents, readers, and documentation tools.

See `references/indexing-and-ci.md` for copy-ready `robots.txt` and `/llms.txt` templates.

---

## 3. Structured Data & Internationalization (`hreflang`)

### Structured Data Rules
1. Place `datePublished` and `dateModified` **only** on `CreativeWork` types (`Article`, `BlogPosting`), never on `LocalBusiness`, `Organization`, or `Person`.
2. Include in `ItemList` or `FAQPage` **only** content visibly rendered to users on the page.
3. Always attach explicit **ISO 4217** currency codes to prices (`USD`, `EUR`, `GBP`, `AUD`, `CAD`, `JPY`, etc.) - never assume a regional currency default.
4. Do not over-markup pages hoping to force AI citations: structured data is **not** required for Google AI Overviews / AI Mode; use it for rich result eligibility and crisp entity disambiguation.

Load `references/schema-templates.md` when generating JSON-LD.

### Internationalization (`hreflang`) Rules
1. Every locale page must list **itself** and **all** alternate locales reciprocally.
2. Include `x-default` pointing at the fallback locale or language selector.
3. Use plain language codes (`en`, `de`, `es`, `fr`) when targeting all speakers of a language, or **language-region pairs** (`en-US`, `en-GB`, `en-AU`, `de-DE`, `de-AT`, `de-CH`, `es-ES`, `es-MX`) when currency, spelling, shipping, or regulations differ by market.
4. Keep HTML `<link rel="alternate" hreflang="...">` tags and XML sitemap alternates aligned, and disable duplicate/conflicting HTTP `Link` headers.

Load `references/indexing-and-ci.md` for complete HTML and XML sitemap examples.

---

## 4. Content for RAG, Query Fan-Out & AI Citations

Google AI Overviews, AI Mode, and external AI search engines combine **RAG (grounding)**, **query fan-out** (splitting complex prompts into parallel sub-queries), and **cross-source corroboration**:

1. **Non-commodity E-E-A-T:** original data, concrete measurements, transparent pricing, real workflows, and firsthand experience outperform generic summaries an LLM already knows.
2. **Natural Query Fan-Out without Scaled Content Abuse:** address closely related sub-questions within coherent pages. **Never** spin up doorway pages targeting every keyword or fan-out permutation solely to manipulate AI answers.
3. **Human-first readability (no forced chunking):** use clear `H2`/`H3` headings and natural paragraphs. Rigidly chopping prose into 40-60 word "AI chunks" is unnecessary.
4. **Factual freshness & corroboration:** keep prices, hours, policies, and technical specs current across your site and external profiles so citation systems can verify them.
5. **Supporting image & video SEO:** original visuals with descriptive `alt` text and clear surrounding context improve eligibility for visual cards inside AI answers.

---

## 5. Google Search Console: Official REST API & Undocumented MCP

### 5A. Official GSC REST API & UI (Production Automation)

Use the stable, documented **Google Search Console REST API** (authenticated via environment-provided OAuth or Service Account credentials - never commit keys or hardcode paths) for production automation:

- Programmatic `sitemap.xml` listing and submission.
- `URL Inspection API` checks (index status, canonical selection, last crawl timestamp).
- Scheduled cron jobs and alerting pipelines.

Inside the Search Console UI, monitor:
- **Search generative AI controls** and snippet eligibility.
- **Generative AI performance report & Insights report** (trending query groups, impression share, Compare mode).
- **Platform properties** (grouping official YouTube, Instagram, TikTok, or X channels into one property group where relevant).

### 5B. Undocumented Google Search Console MCP (`https://searchconsole.googleapis.com/mcp`)

> **Important separation:** installing `kl-seo-geo` does **not** connect your Google account or ask for credentials. The skill runs completely standalone offline/against public URLs. Connecting Google Search Console MCP is a **separate, optional OAuth setup** done inside your AI client (Antigravity, Claude Code, Cursor, etc.).
>
> **Status & maintenance warning (Last verified: 2026-12-23):** `https://searchconsole.googleapis.com/mcp` is an official Google endpoint that is currently **undocumented** (spotted publicly on Dec 22, 2026) and carries no stability guarantee or SLA. Re-verify availability and tool signatures periodically (for example weekly) and keep critical automated pipelines on the stable official GSC REST API.

#### One-Time Authentication Setup (Separate from Skill Install)

Two authentication modes are verified live (`HTTP 200` on `2026-12-23`):

- **Option A - User OAuth (recommended for multi-property human accounts):**
  1. In your Google Cloud project, enable **Google Search Console API** (`searchconsole.googleapis.com`).
  2. Under *Google Auth Platform* / OAuth consent screen, choose **External** and **publish the app to *Production*** (*Publish app*); tokens left in *Testing* mode expire every **7 days** and silently break weekly checks. *(Note: Google Cloud currently disables **Publish app** until a homepage URL and privacy policy URL are filled on the **Branding** page. For a quick initial test in **Testing** mode, add yourself under **Test users**.)*
  3. Create an OAuth client (`Client ID` + `Client Secret`): **`Desktop app`** for local/CLI MCP clients (Antigravity, Claude Code, Cursor), or **`Web application`** (with callback URI) for hosted web connectors.
  4. Configure your MCP client to connect to **`https://searchconsole.googleapis.com/mcp`** with read-only scope `https://www.googleapis.com/auth/webmasters.readonly`.
  5. On first sign-in, Google displays an *"unverified app"* warning for your personal OAuth app - click **Advanced -> Continue**.
- **Option B - Service Account JWT Bearer (verified working live):**
  - Exchange a signed JWT (`urn:ietf:params:oauth:grant-type:jwt-bearer`) for a Bearer token scoped to `https://www.googleapis.com/auth/webmasters.readonly` and pass `Authorization: Bearer <token>`. Add the Service Account as a read-only user in Search Console (*Settings -> Users and permissions*). Avoids interactive browser login and the 7-day OAuth *Testing* expiration.

*Client-support caveat:* some MCP clients handle custom OAuth for remote HTTP endpoints natively, while others currently require a thin local OAuth/JWT bridge script.

#### Live-Verified Tools & Parameters (`Last verified: 2026-12-23`)
Run `python "<skill-dir>/scripts/inspect_url.py" --check-gsc-mcp --format markdown` anytime (zero credentials required) to verify the endpoint (`protocolVersion: "2025-03-26"`) and inspect current schemas:
- **`sites_list`** - lists verified Search Console properties accessible to the authenticated identity.
- **`query`** - accepts `scope` (`SCOPE_UNSPECIFIED`, `OVERALL`, `GENERATIVE_AI`), `dimensions` (`DATE`, `QUERY`, `PAGE`, `COUNTRY`, `DEVICE`, `SEARCH_APPEARANCE`, `HOUR` with `dataState: "HOURLY_ALL"`, `BRANDED_CLASSIFICATION`), and `type` (`WEB`, `IMAGE`, `VIDEO`, `NEWS`, `DISCOVER`, `GOOGLE_NEWS`, `WEB_MULTIMODAL`).

#### Five Standard SEO + GEO Audit Queries
1. **Quick wins (positions 4-15):** inspect the last `28 days` for queries ranking in positions `4-15` with `> 1,000` impressions (adjust the threshold proportionally for smaller niche sites); sort by estimated extra click potential against the property's average CTR.
2. **Traffic drop diagnosis (28d vs. prior 28d):** compare the last `28 days` against the previous `28 days`, surface the URLs that lost the most clicks, and separate ranking drops from impression or CTR drops.
3. **Keyword cannibalization:** find queries where multiple URLs from the same domain appear consistently, and flag switches in the dominant URL (e.g., evergreen guide vs. campaign page).
4. **`<title>` CTR optimization (Top 5 below average):** find pages ranking in positions `1-5` whose CTR sits below the site average for that position, and propose `3` concrete `<title>` rewrites per page grounded in actual queries.
5. **Google `GENERATIVE_AI` visibility (from May 18, 2026 onward):** query clicks, impressions, and CTR by URL and date using `GENERATIVE_AI` and report:
   - the `90-day` citation trend (growing vs. declining URLs), and
   - **"zero-click AI impressions"**: URLs earning substantial `GENERATIVE_AI` impressions (e.g., `> 500` over `28 days` or a site-appropriate baseline) with `0` clicks - prime candidates for clearer value propositions or direct next-step CTAs.

#### Known Limitations of GSC MCP & `GENERATIVE_AI`
- **No query-level breakdown** for `GENERATIVE_AI` (verified live error: `"Request for scope GENERATIVE_AI cannot be grouped by QUERY"` - query by `PAGE` and `DATE` only).
- **No average position** metric (`position` field is omitted from `GENERATIVE_AI` rows; returned on `OVERALL`).
- **No `URL Inspection` and no `sitemap.xml` management** via this MCP server (keep using the GSC UI or REST API for indexing checks and validation).
- Pair with analytics or paid-search MCPs (such as GA4 and ad platforms) when correlating organic/AI visibility with conversions.

---

## 6. Bing Webmaster Tools, IndexNow CI/CD & Brave Search

Because Bing's index feeds portions of **Microsoft Copilot** and **ChatGPT Search**, production launches should pair Google Search Console with **Bing Webmaster Tools** and **IndexNow** (which notifies Bing, Copilot, Yandex, Seznam, and Naver within seconds of deployment). Brave Search maintains an independent index used by many AI agents and requires manual submission of a few core entry URLs (it has no Webmaster console and does not support IndexNow).

Load `references/indexing-and-ci.md` for verification details, Bing API endpoints, the GitHub Actions `Notify IndexNow` workflow, and staging safeguards (`continue-on-error: true`, production branch only, WAF `/sitemap.xml` exemption, and `git diff` filtering above ~500 URLs).

---

## 7. Off-Site Entity Graph, Hygiene, Agentic UX, WAF & Measurement

### Off-Site Entity Anchors (`sameAs` in JSON-LD)
Cross-source corroboration strengthens confidence across Google, ChatGPT, Claude, Perplexity, and Copilot. Link verified external profiles in `sameAs`:
- **Maps & voice ecosystems:** Google Business Profile, **Apple Business Connect** (Apple Maps, Siri, Spotlight, Apple Intelligence), and **Bing Places for Business** (Bing Maps & Copilot).
- **AI business listings:** **ChatGPT Business Hub** (where available for the business category).
- **Global & regional trust directories:** LinkedIn Company Page, GitHub organization, founder `Person.sameAs` profiles, **Yelp / Better Business Bureau (BBB)** for US local businesses, **G2 / Capterra / Trustpilot** for global SaaS and e-commerce, and **Clutch / Sortlist** for B2B service firms. Avoid paid or automated spam mention schemes.

### Technical Hygiene
- Publish an **RSS/Atom feed (`/rss.xml`)** for blogs, changelogs, or docs and link it in `<head>`.
- Compute **dynamic `lastmod`** values in sitemaps without relying on `.git` inside stripped container builds (for example, source-file modification times or content frontmatter dates).
- Add **`/.well-known/security.txt`** (RFC 9116) with `Contact`, `Expires`, `Preferred-Languages`, and `Canonical`.
- Remove unused starter assets and internal working docs from public/static directories.

### E-Commerce & Local AI Readiness
- Pair `Product`/`Offer` JSON-LD with **Google Merchant Center** feeds and, where relevant, **OpenAI / ChatGPT Product Feeds**.
- Monitor conversational **Business Agent** experiences and the emerging **Universal Commerce Protocol (UCP)** for transactional agent workflows.

### Agentic UX (Browser Agents, Accessibility Tree & WebMCP)
Browser-using AI agents read pages via **screenshots**, **raw HTML/DOM**, and the **Accessibility Tree**:
1. Use real semantic controls (`<button>`, `<a>`, `<label>`, `<input>`), never clickable `<div>` stubs lacking roles and states.
2. Inspect the Accessibility Tree in browser DevTools to confirm every interactive element exposes a clear role, accessible name, and state (`disabled`, `expanded`, `checked`).
3. Eliminate hover-only critical actions, layout shift (CLS), and detached DOM containers (keep action buttons inside the same container as the item they act on).
4. For transactional web apps, track **WebMCP** tool markup with mandatory user confirmation on sensitive actions.

### CDN / WAF Bot Configuration
Ensure bot-protection rules and managed challenges do not block verified search crawlers or fetch critical metadata endpoints (`/robots.txt`, `/llms.txt`, `/llms-full.txt`, `/sitemap.xml`, `/rss.xml`, `/feed.xml`). See `references/indexing-and-ci.md` for generic and Cloudflare-specific examples.

### AI Referral Tracking & Monthly GEO Benchmark
1. **Analytics referrers:** track `chatgpt.com` (including `utm_source=chatgpt.com`), `perplexity.ai`, `claude.ai`, `copilot.microsoft.com`, `gemini.google.com`, and `search.brave.com` alongside GSC's *Generative AI performance report*.
2. **Monthly prompt benchmark (10-15 min):** run 5-10 realistic non-branded buyer questions across ChatGPT Search, Perplexity, and Copilot in each target market language; record whether the brand is mentioned, whether it earns an active link, and which competitors or directories are cited ahead of it.
