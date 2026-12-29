# Deterministic Live Sandbox Protocol (`audit --live`)

Load this file only when running **`audit --live`** (or re-running the live harness during `re-audit`).

## 1. Hard Safety Rules

- Bind **exclusively** to `127.0.0.1` / `localhost` on ephemeral/non-production ports.
- Never hit external internet hosts, real customer APIs, or real API keys. Use local mock upstreams and disposable SQLite/temp storage inside `.audit/live/`.
- Never touch live production databases, servers, or `.env` files.
- **Zero leftover processes:** always terminate spawned servers/containers in a `finally` / `trap` block and verify process count is `0` at completion.

## 2. Two-Profile Sandbox Design

1. **Profile A (Strict / Hardened defaults):**
   - Local/private network overrides **disabled**.
   - Test SSRF/loopback/metadata blocking, unauthenticated access to private/admin/static routes, rate limits, auth bypass attempts, query-string secret rejection, and strict RBAC/tenant isolation.
2. **Profile B (Permissive mock upstream):**
   - Points only to a local mock upstream server inside the runner to test malformed behavior:
     - `302`/`307` redirects (cross-host header stripping, `https -> http` downgrade),
     - truncated SSE/streaming responses without terminal marker or mid-JSON,
     - client disconnect mid-stream and short request timeouts,
     - wrong `Content-Type` (`200 text/html` where JSON is expected),
     - oversized payloads, polyglot/SVG-as-PNG uploads, CRLF filenames,
     - duplicate `Authorization` / conflicting framing headers,
     - concurrent bursts (`singleflight`, quota races) and live config reload under load.

## 3. Planted Canary Strings

Embed unique synthetic canary tokens in simulated secrets, private tenant payloads, and auth headers (never real secrets):

- `CANARY_SECRET_ADMIN_01`
- `CANARY_TENANT_A_PROMPT_02`
- `CANARY_UPSTREAM_ERR_03`
- `CANARY_API_KEY_04`

After the runner finishes, scan **every** log file, stdout/stderr capture, webhook mock capture, and disposable SQLite database using the stdlib scanner:

```bash
python "<skill-dir>/scripts/scan_canaries.py" \
  --paths ".audit/live/outputs" \
  --format markdown \
  --fail-on-leak
```

You can also pass `--canaries-file .audit/live/canaries.txt` for custom canary lists. Any exit code `2` indicates a real canary leak and must be triaged immediately.

## 4. Workflow

1. **Live Red (read-only subagent):** inspects current code and closed static findings, then writes concrete runtime test cases to `.audit/live/red_cases.jsonl` (one JSON object per line: `{"id","profile","surface","method","path","headers","body","expect"}`).
2. **Zero-LLM Runner:** build and execute a deterministic runner inside `.audit/live/` (Go, Python stdlib, or Node) that starts Profile A and Profile B, runs every JSONL case against the real compiled/running app, writes `.audit/live/outputs/results.jsonl`, captures stdout/stderr, and cleans up all child processes.
3. **Canary Scan:** run `scripts/scan_canaries.py` over `.audit/live/outputs/` (including any disposable SQLite DBs).
4. **Live Blue Triage (subagent):** inspects every failed assertion and any canary hit, reproducing suspicious cases to assign strictly one verdict:
   - `REAL_BUG` - genuine defect in the application under test (include severity, `file:line`, and remediation).
   - `HARNESS_ARTIFACT` - mistake in the test case, mock upstream, or assertion (never modify production code for harness artifacts; fix the runner expectation and note it).
   Write `.audit/live/blue_triage.md` ending with an `<!-- AUDIT_FINDINGS_JSON ... -->` block (`source: "live-sandbox"`, `round: "live"`).

## 5. `re-audit` Reuse

If `.audit/live/` already has a clean runner, re-run the exact same runner during `re-audit` after the main coding agent fixes `REAL_BUG` findings, and re-run `scan_canaries.py` to confirm `total_leaks: 0` and `0` leftover processes.
