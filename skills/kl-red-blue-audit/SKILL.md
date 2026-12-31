---
name: kl-red-blue-audit
description: "Tech-agnostic, read-only Red vs. Blue code security audit (Scope Architect, Red + Blind Red, Blue PoC, Live Sandbox, Re-Audit/Waivers) with stdlib Python scripts."
---

# Red vs. Blue Audit (`kl-red-blue-audit`)

A tech-agnostic, **strictly read-only** adversarial security and reliability audit skill for executable projects (backend APIs, full-stack web apps, BaaS rules, AI agents/RAG/MCP servers, CLIs, SDKs, Docker, CI/CD, and IaC). It discovers, proves, and triages real vulnerabilities, then hands a clean remediation list to your main coding agent - which decides whether to **fix** each item or record a justified **`WAIVED_BY_DESIGN`** exception.

For pre-code strategy, business models, legal/regulatory exposure, whitepapers, or architecture design reviews, use **`kl-dissent-council`** instead.

## Language Rule

**Always respond, name audit summaries, and write reports and handoff notes in the user's language.** Keep machine-parsed identifiers and tags (`CONFIRMED`, `PARTIAL`, `FALSE_POSITIVE`, `THEORETICAL`, `NEEDS_CONFIG_HARDENING`, `REAL_BUG`, `HARNESS_ARTIFACT`, `FIXED`, `WAIVED_BY_DESIGN`, `DISPUTED_WAIVER`, `PASS`, `PASS_WITH_OWNER_CONFIRMATION`, `HOLD_FOR_FIXES`) verbatim.

## Disclaimer (Use at Your Own Risk)

Provided strictly as-is under the MIT license, without warranty of any kind (see the repository `LICENSE`). **Never run attacks, fuzzing, or PoCs against live production systems or targets you do not own or have explicit authorization to test.** Review every PoC, waiver, and remediation handoff independently before modifying production code or releasing software.

## Requirements (Hard Gate)

- **Isolated subagents required:** Claude Code, OpenAI Codex, Cursor, Windsurf, Google Antigravity, or other runtimes with isolated subagents. Single-context Red+Blue roleplay inside one chat window is explicitly forbidden because shared history destroys independence and creates anchoring bias. If your runtime lacks isolated subagents, **stop immediately** and emit standalone prompt files in `.audit/manual_prompts/` for separate manual sessions.
- **No shared context or auto-escalated multi-agent planning modes** between contextual Red, Blind Red, and Cold Reviewer.
- **Python `3.10+`:** Helper scripts in `scripts/` use only the Python standard library.

## Read-Only Project Boundary

- **Never modify production source code, configs, dependencies, or live deployments.** This skill is an auditor, not a coding agent.
- Write **only** inside `<repo-root>/.audit/`.
- **White-box PoC hygiene:** Prefer black-box / public-surface PoC tests inside `.audit/round-XX/`. When proving a bug requires white-box access to private internals (such as Go `internal/` or Rust private modules), run the test inside a temporary `git worktree` or temp copy, save only the reproducing `.patch` and failing output under `.audit/round-XX/`, and remove the temp copy so repository `git status` stays clean.
- Never commit `.audit/`, raw secrets, or canary fixtures.

## Skill Layout (Progressive Disclosure)

Load reference files only when the corresponding mode or phase runs:

- `SKILL.md` - boundaries, requirements, and the 3-mode workflow.
- `references/scope-and-surfaces.md` - Agent 0 template for `scope_and_invariants.md` and 5 tech-agnostic attack surface checklists (loaded in Phase 0).
- `references/red-blue-protocol.md` - Red, Blind Red, and Blue Verifier isolation rules, prompt skeletons, white-box PoC hygiene, and `AUDIT_FINDINGS_JSON` schema (loaded in Round 1 / Round N).
- `references/live-sandbox-protocol.md` - two-profile loopback sandbox design, zero-LLM runner rules, canary planting, and Live Blue Triage rubric (loaded in `audit --live`).
- `references/reaudit-and-waivers.md` - `waivers.md` format, main-coding-agent handoff loop, diff re-attack, Cold Reviewer prompt, and final verdict criteria (loaded in `re-audit`).
- `scripts/init_audit.py` - detects stacks, local tools, `env_gaps`, git baseline, `.gitignore`/`.dockerignore` coverage, and initializes `.audit/`.
- `scripts/scan_canaries.py` - deterministically scans logs, text files, stdout/stderr, and read-only SQLite DBs for leaked canary strings.
- `scripts/audit_summary.py` - deterministically merges all `AUDIT_FINDINGS_JSON` and `AUDIT_WAIVERS_JSON` blocks into `summary.json` and `HANDOFF_REMEDIATION.md`.

---

## Workflow (3 Modes)

### Mode 1 - `audit` (Default: Scope + Red/Blind Red + Blue PoC + Handoff)

