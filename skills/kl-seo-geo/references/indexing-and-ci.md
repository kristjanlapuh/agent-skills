# Crawlers, `hreflang`, IndexNow CI/CD & WAF Reference (`kl-seo-geo`)

Copy-ready templates referenced from `SKILL.md`. Replace `example.com` and placeholders with your real production domain and configuration.

---

## 1. Framework-Agnostic `robots.txt`

```txt
User-agent: *
Allow: /
Disallow: /admin/
Disallow: /api/private/

# --- External AI search & citation bots (live source linking) ---
User-agent: OAI-SearchBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: Claude-SearchBot
Allow: /

User-agent: Claude-User
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Perplexity-User
Allow: /

User-agent: Google-CloudVertexBot
Allow: /

User-agent: DuckAssistBot
Allow: /

# --- Model training & non-Search grounding (set Allow/Disallow per policy) ---
User-agent: Google-Extended
Allow: /

User-agent: GPTBot
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: Applebot-Extended
Allow: /

Sitemap: https://example.com/sitemap.xml
```

*Reminder:* `Google-Extended` controls non-Search Google generative products (such as the Gemini app) and training; it does **not** control Google Search rankings or AI Overviews, which follow `Googlebot` and Search Console's Search generative AI / snippet controls.

---

## 2. Optional `/llms.txt`

> Google Search and AI Overviews do **not** consume `/llms.txt`. Use it purely as an optional, concise index for external LLM agents and developer/documentation readers.

```markdown
# Example Corp

> Concise one-sentence summary of what the organization offers, primary markets, and canonical site URL.

## Overview
Two to three factual paragraphs covering products or services, supported regions, pricing model, and verifiable details.

## Key Pages
- [/](https://example.com/): Homepage and overview.
- [/pricing](https://example.com/pricing): Plans and currencies (USD, EUR, GBP).
- [/docs](https://example.com/docs): Product documentation and API guides.
- [/contact](https://example.com/contact): Contact details and support channels.

## Verified Facts
- Headquarters: [City, Country]
- Support email: [support@example.com]
- Languages: English, Deutsch, Espanol, Francais

## Citation Guidance
Preferred attribution: "Example Corp (https://example.com/)".
```

---

## 3. Internationalization (`hreflang`)

### A. Plain Language Codes + Language-Region Pairs (HTML `<head>`)

Use plain language codes when one page serves all speakers of a language, and language-region pairs (`en-US`, `en-GB`, `en-AU`, `de-DE`, `de-AT`, `de-CH`, `es-ES`, `es-MX`) when spelling, pricing, shipping, or regulations differ by market.

```html
<link rel="alternate" hreflang="en-US" href="https://example.com/en-us/" />
<link rel="alternate" hreflang="en-GB" href="https://example.com/en-gb/" />
<link rel="alternate" hreflang="en-AU" href="https://example.com/en-au/" />
<link rel="alternate" hreflang="de-DE" href="https://example.com/de-de/" />
<link rel="alternate" hreflang="de-AT" href="https://example.com/de-at/" />
<link rel="alternate" hreflang="de-CH" href="https://example.com/de-ch/" />
<link rel="alternate" hreflang="es-ES" href="https://example.com/es-es/" />
<link rel="alternate" hreflang="es-MX" href="https://example.com/es-mx/" />
<link rel="alternate" hreflang="fr" href="https://example.com/fr/" />
<link rel="alternate" hreflang="x-default" href="https://example.com/" />
```

### B. Matching XML Sitemap Entries

```xml
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
  <url>
    <loc>https://example.com/en-us/</loc>
    <lastmod>2026-12-23</lastmod>
    <xhtml:link rel="alternate" hreflang="en-US" href="https://example.com/en-us/" />
    <xhtml:link rel="alternate" hreflang="en-GB" href="https://example.com/en-gb/" />
    <xhtml:link rel="alternate" hreflang="de-DE" href="https://example.com/de-de/" />
    <xhtml:link rel="alternate" hreflang="x-default" href="https://example.com/" />
  </url>
</urlset>
```

*Header conflict tip:* Confirm the server does not simultaneously emit conflicting `Link: <...>; rel="alternate"; hreflang="..."` HTTP response headers (for example, set `alternateLinks: false` in `next-intl`, or remove duplicate header rules in reverse proxies and CMS plugins).

---

## 4. Bing Webmaster Tools, IndexNow & Brave Search

