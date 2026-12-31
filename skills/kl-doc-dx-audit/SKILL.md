---
name: kl-doc-dx-audit
description: "Read-only, code-first documentation drift audit, DX friction review, and offline HTML/manual writer (Pass 1 audit -> Pass 2 verify & publish) with stdlib Python scripts."
---

# Documentation & DX Audit (`kl-doc-dx-audit`)

A tech-agnostic, **strictly read-only** documentation drift audit, developer-experience (DX) friction review, and operator-manual/offline-HTML authoring skill for software repositories (APIs, web apps, CLIs, SDKs, MCP servers, Docker deployments, and CI/CD workflows).

It works in a disciplined two-pass loop: **Pass 1** inventories real code behavior before reading existing docs, reports every contradiction and onboarding/API friction point, and produces a prioritized action plan for the owner or main coding agent; **Pass 2** verifies fixes against actual source code at HEAD (honoring intentional security-first decisions) and generates complete manuals, playbooks, and a self-contained offline HTML documentation file.

- For adversarial security PoCs and live loopback canary testing, use **`kl-red-blue-audit`**.
- For pre-code strategy, legal, pricing, or architecture trade-off reviews, use **`kl-dissent-council`**.

## Language Rule

**Always respond and write chat summaries, handoff notices, and progress updates in the user's language.** Write repository documentation artifacts (`01`..`08`, operator manuals, playbooks, and offline HTML docs) in the repository's documentation language (default: English unless the user specifies otherwise). Keep machine-parsed identifiers and tags (`DRIFT-XX`, `DX-XX`, `OPEN`, `CLOSED`, `CLOSED_BY_DESIGN`, `DEFERRED`, `HOLD_FOR_FIXES`, `PASS_WITH_DEFERRED`, `PASS`) verbatim.

## Disclaimer (Use at Your Own Risk)

Provided strictly as-is under the MIT license, without warranty of any kind (see the repository `LICENSE`). **Never relax authentication, authorization, SSRF, CSRF, secret-handling, or validation controls solely for developer convenience without explicit owner security review.** Review all generated documentation, examples, and HTML artifacts independently before committing or publishing them.

## Requirements

- **Python `3.10+`:** Helper scripts in `scripts/` use only the Python standard library (zero external packages).
- **No mandatory subagents:** Runs cleanly in a single dedicated read-only session so the same analyst maintains exact code-to-doc traceability. Optional read-only subagents may be used when surveying very large monorepos.

## Read-Only Project Boundary

- **Never modify production source code, configs, existing docs, dependencies, or live deployments.** This skill is an auditor and technical writer, not a coding agent.
- Write **only** inside `<repo-root>/.audit/doc-dx/` (configurable via `--audit-dir`).
- Never commit `.audit/`, raw secrets, API keys, tokens, or unredacted environment files.

## Skill Layout (Progressive Disclosure)

Load reference files only when the corresponding mode runs:

- `SKILL.md` - boundaries, requirements, and the 3-mode workflow.
- `references/pass1-audit-protocol.md` - code-first reading order, ground-truth inventory, drift audit, 6 DX journey archetypes, action plan templates, and `DOC_DX_FINDINGS_JSON` schema (loaded in `pass1`).
- `references/pass2-verify-and-write.md` - post-fix delta verification, security-first adjustment rules, residual edge-case sweep, operator manual/playbook authoring standards, and repo promotion handoff (loaded in `pass2`).
- `references/html-docs-blueprint.md` - single-file offline HTML specification, neutral/brand-adapted tokens, interactive vanilla JS requirements, accessibility rules, and validation checklist (loaded in `pass2` and `html-only`).
- `scripts/init_doc_audit.py` - detects stacks, docs/specs/templates, canonical version file, git baseline, `.gitignore`/`.dockerignore` coverage, and initializes `.audit/doc-dx/`.
- `scripts/doc_audit_summary.py` - deterministically merges all `DOC_DX_FINDINGS_JSON` blocks across Pass 1 and Pass 2 reports into `summary.json` and `HANDOFF_DOC_DX.md`.
- `scripts/verify_doc_artifacts.py` - validates UTF-8/LF encoding, secret patterns, version stamping, punctuation/hype checks, offline HTML external-resource bans, semantic landmarks, internal `#anchor` integrity, and CSS `border-radius` capsule checks.

---

## Workflow (3 Modes)

### Mode 1 - `pass1` (Default: Ground Truth + Drift + DX Friction + Action Plan)

1. **Initialize baseline:**
   ```bash
   python "<skill-dir>/scripts/init_doc_audit.py" --repo-root . --mode pass1 --ensure-gitignore
   ```
   Review detected stacks, discovered docs, canonical version string, and confirm `gitignore_covers_audit: true` (flag `dockerignore_covers_audit: false` in Docker repos).
