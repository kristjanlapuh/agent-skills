# Google Search Console: Official REST API & Undocumented MCP (`kl-seo-geo`)

Load this reference when connecting live Google Search Console data, running reporting checks, or setting up automated sitemap/inspection pipelines.

## 1. Official GSC REST API & UI (Production Automation)

Use the stable, documented **Google Search Console REST API** (authenticated via environment-provided OAuth or Service Account credentials - never commit keys or hardcode paths) for automated pipelines:

- Programmatic `sitemap.xml` listing and submission.
- `URL Inspection API` checks (index status, canonical selection, last crawl timestamp).
- Scheduled cron jobs and alerting workflows.

Inside the Search Console UI, monitor:
- **Search generative AI controls** and snippet eligibility.
- **Generative AI performance report & Insights report** (rising query groups, impression share, Compare mode).
- **Platform properties** (grouping official YouTube, Instagram, TikTok, or X channels into one property group where relevant).

## 2. Undocumented Google Search Console MCP (`https://searchconsole.googleapis.com/mcp`)

> **Important separation:** installing `kl-seo-geo` does **not** connect your Google account or ask for credentials. The skill runs standalone locally and against public URLs. Connecting Google Search Console MCP is a **separate, optional OAuth setup** configured inside your AI client (Antigravity, Claude Code, Cursor, etc.).
>
> **Status & maintenance warning (Last verified: 2026-12-23):** `https://searchconsole.googleapis.com/mcp` is an official Google endpoint that is currently **undocumented** (first reported publicly on Dec 22, 2026) and carries no stability guarantee or SLA. Re-verify availability and tool signatures periodically (for example weekly) and keep critical automated pipelines on the documented GSC REST API.

### One-Time Authentication Setup (Separate from Skill Install)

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

### Live-Verified Tools & Parameters (`Last verified: 2026-12-23`)

Run `python "<skill-dir>/scripts/inspect_url.py" --check-gsc-mcp --format markdown` anytime (zero credentials required) to verify the endpoint (`protocolVersion: "2025-03-26"`) and inspect current schemas:
- **`sites_list`** - lists verified Search Console properties accessible to the authenticated identity.
- **`query`** - accepts `scope` (`SCOPE_UNSPECIFIED`, `OVERALL`, `GENERATIVE_AI`), `dimensions` (`DATE`, `QUERY`, `PAGE`, `COUNTRY`, `DEVICE`, `SEARCH_APPEARANCE`, `HOUR` with `dataState: "HOURLY_ALL"`, `BRANDED_CLASSIFICATION`), and `type` (`WEB`, `IMAGE`, `VIDEO`, `NEWS`, `DISCOVER`, `GOOGLE_NEWS`, `WEB_MULTIMODAL`).

### Six Analytical Checks Using `query`

When Search Console MCP is connected, scale volume thresholds to the site's actual traffic instead of relying on fixed cutoffs:

1. **High-ranking, low-CTR snippet checks:** find pages averaging inside the top 5 positions whose CTR trails the property's typical CTR at that rank. Inspect the queries driving impressions and draft alternative `<title>` and meta description options grounded in actual user wording.
2. **Period-over-period click declines:** compare two equal rolling windows (typically the most recent four weeks against the four weeks before them) to isolate pages losing the most clicks, separating rank movement from impression (demand) shifts and CTR erosion.
3. **Near-page-one ranking candidates:** filter recent search data for queries landing just outside the top spots (roughly positions 4 through 15) with meaningful impression volume relative to site traffic. Prioritize pages where moving up a few positions yields the largest realistic click gain.
4. **Multi-URL query overlap (cannibalization):** identify queries where more than one URL on the same host splits impressions repeatedly over a 1-3 month window, noting whether Google alternates which URL ranks first so you can clarify intent or consolidate pages.
5. **`GENERATIVE_AI` page trends and unclicked visibility (available from May 18, 2026 onward):** pull `PAGE` + `DATE` series under `scope: "GENERATIVE_AI"` over the last quarter to spot rising versus falling URLs, and flag pages accumulating significant generative impressions with no clicks (sources cited in background summaries that may benefit from clearer calls to action or stronger differentiation).
6. **Long-tail natural-language questions (8+ words):** run `query` with `scope: "OVERALL"`, `dimensions: ["QUERY", "PAGE"]` over a 28-90 day window, and a regex filter on `QUERY` (`^(\S+\s+){7,}\S+`) to isolate natural-language questions of eight or more words. Strip out synthetic noise from rank trackers and monitoring tools (repeating templates that swap names or cities, robotic comparison prompts, or zero-click queries with uniform daily impressions). Match the remaining real questions by `PAGE` against URLs appearing under `GENERATIVE_AI` (where Google disallows `QUERY` grouping) to surface the actual questions people ask on topics earning AI impressions.

### Verified Constraints of This MCP Server

- **No query breakdown under `GENERATIVE_AI`:** grouping `GENERATIVE_AI` by `QUERY` fails with `"Request for scope GENERATIVE_AI cannot be grouped by QUERY"`; query by `PAGE` and `DATE` only.
- **No `position` metric under `GENERATIVE_AI`:** the `position` field is omitted from `GENERATIVE_AI` rows (returned normally under `OVERALL`).
- **Scope limited to reporting:** indexing status (`URL Inspection`) and sitemap operations are not exposed here; keep using the Search Console UI or documented REST API for those tasks.
- Pair with analytics or ad-platform MCPs when connecting organic and generative visibility to downstream conversions.
