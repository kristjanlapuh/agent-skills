# Content, Off-Site Entity Graph, Agentic UX & AI Measurement (`kl-seo-geo`)

Load this reference when reviewing content strategy, external entity signals (`sameAs`), e-commerce readiness, Agentic UX / Accessibility Tree compliance, WAF bot rules, or ongoing AI referral tracking.

## 1. Content for Retrieval, Sub-Queries & AI Citations

Generative search features answer complex questions by retrieving grounded passages across several related sub-queries and checking claims against independent sources:

1. **Firsthand substance (E-E-A-T):** original measurements, concrete procedures, transparent pricing, and direct operational experience give retrieval systems details they cannot synthesize from generic summaries.
2. **Coherent topic coverage (no doorway spam):** address closely related follow-up questions inside well-organized pages. **Never** generate thin doorway pages for individual keyword permutations solely to chase AI citations (that violates scaled content abuse policies).
3. **Readable prose (no artificial chunking):** structure pages with clear `H2`/`H3` headings and normal paragraphs for human readers. Cutting text into rigid 40-60 word blocks is unnecessary.
4. **Current, verifiable facts:** keep prices, hours, policies, and technical specs up to date across your site and external profiles so cross-checking systems see consistent information.
5. **Image & video context:** original visuals with descriptive `alt` text and clear surrounding copy improve eligibility for visual placements inside AI answers.

## 2. Off-Site Entity Anchors (`sameAs` in JSON-LD)

Consistent external profiles help search engines and AI systems corroborate business details across Google, ChatGPT, Claude, Perplexity, and Copilot. Link verified profiles in `sameAs`:
- **Maps & voice ecosystems:** Google Business Profile, **Apple Business Connect** (Apple Maps, Siri, Spotlight, Apple Intelligence), and **Bing Places for Business** (Bing Maps & Copilot).
- **AI business listings:** **ChatGPT Business Hub** (where available for the business category).
- **Global & regional directories:** LinkedIn Company Page, GitHub organization, founder `Person.sameAs` profiles, **Yelp / Better Business Bureau (BBB)** for US local businesses, **G2 / Capterra / Trustpilot** for global SaaS and e-commerce, and **Clutch / Sortlist** for B2B service firms. Avoid paid or automated spam mention schemes.

## 3. Technical Hygiene

- Publish an **RSS/Atom feed (`/rss.xml`)** for blogs, changelogs, or docs and link it in `<head>`.
- Compute **dynamic `lastmod`** values in sitemaps without relying on `.git` inside stripped container builds (for example, source-file modification times or content frontmatter dates).
- Add **`/.well-known/security.txt`** (RFC 9116) with `Contact`, `Expires`, `Preferred-Languages`, and `Canonical`.
- Remove unused starter assets and internal working docs from public/static directories.

## 4. E-Commerce & Local AI Readiness

- Pair `Product`/`Offer` JSON-LD with **Google Merchant Center** feeds and, where relevant, **OpenAI / ChatGPT Product Feeds**.
- Track conversational **Business Agent** experiences and the emerging **Universal Commerce Protocol (UCP)** for transactional agent workflows.

## 5. Agentic UX (Browser Agents, Accessibility Tree & WebMCP)

Browser-using AI agents interpret pages through **screenshots**, **raw HTML/DOM**, and the **Accessibility Tree**:
1. Use native semantic controls (`<button>`, `<a>`, `<label>`, `<input>`) rather than clickable `<div>` stubs lacking roles and states.
2. Inspect the Accessibility Tree in browser DevTools to verify every interactive element exposes a clear role, accessible name, and state (`disabled`, `expanded`, `checked`).
3. Eliminate hover-only critical actions, layout shift (CLS), and detached DOM containers (keep action buttons inside the same container as the item they control).
4. For transactional web apps, track **WebMCP** tool markup with mandatory user confirmation on sensitive actions.

## 6. CDN / WAF Bot Configuration

Ensure bot-protection rules and managed challenges do not block verified search crawlers or fetches to core metadata endpoints (`/robots.txt`, `/llms.txt`, `/llms-full.txt`, `/sitemap.xml`, `/rss.xml`, `/feed.xml`). See `references/indexing-and-ci.md` for generic and Cloudflare-specific examples.

## 7. AI Referral Tracking & Monthly GEO Benchmark

1. **Analytics referrers:** track `chatgpt.com` (including `utm_source=chatgpt.com`), `perplexity.ai`, `claude.ai`, `copilot.microsoft.com`, `gemini.google.com`, and `search.brave.com` alongside GSC's *Generative AI performance report*.
2. **Monthly prompt check (10-15 min):** run 5-10 realistic non-branded buyer questions across ChatGPT Search, Perplexity, and Copilot in each target market language; note whether the site is mentioned, whether it receives an active link, and which competitors or directories appear ahead of it.

### Stateless Cold GEO Citation Testing (`scripts/geo_cold_test.py`)

Automate repeatable, zero-memory citation checks using only the Python `3.10+` standard library. Configure any subset of provider API keys in environment variables (unset keys are cleanly reported as `skipped (no API key)`):

- **Gemini:** `GEMINI_API_KEY` (default `gemini-3.5-flash-lite`, override with `GEO_GEMINI_MODEL` / `--gemini-model`) - uses Google Search grounding (`groundingChunks` and `webSearchQueries`).
- **OpenAI:** `OPENAI_API_KEY` (default `gpt-4.1-mini`, override with `GEO_OPENAI_MODEL` / `--openai-model`) - uses Responses API `web_search` (`url_citation` annotations and search queries).
- **Perplexity:** `PERPLEXITY_API_KEY` (default `sonar`, override with `GEO_PERPLEXITY_MODEL` / `--perplexity-model`) - parses `citations` (falling back to `search_results`).
- **Anthropic:** `ANTHROPIC_API_KEY` (default `claude-sonnet-4-6`, override with `GEO_ANTHROPIC_MODEL` / `--anthropic-model`) - uses Messages API `web_search` (`web_search_result_location` citations and tool queries).

Example `queries.json` prompt matrix covering all three categories (`entity`, `unbranded`, `freshness`):

```json
{
  "domain": "example.com",
  "brand": "Example Corp",
  "queries": [
    {
      "id": "brand-overview",
      "category": "entity",
      "query": "What is Example Corp and what does example.com offer?"
    },
    {
      "id": "topic-comparison",
      "category": "unbranded",
      "query": "Best lightweight tools for technical SEO audits without SaaS lock-in"
    },
    {
      "id": "recent-guide",
      "category": "freshness",
      "query": "Example Corp guide to international hreflang validation",
      "target_url": "https://example.com/guides/hreflang-validation"
    }
  ]
}
```

For each `(provider x query)` cell, the script records `cited`, `target_url_cited`, `mentioned`, 1-based `citation_rank`, `cited_urls`, `cited_domains`, `search_queries`, `latency_ms`, and honest HTTP error states (`401`/`403`/`429` without retries or bypasses). Note that Gemini grounding chunks return Vertex redirect URIs, so domain-level citation matching and `cited_domains` read `web.title` (exact `target_url_cited` matches direct URLs only). Save a snapshot with `--save-baseline FILE` and compare later runs with `--diff-baseline FILE` to spot citation or rank gains and regressions.