2. Read **`references/pass1-audit-protocol.md`**.
3. **Code-first ground-truth inventory:** Read source entrypoints, CLI flags, env-var loaders, config structs, routes/handlers, auth/RBAC/policy guards, schemas, CI workflows, and test names **before** reading existing Markdown documentation. Write `.audit/doc-dx/01_ground_truth_inventory.md`.
4. **Documentation drift audit:** Compare every tracked doc, example config, `.env.example`, CI doc reference, and OpenAPI/API spec against `01_ground_truth_inventory.md`. Write `.audit/doc-dx/02_doc_drift_audit.md` including a `<!-- DOC_DX_FINDINGS_JSON [...] -->` block for all `DRIFT-XX` items.
5. **DX friction walkthrough:** Trace 5-6 realistic operator and developer journeys from code and docs (first run, core setup, private/network integration, policy/permissions edge cases, container/proxy deployment, automated API/CLI/agent use). Write `.audit/doc-dx/03_dx_friction_report.md` including a `<!-- DOC_DX_FINDINGS_JSON [...] -->` block for all `DX-XX` items.
6. **Prioritized action plan:** Write `.audit/doc-dx/04_action_plan.md` split into **A. Fix-in-Code First (P0/P1/P2)**, **B. Targeted Repo Doc Patches**, and **C. Pass 2 Blueprint & Go/No-Go Gate**.
7. **Deterministic summary & handoff:**
   ```bash
   python "<skill-dir>/scripts/doc_audit_summary.py" --audit-dir .audit/doc-dx --write-summary --write-handoff
   ```
   Deliver `HANDOFF_DOC_DX.md`, `summary.json`, and clickable `file://` links in the user's language.

### Mode 2 - `pass2` (Post-Fix Delta Verification + Manuals + Offline HTML)

1. **Refresh baseline at post-fix HEAD:**
   ```bash
   python "<skill-dir>/scripts/init_doc_audit.py" --repo-root . --mode pass2
   ```
2. Read **`references/pass2-verify-and-write.md`** (and **`references/html-docs-blueprint.md`** when generating HTML).
3. **Post-fix delta verification:** Inspect actual code and doc lines at current HEAD for every `DRIFT-XX` and `DX-XX` (never trust commit messages alone). Preserve intentional security-first decisions as `CLOSED_BY_DESIGN`. Check newly edited files for residual edge cases (e.g., duplicate headings, stale ToC, omitted response fields, asymmetric reload behavior). Write `.audit/doc-dx/05_post_fix_verification.md` with an updated `<!-- DOC_DX_FINDINGS_JSON [...] -->` block.
4. **Author complete manuals & offline HTML:**
   - `.audit/doc-dx/06_operator_manual.md` (verified quickstarts, config/env precedence matrix, API/header/error lookup, troubleshooting).
   - `.audit/doc-dx/07_use_case_playbooks.md` (6-8 self-contained copy-pastable guides matching real verified behavior).
   - `.audit/doc-dx/08_<project>_docs.html` (standalone offline single-file HTML manual with zero external CDNs/fonts/scripts; skip only when the user explicitly requests Markdown only).
5. **Aggregate and validate artifacts:**
   ```bash
   python "<skill-dir>/scripts/doc_audit_summary.py" --audit-dir .audit/doc-dx --write-summary --write-handoff
   python "<skill-dir>/scripts/verify_doc_artifacts.py" --paths .audit/doc-dx --expected-version "<version>" --no-capsule-radius --fail-on-error
   ```
   Fix any reported formatting, broken anchor, external asset, secret-pattern, or version-mismatch failure before finishing.
6. Reply in the user's language with the final status (`PASS`, `PASS_WITH_DEFERRED`, or `HOLD_FOR_FIXES`), residual edge cases, clickable `file://` links, and clear instructions for promoting `08_<project>_docs.html` into the repository (for example `docs/index.html`).

### Mode 3 - `html-only` (Standalone Offline HTML Refresh)

1. Run `init_doc_audit.py --repo-root . --mode html-only`.
2. Read **`references/html-docs-blueprint.md`**.
3. Verify the canonical version string and active CLI/env/API/UI surface directly from source code, generate `.audit/doc-dx/08_<project>_docs.html`, and run `verify_doc_artifacts.py --paths .audit/doc-dx/08_<project>_docs.html --expected-version "<version>" --no-capsule-radius --fail-on-error`.
4. Deliver the validated HTML file path and a note confirming zero repo files were modified.