1. **Phase 0 - Scope & Threat Architect (Agent 0):**
   - Run the baseline initializer:
     ```bash
     python "<skill-dir>/scripts/init_audit.py" --repo-root . --ensure-gitignore
     ```
     Review detected stacks, `env_gaps` (e.g., missing `gcc` for Go `-race`, missing `docker`), and confirm `gitignore_covers_audit: true` (flag `dockerignore_covers_audit: false` in Docker repos).
   - Read **`references/scope-and-surfaces.md`** and inspect the codebase plus any existing `.audit/waivers.md`. Write `.audit/scope_and_invariants.md` (attack surfaces, 5-10 hard invariants, out-of-scope exclusions, Blue PoC protocol, active waivers, and `env_gaps`).
   - **Checkpoint:** In interactive mode (default), confirm scope with the user before Round 1. Under `/goal` or `autonomous`, proceed immediately.
2. **Phase 1 - Round 1 (Red + Blind Red -> Blue PoC Verification):**
   - Read **`references/red-blue-protocol.md`**.
   - Launch two fresh, isolated read-only subagents in parallel:
     - **Red Auditor:** reads `scope_and_invariants.md` and `waivers.md`, outputs `.audit/round-01/red_findings.md`.
     - **Blind Red Auditor:** sees **only repository source code** (strictly NO `.audit/`, NO `scope_and_invariants.md`, NO `waivers.md`) to prevent anchoring, outputs `.audit/round-01/red_fresh_blind.md`.
   - Launch **Blue Verifier** to deduplicate claims, verify each with a failing executable PoC inside `.audit/round-01/` (or temp `git worktree` `.patch`), and write `.audit/round-01/blue_rebuttal.md` with an embedded `AUDIT_FINDINGS_JSON` block (`CONFIRMED`, `PARTIAL`, `FALSE_POSITIVE`, `THEORETICAL`, `NEEDS_CONFIG_HARDENING`).
3. **Phase 2 - Handoff Generation:**
   - Run:
     ```bash
     python "<skill-dir>/scripts/audit_summary.py" --audit-dir .audit --write-summary --write-handoff
     ```
   - Deliver `.audit/HANDOFF_REMEDIATION.md` and `.audit/summary.json` to the user / main coding agent (which fixes findings with regression tests or logs `WAIVED_BY_DESIGN` entries in `.audit/waivers.md`).

### Mode 2 - `audit --live` (Adds Deterministic Loopback Sandbox)

Run Mode 1 (passing `--live` to `init_audit.py`), then read **`references/live-sandbox-protocol.md`**:

1. Launch **Live Red** to write concrete runtime attack cases in `.audit/live/red_cases.jsonl` across strict and local-mock profiles with planted canary strings (`CANARY_*`).
2. Build and run a **deterministic zero-LLM runner** against the locally compiled/started service bound strictly to `127.0.0.1` with mock upstreams and disposable DB/env. Confirm zero leftover processes after shutdown.
3. Scan all generated logs, stdout/stderr, and local SQLite databases:
   ```bash
   python "<skill-dir>/scripts/scan_canaries.py" --paths ".audit/live/outputs" --format markdown --fail-on-leak
   ```
4. Launch **Live Blue Triage** to separate genuine bugs (`REAL_BUG`) from test-rig defects (`HARNESS_ARTIFACT`) in `.audit/live/blue_triage.md` (with `AUDIT_FINDINGS_JSON`).
5. Re-run `audit_summary.py --audit-dir .audit --write-summary --write-handoff`.

### Mode 3 - `re-audit` (After Main Coding Agent Fixes / Waivers)

Read **`references/reaudit-and-waivers.md`**:

1. Initialize the next round (`init_audit.py --repo-root . --round <N> --ensure-gitignore`).
2. Re-run prior PoC suites (and live sandbox runner if previously used) to verify previously confirmed bugs now fail closed / pass regression checks.
3. Launch a fresh **Red Diff Re-Auditor** against `git diff` + `.audit/waivers.md` to try to break the new fixes and check for unstated bypasses around any waiver. Verify new claims via Blue into `.audit/round-0N/blue_rebuttal.md`.
4. Launch a fresh **Cold Reviewer** reading **only** final `git diff`, `SECURITY.md` (if present), `.audit/waivers.md`, and verification test outputs (zero chat history). Cold Reviewer may challenge weak or over-broad waivers as `DISPUTED_WAIVER` and writes `.audit/cold_review.md` (with `AUDIT_FINDINGS_JSON`).
5. Re-run `audit_summary.py --audit-dir .audit --write-summary --write-handoff`. Any `Critical`/`High` `WAIVED_BY_DESIGN` item stays prominently listed under **Accepted Risks Requiring Owner Confirmation** (never hidden behind a silent `PASS`). Issue the final verdict (`PASS`, `PASS_WITH_OWNER_CONFIRMATION`, or `HOLD_FOR_FIXES`) in the user's language.
