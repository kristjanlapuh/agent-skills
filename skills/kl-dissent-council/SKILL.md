---
name: kl-dissent-council
description: "Two-round blind adversarial specialist council (6 or 12 subagents + cross-examination) for strategy, legal, product, and architecture reviews with stdlib Python scripts."
---

# Dissent Council (`kl-dissent-council`)

A project-agnostic, two-round blind adversarial review skill for **pre-code design, strategy, legal/regulatory exposure, business models, pricing, governance, content/research methodology, hardware plans, and major architecture/migration decisions**.

For executable security testing of source code, APIs, IaC, or live deployments, use a dedicated code Red/Blue audit skill (`kl-red-blue-audit`) instead of this council.

## Language Rule

**Always respond, name council topics/slugs, and write member reports, cross-examination logs, ADR drafts, and syntheses in the user's language.** Keep machine-parsed identifiers and tags (`GO`, `CONDITIONAL_GO`, `NO_GO`, `P0_HARD_BLOCKER`, `P1_OWNER_TRADEOFF`, `P2_IMPROVEMENT`, `[UNVERIFIED]`) verbatim.

## Disclaimer (Use at Your Own Risk)

Provided strictly as-is under the MIT license, without warranty of any kind (see the repository `LICENSE`). Every council output is a **simulated multi-persona adversarial review**, not licensed legal, tax, medical, accounting, or financial advice. Treat conclusions as structured risk discovery and verify high-stakes findings with qualified professionals before acting.

## Requirements (Hard Gate)

- **Isolated subagents required:** This skill requires an agent runtime that can launch isolated subagents with separate conversation contexts (for example: Claude Code, OpenAI Codex, Cursor, Windsurf, Google Antigravity, or other runtimes with isolated subagents).
- **No single-context roleplay:** Never simulate 6 or 12 council members inside one conversation window - shared context destroys blind independence and produces false consensus. If the runtime lacks isolated subagents, **stop immediately** and emit standalone prompt files in `manual_prompts/` so the user can run separate fresh sessions manually.
- **No shared history or auto-escalated planning modes in Round 1:** Always launch Round 1 members fresh, with zero visibility into each other's outputs.
- **Python `3.10+`:** Helper scripts in `scripts/` use only the Python standard library.

## Read-Only Project Boundary

- **Strictly read-only** toward project source code, documentation, configs, and live environments.
- Write **only** inside `<repo-root>/.audit/council-<YYYY-MM-DD>-<slug>/`.
- Never store passwords, API keys, tokens, or raw personal secrets inside council reports.

## Skill Layout (Progressive Disclosure)

Load reference files only when the corresponding phase runs:

- `SKILL.md` - requirements, read-only boundary, and 5-step orchestration flow.
- `references/conflict-axes.md` - structural tension rule, jurisdiction grounding, and 6 domain archetype matrices (loaded in Phase 0).
- `references/round1-member-protocol.md` - blind subagent prompt template, live web verification rules, `COUNCIL_META` schema, anti-paranoia rubric, and no-subagent fallback (loaded in Phase 1).
- `references/round2-cross-exam.md` - conflict extraction, rebuttal prompt, and templates for `R2_cross_examination.md` and `00_SYNTHESIS_AND_PLAN.md` (loaded in Phases 3-4).
- `scripts/init_council.py` - initializes `.audit/council-<YYYY-MM-DD>-<slug>/`, checks `.gitignore`/`.dockerignore` coverage for `.audit/`, and writes `manifest.json`.
- `scripts/aggregate_council.py` - deterministically verifies report completeness, parses `COUNCIL_META` verdicts, counts `P0`/`P1`/`P2` tags outside fenced code blocks, and collects every `[UNVERIFIED]` item.

---

## Workflow (5 Steps)

### Step 1 - Phase 0: Context, Jurisdiction & Persona Calibration

1. Inspect the project documents, repo layout, or user brief to establish:
   - project type and domain,
   - **applicable jurisdiction** (country, EU/EEA/US/other - never silently default to US law),
   - operator status (individual, sole proprietor, LLC/corp, nonprofit, OSS maintainer),
   - monetization and target audience,
   - depth mode: **`mini`** (`6` personas, 2 waves of 3) or **`full`** (`12` personas, 4 waves of 3; default `full`).
