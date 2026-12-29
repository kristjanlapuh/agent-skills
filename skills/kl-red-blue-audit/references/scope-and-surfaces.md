# Scope Architect Template & Tech-Agnostic Attack Surfaces

Load this file during **Phase 0 (`audit` / `audit --live`)** only. Agent 0 reads the repository and tailors `.audit/scope_and_invariants.md` strictly to the actual system - never copy checklists blindly when they do not apply.

## 1. Template for `.audit/scope_and_invariants.md`

```markdown
# Audit Scope & Hard Invariants - <Project Name>

- **Date:** <YYYY-MM-DD>
- **Baseline Git Commit:** <head> (branch: `<branch>`, dirty: `<true|false>`)
- **Detected Stack(s):** <from env_baseline.json>
- **Audit Boundary:** Strictly read-only toward project source code; outputs under `.audit/` only.

## 1. System Map & Entry Points
- Public surfaces: <HTTP endpoints, GraphQL/RPC, CLI commands, UI routes, MCP tools, webhooks>
- Privileged surfaces: <admin APIs, background jobs, migrations, CI/CD workflows, container entrypoints>
- Data stores & secrets: <DBs, caches, object storage, env files, API keys, PII/sensitive fields>

## 2. Trust Boundaries
List every boundary where untrusted input crosses into a privileged or shared context (for example: anonymous -> user -> tenant_admin -> global_admin; browser DOM -> API; external webhook/LLM output -> tool call; container UID -> host).

## 3. Hard Invariants (5-10 Never-Violate Rules)
1. **INV-01:** <Concrete statement that can be falsified by a PoC test.>
2. **INV-02:** ...

## 4. Out of Scope / Shared Responsibility
List risks explicitly handled upstream (e.g., TLS termination, edge DDoS/WAF, third-party SaaS SLA) so Red Team spends budget on real code bugs instead of boilerplate infrastructure advice.

## 5. Active Waivers (`BY_DESIGN`)
Summarize any pre-existing items from `.audit/waivers.md` (note: waivers are honored only within their exact documented scope; bypasses outside the documented condition remain valid findings).

## 6. Blue Team PoC Protocol
- Preferred verification mode: <black-box HTTP/CLI/unit tests inside `.audit/round-01/` | temp `git worktree` patch for private internals>
- Local command(s) available: <exact test/build/lint commands>
- Environment gaps (`env_gaps` from `env_baseline.json`): <e.g., no local gcc for `-race`, no local docker>
```

## 2. Tech-Agnostic Attack Surface Checklists

Select only the checklists matching the repository you are inspecting.

### A. Backend API / Router / Billing / Multi-Tenant Services
- AuthN/AuthZ bypass, RBAC privilege escalation (update, delete+recreate, hidden field mutation, bulk/batch endpoints).
- Cross-tenant isolation: cache keys, shared pools, search/filter oracles on redacted fields, `singleflight`/deduplication leaks.
- Billing/quota bypasses: race conditions, abandoned/timed-out in-flight calls, negative/zero/huge numeric hints, uncounted retries or sub-batches.
- SSRF & outbound redirects: IPv4/IPv6/mapped loopback, link-local metadata, DNS rebinding, header stripping on cross-host/scheme redirect, `https -> http` downgrade, path injection in constructed URLs.
- Stream/protocol resilience: truncated SSE/chunked streams emitting success markers, duplicate `Authorization` or CL/TE headers, malformed upstream `Content-Type` (`200 text/html` cached or echoed without `nosniff`), unescaped JSON error construction.
- Secrets/PII hygiene: raw upstream error echoes in logs/telemetry, retention/purge gaps, unmasked secrets for lower-privilege roles.

### B. Full-Stack Web App / BaaS (Next.js, PocketBase, Supabase, Rails, Django)
- Broken object-level auth (IDOR) and overly permissive RLS / collection rules (`list`/`view`/`create`/`update`/`delete`).
- Signup/auth flow bypasses: password auth left open beside OTP/magic-link, OTP/token leaked in query strings/referrers/logs, weak session invalidation, missing CSRF/Origin checks, missing rate limits.
- Cross-site scripting (DOM/stored/reflected XSS via `innerHTML`, markdown renderers, CSV formula injection, unsafe `javascript:` URLs in dynamic links).
- File uploads & static assets: SVG/HTML XSS, MIME/magic-byte spoofing, EXIF/PII retention, path traversal, unauthenticated `/static/` or admin HTML exposure, service worker caching private/authenticated API responses.
- Security headers & CORS: CSP `'unsafe-eval'` / wildcard origins, `X-Content-Type-Options`, COOP/CORP, proxy header spoofing (`X-Forwarded-For`, `CF-Connecting-IP`).

### C. AI Agent / RAG / MCP Server / LLM Applications
- Indirect Prompt Injection via fetched web pages, uploaded documents, DB rows, email bodies, or tool outputs.
- Data exfiltration through tool calls, markdown image URLs, outbound fetches, or hidden side channels.
- Guardrail/DLP bypasses: case sensitivity, nested/alternate keys, Unicode homoglyphs/zero-width chars, base64/encoding, head-only truncation skipping tail payloads, negation parsing (`NOT_SAFE` parsed as `SAFE`).
- Denial-of-Wallet: uncapped retries, recursive agent loops, large chunking headers (`chunk_size=1`), bypassing admission/budget checks in classifier/auxiliary model calls.
- Memory/RAG/cache poisoning across tenants or sessions; unapproved destructive tool execution without confirmation gates.

### D. CLI Tools / Desktop Apps / SDKs / Libraries
- Path traversal (`../`, Windows drive-relative paths, UNC paths), symlink/hardlink following, zip-slip / tar-slip extraction.
- Command/argument injection (`shell=True`, unquoted interpolation, option injection `--` missing), unsafe env var inheritance.
- Insecure deserialization, regex DoS (ReDoS), integer/buffer overflows, unbounded memory buffering (`read_all` on untrusted files).
- Insecure temp files/permissions (world-readable secrets, predictable temp paths), weak PRNG for keys/tokens.
- Secret leakage via CLI arguments, process listings, crash dumps, or verbose debug logs.

### E. Infrastructure / Docker / CI-CD / IaC
- Container running as `root`, missing `cap_drop: [ALL]`, missing `no-new-privileges`, writable binaries/code mounts, overly broad volume mounts (mounting backup dirs or host sockets), missing `pids_limit`/`mem_limit`/`HEALTHCHECK`.
- Exposed loopback/admin ports (`0.0.0.0` vs. `127.0.0.1`), insecure default credentials, `.env` precedence/rotation bugs.
- CI/CD & supply chain: overly broad `GITHUB_TOKEN` permissions, unpinned third-party actions/images, secret exposure to fork PRs, script injection in workflow expressions (`${{ github.event... }}`).
- `.dockerignore` / `.gitignore` leaks (`.audit/`, `.env`, `*.db`, internal docs baked into images or committed).
- Backup integrity and restore scripts (`umask`, permissions, silent failures, unencrypted dumps).
