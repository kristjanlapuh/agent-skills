# Pass 2 Verification, Authoring & Promotion Protocol

Load this file during **Mode 2 (`pass2`)** only. For standalone HTML design rules, also load **`references/html-docs-blueprint.md`**.

## 1. Post-Fix Delta Verification (`05_post_fix_verification.md`)

1. Run `init_doc_audit.py --repo-root . --mode pass2` to record the post-fix git commit, branch, and canonical version.
2. **Verify source code directly at HEAD** for every `DRIFT-XX` and `DX-XX` item from Pass 1. Never mark an item closed solely because a commit message mentions it.
3. **Security-First Adjustment Rule:** When the owner or coding agent intentionally keeps a strict security boundary (for example, refusing to accept low-privilege tokens on a sensitive endpoint, refusing empty credentials, or keeping a strict CSRF/SSRF rule) and improves error messages or documentation instead of weakening the check:
   - Mark the item **`CLOSED_BY_DESIGN`** (never pressure the team to relax security for DX).
   - List every such decision prominently in **Section 1: Intentional Security-First Decisions** with exact `file:line` evidence and rationale.
4. **Residual Edge-Case Sweep:** Review newly edited lines from the fix commit(s) for subtle follow-on issues:
   - duplicate heading numbers or stale Table of Contents entries,
   - settings accepted on write (`POST`/`PUT`) but omitted from the response payload,
   - config/env flags read inconsistently between boot, reload, and helper functions,
   - CI vs. release workflow tool-version drift.
   Log these cleanly under **Section 4: Residual Minor Edge Cases**.
5. Emit an updated `<!-- DOC_DX_FINDINGS_JSON [...] -->` block covering every prior `DRIFT-XX` and `DX-XX` ID with its verified status (`CLOSED`, `CLOSED_BY_DESIGN`, `OPEN`, or `DEFERRED`), exact post-fix code/doc location, and any `security_note`.

Suggested `05_post_fix_verification.md` structure:
```markdown
# Post-Fix Verification Report (Commit `<head>`)

- **Target repository:** `<name>` (read-only audit snapshot)
- **Verified HEAD:** `<head>`
- **Version source of truth:** `<file>` (`<version>`)

## Summary Counts
## 1. Intentional Security-First Decisions
## 2. DRIFT Verification Matrix
## 3. DX Verification Matrix
## 4. Residual Minor Edge Cases
<!-- DOC_DX_FINDINGS_JSON [...] -->
```

## 2. Operator Manual (`06_operator_manual.md`)

Write a complete, standalone reference grounded solely in verified code at HEAD:
- **Start Here / Quickstarts:** local binary/runtime, Docker/container Compose (explicitly listing pre-created files, bind-mount ownership/UID, and external networks), and first-login / smoke-test verification.
- **Configuration & Env Precedence Matrix:** every key, type, default, reload behavior (hot-reload vs. restart required, OS differences such as `SIGHUP` vs. HTTP reload), and whether it loads from `.env`, process env, or container `env_file`.
- **API, Headers, Status Codes & Error Lookup:** concise tables matching live handlers and OpenAPI/spec, plus exact links to live spec endpoints where present.
- **Security & Trust Boundaries Summary:** concise shared-responsibility notes and intentional `CLOSED_BY_DESIGN` constraints so operators do not fight deliberate safeguards.
- **Troubleshooting:** common `400`/`401`/`403`/`429`/`502`/`503` and startup errors mapped to exact causes and fixes.

Quality bar:
- Every command, flag, env var, JSON field, and endpoint must exist in current HEAD.
- Never use real secrets; use explicit commented placeholders (`# API_KEY=`).
- Plain factual engineering prose: no marketing hype, no emojis, straight double quotes `"`, plain ASCII hyphens `-`.

## 3. Use-Case Playbooks (`07_use_case_playbooks.md`)

Create 6-8 self-contained, task-oriented playbooks matched to the project's actual capabilities (for example: local/free setup, private/LAN/VPN integration, strict privacy posture, cost/quota caps, reverse-proxy/zero-trust deployment, guardrails/safety rollout, observability/alerts, headless/automated orchestration).

Each playbook must include:
1. **Goal & Prerequisites** (exact versions, env vars, permissions, or network requirements).
2. **Minimal Configuration** (copy-pastable snippet using verified field names only).
3. **Verification Command & Expected Outcome** (exact HTTP status, header, log line, or CLI output).
4. **Common Pitfalls / Security Notes** (referencing any relevant `CLOSED_BY_DESIGN` or `DEFERRED` items honestly).

## 4. Verification & Promotion Handoff

1. Run:
   ```bash
   python "<skill-dir>/scripts/doc_audit_summary.py" --audit-dir .audit/doc-dx --write-summary --write-handoff
   python "<skill-dir>/scripts/verify_doc_artifacts.py" --paths .audit/doc-dx --expected-version "<version>" --no-capsule-radius --fail-on-error
   ```
2. Remember this skill stays strictly read-only toward the target repo. In your closing message, list the exact promotion steps for the owner or main coding agent:
   - e.g., copy `.audit/doc-dx/08_<project>_docs.html` -> `docs/index.html`,
   - link it from `README.md` and `CONTRIBUTING.md`,
   - keep `.audit/` untracked,
   - note that standalone HTML docs outside a runtime template injector must have their displayed version synced whenever the canonical version file changes.