2. Read **`references/conflict-axes.md`** and design 2 clusters (`mini`) or 4 clusters (`full`). Every 3-persona cluster **must embed structural tension**: a Builder/Pragmatist, a Regulator/Purist/Methodologist, and a Hostile Adversary/Skeptic.
3. Save the planned member list JSON inside your scratch area or stdin and initialize the council folder:
   ```bash
   python "<skill-dir>/scripts/init_council.py" \
     --topic "<concise topic>" \
     --depth full \
     --jurisdiction "<country / regulatory regime>" \
     --mode interactive \
     --members-file "<members.json>" \
     --ensure-gitignore
   ```
   Confirm `gitignore_covers_audit: true` (and flag if `dockerignore_covers_audit` is `false` in a Docker project).
4. **Checkpoint:**
   - **Interactive mode (default):** Present the compact persona & conflict matrix (including jurisdiction and depth) and wait for the user's quick approval or swaps before Wave 1.
   - **Autonomous mode (`/goal` or `autonomous` flag):** Log the matrix in `manifest.json` and proceed straight to Phase 1 without pausing.

### Step 2 - Phase 1: Round 1 (Blind Parallel Waves of 3)

1. Read **`references/round1-member-protocol.md`**.
2. Spawn isolated subagents constrained to read project inputs and write **only** their assigned `reports/<ID>_<slug>.md`, keeping the default/inherited model without auto-escalating (see `references/round1-member-protocol.md` for runtime-specific mappings).
3. Run waves of 3 sequentially (`A1-A3`, `B1-B3`, and for `full`: `C1-C3`, `D1-D3`).
4. Enforce **strict blindness** (never pass other members' findings or report paths) and **mandatory live web verification** for statutes, tax/labor rules, regulations, licenses, and current vendor policies/pricing. Any fact that cannot be verified live or depends on private accounts/databases must be tagged `[UNVERIFIED]`.

### Step 3 - Phase 2: Deterministic Aggregation

Run the aggregator before cross-examination so synthesis never relies on LLM counting:

```bash
python "<skill-dir>/scripts/aggregate_council.py" --dir "<council-dir>" --format markdown --write-summary
```

Check `complete: true` and `missing_members: []`. If any member failed or omitted `COUNCIL_META`, resolve it before continuing.

### Step 4 - Phase 3: Round 2 (Mandatory Cross-Examination)

1. Read **`references/round2-cross-exam.md`**.
2. Extract the **3-6 sharpest real conflicts** from Round 1 (cases where satisfying Member X breaks Member Y's constraint).
3. Re-engage **only** the conflicting members (via messaging their existing subagent conversations when supported, or launching fresh rebuttal turns seeded strictly with the disputed excerpts - never the full pile of reports).
4. Require each conflicting member to concede valid points, state its hard red line, and propose a minimum enforceable compromise. Record the full record in `<council-dir>/R2_cross_examination.md`.

### Step 5 - Phase 4: Final Synthesis & Handoff

1. Write `<council-dir>/00_SYNTHESIS_AND_PLAN.md` using the template in `references/round2-cross-exam.md`:
   - simulation disclaimer at the top,
   - executive verdict (`GO` / `CONDITIONAL_GO` / `NO_GO`),
   - Round 1 tally table copied from `aggregate_council.py`,
   - Round 2 conflict resolutions,
   - strictly separated **`P0_HARD_BLOCKER`**, **`P1_OWNER_TRADEOFF`**, and **`P2_IMPROVEMENT`** sections,
   - consolidated **`[UNVERIFIED - CHECK MANUALLY]`** checklist,
   - proposed **`ADR`** entries and an actionable **`PATCH_LIST`** for the user or main coding agent.
2. Re-run `python "<skill-dir>/scripts/aggregate_council.py" --dir "<council-dir>" --write-summary` so `summary.json` records the completed Round 2 and synthesis artifacts.
3. Reply concisely in the user's language with the executive verdict, key resolved trade-offs, manual verification items, and clickable `file://` links to `00_SYNTHESIS_AND_PLAN.md` and `R2_cross_examination.md`.
