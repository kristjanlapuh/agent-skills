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