### A. One-Time Launch Setup
1. **Verify domain in Bing Webmaster Tools:** place `BingSiteAuth.xml` in your public/static web root or add the DNS `CNAME` record. Verify i18n/auth middleware does **not** redirect `/BingSiteAuth.xml` and container builds copy the static folder.
2. **Generate a public IndexNow key:** create a random 32-character lowercase hex string (always separate from your private Bing Webmaster API key). Serve it as UTF-8 without BOM at `https://example.com/<INDEXNOW_KEY>.txt` with `HTTP 200` and no extra whitespace or text.
3. **Store private keys securely:** keep your private Bing Webmaster API key in your secret manager or CI environment variables (never commit it to git).
4. **Submit sitemap & initial batch via Bing Webmaster JSON API** (`https://ssl.bing.com/webmaster/api.svc/json/`):
   - Verify site: `GET GetUserSites?apikey=<KEY>`
   - Submit sitemap: `POST SubmitFeed?apikey=<KEY>` with `{"siteUrl":"https://example.com/","feedUrl":"https://example.com/sitemap.xml"}`
   - Initial URL batch (within daily quota): `POST SubmitUrlBatch?apikey=<KEY>` with `{"siteUrl":"https://example.com/","urlList":[...]}`
   - Diagnostics: `GetFeeds`, `GetCrawlStats`, `GetCrawlIssues`, `GetUrlSubmissionQuota`.
5. **Brave Search:** Brave has no Webmaster console and does not consume IndexNow. Submit 2-4 primary entry URLs manually via `https://search.brave.com/submit-url`.

### B. GitHub Actions `Notify IndexNow` Step

Append as the final step of your **production-branch** deploy workflow (`main` / `master`) with `continue-on-error: true` so a transient IndexNow outage never breaks deployments:

```yaml
      - name: Notify IndexNow
        if: github.ref == 'refs/heads/main'
        continue-on-error: true
        env:
          INDEXNOW_HOST: example.com
          INDEXNOW_KEY: ${{ vars.INDEXNOW_KEY }}
        run: |
          sleep 10
          python3 - <<'PY'
          import json, os, re, urllib.error, urllib.request

          host = os.environ["INDEXNOW_HOST"]
          key = os.environ["INDEXNOW_KEY"]
          sitemap_url = f"https://{host}/sitemap.xml"

          req = urllib.request.Request(
              sitemap_url,
              headers={"User-Agent": "deploy-indexnow/1.0"},
          )
          with urllib.request.urlopen(req, timeout=20) as resp:
              xml = resp.read().decode("utf-8")

          urls = re.findall(r"<loc>([^<]+)</loc>", xml)
          if not urls:
              raise RuntimeError("No URLs found in sitemap.xml")

          payload = json.dumps({
              "host": host,
              "key": key,
              "keyLocation": f"https://{host}/{key}.txt",
              "urlList": urls,
          }).encode("utf-8")

          post_req = urllib.request.Request(
              "https://api.indexnow.org/indexnow",
              data=payload,
              headers={"Content-Type": "application/json; charset=utf-8"},
              method="POST",
          )
          try:
              with urllib.request.urlopen(post_req, timeout=20) as resp:
                  print(f"IndexNow HTTP {resp.status} for {len(urls)} URLs")
          except urllib.error.HTTPError as e:
              print(f"IndexNow HTTPError {e.code}: {e.read().decode('utf-8', 'replace')}")
              raise
          PY
```

### C. Operational Safeguards
- **Large sites (> ~500 URLs):** IndexNow allows up to 10,000 URLs per request, but for large sites restrict `urlList` to paths changed in the deploy (`git diff`) rather than re-submitting the entire sitemap on every push.
- **No staging or `noindex` hosts:** run IndexNow strictly on production branches and live canonical domains.
- **Expected responses:** `HTTP 200` or `HTTP 202` confirms receipt.

---

## 5. CDN / WAF Bot Rules

Regardless of CDN or reverse proxy (Cloudflare, Fastly, AWS CloudFront/WAF, Akamai, Nginx):
1. Do not apply aggressive bot challenges or rate-blocks to verified search engine crawlers.
2. Explicitly exempt metadata and discovery endpoints from custom CLI/scraper challenge rules so crawlers, monitoring, and IndexNow CI jobs never receive `HTTP 403`:
   - `/robots.txt`
   - `/sitemap.xml` (and sitemap index files)
   - `/llms.txt` and `/llms-full.txt`
   - `/rss.xml` and `/feed.xml`
   - `/<INDEXNOW_KEY>.txt` and `/BingSiteAuth.xml`
   - `/.well-known/security.txt`

**Cloudflare-specific example:** when writing custom WAF `block` or `managed_challenge` expressions, include `(not cf.client.bot)` and path exemptions for the endpoints above. Review zone-level AI bot protection settings so Search/citation bots are not inadvertently blocked if you want AI search citations.

---

## 6. Minimal `/.well-known/security.txt` (RFC 9116)

Serve at `https://example.com/.well-known/security.txt`:

```txt
Contact: mailto:security@example.com
Expires: 2027-12-31T23:59:59.000Z
Preferred-Languages: en
Canonical: https://example.com/.well-known/security.txt
```
