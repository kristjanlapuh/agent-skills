# kl-doc-dx-audit

A tech-agnostic, **strictly read-only** documentation drift audit, developer-experience (DX) friction review, and offline HTML/manual writer for any AI agent supporting the open [`SKILL.md`](https://agentskills.io/) format and Python `3.10+`.

`kl-doc-dx-audit` runs a disciplined code-first cycle: in **Pass 1**, it reads your source code *before* your docs to expose contradictions, missing coverage, and real onboarding/API friction; after you or your coding agent fix the findings, **Pass 2** verifies every item directly against HEAD, honors intentional security-first decisions, and outputs an operator manual, use-case playbooks, and a self-contained offline HTML documentation file.

- For executable security PoCs and live loopback canary testing, use **`kl-red-blue-audit`**.
- For pre-code strategy, legal, pricing, or architecture trade-off reviews, use **`kl-dissent-council`**.

## Design Principles

Docs rot silently when writers read old docs instead of current code. `kl-doc-dx-audit` prevents confirmation bias by building a verified ground-truth inventory from source code first, keeping every artifact outside tracked source paths inside `.audit/doc-dx/`, separating code fixes from doc edits, and verifying generated HTML deterministically for offline safety, accessibility, and version accuracy.

## Disclaimer - Use at Your Own Risk

Use this skill, its templates, and its scripts strictly at your own risk, without warranty of any kind. Never relax authentication, authorization, SSRF, CSRF, secret-handling, or validation controls solely for DX convenience without explicit security review. Always inspect generated manuals, examples, and HTML files before publishing them.

## Requirements

- **Python `3.10+`:** All helper scripts use only the Python standard library (zero external packages).
- **No mandatory subagents:** Runs cleanly in one dedicated read-only session for consistent code-to-doc traceability.

## Key Features

- **Strictly read-only toward your repository:** never modifies source code, configs, existing docs, or live deployments; writes only inside `.audit/doc-dx/` and checks `.gitignore`/`.dockerignore` coverage first.
- **Code-first ground-truth inventory:** captures CLI flags, env-var precedence, config schemas, HTTP/RPC routes, headers, error codes, RBAC/policy guards, version source of truth, and test coverage before reading existing Markdown docs.
- **Journey-based DX friction review:** walks 6 adaptable operator/developer journeys (first local run, core setup, private/network integration, policy/permissions edge cases, container/proxy deployment, automated API/CLI/agent use) and separates `High`/`Medium`/`Low` friction cleanly.
- **Security-first Pass 2 verification:** re-checks every `DRIFT-XX` and `DX-XX` item against live source code at HEAD and marks preserved security boundaries as `CLOSED_BY_DESIGN` rather than pressuring teams to weaken them.
- **Self-contained offline HTML docs:** generates a single-file UTF-8/LF HTML manual with inline CSS/JS, Dark/Light/System theme switching, client-side search, sticky TOC, copy buttons, zero external CDNs or fonts, and deterministic validation (`verify_doc_artifacts.py`).
- **Deterministic stdlib tooling:** merges `DOC_DX_FINDINGS_JSON` blocks without relying on LLM arithmetic and catches broken `#anchor` links, external assets, secret-like tokens, CRLF, smart punctuation, version drift, and CSS `border-radius` capsules (without false-positiving on `.skip-link { left: -9999px; }`).
- **User's language automatically:** instructions and scripts are in international English; chat summaries and handoffs follow your language automatically while keeping repo docs in the repository's documentation language (default: English).

## Modes & Artifact Pipeline

| Mode | What Runs | Primary Outputs |
| :--- | :--- | :--- |
| `pass1` *(default)* | `init_doc_audit.py` -> code-first inventory -> drift audit -> 6 DX journeys -> action plan -> `doc_audit_summary.py` | `01_ground_truth_inventory.md`, `02_doc_drift_audit.md`, `03_dx_friction_report.md`, `04_action_plan.md`, `summary.json`, `HANDOFF_DOC_DX.md` |
| `pass2` | Post-fix baseline -> delta verification -> manuals & playbooks -> standalone offline HTML -> `doc_audit_summary.py` + `verify_doc_artifacts.py` | `05_post_fix_verification.md`, `06_operator_manual.md`, `07_use_case_playbooks.md`, `08_<project>_docs.html`, updated `summary.json` & `HANDOFF_DOC_DX.md` |
| `html-only` | Baseline -> verify version & live interfaces -> standalone offline HTML -> `verify_doc_artifacts.py` | `08_<project>_docs.html` |

## Quick Install

### Universal CLI (`npx skills`)

```bash
npx skills add kristjanlapuh/agent-skills --skill kl-doc-dx-audit
```

### One-Prompt Agent Install (Any `SKILL.md` Agent)

Open a new chat in your AI agent (Claude Code, Codex, Cursor, Windsurf, Copilot, Gemini CLI, Google Antigravity, or any `SKILL.md`-compatible runtime) and paste:

```text
Install the kl-doc-dx-audit skill from https://github.com/kristjanlapuh/agent-skills (subdirectory skills/kl-doc-dx-audit):
1. Verify that Python 3.10+ is installed (stop and tell me if not).
2. Clone or download https://github.com/kristjanlapuh/agent-skills into a temporary folder and copy skills/kl-doc-dx-audit/ (SKILL.md, README.md, references/, and scripts/) into your native skills directory (for example ~/.claude/skills/, ~/.codex/skills/, ~/.cursor/skills/, ~/.agents/skills/, or ~/.gemini/config/skills/ depending on the runtime I am using). Remove the temporary folder afterward.
3. Run read-only checks:
   - python "<SKILLS_DIR>/kl-doc-dx-audit/scripts/init_doc_audit.py" --help
   - python "<SKILLS_DIR>/kl-doc-dx-audit/scripts/doc_audit_summary.py" --help
   - python "<SKILLS_DIR>/kl-doc-dx-audit/scripts/verify_doc_artifacts.py" --help
4. Confirm the installed path and show me how to run my first Pass 1 audit.
```

### Manual Install

1. Clone `https://github.com/kristjanlapuh/agent-skills`.
2. Copy `skills/kl-doc-dx-audit/` into your agent's skills directory (`<SKILLS_DIR>/kl-doc-dx-audit/` - see the [Supported Clients & Skills Directories](../../README.md#supported-clients--skills-directories) table in the root README).

## Running Helper Scripts

```bash
# Detect stack, docs/specs, canonical version file, git baseline, and initialize .audit/doc-dx/
python "<SKILLS_DIR>/kl-doc-dx-audit/scripts/init_doc_audit.py" \
  --repo-root . --mode pass1 --ensure-gitignore

# Deterministically aggregate DRIFT/DX findings across Pass 1 and Pass 2 reports
python "<SKILLS_DIR>/kl-doc-dx-audit/scripts/doc_audit_summary.py" \
  --audit-dir .audit/doc-dx --format markdown --write-summary --write-handoff

# Validate generated Markdown and offline HTML artifacts
python "<SKILLS_DIR>/kl-doc-dx-audit/scripts/verify_doc_artifacts.py" \
  --paths .audit/doc-dx --expected-version "1.0.0" --no-capsule-radius --fail-on-error
```

## Usage Examples

- `/kl-doc-dx-audit pass1` - *"Run a read-only code-first documentation drift and DX friction audit on this repository and give me a prioritized action plan."*
- `/kl-doc-dx-audit pass2` - *"I fixed the Pass 1 findings. Verify every DRIFT and DX item against HEAD, write the operator manual and use-case playbooks, and generate a standalone offline HTML docs file."*
- `/kl-doc-dx-audit html-only` - *"Refresh the standalone offline HTML documentation file for our current release version and validate zero external dependencies and zero broken anchors."*

## Directory Layout

```text
skills/kl-doc-dx-audit/
├── SKILL.md
├── README.md
├── references/
│   ├── pass1-audit-protocol.md
│   ├── pass2-verify-and-write.md
│   └── html-docs-blueprint.md
└── scripts/
    ├── init_doc_audit.py
    ├── doc_audit_summary.py
    └── verify_doc_artifacts.py
```

## License

MIT License - Copyright (c) 2026 Kristjan Lapuh. Provided strictly as-is and for use at your own risk; see the repository [LICENSE](../../LICENSE).
