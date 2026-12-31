# Pass 1 Audit Protocol (Ground Truth, Drift, DX Friction & Action Plan)

Load this file during **Mode 1 (`pass1`)** only. Follow the strict **code-first reading order** so existing documentation never anchors your assumptions about how the software actually behaves.

## 1. Strict Reading Order (Anti-Anchoring Rule)

1. Run `init_doc_audit.py --repo-root . --mode pass1 --ensure-gitignore` and inspect `audit_baseline.json`.
2. **Read source code first (DO NOT open `README.md` or guides yet):**
   - Entrypoints, CLI flags, subcommands, exit codes, and startup side effects.
   - Environment variable loaders (explicitly distinguish process-env-only vs. `.env`-file fallbacks vs. container `env_file`).
   - Configuration structs, defaults, validation rules, hot-reload semantics, and canonical version source of truth.
   - HTTP/RPC/GraphQL/MCP/UI routes, request/response schemas, custom headers, status codes, timeouts, and size caps.
   - AuthN/AuthZ/RBAC/policy guards, SSRF/CSRF/CORS protections, error messages, and secret/PII redaction paths.
   - Container files (`Dockerfile`, `docker-compose*.yml`), CI/CD workflows, and test filenames/functions (note high-value security or invariant tests).
3. Write `01_ground_truth_inventory.md` from source code citations (`path:line`).
4. **Only now** read every tracked Markdown file, example config, `.env.example`, OpenAPI/API spec, and HTML doc to write `02_doc_drift_audit.md`, `03_dx_friction_report.md`, and `04_action_plan.md`.

## 2. Artifact Templates

### `01_ground_truth_inventory.md`

```markdown
# Ground-Truth Inventory - <Project Name>

- **Baseline Commit:** `<head>` (branch: `<branch>`, dirty: `<true|false>`)
- **Detected Stack(s):** <from audit_baseline.json>
- **Version Source of Truth:** `<file:line>` (`<version>`)

## 1. Entrypoints, CLI Flags & Lifecycle
## 2. Environment Variables & Precedence (Process Env vs. `.env` vs. Container)
## 3. Configuration Schema, Defaults & Reload Behavior
## 4. API / Route / Header / Status Code / Error Surface
## 5. AuthN / AuthZ / RBAC / Security & Privacy Boundaries
## 6. UI / Console / Client Workflows
## 7. Build, Container, CI/CD & Dependency Surface
## 8. Automated Test & Invariant Inventory (Count + Key Security/E2E Tests)
```

Every claim must cite an exact `file:line` or symbol verified in source code. Flag any dead code or unused config fields observed along the way.

### `02_doc_drift_audit.md`

Classify each finding under one of four categories:
- **Contradiction / Drift:** Documentation states X, source code does Y.
- **Undocumented Capability:** Real code behavior is missing from docs, examples, or specs.
- **Stale Security / Review Map:** Implemented invariant or automated test is absent from security/review docs.
- **Structural / Redundancy:** Duplicated facts causing uneven drift, buried prerequisites, or missing troubleshooting lookup.

Structure:
1. Summary table of all `DRIFT-XX` items (`ID`, `Doc Location`, `What Doc Claims`, `Actual Code Behavior`, `Code Location`).
2. File-by-file breakdown covering every tracked doc, example config, `.env.example`, OpenAPI/API spec, and CI workflow.
3. Structural & redundancy observations.
4. Machine-readable `<!-- DOC_DX_FINDINGS_JSON [...] -->` block at the bottom (schema in Section 3).

### `03_dx_friction_report.md`

Walk **5-6 realistic end-to-end journeys** adapted to the target project's domain:
1. **First Local Run & Initial Auth:** fresh clone/binary and container setup from zero to first successful action.
2. **Core Setup, Configuration & Credentials:** adding the primary dependency/provider/integration and issuing scoped credentials.
3. **Self-Hosted / Private / Network / Local Integration:** connecting non-public, loopback, LAN, VPN, or keyless local targets (where applicable).
4. **Policy, Privacy & Permissions Edge Cases:** strict/restricted profiles, least-privilege roles, two-level gates, and error message clarity.
5. **Reverse Proxy, Container & Production Deployment:** bind mounts, external networks, trusted proxy headers, TLS/cookie behavior, and upgrade/reload caveats.
6. **Automated API, CLI, SDK & Agent Consumption:** headless flags, missing-config failure mode, OpenAPI/spec accuracy, pagination/filtering, and machine-readable errors.

For each `DX-XX` finding, record:
- **Severity:**
  - `High`: breaks first run, causes silent misconfiguration, invalidates generated API clients, or leads operators into insecure workarounds.
  - `Medium`: confusing mismatch, opaque error message, broken documented link/route, or missing UI option for a backend feature.
  - `Low`: minor polish, missing hint, or optional convenience gap.
- **Failure moment:** the exact step where an operator or agent gets stuck or misled.
- **Minimal fix:** concise change (code or doc) with note if it touches a security boundary.

Include a `<!-- DOC_DX_FINDINGS_JSON [...] -->` block at the bottom.

### `04_action_plan.md`

Split remediation cleanly so the owner and main coding agent never confuse code edits with doc edits:
- **A. Fix-in-Code First:** prioritized `P0` (onboarding, config, API contract blockers), `P1` (ergonomics & security-UX clarity), `P2` (quality-of-life).
- **B. Targeted Repo Doc Patches:** file-by-file table listing exact updates for each Markdown file, example template, and API spec.
- **C. Pass 2 Blueprint & Go/No-Go Gate:** criteria to satisfy (P0 fixed or explicitly marked intentional/deferred) before writing full manuals and offline HTML docs, plus recommended information architecture and 6-8 use-case playbooks.

State clearly that **no repository files were modified** in Pass 1.

## 3. Machine-Readable `DOC_DX_FINDINGS_JSON` Schema

Embed exactly one valid JSON array inside an HTML comment at the end of `02_doc_drift_audit.md`, `03_dx_friction_report.md`, and (in Pass 2) `05_post_fix_verification.md`:

```markdown
<!-- DOC_DX_FINDINGS_JSON
[
  {
    "id": "DRIFT-01",
    "category": "DRIFT",
    "severity": "High",
    "status": "OPEN",
    "area": "API/OpenAPI",
    "title": "Short factual summary of the drift or friction",
    "doc_location": "openapi.yaml:120",
    "code_location": "internal/api/handlers.go:88",
    "summary": "Doc claims X while code performs Y.",
    "recommendation": "Update openapi.yaml to match code or fix handler.",
    "security_note": ""
  }
]
-->
```

Field contract:
- `id`: stable unique identifier (`DRIFT-01`, `DX-01`, etc.). Never reuse IDs across unrelated issues.
- `category`: `"DRIFT"` or `"DX"`.
- `severity`: `"High"`, `"Medium"`, or `"Low"`.
- `status`: `"OPEN"`, `"CLOSED"`, `"CLOSED_BY_DESIGN"`, or `"DEFERRED"`.
- `area`: concise label (`Onboarding`, `Config/Env`, `API/OpenAPI`, `Web UI`, `Error Message`, `Security Ergonomics`, `Docs/Structure`, `CI/Release`).
- `title`, `doc_location`, `code_location`, `summary`, `recommendation`, `security_note`: plain strings (avoid unescaped newlines or trailing commas).
